"""Rutas de la API REST, publicadas bajo /api/."""
from rest_framework.routers import DefaultRouter

# Cada recurso se registra en este router; su raíz es /api/.
router = DefaultRouter()

urlpatterns = router.urls
