from django.shortcuts import redirect, render

from .permisos import solo_cliente, solo_encargado


def inicio(request):
    return redirect('inicio_encargado' if request.user.is_staff else 'inicio_cliente')


@solo_cliente
def inicio_cliente(request):
    return render(request, 'cafeteria/inicio_cliente.html')


@solo_encargado
def inicio_encargado(request):
    return render(request, 'cafeteria/inicio_encargado.html')
