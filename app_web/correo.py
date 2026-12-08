import smtplib
import sys

from django.conf import settings
from django.core.mail import get_connection
from dotenv import dotenv_values


class ErrorAutenticacionGmail(smtplib.SMTPException):
    """Error claro cuando Gmail rechaza la contraseña normal en lugar de una Contraseña de aplicación."""


def _bool_env(valor, defecto):
    if valor is None:
        return defecto
    return str(valor).strip().lower() in ('1', 'true', 'yes', 'on')


def _obtener_config_smtp():
    entorno = {}
    if not getattr(settings, 'EN_TESTS', False):
        ruta_env = settings.BASE_DIR / '.env'
        if ruta_env.is_file():
            entorno = dotenv_values(ruta_env)

    host = (entorno.get('EMAIL_HOST') or settings.EMAIL_HOST or '').strip()
    puerto_crudo = entorno.get('EMAIL_PORT')
    puerto = int(puerto_crudo) if puerto_crudo else int(settings.EMAIL_PORT)
    usar_tls = _bool_env(entorno.get('EMAIL_USE_TLS'), settings.EMAIL_USE_TLS)
    usar_ssl = _bool_env(entorno.get('EMAIL_USE_SSL'), settings.EMAIL_USE_SSL)
    usuario = (entorno.get('EMAIL_HOST_USER') if entorno.get('EMAIL_HOST_USER') is not None else settings.EMAIL_HOST_USER).strip()
    contrasena = (entorno.get('EMAIL_HOST_PASSWORD') if entorno.get('EMAIL_HOST_PASSWORD') is not None else settings.EMAIL_HOST_PASSWORD).strip()
    remitente = (
        (entorno.get('DEFAULT_FROM_EMAIL') or '').strip()
        or usuario
        or settings.DEFAULT_FROM_EMAIL
    )
    if 'gmail.com' in host.lower():
        contrasena = contrasena.replace(' ', '')
    return {
        'host': host,
        'port': puerto,
        'use_tls': usar_tls,
        'use_ssl': usar_ssl,
        'username': usuario,
        'password': contrasena,
        'from_email': remitente,
    }


def _imprimir_respaldo_consola(mensaje):
    destinatarios = ', '.join(mensaje.to)
    sys.stderr.write(
        '\n================ RESPUESTA DE CORREO (CONSOLA DESARROLLO) ================\n'
        f'Para: {destinatarios}\n'
        f'Asunto: {mensaje.subject}\n'
        f'{mensaje.body}\n'
        '==========================================================================\n'
    )


def enviar_correo_sistema(mensaje):
    """Envía un correo usando SMTP actualizado desde .env y limpia espacios de App Passwords de Gmail."""
    if settings.EMAIL_BACKEND != 'django.core.mail.backends.smtp.EmailBackend':
        return mensaje.send(fail_silently=False)

    cfg = _obtener_config_smtp()
    if cfg['from_email']:
        mensaje.from_email = cfg['from_email']
    mensaje.connection = get_connection(
        backend=settings.EMAIL_BACKEND,
        host=cfg['host'],
        port=cfg['port'],
        username=cfg['username'],
        password=cfg['password'],
        use_tls=cfg['use_tls'],
        use_ssl=cfg['use_ssl'],
        timeout=getattr(settings, 'EMAIL_TIMEOUT', 15),
        fail_silently=False,
    )
    try:
        return mensaje.send(fail_silently=False)
    except (smtplib.SMTPAuthenticationError, smtplib.SMTPServerDisconnected) as error:
        if 'gmail.com' in cfg['host'].lower() and settings.DEBUG:
            _imprimir_respaldo_consola(mensaje)
            raise ErrorAutenticacionGmail(
                f'Gmail rechazó el acceso SMTP de {cfg["username"]} con su contraseña normal. '
                'Activa la verificación en 2 pasos en esa cuenta, crea una "Contraseña de aplicación" '
                'de 16 letras y pégala en EMAIL_HOST_PASSWORD dentro de .env. '
                'Mientras tanto, el enlace y el contenido del correo se imprimieron en la terminal del servidor.'
            ) from error
        raise
