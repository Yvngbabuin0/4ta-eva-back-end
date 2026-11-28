from datetime import time

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from .models import Categoria, DetallePedido, Pedido, Producto


class Modelos(TestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(nombre='Cafés')
        self.producto = Producto.objects.create(
            categoria=self.categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=20)
        cliente = User.objects.create_user('ana')
        self.pedido = Pedido.objects.create(cliente=cliente, hora_retiro=time(13, 0))
        self.detalle = DetallePedido.objects.create(
            pedido=self.pedido, producto=self.producto, cantidad=2, precio_unitario=2500)

    def assertDuplicado(self, modelo, **datos):
        with self.assertRaises(IntegrityError), transaction.atomic():
            modelo.objects.create(**datos)

    def test_subtotal_y_estado_inicial(self):
        self.assertEqual((self.detalle.subtotal, self.pedido.estado), (5000, 'PENDIENTE'))

    def test_restricciones_unicas(self):
        self.assertDuplicado(Categoria, nombre='Cafés')
        self.assertDuplicado(
            Producto, categoria=self.categoria, codigo='CAF-001', nombre='Otro',
            precio=500, stock=1)
        self.assertDuplicado(
            DetallePedido, pedido=self.pedido, producto=self.producto, cantidad=1,
            precio_unitario=2500)

    def test_no_se_borra_lo_que_esta_en_uso(self):
        for objeto in [self.categoria, self.producto]:
            with self.subTest(objeto=objeto), self.assertRaises(ProtectedError):
                objeto.delete()

    def test_borrar_un_pedido_borra_su_detalle(self):
        self.pedido.delete()
        self.assertFalse(DetallePedido.objects.exists())
