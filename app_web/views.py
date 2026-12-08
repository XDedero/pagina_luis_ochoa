from io import BytesIO
import smtplib

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.core.mail import EmailMultiAlternatives
from django.db.models import Prefetch
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from PIL import Image

from .forms import InicioSesionForm, RegistroForm, SolicitudServicioForm
from .models import (
    CarruselSeccion, DatosEmpresa, DetalleCatalogo, EntradaCatalogo,
    FotoCarrusel, FotoCatalogo, obtener_correo_enlazado, obtener_correo_solicitudes_admin,
)


def contexto_apariencia(request):
    return {'color_texto_sitio': DatosEmpresa.objects.filter(pk=1).values_list('color_texto', flat=True).first()}


def _destino_seguro(request):
    siguiente = (request.POST.get('next') or request.GET.get('next') or '').strip()
    if siguiente and url_has_allowed_host_and_scheme(
        siguiente,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return siguiente
    return ''


def _notificar_solicitud_correo_admin(solicitud, request):
    destino = obtener_correo_solicitudes_admin()
    if not destino:
        return False

    emisor = solicitud.nombre or (solicitud.usuario.username if solicitud.usuario else solicitud.correo)
    asunto = f'Nueva solicitud de servicio de {emisor} - SACMIN SpA'
    enlace_buzon = request.build_absolute_uri(reverse('detalle_mensaje', args=[solicitud.pk]))
    texto_plano = (
        'Nueva solicitud de servicio recibida desde la web SACMIN SpA\n\n'
        f'Usuario: {solicitud.usuario.username if solicitud.usuario else "-"}\n'
        f'Nombre o empresa: {solicitud.nombre or "No especificado"}\n'
        f'Correo enlazado: {solicitud.correo}\n'
        f'Teléfono: {solicitud.telefono or "No especificado"}\n\n'
        'Descripción del servicio:\n'
        f'{solicitud.descripcion}\n\n'
        f'Ver y responder en el buzón: {enlace_buzon}\n'
    )
    cuerpo_html = render_to_string('correos/nueva_solicitud_admin.html', {
        'solicitud': solicitud,
        'enlace_buzon': enlace_buzon,
    })
    correo = EmailMultiAlternatives(
        subject=asunto,
        body=texto_plano,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[destino],
        reply_to=[solicitud.correo],
    )
    correo.attach_alternative(cuerpo_html, 'text/html')
    try:
        correo.send(fail_silently=False)
    except (smtplib.SMTPException, OSError):
        return False
    solicitud.notificacion_enviada = True
    solicitud.save(update_fields=['notificacion_enviada'])
    return True


@require_http_methods(['GET', 'HEAD', 'POST'])
def pagina(request):
    correo_usuario = obtener_correo_enlazado(request.user)
    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, 'Debes iniciar sesión con una cuenta registrada para solicitar un servicio.')
            return redirect(f"{reverse('iniciar_sesion')}?next=%2F%23contacto")
        if not correo_usuario:
            messages.error(
                request,
                'Tu cuenta debe tener un correo electrónico enlazado para enviar solicitudes de servicio.',
            )
            return redirect(f"{reverse('inicio')}#contacto")

        form = SolicitudServicioForm(request.POST)
        if form.is_valid():
            solicitud = form.save(commit=False)
            solicitud.usuario = request.user
            solicitud.correo = correo_usuario
            solicitud.save()
            _notificar_solicitud_correo_admin(solicitud, request)
            messages.success(
                request,
                'Recibimos tu solicitud. Te responderemos al correo electrónico enlazado a tu cuenta.',
            )
            return redirect(f"{reverse('inicio')}#contacto")
    else:
        form = SolicitudServicioForm()

    detalles = DetalleCatalogo.objects.prefetch_related(
        Prefetch('fotos', queryset=FotoCatalogo.objects.all()),
    )
    catalogo = EntradaCatalogo.objects.prefetch_related(Prefetch('detalles', queryset=detalles))
    empresa = DatosEmpresa.objects.prefetch_related('campos').get(pk=1)
    carruseles = CarruselSeccion.objects.prefetch_related(
        Prefetch('fotos', queryset=FotoCarrusel.objects.all()),
    )
    return render(request, 'pagina_principal.html', {
        'servicios': [entrada for entrada in catalogo if entrada.tipo == EntradaCatalogo.Tipo.SERVICIO],
        'proyectos': [entrada for entrada in catalogo if entrada.tipo == EntradaCatalogo.Tipo.PROYECTO],
        'empresa': empresa,
        'carruseles': {carrusel.seccion.replace('-', '_'): carrusel for carrusel in carruseles},
        'form': form,
        'correo_usuario_enlazado': correo_usuario,
    })


@require_safe
def seccion(request, ancla):
    return redirect(f"{reverse('inicio')}#{ancla}")


@sensitive_post_parameters('password')
@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def iniciar_sesion(request):
    siguiente = _destino_seguro(request)
    if request.user.is_authenticated:
        return redirect(siguiente or 'inicio')

    form = InicioSesionForm(request.POST if request.method == 'POST' else None, request=request)
    if form.is_bound and form.is_valid():
        login(request, form.usuario)
        return redirect(siguiente or 'inicio')

    return render(request, 'acceso.html', {'form': form, 'siguiente': siguiente})


@sensitive_post_parameters('password')
@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def crear_cuenta(request):
    siguiente = _destino_seguro(request)
    if request.user.is_authenticated:
        return redirect(siguiente or 'inicio')

    form = RegistroForm(request.POST if request.method == 'POST' else None)
    if form.is_bound and form.is_valid():
        usuario = form.save()
        if usuario is not None:
            login(request, usuario)
            return redirect(siguiente or 'inicio')

    return render(request, 'acceso.html', {'form': form, 'registro': True, 'siguiente': siguiente})


@require_POST
def cerrar_sesion(request):
    logout(request)
    return redirect('inicio')


@require_safe
def imagen_publicada(request, pk, formato='webp', modelo=FotoCatalogo):
    foto = get_object_or_404(modelo, pk=pk, ancho__gt=0)
    if not foto.archivo:
        raise Http404
    if formato == 'png':
        salida = BytesIO()
        with foto.archivo.open('rb') as origen, Image.open(origen) as imagen:
            imagen.save(salida, 'PNG')
        return HttpResponse(salida.getvalue(), content_type='image/png')
    url = foto.url_imagen
    if url.startswith(('http://', 'https://')):
        return redirect(url)
    with foto.archivo.open('rb') as origen:
        return HttpResponse(origen.read(), content_type='image/webp')
