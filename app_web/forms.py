import re

from django import forms
from django.contrib.auth import authenticate, get_user_model, password_validation
from django.contrib.auth.forms import UsernameField
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils.translation import override

from .models import CorreoCuenta, EntradaCatalogo, SolicitudServicio


Usuario = get_user_model()


def validar_mayuscula(contrasena):
    if not any(caracter.isupper() for caracter in contrasena):
        raise ValidationError('Incluye al menos una letra mayúscula.')


class CredencialesForm(forms.Form):
    email = forms.EmailField(
        label='Correo electrónico',
        max_length=254,
        widget=forms.EmailInput(attrs={'autocomplete': 'username', 'placeholder': 'nombre@empresa.cl'}),
        error_messages={
            'required': 'Ingresa tu correo electrónico.',
            'invalid': 'Ingresa un correo electrónico válido.',
        },
    )
    password = forms.CharField(
        label='Contraseña',
        min_length=9,
        strip=False,
        validators=[validar_mayuscula],
        widget=forms.PasswordInput(attrs={
            'autocomplete': 'current-password',
            'pattern': r'(?=.*\p{Uppercase}).{9,}',
            'title': 'Usa al menos 9 caracteres y una letra mayúscula.',
        }),
        help_text='Mínimo 9 caracteres y una letra mayúscula.',
        error_messages={
            'required': 'Ingresa tu contraseña.',
            'min_length': 'La contraseña debe tener al menos 9 caracteres.',
        },
    )

    def clean_email(self):
        return self.cleaned_data['email'].lower()


class InicioSesionForm(CredencialesForm):
    def __init__(self, *args, request, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        self.usuario = None

    def clean(self):
        datos = super().clean()
        correo = datos.get('email')
        contrasena = datos.get('password')
        if correo and contrasena:
            try:
                cuenta = CorreoCuenta.objects.select_related('usuario').get(correo=correo)
                usuario = cuenta.usuario
            except CorreoCuenta.DoesNotExist:
                try:
                    usuario = Usuario.objects.get(email__iexact=correo)
                except (Usuario.DoesNotExist, Usuario.MultipleObjectsReturned):
                    usuario = None

            if usuario is None:
                Usuario().set_password(contrasena)
            else:
                self.usuario = authenticate(self.request, username=usuario.get_username(), password=contrasena)

            if self.usuario is None:
                raise ValidationError('El correo electrónico o la contraseña no coinciden.')
        return datos


class RegistroForm(CredencialesForm):
    username = UsernameField(
        label='Nombre de usuario',
        max_length=150,
        widget=forms.TextInput(attrs={'autocomplete': 'username', 'autocapitalize': 'none'}),
        validators=[UnicodeUsernameValidator(
            message='Usa solo letras, números y los caracteres @, ., +, - o _.',
        )],
        error_messages={'required': 'Ingresa un nombre de usuario.'},
    )
    field_order = ['email', 'username', 'password']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].widget.attrs['autocomplete'] = 'email'
        self.fields['password'].widget.attrs['autocomplete'] = 'new-password'

    def comprobar_disponibilidad(self):
        correo = self.cleaned_data.get('email')
        nombre = self.cleaned_data.get('username')
        if correo and (
            CorreoCuenta.objects.filter(correo=correo).exists()
            or Usuario.objects.filter(email__iexact=correo).exists()
        ):
            self.add_error('email', 'Ya existe una cuenta con este correo electrónico.')
        if nombre and Usuario.objects.filter(username=nombre).exists():
            self.add_error('username', 'Este nombre de usuario ya está en uso.')

    def clean(self):
        datos = super().clean()
        self.comprobar_disponibilidad()
        if 'password' in datos:
            usuario = Usuario(username=datos.get('username', ''), email=datos.get('email', ''))
            with override('es'):
                try:
                    password_validation.validate_password(datos['password'], usuario)
                except ValidationError as error:
                    self.add_error('password', error)
        return datos

    def save(self):
        try:
            with transaction.atomic():
                usuario = Usuario.objects.create_user(
                    username=self.cleaned_data['username'],
                    email=self.cleaned_data['email'],
                    password=self.cleaned_data['password'],
                )
                CorreoCuenta.objects.create(usuario=usuario, correo=self.cleaned_data['email'])
        except IntegrityError:
            self.comprobar_disponibilidad()
            if not self.errors:
                raise
            return None
        return usuario


class SolicitudServicioForm(forms.ModelForm):
    servicio = forms.ModelChoiceField(
        label='Servicio (opcional)',
        queryset=EntradaCatalogo.objects.filter(tipo=EntradaCatalogo.Tipo.SERVICIO),
        empty_label='Seleccionar servicio',
        required=False,
        error_messages={'invalid_choice': 'Selecciona un servicio disponible en el listado.'},
    )
    recibir_whatsapp = forms.BooleanField(label='Recibir respuesta por WhatsApp', required=False)
    whatsapp_numero = forms.CharField(
        label='Número de WhatsApp',
        required=False,
        help_text='Incluye el código de país. Por ejemplo, +56 9 1234 5678.',
        widget=forms.TextInput(attrs={
            'type': 'tel',
            'autocomplete': 'tel',
            'placeholder': '+56 9 1234 5678',
            'maxlength': 40,
        }),
    )

    class Meta:
        model = SolicitudServicio
        fields = ['servicio', 'nombre', 'telefono', 'recibir_whatsapp', 'whatsapp_numero', 'descripcion']
        labels = {
            'nombre': 'Nombre o empresa (opcional)',
            'telefono': 'Teléfono (opcional)',
            'descripcion': 'Descripción del servicio',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={
                'placeholder': 'Ej: Juan Pérez / Empresa SpA',
                'autocomplete': 'name',
            }),
            'telefono': forms.TextInput(attrs={
                'type': 'tel',
                'placeholder': '+56 9 1234 5678',
                'autocomplete': 'tel',
            }),
            'descripcion': forms.Textarea(attrs={
                'rows': 5,
                'placeholder': 'Indica qué necesitas, el tipo de equipo y dónde se realizará el trabajo.',
            }),
        }
        error_messages = {
            'descripcion': {'required': 'Describe el servicio que necesitas.'},
        }

    def clean_telefono(self):
        telefono = self.cleaned_data.get('telefono', '').strip()
        if not telefono:
            return ''
        digitos = re.sub(r'[^0-9]', '', telefono)
        if not re.fullmatch(r'\+?[0-9(). -]+', telefono) or not 7 <= len(digitos) <= 15:
            raise ValidationError('Ingresa un número de teléfono válido.')
        return telefono

    def clean_whatsapp_numero(self):
        if not self.cleaned_data.get('recibir_whatsapp'):
            return ''
        numero = self.cleaned_data['whatsapp_numero']
        if not re.fullmatch(r'\+[0-9(). -]{1,39}', numero):
            raise ValidationError('Ingresa tu número de WhatsApp con el código de país.')
        return '+' + re.sub(r'[^0-9]', '', numero)


class SolicitarCambioContrasenaForm(forms.Form):
    email = forms.EmailField(
        label='Correo electrónico de tu cuenta',
        max_length=254,
        widget=forms.EmailInput(attrs={
            'autocomplete': 'email',
            'placeholder': 'nombre@empresa.cl',
        }),
        error_messages={
            'required': 'Ingresa tu correo electrónico.',
            'invalid': 'Ingresa un correo electrónico válido.',
        },
    )

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()


class NuevaContrasenaForm(forms.Form):
    nueva_contrasena = forms.CharField(
        label='Nueva contraseña',
        min_length=9,
        strip=False,
        validators=[validar_mayuscula],
        widget=forms.PasswordInput(attrs={
            'autocomplete': 'new-password',
            'pattern': r'(?=.*\p{Uppercase}).{9,}',
            'title': 'Usa al menos 9 caracteres y una letra mayúscula.',
        }),
        help_text='Mínimo 9 caracteres y una letra mayúscula.',
        error_messages={
            'required': 'Ingresa tu nueva contraseña.',
            'min_length': 'La contraseña debe tener al menos 9 caracteres.',
        },
    )
    confirmar_contrasena = forms.CharField(
        label='Confirmar nueva contraseña',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        error_messages={'required': 'Confirma tu nueva contraseña.'},
    )

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario

    def clean(self):
        datos = super().clean()
        nueva = datos.get('nueva_contrasena')
        confirmar = datos.get('confirmar_contrasena')
        if nueva and confirmar and nueva != confirmar:
            self.add_error('confirmar_contrasena', 'Las contraseñas no coinciden.')
        if nueva and 'nueva_contrasena' not in self.errors:
            with override('es'):
                try:
                    password_validation.validate_password(nueva, self.usuario)
                except ValidationError as error:
                    self.add_error('nueva_contrasena', error)
        return datos
