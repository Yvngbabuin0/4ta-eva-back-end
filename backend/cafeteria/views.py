from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from . import carrito, services
from .forms import CategoriaForm, ConfirmarPedidoForm, ProductoForm
from .models import Categoria, Pedido, Producto
from .permisos import SoloEncargadoMixin, es_personal, solo_cliente, solo_encargado, solo_personal


def inicio(request):
    return redirect('pedidos_dia' if es_personal(request.user) else 'catalogo')


def _entero(texto, por_defecto=0):
    try:
        return int(texto)
    except (TypeError, ValueError):
        return por_defecto


@solo_cliente
def catalogo(request):
    productos = Producto.objects.filter(
        disponible=True, categoria__activa=True).select_related('categoria')
    busqueda = request.GET.get('q', '').strip()
    categoria = _entero(request.GET.get('categoria'))
    if busqueda:
        productos = productos.filter(nombre__icontains=busqueda)
    if categoria:
        productos = productos.filter(categoria_id=categoria)
    return render(request, 'cafeteria/catalogo.html', {
        'productos': productos, 'q': busqueda, 'categoria': categoria,
        'categorias': Categoria.objects.filter(activa=True),
    })


# --- Carrito ---

@solo_cliente
def ver_carrito(request, form=None):
    lineas = carrito.lineas(request)
    return render(request, 'cafeteria/carrito.html', {
        'lineas': lineas, 'total': sum(linea['subtotal'] for linea in lineas),
        'form': form or ConfirmarPedidoForm(),
    })


@require_POST
@solo_cliente
def agregar_al_carrito(request, pk):
    producto = get_object_or_404(Producto.objects.select_related('categoria'), pk=pk)
    try:
        carrito.agregar(request, producto, _entero(request.POST.get('cantidad')))
        messages.success(request, f'«{producto.nombre}» se agregó al carrito.')
    except services.ErrorPedido as error:
        messages.error(request, str(error))
    return redirect('catalogo')


@require_POST
@solo_cliente
def cambiar_cantidad(request, pk):
    producto = get_object_or_404(Producto.objects.select_related('categoria'), pk=pk)
    try:
        carrito.fijar_cantidad(request, producto, _entero(request.POST.get('cantidad')))
        messages.success(request, 'Cantidad actualizada.')
    except services.ErrorPedido as error:
        messages.error(request, str(error))
    return redirect('carrito')


@require_POST
@solo_cliente
def quitar_del_carrito(request, pk):
    carrito.quitar(request, pk)
    messages.success(request, 'Producto quitado del carrito.')
    return redirect('carrito')


@require_POST
@solo_cliente
def vaciar_carrito(request):
    carrito.vaciar(request)
    messages.success(request, 'Carrito vaciado.')
    return redirect('carrito')


@require_POST
@solo_cliente
def confirmar_pedido(request):
    form = ConfirmarPedidoForm(request.POST)
    if form.is_valid():
        cantidades = {int(k): v for k, v in carrito.leer(request).items()}
        try:
            pedido = services.crear_pedido(
                request.user, form.cleaned_data['hora_retiro'],
                form.cleaned_data['observacion'], cantidades)
        except services.ErrorPedido as error:
            messages.error(request, str(error))
        else:
            carrito.vaciar(request)
            messages.success(request, f'Pedido #{pedido.pk} confirmado.')
            return redirect('mis_pedidos')
    else:
        messages.error(request, 'Revisa los datos del pedido.')
    # Se muestra el carrito conservando lo que escribió el cliente.
    return ver_carrito(request, form=form)


# --- Seguimiento de pedidos ---

@solo_cliente
def mis_pedidos(request):
    # Parte de los pedidos del usuario conectado: nunca incluye pedidos ajenos.
    pedidos = request.user.pedidos.prefetch_related('detalles__producto')
    return render(request, 'cafeteria/mis_pedidos.html', {'pedidos': pedidos})


@require_POST
@solo_cliente
def cancelar_pedido(request, pk):
    # Un pedido ajeno responde 404, igual que uno inexistente.
    pedido = get_object_or_404(Pedido, pk=pk, cliente=request.user)
    try:
        services.cancelar_pedido(pedido)
        messages.success(request, f'Pedido #{pedido.pk} cancelado.')
    except services.ErrorPedido as error:
        messages.error(request, str(error))
    return redirect('mis_pedidos')


@solo_personal
def pedidos_dia(request):
    pedidos = (Pedido.objects.filter(fecha__date=timezone.localdate())
               .select_related('cliente').prefetch_related('detalles__producto')
               .order_by('hora_retiro', 'fecha'))
    estado = request.GET.get('estado', '')
    if estado in Pedido.Estado.values:
        pedidos = pedidos.filter(estado=estado)
    return render(request, 'cafeteria/pedidos_dia.html', {
        'pedidos': pedidos, 'estado': estado, 'estados': Pedido.Estado.choices})


@require_POST
@solo_personal
def avanzar_pedido(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk, fecha__date=timezone.localdate())
    try:
        services.avanzar_pedido(pedido, request.POST.get('estado'))
        messages.success(
            request, f'Pedido #{pedido.pk} ahora está: {pedido.get_estado_display()}.')
    except services.ErrorPedido as error:
        messages.error(request, str(error))
    return redirect('pedidos_dia')


# --- Gestión del catálogo ---

class FormularioMixin(SoloEncargadoMixin, SuccessMessageMixin):
    template_name = 'cafeteria/formulario.html'

    def form_invalid(self, form):
        messages.error(self.request, 'No se guardó. Revisa los errores del formulario.')
        return super().form_invalid(form)

    def get_context_data(self, **kwargs):
        return super().get_context_data(volver=self.success_url, **kwargs)


class EliminarMixin(SoloEncargadoMixin, DeleteView):
    """GET pide confirmación; solo POST elimina."""
    template_name = 'cafeteria/confirmar_eliminar.html'
    mensaje_protegido = ''

    def form_valid(self, form):
        nombre = str(self.object)
        try:
            self.object.delete()
        except ProtectedError:
            messages.error(self.request, self.mensaje_protegido)
        else:
            messages.success(self.request, f'Se eliminó «{nombre}».')
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        return super().get_context_data(volver=self.success_url, **kwargs)


class CategoriaLista(SoloEncargadoMixin, ListView):
    model = Categoria


class CategoriaDetalle(SoloEncargadoMixin, DetailView):
    model = Categoria


class CategoriaCrear(FormularioMixin, CreateView):
    model = Categoria
    form_class = CategoriaForm
    success_url = reverse_lazy('categoria_lista')
    success_message = 'Categoría «%(nombre)s» creada.'
    extra_context = {'titulo': 'Nueva categoría'}


class CategoriaEditar(FormularioMixin, UpdateView):
    model = Categoria
    form_class = CategoriaForm
    success_url = reverse_lazy('categoria_lista')
    success_message = 'Categoría «%(nombre)s» actualizada.'
    extra_context = {'titulo': 'Editar categoría'}


class CategoriaEliminar(EliminarMixin):
    model = Categoria
    success_url = reverse_lazy('categoria_lista')
    mensaje_protegido = 'No se puede eliminar la categoría porque tiene productos.'


class ProductoLista(SoloEncargadoMixin, ListView):
    model = Producto

    def get_queryset(self):
        productos = Producto.objects.select_related('categoria')
        busqueda = self.request.GET.get('q', '').strip()
        categoria = _entero(self.request.GET.get('categoria'))
        disponible = self.request.GET.get('disponible')
        if busqueda:
            productos = productos.filter(
                Q(nombre__icontains=busqueda) | Q(codigo__icontains=busqueda))
        if categoria:
            productos = productos.filter(categoria_id=categoria)
        if disponible in ('si', 'no'):
            productos = productos.filter(disponible=disponible == 'si')
        return productos

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            categorias=Categoria.objects.all(),
            q=self.request.GET.get('q', ''),
            categoria=_entero(self.request.GET.get('categoria')),
            disponible=self.request.GET.get('disponible', ''), **kwargs)


class ProductoDetalle(SoloEncargadoMixin, DetailView):
    model = Producto


class ProductoCrear(FormularioMixin, CreateView):
    model = Producto
    form_class = ProductoForm
    success_url = reverse_lazy('producto_lista')
    success_message = 'Producto «%(nombre)s» creado.'
    extra_context = {'titulo': 'Nuevo producto'}


class ProductoEditar(FormularioMixin, UpdateView):
    model = Producto
    form_class = ProductoForm
    success_url = reverse_lazy('producto_lista')
    success_message = 'Producto «%(nombre)s» actualizado.'
    extra_context = {'titulo': 'Editar producto'}


class ProductoEliminar(EliminarMixin):
    model = Producto
    success_url = reverse_lazy('producto_lista')
    mensaje_protegido = 'No se puede eliminar el producto porque figura en algún pedido.'
