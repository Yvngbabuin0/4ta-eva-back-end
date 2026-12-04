import json
import os
import subprocess
import sys
from datetime import datetime, time, timedelta
from io import StringIO
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from rest_framework.request import Request
from rest_framework.settings import api_settings
from rest_framework.test import APIRequestFactory
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from . import services
from .models import Categoria, DetallePedido, Pedido, Producto
from .templatetags.formato import clp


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


@patch.dict('os.environ', {'DEMO_PASSWORD': 'solo-para-pruebas'})
class DatosDePrueba(TestCase):
    def cargar(self):
        call_command('cargar_datos', verbosity=0, stdout=StringIO())

    def test_carga_lo_que_pide_el_requerimiento(self):
        self.cargar()
        self.assertEqual(Categoria.objects.count(), 4)
        self.assertEqual(Producto.objects.count(), 20)
        self.assertTrue(Producto.objects.filter(stock=0).exists())
        self.assertTrue(Producto.objects.filter(disponible=False).exists())
        self.assertEqual(
            sorted(User.objects.values_list('username', 'is_staff')),
            [('barista', False), ('cliente1', False), ('cliente2', False),
             ('encargado', True)])
        self.assertTrue(User.objects.get(username='barista').groups.filter(name='barista').exists())
        self.assertTrue(User.objects.get(username='cliente1').check_password('solo-para-pruebas'))

    def test_los_productos_cumplen_las_validaciones(self):
        self.cargar()
        for producto in Producto.objects.all():
            producto.full_clean()

    def test_se_puede_repetir_sin_duplicar_ni_pisar_cambios(self):
        self.cargar()
        Producto.objects.filter(codigo='CAF-001').update(stock=7)
        self.cargar()
        self.assertEqual((Categoria.objects.count(), Producto.objects.count(),
                          User.objects.count()), (4, 20, 4))
        self.assertEqual(Producto.objects.get(codigo='CAF-001').stock, 7)

    def test_sin_contrasena_no_carga_nada(self):
        with patch.dict('os.environ', {'DEMO_PASSWORD': ''}):
            with self.assertRaisesMessage(CommandError, 'DEMO_PASSWORD'):
                self.cargar()
        self.assertFalse(Categoria.objects.exists() or User.objects.exists())


INGRESO = datetime(2026, 11, 27, 12, 0, tzinfo=ZoneInfo('America/Santiago'))


class Sesion(TestCase):
    def setUp(self):
        User.objects.create_user('ana', password='clave-de-prueba')

    def ingresar(self, clave='clave-de-prueba'):
        return self.client.post(reverse('login'), {'username': 'ana', 'password': clave})

    def reloj(self, momento):
        return patch('django.utils.timezone.now', return_value=momento)

    def test_sin_sesion_redirige_al_ingreso(self):
        self.assertRedirects(self.client.get(reverse('inicio')), '/ingresar/?next=/')

    def test_ingreso_correcto(self):
        self.assertRedirects(
            self.ingresar(), reverse('inicio'), fetch_redirect_response=False)

    def test_credenciales_incorrectas_muestran_un_error(self):
        respuesta = self.ingresar('otra')
        self.assertTrue(respuesta.context['form'].non_field_errors())
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_cerrar_sesion_requiere_post(self):
        self.ingresar()
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('logout')), reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_expira_30_minutos_despues_del_ingreso_aunque_se_use(self):
        with self.reloj(INGRESO):
            self.ingresar()
        with self.reloj(INGRESO + timedelta(minutes=20)):
            sesion = self.client.session
            sesion['actividad'] = True  # modificar la sesión no la alarga
            sesion.save()
            self.assertEqual(self.client.get(reverse('catalogo')).status_code, 200)
        with self.reloj(INGRESO + timedelta(minutes=29, seconds=59)):
            self.assertEqual(self.client.get(reverse('catalogo')).status_code, 200)
        with self.reloj(INGRESO + timedelta(minutes=30, seconds=1)):
            self.assertEqual(self.client.get(reverse('inicio')).status_code, 302)


class Roles(TestCase):
    def setUp(self):
        self.cliente = User.objects.create_user('ana')
        self.encargado = User.objects.create_user('jefa', is_staff=True)

    def casos(self):
        return [
            (self.cliente, 'Cliente', 'catalogo', 'pedidos_dia'),
            (self.encargado, 'Encargado', 'pedidos_dia', 'catalogo'),
        ]

    def test_cada_rol_llega_a_su_inicio(self):
        for usuario, _, propia, _ in self.casos():
            with self.subTest(usuario=usuario):
                self.client.force_login(usuario)
                self.assertRedirects(self.client.get(reverse('inicio')), reverse(propia))

    def test_el_menu_muestra_usuario_y_rol_sin_enlaces_ajenos(self):
        for usuario, rol, propia, ajena in self.casos():
            with self.subTest(usuario=usuario):
                self.client.force_login(usuario)
                respuesta = self.client.get(reverse(propia))
                self.assertContains(respuesta, f'{usuario.username} · {rol}')
                self.assertContains(respuesta, f'href="{reverse(propia)}"')
                self.assertNotContains(respuesta, f'href="{reverse(ajena)}"')

    def test_la_direccion_de_otro_rol_se_niega(self):
        for usuario, _, _, ajena in self.casos():
            with self.subTest(usuario=usuario):
                self.client.force_login(usuario)
                self.assertContains(
                    self.client.get(reverse(ajena)), 'Acceso denegado', status_code=403)


class Catalogo(TestCase):
    def setUp(self):
        self.cafes = Categoria.objects.create(nombre='Cafés')
        self.dulces = Categoria.objects.create(nombre='Dulces')
        oculta = Categoria.objects.create(nombre='Temporada', activa=False)
        for codigo, nombre, categoria, extra in [
            ('CAF-001', 'Latte', self.cafes, {}),
            ('CAF-002', 'Brownie', self.dulces, {}),
            ('CAF-003', 'Mocaccino', self.cafes, {'stock': 0}),
            ('CAF-004', 'Frapé', self.cafes, {'disponible': False}),
            ('CAF-005', 'Pan de pascua', oculta, {}),
        ]:
            Producto.objects.create(
                codigo=codigo, nombre=nombre, categoria=categoria,
                **{'precio': 2500, 'stock': 5, **extra})
        self.client.force_login(User.objects.create_user('ana'))

    def nombres(self, **parametros):
        respuesta = self.client.get(reverse('catalogo'), parametros)
        self.assertEqual(respuesta.status_code, 200)
        return [p.nombre for p in respuesta.context['productos']]

    def test_solo_disponibles_de_categorias_activas(self):
        self.assertEqual(self.nombres(), ['Brownie', 'Latte', 'Mocaccino'])
        respuesta = self.client.get(reverse('catalogo'))
        self.assertNotContains(respuesta, 'Temporada')

    def test_busca_por_nombre_y_filtra_por_categoria(self):
        self.assertEqual(self.nombres(q='lat'), ['Latte'])
        self.assertEqual(self.nombres(categoria=self.dulces.pk), ['Brownie'])
        self.assertEqual(self.nombres(q='lat', categoria=self.dulces.pk), [])

    def test_un_filtro_invalido_no_rompe_la_pagina(self):
        self.assertEqual(len(self.nombres(categoria='abc')), 3)

    def test_marca_solo_el_producto_sin_stock(self):
        self.assertContains(self.client.get(reverse('catalogo')), 'Agotado', count=1)

    def test_precios_en_pesos_con_separador_de_miles(self):
        self.assertEqual(
            [clp(v) for v in (100, 1500, 20000, 1234567)],
            ['$100', '$1.500', '$20.000', '$1.234.567'])
        self.assertContains(self.client.get(reverse('catalogo')), '$2.500')


class GestionCategorias(TestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(nombre='Cafés')
        self.client.force_login(User.objects.create_user('jefa', is_staff=True))

    def url(self, accion, categoria=None):
        if accion in ('lista', 'crear'):
            return reverse(f'categoria_{accion}')
        return reverse(f'categoria_{accion}', args=[(categoria or self.categoria).pk])

    def test_listar_y_ver_detalle(self):
        self.assertContains(self.client.get(self.url('lista')), 'Cafés')
        self.assertContains(self.client.get(self.url('detalle')), 'Cafés')
        self.assertEqual(
            self.client.get(reverse('categoria_detalle', args=[999])).status_code, 404)

    def test_crear_y_editar_informan_el_resultado(self):
        datos = {'nombre': 'Dulces', 'descripcion': '', 'activa': 'on'}
        respuesta = self.client.post(self.url('crear'), datos, follow=True)
        self.assertContains(respuesta, 'Categoría «Dulces» creada.')
        nueva = Categoria.objects.get(nombre='Dulces')
        respuesta = self.client.post(
            self.url('editar', nueva), {**datos, 'nombre': 'Postres'}, follow=True)
        self.assertContains(respuesta, 'Categoría «Postres» actualizada.')
        nueva.refresh_from_db()
        self.assertEqual(nueva.nombre, 'Postres')

    def test_los_errores_se_muestran_en_el_formulario(self):
        for nombre in ['', 'Cafés', 'x' * 51]:
            with self.subTest(nombre=nombre):
                respuesta = self.client.post(self.url('crear'), {'nombre': nombre})
                self.assertEqual(respuesta.status_code, 200)
                self.assertIn('nombre', respuesta.context['form'].errors)
                self.assertContains(respuesta, 'errorlist')
        self.assertEqual(Categoria.objects.count(), 1)

    def test_solo_elimina_despues_de_confirmar(self):
        self.assertContains(self.client.get(self.url('eliminar')), '¿Seguro')
        self.assertTrue(Categoria.objects.exists())
        respuesta = self.client.post(self.url('eliminar'), follow=True)
        self.assertContains(respuesta, 'Se eliminó «Cafés».')
        self.assertFalse(Categoria.objects.exists())

    def test_con_productos_informa_y_no_elimina(self):
        Producto.objects.create(
            categoria=self.categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=1)
        respuesta = self.client.post(self.url('eliminar'), follow=True)
        self.assertContains(respuesta, 'porque tiene productos')
        self.assertTrue(Categoria.objects.exists())

    def test_un_cliente_no_puede_ver_ni_modificar(self):
        self.client.force_login(User.objects.create_user('ana'))
        for accion in ['lista', 'detalle', 'crear', 'editar', 'eliminar']:
            with self.subTest(accion=accion):
                self.assertEqual(self.client.get(self.url(accion)).status_code, 403)
                self.assertEqual(
                    self.client.post(self.url(accion), {'nombre': 'Otra'}).status_code, 403)
        self.assertEqual(list(Categoria.objects.values_list('nombre', flat=True)), ['Cafés'])


class GestionProductos(TestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(nombre='Cafés')
        self.producto = Producto.objects.create(
            categoria=self.categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=5)
        self.client.force_login(User.objects.create_user('jefa', is_staff=True))

    def url(self, accion):
        if accion in ('lista', 'crear'):
            return reverse(f'producto_{accion}')
        return reverse(f'producto_{accion}', args=[self.producto.pk])

    def datos(self, **cambios):
        return {'categoria': self.categoria.pk, 'codigo': 'CAF-002', 'nombre': 'Brownie',
                'precio': 1900, 'stock': 3, 'disponible': 'on', **cambios}

    def test_listar_y_ver_detalle(self):
        for accion in ['lista', 'detalle']:
            respuesta = self.client.get(self.url(accion))
            self.assertContains(respuesta, 'CAF-001')
            self.assertContains(respuesta, '$2.500')

    def test_crear_y_editar_informan_el_resultado(self):
        respuesta = self.client.post(self.url('crear'), self.datos(), follow=True)
        self.assertContains(respuesta, 'Producto «Brownie» creado.')
        respuesta = self.client.post(
            self.url('editar'), self.datos(codigo='CAF-001', nombre='Latte grande'), follow=True)
        self.assertContains(respuesta, 'Producto «Latte grande» actualizado.')
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.nombre, 'Latte grande')

    def test_valores_invalidos_muestran_el_error_en_su_campo(self):
        casos = [
            ('codigo', ['CAF-12', 'CAF-1234', 'caf-002', 'ABC-002', 'CAF-00A', 'CAF-001']),
            ('precio', [99, 20001, -100]),
            ('stock', [-1]),
        ]
        for campo, valores in casos:
            for valor in valores:
                with self.subTest(campo=campo, valor=valor):
                    respuesta = self.client.post(
                        self.url('crear'), self.datos(**{campo: valor}))
                    self.assertEqual(list(respuesta.context['form'].errors), [campo])
                    self.assertContains(respuesta, 'errorlist')
        self.assertEqual(Producto.objects.count(), 1)

    def test_acepta_los_limites(self):
        for codigo, precio in [('CAF-000', 100), ('CAF-999', 20000)]:
            self.client.post(self.url('crear'), self.datos(codigo=codigo, precio=precio, stock=0))
        self.assertEqual(Producto.objects.count(), 3)

    def test_solo_elimina_despues_de_confirmar(self):
        self.assertContains(self.client.get(self.url('eliminar')), '¿Seguro')
        self.assertTrue(Producto.objects.exists())
        respuesta = self.client.post(self.url('eliminar'), follow=True)
        self.assertContains(respuesta, 'Se eliminó')
        self.assertFalse(Producto.objects.exists())

    def test_en_un_pedido_informa_y_no_elimina(self):
        pedido = Pedido.objects.create(
            cliente=User.objects.create_user('ana'), hora_retiro=time(13, 0))
        DetallePedido.objects.create(
            pedido=pedido, producto=self.producto, cantidad=1, precio_unitario=2500)
        respuesta = self.client.post(self.url('eliminar'), follow=True)
        self.assertContains(respuesta, 'figura en algún pedido')
        self.assertTrue(Producto.objects.exists())

    def test_un_cliente_no_puede_ver_ni_modificar(self):
        self.client.force_login(User.objects.create_user('ana'))
        for accion in ['lista', 'detalle', 'crear', 'editar', 'eliminar']:
            with self.subTest(accion=accion):
                self.assertEqual(self.client.get(self.url(accion)).status_code, 403)
                self.assertEqual(
                    self.client.post(self.url(accion), self.datos()).status_code, 403)
        self.assertEqual(list(Producto.objects.values_list('nombre', flat=True)), ['Latte'])


class FiltrosDeProductos(TestCase):
    def setUp(self):
        self.cafes = Categoria.objects.create(nombre='Cafés')
        # En la gestión también se listan los productos de categorías inactivas.
        self.dulces = Categoria.objects.create(nombre='Dulces', activa=False)
        for codigo, nombre, categoria, disponible in [
            ('CAF-001', 'Latte', self.cafes, True),
            ('CAF-002', 'Latte vainilla', self.cafes, False),
            ('CAF-103', 'Brownie', self.dulces, True),
        ]:
            Producto.objects.create(
                codigo=codigo, nombre=nombre, categoria=categoria, precio=2500,
                stock=0, disponible=disponible)
        self.client.force_login(User.objects.create_user('jefa', is_staff=True))

    def codigos(self, **parametros):
        respuesta = self.client.get(reverse('producto_lista'), parametros)
        self.assertEqual(respuesta.status_code, 200)
        return sorted(p.codigo for p in respuesta.context['object_list'])

    def test_busca_por_nombre_o_codigo(self):
        self.assertEqual(self.codigos(q='latte'), ['CAF-001', 'CAF-002'])
        self.assertEqual(self.codigos(q='caf-103'), ['CAF-103'])
        self.assertEqual(self.codigos(q='  103  '), ['CAF-103'])

    def test_filtra_por_categoria(self):
        self.assertEqual(self.codigos(categoria=self.dulces.pk), ['CAF-103'])

    def test_filtra_por_disponibilidad(self):
        self.assertEqual(self.codigos(disponible='si'), ['CAF-001', 'CAF-103'])
        self.assertEqual(self.codigos(disponible='no'), ['CAF-002'])

    def test_combina_los_filtros_y_conserva_lo_elegido(self):
        parametros = {'q': 'latte', 'categoria': self.cafes.pk, 'disponible': 'no'}
        self.assertEqual(self.codigos(**parametros), ['CAF-002'])
        respuesta = self.client.get(reverse('producto_lista'), parametros)
        self.assertContains(respuesta, 'value="latte"')
        self.assertContains(respuesta, f'value="{self.cafes.pk}" selected')
        self.assertContains(respuesta, 'value="no" selected')

    def test_sin_resultados_lo_informa(self):
        respuesta = self.client.get(reverse('producto_lista'), {'q': 'zzz'})
        self.assertContains(respuesta, 'No hay productos que coincidan.')

    def test_filtros_invalidos_no_rompen_la_pagina(self):
        self.assertEqual(len(self.codigos(categoria='abc', disponible='quizas')), 3)


class Carrito(TestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(nombre='Cafés')
        self.latte = self.crear('CAF-001', 'Latte', stock=20)
        self.pan = self.crear('CAF-002', 'Medialuna', stock=3, precio=1200)
        self.client.force_login(User.objects.create_user('ana'))

    def crear(self, codigo, nombre, stock, precio=2500, **extra):
        return Producto.objects.create(
            categoria=extra.pop('categoria', self.categoria), codigo=codigo,
            nombre=nombre, precio=precio, stock=stock, **extra)

    def enviar(self, accion, producto=None, cantidad=None):
        args = [producto.pk] if producto else []
        datos = {} if cantidad is None else {'cantidad': cantidad}
        return self.client.post(reverse(f'carrito_{accion}', args=args), datos, follow=True)

    def carrito(self):
        return self.client.session.get('carrito', {})

    def test_agregar_acumula_y_calcula_el_total_sin_tocar_el_stock(self):
        self.enviar('agregar', self.latte, 2)
        self.enviar('agregar', self.latte, 1)
        self.enviar('agregar', self.pan, 1)
        self.assertEqual(self.carrito(), {str(self.latte.pk): 3, str(self.pan.pk): 1})
        respuesta = self.client.get(reverse('carrito'))
        self.assertEqual(respuesta.context['total'], 8700)
        self.assertContains(respuesta, '$8.700')
        self.latte.refresh_from_db()
        self.assertEqual(self.latte.stock, 20)

    def test_no_supera_el_stock(self):
        self.enviar('agregar', self.pan, 2)
        respuesta = self.enviar('agregar', self.pan, 2)
        self.assertContains(respuesta, 'Solo quedan 3 unidades')
        self.enviar('cambiar', self.pan, 4)
        self.assertEqual(self.carrito(), {str(self.pan.pk): 2})

    def test_no_supera_10_unidades_en_total(self):
        self.enviar('agregar', self.latte, 8)
        respuesta = self.enviar('agregar', self.pan, 3)
        self.assertContains(respuesta, 'más de 10 unidades')
        self.enviar('agregar', self.pan, 2)
        self.enviar('cambiar', self.latte, 9)
        self.assertEqual(self.carrito(), {str(self.latte.pk): 8, str(self.pan.pk): 2})

    def test_cambiar_quitar_y_vaciar_informan_el_resultado(self):
        self.enviar('agregar', self.latte, 1)
        self.enviar('agregar', self.pan, 1)
        self.assertContains(self.enviar('cambiar', self.latte, 5), 'Cantidad actualizada.')
        self.assertEqual(self.carrito()[str(self.latte.pk)], 5)
        self.assertContains(self.enviar('quitar', self.pan), 'Producto quitado')
        self.assertEqual(self.carrito(), {str(self.latte.pk): 5})
        self.assertContains(self.enviar('vaciar'), 'Carrito vaciado.')
        self.assertEqual(self.carrito(), {})

    def test_rechaza_cantidades_invalidas(self):
        for cantidad in [0, -2, 'abc', '']:
            with self.subTest(cantidad=cantidad):
                respuesta = self.enviar('agregar', self.latte, cantidad)
                self.assertContains(respuesta, 'al menos 1')
        self.assertEqual(self.carrito(), {})

    def test_no_agrega_agotados_ni_no_disponibles(self):
        inactiva = Categoria.objects.create(nombre='Temporada', activa=False)
        productos = [
            self.crear('CAF-003', 'Agotado', stock=0),
            self.crear('CAF-004', 'Oculto', stock=5, disponible=False),
            self.crear('CAF-005', 'De temporada', stock=5, categoria=inactiva),
        ]
        for producto in productos:
            with self.subTest(producto=producto.nombre):
                self.enviar('agregar', producto, 1)
                self.assertEqual(self.carrito(), {})
        respuesta = self.client.get(reverse('catalogo'))
        self.assertNotContains(respuesta, reverse('carrito_agregar', args=[productos[0].pk]))
        self.assertContains(respuesta, reverse('carrito_agregar', args=[self.latte.pk]))

    def test_el_menu_muestra_las_unidades(self):
        self.assertContains(self.client.get(reverse('catalogo')), 'Carrito (0)')
        self.enviar('agregar', self.latte, 4)
        for pagina in ['catalogo', 'carrito']:
            self.assertContains(self.client.get(reverse(pagina)), 'Carrito (4)')

    def test_un_producto_eliminado_sale_del_carrito(self):
        self.enviar('agregar', self.pan, 2)
        self.pan.delete()
        respuesta = self.client.get(reverse('carrito'))
        self.assertContains(respuesta, 'Tu carrito está vacío.')
        self.assertContains(respuesta, 'Carrito (0)')

    def test_no_se_modifica_con_un_enlace(self):
        for accion, args in [('agregar', [self.latte.pk]), ('cambiar', [self.latte.pk]),
                             ('quitar', [self.latte.pk]), ('vaciar', [])]:
            with self.subTest(accion=accion):
                url = reverse(f'carrito_{accion}', args=args)
                self.assertEqual(self.client.get(url).status_code, 405)

    def test_el_encargado_no_tiene_carrito(self):
        self.client.force_login(User.objects.create_user('jefa', is_staff=True))
        self.assertEqual(self.client.get(reverse('carrito')).status_code, 403)
        url = reverse('carrito_agregar', args=[self.latte.pk])
        self.assertEqual(self.client.post(url, {'cantidad': 1}).status_code, 403)


class ConfirmacionDePedido(TestCase):
    """Todas las pruebas ocurren a las 12:00, hora de Chile."""

    def setUp(self):
        reloj = patch('django.utils.timezone.now', return_value=INGRESO)
        reloj.start()
        self.addCleanup(reloj.stop)
        self.categoria = Categoria.objects.create(nombre='Cafés')
        self.latte = Producto.objects.create(
            categoria=self.categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=20)
        self.pan = Producto.objects.create(
            categoria=self.categoria, codigo='CAF-002', nombre='Medialuna', precio=1200, stock=3)
        self.cliente = User.objects.create_user('ana')
        self.client.force_login(self.cliente)

    def llenar_carrito(self, **cantidades):
        for nombre, cantidad in cantidades.items():
            self.client.post(
                reverse('carrito_agregar', args=[getattr(self, nombre).pk]),
                {'cantidad': cantidad})

    def confirmar(self, hora='13:00', observacion=''):
        return self.client.post(
            reverse('carrito_confirmar'),
            {'hora_retiro': hora, 'observacion': observacion}, follow=True)

    def stock(self):
        return [Producto.objects.get(pk=p.pk).stock for p in (self.latte, self.pan)]

    def assertNoSeCreoNada(self):
        self.assertFalse(Pedido.objects.exists())
        self.assertFalse(DetallePedido.objects.exists())

    def test_crea_el_pedido_descuenta_stock_y_vacia_el_carrito(self):
        self.llenar_carrito(latte=2, pan=1)
        respuesta = self.confirmar(observacion='Sin azúcar')
        pedido = Pedido.objects.get()
        self.assertEqual(
            (pedido.cliente, pedido.estado, pedido.total, pedido.observacion, pedido.hora_retiro),
            (self.cliente, 'PENDIENTE', 6200, 'Sin azúcar', time(13, 0)))
        self.assertEqual(
            sorted(pedido.detalles.values_list('cantidad', 'precio_unitario', 'subtotal')),
            [(1, 1200, 1200), (2, 2500, 5000)])
        self.assertEqual(self.stock(), [18, 2])
        self.assertNotIn('carrito', self.client.session)
        self.assertContains(respuesta, f'Pedido #{pedido.pk} confirmado.')
        self.assertEqual(respuesta.redirect_chain, [(reverse('mis_pedidos'), 302)])
        self.assertContains(respuesta, 'Carrito (0)')

    def test_usa_el_precio_vigente_al_confirmar(self):
        self.llenar_carrito(latte=2)
        Producto.objects.filter(pk=self.latte.pk).update(precio=3000)
        self.confirmar()
        self.assertEqual(Pedido.objects.get().total, 6000)

    def test_sin_stock_no_se_crea_nada_e_informa_el_producto(self):
        self.llenar_carrito(latte=2, pan=3)
        Producto.objects.filter(pk=self.pan.pk).update(stock=1)
        respuesta = self.confirmar()
        self.assertContains(respuesta, 'No hay stock suficiente de «Medialuna»')
        self.assertNoSeCreoNada()
        self.assertEqual(self.stock(), [20, 1])
        self.assertEqual(sum(self.client.session['carrito'].values()), 5)

    def test_si_el_stock_cambia_durante_la_compra_se_revierte_todo(self):
        crear_original = Pedido.objects.create

        def otra_compra_se_adelanta(**datos):
            Producto.objects.filter(pk=self.pan.pk).update(stock=0)
            return crear_original(**datos)

        with patch.object(Pedido.objects, 'create', side_effect=otra_compra_se_adelanta):
            with self.assertRaisesMessage(services.ErrorPedido, 'Medialuna'):
                services.crear_pedido(
                    self.cliente, time(13, 0), '', {self.latte.pk: 2, self.pan.pk: 1})
        self.assertNoSeCreoNada()
        self.assertEqual(self.stock()[0], 20)

    def test_un_producto_que_dejo_de_estar_disponible_impide_confirmar(self):
        self.llenar_carrito(latte=1)
        Categoria.objects.filter(pk=self.categoria.pk).update(activa=False)
        self.assertContains(self.confirmar(), '«Latte» ya no está disponible.')
        self.assertNoSeCreoNada()

    def test_horas_de_retiro_rechazadas(self):
        self.llenar_carrito(latte=1)
        for hora in ['07:59', '18:01', '09:00', '12:00', '12:19', '', 'abc']:
            with self.subTest(hora=hora):
                respuesta = self.confirmar(hora)
                self.assertIn('hora_retiro', respuesta.context['form'].errors)
        self.assertNoSeCreoNada()
        self.assertEqual(self.stock(), [20, 3])

    def test_horas_de_retiro_en_los_limites(self):
        for hora in [time(12, 20), time(18, 0)]:
            with self.subTest(hora=hora):
                services.validar_hora_retiro(hora)

    def test_a_primera_hora_no_se_puede_retirar_antes_de_las_8(self):
        temprano = INGRESO.replace(hour=6)
        with patch('django.utils.timezone.now', return_value=temprano):
            with self.assertRaisesMessage(services.ErrorPedido, 'entre las 08:00 y las 18:00'):
                services.validar_hora_retiro(time(7, 59))
            services.validar_hora_retiro(time(8, 0))

    def test_las_reglas_se_cumplen_sin_pasar_por_la_pantalla(self):
        for cantidades in [{}, {self.latte.pk: 11}, {self.latte.pk: 8, self.pan.pk: 3},
                           {self.latte.pk: 0}, {999: 1}]:
            with self.subTest(cantidades=cantidades):
                with self.assertRaises(services.ErrorPedido):
                    services.crear_pedido(self.cliente, time(13, 0), '', cantidades)
        self.assertNoSeCreoNada()

    def test_admite_exactamente_10_unidades(self):
        services.crear_pedido(self.cliente, time(13, 0), '', {self.latte.pk: 10})
        self.assertEqual(Pedido.objects.get().total, 25000)

    def test_con_el_carrito_vacio_no_crea_un_pedido(self):
        self.confirmar()
        self.assertNoSeCreoNada()

    def test_solo_el_cliente_confirma_y_solo_por_post(self):
        self.assertEqual(self.client.get(reverse('carrito_confirmar')).status_code, 405)
        self.client.force_login(User.objects.create_user('jefa', is_staff=True))
        respuesta = self.client.post(reverse('carrito_confirmar'), {'hora_retiro': '13:00'})
        self.assertEqual(respuesta.status_code, 403)


class HistorialDelCliente(TestCase):
    def setUp(self):
        categoria = Categoria.objects.create(nombre='Cafés')
        self.latte = Producto.objects.create(
            categoria=categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=20)
        self.cliente = User.objects.create_user('ana')
        self.client.force_login(self.cliente)

    def pedido(self, cliente, observacion='', estado='PENDIENTE'):
        pedido = Pedido.objects.create(
            cliente=cliente, hora_retiro=time(13, 30), observacion=observacion, estado=estado)
        DetallePedido.objects.create(
            pedido=pedido, producto=self.latte, cantidad=3, precio_unitario=2500)
        pedido.recalcular_total()
        return pedido

    def historial(self):
        return self.client.get(reverse('mis_pedidos'))

    def test_muestra_estado_hora_detalle_total_y_observacion(self):
        pedido = self.pedido(self.cliente, 'Sin azúcar', 'LISTO')
        respuesta = self.historial()
        for texto in [f'Pedido #{pedido.pk}', 'Listo', '13:30', 'Latte', '$2.500',
                      '$7.500', 'Sin azúcar']:
            self.assertContains(respuesta, texto)

    def test_cada_cliente_ve_solo_sus_pedidos(self):
        propio = self.pedido(self.cliente, 'es mio')
        self.pedido(User.objects.create_user('beto'), 'es ajeno')
        respuesta = self.historial()
        self.assertEqual(list(respuesta.context['pedidos']), [propio])
        self.assertNotContains(respuesta, 'es ajeno')

    def test_conserva_el_precio_pagado(self):
        self.pedido(self.cliente)
        Producto.objects.filter(pk=self.latte.pk).update(precio=9000)
        respuesta = self.historial()
        self.assertContains(respuesta, '$7.500')
        self.assertNotContains(respuesta, '$9.000')

    def test_el_mas_reciente_aparece_primero(self):
        with patch('django.utils.timezone.now', return_value=INGRESO):
            antiguo = self.pedido(self.cliente)
        with patch('django.utils.timezone.now', return_value=INGRESO + timedelta(hours=1)):
            reciente = self.pedido(self.cliente)
        self.assertEqual(list(self.historial().context['pedidos']), [reciente, antiguo])

    def test_sin_pedidos_lo_informa(self):
        self.assertContains(self.historial(), 'Todavía no tienes pedidos.')

    def test_el_menu_enlaza_al_historial(self):
        self.assertContains(
            self.client.get(reverse('catalogo')), f'href="{reverse("mis_pedidos")}"')

    def test_el_encargado_no_entra_al_historial_de_clientes(self):
        self.client.force_login(User.objects.create_user('jefa', is_staff=True))
        self.assertEqual(self.historial().status_code, 403)


class Cancelacion(TestCase):
    def setUp(self):
        categoria = Categoria.objects.create(nombre='Cafés')
        # Stock que queda después de haber vendido el pedido: 3 lattes y 2 medialunas.
        self.latte = Producto.objects.create(
            categoria=categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=17)
        self.pan = Producto.objects.create(
            categoria=categoria, codigo='CAF-002', nombre='Medialuna', precio=1200, stock=0)
        self.cliente = User.objects.create_user('ana')
        self.pedido = Pedido.objects.create(cliente=self.cliente, hora_retiro=time(13, 0))
        for producto, cantidad in [(self.latte, 3), (self.pan, 2)]:
            DetallePedido.objects.create(
                pedido=self.pedido, producto=producto, cantidad=cantidad,
                precio_unitario=producto.precio)
        self.url = reverse('pedido_cancelar', args=[self.pedido.pk])
        self.client.force_login(self.cliente)

    def assertSituacion(self, estado, stock):
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, estado)
        self.assertEqual(
            [Producto.objects.get(pk=p.pk).stock for p in (self.latte, self.pan)], stock)

    def test_cancelar_repone_el_stock_e_informa(self):
        respuesta = self.client.post(self.url, follow=True)
        self.assertContains(respuesta, f'Pedido #{self.pedido.pk} cancelado.')
        self.assertContains(respuesta, 'Cancelado')
        self.assertSituacion('CANCELADO', [20, 2])

    def test_repetir_la_solicitud_no_repone_dos_veces(self):
        self.client.post(self.url)
        respuesta = self.client.post(self.url, follow=True)
        self.assertContains(respuesta, 'Solo se puede cancelar un pedido Pendiente.')
        self.assertSituacion('CANCELADO', [20, 2])

    def test_una_copia_desactualizada_no_repone_dos_veces(self):
        copia = Pedido.objects.get(pk=self.pedido.pk)
        services.cancelar_pedido(self.pedido)
        with self.assertRaises(services.ErrorPedido):
            services.cancelar_pedido(copia)
        self.assertSituacion('CANCELADO', [20, 2])

    def test_solo_se_cancela_un_pedido_pendiente(self):
        for estado in ['EN_PREPARACION', 'LISTO', 'ENTREGADO']:
            with self.subTest(estado=estado):
                Pedido.objects.filter(pk=self.pedido.pk).update(estado=estado)
                self.client.post(self.url)
                self.assertSituacion(estado, [17, 0])
                respuesta = self.client.get(reverse('mis_pedidos'))
                self.assertNotContains(respuesta, self.url)

    def test_el_boton_aparece_en_un_pedido_pendiente(self):
        self.assertContains(self.client.get(reverse('mis_pedidos')), self.url)

    def test_un_pedido_ajeno_responde_404_y_no_cambia(self):
        self.client.force_login(User.objects.create_user('beto'))
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertSituacion('PENDIENTE', [17, 0])

    def test_un_pedido_inexistente_responde_404(self):
        url = reverse('pedido_cancelar', args=[999])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_no_se_cancela_con_un_enlace(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertSituacion('PENDIENTE', [17, 0])

    def test_el_encargado_no_cancela_pedidos(self):
        self.client.force_login(User.objects.create_user('jefa', is_staff=True))
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.assertSituacion('PENDIENTE', [17, 0])


class PedidosDelEncargado(TestCase):
    """Todas las pruebas ocurren el 27/11 a las 12:00, hora de Chile."""

    def setUp(self):
        self.reloj(INGRESO).start()
        self.addCleanup(patch.stopall)
        categoria = Categoria.objects.create(nombre='Cafés')
        self.latte = Producto.objects.create(
            categoria=categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=20)
        self.cliente = User.objects.create_user('ana', first_name='Camila')
        self.pedido = self.crear_pedido()
        self.client.force_login(User.objects.create_user('jefa', is_staff=True))

    def reloj(self, momento):
        return patch('django.utils.timezone.now', return_value=momento)

    def crear_pedido(self, momento=INGRESO, **datos):
        with self.reloj(momento):
            pedido = Pedido.objects.create(
                cliente=self.cliente, **{'hora_retiro': time(13, 0), **datos})
        DetallePedido.objects.create(
            pedido=pedido, producto=self.latte, cantidad=2, precio_unitario=2500)
        pedido.recalcular_total()
        return pedido

    def listados(self, **parametros):
        respuesta = self.client.get(reverse('pedidos_dia'), parametros)
        self.assertEqual(respuesta.status_code, 200)
        return list(respuesta.context['pedidos'])

    def avanzar(self, estado, pedido=None):
        url = reverse('pedido_avanzar', args=[(pedido or self.pedido).pk])
        return self.client.post(url, {'estado': estado}, follow=True)

    def estado(self):
        self.pedido.refresh_from_db()
        return self.pedido.estado

    def test_muestra_el_detalle_de_cada_pedido(self):
        respuesta = self.client.get(reverse('pedidos_dia'))
        for texto in [f'Pedido #{self.pedido.pk}', 'Camila', '13:00', 'Latte', '$5.000',
                      'Pendiente', 'Pasar a En preparación']:
            self.assertContains(respuesta, texto)

    def test_solo_los_pedidos_de_hoy_en_hora_de_chile(self):
        # 23:30 del día anterior en Chile ya es "hoy" en UTC.
        self.crear_pedido(INGRESO - timedelta(hours=12, minutes=30))
        temprano = self.crear_pedido(INGRESO - timedelta(hours=11), hora_retiro=time(9, 0))
        tarde = self.crear_pedido(INGRESO + timedelta(hours=11), hora_retiro=time(17, 0))
        self.assertEqual(self.listados(), [temprano, self.pedido, tarde])

    def test_filtra_por_estado(self):
        listo = self.crear_pedido(estado='LISTO')
        self.assertEqual(self.listados(estado='LISTO'), [listo])
        self.assertEqual(self.listados(estado='PENDIENTE'), [self.pedido])
        self.assertEqual(self.listados(estado='ENTREGADO'), [])
        self.assertEqual(len(self.listados(estado='inventado')), 2)

    def test_avanza_en_orden_hasta_entregado(self):
        for estado, nombre in [('EN_PREPARACION', 'En preparación'), ('LISTO', 'Listo'),
                               ('ENTREGADO', 'Entregado')]:
            respuesta = self.avanzar(estado)
            self.assertContains(respuesta, f'ahora está: {nombre}.')
            self.assertEqual(self.estado(), estado)
        self.assertNotContains(
            self.client.get(reverse('pedidos_dia')),
            reverse('pedido_avanzar', args=[self.pedido.pk]))

    def test_no_salta_ni_retrocede_estados(self):
        casos = [
            ('PENDIENTE', ['LISTO', 'ENTREGADO', 'PENDIENTE', 'CANCELADO', 'x', '']),
            ('LISTO', ['PENDIENTE', 'EN_PREPARACION', 'LISTO', 'CANCELADO']),
            ('ENTREGADO', ['PENDIENTE', 'LISTO', 'ENTREGADO']),
            ('CANCELADO', ['PENDIENTE', 'EN_PREPARACION', 'LISTO', 'ENTREGADO']),
        ]
        for actual, destinos in casos:
            for destino in destinos:
                with self.subTest(actual=actual, destino=destino):
                    Pedido.objects.filter(pk=self.pedido.pk).update(estado=actual)
                    respuesta = self.avanzar(destino)
                    self.assertContains(respuesta, 'solo puede avanzar al estado siguiente')
                    self.assertEqual(self.estado(), actual)

    def test_repetir_la_solicitud_no_avanza_dos_estados(self):
        self.avanzar('EN_PREPARACION')
        self.avanzar('EN_PREPARACION')
        self.assertEqual(self.estado(), 'EN_PREPARACION')

    def test_una_copia_desactualizada_no_pisa_una_cancelacion(self):
        copia = Pedido.objects.get(pk=self.pedido.pk)
        services.cancelar_pedido(self.pedido)
        with self.assertRaisesMessage(services.ErrorPedido, 'cambió de estado'):
            services.avanzar_pedido(copia, 'EN_PREPARACION')
        self.assertEqual(self.estado(), 'CANCELADO')

    def test_no_avanza_pedidos_de_otro_dia(self):
        ayer = self.crear_pedido(INGRESO - timedelta(days=1))
        url = reverse('pedido_avanzar', args=[ayer.pk])
        self.assertEqual(self.client.post(url, {'estado': 'EN_PREPARACION'}).status_code, 404)

    def test_no_avanza_con_un_enlace(self):
        url = reverse('pedido_avanzar', args=[self.pedido.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.estado(), 'PENDIENTE')

    def test_un_cliente_no_ve_ni_avanza(self):
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse('pedidos_dia')).status_code, 403)
        self.assertEqual(self.avanzar('EN_PREPARACION').status_code, 403)
        self.assertEqual(self.estado(), 'PENDIENTE')


class ConfiguracionDeLaApi(TestCase):
    def test_la_raiz_esta_bajo_api_y_responde_json(self):
        token = AccessToken.for_user(User.objects.create_user('ana'))
        respuesta = self.client.get(
            '/api/', HTTP_ACCEPT='application/json', HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'application/json')
        self.assertEqual(respuesta.json(), {
            recurso: f'http://testserver/api/{recurso}/'
            for recurso in ['categorias', 'productos', 'pedidos', 'encargado/pedidos']})

    def test_una_ruta_inexistente_responde_404(self):
        self.assertEqual(self.client.get('/api/no-existe/').status_code, 404)

    def test_las_listas_se_paginan_de_a_10(self):
        for numero in range(23):
            Categoria.objects.create(nombre=f'Categoría {numero:02d}')
        paginas = []
        for pagina in [1, 2, 3]:
            paginador = api_settings.DEFAULT_PAGINATION_CLASS()
            solicitud = Request(APIRequestFactory().get('/api/', {'page': pagina}))
            elementos = paginador.paginate_queryset(Categoria.objects.all(), solicitud)
            datos = paginador.get_paginated_response([str(e) for e in elementos]).data
            self.assertEqual(datos['count'], 23)
            paginas.append(datos['results'])
        self.assertEqual([len(p) for p in paginas], [10, 10, 3])
        self.assertEqual(len({nombre for p in paginas for nombre in p}), 23)


class ConfiguracionPorEntorno(SimpleTestCase):
    """Carga la configuración en otro proceso, con las variables que se indiquen."""

    def cargar(self, **variables):
        codigo = (
            'import json; from config import settings as s; '
            'print(json.dumps({n: getattr(s, n) for n in '
            '["SECRET_KEY", "DEBUG", "ALLOWED_HOSTS", "CORS_ALLOWED_ORIGINS", '
            '"CSRF_TRUSTED_ORIGINS", "SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE"]} '
            '| {"base": {k: str(v) for k, v in s.DATABASES["default"].items()}}))'
        )
        # Las variables definidas aquí tienen prioridad sobre el archivo .env.
        entorno = {**os.environ, 'SECRET_KEY': 'clave-solo-de-prueba', 'DEBUG': '',
                   'ALLOWED_HOSTS': 'localhost', 'CORS_ALLOWED_ORIGINS': '',
                   'DATABASE_URL': '', 'CSRF_TRUSTED_ORIGINS': '',
                   'RENDER_EXTERNAL_HOSTNAME': '', **variables}
        salida = subprocess.run(
            [sys.executable, '-c', codigo], cwd=settings.BASE_DIR, env=entorno,
            capture_output=True, text=True, check=True).stdout
        return json.loads(salida)

    def test_lee_la_clave_la_depuracion_y_las_listas(self):
        s = self.cargar(
            SECRET_KEY='otra-clave', DEBUG='True', ALLOWED_HOSTS='a.example, b.example,',
            CORS_ALLOWED_ORIGINS='https://front.example, http://localhost:5173')
        self.assertEqual(s['SECRET_KEY'], 'otra-clave')
        self.assertIs(s['DEBUG'], True)
        self.assertEqual(s['ALLOWED_HOSTS'], ['a.example', 'b.example'])
        self.assertEqual(
            s['CORS_ALLOWED_ORIGINS'], ['https://front.example', 'http://localhost:5173'])

    def test_por_defecto_es_seguro(self):
        s = self.cargar()
        self.assertIs(s['DEBUG'], False)
        self.assertEqual(s['CORS_ALLOWED_ORIGINS'], [])

    def test_en_render_agrega_su_dominio(self):
        s = self.cargar(RENDER_EXTERNAL_HOSTNAME='fiores-api.onrender.com')
        self.assertEqual(s['ALLOWED_HOSTS'], ['localhost', 'fiores-api.onrender.com'])
        self.assertEqual(s['CSRF_TRUSTED_ORIGINS'], ['https://fiores-api.onrender.com'])

    def test_sin_depuracion_las_cookies_son_seguras(self):
        produccion = self.cargar(DEBUG='False')
        desarrollo = self.cargar(DEBUG='True')
        for nombre in ['SESSION_COOKIE_SECURE', 'CSRF_COOKIE_SECURE']:
            self.assertIs(produccion[nombre], True)
            self.assertIs(desarrollo[nombre], False)

    def test_sin_database_url_usa_sqlite(self):
        base = self.cargar()['base']
        self.assertEqual(base['ENGINE'], 'django.db.backends.sqlite3')
        self.assertTrue(base['NAME'].endswith('db.sqlite3'))

    def test_con_database_url_usa_postgresql(self):
        base = self.cargar(DATABASE_URL=(
            'postgresql://usuario:ficticia@servidor.example:5432/cafeteria?sslmode=require'))['base']
        self.assertEqual(base['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual(
            [base[k] for k in ('NAME', 'USER', 'PASSWORD', 'HOST', 'PORT')],
            ['cafeteria', 'usuario', 'ficticia', 'servidor.example', '5432'])
        self.assertIn('require', base['OPTIONS'])


@override_settings(CORS_ALLOWED_ORIGINS=['https://front.example'])
class Cors(TestCase):
    PERMITIDO = 'Access-Control-Allow-Origin'

    def test_permite_el_origen_configurado(self):
        respuesta = self.client.get('/api/', HTTP_ORIGIN='https://front.example')
        self.assertEqual(respuesta.headers[self.PERMITIDO], 'https://front.example')

    def test_no_permite_otros_origenes(self):
        respuesta = self.client.get('/api/', HTTP_ORIGIN='https://otro.example')
        self.assertNotIn(self.PERMITIDO, respuesta.headers)

    def test_la_consulta_previa_admite_el_encabezado_del_token(self):
        respuesta = self.client.options(
            '/api/', HTTP_ORIGIN='https://front.example',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='authorization,content-type')
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('authorization', respuesta.headers['Access-Control-Allow-Headers'])
        self.assertIn('POST', respuesta.headers['Access-Control-Allow-Methods'])

    def test_solo_se_aplica_a_la_api(self):
        respuesta = self.client.get('/ingresar/', HTTP_ORIGIN='https://front.example')
        self.assertNotIn(self.PERMITIDO, respuesta.headers)


class AutenticacionJwt(TestCase):
    CLAVE = 'clave-de-prueba'

    def setUp(self):
        self.usuario = User.objects.create_user('ana', password=self.CLAVE)

    def ingresar(self, usuario='ana', clave=CLAVE):
        return self.client.post(
            reverse('api_login'), {'username': usuario, 'password': clave},
            content_type='application/json')

    def renovar(self, token):
        return self.client.post(
            reverse('api_refresh'), {'refresh': str(token)}, content_type='application/json')

    def pedir_raiz(self, token=None, tipo='Bearer'):
        extra = {'HTTP_AUTHORIZATION': f'{tipo} {token}'} if token is not None else {}
        return self.client.get('/api/', HTTP_ACCEPT='application/json', **extra)

    def test_el_ingreso_entrega_token_de_acceso_y_de_refresco(self):
        respuesta = self.ingresar()
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(set(respuesta.json()), {'access', 'refresh'})
        self.assertEqual(self.pedir_raiz(respuesta.json()['access']).status_code, 200)

    def test_credenciales_incorrectas_responden_401_sin_tokens(self):
        for usuario, clave in [('ana', 'otra'), ('nadie', self.CLAVE)]:
            with self.subTest(usuario=usuario):
                respuesta = self.ingresar(usuario, clave)
                self.assertEqual(respuesta.status_code, 401)
                self.assertNotIn('access', respuesta.json())

    def test_un_usuario_desactivado_no_ingresa_ni_usa_su_token(self):
        tokens = self.ingresar().json()
        User.objects.filter(pk=self.usuario.pk).update(is_active=False)
        self.assertEqual(self.ingresar().status_code, 401)
        self.assertEqual(self.pedir_raiz(tokens['access']).status_code, 401)
        self.assertEqual(self.renovar(tokens['refresh']).status_code, 401)

    def test_faltan_datos_responde_400_indicando_el_campo(self):
        respuesta = self.client.post(reverse('api_login'), {}, content_type='application/json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(set(respuesta.json()), {'username', 'password'})

    def test_el_token_de_acceso_dura_30_minutos_y_el_de_refresco_un_dia(self):
        tokens = self.ingresar().json()
        for clase, nombre, segundos in [(AccessToken, 'access', 30 * 60),
                                        (RefreshToken, 'refresh', 24 * 60 * 60)]:
            datos = clase(tokens[nombre])
            self.assertEqual(datos['exp'] - datos['iat'], segundos)

    def test_refrescar_entrega_solo_un_nuevo_token_de_acceso(self):
        tokens = self.ingresar().json()
        respuesta = self.renovar(tokens['refresh'])
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(set(respuesta.json()), {'access'})
        self.assertEqual(self.pedir_raiz(respuesta.json()['access']).status_code, 200)

    def test_no_refresca_con_un_token_vencido_alterado_o_de_acceso(self):
        vencido = RefreshToken.for_user(self.usuario)
        vencido.set_exp(lifetime=-timedelta(seconds=1))
        valido = str(RefreshToken.for_user(self.usuario))
        for caso, token in [('vencido', vencido), ('alterado', valido[:-4] + 'abcd'),
                            ('de acceso', AccessToken.for_user(self.usuario)),
                            ('texto', 'no-es-un-token')]:
            with self.subTest(caso=caso):
                self.assertEqual(self.renovar(token).status_code, 401)

    def test_sin_un_token_de_acceso_valido_responde_401(self):
        vencido = AccessToken.for_user(self.usuario)
        vencido.set_exp(lifetime=-timedelta(seconds=1))
        valido = str(AccessToken.for_user(self.usuario))
        casos = [
            ('sin token', None, 'Bearer'), ('vencido', vencido, 'Bearer'),
            ('alterado', valido[:-4] + 'abcd', 'Bearer'), ('texto', 'abc', 'Bearer'),
            ('de refresco', RefreshToken.for_user(self.usuario), 'Bearer'),
            ('otro tipo', valido, 'Token'),
        ]
        for caso, token, tipo in casos:
            with self.subTest(caso=caso):
                respuesta = self.pedir_raiz(token, tipo)
                self.assertEqual(respuesta.status_code, 401)
                self.assertIn('Bearer', respuesta.headers['WWW-Authenticate'])

    def test_la_sesion_de_las_paginas_no_da_acceso_a_la_api(self):
        self.client.login(username='ana', password=self.CLAVE)
        self.assertEqual(self.pedir_raiz().status_code, 401)

    def test_el_ingreso_funciona_aunque_se_envie_un_token_vencido(self):
        vencido = AccessToken.for_user(self.usuario)
        vencido.set_exp(lifetime=-timedelta(seconds=1))
        respuesta = self.client.post(
            reverse('api_login'), {'username': 'ana', 'password': self.CLAVE},
            content_type='application/json', HTTP_AUTHORIZATION=f'Bearer {vencido}')
        self.assertEqual(respuesta.status_code, 200)

    def test_el_ingreso_solo_acepta_post(self):
        self.assertEqual(self.client.get(reverse('api_login')).status_code, 405)


class UsuarioConectado(TestCase):
    def setUp(self):
        self.cliente = User.objects.create_user(
            'ana', password='clave-de-prueba', first_name='Camila', email='ana@fiores.test')
        self.encargado = User.objects.create_user('jefa', first_name='Elena', is_staff=True)

    def me(self, usuario=None, metodo='get', **datos):
        extra = {}
        if usuario:
            extra['HTTP_AUTHORIZATION'] = f'Bearer {AccessToken.for_user(usuario)}'
        if metodo != 'get':
            extra.update(data=datos, content_type='application/json')
        return getattr(self.client, metodo)(reverse('api_me'), **extra)

    def test_devuelve_el_usuario_y_su_rol_sin_datos_sensibles(self):
        for usuario, nombre, rol in [(self.cliente, 'Camila', 'cliente'),
                                     (self.encargado, 'Elena', 'encargado')]:
            with self.subTest(rol=rol):
                respuesta = self.me(usuario)
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(respuesta.json(), {
                    'id': usuario.pk, 'username': usuario.username,
                    'nombre': nombre, 'rol': rol})

    def test_funciona_con_el_token_que_entrega_el_ingreso(self):
        tokens = self.client.post(
            reverse('api_login'), {'username': 'ana', 'password': 'clave-de-prueba'},
            content_type='application/json').json()
        respuesta = self.client.get(
            reverse('api_me'), HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')
        self.assertEqual(respuesta.json()['username'], 'ana')

    def test_el_rol_sale_de_la_base_de_datos_y_no_del_token(self):
        token = AccessToken.for_user(self.cliente)
        User.objects.filter(pk=self.cliente.pk).update(is_staff=True)
        respuesta = self.client.get(reverse('api_me'), HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(respuesta.json()['rol'], 'encargado')

    def test_el_barista_tiene_rol_barista(self):
        barista = User.objects.create_user('paco', first_name='Francisco')
        barista.groups.add(Group.objects.create(name='barista'))
        respuesta = self.me(barista)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()['rol'], 'barista')

    def test_sin_token_responde_401(self):
        self.assertEqual(self.me().status_code, 401)
        self.client.force_login(self.cliente)  # la sesión de las páginas no basta
        self.assertEqual(self.me().status_code, 401)

    def test_no_permite_modificar_ni_eliminar_al_usuario(self):
        for metodo in ['post', 'put', 'patch', 'delete']:
            with self.subTest(metodo=metodo):
                respuesta = self.me(
                    self.cliente, metodo, username='otra', rol='encargado', is_staff=True)
                self.assertEqual(respuesta.status_code, 405)
        self.cliente.refresh_from_db()
        self.assertEqual((self.cliente.username, self.cliente.is_staff), ('ana', False))


class PruebaDeApi(TestCase):
    """Base para las pruebas de los recursos de la API: envía JSON con un token."""

    def setUp(self):
        self.encargado = User.objects.create_user('jefa', is_staff=True)

    def pedir(self, metodo, url, datos=None, usuario=None):
        extra = {'HTTP_ACCEPT': 'application/json'}
        usuario = usuario or self.encargado
        extra['HTTP_AUTHORIZATION'] = f'Bearer {AccessToken.for_user(usuario)}'
        if datos is not None:
            extra.update(data=datos, content_type='application/json')
        return getattr(self.client, metodo)(url, **extra)


class ApiCategorias(PruebaDeApi):
    LISTA = '/api/categorias/'

    def setUp(self):
        super().setUp()
        self.categoria = Categoria.objects.create(nombre='Cafés', descripcion='De grano')
        self.detalle = f'{self.LISTA}{self.categoria.pk}/'

    def test_listar_responde_200_paginado_de_a_10(self):
        for numero in range(12):
            Categoria.objects.create(nombre=f'Otra {numero:02d}')
        primera = self.pedir('get', self.LISTA)
        self.assertEqual(primera.status_code, 200)
        self.assertEqual(set(primera.json()), {'count', 'next', 'previous', 'results'})
        self.assertEqual((primera.json()['count'], len(primera.json()['results'])), (13, 10))
        self.assertEqual(len(self.pedir('get', primera.json()['next']).json()['results']), 3)
        self.assertEqual(self.pedir('get', self.LISTA + '?page=99').status_code, 404)

    def test_ver_detalle_responde_200(self):
        respuesta = self.pedir('get', self.detalle)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json(), {
            'id': self.categoria.pk, 'nombre': 'Cafés', 'descripcion': 'De grano',
            'activa': True})

    def test_crear_responde_201(self):
        respuesta = self.pedir('post', self.LISTA, {'nombre': 'Dulces'})
        self.assertEqual(respuesta.status_code, 201)
        creada = Categoria.objects.get(pk=respuesta.json()['id'])
        self.assertEqual((creada.nombre, creada.descripcion, creada.activa), ('Dulces', '', True))

    def test_editar_completo_y_parcial_responde_200(self):
        respuesta = self.pedir(
            'put', self.detalle, {'nombre': 'Café', 'descripcion': '', 'activa': False})
        self.assertEqual(respuesta.status_code, 200)
        respuesta = self.pedir('patch', self.detalle, {'descripcion': 'Nueva'})
        self.assertEqual(respuesta.status_code, 200)
        self.categoria.refresh_from_db()
        self.assertEqual(
            (self.categoria.nombre, self.categoria.descripcion, self.categoria.activa),
            ('Café', 'Nueva', False))

    def test_datos_invalidos_responden_400_indicando_el_campo(self):
        casos = [
            ('post', self.LISTA, {}, 'nombre'),
            ('post', self.LISTA, {'nombre': ''}, 'nombre'),
            ('post', self.LISTA, {'nombre': 'Cafés'}, 'nombre'),
            ('post', self.LISTA, {'nombre': 'x' * 51}, 'nombre'),
            ('post', self.LISTA, {'nombre': 'Té', 'activa': 'quizás'}, 'activa'),
            ('put', self.detalle, {'descripcion': 'sin nombre'}, 'nombre'),
        ]
        for metodo, url, datos, campo in casos:
            with self.subTest(metodo=metodo, datos=datos):
                respuesta = self.pedir(metodo, url, datos)
                self.assertEqual(respuesta.status_code, 400)
                self.assertEqual(list(respuesta.json()), [campo])
        self.assertEqual(Categoria.objects.count(), 1)

    def test_eliminar_responde_204_sin_contenido(self):
        respuesta = self.pedir('delete', self.detalle)
        self.assertEqual((respuesta.status_code, respuesta.content), (204, b''))
        self.assertFalse(Categoria.objects.exists())

    def test_eliminar_con_productos_responde_409_y_no_borra(self):
        Producto.objects.create(
            categoria=self.categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=1)
        respuesta = self.pedir('delete', self.detalle)
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(
            respuesta.json(),
            {'detail': 'No se puede eliminar la categoría porque tiene productos.'})
        self.assertTrue(Categoria.objects.exists())
        self.assertTrue(Producto.objects.exists())

    def test_una_categoria_inexistente_responde_404(self):
        for metodo in ['get', 'put', 'patch', 'delete']:
            with self.subTest(metodo=metodo):
                datos = {'nombre': 'X'} if metodo in ('put', 'patch') else None
                self.assertEqual(
                    self.pedir(metodo, self.LISTA + '999/', datos).status_code, 404)

    def test_sin_token_responde_401(self):
        for metodo, url in [('get', self.LISTA), ('post', self.LISTA), ('delete', self.detalle)]:
            with self.subTest(metodo=metodo):
                self.assertEqual(getattr(self.client, metodo)(url).status_code, 401)
        self.assertEqual(Categoria.objects.count(), 1)


class PermisosDeCategorias(PruebaDeApi):
    LISTA = '/api/categorias/'

    def setUp(self):
        super().setUp()
        self.cliente = User.objects.create_user('ana')
        self.activa = Categoria.objects.create(nombre='Cafés')
        self.inactiva = Categoria.objects.create(nombre='Temporada', activa=False)

    def url(self, categoria):
        return f'{self.LISTA}{categoria.pk}/'

    def situacion(self):
        return sorted(Categoria.objects.values_list('nombre', 'descripcion', 'activa'))

    def nombres(self, usuario):
        respuesta = self.pedir('get', self.LISTA, usuario=usuario)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()['count'], len(respuesta.json()['results']))
        return [c['nombre'] for c in respuesta.json()['results']]

    def test_el_cliente_lee_solo_las_activas(self):
        self.assertEqual(self.nombres(self.cliente), ['Cafés'])
        detalle = self.pedir('get', self.url(self.activa), usuario=self.cliente)
        self.assertEqual(detalle.status_code, 200)
        oculta = self.pedir('get', self.url(self.inactiva), usuario=self.cliente)
        self.assertEqual(oculta.status_code, 404)

    def test_el_encargado_ve_todas(self):
        self.assertEqual(self.nombres(self.encargado), ['Cafés', 'Temporada'])
        self.assertEqual(self.pedir('get', self.url(self.inactiva)).status_code, 200)

    def test_el_cliente_no_puede_modificar_y_recibe_403(self):
        antes = self.situacion()
        casos = [('post', self.LISTA, {'nombre': 'Intrusa'})]
        for categoria in [self.activa, self.inactiva]:
            casos += [
                ('put', self.url(categoria), {'nombre': 'Cambiada'}),
                ('patch', self.url(categoria), {'activa': False}),
                ('delete', self.url(categoria), None),
            ]
        for metodo, url, datos in casos:
            with self.subTest(metodo=metodo, url=url):
                respuesta = self.pedir(metodo, url, datos, usuario=self.cliente)
                self.assertEqual(respuesta.status_code, 403)
                self.assertEqual(
                    respuesta.json(),
                    {'detail': 'Solo el encargado puede modificar el catálogo.'})
        self.assertEqual(self.situacion(), antes)

    def test_el_barista_no_modifica_el_catalogo_y_recibe_403(self):
        barista = User.objects.create_user('paco')
        barista.groups.add(Group.objects.get_or_create(name='barista')[0])
        for metodo, url, datos in [('post', self.LISTA, {'nombre': 'Nueva'}),
                                   ('put', self.url(self.activa), {'nombre': 'X'}),
                                   ('patch', self.url(self.activa), {'activa': False}),
                                   ('delete', self.url(self.activa), None)]:
            with self.subTest(metodo=metodo):
                self.assertEqual(self.pedir(metodo, url, datos, usuario=barista).status_code, 403)

    def test_el_403_no_depende_de_los_datos_ni_de_que_exista(self):
        for metodo, url, datos in [('post', self.LISTA, {}),
                                   ('delete', self.LISTA + '999/', None)]:
            with self.subTest(metodo=metodo):
                respuesta = self.pedir(metodo, url, datos, usuario=self.cliente)
                self.assertEqual(respuesta.status_code, 403)

    def test_el_rol_se_comprueba_en_cada_peticion(self):
        token = AccessToken.for_user(self.encargado)
        User.objects.filter(pk=self.encargado.pk).update(is_staff=False)
        respuesta = self.client.post(
            self.LISTA, {'nombre': 'Tarde'}, content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(respuesta.status_code, 403)

    def test_sin_token_sigue_respondiendo_401(self):
        for metodo in ['get', 'delete']:
            with self.subTest(metodo=metodo):
                respuesta = getattr(self.client, metodo)(self.url(self.activa))
                self.assertEqual(respuesta.status_code, 401)


class ApiProductos(PruebaDeApi):
    LISTA = '/api/productos/'

    def setUp(self):
        super().setUp()
        self.cliente = User.objects.create_user('ana')
        self.categoria = Categoria.objects.create(nombre='Cafés')
        self.producto = self.crear('CAF-001', 'Latte')
        self.detalle = f'{self.LISTA}{self.producto.pk}/'

    def crear(self, codigo, nombre, **extra):
        datos = {'categoria': self.categoria, 'precio': 2500, 'stock': 5, **extra}
        return Producto.objects.create(codigo=codigo, nombre=nombre, **datos)

    def datos(self, **cambios):
        return {'categoria': self.categoria.pk, 'codigo': 'CAF-002', 'nombre': 'Brownie',
                'precio': 1900, 'stock': 3, 'disponible': True, **cambios}

    def test_listar_responde_200_paginado_de_a_10_sin_repetidos(self):
        for numero in range(2, 24):
            self.crear(f'CAF-{numero:03d}', 'Mismo nombre')
        url, codigos, largos = self.LISTA, [], []
        while url:
            respuesta = self.pedir('get', url)
            self.assertEqual(respuesta.status_code, 200)
            largos.append(len(respuesta.json()['results']))
            codigos += [p['codigo'] for p in respuesta.json()['results']]
            url = respuesta.json()['next']
        self.assertEqual(largos, [10, 10, 3])
        self.assertEqual(len(set(codigos)), 23)

    def test_ver_detalle_responde_200_con_el_nombre_de_la_categoria(self):
        respuesta = self.pedir('get', self.detalle)
        self.assertEqual(respuesta.status_code, 200)
        datos = respuesta.json()
        self.assertTrue(datos.pop('creado'))
        self.assertEqual(datos, {
            'id': self.producto.pk, 'categoria': self.categoria.pk,
            'categoria_nombre': 'Cafés', 'codigo': 'CAF-001', 'nombre': 'Latte',
            'precio': 2500, 'stock': 5, 'disponible': True})

    def test_crear_responde_201_e_ignora_los_campos_de_solo_lectura(self):
        respuesta = self.pedir('post', self.LISTA, self.datos(
            id=999, creado='2000-01-01T00:00:00Z', categoria_nombre='Otra'))
        self.assertEqual(respuesta.status_code, 201)
        self.assertNotEqual(respuesta.json()['id'], 999)
        self.assertFalse(respuesta.json()['creado'].startswith('2000'))
        self.assertEqual(respuesta.json()['categoria_nombre'], 'Cafés')
        self.assertEqual(Producto.objects.count(), 2)

    def test_editar_completo_y_parcial_responde_200(self):
        respuesta = self.pedir('put', self.detalle, self.datos(codigo='CAF-001'))
        self.assertEqual(respuesta.status_code, 200)
        respuesta = self.pedir('patch', self.detalle, {'stock': 0})
        self.assertEqual(respuesta.status_code, 200)
        self.producto.refresh_from_db()
        self.assertEqual(
            (self.producto.nombre, self.producto.precio, self.producto.stock),
            ('Brownie', 1900, 0))

    def test_valores_invalidos_responden_400_indicando_el_campo(self):
        casos = [
            ('codigo', ['CAF-12', 'CAF-1234', 'caf-002', 'ABC-002', 'CAF-00A', 'CAF-001', '']),
            ('precio', [99, 20001, -100, 100.5, 'caro', None]),
            ('stock', [-1, 1.5, 'muchos', None, 10 ** 30]),
            ('categoria', [999, 'abc', None]),
            ('nombre', ['', 'x' * 101]),
            ('disponible', ['quizás']),
        ]
        for campo, valores in casos:
            for valor in valores:
                for metodo, url in [('post', self.LISTA), ('patch', self.detalle)]:
                    # Al editar, el producto puede conservar su propio código.
                    if metodo == 'patch' and valor == 'CAF-001':
                        continue
                    with self.subTest(metodo=metodo, campo=campo, valor=valor):
                        datos = self.datos(**{campo: valor}) if metodo == 'post' else {campo: valor}
                        respuesta = self.pedir(metodo, url, datos)
                        self.assertEqual(respuesta.status_code, 400)
                        self.assertEqual(list(respuesta.json()), [campo])
        self.assertEqual(
            list(Producto.objects.values_list('codigo', 'nombre', 'precio', 'stock')),
            [('CAF-001', 'Latte', 2500, 5)])

    def test_crear_sin_datos_indica_los_campos_obligatorios(self):
        respuesta = self.pedir('post', self.LISTA, {})
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(
            set(respuesta.json()), {'categoria', 'codigo', 'nombre', 'precio', 'stock'})

    def test_acepta_los_limites(self):
        for codigo, precio in [('CAF-000', 100), ('CAF-999', 20000)]:
            respuesta = self.pedir(
                'post', self.LISTA, self.datos(codigo=codigo, precio=precio, stock=0))
            self.assertEqual(respuesta.status_code, 201)

    def test_eliminar_responde_204_sin_contenido(self):
        respuesta = self.pedir('delete', self.detalle)
        self.assertEqual((respuesta.status_code, respuesta.content), (204, b''))
        self.assertFalse(Producto.objects.exists())

    def test_eliminar_un_producto_pedido_responde_409_y_no_borra(self):
        pedido = Pedido.objects.create(cliente=self.cliente, hora_retiro=time(13, 0))
        DetallePedido.objects.create(
            pedido=pedido, producto=self.producto, cantidad=1, precio_unitario=2500)
        respuesta = self.pedir('delete', self.detalle)
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(respuesta.json(), {
            'detail': 'No se puede eliminar el producto porque figura en algún pedido.'})
        self.assertTrue(Producto.objects.exists())
        self.assertTrue(DetallePedido.objects.exists())

    def test_un_producto_inexistente_responde_404(self):
        for metodo in ['get', 'put', 'patch', 'delete']:
            with self.subTest(metodo=metodo):
                datos = self.datos() if metodo in ('put', 'patch') else None
                self.assertEqual(
                    self.pedir(metodo, self.LISTA + '999/', datos).status_code, 404)

    def test_el_cliente_solo_ve_disponibles_de_categorias_activas(self):
        inactiva = Categoria.objects.create(nombre='Temporada', activa=False)
        agotado = self.crear('CAF-003', 'Mocaccino', stock=0)
        ocultos = [self.crear('CAF-004', 'Frapé', disponible=False),
                   self.crear('CAF-005', 'Pan de pascua', categoria=inactiva)]
        respuesta = self.pedir('get', self.LISTA, usuario=self.cliente)
        self.assertEqual(
            [p['codigo'] for p in respuesta.json()['results']], ['CAF-001', 'CAF-003'])
        self.assertEqual(respuesta.json()['count'], 2)
        self.assertEqual(self.pedir(
            'get', f'{self.LISTA}{agotado.pk}/', usuario=self.cliente).status_code, 200)
        for producto in ocultos:
            url = f'{self.LISTA}{producto.pk}/'
            self.assertEqual(self.pedir('get', url, usuario=self.cliente).status_code, 404)
            self.assertEqual(self.pedir('get', url).status_code, 200)
        self.assertEqual(self.pedir('get', self.LISTA).json()['count'], 4)

    def test_el_cliente_no_puede_modificar_y_recibe_403(self):
        for metodo, url, datos in [
            ('post', self.LISTA, self.datos()), ('put', self.detalle, self.datos()),
            ('patch', self.detalle, {'precio': 100}), ('delete', self.detalle, None),
        ]:
            with self.subTest(metodo=metodo):
                respuesta = self.pedir(metodo, url, datos, usuario=self.cliente)
                self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(
            list(Producto.objects.values_list('codigo', 'precio')), [('CAF-001', 2500)])

    def test_sin_token_responde_401(self):
        for metodo, url in [('get', self.LISTA), ('post', self.LISTA), ('delete', self.detalle)]:
            with self.subTest(metodo=metodo):
                self.assertEqual(getattr(self.client, metodo)(url).status_code, 401)
        self.assertEqual(Producto.objects.count(), 1)


class ApiFiltrosDeProductos(PruebaDeApi):
    LISTA = '/api/productos/'

    def setUp(self):
        super().setUp()
        self.cliente = User.objects.create_user('ana')
        self.cafes = Categoria.objects.create(nombre='Cafés')
        self.dulces = Categoria.objects.create(nombre='Dulces')
        for codigo, nombre, categoria, disponible in [
            ('CAF-001', 'Latte', self.cafes, True),
            ('CAF-002', 'Latte vainilla', self.cafes, False),
            ('CAF-103', 'Brownie', self.dulces, True),
        ]:
            Producto.objects.create(
                codigo=codigo, nombre=nombre, categoria=categoria, precio=2500,
                stock=0, disponible=disponible)

    def listar(self, parametros, usuario=None):
        usuario = usuario or self.encargado
        return self.client.get(
            self.LISTA, parametros,
            HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(usuario)}')

    def codigos(self, usuario=None, **parametros):
        respuesta = self.listar(parametros, usuario)
        self.assertEqual(respuesta.status_code, 200)
        return sorted(p['codigo'] for p in respuesta.json()['results'])

    def test_busca_por_nombre_o_codigo(self):
        self.assertEqual(self.codigos(q='latte'), ['CAF-001', 'CAF-002'])
        self.assertEqual(self.codigos(q='caf-103'), ['CAF-103'])
        self.assertEqual(self.codigos(q='  103  '), ['CAF-103'])
        self.assertEqual(self.codigos(q='zzz'), [])

    def test_filtra_por_categoria(self):
        self.assertEqual(self.codigos(categoria=self.dulces.pk), ['CAF-103'])
        self.assertEqual(self.codigos(categoria=999), [])

    def test_filtra_por_disponibilidad(self):
        self.assertEqual(self.codigos(disponible='true'), ['CAF-001', 'CAF-103'])
        self.assertEqual(self.codigos(disponible='false'), ['CAF-002'])
        self.assertEqual(len(self.codigos()), 3)

    def test_combina_los_filtros(self):
        self.assertEqual(
            self.codigos(q='latte', categoria=self.cafes.pk, disponible='false'), ['CAF-002'])
        self.assertEqual(self.codigos(q='latte', categoria=self.dulces.pk), [])

    def test_los_parametros_vacios_no_filtran(self):
        self.assertEqual(len(self.codigos(q='', categoria='', disponible='')), 3)

    def test_un_valor_invalido_responde_400_indicando_el_parametro(self):
        for parametro, valores in [
            ('categoria', ['abc', '0', '-1', '1.5', str(10 ** 30)]),
            ('disponible', ['si', '1', 'True', 'quizas']),
        ]:
            for valor in valores:
                with self.subTest(parametro=parametro, valor=valor):
                    respuesta = self.listar({parametro: valor})
                    self.assertEqual(respuesta.status_code, 400)
                    self.assertEqual(list(respuesta.json()), [parametro])

    def test_el_cliente_no_ve_productos_ocultos_al_filtrar(self):
        self.assertEqual(self.codigos(self.cliente, disponible='false'), [])
        self.assertEqual(self.codigos(self.cliente, q='CAF-002'), [])
        self.assertEqual(self.codigos(self.cliente, q='latte'), ['CAF-001'])
        Categoria.objects.filter(pk=self.dulces.pk).update(activa=False)
        self.assertEqual(self.codigos(self.cliente, categoria=self.dulces.pk), [])

    def test_la_paginacion_conserva_los_filtros(self):
        for numero in range(200, 212):
            Producto.objects.create(
                codigo=f'CAF-{numero}', nombre=f'Té {numero}', categoria=self.dulces,
                precio=1000, stock=1)
        primera = self.listar({'categoria': self.dulces.pk, 'disponible': 'true'}).json()
        self.assertEqual((primera['count'], len(primera['results'])), (13, 10))
        for parte in [f'categoria={self.dulces.pk}', 'disponible=true', 'page=2']:
            self.assertIn(parte, primera['next'])
        segunda = self.pedir('get', primera['next']).json()
        self.assertEqual(len(segunda['results']), 3)
        self.assertIn('disponible=true', segunda['previous'])

    def test_los_filtros_no_afectan_el_detalle(self):
        producto = Producto.objects.get(codigo='CAF-001')
        url = f'{self.LISTA}{producto.pk}/?q=zzz&disponible=quizas'
        self.assertEqual(self.pedir('get', url).status_code, 200)


class ApiCrearPedido(PruebaDeApi):
    """Todas las pruebas ocurren a las 12:00, hora de Chile."""
    LISTA = '/api/pedidos/'

    def setUp(self):
        super().setUp()
        reloj = patch('django.utils.timezone.now', return_value=INGRESO)
        reloj.start()
        self.addCleanup(reloj.stop)
        self.cliente = User.objects.create_user('ana')
        categoria = Categoria.objects.create(nombre='Cafés')
        self.latte = Producto.objects.create(
            categoria=categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=20)
        self.pan = Producto.objects.create(
            categoria=categoria, codigo='CAF-002', nombre='Medialuna', precio=1200, stock=3)

    def pedido(self, **cambios):
        return {'hora_retiro': '13:00', 'observacion': 'Sin azúcar',
                'productos': [{'producto': self.latte.pk, 'cantidad': 2},
                              {'producto': self.pan.pk, 'cantidad': 1}], **cambios}

    def crear(self, datos, usuario=None):
        return self.pedir('post', self.LISTA, datos, usuario=usuario or self.cliente)

    def stock(self):
        return [Producto.objects.get(pk=p.pk).stock for p in (self.latte, self.pan)]

    def assertNoSeCreoNada(self):
        self.assertFalse(Pedido.objects.exists())
        self.assertEqual(self.stock(), [20, 3])

    def test_crea_el_pedido_y_responde_201_con_su_detalle(self):
        respuesta = self.crear(self.pedido())
        self.assertEqual(respuesta.status_code, 201)
        datos = respuesta.json()
        pedido = Pedido.objects.get()
        self.assertEqual(datos['id'], pedido.pk)
        self.assertEqual(
            {k: datos[k] for k in ['cliente', 'hora_retiro', 'estado', 'estado_nombre',
                                   'total', 'observacion']},
            {'cliente': 'ana', 'hora_retiro': '13:00:00', 'estado': 'PENDIENTE',
             'estado_nombre': 'Pendiente', 'total': 6200, 'observacion': 'Sin azúcar'})
        self.assertEqual(sorted(datos['detalles'], key=lambda d: d['producto']), [
            {'producto': self.latte.pk, 'producto_nombre': 'Latte', 'cantidad': 2,
             'precio_unitario': 2500, 'subtotal': 5000},
            {'producto': self.pan.pk, 'producto_nombre': 'Medialuna', 'cantidad': 1,
             'precio_unitario': 1200, 'subtotal': 1200}])
        self.assertEqual(pedido.cliente, self.cliente)
        self.assertEqual(self.stock(), [18, 2])

    def test_la_observacion_es_opcional(self):
        datos = self.pedido()
        del datos['observacion']
        self.assertEqual(self.crear(datos).json()['observacion'], '')

    def test_el_servidor_ignora_cliente_precios_total_y_estado_enviados(self):
        otro = User.objects.create_user('beto')
        respuesta = self.crear(self.pedido(
            cliente=otro.pk, total=1, estado='ENTREGADO',
            productos=[{'producto': self.latte.pk, 'cantidad': 2, 'precio_unitario': 1,
                        'subtotal': 1}]))
        self.assertEqual(respuesta.status_code, 201)
        pedido = Pedido.objects.get()
        self.assertEqual((pedido.cliente, pedido.estado, pedido.total),
                         (self.cliente, 'PENDIENTE', 5000))
        self.assertEqual(pedido.detalles.get().precio_unitario, 2500)

    def test_usa_el_precio_vigente(self):
        Producto.objects.filter(pk=self.latte.pk).update(precio=3000)
        self.assertEqual(self.crear(self.pedido()).json()['total'], 7200)

    def test_admite_exactamente_10_unidades(self):
        respuesta = self.crear(self.pedido(productos=[
            {'producto': self.latte.pk, 'cantidad': 8}, {'producto': self.pan.pk, 'cantidad': 2}]))
        self.assertEqual(respuesta.status_code, 201)

    def test_hora_invalida_responde_400_en_hora_retiro(self):
        for hora in ['07:59', '18:01', '09:00', '12:19', '', 'abc', None]:
            with self.subTest(hora=hora):
                respuesta = self.crear(self.pedido(hora_retiro=hora))
                self.assertEqual(respuesta.status_code, 400)
                self.assertEqual(list(respuesta.json()), ['hora_retiro'])
        datos = self.pedido()
        del datos['hora_retiro']
        self.assertEqual(list(self.crear(datos).json()), ['hora_retiro'])
        self.assertNoSeCreoNada()

    def test_horas_en_los_limites_se_aceptan(self):
        for hora in ['12:20', '18:00']:
            with self.subTest(hora=hora):
                self.assertEqual(self.crear(self.pedido(
                    hora_retiro=hora, productos=[{'producto': self.latte.pk, 'cantidad': 1}]
                )).status_code, 201)

    def test_productos_invalidos_responden_400_en_productos(self):
        latte = self.latte.pk
        casos = [
            [], None, 'latte',
            [{'producto': latte, 'cantidad': 1}, {'producto': latte, 'cantidad': 1}],
            [{'producto': latte, 'cantidad': 8}, {'producto': self.pan.pk, 'cantidad': 3}],
            [{'producto': latte, 'cantidad': 11}],
            [{'producto': latte, 'cantidad': 0}],
            [{'producto': latte, 'cantidad': -1}],
            [{'producto': latte, 'cantidad': 'dos'}],
            [{'producto': latte}],
            [{'producto': 999, 'cantidad': 1}],
            [{'producto': 'abc', 'cantidad': 1}],
        ]
        for productos in casos:
            with self.subTest(productos=productos):
                respuesta = self.crear(self.pedido(productos=productos))
                self.assertEqual(respuesta.status_code, 400)
                self.assertEqual(list(respuesta.json()), ['productos'])
        self.assertNoSeCreoNada()

    def test_sin_stock_no_crea_nada_e_informa_el_producto(self):
        respuesta = self.crear(self.pedido(productos=[
            {'producto': self.latte.pk, 'cantidad': 2}, {'producto': self.pan.pk, 'cantidad': 4}]))
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('No hay stock suficiente de «Medialuna»', respuesta.json()['detail'])
        self.assertNoSeCreoNada()

    def test_un_producto_oculto_o_agotado_impide_el_pedido(self):
        casos = [
            ('no disponible', {'disponible': False}, 'ya no está disponible'),
            ('agotado', {'stock': 0}, 'No hay stock suficiente'),
        ]
        for caso, cambios, mensaje in casos:
            with self.subTest(caso=caso):
                Producto.objects.filter(pk=self.pan.pk).update(**cambios)
                respuesta = self.crear(self.pedido())
                self.assertEqual(respuesta.status_code, 400)
                self.assertIn(mensaje, respuesta.json()['detail'])
                Producto.objects.filter(pk=self.pan.pk).update(disponible=True, stock=3)
        self.assertNoSeCreoNada()

    def test_el_encargado_no_crea_pedidos_y_recibe_403(self):
        respuesta = self.crear(self.pedido(), usuario=self.encargado)
        self.assertEqual(respuesta.status_code, 403)
        self.assertNoSeCreoNada()

    def test_sin_token_responde_401(self):
        respuesta = self.client.post(
            self.LISTA, self.pedido(), content_type='application/json')
        self.assertEqual(respuesta.status_code, 401)
        self.assertNoSeCreoNada()


class ApiHistorialDelCliente(PruebaDeApi):
    LISTA = '/api/pedidos/'

    def setUp(self):
        super().setUp()
        self.cliente = User.objects.create_user('ana')
        self.otro = User.objects.create_user('beto')
        categoria = Categoria.objects.create(nombre='Cafés')
        self.latte = Producto.objects.create(
            categoria=categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=20)
        self.propio = self.crear_pedido(self.cliente, INGRESO, 'mío')
        self.ajeno = self.crear_pedido(self.otro, INGRESO, 'ajeno')

    def crear_pedido(self, cliente, momento, observacion='', estado='PENDIENTE'):
        with patch('django.utils.timezone.now', return_value=momento):
            pedido = Pedido.objects.create(
                cliente=cliente, hora_retiro=time(13, 0), observacion=observacion, estado=estado)
        DetallePedido.objects.create(
            pedido=pedido, producto=self.latte, cantidad=3, precio_unitario=2500)
        pedido.recalcular_total()
        return pedido

    def url(self, pedido):
        return f'{self.LISTA}{pedido.pk if hasattr(pedido, "pk") else pedido}/'

    def ids(self, usuario=None, url=LISTA):
        respuesta = self.pedir('get', url, usuario=usuario or self.cliente)
        self.assertEqual(respuesta.status_code, 200)
        return [p['id'] for p in respuesta.json()['results']]

    def test_lista_solo_los_pedidos_propios_con_detalle_y_total(self):
        respuesta = self.pedir('get', self.LISTA, usuario=self.cliente)
        self.assertEqual(respuesta.json()['count'], 1)
        pedido = respuesta.json()['results'][0]
        self.assertEqual(
            (pedido['id'], pedido['cliente'], pedido['total'], pedido['observacion']),
            (self.propio.pk, 'ana', 7500, 'mío'))
        self.assertEqual(pedido['detalles'][0]['subtotal'], 7500)
        self.assertEqual(self.ids(self.otro), [self.ajeno.pk])

    def test_el_mas_reciente_primero_e_incluye_cancelados(self):
        cancelado = self.crear_pedido(
            self.cliente, INGRESO + timedelta(hours=1), estado='CANCELADO')
        reciente = self.crear_pedido(self.cliente, INGRESO + timedelta(hours=2))
        self.assertEqual(self.ids(), [reciente.pk, cancelado.pk, self.propio.pk])

    def test_se_pagina_de_a_10(self):
        for minutos in range(1, 12):
            self.crear_pedido(self.cliente, INGRESO + timedelta(minutes=minutos))
        primera = self.pedir('get', self.LISTA, usuario=self.cliente).json()
        self.assertEqual((primera['count'], len(primera['results'])), (12, 10))
        segunda = self.ids(url=primera['next'])
        self.assertEqual(len(segunda), 2)
        self.assertEqual(segunda[-1], self.propio.pk)

    def test_ver_un_pedido_propio_responde_200(self):
        respuesta = self.pedir('get', self.url(self.propio), usuario=self.cliente)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()['id'], self.propio.pk)

    def test_un_pedido_ajeno_o_inexistente_responde_404(self):
        for pedido in [self.ajeno, 999]:
            with self.subTest(pedido=pedido):
                respuesta = self.pedir('get', self.url(pedido), usuario=self.cliente)
                self.assertEqual(respuesta.status_code, 404)

    def test_no_se_edita_ni_elimina_y_responde_405(self):
        for metodo, datos in [('put', {'estado': 'ENTREGADO'}), ('patch', {'total': 1}),
                              ('delete', None)]:
            for pedido in [self.propio, self.ajeno]:
                with self.subTest(metodo=metodo, pedido=pedido.observacion):
                    respuesta = self.pedir(metodo, self.url(pedido), datos, usuario=self.cliente)
                    self.assertEqual(respuesta.status_code, 405)
        self.assertEqual(
            sorted(Pedido.objects.values_list('estado', 'total')),
            [('PENDIENTE', 7500), ('PENDIENTE', 7500)])

    def test_el_encargado_recibe_403(self):
        for url in [self.LISTA, self.url(self.propio)]:
            with self.subTest(url=url):
                self.assertEqual(self.pedir('get', url).status_code, 403)

    def test_sin_token_responde_401(self):
        for url in [self.LISTA, self.url(self.propio)]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 401)


class ApiCancelarPedido(PruebaDeApi):
    def setUp(self):
        super().setUp()
        self.cliente = User.objects.create_user('ana')
        categoria = Categoria.objects.create(nombre='Cafés')
        # Stock que queda después de haber vendido el pedido: 3 lattes y 2 medialunas.
        self.latte = Producto.objects.create(
            categoria=categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=17)
        self.pan = Producto.objects.create(
            categoria=categoria, codigo='CAF-002', nombre='Medialuna', precio=1200, stock=0)
        self.pedido = Pedido.objects.create(cliente=self.cliente, hora_retiro=time(13, 0))
        for producto, cantidad in [(self.latte, 3), (self.pan, 2)]:
            DetallePedido.objects.create(
                pedido=self.pedido, producto=producto, cantidad=cantidad,
                precio_unitario=producto.precio)
        self.pedido.recalcular_total()

    def cancelar(self, pedido=None, usuario=None):
        pk = pedido if isinstance(pedido, int) else (pedido or self.pedido).pk
        return self.pedir('post', f'/api/pedidos/{pk}/cancelar/', usuario=usuario or self.cliente)

    def assertSituacion(self, estado, stock):
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, estado)
        self.assertEqual(
            [Producto.objects.get(pk=p.pk).stock for p in (self.latte, self.pan)], stock)

    def test_cancelar_responde_200_con_el_pedido_y_repone_el_stock(self):
        respuesta = self.cancelar()
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            (respuesta.json()['id'], respuesta.json()['estado'], respuesta.json()['estado_nombre']),
            (self.pedido.pk, 'CANCELADO', 'Cancelado'))
        self.assertSituacion('CANCELADO', [20, 2])

    def test_repetir_responde_409_y_no_repone_dos_veces(self):
        self.cancelar()
        respuesta = self.cancelar()
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(
            respuesta.json(), {'detail': 'Solo se puede cancelar un pedido Pendiente.'})
        self.assertSituacion('CANCELADO', [20, 2])

    def test_un_pedido_que_no_esta_pendiente_responde_409(self):
        for estado in ['EN_PREPARACION', 'LISTO', 'ENTREGADO']:
            with self.subTest(estado=estado):
                Pedido.objects.filter(pk=self.pedido.pk).update(estado=estado)
                self.assertEqual(self.cancelar().status_code, 409)
                self.assertSituacion(estado, [17, 0])

    def test_un_pedido_ajeno_o_inexistente_responde_404(self):
        otro = User.objects.create_user('beto')
        self.assertEqual(self.cancelar(usuario=otro).status_code, 404)
        self.assertEqual(self.cancelar(999).status_code, 404)
        self.assertSituacion('PENDIENTE', [17, 0])

    def test_solo_acepta_post(self):
        url = f'/api/pedidos/{self.pedido.pk}/cancelar/'
        for metodo in ['get', 'put', 'patch', 'delete']:
            with self.subTest(metodo=metodo):
                respuesta = self.pedir(metodo, url, usuario=self.cliente)
                self.assertEqual(respuesta.status_code, 405)
        self.assertSituacion('PENDIENTE', [17, 0])

    def test_el_encargado_recibe_403(self):
        self.assertEqual(self.cancelar(usuario=self.encargado).status_code, 403)
        self.assertSituacion('PENDIENTE', [17, 0])

    def test_sin_token_responde_401(self):
        respuesta = self.client.post(f'/api/pedidos/{self.pedido.pk}/cancelar/')
        self.assertEqual(respuesta.status_code, 401)
        self.assertSituacion('PENDIENTE', [17, 0])


class ApiPedidosDelDia(PruebaDeApi):
    """Todas las pruebas ocurren el 27/11 a las 12:00, hora de Chile."""
    LISTA = '/api/encargado/pedidos/'

    def setUp(self):
        super().setUp()
        reloj = patch('django.utils.timezone.now', return_value=INGRESO)
        reloj.start()
        self.addCleanup(reloj.stop)
        self.cliente = User.objects.create_user('ana', first_name='Camila')
        categoria = Categoria.objects.create(nombre='Cafés')
        self.latte = Producto.objects.create(
            categoria=categoria, codigo='CAF-001', nombre='Latte', precio=2500, stock=20)
        self.pedido = self.crear_pedido()

    def crear_pedido(self, momento=INGRESO, **datos):
        with patch('django.utils.timezone.now', return_value=momento):
            pedido = Pedido.objects.create(
                cliente=self.cliente, **{'hora_retiro': time(13, 0), **datos})
        DetallePedido.objects.create(
            pedido=pedido, producto=self.latte, cantidad=2, precio_unitario=2500)
        pedido.recalcular_total()
        return pedido

    def ids(self, usuario=None, **parametros):
        url = self.LISTA + ('?' + '&'.join(f'{k}={v}' for k, v in parametros.items())
                            if parametros else '')
        respuesta = self.pedir('get', url, usuario=usuario)
        self.assertEqual(respuesta.status_code, 200)
        return [p['id'] for p in respuesta.json()['results']]

    def avanzar(self, estado, pedido=None, usuario=None):
        datos = {} if estado is None else {'estado': estado}
        url = f'{self.LISTA}{(pedido or self.pedido).pk}/avanzar/'
        return self.pedir('post', url, datos, usuario=usuario)

    def estado(self):
        self.pedido.refresh_from_db()
        return self.pedido.estado

    def test_el_barista_ve_y_avanza_los_pedidos_del_dia(self):
        barista = User.objects.create_user('paco')
        barista.groups.add(Group.objects.create(name='barista'))
        self.assertEqual(self.ids(usuario=barista), [self.pedido.pk])
        self.assertEqual(self.avanzar('EN_PREPARACION', usuario=barista).status_code, 200)
        self.assertEqual(self.estado(), 'EN_PREPARACION')

    def test_lista_los_pedidos_de_hoy_con_cliente_detalle_y_siguiente_estado(self):
        respuesta = self.pedir('get', self.LISTA)
        self.assertEqual(respuesta.json()['count'], 1)
        datos = respuesta.json()['results'][0]
        self.assertEqual(
            {k: datos[k] for k in ['id', 'cliente', 'cliente_nombre', 'hora_retiro', 'estado',
                                   'siguiente_estado', 'total']},
            {'id': self.pedido.pk, 'cliente': 'ana', 'cliente_nombre': 'Camila',
             'hora_retiro': '13:00:00', 'estado': 'PENDIENTE',
             'siguiente_estado': 'EN_PREPARACION', 'total': 5000})
        self.assertEqual(datos['detalles'][0]['producto_nombre'], 'Latte')

    def test_solo_hoy_en_hora_de_chile_ordenados_por_hora_de_retiro(self):
        # 23:30 del día anterior en Chile ya es "hoy" en UTC.
        self.crear_pedido(INGRESO - timedelta(hours=12, minutes=30))
        self.crear_pedido(INGRESO - timedelta(days=1))
        temprano = self.crear_pedido(INGRESO - timedelta(hours=11), hora_retiro=time(9, 0))
        tarde = self.crear_pedido(INGRESO + timedelta(hours=11), hora_retiro=time(17, 0))
        self.assertEqual(self.ids(), [temprano.pk, self.pedido.pk, tarde.pk])

    def test_filtra_por_estado(self):
        listo = self.crear_pedido(estado='LISTO')
        self.assertEqual(self.ids(estado='LISTO'), [listo.pk])
        self.assertEqual(self.ids(estado='PENDIENTE'), [self.pedido.pk])
        self.assertEqual(self.ids(estado='ENTREGADO'), [])
        self.assertEqual(len(self.ids(estado='')), 2)

    def test_un_estado_inexistente_responde_400(self):
        for valor in ['listo', 'OTRO', '1']:
            with self.subTest(valor=valor):
                respuesta = self.pedir('get', f'{self.LISTA}?estado={valor}')
                self.assertEqual(respuesta.status_code, 400)
                self.assertEqual(list(respuesta.json()), ['estado'])

    def test_se_pagina_de_a_10(self):
        for minutos in range(11):
            self.crear_pedido(hora_retiro=time(14, minutos))
        primera = self.pedir('get', self.LISTA).json()
        self.assertEqual((primera['count'], len(primera['results'])), (12, 10))
        self.assertEqual(len(self.pedir('get', primera['next']).json()['results']), 2)

    def test_ver_un_pedido_de_hoy_y_404_si_es_de_otro_dia(self):
        ayer = self.crear_pedido(INGRESO - timedelta(days=1))
        self.assertEqual(self.pedir('get', f'{self.LISTA}{self.pedido.pk}/').status_code, 200)
        for pk in [ayer.pk, 999]:
            self.assertEqual(self.pedir('get', f'{self.LISTA}{pk}/').status_code, 404)

    def test_avanza_en_orden_hasta_entregado(self):
        for estado, siguiente in [('EN_PREPARACION', 'LISTO'), ('LISTO', 'ENTREGADO'),
                                  ('ENTREGADO', None)]:
            respuesta = self.avanzar(estado)
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(
                (respuesta.json()['estado'], respuesta.json()['siguiente_estado']),
                (estado, siguiente))
            self.assertEqual(self.estado(), estado)

    def test_no_salta_ni_retrocede_y_responde_409(self):
        casos = [
            ('PENDIENTE', ['LISTO', 'ENTREGADO', 'PENDIENTE', 'CANCELADO']),
            ('LISTO', ['PENDIENTE', 'EN_PREPARACION', 'LISTO', 'CANCELADO']),
            ('ENTREGADO', ['PENDIENTE', 'LISTO', 'ENTREGADO']),
            ('CANCELADO', ['PENDIENTE', 'EN_PREPARACION', 'LISTO', 'ENTREGADO']),
        ]
        for actual, destinos in casos:
            for destino in destinos:
                with self.subTest(actual=actual, destino=destino):
                    Pedido.objects.filter(pk=self.pedido.pk).update(estado=actual)
                    respuesta = self.avanzar(destino)
                    self.assertEqual(respuesta.status_code, 409)
                    self.assertIn('estado siguiente', respuesta.json()['detail'])
                    self.assertEqual(self.estado(), actual)

    def test_repetir_la_solicitud_no_avanza_dos_estados(self):
        self.assertEqual(self.avanzar('EN_PREPARACION').status_code, 200)
        self.assertEqual(self.avanzar('EN_PREPARACION').status_code, 409)
        self.assertEqual(self.estado(), 'EN_PREPARACION')

    def test_un_estado_faltante_o_invalido_responde_400(self):
        for estado in [None, '', 'en preparación', 'OTRO']:
            with self.subTest(estado=estado):
                respuesta = self.avanzar(estado)
                self.assertEqual(respuesta.status_code, 400)
                self.assertEqual(list(respuesta.json()), ['estado'])
        self.assertEqual(self.estado(), 'PENDIENTE')

    def test_no_avanza_pedidos_de_otro_dia(self):
        ayer = self.crear_pedido(INGRESO - timedelta(days=1))
        self.assertEqual(self.avanzar('EN_PREPARACION', ayer).status_code, 404)
        ayer.refresh_from_db()
        self.assertEqual(ayer.estado, 'PENDIENTE')

    def test_no_se_modifica_por_otras_rutas_ni_metodos(self):
        detalle = f'{self.LISTA}{self.pedido.pk}/'
        for metodo, url in [('get', detalle + 'avanzar/'), ('put', detalle),
                            ('patch', detalle), ('delete', detalle), ('post', self.LISTA)]:
            with self.subTest(metodo=metodo, url=url):
                respuesta = self.pedir(metodo, url, {'estado': 'ENTREGADO'})
                self.assertEqual(respuesta.status_code, 405)
        self.assertEqual(self.estado(), 'PENDIENTE')

    def test_un_cliente_recibe_403(self):
        detalle = f'{self.LISTA}{self.pedido.pk}/'
        for metodo, url in [('get', self.LISTA), ('get', detalle), ('post', detalle + 'avanzar/')]:
            with self.subTest(url=url):
                respuesta = self.pedir(metodo, url, {'estado': 'EN_PREPARACION'},
                                       usuario=self.cliente)
                self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(self.estado(), 'PENDIENTE')

    def test_sin_token_responde_401(self):
        for metodo, url in [('get', self.LISTA),
                            ('post', f'{self.LISTA}{self.pedido.pk}/avanzar/')]:
            with self.subTest(url=url):
                self.assertEqual(getattr(self.client, metodo)(url).status_code, 401)
