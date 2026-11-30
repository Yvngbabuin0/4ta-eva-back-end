from django.contrib.auth.models import User
from rest_framework import serializers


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
