from decimal import Decimal
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator, validate_email
from django.db import models, transaction
from django.db.models.signals import post_delete

from .paletas import OPCIONES_PALETA, PALETA_POR_DEFECTO


CORREO_SOLICITUDES_POR_DEFECTO = 'pendejonmierdero@gmail.com'


def ruta_foto_catalogo(instance, filename):
    return f'catalogo/{uuid4().hex}.webp'


def ruta_foto_carrusel(instance, filename):
    return f'carrusel/{uuid4().hex}.webp'


class SolicitudServicio(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='solicitudes_servicio',
        verbose_name='usuario solicitante',
    )
    nombre = models.CharField('nombre o empresa', max_length=150, blank=True)
    correo = models.EmailField('correo electrónico', max_length=254)
    telefono = models.CharField('teléfono', max_length=40, blank=True)
    whatsapp_numero = models.CharField(
        'número de WhatsApp', max_length=16, blank=True,
        validators=[RegexValidator(
            r'\A\+[1-9][0-9]{6,14}\Z', 'Ingresa un número de WhatsApp válido con código de país.',
        )],
    )
    servicio_solicitado = models.CharField('servicio solicitado', max_length=160, blank=True)
    descripcion = models.TextField('descripción del servicio', max_length=3000)
    notificacion_enviada = models.BooleanField('notificación enviada al correo', default=False)
    leida = models.BooleanField('leída', default=False)
    respondida = models.BooleanField('respondida', default=False)
    respondida_en = models.DateTimeField('fecha de última respuesta', null=True, blank=True)
    creada_en = models.DateTimeField('fecha de recepción', auto_now_add=True)

    class Meta:
        ordering = ['-creada_en', '-pk']
        verbose_name = 'solicitud de servicio'
        verbose_name_plural = 'solicitudes de servicio'

    def __str__(self):
        emisor = self.nombre or self.correo
        return f'{emisor} ({self.correo})'

    @property
    def enlace_whatsapp(self):
        return f'https://wa.me/{self.whatsapp_numero.removeprefix("+")}' if self.whatsapp_numero else ''


class RespuestaSolicitud(models.Model):
    solicitud = models.ForeignKey(SolicitudServicio, on_delete=models.CASCADE, related_name='respuestas')
    administrador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='respuestas_solicitudes',
    )
    correo_destino = models.EmailField('correo destinatario', max_length=254)
    asunto = models.CharField('asunto', max_length=200)
    mensaje = models.TextField('respuesta', max_length=5000)
    enviada_en = models.DateTimeField('fecha de envío', auto_now_add=True)

    class Meta:
        ordering = ['enviada_en', 'pk']
        verbose_name = 'respuesta a solicitud'
        verbose_name_plural = 'respuestas a solicitudes'

    def __str__(self):
        return f'Respuesta a {self.correo_destino}: {self.asunto}'


class CorreoCuenta(models.Model):
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    correo = models.EmailField(unique=True)


class AdministradorSitio(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='administracion_sacmin',
    )
    correo_solicitudes = models.EmailField(
        'correo de recepción de solicitudes',
        max_length=254,
        default=CORREO_SOLICITUDES_POR_DEFECTO,
    )

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name='administrador_sitio_unico')]


def obtener_correo_solicitudes_admin():
    correo = AdministradorSitio.objects.filter(pk=1).values_list('correo_solicitudes', flat=True).first()
    if correo:
        return correo.strip().lower()
    return (getattr(settings, 'ADMIN_SOLICITUDES_EMAIL', '') or CORREO_SOLICITUDES_POR_DEFECTO).strip().lower()


def obtener_correo_enlazado(usuario):
    if not usuario or not usuario.is_authenticated or not usuario.is_active:
        return ''
    correo = CorreoCuenta.objects.filter(usuario=usuario).values_list('correo', flat=True).first()
    if not correo:
        correo = getattr(usuario, 'email', '') or ''
    correo = correo.strip().lower()
    if not correo:
        return ''
    try:
        validate_email(correo)
    except ValidationError:
        return ''
    return correo


class DatosEmpresa(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    portada_rotulo = models.CharField('Identificación de la empresa', max_length=150)
    portada_titulo = models.CharField('Título de portada', max_length=180)
    portada_descripcion = models.TextField('Descripción de portada', max_length=600)
    descripcion = models.TextField('Descripción de la empresa', max_length=6000)
    contacto_descripcion = models.TextField('Introducción de contacto', max_length=1000)
    correo = models.EmailField('Correo electrónico', blank=True)
    telefono = models.CharField('Teléfono', max_length=80, blank=True)
    contacto_nota = models.CharField('Nota de contacto', max_length=240, blank=True)
    servicios_panel_titulo = models.CharField(
        'Título de presentación de Servicios',
        max_length=160,
        blank=True,
        default='Ingeniería, diagnóstico y equipamiento industrial',
    )
    servicios_panel_texto = models.TextField(
        'Texto de presentación de Servicios',
        max_length=1500,
        blank=True,
        default=(
            'Integramos servicios eléctricos, automatización, fibra óptica, redes de datos '
            'y equipamiento de medición certificado para respaldar la continuidad operacional de tu planta.'
        ),
    )
    servicios_intro = models.TextField('Texto al desplegar Servicios', max_length=500, blank=True)
    equipos_intro = models.TextField('Texto de Equipos', max_length=500, blank=True)
    proyectos_panel_titulo = models.CharField(
        'Título de presentación de Proyectos',
        max_length=160,
        blank=True,
        default='Experiencia ejecutada en planta y terreno',
    )
    proyectos_panel_texto = models.TextField(
        'Texto de presentación de Proyectos',
        max_length=1500,
        blank=True,
        default=(
            'Desarrollamos modernización de tableros, automatización de procesos, montaje de equipos '
            'y adecuaciones eléctricas industriales bajo normativa vigente.'
        ),
    )
    proyectos_intro = models.TextField('Texto al desplegar Proyectos', max_length=500, blank=True)
    color_texto = models.CharField(
        'Color general del texto', max_length=7, blank=True,
        validators=[RegexValidator(r'\A#[0-9a-fA-F]{6}\Z', 'Selecciona un color válido.')],
    )
    paleta_colores = models.CharField(
        'Paleta de colores del sitio',
        max_length=24,
        choices=OPCIONES_PALETA,
        default=PALETA_POR_DEFECTO,
    )

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name='datos_empresa_unicos')]


class CampoEmpresa(models.Model):
    empresa = models.ForeignKey(DatosEmpresa, on_delete=models.CASCADE, related_name='campos')
    etiqueta = models.CharField('Nombre del campo', max_length=100)
    valor = models.CharField('Valor', max_length=250)

    class Meta:
        ordering = ['pk']


class EntradaCatalogo(models.Model):
    class Tipo(models.TextChoices):
        SERVICIO = 'servicio', 'Servicio'
        EQUIPO = 'equipo', 'Equipo'
        PROYECTO = 'proyecto', 'Proyecto'

    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    titulo = models.CharField('Nombre', max_length=160)
    descripcion = models.TextField('Descripción', max_length=3000, blank=True)
    sector = models.CharField('Sector', max_length=155, blank=True)
    cliente = models.CharField('Cliente', max_length=155, blank=True)
    fotos_originales = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ['pk']

    def __str__(self):
        return self.titulo

    @property
    def resumen_corto(self):
        texto = (self.descripcion or '').strip()
        if texto:
            return texto
        detalles = list(self.detalles.all())
        if not detalles:
            return ''
        titulos = ', '.join(detalle.titulo for detalle in detalles[:3])
        if len(detalles) > 3:
            return f'Incluye {titulos} y {len(detalles) - 3} más.'
        return f'Incluye {titulos}.'

    @property
    def fotos_servicio(self):
        fotos = []
        for detalle in self.detalles.all():
            for foto in detalle.fotos.all():
                if foto.ancho and foto.archivo:
                    fotos.append({
                        'url_imagen': foto.url_imagen,
                        'titulo': foto.titulo,
                        'ancho': foto.ancho,
                        'alto': foto.alto,
                        'subtitulo': detalle.titulo,
                    })
        return fotos


class EspecificacionServicio(models.Model):
    entrada = models.ForeignKey(
        EntradaCatalogo,
        on_delete=models.CASCADE,
        related_name='especificaciones',
    )
    clave = models.CharField('Clave', max_length=120)
    valor = models.CharField('Valor', max_length=300)

    class Meta:
        ordering = ['pk']


class DetalleCatalogo(models.Model):
    entrada = models.ForeignKey(EntradaCatalogo, on_delete=models.CASCADE, related_name='detalles')
    titulo = models.CharField('Título', max_length=160)
    descripcion = models.TextField('Descripción', max_length=3000)

    class Meta:
        ordering = ['pk']


class FotoCatalogo(models.Model):
    detalle = models.ForeignKey(DetalleCatalogo, on_delete=models.CASCADE, related_name='fotos')
    titulo = models.CharField('Título de la imagen', max_length=160)
    archivo = models.ImageField('Imagen', upload_to=ruta_foto_catalogo, max_length=300, blank=True)
    ancho = models.PositiveIntegerField(default=0)
    alto = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['pk']

    @property
    def url_imagen(self):
        return self.archivo.url if self.archivo else ''


class CarruselSeccion(models.Model):
    class Seccion(models.TextChoices):
        SERVICIOS = 'servicios', 'Servicios'
        EQUIPOS = 'equipos', 'Equipos'
        PROYECTOS = 'proyectos', 'Proyectos'
        SOBRE_NOSOTROS = 'sobre-nosotros', 'Sobre nosotros'

    seccion = models.CharField(max_length=15, choices=Seccion.choices, primary_key=True)
    duracion = models.DecimalField(
        'Segundos por imagen', max_digits=6, decimal_places=2,
        default=Decimal('3.50'), validators=[MinValueValidator(Decimal('0.01'))],
    )
    duracion_transicion = models.DecimalField(
        'Duración del deslizamiento (segundos)', max_digits=6, decimal_places=2,
        default=Decimal('0.14'), validators=[MinValueValidator(Decimal('0.01'))],
    )

    @property
    def intervalo_ms(self):
        return int(self.duracion * 1000)

    @property
    def transicion_ms(self):
        return int(self.duracion_transicion * 1000)


class FotoCarrusel(models.Model):
    carrusel = models.ForeignKey(CarruselSeccion, on_delete=models.CASCADE, related_name='fotos')
    texto_alternativo = models.CharField('Descripción de la imagen (opcional)', max_length=160, blank=True)
    archivo = models.ImageField('Imagen', upload_to=ruta_foto_carrusel, max_length=300, blank=True)
    ancho = models.PositiveIntegerField(default=0)
    alto = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['pk']

    @property
    def url_imagen(self):
        return self.archivo.url if self.archivo else ''


def _eliminar_archivo_al_confirmar(sender, instance, **kwargs):
    archivo = getattr(instance, 'archivo', None)
    if archivo and archivo.name:
        almacenamiento = archivo.storage
        nombre = archivo.name
        transaction.on_commit(lambda: almacenamiento.delete(nombre))


post_delete.connect(_eliminar_archivo_al_confirmar, sender=FotoCatalogo)
post_delete.connect(_eliminar_archivo_al_confirmar, sender=FotoCarrusel)
