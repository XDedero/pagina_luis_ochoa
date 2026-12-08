from io import BytesIO
import json
import sqlite3
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import BaseCommand, CommandError, call_command
from django.core.management.color import no_style
from django.db import connection, transaction

from app_web.almacenamiento import SupabaseStorage
from app_web.imagenes import optimizar_imagen_webp
from app_web.paletas import PALETA_POR_DEFECTO
from app_web.models import (
    AdministradorSitio, CampoEmpresa, CarruselSeccion, CorreoCuenta, DatosEmpresa,
    DetalleCatalogo, EntradaCatalogo, FotoCarrusel, FotoCatalogo, RespuestaSolicitud,
    SolicitudServicio,
)


class Command(BaseCommand):
    help = 'Prepara el bucket en Supabase Storage, aplica migraciones en Supabase PostgreSQL y opcionalmente migra db.sqlite3.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--migrar-sqlite',
            action='store_true',
            help='Transfiere los datos actuales de db.sqlite3 y sube las imágenes locales a Supabase Storage.',
        )

    def handle(self, *args, **options):
        if not settings.USANDO_SUPABASE_DB:
            raise CommandError(
                'Falta DATABASE_URL en .env. Agrega la URI de conexión PostgreSQL de Supabase antes de ejecutar este comando.'
            )
        if not settings.USANDO_SUPABASE_STORAGE:
            raise CommandError(
                'Faltan SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY en .env. Configúralas antes de continuar.'
            )

        storage = SupabaseStorage()
        self.stdout.write(f'Verificando bucket "{storage.bucket_name}" en Supabase Storage...')
        storage.asegurar_bucket()
        self.stdout.write(self.style.SUCCESS('Bucket de Supabase Storage listo.'))

        self.stdout.write('Ejecutando migraciones en Supabase PostgreSQL...')
        call_command('migrate', verbosity=1)
        self.stdout.write(self.style.SUCCESS('Tablas migradas correctamente en Supabase.'))

        if options['migrar_sqlite']:
            self._migrar_desde_sqlite(storage)

    def _leer_imagen_local(self, valor, carpeta):
        if not valor:
            return None, 0, 0
        if isinstance(valor, (bytes, bytearray, memoryview)):
            raw = bytes(valor)
            if not raw:
                return None, 0, 0
            webp_bytes, ancho, alto = optimizar_imagen_webp(BytesIO(raw))
            return ContentFile(webp_bytes, name=f'{carpeta}/{uuid4().hex}.webp'), ancho, alto

        ruta_str = str(valor).strip()
        if not ruta_str:
            return None, 0, 0
        ruta_local = settings.MEDIA_ROOT / ruta_str
        if not ruta_local.is_file():
            self.stderr.write(self.style.WARNING(f'Archivo local no encontrado, se omite: {ruta_local}'))
            return None, 0, 0
        with ruta_local.open('rb') as archivo:
            webp_bytes, ancho, alto = optimizar_imagen_webp(archivo)
        return ContentFile(webp_bytes, name=f'{carpeta}/{uuid4().hex}.webp'), ancho, alto

    def _columnas_tabla(self, cursor, tabla):
        filas = cursor.execute(f'PRAGMA table_info({tabla})').fetchall()
        return {fila['name'] for fila in filas}

    def _migrar_desde_sqlite(self, storage):
        ruta_sqlite = settings.BASE_DIR / 'db.sqlite3'
        if not ruta_sqlite.is_file():
            self.stdout.write(self.style.WARNING('No se encontró db.sqlite3; se omitió la migración de datos locales.'))
            return

        self.stdout.write('Leyendo datos de db.sqlite3 y subiendo imágenes a Supabase Storage...')
        conn = sqlite3.connect(ruta_sqlite)
        conn.row_factory = sqlite3.Row
        Usuario = get_user_model()

        try:
            cur = conn.cursor()

            # 1. Usuarios, correos y administrador del sitio
            mapa_usuarios = {}
            if self._columnas_tabla(cur, 'auth_user'):
                for row in cur.execute('SELECT * FROM auth_user').fetchall():
                    usuario, creado = Usuario.objects.get_or_create(
                        username=row['username'],
                        defaults={
                            'email': row['email'],
                            'password': row['password'],
                            'first_name': row['first_name'],
                            'last_name': row['last_name'],
                            'is_active': bool(row['is_active']),
                            'is_staff': bool(row['is_staff']),
                            'is_superuser': bool(row['is_superuser']),
                        },
                    )
                    if not creado:
                        usuario.email = row['email']
                        usuario.password = row['password']
                        usuario.is_active = bool(row['is_active'])
                        usuario.save(update_fields=['email', 'password', 'is_active'])
                    mapa_usuarios[row['id']] = usuario

            if self._columnas_tabla(cur, 'app_web_correocuenta'):
                for row in cur.execute('SELECT * FROM app_web_correocuenta').fetchall():
                    usuario = mapa_usuarios.get(row['usuario_id'])
                    if usuario:
                        CorreoCuenta.objects.update_or_create(
                            usuario=usuario,
                            defaults={'correo': row['correo']},
                        )

            if self._columnas_tabla(cur, 'app_web_administradorsitio'):
                admin_row = cur.execute('SELECT * FROM app_web_administradorsitio LIMIT 1').fetchone()
                if admin_row and admin_row['usuario_id'] in mapa_usuarios:
                    AdministradorSitio.objects.update_or_create(
                        id=1,
                        defaults={'usuario': mapa_usuarios[admin_row['usuario_id']]},
                    )

            # 2. Datos de empresa y ficha
            cols_empresa = self._columnas_tabla(cur, 'app_web_datosempresa')
            if cols_empresa:
                emp_row = cur.execute('SELECT * FROM app_web_datosempresa WHERE id = 1').fetchone()
                if emp_row:
                    DatosEmpresa.objects.update_or_create(
                        id=1,
                        defaults={
                            'portada_rotulo': emp_row['portada_rotulo'],
                            'portada_titulo': emp_row['portada_titulo'],
                            'portada_descripcion': emp_row['portada_descripcion'],
                            'descripcion': emp_row['descripcion'],
                            'contacto_descripcion': emp_row['contacto_descripcion'],
                            'correo': emp_row['correo'],
                            'telefono': emp_row['telefono'],
                            'contacto_nota': emp_row['contacto_nota'],
                            'servicios_intro': emp_row['servicios_intro'] if 'servicios_intro' in cols_empresa else '',
                            'proyectos_intro': emp_row['proyectos_intro'] if 'proyectos_intro' in cols_empresa else '',
                            'color_texto': emp_row['color_texto'] if 'color_texto' in cols_empresa else '',
                            'paleta_colores': (
                                emp_row['paleta_colores']
                                if 'paleta_colores' in cols_empresa
                                else PALETA_POR_DEFECTO
                            ),
                        },
                    )
                    if self._columnas_tabla(cur, 'app_web_campoempresa'):
                        empresa = DatosEmpresa.objects.get(pk=1)
                        empresa.campos.all().delete()
                        for campo in cur.execute('SELECT * FROM app_web_campoempresa ORDER BY id').fetchall():
                            CampoEmpresa.objects.create(
                                empresa=empresa,
                                etiqueta=campo['etiqueta'],
                                valor=campo['valor'],
                            )

            # 3. Catálogo e imágenes
            if self._columnas_tabla(cur, 'app_web_entradacatalogo'):
                entradas_sqlite = cur.execute('SELECT * FROM app_web_entradacatalogo ORDER BY id').fetchall()
                if entradas_sqlite:
                    with transaction.atomic():
                        FotoCatalogo.objects.all().delete()
                        DetalleCatalogo.objects.all().delete()
                        EntradaCatalogo.objects.all().delete()

                        for ent in entradas_sqlite:
                            fotos_orig = ent['fotos_originales']
                            if isinstance(fotos_orig, str):
                                try:
                                    fotos_orig = json.loads(fotos_orig)
                                except ValueError:
                                    fotos_orig = []
                            nueva_ent = EntradaCatalogo.objects.create(
                                tipo=ent['tipo'],
                                titulo=ent['titulo'],
                                descripcion=ent['descripcion'],
                                sector=ent['sector'],
                                cliente=ent['cliente'],
                                fotos_originales=fotos_orig or [],
                            )
                            detalles_sqlite = cur.execute(
                                'SELECT * FROM app_web_detallecatalogo WHERE entrada_id = ? ORDER BY id',
                                (ent['id'],),
                            ).fetchall()
                            for det in detalles_sqlite:
                                nuevo_det = DetalleCatalogo.objects.create(
                                    entrada=nueva_ent,
                                    titulo=det['titulo'],
                                    descripcion=det['descripcion'],
                                )
                                fotos_sqlite = cur.execute(
                                    'SELECT * FROM app_web_fotocatalogo WHERE detalle_id = ? ORDER BY id',
                                    (det['id'],),
                                ).fetchall()
                                for foto in fotos_sqlite:
                                    contenido, ancho, alto = self._leer_imagen_local(foto['archivo'], 'catalogo')
                                    nueva_foto = FotoCatalogo(
                                        detalle=nuevo_det,
                                        titulo=foto['titulo'],
                                        ancho=ancho,
                                        alto=alto,
                                    )
                                    if contenido is not None:
                                        ruta_subida = storage.save(contenido.name, contenido)
                                        nueva_foto.archivo.name = ruta_subida
                                    nueva_foto.save()

            # 4. Carruseles e imágenes
            cols_carrusel = self._columnas_tabla(cur, 'app_web_carruselseccion')
            if cols_carrusel:
                carruseles_sqlite = cur.execute('SELECT * FROM app_web_carruselseccion').fetchall()
                for car in carruseles_sqlite:
                    carrusel, _ = CarruselSeccion.objects.update_or_create(
                        seccion=car['seccion'],
                        defaults={
                            'duracion': car['duracion'],
                            'duracion_transicion': (
                                car['duracion_transicion'] if 'duracion_transicion' in cols_carrusel else '0.14'
                            ),
                        },
                    )
                    carrusel.fotos.all().delete()
                    fotos_car = cur.execute(
                        'SELECT * FROM app_web_fotocarrusel WHERE carrusel_id = ? ORDER BY id',
                        (car['seccion'],),
                    ).fetchall()
                    for foto in fotos_car:
                        contenido, ancho, alto = self._leer_imagen_local(foto['archivo'], 'carrusel')
                        if contenido is None:
                            continue
                        ruta_subida = storage.save(contenido.name, contenido)
                        FotoCarrusel.objects.create(
                            carrusel=carrusel,
                            texto_alternativo=foto['texto_alternativo'],
                            archivo=ruta_subida,
                            ancho=ancho,
                            alto=alto,
                        )

            # 5. Solicitudes de servicio
            cols_sol = self._columnas_tabla(cur, 'app_web_solicitudservicio')
            if cols_sol:
                for sol in cur.execute('SELECT * FROM app_web_solicitudservicio ORDER BY id').fetchall():
                    if 'contacto' in cols_sol:
                        contacto = (sol['contacto'] or '').strip()
                        correo = contacto.lower()[:254] if '@' in contacto else 'sin-correo@sacmin.local'
                        telefono = '' if '@' in contacto else contacto[:40]
                        nombre = ''
                    else:
                        correo = sol['correo']
                        telefono = sol['telefono']
                        nombre = sol['nombre']

                    if not SolicitudServicio.objects.filter(
                        correo=correo,
                        descripcion=sol['descripcion'],
                    ).exists():
                        nueva_sol = SolicitudServicio.objects.create(
                            nombre=nombre,
                            correo=correo,
                            telefono=telefono,
                            whatsapp_numero=sol['whatsapp_numero'] if 'whatsapp_numero' in cols_sol else '',
                            servicio_solicitado=sol['servicio_solicitado'] if 'servicio_solicitado' in cols_sol else '',
                            descripcion=sol['descripcion'],
                            leida=bool(sol['leida']) if 'leida' in cols_sol else False,
                            respondida=bool(sol['respondida']) if 'respondida' in cols_sol else False,
                            respondida_en=sol['respondida_en'] if 'respondida_en' in cols_sol else None,
                        )
                        if sol['creada_en']:
                            SolicitudServicio.objects.filter(pk=nueva_sol.pk).update(creada_en=sol['creada_en'])

            # Reiniciar secuencias de PostgreSQL
            modelos_reset = [
                Usuario, CorreoCuenta, DatosEmpresa, CampoEmpresa, EntradaCatalogo,
                DetalleCatalogo, FotoCatalogo, FotoCarrusel, SolicitudServicio, RespuestaSolicitud,
            ]
            sql_secuencias = connection.ops.sequence_reset_sql(no_style(), modelos_reset)
            if sql_secuencias:
                with connection.cursor() as db_cur:
                    for sentencia in sql_secuencias:
                        db_cur.execute(sentencia)
        finally:
            conn.close()

        self.stdout.write(self.style.SUCCESS('Datos e imágenes transferidos a Supabase correctamente.'))
