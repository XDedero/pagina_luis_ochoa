from io import BytesIO
from pathlib import Path
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image
from storage3.exceptions import StorageException

from .models import (
    AdministradorSitio, CarruselSeccion, CorreoCuenta, DatosEmpresa, DetalleCatalogo,
    EntradaCatalogo, obtener_correo_solicitudes_admin,
)
from .paletas import PALETAS_SITIO, PALETA_POR_DEFECTO


class EdicionTests(TestCase):
    contrasena = 'Inicio4729'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.temp_media = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp_media.cleanup)
        cls.media_override = override_settings(MEDIA_ROOT=Path(cls.temp_media.name))
        cls.media_override.enable()
        cls.addClassCleanup(cls.media_override.disable)

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()
        cls.admin = Usuario.objects.create_user('administrador', 'administrador@example.com', cls.contrasena)
        AdministradorSitio.objects.create(usuario=cls.admin)
        CorreoCuenta.objects.create(usuario=cls.admin, correo=cls.admin.email)
        cls.normal = Usuario.objects.create_user('visitante', 'visitante@example.com', cls.contrasena)

    def test_solo_el_administrador_asignado_ve_y_puede_usar_la_edicion(self):
        rutas = (
            reverse('configurar_cuenta'),
            reverse('buzon_mensajes'),
            reverse('configurar_datos', args=['contacto']),
            reverse('configurar_datos', args=['servicios']),
            reverse('configurar_datos', args=['equipos']),
            reverse('configurar_datos', args=['proyectos']),
            reverse('configurar_datos', args=['apariencia']),
            reverse('configurar_carrusel', args=['equipos']),
            reverse('configurar_carrusel', args=['proyectos']),
            reverse('gestionar_catalogo', args=['servicio']),
            reverse('gestionar_catalogo', args=['equipo']),
            reverse('agregar_catalogo', args=['proyecto']),
        )
        for ruta in rutas:
            self.assertEqual(self.client.get(ruta).status_code, 403)
        self.client.force_login(self.normal)
        inicio = self.client.get(reverse('inicio'))
        for ruta in rutas:
            self.assertNotContains(inicio, ruta)
            self.assertEqual(self.client.get(ruta).status_code, 403)
            self.assertEqual(self.client.post(ruta).status_code, 403)

        self.client.force_login(self.admin)
        inicio = self.client.get(reverse('inicio'))
        self.assertContains(inicio, 'class="boton-configuracion"', count=9)
        self.assertContains(inicio, 'class="boton-configuracion servicio-producto__config"', count=2)
        self.assertContains(inicio, reverse('configurar_cuenta'))
        self.assertContains(inicio, reverse('buzon_mensajes'))
        html_inicio = inicio.content.decode('utf-8')
        self.assertNotIn('barra-escalera', html_inicio)
        self.assertNotIn('Aún no hay campos técnicos clave/valor cargados', html_inicio)
        self.assertNotIn('class="servicio-especificaciones"', html_inicio)
        self.assertLess(html_inicio.index('id="inicio"'), html_inicio.index('class="hero__logo"'))
        self.assertLess(html_inicio.index('class="hero__logo"'), html_inicio.index('id="modelos-3d"'))
        self.assertLess(html_inicio.index('id="modelos-3d"'), html_inicio.index('id="sobre-nosotros"'))
        self.assertIn(reverse('animacion_3d', args=['fluke-1625']), html_inicio)
        self.assertIn(reverse('animacion_3d', args=['fluke-1773']), html_inicio)
        self.assertIn(reverse('animacion_3d', args=['fluke-435-ii']), html_inicio)
        self.assertIn(reverse('animacion_3d', args=['fluke-thermal']), html_inicio)
        self.assertIn('Fluke 1625 — Comprobador de Tierra', html_inicio)
        self.assertIn('Fluke 1773 — Analizador de Calidad Eléctrica', html_inicio)
        self.assertIn('Fluke 435 Serie II — Analizador de Energía', html_inicio)
        self.assertIn('Fluke Thermal — Cámara Termográfica', html_inicio)
        bloque_modelos = html_inicio[html_inicio.index('id="modelos-3d"'):html_inicio.index('id="sobre-nosotros"')]
        self.assertIn('href="#equipos"', bloque_modelos)
        self.assertNotIn('id="equipos" aria-labelledby="titulo-equipos"', html_inicio)
        self.assertNotIn('id="catalogo-servicios"', html_inicio)
        self.assertLess(html_inicio.index('#sobre-nosotros'), html_inicio.index('#servicios'))
        self.assertLess(html_inicio.index('#servicios'), html_inicio.index('#proyectos'))
        self.assertLess(html_inicio.index('id="sobre-nosotros"'), html_inicio.index('id="carrusel-sobre-nosotros"'))
        self.assertLess(html_inicio.index('id="carrusel-sobre-nosotros"'), html_inicio.index('id="catalogo-sobre-nosotros"'))
        self.assertLess(html_inicio.index('id="catalogo-sobre-nosotros"'), html_inicio.index('ficha-empresa--tarjetas'))
        self.assertLess(html_inicio.index('ficha-empresa--tarjetas'), html_inicio.index('id="servicios"'))
        self.assertLess(html_inicio.index('id="servicios"'), html_inicio.index('servicios-productos'))
        self.assertLess(html_inicio.index('servicios-productos'), html_inicio.index('id="equipos"'))
        self.assertLess(html_inicio.index('id="equipos"'), html_inicio.index('id="proyectos"'))
        self.assertLess(html_inicio.index('id="proyectos"'), html_inicio.index('id="contacto"'))
        bloque_servicios = html_inicio[html_inicio.index('id="servicios"'):html_inicio.index('id="proyectos"')]
        self.assertNotIn('carrusel-seccion__barra', bloque_servicios)
        self.assertIn('data-catalogo-seccion', html_inicio)
        self.assertIn('data-catalogo-desplegable aria-hidden="true"', html_inicio)
        self.assertIn('data-catalogo-hoja', html_inicio)
        self.assertIn('data-alternar-catalogo="atras"', html_inicio)
        self.assertIn('data-alternar-catalogo="adelante"', html_inicio)
        self.assertNotIn('boton-cambio-catalogo', html_inicio)
        self.assertIn('data-visor-prev', html_inicio)
        self.assertIn('data-visor-next', html_inicio)
        self.assertIn('data-solicitar-servicio', html_inicio)
        self.assertLess(html_inicio.index('id="servicios"'), html_inicio.index('data-alternar-catalogo="atras"'))
        self.assertLess(html_inicio.index('data-alternar-catalogo="atras"'), html_inicio.index('data-panel-catalogo="servicios">'))
        self.assertLess(html_inicio.index('data-panel-catalogo="servicios">'), html_inicio.index('id="equipos" data-panel-catalogo="equipos" hidden'))
        self.assertLess(html_inicio.index('data-alternar-catalogo="adelante"'), html_inicio.index('id="proyectos"'))
        self.assertContains(inicio, 'Analizador de calidad eléctrica')
        self.assertContains(inicio, '3 características')
        self.assertEqual(self.client.get(rutas[-1]).status_code, 200)
        cliente_csrf = Client(enforce_csrf_checks=True)
        cliente_csrf.force_login(self.admin)
        self.assertEqual(cliente_csrf.post(rutas[2]).status_code, 403)

    def imagen(self, tamano=(16, 10)):
        salida = BytesIO()
        Image.new('RGB', tamano, 'steelblue').save(salida, format='PNG')
        return SimpleUploadedFile('foto.png', salida.getvalue(), content_type='image/png')

    def datos_catalogo(self, cantidad, *, imagenes=True):
        datos = {
            'titulo': 'Nueva instalación',
            'sector': 'Industria',
            'cliente': 'Cliente de prueba',
            'descripcion': 'Descripción general del proyecto.',
            'detalles-TOTAL_FORMS': cantidad,
            'detalles-INITIAL_FORMS': 0,
        }
        for indice in range(cantidad):
            detalle = f'detalles-{indice}'
            fotos = f'{detalle}-fotos'
            datos.update({
                f'{detalle}-titulo': f'Etapa {indice + 1}',
                f'{detalle}-descripcion': 'Descripción de esta etapa.',
                f'{fotos}-TOTAL_FORMS': 1,
                f'{fotos}-INITIAL_FORMS': 0,
                f'{fotos}-0-titulo': f'Imagen del montaje {indice + 1}',
            })
            if imagenes:
                datos[f'{fotos}-0-imagen'] = self.imagen()
        return datos

    def test_publica_catalogos_con_fotos_webp_optimizadas_para_visitantes(self):
        self.client.force_login(self.admin)
        for tipo, seccion in (('servicio', 'servicios'), ('equipo', 'equipos'), ('proyecto', 'proyectos')):
            with self.subTest(tipo=tipo):
                ruta = reverse('agregar_catalogo', args=[tipo])
                formulario = self.client.get(ruta)
                if tipo == 'equipo':
                    self.assertContains(formulario, 'Nombre del equipo')
                    self.assertContains(formulario, 'Características del equipo')
                    self.assertContains(formulario, 'Agregar característica')
                for indice in range(2):
                    self.assertContains(formulario, f'name="detalles-{indice}-fotos-0-imagen"')
                datos = self.datos_catalogo(3)
                datos['detalles-0-fotos-0-imagen'] = self.imagen((2000, 1000))
                respuesta = self.client.post(ruta, datos)
                self.assertRedirects(respuesta, f'/#{seccion}')
                entrada = EntradaCatalogo.objects.get(tipo=tipo, titulo='Nueva instalación')
                self.assertEqual(entrada.detalles.count(), 3)
                foto = entrada.detalles.first().fotos.get()
                self.assertTrue(foto.archivo.name.startswith('catalogo/'))
                self.assertTrue(foto.archivo.name.endswith('.webp'))
                self.assertEqual((foto.ancho, foto.alto), (1280, 640))

                visitante = Client()
                portada = visitante.get(reverse('inicio'))
                self.assertContains(portada, foto.url_imagen)
                self.assertContains(portada, f'aria-label="Ampliar {foto.titulo}"')
                imagen = visitante.get(reverse('foto_catalogo', args=[foto.pk]))
                self.assertEqual(imagen.status_code, 200)
                self.assertEqual(imagen['Content-Type'], 'image/webp')
                self.assertEqual(Image.open(BytesIO(imagen.content)).size, (1280, 640))

    def test_elimina_servicios_y_proyectos_con_confirmacion_y_limpia_sus_imagenes(self):
        self.client.force_login(self.admin)
        visitante = Client()
        visitante.force_login(self.normal)
        cliente_csrf = Client(enforce_csrf_checks=True)
        cliente_csrf.force_login(self.admin)

        for tipo, otro_tipo in (('servicio', 'proyecto'), ('equipo', 'servicio'), ('proyecto', 'servicio')):
            with self.subTest(tipo=tipo):
                datos = self.datos_catalogo(2)
                datos['titulo'] = f'Entrada para eliminar ({tipo})'
                self.client.post(reverse('agregar_catalogo', args=[tipo]), datos)
                entrada = EntradaCatalogo.objects.get(tipo=tipo, titulo=datos['titulo'])
                foto = entrada.detalles.first().fotos.get()
                ruta = reverse('eliminar_catalogo', args=[tipo, entrada.pk])
                catalogo = reverse('gestionar_catalogo', args=[tipo])

                self.assertContains(self.client.get(catalogo), ruta)
                self.assertContains(self.client.get(reverse('editar_catalogo', args=[tipo, entrada.pk])), ruta)
                self.assertContains(self.client.get(ruta), 'Confirmar eliminación')
                self.assertEqual(visitante.get(ruta).status_code, 403)
                self.assertEqual(visitante.post(ruta).status_code, 403)
                self.assertEqual(cliente_csrf.post(ruta).status_code, 403)
                self.assertEqual(self.client.post(reverse('eliminar_catalogo', args=[otro_tipo, entrada.pk])).status_code, 404)
                self.assertContains(visitante.get(reverse('inicio')), entrada.titulo)
                self.assertTrue(foto.archivo.storage.exists(foto.archivo.name))

                with self.captureOnCommitCallbacks(execute=True):
                    respuesta = self.client.post(ruta, follow=True)
                self.assertRedirects(respuesta, catalogo)
                self.assertContains(respuesta, 'Se eliminó')
                self.assertFalse(EntradaCatalogo.objects.filter(pk=entrada.pk).exists())
                self.assertFalse(foto.archivo.storage.exists(foto.archivo.name))
                self.assertNotContains(visitante.get(reverse('inicio')), entrada.titulo)
                self.assertEqual(self.client.get(ruta).status_code, 404)

    def test_publica_png_con_transparencia_de_color_sin_recortar_el_lienzo(self):
        self.client.force_login(self.admin)
        original = Image.new('RGB', (32, 12), 'white')
        original.paste('steelblue', (16, 0, 32, 12))
        salida = BytesIO()
        original.save(salida, format='PNG', transparency=(255, 255, 255))
        datos = self.datos_catalogo(2)
        datos['detalles-0-fotos-0-imagen'] = SimpleUploadedFile('fondo.png', salida.getvalue(), 'image/png')
        self.assertRedirects(self.client.post(reverse('agregar_catalogo', args=['servicio']), datos), '/#servicios')

        entrada = EntradaCatalogo.objects.get(tipo='servicio', titulo='Nueva instalación')
        foto = entrada.detalles.first().fotos.get()
        visitante = Client()
        self.assertContains(visitante.get(reverse('inicio')), foto.url_imagen)
        for ruta, formato in (('foto_catalogo', 'webp'), ('foto_catalogo_compatible', 'png')):
            with self.subTest(formato=formato):
                url = reverse(ruta, args=[foto.pk])
                respuesta = visitante.get(url)
                self.assertEqual(respuesta['Content-Type'], f'image/{formato}')
                with Image.open(BytesIO(respuesta.content)) as imagen:
                    self.assertEqual(imagen.size, original.size)
                    self.assertEqual(imagen.getchannel('A').getbbox(), (16, 0, 32, 12))

    def test_rechaza_catalogo_incompleto_sin_guardar_partes(self):
        self.client.force_login(self.admin)
        ruta = reverse('agregar_catalogo', args=['servicio'])
        for datos in (
            self.datos_catalogo(1),
            self.datos_catalogo(2, imagenes=False),
            {**self.datos_catalogo(2), 'detalles-1-descripcion': ''},
            {**self.datos_catalogo(2), 'detalles-1-fotos-0-titulo': ''},
            {
                **self.datos_catalogo(2),
                'detalles-1-fotos-0-imagen': SimpleUploadedFile('no-es-imagen.png', b'texto'),
            },
        ):
            with self.subTest(campos=len(datos)):
                respuesta = self.client.post(ruta, datos)
                self.assertEqual(respuesta.status_code, 200)
                self.assertFalse(EntradaCatalogo.objects.filter(titulo='Nueva instalación').exists())

    def test_edita_el_servicio_y_conserva_las_fotos_que_ya_estan_publicadas(self):
        self.client.force_login(self.admin)
        self.assertRedirects(
            self.client.post(reverse('agregar_catalogo', args=['servicio']), self.datos_catalogo(2)), '/#servicios',
        )
        entrada = EntradaCatalogo.objects.get(tipo='servicio', titulo='Nueva instalación')
        ruta = reverse('editar_catalogo', args=['servicio', entrada.pk])
        datos = self.datos_catalogo(2, imagenes=False)
        datos.update({'titulo': 'Instalación actualizada', 'detalles-INITIAL_FORMS': 2})
        for indice, detalle in enumerate(entrada.detalles.all()):
            foto = detalle.fotos.get()
            datos.update({
                f'detalles-{indice}-id': detalle.pk,
                f'detalles-{indice}-fotos-INITIAL_FORMS': 1,
                f'detalles-{indice}-fotos-0-id': foto.pk,
            })
        self.assertRedirects(self.client.post(ruta, datos), '/#servicios')
        entrada.refresh_from_db()
        self.assertEqual(entrada.titulo, 'Instalación actualizada')
        foto_actual = entrada.detalles.first().fotos.get()
        self.assertTrue(foto_actual.archivo.name)

        respuesta = self.client.post(ruta, {**datos, 'detalles-0-fotos-0-DELETE': 'on'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(entrada.detalles.first().fotos.get().archivo.name)

        # Reemplazar imagen elimina el archivo anterior tras confirmar la transacción
        nombre_anterior = foto_actual.archivo.name
        storage = foto_actual.archivo.storage
        self.assertTrue(storage.exists(nombre_anterior))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertRedirects(
                self.client.post(ruta, {**datos, 'detalles-0-fotos-0-imagen': self.imagen()}),
                '/#servicios',
            )
        foto_actual.refresh_from_db()
        self.assertNotEqual(foto_actual.archivo.name, nombre_anterior)
        self.assertFalse(storage.exists(nombre_anterior))
        self.assertTrue(storage.exists(foto_actual.archivo.name))

    def test_edita_descripcion_contacto_y_ficha_publica(self):
        self.client.force_login(self.admin)
        empresa = DatosEmpresa.objects.get(pk=1)
        campos = list(empresa.campos.all())
        datos = {'descripcion': 'Nueva descripción.\n\nSegundo párrafo.', 'campos-TOTAL_FORMS': 4,
                 'campos-INITIAL_FORMS': 3, 'campos-3-etiqueta': 'Cobertura', 'campos-3-valor': 'Sur de Chile'}
        for indice, campo in enumerate(campos):
            datos.update({
                f'campos-{indice}-id': campo.pk,
                f'campos-{indice}-etiqueta': campo.etiqueta,
                f'campos-{indice}-valor': campo.valor,
            })
        datos['campos-0-valor'] = '2015'
        self.assertRedirects(
            self.client.post(reverse('configurar_datos', args=['sobre-nosotros']), datos), '/#sobre-nosotros',
        )
        self.assertRedirects(self.client.post(reverse('configurar_datos', args=['contacto']), {
            'contacto_descripcion': 'Atención de lunes a viernes.',
            'correo': 'nuevo@example.com',
            'telefono': '+56 9 5555 5599',
        }), '/#contacto')
        respuesta = Client().get(reverse('inicio'))
        for contenido in ('Segundo párrafo.', '2015', 'Sur de Chile', 'nuevo@example.com', '+56 9 5555 5599'):
            self.assertContains(respuesta, contenido)

    def test_edita_y_oculta_los_textos_de_las_cabeceras(self):
        visitante = Client()
        inicio = visitante.get(reverse('inicio'))
        self.assertNotContains(inicio, 'Apoyamos la instalación, la puesta en marcha')
        self.assertNotContains(inicio, 'Los casos marcados como ilustrativos')
        self.assertContains(inicio, 'Ingeniería, diagnóstico y equipamiento industrial')
        self.assertContains(inicio, 'Experiencia ejecutada en planta y terreno')
        self.client.force_login(self.admin)
        for tipo, seccion, campo in (
            ('servicio', 'servicios', 'servicios_intro'),
            ('equipo', 'equipos', 'equipos_intro'),
            ('proyecto', 'proyectos', 'proyectos_intro'),
        ):
            with self.subTest(seccion=seccion):
                ruta = reverse('configurar_datos', args=[seccion])
                catalogo = self.client.get(reverse('gestionar_catalogo', args=[tipo]))
                self.assertContains(catalogo, ruta)
                texto = f'Texto de {seccion}'
                self.assertRedirects(self.client.post(ruta, {campo: texto}), f'/#{seccion}')
                self.assertContains(visitante.get(reverse('inicio')), texto)
                self.assertRedirects(self.client.post(ruta, {campo: ''}), f'/#{seccion}')
                self.assertNotContains(visitante.get(reverse('inicio')), texto)

        for seccion, campo_titulo, campo_texto in (
            ('servicios', 'servicios_panel_titulo', 'servicios_panel_texto'),
            ('proyectos', 'proyectos_panel_titulo', 'proyectos_panel_texto'),
        ):
            ruta = reverse('configurar_datos', args=[seccion])
            self.assertRedirects(self.client.post(ruta, {
                campo_titulo: f'Título panel {seccion}',
                campo_texto: f'Descripción panel {seccion}',
            }), f'/#{seccion}')
            portada = visitante.get(reverse('inicio'))
            self.assertContains(portada, f'Título panel {seccion}')
            self.assertContains(portada, f'Descripción panel {seccion}')

    def test_solo_administrador_cambia_paleta_de_colores_visible_para_todos_los_usuarios(self):
        visitante = Client()
        portada_visitante = visitante.get(reverse('inicio'))
        self.assertContains(portada_visitante, f'data-paleta="{PALETA_POR_DEFECTO}"')
        self.assertNotContains(portada_visitante, 'color-texto-personal')
        self.assertNotContains(portada_visitante, 'Cambiar paleta de colores')

        ruta_cuenta = reverse('configurar_cuenta')
        ruta_apariencia = reverse('configurar_datos', args=['apariencia'])

        # Visitante anónimo y usuario normal no pueden cambiar colores
        self.assertEqual(
            visitante.post(ruta_cuenta, {'accion': 'paleta_colores', 'paleta_colores': 'azul_cobalto'}).status_code,
            403,
        )
        cliente_normal = Client()
        cliente_normal.force_login(self.normal)
        portada_normal = cliente_normal.get(reverse('inicio'))
        self.assertNotContains(portada_normal, 'Cambiar paleta de colores')
        self.assertEqual(
            cliente_normal.post(ruta_cuenta, {'accion': 'paleta_colores', 'paleta_colores': 'azul_cobalto'}).status_code,
            403,
        )
        self.assertEqual(cliente_normal.get(ruta_apariencia).status_code, 403)

        # Solo el administrador puede cambiar la paleta desde su cuenta
        self.client.force_login(self.admin)
        self.assertRedirects(
            self.client.get(ruta_apariencia),
            f'{ruta_cuenta}#paleta-colores',
            fetch_redirect_response=False,
        )
        pantalla_cuenta = self.client.get(ruta_cuenta)
        self.assertNotContains(pantalla_cuenta, 'Solo tu cuenta administradora puede modificar estos colores.')
        for paleta in PALETAS_SITIO:
            self.assertContains(pantalla_cuenta, paleta['nombre'])
            self.assertContains(pantalla_cuenta, f'value="{paleta["codigo"]}"')

        invalida = self.client.post(ruta_cuenta, {'accion': 'paleta_colores', 'paleta_colores': 'inexistente'})
        self.assertContains(invalida, 'Selecciona una paleta de colores válida.')
        self.assertEqual(DatosEmpresa.objects.get(pk=1).paleta_colores, PALETA_POR_DEFECTO)

        for codigo in ('azul_cobalto', 'marfil_acero', 'noche_violeta', 'arena_terracota'):
            with self.subTest(paleta=codigo):
                respuesta = self.client.post(
                    ruta_cuenta,
                    {'accion': 'paleta_colores', 'paleta_colores': codigo},
                    follow=True,
                )
                self.assertRedirects(respuesta, f'{ruta_cuenta}#paleta-colores')
                for vista in ('inicio', 'iniciar_sesion', 'crear_cuenta', 'solicitar_cambio_contrasena'):
                    self.assertContains(visitante.get(reverse(vista)), f'data-paleta="{codigo}"')
                self.assertContains(cliente_normal.get(reverse('inicio')), f'data-paleta="{codigo}"')

        restaurada = self.client.post(
            ruta_cuenta,
            {'accion': 'paleta_colores', 'restaurar_paleta': '1'},
            follow=True,
        )
        self.assertRedirects(restaurada, f'{ruta_cuenta}#paleta-colores')
        self.assertContains(restaurada, 'Se restauró la paleta de colores original del sitio.')
        self.assertContains(visitante.get(reverse('inicio')), f'data-paleta="{PALETA_POR_DEFECTO}"')

    def datos_carrusel(self, duracion, cantidad):
        datos = {'duracion': duracion, 'fotos-TOTAL_FORMS': cantidad, 'fotos-INITIAL_FORMS': 0}
        for i in range(cantidad):
            datos[f'fotos-{i}-imagen'] = self.imagen()
        return datos

    def test_publica_los_tres_carruseles_con_duraciones_independientes(self):
        self.client.force_login(self.admin)
        tiempos = {
            'servicios': ('3.50', 3500, '0.35', 350),
            'proyectos': ('5', 5000, '0.70', 700),
            'sobre-nosotros': ('1.25', 1250, '0.20', 200),
        }
        visitante = Client()
        for seccion, (duracion, milisegundos, transicion, transicion_ms) in tiempos.items():
            with self.subTest(seccion=seccion):
                ruta = reverse('configurar_carrusel', args=[seccion])
                datos = {**self.datos_carrusel(duracion, 2), 'duracion_transicion': transicion}
                self.assertRedirects(self.client.post(ruta, datos), f'/#{seccion}')
                carrusel = CarruselSeccion.objects.get(pk=seccion)
                self.assertEqual(carrusel.intervalo_ms, milisegundos)
                self.assertEqual(carrusel.transicion_ms, transicion_ms)
                foto = carrusel.fotos.first()
                portada = visitante.get(reverse('inicio'))
                self.assertContains(portada, f'id="carrusel-{seccion}"')
                self.assertContains(portada, 'data-carrusel-compacto')
                self.assertContains(portada, f'data-intervalo="{milisegundos}"')
                self.assertContains(portada, f'data-duracion-transicion="{transicion_ms}"')
                self.assertContains(portada, foto.url_imagen)
                self.assertEqual(visitante.get(reverse('foto_carrusel', args=[foto.pk]))['Content-Type'], 'image/webp')

    def test_limita_las_imagenes_y_rechaza_cambios_incompletos(self):
        self.client.force_login(self.admin)
        ruta = reverse('configurar_carrusel', args=['servicios'])
        respuesta = self.client.post(ruta, self.datos_carrusel('3.5', 11))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(CarruselSeccion.objects.exists())

        self.assertRedirects(self.client.post(ruta, self.datos_carrusel('3.5', 10)), '/#servicios')
        respuesta = self.client.post(ruta, self.datos_carrusel('8', 1))
        self.assertContains(respuesta, 'Las imágenes cambiaron.')
        carrusel = CarruselSeccion.objects.get(pk='servicios')
        self.assertEqual(carrusel.fotos.count(), 10)
        self.assertEqual(carrusel.intervalo_ms, 3500)
        self.assertEqual(carrusel.transicion_ms, 140)

    def test_cambia_la_transicion_sin_volver_a_subir_las_imagenes(self):
        self.client.force_login(self.admin)
        ruta = reverse('configurar_carrusel', args=['servicios'])
        self.assertRedirects(self.client.post(ruta, self.datos_carrusel('3.5', 1)), '/#servicios')
        carrusel = CarruselSeccion.objects.get(pk='servicios')
        foto = carrusel.fotos.get()
        foto.texto_alternativo = 'Descripción guardada'
        foto.save(update_fields=['texto_alternativo'])
        editor = self.client.get(ruta)
        self.assertContains(editor, 'Tiempo de scroll de imagen (segundos)')
        self.assertContains(editor, 'name="fotos-0-imagen"')
        self.assertNotContains(editor, 'name="fotos-0-texto_alternativo"')
        self.assertNotContains(editor, 'name="fotos-__prefix__-texto_alternativo"')
        datos = {
            'duracion': '3.5', 'fotos-TOTAL_FORMS': 1, 'fotos-INITIAL_FORMS': 1,
            'fotos-0-id': foto.pk,
        }
        respuesta = self.client.post(ruta, {**datos, 'duracion_transicion': '0'})
        self.assertTrue(respuesta.context['form'].has_error('duracion_transicion', 'min_value'))
        self.assertRedirects(
            self.client.post(ruta, {**datos, 'duracion_transicion': '0.50'}), '/#servicios',
        )
        self.assertRedirects(self.client.post(ruta, datos), '/#servicios')
        carrusel.refresh_from_db()
        self.assertEqual(carrusel.transicion_ms, 500)
        self.assertEqual(carrusel.intervalo_ms, 3500)
        self.assertEqual(carrusel.fotos.get().pk, foto.pk)
        self.assertEqual(carrusel.fotos.get().texto_alternativo, 'Descripción guardada')

    def test_configura_credenciales_y_conserva_la_sesion(self):
        self.client.force_login(self.admin)
        ruta = reverse('configurar_cuenta')
        datos = {'contrasena_actual': 'incorrecta', 'email': 'nueva@example.com', 'password': 'Segura79316'}
        self.assertContains(self.client.post(ruta, datos), 'La contraseña actual es incorrecta.')
        datos['contrasena_actual'] = self.contrasena
        self.assertRedirects(self.client.post(ruta, datos), ruta)
        self.assertEqual(self.client.get(ruta).status_code, 200)
        self.assertFalse(CorreoCuenta.objects.filter(correo=self.admin.email).exists())
        visitante = Client()
        self.assertRedirects(visitante.post(reverse('iniciar_sesion'), {
            'email': datos['email'], 'password': datos['password'],
        }), reverse('inicio'))
        self.assertContains(visitante.get(reverse('inicio')), ruta)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_administrador_cambia_correo_receptor_y_llegan_solicitudes_ahi(self):
        ruta = reverse('configurar_cuenta')
        self.assertEqual(obtener_correo_solicitudes_admin(), 'pendejonmierdero@gmail.com')

        self.client.force_login(self.normal)
        self.assertEqual(
            self.client.post(ruta, {
                'accion': 'correo_solicitudes',
                'correo_solicitudes': 'intruso@example.com',
            }).status_code,
            403,
        )

        self.client.force_login(self.admin)
        pagina_cuenta = self.client.get(ruta)
        self.assertContains(pagina_cuenta, 'Correo receptor de solicitudes')
        self.assertContains(pagina_cuenta, 'pendejonmierdero@gmail.com')

        respuesta = self.client.post(ruta, {
            'accion': 'correo_solicitudes',
            'correo_solicitudes': 'NuevoAdmin@Empresa.CL',
        }, follow=True)
        self.assertRedirects(respuesta, ruta)
        self.assertContains(respuesta, 'Las solicitudes de servicio ahora llegarán a nuevoadmin@empresa.cl.')
        self.assertEqual(obtener_correo_solicitudes_admin(), 'nuevoadmin@empresa.cl')

        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password(self.contrasena))
        self.assertContains(self.client.get(reverse('buzon_mensajes')), 'nuevoadmin@empresa.cl')

        cliente = Client()
        cliente.force_login(self.normal)
        cliente.post(reverse('inicio'), {
            'nombre': 'Cliente con cuenta',
            'telefono': '',
            'descripcion': 'Reparación de motor eléctrico.',
        })
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['nuevoadmin@empresa.cl'])
        self.assertEqual(mail.outbox[0].reply_to, [self.normal.email])

    def test_maneja_error_de_storage_al_agregar_equipo_sin_error_500(self):
        self.client.force_login(self.admin)
        ruta = reverse('agregar_catalogo', args=['equipo'])
        datos = self.datos_catalogo(2)
        datos['titulo'] = 'Equipo con fallo de almacenamiento'
        with patch(
            'django.core.files.storage.FileSystemStorage._save',
            side_effect=['catalogo/primera.webp', StorageException('Bucket error')],
        ), patch('django.core.files.storage.FileSystemStorage.delete') as mock_delete, patch(
            'app_web.vistas_edicion.logger.exception',
        ):
            respuesta = self.client.post(ruta, datos)

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'No se pudieron guardar las imágenes en Supabase Storage (StorageException: Bucket error).')
        self.assertFalse(EntradaCatalogo.objects.filter(titulo='Equipo con fallo de almacenamiento').exists())
        mock_delete.assert_called_once_with('catalogo/primera.webp')

    def test_agrupa_catalogo_por_cantidad_de_caracteristicas_y_clases_de_columnas(self):
        EntradaCatalogo.objects.create(tipo=EntradaCatalogo.Tipo.SERVICIO, titulo='Informática')
        EntradaCatalogo.objects.filter(tipo=EntradaCatalogo.Tipo.EQUIPO).delete()
        datos_grupos = [
            ('Equipo grupo uno A', 1),
            ('Equipo grupo tres A', 3),
            ('Equipo grupo dos A', 2),
            ('Equipo grupo tres B', 3),
            ('Equipo grupo dos B', 2),
        ]
        for titulo, cantidad in datos_grupos:
            entrada = EntradaCatalogo.objects.create(tipo=EntradaCatalogo.Tipo.EQUIPO, titulo=titulo)
            for indice in range(cantidad):
                DetalleCatalogo.objects.create(
                    entrada=entrada,
                    titulo=f'{titulo} det {indice}',
                    descripcion='Detalle técnico.',
                )

        respuesta = self.client.get(reverse('inicio'))
        self.assertEqual(respuesta.status_code, 200)
        html = respuesta.content.decode('utf-8')
        self.assertIn('class="servicios-productos catalogo--tres-columnas"', html)
        self.assertIn('class="servicios catalogo--cuatro-columnas" data-catalogo-tipo="equipo" style="--columnas-equipos:', html)
        self.assertIn('class="proyectos catalogo--cuatro-columnas"', html)

        posiciones = [html.index(titulo) for titulo in (
            'Equipo grupo tres A',
            'Equipo grupo tres B',
            'Equipo grupo dos A',
            'Equipo grupo dos B',
            'Equipo grupo uno A',
        )]
        self.assertEqual(posiciones, sorted(posiciones))

        EntradaCatalogo.objects.filter(tipo=EntradaCatalogo.Tipo.EQUIPO).exclude(
            titulo='Equipo grupo uno A',
        ).delete()
        html_uno = self.client.get(reverse('inicio')).content.decode('utf-8')
        self.assertIn('class="servicios catalogo--una-columna" data-catalogo-tipo="equipo"', html_uno)
        self.assertIn('portada.css?v=28', html_uno)
        self.assertIn('carruseles.css?v=18', html_uno)
        self.assertIn('nav.css?v=17', html_uno)
        self.assertIn('navegacion.js?v=7', html_uno)
        self.assertIn('carruseles.js?v=15', html_uno)
        self.assertIn('galeria.js?v=5', html_uno)
        self.assertIn('width="51" height="51"', html_uno)

        raiz = Path(__file__).resolve().parent.parent
        css_nav = (raiz / 'frontend' / 'static' / 'css' / 'nav.css').read_text(encoding='utf-8')
        self.assertIn('max-width: 75rem;', css_nav)
        self.assertIn('--altura-nav: 5.75rem;', css_nav)
        self.assertIn('--altura-nav: 4.15rem;', css_nav)
        self.assertIn('height: 95%;', css_nav)
        self.assertIn('::-webkit-scrollbar-thumb', css_nav)

        css_carruseles = (raiz / 'frontend' / 'static' / 'css' / 'carruseles.css').read_text(encoding='utf-8')
        self.assertIn('.carrusel-seccion {\n    position: relative;', css_carruseles)
        self.assertIn('grid-template-rows: auto var(--altura-seccion, auto);', css_carruseles)
        self.assertIn('grid-row: 1;', css_carruseles)
        self.assertIn('.catalogo-escenario {', css_carruseles)
        self.assertIn('.catalogo-flecha {', css_carruseles)
        self.assertIn('top: var(--centro-flechas, 15.5rem);', css_carruseles)
        self.assertIn('#proyectos .panel-seccion__subtitulo {', css_carruseles)
        self.assertIn('will-change: transform, opacity;', css_carruseles)
        self.assertNotIn('.boton-cambio-catalogo', css_carruseles)
        self.assertIn('.panel-seccion--nosotros {', css_carruseles)
        self.assertIn('.ficha-empresa--tarjetas {', css_carruseles)
        self.assertIn('grid-template-columns: minmax(0, 0.82fr) minmax(0, 1.18fr);', css_carruseles)
        self.assertIn('transform: translateX(clamp(0.75rem, 2.25vw, 2.5rem));', css_carruseles)
        self.assertIn('.cabecera-seccion__bloque {\n        flex: 0 1 auto;', css_carruseles)

        css_portada = (raiz / 'frontend' / 'static' / 'css' / 'portada.css').read_text(encoding='utf-8')
        self.assertIn('margin-inline: clamp(1rem, 3vw, 3rem) auto;', css_portada)
        self.assertIn('right: clamp(0.4rem, 1vw, 0.9rem);', css_portada)
        self.assertIn('width: clamp(11.25rem, 18vw, 19.8rem);', css_portada)
        self.assertIn('.servicio__item--modal {\n    box-sizing: border-box;', css_portada)
        self.assertNotIn('min-height: 100%;\n    padding: 0.78rem 0.85rem;', css_portada)
        self.assertIn('.seccion--servicios {\n    padding-block: clamp(1.35rem, 2.8vw, 2.25rem);', css_portada)
        self.assertIn('grid-auto-rows: 1fr;', css_portada)
        self.assertIn('.servicios[data-catalogo-tipo="equipo"]', css_portada)
        self.assertIn('.seccion--modelos-3d {', css_portada)
        self.assertIn('grid-template-columns: repeat(4, minmax(0, 1fr));', css_portada)
        self.assertIn('height: clamp(9.5rem, 13vw, 12.5rem);', css_portada)
        self.assertIn('.modelos-3d__acciones {', css_portada)
        self.assertIn('margin-top: clamp(1.65rem, 2.8vw, 2.5rem);', css_portada)
        self.assertIn('.modelo-3d:hover .modelo-3d__titulo {', css_portada)
        self.assertIn('@media not all and (min-width: 21rem)', css_portada)
        self.assertIn('.hero {\n        min-height: auto;', css_portada)
        self.assertIn('grid-auto-rows: auto;', css_portada)
        self.assertIn('color-scheme: normal;', css_portada)
        self.assertIn('margin: clamp(1.5rem, 2.75vw, 2.25rem) 0;', css_portada)
        self.assertIn('.boton-solicitar-servicio {', css_portada)
        self.assertIn('.visor-imagen__control {', css_portada)
        self.assertIn('.servicio-producto {', css_portada)
        self.assertIn('.servicio-modal {', css_portada)
        self.assertIn('.servicio__lista--malla {', css_portada)
        self.assertIn('.servicio-especificaciones {', css_portada)
        self.assertNotIn('.ficha:focus-within', css_portada)
        self.assertIn('.ficha:hover :is(h3, h4, p, .proyecto__cliente)', css_portada)
        self.assertIn('transform: translateY(-6px) scale(1.05);', css_portada)
        self.assertNotIn('min-aspect-ratio: 3/2', css_portada)
        self.assertIn('object-position: center center;', css_portada)
        self.assertIn('width: calc(100% - 1rem);', css_portada)
        self.assertNotIn('contain: size;', css_portada)

        js_navegacion = (raiz / 'frontend' / 'static' / 'js' / 'navegacion.js').read_text(encoding='utf-8')
        self.assertIn('obtenerDestinoCentrado', js_navegacion)
        self.assertIn('seleccionarServicioContacto', js_navegacion)
        self.assertIn("detail: { panel: 'equipos' }", js_navegacion)

        js_carruseles = (raiz / 'frontend' / 'static' / 'js' / 'carruseles.js').read_text(encoding='utf-8')
        bloque_conmutador = js_carruseles.split('function conectarConmutadorCatalogo')[1].split('for (const seccion of document.querySelectorAll')[0]
        self.assertNotIn('pointerenter', js_carruseles)
        self.assertIn('conectarConmutadorCatalogo', js_carruseles)
        self.assertIn('translate3d', js_carruseles)
        self.assertIn('cubic-bezier(0.25, 0.8, 0.25, 1)', js_carruseles)
        self.assertIn('--centro-flechas', bloque_conmutador)
        self.assertNotIn('conmutador.animate(', bloque_conmutador)
        self.assertNotIn('pista.animate(', bloque_conmutador)
        self.assertNotIn('reducirMovimiento.matches', bloque_conmutador)
        js_galeria = (raiz / 'frontend' / 'static' / 'js' / 'galeria.js').read_text(encoding='utf-8')
        self.assertIn('iniciarCarruselModal', js_galeria)
        self.assertIn('mostrarImagenVisor', js_galeria)

    def test_oculta_caracteristicas_desde_la_cuarta_y_muestra_boton_desplegable_en_los_tres_catalogos(self):
        for tipo, total_detalles in (
            (EntradaCatalogo.Tipo.SERVICIO, 4),
            (EntradaCatalogo.Tipo.EQUIPO, 4),
            (EntradaCatalogo.Tipo.PROYECTO, 4),
        ):
            entrada = EntradaCatalogo.objects.create(
                tipo=tipo,
                titulo=f'Entrada extendida {tipo}',
                sector='Industrial',
                cliente='Cliente prueba',
                descripcion='Descripción prueba.',
            )
            for indice in range(total_detalles):
                DetalleCatalogo.objects.create(
                    entrada=entrada,
                    titulo=f'Ítem {tipo} {indice + 1}',
                    descripcion='Detalle técnico.',
                )

        html = self.client.get(reverse('inicio')).content.decode('utf-8')
        self.assertIn('servicio__lista--cuadrado', html)
        self.assertEqual(html.count('data-alternar-detalles data-restantes="1"'), 2)
        self.assertEqual(html.count('data-caracteristica-extra hidden'), 2)
        self.assertIn('Ver 1 más', html)

    def test_administrador_configura_campos_clave_valor_y_descripcion_de_servicio(self):
        servicio = EntradaCatalogo.objects.filter(tipo=EntradaCatalogo.Tipo.SERVICIO).first()
        ruta = reverse('configurar_especificaciones_servicio', args=[servicio.pk])
        self.assertEqual(self.client.get(ruta).status_code, 403)
        self.client.force_login(self.normal)
        self.assertEqual(self.client.get(ruta).status_code, 403)

        self.client.force_login(self.admin)
        cliente_csrf = Client(enforce_csrf_checks=True)
        cliente_csrf.force_login(self.admin)
        self.assertEqual(cliente_csrf.post(ruta, {}).status_code, 403)

        formulario = self.client.get(ruta)
        self.assertContains(formulario, 'Características técnicas (clave y valor)')
        self.assertContains(formulario, 'Agregar campo clave/valor')

        datos_specs = {
            'especificaciones-TOTAL_FORMS': 2,
            'especificaciones-INITIAL_FORMS': 0,
            'especificaciones-0-clave': 'Tensión nominal',
            'especificaciones-0-valor': '1 V a 1000 V CA/CC',
            'especificaciones-1-clave': 'Instrumento',
            'especificaciones-1-valor': 'Fluke 435-II',
        }
        self.assertRedirects(self.client.post(ruta, datos_specs), '/#servicios')

        ruta_editar = reverse('editar_catalogo', args=['servicio', servicio.pk])
        form_editar = self.client.get(ruta_editar)
        self.assertContains(form_editar, 'Breve descripción del servicio')
        self.assertContains(form_editar, 'Tensión nominal')

        visitante = Client()
        portada = visitante.get(reverse('inicio'))
        self.assertContains(portada, 'class="servicio-especificaciones"', count=1)
        self.assertContains(portada, 'Tensión nominal')
        self.assertContains(portada, '1 V a 1000 V CA/CC')
        self.assertContains(portada, 'Fluke 435-II')
        self.assertNotContains(portada, ruta)
        self.assertNotContains(portada, 'Aún no hay campos técnicos clave/valor cargados')

        portada_admin = self.client.get(reverse('inicio'))
        self.assertContains(portada_admin, 'class="servicio-especificaciones"', count=1)
        self.assertNotContains(portada_admin, 'Aún no hay campos técnicos clave/valor cargados')

    def test_boton_solicitar_en_servicios_preselecciona_servicio_en_contacto(self):
        servicios = list(EntradaCatalogo.objects.filter(tipo=EntradaCatalogo.Tipo.SERVICIO))
        elegido = servicios[-1]
        portada = self.client.get(reverse('inicio'))
        self.assertContains(portada, f'data-solicitar-servicio="{elegido.pk}"')
        self.assertContains(portada, f'href="/?servicio={elegido.pk}#contacto"')

        cliente = Client()
        cliente.force_login(self.normal)
        respuesta = cliente.get(f"{reverse('inicio')}?servicio={elegido.pk}")
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, f'<option value="{elegido.pk}" selected>{elegido.titulo}</option>', html=False)
        # Parámetro inválido o inexistente no falla al cargar la portada
        self.assertEqual(cliente.get(f"{reverse('inicio')}?servicio=abc").status_code, 200)
        self.assertEqual(cliente.get(f"{reverse('inicio')}?servicio=999999").status_code, 200)

    def test_sirve_animaciones_3d_transparentes_y_ordena_equipos_por_texto(self):
        for slug in ('fluke-1625', 'fluke-1773', 'fluke-435-ii', 'fluke-thermal'):
            with self.subTest(slug=slug):
                respuesta = self.client.get(reverse('animacion_3d', args=[slug]))
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(respuesta['X-Frame-Options'], 'SAMEORIGIN')
                self.assertIn('text/html', respuesta['Content-Type'])
                cuerpo = respuesta.content.decode('utf-8')
                self.assertIn('background: transparent !important;', cuerpo)
                self.assertIn('color-scheme: normal;', cuerpo)
                self.assertIn('controls.enableZoom = false;', cuerpo)
                self.assertIn('class="pill-btn active" id="btn-play"', cuerpo)
                self.assertIn('hoverGlow', cuerpo)
                self.assertIn('drop-shadow(0 0 18px rgba(245, 158, 11, 0.42))', cuerpo)
                for eliminado in ('btn-kickstand', 'btn-lcd', 'btn-screen', 'btn-cap', 'btn-reset', 'hover-dock', 'data-mode='):
                    self.assertNotIn(eliminado, cuerpo)
        self.assertEqual(self.client.get(reverse('animacion_3d', args=['inexistente'])).status_code, 404)

        EntradaCatalogo.objects.filter(tipo=EntradaCatalogo.Tipo.EQUIPO).delete()
        corto = EntradaCatalogo.objects.create(tipo=EntradaCatalogo.Tipo.EQUIPO, titulo='Equipo corto')
        DetalleCatalogo.objects.create(entrada=corto, titulo='Resumen', descripcion='Texto breve.')
        largo = EntradaCatalogo.objects.create(tipo=EntradaCatalogo.Tipo.EQUIPO, titulo='Equipo con mucho texto')
        DetalleCatalogo.objects.create(
            entrada=largo,
            titulo='Especificación extensa',
            descripcion='Descripción detallada ' * 20,
        )
        DetalleCatalogo.objects.create(
            entrada=largo,
            titulo='Segunda especificación extensa',
            descripcion='Más detalles técnicos ' * 15,
        )

        html = self.client.get(reverse('inicio')).content.decode('utf-8')
        self.assertLess(html.index('Equipo con mucho texto'), html.index('Equipo corto'))
        self.assertIn('--columnas-equipos:', html)
