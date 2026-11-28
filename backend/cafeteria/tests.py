from datetime import time

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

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


class Admin(TestCase):
    def setUp(self):
        categoria = Categoria.objects.create(nombre='Cafés')
        self.producto = Producto.objects.create(
            categoria=categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=20)
        self.admin = User.objects.create_superuser('admin')
        self.pedido = Pedido.objects.create(cliente=self.admin, hora_retiro=time(13, 0))
        self.detalle = DetallePedido.objects.create(
            pedido=self.pedido, producto=self.producto, cantidad=2, precio_unitario=2500)
        self.client.force_login(self.admin)

    def datos_pedido(self, *cantidades):
        """Datos del formulario de un pedido nuevo, con un detalle por cantidad."""
        datos = {
            'cliente': self.admin.pk, 'hora_retiro': '13:00', 'observacion': '',
            'detalles-TOTAL_FORMS': len(cantidades), 'detalles-INITIAL_FORMS': 0,
            'detalles-MIN_NUM_FORMS': 1, 'detalles-MAX_NUM_FORMS': 1000,
        }
        for i, cantidad in enumerate(cantidades):
            datos.update({
                f'detalles-{i}-producto': self.producto.pk,
                f'detalles-{i}-cantidad': cantidad,
                f'detalles-{i}-precio_unitario': 2500,
            })
        return datos

    def test_busqueda_filtros_y_edicion_cargan(self):
        objetos = [self.producto.categoria, self.producto, self.pedido, self.detalle]
        for objeto in objetos:
            nombre = f'admin:cafeteria_{objeto._meta.model_name}'
            with self.subTest(nombre=nombre):
                lista = self.client.get(reverse(f'{nombre}_changelist'), {'q': 'a'})
                self.assertEqual(lista.status_code, 200)
                self.assertTrue(lista.context['cl'].has_filters)
                edicion = self.client.get(reverse(f'{nombre}_change', args=[objeto.pk]))
                self.assertEqual(edicion.status_code, 200)

    def test_el_detalle_se_ve_dentro_del_pedido(self):
        respuesta = self.client.get(
            reverse('admin:cafeteria_pedido_change', args=[self.pedido.pk]))
        self.assertContains(respuesta, 'detalles-0-producto')

    def test_pedido_nuevo_calcula_el_total(self):
        self.client.post(reverse('admin:cafeteria_pedido_add'), self.datos_pedido(3))
        self.assertEqual(Pedido.objects.exclude(pk=self.pedido.pk).get().total, 7500)

    def test_pedido_sin_detalle_se_rechaza(self):
        respuesta = self.client.post(
            reverse('admin:cafeteria_pedido_add'), self.datos_pedido())
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Pedido.objects.count(), 1)

    def test_editar_un_detalle_actualiza_el_total(self):
        self.client.post(
            reverse('admin:cafeteria_detallepedido_change', args=[self.detalle.pk]),
            {'cantidad': 4, 'precio_unitario': 2500})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.total, 10000)

    def test_borrar_un_pedido_borra_su_detalle(self):
        self.client.post(
            reverse('admin:cafeteria_pedido_delete', args=[self.pedido.pk]), {'post': 'yes'})
        self.assertFalse(Pedido.objects.exists())
        self.assertFalse(DetallePedido.objects.exists())
