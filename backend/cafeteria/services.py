"""Reglas de negocio de los pedidos. No dependen de las vistas."""
from datetime import datetime, time, timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import DetallePedido, Pedido, Producto

MAXIMO_UNIDADES = 10
APERTURA = time(8, 0)
CIERRE = time(18, 0)
ANTICIPACION = timedelta(minutes=20)


class ErrorPedido(Exception):
    """Una regla de negocio impide la operación. El mensaje se muestra al usuario."""


def validar_hora_retiro(hora):
    if not APERTURA <= hora <= CIERRE:
        raise ErrorPedido('La hora de retiro debe estar entre las 08:00 y las 18:00.')
    ahora = timezone.localtime().replace(tzinfo=None)
    if datetime.combine(ahora.date(), hora) < ahora + ANTICIPACION:
        raise ErrorPedido('La hora de retiro debe ser al menos 20 minutos después de la hora actual.')


@transaction.atomic
def crear_pedido(cliente, hora_retiro, observacion, cantidades):
    """Crea el pedido completo o no crea nada. `cantidades` es {producto_id: cantidad}."""
    validar_hora_retiro(hora_retiro)
    if not cantidades:
        raise ErrorPedido('El pedido no tiene productos.')
    if any(cantidad < 1 for cantidad in cantidades.values()):
        raise ErrorPedido('Cada cantidad debe ser al menos 1.')
    if sum(cantidades.values()) > MAXIMO_UNIDADES:
        raise ErrorPedido(f'Un pedido no puede tener más de {MAXIMO_UNIDADES} unidades.')

    productos = {
        p.pk: p for p in Producto.objects.select_for_update()
        .select_related('categoria').filter(pk__in=cantidades)
    }
    problemas = []
    for producto_id, cantidad in cantidades.items():
        producto = productos.get(producto_id)
        if producto is None:
            problemas.append('Un producto del pedido ya no existe.')
        elif not (producto.disponible and producto.categoria.activa):
            problemas.append(f'«{producto.nombre}» ya no está disponible.')
        elif producto.stock < cantidad:
            problemas.append(
                f'No hay stock suficiente de «{producto.nombre}» (quedan {producto.stock}).')
    if problemas:
        raise ErrorPedido(' '.join(problemas))

    pedido = Pedido.objects.create(
        cliente=cliente, hora_retiro=hora_retiro, observacion=observacion)
    for producto_id, cantidad in cantidades.items():
        producto = productos[producto_id]
        # Descuento condicional: si otra compra se adelantó, no actualiza y se revierte todo.
        descontado = Producto.objects.filter(pk=producto_id, stock__gte=cantidad).update(
            stock=F('stock') - cantidad)
        if not descontado:
            raise ErrorPedido(f'No hay stock suficiente de «{producto.nombre}».')
        DetallePedido.objects.create(
            pedido=pedido, producto=producto, cantidad=cantidad,
            precio_unitario=producto.precio)
    pedido.recalcular_total()
    return pedido


def _cambiar_estado(pedido, actual, nuevo):
    """Cambia el estado solo si en la base de datos sigue siendo `actual`."""
    if not Pedido.objects.filter(pk=pedido.pk, estado=actual).update(estado=nuevo):
        raise ErrorPedido('El pedido cambió de estado. Revisa la lista actualizada.')
    pedido.estado = nuevo


@transaction.atomic
def cancelar_pedido(pedido):
    if pedido.estado != Pedido.Estado.PENDIENTE:
        raise ErrorPedido('Solo se puede cancelar un pedido Pendiente.')
    _cambiar_estado(pedido, Pedido.Estado.PENDIENTE, Pedido.Estado.CANCELADO)
    for detalle in pedido.detalles.all():
        Producto.objects.filter(pk=detalle.producto_id).update(
            stock=F('stock') + detalle.cantidad)


def avanzar_pedido(pedido, nuevo_estado):
    if pedido.siguiente_estado is None or nuevo_estado != pedido.siguiente_estado:
        raise ErrorPedido('El pedido solo puede avanzar al estado siguiente.')
    _cambiar_estado(pedido, pedido.estado, nuevo_estado)
