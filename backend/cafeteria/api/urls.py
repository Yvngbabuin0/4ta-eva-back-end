"""Rutas de la API REST, publicadas bajo /api/."""
from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (CategoriaViewSet, PedidoDelDiaViewSet, PedidoViewSet, ProductoViewSet,
                    UsuarioActual)

# Cada recurso se registra en este router; su raíz es /api/.
router = DefaultRouter()
router.register('categorias', CategoriaViewSet)
router.register('productos', ProductoViewSet)
router.register('pedidos', PedidoViewSet)
router.register('encargado/pedidos', PedidoDelDiaViewSet, basename='pedido-del-dia')

urlpatterns = [
    # Estas dos vistas no exigen token de acceso.
    path('auth/login/', TokenObtainPairView.as_view(), name='api_login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='api_refresh'),
    path('me/', UsuarioActual.as_view(), name='api_me'),
    *router.urls,
]
