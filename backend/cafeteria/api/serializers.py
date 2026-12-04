from django.contrib.auth.models import User
from rest_framework import serializers

from .. import services
from ..models import Categoria, DetallePedido, Pedido, Producto
from ..permisos import es_barista


class UsuarioActualSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source='first_name', read_only=True)
    rol = serializers.SerializerMethodField()

    class Meta:
        model = User
        # Lista explícita: nunca se exponen la contraseña ni los permisos.
        fields = ['id', 'username', 'nombre', 'rol']
        read_only_fields = ['id', 'username']

    def get_rol(self, usuario):
        if usuario.is_staff:
            return 'encargado'
        return 'barista' if es_barista(usuario) else 'cliente'


class CategoriaSerializer(serializers.ModelSerializer):
    # Los largos y el nombre único se validan a partir del modelo.
    class Meta:
        model = Categoria
        fields = ['id', 'nombre', 'descripcion', 'activa']


class ProductoSerializer(serializers.ModelSerializer):
    # El formato del código, el rango del precio y el código único vienen del modelo.
    categoria_nombre = serializers.CharField(source='categoria.nombre', read_only=True)

    class Meta:
        model = Producto
        fields = ['id', 'categoria', 'categoria_nombre', 'codigo', 'nombre', 'precio',
                  'stock', 'disponible', 'creado']
        read_only_fields = ['creado']


class FiltrosDeProductoSerializer(serializers.Serializer):
    """Valida los parámetros de consulta de la lista de productos."""
    q = serializers.CharField(required=False)
    # El máximo evita que un número enorme haga fallar la consulta.
    categoria = serializers.IntegerField(required=False, min_value=1, max_value=2**31 - 1)
    # Se usa una elección: un BooleanField tomaría el parámetro ausente como falso.
    disponible = serializers.ChoiceField(
        choices=['true', 'false'], required=False,
        error_messages={'invalid_choice': 'Usa «true» o «false».'})


class DetallePedidoSerializer(serializers.ModelSerializer):
    producto_nombre = serializers.CharField(source='producto.nombre', read_only=True)

    class Meta:
        model = DetallePedido
        fields = ['producto', 'producto_nombre', 'cantidad', 'precio_unitario', 'subtotal']


class PedidoSerializer(serializers.ModelSerializer):
    """Respuesta con el pedido completo. Solo lectura."""
    cliente = serializers.CharField(source='cliente.username')
    cliente_nombre = serializers.CharField(source='cliente.first_name')
    estado_nombre = serializers.CharField(source='get_estado_display')
    # Estado al que puede avanzar el pedido; null si ya no avanza.
    siguiente_estado = serializers.CharField(allow_null=True)
    detalles = DetallePedidoSerializer(many=True)

    class Meta:
        model = Pedido
        fields = ['id', 'cliente', 'cliente_nombre', 'fecha', 'hora_retiro', 'estado',
                  'estado_nombre', 'siguiente_estado', 'total', 'observacion', 'detalles']
        read_only_fields = fields


class LineaDePedidoSerializer(serializers.Serializer):
    producto = serializers.PrimaryKeyRelatedField(queryset=Producto.objects.all())
    cantidad = serializers.IntegerField(min_value=1, max_value=services.MAXIMO_UNIDADES)


class CrearPedidoSerializer(serializers.Serializer):
    """Datos que envía el cliente. Cliente, precios, total y estado los pone el servidor."""
    hora_retiro = serializers.TimeField()
    observacion = serializers.CharField(required=False, allow_blank=True, max_length=500)
    productos = LineaDePedidoSerializer(many=True, allow_empty=False)

    def validate_hora_retiro(self, hora):
        try:
            services.validar_hora_retiro(hora)
        except services.ErrorPedido as error:
            raise serializers.ValidationError(str(error))
        return hora

    def validate_productos(self, lineas):
        ids = [linea['producto'].pk for linea in lineas]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError(
                'Cada producto debe aparecer una sola vez; indica su cantidad total.')
        if sum(linea['cantidad'] for linea in lineas) > services.MAXIMO_UNIDADES:
            raise serializers.ValidationError(
                f'Un pedido no puede tener más de {services.MAXIMO_UNIDADES} unidades.')
        return lineas


class FiltroDeEstadoSerializer(serializers.Serializer):
    estado = serializers.ChoiceField(choices=Pedido.Estado.values, required=False)


class AvanzarPedidoSerializer(serializers.Serializer):
    """Estado al que el encargado quiere avanzar; debe ser el siguiente del pedido."""
    estado = serializers.ChoiceField(choices=Pedido.Estado.values)
