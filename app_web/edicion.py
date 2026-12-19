from uuid import uuid4

from django import forms
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.forms import BaseInlineFormSet, inlineformset_factory
from PIL import Image

from .forms import CredencialesForm, Usuario
from .imagenes import optimizar_imagen_webp
from .models import (
    AdministradorSitio, CampoEmpresa, CarruselSeccion, CorreoCuenta, DatosEmpresa,
    DetalleCatalogo, EntradaCatalogo, EspecificacionServicio, FotoCarrusel, FotoCatalogo,
    RespuestaSolicitud,
)


class ServicioForm(forms.ModelForm):
    class Meta:
        model = EntradaCatalogo
        fields = ['titulo', 'descripcion']
        labels = {
            'titulo': 'Nombre del servicio',
            'descripcion': 'Breve descripción del servicio',
        }
        widgets = {'descripcion': forms.Textarea(attrs={'rows': 3})}
        help_texts = {
            'descripcion': 'Resumen visible en la tarjeta del servicio antes de abrir sus detalles.',
        }


class EquipoForm(forms.ModelForm):
    class Meta:
        model = EntradaCatalogo
        fields = ['titulo']
        labels = {'titulo': 'Nombre del equipo'}


class ProyectoForm(forms.ModelForm):
    class Meta:
        model = EntradaCatalogo
        fields = ['titulo', 'sector', 'cliente', 'descripcion']
        labels = {'titulo': 'Título del proyecto'}
        widgets = {'descripcion': forms.Textarea(attrs={'rows': 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.required = True


class ImagenCatalogoField(forms.ImageField):
    def clean(self, archivo, initial=None):
        if archivo and archivo.size > 10 * 1024 * 1024:
            raise ValidationError('El archivo debe pesar como máximo 10 MB.')
        imagen = super().clean(archivo, initial)
        if not imagen:
            return None

        ancho, alto = imagen.image.size
        if ancho * alto > 30_000_000:
            raise ValidationError('La imagen debe tener como máximo 30 megapíxeles.')
        try:
            webp_bytes, ancho_final, alto_final = optimizar_imagen_webp(imagen)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            raise ValidationError('No se pudo leer la imagen. Elige otro archivo.') from error
        archivo_optimizado = ContentFile(webp_bytes, name=f'{uuid4().hex}.webp')
        return archivo_optimizado, ancho_final, alto_final


class FotoPublicadaForm(forms.ModelForm):
    imagen = ImagenCatalogoField(
        label='Archivo de imagen', required=False,
        widget=forms.FileInput(attrs={'accept': 'image/*'}),
    )

    def clean(self):
        datos = super().clean()
        if not self.instance.pk and not datos.get('imagen') and 'imagen' not in self.errors:
            self.add_error('imagen', 'Selecciona una imagen para esta fila.')
        return datos

    def save(self, commit=True):
        imagen = self.cleaned_data.get('imagen')
        nombre_anterior = None
        storage_anterior = None
        if imagen:
            if self.instance.pk and self.instance.archivo and self.instance.archivo.name:
                nombre_anterior = self.instance.archivo.name
                storage_anterior = self.instance.archivo.storage
            self.instance.archivo, self.instance.ancho, self.instance.alto = imagen
        instancia = super().save(commit)
        if commit and nombre_anterior and nombre_anterior != instancia.archivo.name:
            transaction.on_commit(lambda: storage_anterior.delete(nombre_anterior))
        return instancia


class FotoForm(FotoPublicadaForm):
    class Meta:
        model = FotoCatalogo
        fields = ['titulo']


class FotoCarruselForm(FotoPublicadaForm):
    class Meta:
        model = FotoCarrusel
        fields = []


class CarruselSeccionForm(forms.ModelForm):
    class Meta:
        model = CarruselSeccion
        fields = ['duracion', 'duracion_transicion']
        widgets = {
            campo: forms.NumberInput(attrs={'min': '0.01', 'step': '0.01'})
            for campo in fields
        }
        labels = {'duracion_transicion': 'Tiempo de scroll de imagen (segundos)'}
        help_texts = {
            'duracion': 'Tiempo entre cambios de imagen. Por ejemplo, 3.5 segundos.',
            'duracion_transicion': 'Duración de la animación horizontal al pasar de una imagen a otra.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = 'duracion_transicion'
        if self.is_bound and self.add_prefix(campo) not in self.data:
            self.fields[campo].disabled = True


class FilasObligatorias(BaseInlineFormSet):
    def get_form_kwargs(self, index):
        return {**super().get_form_kwargs(index), 'empty_permitted': False}


class FotosPorDetalle(FilasObligatorias):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        if not any(
            (fila.instance.ancho or fila.cleaned_data.get('imagen')) and not self._should_delete_form(fila)
            for fila in self.forms
        ):
            raise ValidationError('Cada subelemento debe tener al menos una imagen subida.')


DetallesFormSet = inlineformset_factory(
    EntradaCatalogo, DetalleCatalogo, fields=['titulo', 'descripcion'],
    formset=FilasObligatorias,
    widgets={'descripcion': forms.Textarea(attrs={'rows': 3})},
    min_num=2, extra=0, validate_min=True,
)
FotosFormSet = inlineformset_factory(
    DetalleCatalogo, FotoCatalogo, form=FotoForm, formset=FotosPorDetalle,
    min_num=1, extra=0, validate_min=True,
)
CamposEmpresaFormSet = inlineformset_factory(
    DatosEmpresa, CampoEmpresa, fields=['etiqueta', 'valor'], formset=FilasObligatorias, extra=0,
)
EspecificacionesServicioFormSet = inlineformset_factory(
    EntradaCatalogo, EspecificacionServicio, fields=['clave', 'valor'], formset=FilasObligatorias, extra=0,
)
FotosCarruselFormSet = inlineformset_factory(
    CarruselSeccion, FotoCarrusel, form=FotoCarruselForm, formset=FilasObligatorias,
    extra=0, max_num=10, validate_max=True,
)


def obtener_fotos_formset(detalle, datos=None, archivos=None):
    fotos = FotoCatalogo.objects.all()
    return FotosFormSet(datos, archivos, instance=detalle.instance, prefix=f'{detalle.prefix}-fotos', queryset=fotos)


class DatosEmpresaForm(forms.ModelForm):
    grupos = {
        'inicio': ['portada_rotulo', 'portada_titulo', 'portada_descripcion'],
        'servicios': ['servicios_panel_titulo', 'servicios_panel_texto', 'servicios_intro'],
        'equipos': ['equipos_intro'],
        'proyectos': ['proyectos_panel_titulo', 'proyectos_panel_texto', 'proyectos_intro'],
        'sobre-nosotros': ['descripcion'],
        'contacto': ['contacto_descripcion', 'correo', 'telefono', 'contacto_nota'],
        'apariencia': ['color_texto'],
    }

    class Meta:
        model = DatosEmpresa
        fields = [
            'portada_rotulo', 'portada_titulo', 'portada_descripcion', 'descripcion',
            'contacto_descripcion', 'correo', 'telefono', 'contacto_nota',
            'servicios_panel_titulo', 'servicios_panel_texto', 'servicios_intro',
            'equipos_intro',
            'proyectos_panel_titulo', 'proyectos_panel_texto', 'proyectos_intro',
            'color_texto',
        ]
        widgets = {
            'portada_descripcion': forms.Textarea(attrs={'rows': 4}),
            'descripcion': forms.Textarea(attrs={'rows': 8}),
            'contacto_descripcion': forms.Textarea(attrs={'rows': 3}),
            'servicios_panel_texto': forms.Textarea(attrs={'rows': 4}),
            'servicios_intro': forms.Textarea(attrs={'rows': 3}),
            'equipos_intro': forms.Textarea(attrs={'rows': 3}),
            'proyectos_panel_texto': forms.Textarea(attrs={'rows': 4}),
            'proyectos_intro': forms.Textarea(attrs={'rows': 3}),
            'color_texto': forms.TextInput(attrs={'type': 'color'}),
        }
        help_texts = {
            'descripcion': 'Separa los párrafos con una línea en blanco.',
            'servicios_panel_titulo': 'Título visible a la izquierda en Servicios junto al carrusel.',
            'servicios_panel_texto': 'Texto principal visible a la izquierda en Servicios junto al carrusel.',
            'servicios_intro': 'Texto opcional visible al desplegar los cuadros. Déjalo en blanco para ocultarlo.',
            'equipos_intro': 'Déjalo en blanco para ocultar el texto.',
            'proyectos_panel_titulo': 'Título visible a la izquierda en Proyectos junto al carrusel.',
            'proyectos_panel_texto': 'Texto principal visible a la izquierda en Proyectos junto al carrusel.',
            'proyectos_intro': 'Texto opcional visible al desplegar los cuadros. Déjalo en blanco para ocultarlo.',
            'color_texto': 'Define el color que verán los visitantes que usen los colores del sitio.',
        }

    def __init__(self, *args, seccion, **kwargs):
        super().__init__(*args, **kwargs)
        campos = self.grupos[seccion]
        self.fields = {nombre: self.fields[nombre] for nombre in campos}
        if seccion == 'apariencia' and not self.initial.get('color_texto'):
            self.initial['color_texto'] = '#f4f6f8'


class ConfigurarCuentaForm(CredencialesForm):
    contrasena_actual = forms.CharField(
        label='Contraseña actual', strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
    )
    field_order = ['contrasena_actual', 'email', 'password']

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, initial={'email': usuario.email}, **kwargs)
        self.usuario = usuario
        self.fields['email'].widget.attrs['autocomplete'] = 'email'
        nueva = self.fields['password']
        nueva.required = False
        nueva.label = 'Nueva contraseña'
        nueva.help_text = 'Mínimo 9 caracteres y una letra mayúscula. Déjala en blanco para conservar tu contraseña.'
        nueva.widget.attrs['autocomplete'] = 'new-password'

    def clean(self):
        datos = super().clean()
        if datos.get('contrasena_actual') and not self.usuario.check_password(datos['contrasena_actual']):
            self.add_error('contrasena_actual', 'La contraseña actual es incorrecta.')

        correo = datos.get('email')
        if correo and self.correo_ocupado(correo):
            self.add_error('email', 'Ya existe una cuenta con este correo electrónico.')

        if datos.get('password'):
            usuario = Usuario(username=self.usuario.username, email=correo or self.usuario.email)
            try:
                password_validation.validate_password(datos['password'], usuario)
            except ValidationError as error:
                self.add_error('password', error)
        return datos

    def correo_ocupado(self, correo):
        return (
            CorreoCuenta.objects.exclude(usuario=self.usuario).filter(correo=correo).exists()
            or Usuario.objects.exclude(pk=self.usuario.pk).filter(email__iexact=correo).exists()
        )

    def guardar(self):
        correo = self.cleaned_data['email']
        contrasena = self.cleaned_data['password']
        try:
            with transaction.atomic():
                usuario = Usuario.objects.select_for_update().get(pk=self.usuario.pk)
                if usuario.password != self.usuario.password or usuario.email != self.usuario.email:
                    self.add_error(None, 'La cuenta cambió. Recarga la página e intenta de nuevo.')
                    return None
                CorreoCuenta.objects.update_or_create(usuario=usuario, defaults={'correo': correo})
                usuario.email = correo
                if contrasena:
                    usuario.set_password(contrasena)
                usuario.save(update_fields=['email', 'password'])
        except IntegrityError:
            if not self.correo_ocupado(correo):
                raise
            self.add_error('email', 'Ya existe una cuenta con este correo electrónico.')
            return None
        return usuario


class RespuestaSolicitudForm(forms.ModelForm):
    class Meta:
        model = RespuestaSolicitud
        fields = ['asunto', 'mensaje']
        labels = {
            'asunto': 'Asunto del correo',
            'mensaje': 'Respuesta para el usuario',
        }
        widgets = {
            'asunto': forms.TextInput(attrs={
                'placeholder': 'Respuesta a tu solicitud de servicio - SACMIN SpA',
            }),
            'mensaje': forms.Textarea(attrs={
                'rows': 7,
                'placeholder': 'Escribe aquí la respuesta que llegará al correo electrónico del usuario...',
            }),
        }
        error_messages = {
            'asunto': {'required': 'Ingresa un asunto para el correo.'},
            'mensaje': {'required': 'Escribe una respuesta antes de enviar.'},
        }

    def clean_asunto(self):
        asunto = self.cleaned_data['asunto'].strip()
        if '\n' in asunto or '\r' in asunto:
            raise ValidationError('El asunto no puede contener saltos de línea.')
        if not asunto:
            raise ValidationError('Ingresa un asunto para el correo.')
        return asunto

    def clean_mensaje(self):
        mensaje = self.cleaned_data['mensaje'].strip()
        if not mensaje:
            raise ValidationError('Escribe una respuesta antes de enviar.')
        return mensaje


class CorreoSolicitudesAdminForm(forms.ModelForm):
    class Meta:
        model = AdministradorSitio
        fields = ['correo_solicitudes']
        labels = {
            'correo_solicitudes': 'Correo donde llegarán las solicitudes de clientes',
        }
        help_texts = {
            'correo_solicitudes': (
                'Todas las solicitudes de servicio enviadas por los usuarios se enviarán '
                'como correo a la bandeja de entrada de esta dirección.'
            ),
        }
        widgets = {
            'correo_solicitudes': forms.EmailInput(attrs={
                'autocomplete': 'email',
                'placeholder': 'correo@ejemplo.com',
            }),
        }
        error_messages = {
            'correo_solicitudes': {
                'required': 'Ingresa un correo electrónico.',
                'invalid': 'Ingresa un correo electrónico válido.',
            },
        }

    def clean_correo_solicitudes(self):
        return self.cleaned_data['correo_solicitudes'].strip().lower()


class PaletaSitioForm(forms.ModelForm):
    class Meta:
        model = DatosEmpresa
        fields = ['paleta_colores']
        labels = {'paleta_colores': 'Combinación de colores de la página'}
        error_messages = {
            'paleta_colores': {
                'required': 'Selecciona una paleta de colores.',
                'invalid_choice': 'Selecciona una paleta de colores válida.',
            },
        }
