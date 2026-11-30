from django.contrib.auth.models import User
from rest_framework import serializers

from ..models import Categoria, Producto


class UsuarioActualSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source='first_name', read_only=True)
    rol = serializers.SerializerMethodField()

    class Meta:
        model = User
        # Lista explícita: nunca se exponen la contraseña ni los permisos.
        fields = ['id', 'username', 'nombre', 'rol']
        read_only_fields = ['id', 'username']

    def get_rol(self, usuario):
        return 'encargado' if usuario.is_staff else 'cliente'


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
