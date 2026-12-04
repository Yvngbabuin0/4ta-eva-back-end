"""Carrito guardado en la sesión como {"id_producto": cantidad}."""
from .models import Producto
from .permisos import es_barista
from .services import MAXIMO_UNIDADES, ErrorPedido

CLAVE = 'carrito'


def leer(request):
    return dict(request.session.get(CLAVE, {}))


def _guardar(request, carrito):
    request.session[CLAVE] = carrito


def fijar_cantidad(request, producto, cantidad):
    if cantidad < 1:
        raise ErrorPedido('La cantidad debe ser al menos 1.')
    if not (producto.disponible and producto.categoria.activa):
        raise ErrorPedido(f'«{producto.nombre}» no está disponible.')
    if producto.stock == 0:
        raise ErrorPedido(f'«{producto.nombre}» está agotado.')
    if cantidad > producto.stock:
        raise ErrorPedido(f'Solo quedan {producto.stock} unidades de «{producto.nombre}».')
    carrito = leer(request)
    carrito[str(producto.pk)] = cantidad
    if sum(carrito.values()) > MAXIMO_UNIDADES:
        raise ErrorPedido(f'Un pedido no puede tener más de {MAXIMO_UNIDADES} unidades.')
    _guardar(request, carrito)


def agregar(request, producto, cantidad):
    if cantidad < 1:
        raise ErrorPedido('La cantidad debe ser al menos 1.')
    fijar_cantidad(request, producto, leer(request).get(str(producto.pk), 0) + cantidad)


def quitar(request, producto_id):
    carrito = leer(request)
    carrito.pop(str(producto_id), None)
    _guardar(request, carrito)


def vaciar(request):
    request.session.pop(CLAVE, None)


def lineas(request):
    """Líneas del carrito con el precio vigente. Descarta productos que ya no existen."""
    carrito = leer(request)
    productos = {str(p.pk): p for p in Producto.objects.filter(pk__in=carrito)}
    for clave in set(carrito) - set(productos):
        quitar(request, clave)
    return [
        {'producto': productos[clave], 'cantidad': cantidad,
         'subtotal': productos[clave].precio * cantidad}
        for clave, cantidad in carrito.items() if clave in productos
    ]


def contador_carrito(request):
    session = getattr(request, 'session', None)
    usuario = getattr(request, 'user', None)
    return {'unidades_carrito': sum(session.get(CLAVE, {}).values()) if session else 0,
            'es_barista': bool(usuario and es_barista(usuario))}
