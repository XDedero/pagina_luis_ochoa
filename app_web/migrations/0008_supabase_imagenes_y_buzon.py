from io import BytesIO
from uuid import uuid4

import app_web.models
from app_web.imagenes import optimizar_imagen_webp
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import migrations, models
import django.db.models.deletion


def migrar_imagenes_a_storage(apps, schema_editor):
    alias = schema_editor.connection.alias
    modelos = (
        ('FotoCatalogo', 'catalogo'),
        ('FotoCarrusel', 'carrusel'),
    )
    for nombre_modelo, carpeta in modelos:
        modelo = apps.get_model('app_web', nombre_modelo)
        for foto in modelo.objects.using(alias).exclude(archivo=b'').iterator():
            if not foto.archivo:
                continue
            webp_bytes, ancho, alto = optimizar_imagen_webp(BytesIO(bytes(foto.archivo)))
            ruta = default_storage.save(f'{carpeta}/{uuid4().hex}.webp', ContentFile(webp_bytes))
            foto.archivo_nuevo = ruta
            foto.ancho = ancho
            foto.alto = alto
            foto.save(update_fields=['archivo_nuevo', 'ancho', 'alto'])


def migrar_solicitudes(apps, schema_editor):
    alias = schema_editor.connection.alias
    SolicitudServicio = apps.get_model('app_web', 'SolicitudServicio')
    for solicitud in SolicitudServicio.objects.using(alias).all():
        contacto = (solicitud.contacto or '').strip()
        if '@' in contacto:
            solicitud.correo = contacto.lower()[:254]
        else:
            solicitud.telefono = contacto[:40]
            solicitud.correo = 'sin-correo@sacmin.local'
        solicitud.save(update_fields=['correo', 'telefono'])


class Migration(migrations.Migration):

    dependencies = [
        ('app_web', '0007_duracion_transicion_carrusel'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='fotocatalogo',
            name='archivo_nuevo',
            field=models.ImageField(
                blank=True,
                default='',
                max_length=300,
                upload_to=app_web.models.ruta_foto_catalogo,
                verbose_name='Imagen',
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='fotocarrusel',
            name='archivo_nuevo',
            field=models.ImageField(
                blank=True,
                default='',
                max_length=300,
                upload_to=app_web.models.ruta_foto_carrusel,
                verbose_name='Imagen',
            ),
            preserve_default=False,
        ),
        migrations.RunPython(migrar_imagenes_a_storage, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='fotocatalogo',
            name='archivo',
        ),
        migrations.RemoveField(
            model_name='fotocarrusel',
            name='archivo',
        ),
        migrations.RenameField(
            model_name='fotocatalogo',
            old_name='archivo_nuevo',
            new_name='archivo',
        ),
        migrations.RenameField(
            model_name='fotocarrusel',
            old_name='archivo_nuevo',
            new_name='archivo',
        ),
        migrations.AddField(
            model_name='solicitudservicio',
            name='correo',
            field=models.EmailField(default='', max_length=254, verbose_name='correo electrónico'),
        ),
        migrations.AddField(
            model_name='solicitudservicio',
            name='leida',
            field=models.BooleanField(default=False, verbose_name='leída'),
        ),
        migrations.AddField(
            model_name='solicitudservicio',
            name='nombre',
            field=models.CharField(blank=True, max_length=150, verbose_name='nombre o empresa'),
        ),
        migrations.AddField(
            model_name='solicitudservicio',
            name='respondida',
            field=models.BooleanField(default=False, verbose_name='respondida'),
        ),
        migrations.AddField(
            model_name='solicitudservicio',
            name='respondida_en',
            field=models.DateTimeField(blank=True, null=True, verbose_name='fecha de última respuesta'),
        ),
        migrations.AddField(
            model_name='solicitudservicio',
            name='telefono',
            field=models.CharField(blank=True, max_length=40, verbose_name='teléfono'),
        ),
        migrations.RunPython(migrar_solicitudes, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='solicitudservicio',
            name='contacto',
        ),
        migrations.AlterField(
            model_name='solicitudservicio',
            name='correo',
            field=models.EmailField(max_length=254, verbose_name='correo electrónico'),
        ),
        migrations.CreateModel(
            name='RespuestaSolicitud',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('correo_destino', models.EmailField(max_length=254, verbose_name='correo destinatario')),
                ('asunto', models.CharField(max_length=200, verbose_name='asunto')),
                ('mensaje', models.TextField(max_length=5000, verbose_name='respuesta')),
                ('enviada_en', models.DateTimeField(auto_now_add=True, verbose_name='fecha de envío')),
                (
                    'administrador',
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='respuestas_solicitudes',
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    'solicitud',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='respuestas',
                        to='app_web.solicitudservicio',
                    ),
                ),
            ],
            options={
                'verbose_name': 'respuesta a solicitud',
                'verbose_name_plural': 'respuestas a solicitudes',
                'ordering': ['enviada_en', 'pk'],
            },
        ),
    ]
