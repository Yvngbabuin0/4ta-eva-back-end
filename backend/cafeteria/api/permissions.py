"""Permisos de la API por rol."""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from ..permisos import es_personal


class SoloEncargadoModifica(BasePermission):
    """Cualquier usuario autenticado lee; crear, editar y eliminar es del encargado."""
    message = 'Solo el encargado puede modificar el catálogo.'

    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or request.user.is_staff


class SoloCliente(BasePermission):
    """Las acciones del cliente (por ejemplo, hacer un pedido) no son del encargado."""
    message = 'Esta acción es solo para clientes.'

    def has_permission(self, request, view):
        return not es_personal(request.user)


class SoloPersonal(BasePermission):
    """Encargado o barista: atienden los pedidos del día."""
    message = 'Esta acción es solo para el personal de la cafetería.'

    def has_permission(self, request, view):
        return es_personal(request.user)
