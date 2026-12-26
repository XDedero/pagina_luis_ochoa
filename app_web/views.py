from io import BytesIO
import smtplib

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.db.models import Prefetch
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from PIL import Image

from .correo import ErrorAutenticacionGmail, enviar_correo_sistema
from .forms import (
    InicioSesionForm, NuevaContrasenaForm, RegistroForm, SolicitarCambioContrasenaForm, SolicitudServicioForm,
)
from .models import (
    CarruselSeccion, CorreoCuenta, DatosEmpresa, DetalleCatalogo, EntradaCatalogo,
    FotoCarrusel, FotoCatalogo, obtener_correo_enlazado, obtener_correo_solicitudes_admin,
)
from .paletas import PALETAS_POR_CODIGO, PALETA_POR_DEFECTO

ANIMACIONES_3D_EQUIPOS = (
    {
        'slug': 'fluke-1625',
        'archivo': 'fluke_1625_3d_turntable_viewer.html',
        'titulo': 'Fluke 1625 — Comprobador de Tierra',
    },
    {
        'slug': 'fluke-1773',
        'archivo': 'fluke_1773_3d_turntable_viewer.html',
        'titulo': 'Fluke 1773 — Analizador de Calidad Eléctrica',
    },
    {
        'slug': 'fluke-435-ii',
        'archivo': 'fluke_435_series_ii_3d_turntable_viewer.html',
        'titulo': 'Fluke 435 Serie II — Analizador de Energía',
    },
    {
        'slug': 'fluke-thermal',
        'archivo': 'fluke_thermal_imager_3d_turntable_viewer.html',
        'titulo': 'Fluke Thermal — Cámara Termográfica',
    },
)
ANIMACIONES_3D_POR_SLUG = {item['slug']: item for item in ANIMACIONES_3D_EQUIPOS}


def _peso_texto_equipo(entrada):
    detalles_visibles = list(entrada.detalles.all())[:3]
    return len((entrada.titulo or '').strip()) + sum(
        len((detalle.titulo or '').strip()) + len((detalle.descripcion or '').strip()) + 70
        for detalle in detalles_visibles
    )


def _calcular_columnas_equipos(equipos):
    visibles = equipos[:4]
    if len(visibles) < 2:
        return ''
    pesos = [_peso_texto_equipo(entrada) for entrada in visibles]
    promedio = sum(pesos) / len(pesos)
    if promedio <= 0:
        return ''
    factores = [round(min(1.56, max(0.76, (peso / promedio) ** 1.35)), 2) for peso in pesos]
    return ' '.join(f'minmax(0, {factor}fr)' for factor in factores)


def contexto_apariencia(request):
    paleta = DatosEmpresa.objects.filter(pk=1).values_list('paleta_colores', flat=True).first()
    if paleta not in PALETAS_POR_CODIGO:
        paleta = PALETA_POR_DEFECTO
    return {'paleta_sitio': paleta}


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
        f'Teléfono: {solicitud.telefono or "No especificado"}\n'
        f'Servicio: {solicitud.servicio_solicitado or "No especificado"}\n'
        f'Canal preferido: {"WhatsApp" if solicitud.whatsapp_numero else "Correo electrónico"}\n\n'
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
        enviar_correo_sistema(correo)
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
            servicio = form.cleaned_data['servicio']
            solicitud.servicio_solicitado = servicio.titulo if servicio else ''
            solicitud.save()
            _notificar_solicitud_correo_admin(solicitud, request)
            confirmacion = (
                'Recibimos tu solicitud. Registramos que prefieres recibir respuesta por WhatsApp.'
                if solicitud.whatsapp_numero else
                'Recibimos tu solicitud. Te responderemos al correo electrónico enlazado a tu cuenta.'
            )
            messages.success(request, confirmacion)
            return redirect(f"{reverse('inicio')}#contacto")
    else:
        servicio_param = (request.GET.get('servicio') or '').strip()
        servicio_inicial = None
        if servicio_param.isdigit():
            servicio_inicial = EntradaCatalogo.objects.filter(
                tipo=EntradaCatalogo.Tipo.SERVICIO,
                pk=int(servicio_param),
            ).first()
        form = SolicitudServicioForm(initial={'servicio': servicio_inicial} if servicio_inicial else None)

    detalles = DetalleCatalogo.objects.prefetch_related(
        Prefetch('fotos', queryset=FotoCatalogo.objects.all()),
    )
    catalogo = list(
        EntradaCatalogo.objects.prefetch_related(
            Prefetch('detalles', queryset=detalles),
            'especificaciones',
        ),
    )
    empresa = DatosEmpresa.objects.prefetch_related('campos').get(pk=1)
    carruseles = CarruselSeccion.objects.prefetch_related(
        Prefetch('fotos', queryset=FotoCarrusel.objects.all()),
    )

    def _agrupar_por_cantidad(tipo):
        return sorted(
            (entrada for entrada in catalogo if entrada.tipo == tipo),
            key=lambda entrada: (-len(entrada.detalles.all()), entrada.pk),
        )

    equipos = sorted(
        (entrada for entrada in catalogo if entrada.tipo == EntradaCatalogo.Tipo.EQUIPO),
        key=lambda entrada: (-_peso_texto_equipo(entrada), -len(entrada.detalles.all()), entrada.pk),
    )
    columnas_equipos = _calcular_columnas_equipos(equipos)

    carruseles_por_clave = {carrusel.seccion.replace('-', '_'): carrusel for carrusel in carruseles}
    carrusel_servicios = carruseles_por_clave.get('servicios')
    fotos_respaldo_servicios = [
        {
            'url_imagen': foto.url_imagen,
            'titulo': foto.texto_alternativo,
            'ancho': foto.ancho,
            'alto': foto.alto,
            'subtitulo': '',
        }
        for foto in (carrusel_servicios.fotos.all() if carrusel_servicios else ())
        if foto.ancho and foto.archivo
    ]

    return render(request, 'pagina_principal.html', {
        'servicios': _agrupar_por_cantidad(EntradaCatalogo.Tipo.SERVICIO),
        'equipos': equipos,
        'columnas_equipos': columnas_equipos,
        'animaciones_3d': ANIMACIONES_3D_EQUIPOS,
        'proyectos': _agrupar_por_cantidad(EntradaCatalogo.Tipo.PROYECTO),
        'empresa': empresa,
        'carruseles': carruseles_por_clave,
        'fotos_respaldo_servicios': fotos_respaldo_servicios,
        'intervalo_servicios': carrusel_servicios.intervalo_ms if carrusel_servicios else 3500,
        'transicion_servicios': carrusel_servicios.transicion_ms if carrusel_servicios else 140,
        'form': form,
        'correo_usuario_enlazado': correo_usuario,
    })


@require_safe
@xframe_options_sameorigin
def animacion_3d(request, slug):
    item = ANIMACIONES_3D_POR_SLUG.get(slug)
    if not item:
        raise Http404('Animación 3D no encontrada.')
    ruta = settings.BASE_DIR / 'animacion' / item['archivo']
    if not ruta.is_file():
        raise Http404('Archivo de animación 3D no encontrado.')
    contenido = ruta.read_text(encoding='utf-8')
    return HttpResponse(contenido, content_type='text/html; charset=utf-8')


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


def _buscar_usuario_por_correo(correo):
    Usuario = get_user_model()
    cuenta = CorreoCuenta.objects.select_related('usuario').filter(correo=correo).first()
    if cuenta is not None:
        usuario = cuenta.usuario
    else:
        try:
            usuario = Usuario.objects.get(email__iexact=correo)
        except (Usuario.DoesNotExist, Usuario.MultipleObjectsReturned):
            usuario = None
    if usuario is not None and usuario.is_active and usuario.has_usable_password():
        return usuario
    return None


@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def solicitar_cambio_contrasena(request):
    form = SolicitarCambioContrasenaForm(request.POST if request.method == 'POST' else None)
    if form.is_bound and form.is_valid():
        correo = form.cleaned_data['email']
        usuario = _buscar_usuario_por_correo(correo)
        error_envio = False
        if usuario is not None:
            uidb64 = urlsafe_base64_encode(force_bytes(usuario.pk))
            token = default_token_generator.make_token(usuario)
            enlace = request.build_absolute_uri(
                reverse('confirmar_cambio_contrasena', kwargs={'uidb64': uidb64, 'token': token})
            )
            correo_destino = obtener_correo_enlazado(usuario) or correo
            asunto = 'Cambiar contraseña de tu cuenta - SACMIN SpA'
            texto_plano = (
                f'Hola {usuario.username},\n\n'
                'Recibimos una solicitud para cambiar la contraseña de tu cuenta en SACMIN SpA.\n'
                'Abre el siguiente enlace para definir una nueva contraseña:\n\n'
                f'{enlace}\n\n'
                'Si no solicitaste este cambio, puedes ignorar este correo.\n'
            )
            cuerpo_html = render_to_string('correos/cambio_contrasena.html', {
                'usuario': usuario,
                'enlace': enlace,
            })
            mensaje = EmailMultiAlternatives(
                subject=asunto,
                body=texto_plano,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[correo_destino],
            )
            mensaje.attach_alternative(cuerpo_html, 'text/html')
            try:
                enviar_correo_sistema(mensaje)
            except ErrorAutenticacionGmail as error:
                error_envio = True
                form.add_error(None, str(error))
            except (smtplib.SMTPException, OSError):
                error_envio = True
                form.add_error(
                    None,
                    'No se pudo enviar el correo en este momento. Inténtalo nuevamente más tarde.',
                )
        if not error_envio:
            messages.success(
                request,
                'Si el correo ingresado está asociado a una cuenta, te enviamos un enlace para cambiar tu contraseña.',
            )
            return redirect('solicitar_cambio_contrasena')

    return render(request, 'cambiar_contrasena.html', {
        'modo': 'solicitar',
        'form': form,
    })


@sensitive_post_parameters('nueva_contrasena', 'confirmar_contrasena')
@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def confirmar_cambio_contrasena(request, uidb64, token):
    Usuario = get_user_model()
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        usuario = Usuario.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, Usuario.DoesNotExist):
        usuario = None

    enlace_valido = (
        usuario is not None
        and usuario.is_active
        and default_token_generator.check_token(usuario, token)
    )
    if not enlace_valido:
        return render(request, 'cambiar_contrasena.html', {
            'modo': 'confirmar',
            'enlace_valido': False,
        })

    form = NuevaContrasenaForm(request.POST if request.method == 'POST' else None, usuario=usuario)
    if form.is_bound and form.is_valid():
        usuario.set_password(form.cleaned_data['nueva_contrasena'])
        usuario.save(update_fields=['password'])
        messages.success(request, 'Tu contraseña se actualizó correctamente. Ya puedes iniciar sesión.')
        return redirect('iniciar_sesion')

    return render(request, 'cambiar_contrasena.html', {
        'modo': 'confirmar',
        'enlace_valido': True,
        'form': form,
        'usuario_objetivo': usuario,
    })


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
