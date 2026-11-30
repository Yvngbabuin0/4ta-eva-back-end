from rest_framework.generics import RetrieveAPIView

from .serializers import UsuarioActualSerializer


class UsuarioActual(RetrieveAPIView):
    """Datos del usuario dueño del token. Solo lectura."""
    serializer_class = UsuarioActualSerializer

    def get_object(self):
        return self.request.user
