"""Reglas de negocio de los pedidos. No dependen de las vistas."""

MAXIMO_UNIDADES = 10


class ErrorPedido(Exception):
    """Una regla de negocio impide la operación. El mensaje se muestra al usuario."""
