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
]
