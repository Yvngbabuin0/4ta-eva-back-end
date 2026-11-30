"""Permisos de la API por rol."""
from rest_framework.permissions import SAFE_METHODS, BasePermission


class SoloEncargadoModifica(BasePermission):
    """Cualquier usuario autenticado lee; crear, editar y eliminar es del encargado."""
    message = 'Solo el encargado puede modificar el catálogo.'

    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or request.user.is_staff
