import smtplib
from unittest.mock import MagicMock, patch

import httpx
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.base import ContentFile
from django.core.mail import EmailMultiAlternatives
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from storage3.exceptions import StorageException

from .almacenamiento import SupabaseStorage
from .correo import enviar_correo_sistema
from .models import (
    AdministradorSitio, CorreoCuenta, EntradaCatalogo, RespuestaSolicitud, SolicitudServicio,
    obtener_correo_solicitudes_admin,
)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class SolicitudServicioTests(TestCase):
    contrasena = 'É4t!m8q2z'

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.cliente = Usuario.objects.create_user('cliente_web', 'cliente@example.com', cls.contrasena)
        CorreoCuenta.objects.create(usuario=cls.cliente, correo='cliente@example.com')
        cls.sin_correo = Usuario.objects.create_user('sin_correo', '', cls.contrasena)

    def test_visitante_sin_cuenta_ve_acceso_y_no_puede_enviar_solicitud(self):
        portada = self.client.get(reverse('inicio'))
        self.assertContains(portada, 'debes iniciar sesión o crear una cuenta')
        self.assertContains(portada, f"{reverse('iniciar_sesion')}?next=%2F%23contacto")
        self.assertContains(portada, f"{reverse('crear_cuenta')}?next=%2F%23contacto")
        self.assertNotContains(portada, 'Enviar solicitud')

        respuesta = self.client.post(reverse('inicio'), {
            'nombre': 'Anónimo',
            'telefono': '+56 9 1234 5678',
            'descripcion': 'Mantención de una bomba centrífuga.',
        }, follow=True)
        self.assertRedirects(respuesta, f"{reverse('iniciar_sesion')}?next=%2F%23contacto")
        self.assertContains(respuesta, 'Debes iniciar sesión con una cuenta registrada para solicitar un servicio.')
        self.assertFalse(SolicitudServicio.objects.exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_usuario_sin_correo_enlazado_no_puede_enviar_solicitud(self):
        self.client.force_login(self.sin_correo)
        portada = self.client.get(reverse('inicio'))
        self.assertContains(portada, 'necesita tener un correo electrónico válido enlazado')
        self.assertNotContains(portada, 'Enviar solicitud')

        respuesta = self.client.post(reverse('inicio'), {
            'descripcion': 'Revisión eléctrica.',
        }, follow=True)
        self.assertRedirects(respuesta, '/#contacto')
        self.assertContains(respuesta, 'Tu cuenta debe tener un correo electrónico enlazado')
        self.assertFalse(SolicitudServicio.objects.exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_usuario_con_cuenta_envia_solicitud_y_llega_al_correo_del_administrador(self):
        self.client.force_login(self.cliente)
        portada = self.client.get(reverse('inicio'))
        self.assertContains(portada, 'cliente@example.com')
        self.assertContains(portada, 'Enviar solicitud')

        respuesta = self.client.post(reverse('inicio'), {
            'nombre': 'Industrias Sur SpA',
            'telefono': '+56 9 1234 5678',
            'descripcion': 'Mantención de una bomba centrífuga.',
        }, follow=True)

        self.assertRedirects(respuesta, '/#contacto')
        self.assertContains(respuesta, 'Recibimos tu solicitud.')
        solicitud = SolicitudServicio.objects.get(usuario=self.cliente)
        self.assertEqual(solicitud.correo, 'cliente@example.com')
        self.assertEqual(solicitud.nombre, 'Industrias Sur SpA')
        self.assertEqual(solicitud.telefono, '+56 9 1234 5678')
        self.assertTrue(solicitud.notificacion_enviada)
        self.assertFalse(solicitud.leida)
        self.assertFalse(solicitud.respondida)

        self.assertEqual(len(mail.outbox), 1)
        correo_admin = mail.outbox[0]
        self.assertEqual(correo_admin.to, ['pendejonmierdero@gmail.com'])
        self.assertEqual(correo_admin.reply_to, ['cliente@example.com'])
        self.assertIn('Industrias Sur SpA', correo_admin.subject)
        self.assertIn('cliente@example.com', correo_admin.body)
        self.assertIn('Mantención de una bomba centrífuga.', correo_admin.body)
        self.assertEqual(len(correo_admin.alternatives), 1)
        self.assertEqual(correo_admin.alternatives[0][1], 'text/html')

    def test_guarda_solicitud_aun_si_falla_smtp_al_notificar_al_admin(self):
        self.client.force_login(self.cliente)
        with patch('django.core.mail.EmailMultiAlternatives.send', side_effect=smtplib.SMTPException('Error SMTP')):
            respuesta = self.client.post(reverse('inicio'), {
                'nombre': '',
                'telefono': '',
                'descripcion': 'Inspección de tablero eléctrico.',
            }, follow=True)
        self.assertRedirects(respuesta, '/#contacto')
        solicitud = SolicitudServicio.objects.get(usuario=self.cliente)
        self.assertFalse(solicitud.notificacion_enviada)

    def test_rechaza_telefono_invalido_y_conserva_la_descripcion(self):
        self.client.force_login(self.cliente)
        descripcion = 'Mantención de una bomba centrífuga.'
        respuesta_tel = self.client.post(reverse('inicio'), {
            'nombre': 'Cliente',
            'telefono': '123',
            'descripcion': descripcion,
        })
        self.assertContains(respuesta_tel, 'Ingresa un número de teléfono válido.')
        self.assertContains(respuesta_tel, descripcion)
        self.assertFalse(SolicitudServicio.objects.exists())

    def test_solicitud_con_un_servicio_nuevo_y_preferencia_whatsapp(self):
        self.client.force_login(self.cliente)
        servicio = EntradaCatalogo.objects.create(tipo=EntradaCatalogo.Tipo.SERVICIO, titulo='Informática')
        portada = self.client.get(reverse('inicio'))
        self.assertContains(portada, f'<option value="{servicio.pk}">Informática</option>', html=True)
        self.assertContains(portada, 'Recibir respuesta por WhatsApp')

        confirmacion = self.client.post(reverse('inicio'), {
            'servicio': servicio.pk,
            'recibir_whatsapp': 'on',
            'whatsapp_numero': '+56 9 7654 3210',
            'descripcion': 'Revisión de un equipo en terreno.',
        }, follow=True)
        self.assertRedirects(confirmacion, '/#contacto')
        self.assertContains(confirmacion, 'prefieres recibir respuesta por WhatsApp')
        solicitud = SolicitudServicio.objects.get()
        self.assertEqual(solicitud.whatsapp_numero, '+56976543210')
        self.assertIn('Servicio: Informática', mail.outbox[0].body)

        servicio.delete()
        admin = get_user_model().objects.create_user('administrador')
        AdministradorSitio.objects.create(usuario=admin)
        self.client.force_login(admin)
        detalle = self.client.get(reverse('detalle_mensaje', args=[solicitud.pk]))
        self.assertContains(detalle, 'Informática')
        self.assertContains(detalle, 'href="https://wa.me/56976543210"')
        self.assertContains(detalle, 'Copiar número')
        self.assertContains(detalle, 'Responder por correo electrónico')

    def test_valida_servicio_y_numero_whatsapp_solo_si_se_solicita(self):
        self.client.force_login(self.cliente)
        proyecto = EntradaCatalogo.objects.filter(tipo=EntradaCatalogo.Tipo.PROYECTO).first()
        descripcion = 'Necesito una cotización.'
        for numero in ('', '9 7654 3210', '+000 7654 3210'):
            with self.subTest(numero=numero):
                respuesta = self.client.post(reverse('inicio'), {
                    'servicio': proyecto.pk,
                    'recibir_whatsapp': 'on',
                    'whatsapp_numero': numero,
                    'descripcion': descripcion,
                })
                self.assertIn('servicio', respuesta.context['form'].errors)
                self.assertIn('whatsapp_numero', respuesta.context['form'].errors)
        self.assertFalse(SolicitudServicio.objects.exists())

        respuesta = self.client.post(reverse('inicio'), {
            'whatsapp_numero': '+56 9 7654 3210',
            'descripcion': descripcion,
        })
        self.assertRedirects(respuesta, '/#contacto')
        self.assertEqual(SolicitudServicio.objects.get().whatsapp_numero, '')

    def test_las_rutas_anteriores_abren_la_seccion_correspondiente(self):
        secciones = {'servicios': 'servicios', 'equipos': 'equipos', 'proyectos': 'proyectos',
                     'sobre_nosotros': 'sobre-nosotros', 'contacto': 'contacto'}
        for ruta, seccion in secciones.items():
            with self.subTest(ruta=ruta):
                self.assertRedirects(self.client.get(reverse(ruta)), f'/#{seccion}')


class AccesoTests(TestCase):
    correo = 'cliente@example.com'
    nombre = 'cliente'
    contrasena = 'É4t!m8q2z'

    def registrar(self, **cambios):
        datos = {'email': self.correo, 'username': self.nombre, 'password': self.contrasena}
        datos.update(cambios)
        return self.client.post(reverse('crear_cuenta'), datos)

    def test_registra_e_inicia_sesion_con_correo_sin_distinguir_mayusculas(self):
        self.assertContains(self.client.get(reverse('inicio')), reverse('iniciar_sesion'))
        login = self.client.get(reverse('iniciar_sesion'))
        self.assertContains(login, reverse('crear_cuenta'))

        self.assertRedirects(self.registrar(email='Cliente@Example.COM'), reverse('inicio'))
        cuenta = CorreoCuenta.objects.get(correo=self.correo)
        self.assertEqual(cuenta.usuario.username, self.nombre)
        self.assertNotEqual(cuenta.usuario.password, self.contrasena)
        self.assertTrue(cuenta.usuario.check_password(self.contrasena))
        self.assertEqual(self.client.session['_auth_user_id'], str(cuenta.usuario_id))

        self.assertEqual(self.client.get(reverse('cerrar_sesion')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('cerrar_sesion')), reverse('inicio'))
        self.assertNotIn('_auth_user_id', self.client.session)

        respuesta = self.client.post(reverse('iniciar_sesion'), {
            'email': self.correo.upper(), 'password': self.contrasena,
        }, follow=True)
        self.assertRedirects(respuesta, reverse('inicio'))
        self.assertContains(respuesta, 'Cerrar sesión')
        self.assertEqual(self.client.session['_auth_user_id'], str(cuenta.usuario_id))

    def test_redirige_a_contacto_con_next_seguro_y_descarta_hosts_externos(self):
        respuesta = self.client.post(reverse('crear_cuenta'), {
            'email': self.correo,
            'username': self.nombre,
            'password': self.contrasena,
            'next': '/#contacto',
        })
        self.assertRedirects(respuesta, '/#contacto', fetch_redirect_response=False)
        self.client.post(reverse('cerrar_sesion'))

        login_externo = self.client.post(reverse('iniciar_sesion'), {
            'email': self.correo,
            'password': self.contrasena,
            'next': 'https://sitio-externo.example/ataque',
        })
        self.assertRedirects(login_externo, reverse('inicio'))

    def test_valida_formato_del_correo_y_contrasena_en_ambos_formularios(self):
        casos = (
            ('email', 'cliente', 'Ingresa un correo electrónico válido.'),
            ('password', 'É4t!m8q2', 'La contraseña debe tener al menos 9 caracteres.'),
            ('password', 'p4t!m8q2z', 'Incluye al menos una letra mayúscula.'),
        )
        for ruta in ('iniciar_sesion', 'crear_cuenta'):
            for campo, valor, mensaje in casos:
                with self.subTest(ruta=ruta, campo=campo, valor=valor):
                    datos = {'email': self.correo, 'username': self.nombre, 'password': self.contrasena}
                    datos[campo] = valor
                    respuesta = self.client.post(reverse(ruta), datos)
                    self.assertContains(respuesta, mensaje)
                    self.assertNotContains(respuesta, datos['password'])
        self.assertFalse(get_user_model().objects.exists())

    def test_impide_duplicar_correo_o_nombre_normalizado(self):
        self.registrar(username='Cliente')
        self.client.post(reverse('cerrar_sesion'))

        respuesta = self.registrar(email=self.correo.upper(), username='otro')
        self.assertContains(respuesta, 'Ya existe una cuenta con este correo electrónico.')
        respuesta = self.registrar(email='otro@example.com', username='Ｃliente')
        self.assertContains(respuesta, 'Este nombre de usuario ya está en uso.')
        self.assertEqual(CorreoCuenta.objects.count(), 1)
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_protege_los_tres_formularios_con_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        for ruta in ('iniciar_sesion', 'crear_cuenta', 'cerrar_sesion'):
            with self.subTest(ruta=ruta):
                self.assertEqual(cliente.post(reverse(ruta)).status_code, 403)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class BuzonMensajesTests(TestCase):
    contrasena = 'Inicio4729'

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.admin = Usuario.objects.create_user('administrador', 'admin@sacmin.cl', cls.contrasena)
        AdministradorSitio.objects.create(usuario=cls.admin)
        cls.normal = Usuario.objects.create_user('visitante', 'visitante@example.com', cls.contrasena)

    def setUp(self):
        self.solicitud = SolicitudServicio.objects.create(
            usuario=self.normal,
            nombre='Planta Valdivia',
            correo='usuario@cliente.cl',
            telefono='+56 9 8888 7777',
            descripcion='Necesitamos mantenimiento preventivo de dos tableros eléctricos.',
        )

    def test_solo_administrador_accede_al_buzon_y_respeta_csrf(self):
        rutas = (
            reverse('buzon_mensajes'),
            reverse('detalle_mensaje', args=[self.solicitud.pk]),
        )
        for ruta in rutas:
            self.assertEqual(self.client.get(ruta).status_code, 403)

        self.client.force_login(self.normal)
        portada_normal = self.client.get(reverse('inicio'))
        self.assertNotContains(portada_normal, reverse('buzon_mensajes'))
        for ruta in rutas:
            self.assertEqual(self.client.get(ruta).status_code, 403)
            self.assertEqual(self.client.post(ruta).status_code, 403)

        cliente_csrf = Client(enforce_csrf_checks=True)
        cliente_csrf.force_login(self.admin)
        self.assertEqual(cliente_csrf.post(rutas[1], {'accion': 'no_leida'}).status_code, 403)

    def test_muestra_contador_marca_leida_y_envia_respuesta_por_correo(self):
        self.client.force_login(self.admin)

        portada = self.client.get(reverse('inicio'))
        self.assertContains(portada, reverse('buzon_mensajes'))
        self.assertContains(portada, '<span class="site-nav__insignia">1</span>', html=True)

        buzon = self.client.get(reverse('buzon_mensajes'))
        self.assertContains(buzon, 'Planta Valdivia')
        self.assertContains(buzon, 'usuario@cliente.cl')
        self.assertContains(buzon, obtener_correo_solicitudes_admin())

        detalle_url = reverse('detalle_mensaje', args=[self.solicitud.pk])
        detalle = self.client.get(detalle_url)
        self.assertEqual(detalle.status_code, 200)
        self.assertNotContains(detalle, 'Copiar número')
        self.solicitud.refresh_from_db()
        self.assertTrue(self.solicitud.leida)

        respuesta = self.client.post(detalle_url, {
            'accion': 'responder',
            'asunto': 'Cotización de mantenimiento eléctrico',
            'mensaje': 'Podemos visitar la planta este jueves a las 10:00 hrs.',
        }, follow=True)
        self.assertRedirects(respuesta, detalle_url)
        self.assertContains(respuesta, 'Respuesta enviada por correo a usuario@cliente.cl.')

        self.assertEqual(len(mail.outbox), 1)
        correo_enviado = mail.outbox[0]
        self.assertEqual(correo_enviado.to, ['usuario@cliente.cl'])
        self.assertEqual(correo_enviado.subject, 'Cotización de mantenimiento eléctrico')
        self.assertIn('Podemos visitar la planta este jueves a las 10:00 hrs.', correo_enviado.body)
        self.assertIn(self.solicitud.descripcion, correo_enviado.body)
        self.assertEqual(len(correo_enviado.alternatives), 1)
        self.assertEqual(correo_enviado.alternatives[0][1], 'text/html')

        self.solicitud.refresh_from_db()
        self.assertTrue(self.solicitud.respondida)
        self.assertIsNotNone(self.solicitud.respondida_en)
        registro = RespuestaSolicitud.objects.get(solicitud=self.solicitud)
        self.assertEqual(registro.correo_destino, 'usuario@cliente.cl')
        self.assertEqual(registro.administrador, self.admin)

        buzon_respondidas = self.client.get(f"{reverse('buzon_mensajes')}?estado=respondidas")
        self.assertContains(buzon_respondidas, 'Respondida (1)')

    def test_no_guarda_respuesta_si_falla_envio_smtp(self):
        self.client.force_login(self.admin)
        detalle_url = reverse('detalle_mensaje', args=[self.solicitud.pk])
        with patch('django.core.mail.EmailMultiAlternatives.send', side_effect=smtplib.SMTPException('Error SMTP')):
            respuesta = self.client.post(detalle_url, {
                'accion': 'responder',
                'asunto': 'Asunto de prueba',
                'mensaje': 'Mensaje de prueba',
            })
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'No se pudo enviar el correo electrónico')
        self.solicitud.refresh_from_db()
        self.assertFalse(self.solicitud.respondida)
        self.assertFalse(RespuestaSolicitud.objects.exists())

    def test_permite_marcar_no_leida_y_eliminar_solicitud(self):
        self.client.force_login(self.admin)
        detalle_url = reverse('detalle_mensaje', args=[self.solicitud.pk])
        self.client.get(detalle_url)
        self.solicitud.refresh_from_db()
        self.assertTrue(self.solicitud.leida)

        self.assertRedirects(
            self.client.post(detalle_url, {'accion': 'no_leida'}),
            reverse('buzon_mensajes'),
        )
        self.solicitud.refresh_from_db()
        self.assertFalse(self.solicitud.leida)

        self.assertRedirects(
            self.client.post(detalle_url, {'accion': 'eliminar'}),
            reverse('buzon_mensajes'),
        )
        self.assertFalse(SolicitudServicio.objects.filter(pk=self.solicitud.pk).exists())


class SupabaseStorageTests(TestCase):
    @patch('app_web.almacenamiento.create_client')
    def test_operaciones_storage_con_rutas_posix_y_creacion_bucket(self, mock_create_client):
        cliente_mock = MagicMock()
        bucket_mock = MagicMock()
        cliente_mock.storage.from_.return_value = bucket_mock
        cliente_mock.storage.get_bucket.side_effect = StorageException('Bucket not found')
        bucket_mock.exists.return_value = True
        bucket_mock.download.return_value = b'WEBPBYTES'
        bucket_mock.get_public_url.return_value = 'https://proyecto.supabase.co/storage/v1/object/public/imagenes/catalogo/foto.webp'
        mock_create_client.return_value = cliente_mock

        almacen = SupabaseStorage(
            supabase_url='https://proyecto.supabase.co',
            supabase_key='service-role-key',
            bucket_name='imagenes',
        )

        ruta_guardada = almacen._save(r'catalogo\foto.webp', ContentFile(b'WEBPBYTES'))
        self.assertEqual(ruta_guardada, 'catalogo/foto.webp')
        cliente_mock.storage.create_bucket.assert_called_once()
        bucket_mock.upload.assert_called_once_with(
            'catalogo/foto.webp',
            b'WEBPBYTES',
            file_options={'content-type': 'image/webp', 'cache-control': '31536000', 'upsert': 'true'},
        )

        self.assertEqual(
            almacen.url(r'catalogo\foto.webp'),
            'https://proyecto.supabase.co/storage/v1/object/public/imagenes/catalogo/foto.webp',
        )
        self.assertTrue(almacen.exists('catalogo/foto.webp'))
        self.assertEqual(almacen._open('catalogo/foto.webp').read(), b'WEBPBYTES')

        almacen.delete(r'catalogo\foto.webp')
        bucket_mock.remove.assert_called_once_with(['catalogo/foto.webp'])

        # get_available_name normaliza la ruta sin consultar exists y respeta max_length
        bucket_mock.exists.reset_mock()
        self.assertEqual(almacen.get_available_name(r'catalogo\nuevo.webp', max_length=300), 'catalogo/nuevo.webp')
        bucket_mock.exists.assert_not_called()

    @patch('app_web.almacenamiento.create_client')
    def test_reintenta_ante_conexion_inactiva_en_storage(self, mock_create_client):
        cliente_caido = MagicMock()
        bucket_caido = MagicMock()
        cliente_caido.storage.from_.return_value = bucket_caido
        bucket_caido.upload.side_effect = httpx.RemoteProtocolError('Server disconnected')

        cliente_nuevo = MagicMock()
        bucket_nuevo = MagicMock()
        cliente_nuevo.storage.from_.return_value = bucket_nuevo
        mock_create_client.side_effect = [cliente_caido, cliente_nuevo]

        almacen = SupabaseStorage(
            supabase_url='https://proyecto.supabase.co',
            supabase_key='service-role-key',
            bucket_name='imagenes',
        )
        ruta = almacen._save('catalogo/reintento.webp', ContentFile(b'WEBPBYTES'))
        self.assertEqual(ruta, 'catalogo/reintento.webp')
        self.assertEqual(mock_create_client.call_count, 2)
        bucket_nuevo.upload.assert_called_once()

    def test_normaliza_url_y_prioriza_clave_secreta_supabase(self):
        from proyecto_pagina.settings import elegir_clave_secreta_supabase, normalizar_supabase_url

        self.assertEqual(
            normalizar_supabase_url('"https://abcxyz.supabase.co/"'),
            'https://abcxyz.supabase.co',
        )
        self.assertEqual(
            normalizar_supabase_url('https://supabase.com/dashboard/project/cveulqpbqazqsxxpcjrh/settings/api'),
            'https://cveulqpbqazqsxxpcjrh.supabase.co',
        )
        with patch.dict('os.environ', {
            'SUPABASE_SERVICE_ROLE_KEY': 'sb_publishable_publica',
            'SUPABASE_SECRET_KEY': '"sb_secret_real_123"',
        }, clear=False):
            self.assertEqual(
                elegir_clave_secreta_supabase('SUPABASE_SERVICE_ROLE_KEY', 'SUPABASE_SECRET_KEY'),
                'sb_secret_real_123',
            )


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class CambioContrasenaTests(TestCase):
    contrasena_inicial = 'Inicio4729'
    nueva_contrasena = 'NuevaClave987'

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.usuario = Usuario.objects.create_user('cliente_reset', 'cliente@example.com', cls.contrasena_inicial)
        CorreoCuenta.objects.create(usuario=cls.usuario, correo='cliente@example.com')

    def test_login_muestra_boton_cambiar_contrasena(self):
        login_page = self.client.get(reverse('iniciar_sesion'))
        self.assertContains(login_page, reverse('solicitar_cambio_contrasena'))
        self.assertContains(login_page, 'Cambiar contraseña')

    def test_envia_enlace_al_correo_y_permite_cambiar_contrasena_una_sola_vez(self):
        respuesta = self.client.post(
            reverse('solicitar_cambio_contrasena'),
            {'email': 'Cliente@Example.COM'},
            follow=True,
        )
        self.assertRedirects(respuesta, reverse('solicitar_cambio_contrasena'))
        self.assertContains(respuesta, 'te enviamos un enlace para cambiar tu contraseña')
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ['cliente@example.com'])
        self.assertEqual(len(correo.alternatives), 1)
        self.assertEqual(correo.alternatives[0][1], 'text/html')

        enlace = next(
            linea.strip()
            for linea in correo.body.splitlines()
            if '/cambiar-contrasena/' in linea
        )
        ruta_confirmacion = enlace.split('testserver', 1)[1]

        pantalla = self.client.get(ruta_confirmacion)
        self.assertEqual(pantalla.status_code, 200)
        self.assertContains(pantalla, 'Guardar nueva contraseña')

        error_coincidencia = self.client.post(ruta_confirmacion, {
            'nueva_contrasena': self.nueva_contrasena,
            'confirmar_contrasena': 'OtraClave987',
        })
        self.assertContains(error_coincidencia, 'Las contraseñas no coinciden.')

        error_mayuscula = self.client.post(ruta_confirmacion, {
            'nueva_contrasena': 'sinmayuscula99',
            'confirmar_contrasena': 'sinmayuscula99',
        })
        self.assertContains(error_mayuscula, 'Incluye al menos una letra mayúscula.')

        exito = self.client.post(ruta_confirmacion, {
            'nueva_contrasena': self.nueva_contrasena,
            'confirmar_contrasena': self.nueva_contrasena,
        }, follow=True)
        self.assertRedirects(exito, reverse('iniciar_sesion'))
        self.assertContains(exito, 'Tu contraseña se actualizó correctamente.')

        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.check_password(self.nueva_contrasena))
        self.assertRedirects(
            self.client.post(reverse('iniciar_sesion'), {
                'email': 'cliente@example.com',
                'password': self.nueva_contrasena,
            }),
            reverse('inicio'),
        )

        # El mismo enlace ya no es válido después de cambiar la contraseña
        reuso = self.client.get(ruta_confirmacion)
        self.assertEqual(reuso.status_code, 200)
        self.assertContains(reuso, 'Este enlace para cambiar contraseña no es válido')

    def test_no_revela_si_el_correo_no_existe_y_maneja_enlaces_invalidos_y_csrf(self):
        respuesta = self.client.post(
            reverse('solicitar_cambio_contrasena'),
            {'email': 'noexiste@example.com'},
            follow=True,
        )
        self.assertRedirects(respuesta, reverse('solicitar_cambio_contrasena'))
        self.assertContains(respuesta, 'te enviamos un enlace para cambiar tu contraseña')
        self.assertEqual(len(mail.outbox), 0)

        invalido = self.client.get(reverse('confirmar_cambio_contrasena', args=['invalido', 'token-malo']))
        self.assertEqual(invalido.status_code, 200)
        self.assertContains(invalido, 'Este enlace para cambiar contraseña no es válido')

        cliente_csrf = Client(enforce_csrf_checks=True)
        self.assertEqual(cliente_csrf.post(reverse('solicitar_cambio_contrasena')).status_code, 403)

    def test_maneja_error_smtp_al_enviar_enlace(self):
        with patch('django.core.mail.EmailMultiAlternatives.send', side_effect=smtplib.SMTPException('Error SMTP')):
            respuesta = self.client.post(
                reverse('solicitar_cambio_contrasena'),
                {'email': 'cliente@example.com'},
            )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'No se pudo enviar el correo en este momento.')

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
        EMAIL_HOST='smtp.gmail.com',
        EMAIL_HOST_USER='pendejonmierdero@gmail.com',
        EMAIL_HOST_PASSWORD='abcd efgh ijkl mnop',
    )
    def test_envio_smtp_limpia_espacios_de_app_password_gmail(self):
        mensaje = EmailMultiAlternatives(
            subject='Prueba',
            body='Contenido',
            from_email='pendejonmierdero@gmail.com',
            to=['cliente@example.com'],
        )
        with patch('app_web.correo.get_connection') as mock_conn, patch.object(
            EmailMultiAlternatives, 'send', return_value=1,
        ):
            enviar_correo_sistema(mensaje)
        self.assertEqual(mock_conn.call_args.kwargs['password'], 'abcdefghijklmnop')

    @override_settings(
        DEBUG=True,
        EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
        EMAIL_HOST='smtp.gmail.com',
        EMAIL_HOST_USER='pendejonmierdero@gmail.com',
        EMAIL_HOST_PASSWORD='clave-normal',
    )
    def test_error_autenticacion_gmail_en_debug_explica_app_password_y_muestra_enlace(self):
        with patch('app_web.correo.get_connection'), patch.object(
            EmailMultiAlternatives, 'send', side_effect=smtplib.SMTPAuthenticationError(535, b'5.7.8 BadCredentials'),
        ), patch('sys.stderr.write') as mock_stderr:
            respuesta = self.client.post(
                reverse('solicitar_cambio_contrasena'),
                {'email': 'cliente@example.com'},
            )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Contraseña de aplicación')
        salida_consola = ''.join(call.args[0] for call in mock_stderr.call_args_list)
        self.assertIn('/cambiar-contrasena/', salida_consola)
