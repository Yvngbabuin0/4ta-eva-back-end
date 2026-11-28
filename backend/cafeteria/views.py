from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError, Q
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import CategoriaForm, ProductoForm
from .models import Categoria, Producto
from .permisos import SoloEncargadoMixin, solo_cliente, solo_encargado


def inicio(request):
    return redirect('inicio_encargado' if request.user.is_staff else 'catalogo')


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


@solo_encargado
def inicio_encargado(request):
    return render(request, 'cafeteria/inicio_encargado.html')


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
