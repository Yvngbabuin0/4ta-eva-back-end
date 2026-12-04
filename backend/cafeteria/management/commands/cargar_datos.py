import os

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cafeteria.models import Categoria, Producto

# nombre: (descripción, [(nombre, precio, stock, disponible)])
CATALOGO = {
    'Cafés': ('Café de grano preparado al momento', [
        ('Espresso', 1500, 30, True),
        ('Americano', 1800, 30, True),
        ('Cappuccino', 2500, 25, True),
        ('Latte', 2600, 25, True),
        ('Mocaccino', 2900, 0, True),  # sin stock
    ]),
    'Bebidas frías': ('Para acompañar el recreo', [
        ('Jugo de naranja', 2200, 15, True),
        ('Limonada menta jengibre', 2400, 15, True),
        ('Agua mineral', 1000, 40, True),
        ('Té helado', 1700, 20, True),
        ('Frapé de café', 3200, 10, False),  # no disponible
    ]),
    'Pastelería': ('Dulces del día', [
        ('Medialuna', 1200, 20, True),
        ('Muffin de arándanos', 1800, 12, True),
        ('Brownie', 1900, 12, True),
        ('Kuchen de manzana', 2500, 8, True),
        ('Galleta de avena', 900, 30, True),
    ]),
    'Sándwiches': ('Preparados en el día', [
        ('Ave palta', 3500, 10, True),
        ('Jamón queso', 2800, 14, True),
        ('Barros Jarpa', 3200, 10, True),
        ('Vegetariano', 3300, 6, True),
        ('Churrasco italiano', 4500, 5, True),
    ]),
}

# usuario, nombre, rol (el barista no es staff: se reconoce por su grupo)
USUARIOS = [
    ('encargado', 'Elena', 'encargado'),
    ('barista', 'Francisco', 'barista'),
    ('cliente1', 'Camila', 'cliente'),
    ('cliente2', 'Diego', 'cliente'),
]


class Command(BaseCommand):
    help = 'Carga los datos de prueba. Se puede ejecutar varias veces sin duplicarlos.'

    @transaction.atomic
    def handle(self, *args, **options):
        password = os.environ.get('DEMO_PASSWORD')
        if not password:
            raise CommandError('Define DEMO_PASSWORD en el archivo .env.')

        numero = 0
        for nombre_categoria, (descripcion, productos) in CATALOGO.items():
            categoria, _ = Categoria.objects.get_or_create(
                nombre=nombre_categoria, defaults={'descripcion': descripcion})
            for nombre, precio, stock, disponible in productos:
                numero += 1
                Producto.objects.get_or_create(codigo=f'CAF-{numero:03d}', defaults={
                    'categoria': categoria, 'nombre': nombre, 'precio': precio,
                    'stock': stock, 'disponible': disponible,
                })

        grupo_barista, _ = Group.objects.get_or_create(name='barista')
        for username, nombre, rol in USUARIOS:
            usuario, creado = User.objects.get_or_create(username=username, defaults={
                'first_name': nombre, 'is_staff': rol == 'encargado',
                'email': f'{username}@fiores.test',
            })
            if creado:
                usuario.set_password(password)
                usuario.save()
            if rol == 'barista':
                usuario.groups.add(grupo_barista)

        self.stdout.write(self.style.SUCCESS('Datos de prueba cargados.'))
