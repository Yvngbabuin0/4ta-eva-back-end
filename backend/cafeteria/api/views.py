from django.db.models import ProtectedError, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.generics import RetrieveAPIView
from rest_framework.mixins import CreateModelMixin, ListModelMixin, RetrieveModelMixin
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ModelViewSet

from .. import services
from ..models import Categoria, Pedido, Producto
from .permissions import SoloCliente, SoloEncargadoModifica, SoloPersonal
from .serializers import (AvanzarPedidoSerializer, CategoriaSerializer, CrearPedidoSerializer,
                          FiltroDeEstadoSerializer, FiltrosDeProductoSerializer, PedidoSerializer,
                          ProductoSerializer, UsuarioActualSerializer)


class UsuarioActual(RetrieveAPIView):
    """Datos del usuario dueño del token. Solo lectura."""
    serializer_class = UsuarioActualSerializer

    def get_object(self):
        return self.request.user


class BorradoProtegidoMixin:
    """Si el objeto está en uso, responde 409 con un mensaje en vez de fallar."""
    mensaje_protegido = ''

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {'detail': self.mensaje_protegido}, status=status.HTTP_409_CONFLICT)


class CategoriaViewSet(BorradoProtegidoMixin, ModelViewSet):
    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer
    permission_classes = [IsAuthenticated, SoloEncargadoModifica]
    mensaje_protegido = 'No se puede eliminar la categoría porque tiene productos.'

    def get_queryset(self):
        categorias = super().get_queryset()
        # Para el cliente, una categoría inactiva no existe (404 si la pide por su ID).
        if not self.request.user.is_staff:
            categorias = categorias.filter(activa=True)
        return categorias


class ProductoViewSet(BorradoProtegidoMixin, ModelViewSet):
    # El id desempata nombres iguales para que la paginación sea estable.
    queryset = Producto.objects.select_related('categoria').order_by('nombre', 'id')
    serializer_class = ProductoSerializer
    permission_classes = [IsAuthenticated, SoloEncargadoModifica]
    mensaje_protegido = 'No se puede eliminar el producto porque figura en algún pedido.'

    def get_queryset(self):
        productos = super().get_queryset()
        # El cliente solo ve el catálogo vigente; los agotados se incluyen para marcarlos.
        if not self.request.user.is_staff:
            productos = productos.filter(disponible=True, categoria__activa=True)
        return productos

    def filter_queryset(self, queryset):
        productos = super().filter_queryset(queryset)
        # Los filtros son de la lista: no cambian el detalle ni las modificaciones.
        if self.action != 'list':
            return productos
        # Un parámetro vacío (por ejemplo, «todas las categorías») no filtra.
        filtros = FiltrosDeProductoSerializer(data={
            nombre: valor for nombre, valor in self.request.query_params.items() if valor.strip()})
        filtros.is_valid(raise_exception=True)
        datos = filtros.validated_data
        if 'q' in datos:
            productos = productos.filter(
                Q(nombre__icontains=datos['q']) | Q(codigo__icontains=datos['q']))
        if 'categoria' in datos:
            productos = productos.filter(categoria_id=datos['categoria'])
        if 'disponible' in datos:
            productos = productos.filter(disponible=datos['disponible'] == 'true')
        return productos


class PedidoViewSet(CreateModelMixin, ListModelMixin, RetrieveModelMixin, GenericViewSet):
    """Pedidos del cliente: crear, ver su historial y ver uno. No se editan ni eliminan."""
    queryset = (Pedido.objects.select_related('cliente').prefetch_related('detalles__producto')
                .order_by('-fecha', '-id'))
    serializer_class = PedidoSerializer
    permission_classes = [IsAuthenticated, SoloCliente]

    def get_queryset(self):
        # Solo los pedidos propios: uno ajeno responde 404, igual que uno inexistente.
        return super().get_queryset().filter(cliente=self.request.user)

    def create(self, request, *args, **kwargs):
        entrada = CrearPedidoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        try:
            # Reglas de la Evaluación N°3: todo o nada, precio vigente y descuento de stock.
            pedido = services.crear_pedido(
                request.user, datos['hora_retiro'], datos.get('observacion', ''),
                {linea['producto'].pk: linea['cantidad'] for linea in datos['productos']})
        except services.ErrorPedido as error:
            return Response({'detail': str(error)}, status=status.HTTP_400_BAD_REQUEST)
        pedido = self.get_queryset().get(pk=pedido.pk)
        return Response(PedidoSerializer(pedido).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def cancelar(self, request, pk=None):
        """Cancela un pedido Pendiente propio y repone su stock."""
        pedido = self.get_object()  # 404 si es ajeno o no existe
        try:
            services.cancelar_pedido(pedido)
        except services.ErrorPedido as error:
            # El pedido existe, pero su estado actual no permite cancelarlo.
            return Response({'detail': str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(PedidoSerializer(self.get_object()).data)


class PedidoDelDiaViewSet(ListModelMixin, RetrieveModelMixin, GenericViewSet):
    """Pedidos de hoy (hora de Chile) para el encargado y el barista, y el avance de su estado."""
    serializer_class = PedidoSerializer
    permission_classes = [IsAuthenticated, SoloPersonal]

    def get_queryset(self):
        # Un pedido de otro día responde 404, también al intentar avanzarlo.
        return (Pedido.objects.filter(fecha__date=timezone.localdate())
                .select_related('cliente').prefetch_related('detalles__producto')
                .order_by('hora_retiro', 'fecha', 'id'))

    def filter_queryset(self, queryset):
        pedidos = super().filter_queryset(queryset)
        if self.action != 'list':
            return pedidos
        filtro = FiltroDeEstadoSerializer(data={
            k: v for k, v in self.request.query_params.items() if k == 'estado' and v.strip()})
        filtro.is_valid(raise_exception=True)
        if 'estado' in filtro.validated_data:
            pedidos = pedidos.filter(estado=filtro.validated_data['estado'])
        return pedidos

    @action(detail=True, methods=['post'])
    def avanzar(self, request, pk=None):
        """Avanza al estado indicado, solo si es el siguiente: sin saltos ni retrocesos."""
        pedido = self.get_object()
        entrada = AvanzarPedidoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            services.avanzar_pedido(pedido, entrada.validated_data['estado'])
        except services.ErrorPedido as error:
            return Response({'detail': str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(PedidoSerializer(self.get_object()).data)
