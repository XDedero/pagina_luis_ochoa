from functools import wraps

from django.core.exceptions import PermissionDenied

from .models import SolicitudServicio


def puede_configurar(usuario):
    return (
        usuario.is_authenticated
        and usuario.is_active
        and hasattr(usuario, 'administracion_sacmin')
    )


def contexto_administracion(request):
    es_admin = puede_configurar(request.user)
    return {
        'es_administrador_sitio': es_admin,
        'solicitudes_sin_leer': SolicitudServicio.objects.filter(leida=False).count() if es_admin else 0,
    }


def solo_administrador(vista):
    @wraps(vista)
    def comprobar(request, *args, **kwargs):
        if not puede_configurar(request.user):
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return comprobar
