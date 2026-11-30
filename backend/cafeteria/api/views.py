from django.db.models import ProtectedError, Q
from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from ..models import Categoria, Producto
from .permissions import SoloEncargadoModifica
from .serializers import (CategoriaSerializer, FiltrosDeProductoSerializer, ProductoSerializer,
                          UsuarioActualSerializer)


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
