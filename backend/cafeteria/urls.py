from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('ingresar/', LoginView.as_view(
        template_name='cafeteria/login.html', redirect_authenticated_user=True), name='login'),
    path('salir/', LogoutView.as_view(), name='logout'),
    path('catalogo/', views.catalogo, name='catalogo'),
    path('encargado/', views.inicio_encargado, name='inicio_encargado'),
    path('encargado/categorias/', views.CategoriaLista.as_view(), name='categoria_lista'),
    path('encargado/categorias/nueva/', views.CategoriaCrear.as_view(), name='categoria_crear'),
    path('encargado/categorias/<int:pk>/', views.CategoriaDetalle.as_view(), name='categoria_detalle'),
    path('encargado/categorias/<int:pk>/editar/', views.CategoriaEditar.as_view(), name='categoria_editar'),
    path('encargado/categorias/<int:pk>/eliminar/', views.CategoriaEliminar.as_view(), name='categoria_eliminar'),
]
