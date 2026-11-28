from django.shortcuts import redirect, render

from .models import Categoria, Producto
from .permisos import solo_cliente, solo_encargado


def inicio(request):
    return redirect('inicio_encargado' if request.user.is_staff else 'catalogo')


def _entero(texto, por_defecto=0):
    try:
        return int(texto)
    except (TypeError, ValueError):
        return por_defecto


@solo_cliente
def catalogo(request):
    productos = Producto.objects.filter(
        disponible=True, categoria__activa=True).select_related('categoria')
    busqueda = request.GET.get('q', '').strip()
    categoria = _entero(request.GET.get('categoria'))
    if busqueda:
        productos = productos.filter(nombre__icontains=busqueda)
    if categoria:
        productos = productos.filter(categoria_id=categoria)
    return render(request, 'cafeteria/catalogo.html', {
        'productos': productos, 'q': busqueda, 'categoria': categoria,
        'categorias': Categoria.objects.filter(activa=True),
    })


@solo_encargado
def inicio_encargado(request):
    return render(request, 'cafeteria/inicio_encargado.html')
