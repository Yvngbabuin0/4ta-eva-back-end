from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('ingresar/', LoginView.as_view(
        template_name='cafeteria/login.html', redirect_authenticated_user=True), name='login'),
    path('salir/', LogoutView.as_view(), name='logout'),
    path('catalogo/', views.catalogo, name='catalogo'),
    path('carrito/', views.ver_carrito, name='carrito'),
    path('carrito/agregar/<int:pk>/', views.agregar_al_carrito, name='carrito_agregar'),
    path('carrito/cambiar/<int:pk>/', views.cambiar_cantidad, name='carrito_cambiar'),
    path('carrito/quitar/<int:pk>/', views.quitar_del_carrito, name='carrito_quitar'),
    path('carrito/vaciar/', views.vaciar_carrito, name='carrito_vaciar'),
    path('carrito/confirmar/', views.confirmar_pedido, name='carrito_confirmar'),
    path('mis-pedidos/', views.mis_pedidos, name='mis_pedidos'),
    path('mis-pedidos/<int:pk>/cancelar/', views.cancelar_pedido, name='pedido_cancelar'),
    path('encargado/pedidos/', views.pedidos_dia, name='pedidos_dia'),
    path('encargado/pedidos/<int:pk>/avanzar/', views.avanzar_pedido, name='pedido_avanzar'),
    path('encargado/categorias/', views.CategoriaLista.as_view(), name='categoria_lista'),
    path('encargado/categorias/nueva/', views.CategoriaCrear.as_view(), name='categoria_crear'),
    path('encargado/categorias/<int:pk>/', views.CategoriaDetalle.as_view(), name='categoria_detalle'),
    path('encargado/categorias/<int:pk>/editar/', views.CategoriaEditar.as_view(), name='categoria_editar'),
    path('encargado/categorias/<int:pk>/eliminar/', views.CategoriaEliminar.as_view(), name='categoria_eliminar'),
    path('encargado/productos/', views.ProductoLista.as_view(), name='producto_lista'),
    path('encargado/productos/nuevo/', views.ProductoCrear.as_view(), name='producto_crear'),
    path('encargado/productos/<int:pk>/', views.ProductoDetalle.as_view(), name='producto_detalle'),
    path('encargado/productos/<int:pk>/editar/', views.ProductoEditar.as_view(), name='producto_editar'),
    path('encargado/productos/<int:pk>/eliminar/', views.ProductoEliminar.as_view(), name='producto_eliminar'),
]
