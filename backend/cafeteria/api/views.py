from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from ..models import Categoria
from .serializers import CategoriaSerializer, UsuarioActualSerializer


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
    mensaje_protegido = 'No se puede eliminar la categoría porque tiene productos.'
