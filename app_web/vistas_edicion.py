import logging
import smtplib

import httpx
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import override
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_safe
from storage3.exceptions import StorageException

from .correo import enviar_correo_sistema
from .edicion import (
    CamposEmpresaFormSet, CarruselSeccionForm, ConfigurarCuentaForm, CorreoSolicitudesAdminForm,
    DatosEmpresaForm, DetallesFormSet, EquipoForm, EspecificacionesServicioFormSet,
    FotosCarruselFormSet, PaletaSitioForm, ProyectoForm, RespuestaSolicitudForm, ServicioForm,
    obtener_fotos_formset,
)
from .models import (
    CarruselSeccion, DatosEmpresa, EntradaCatalogo, FotoCarrusel, RespuestaSolicitud,
    SolicitudServicio, obtener_correo_solicitudes_admin,
)
from .paletas import PALETAS_POR_CODIGO, PALETAS_SITIO, PALETA_POR_DEFECTO
from .permisos import solo_administrador


CATALOGOS = {
    EntradaCatalogo.Tipo.SERVICIO: (ServicioForm, 'Servicios', 'servicios', 'subservicio'),
    EntradaCatalogo.Tipo.EQUIPO: (EquipoForm, 'Equipos', 'equipos', 'característica'),
    EntradaCatalogo.Tipo.PROYECTO: (ProyectoForm, 'Proyectos', 'proyectos', 'subproyecto'),
}
SECCIONES = {
    'inicio': 'Portada', 'servicios': 'texto de Servicios', 'equipos': 'texto de Equipos',
    'proyectos': 'texto de Proyectos', 'sobre-nosotros': 'Sobre nosotros', 'contacto': 'Contacto',
    'apariencia': 'color del texto',
}
logger = logging.getLogger(__name__)


def _mensaje_error_storage(error, destino='las imágenes'):
    clave = getattr(settings, 'SUPABASE_SERVICE_ROLE_KEY', '')
    pista_clave = ''
    if clave.startswith('sb_publishable_') or 'unauthorized' in str(error).lower() or 'row-level security' in str(error).lower():
        pista_clave = (
            ' La clave configurada no tiene permisos de escritura: usa la clave secreta '
            '(SUPABASE_SECRET_KEY o SUPABASE_SERVICE_ROLE_KEY que comienza con sb_secret_ o service_role), '
            'no la clave pública sb_publishable_.'
        )
    return (
        f'No se pudieron guardar {destino} en Supabase Storage ({type(error).__name__}: {error}).'
        f'{pista_clave}'
    )


def _limpiar_subidas_fallidas(formsets, existentes_previas, pks_previas):
    for formset in formsets:
        for fila in formset.forms:
            instancia = getattr(fila, 'instance', None)
            if instancia is None:
                continue
            instancia.pk = pks_previas.get(id(instancia))
            archivo = getattr(instancia, 'archivo', None)
            nombre = getattr(archivo, 'name', '')
            if nombre not in existentes_previas:
                if nombre and getattr(archivo, '_committed', False):
                    try:
                        archivo.storage.delete(nombre)
                    except Exception:
                        pass
                instancia.archivo = ''
                instancia.ancho = 0
                instancia.alto = 0


def obtener_catalogo(tipo):
    if tipo not in CATALOGOS:
        raise Http404
    return CATALOGOS[tipo]


def enlace_seccion(seccion):
    return f"{reverse('inicio')}#{seccion}"


@never_cache
@solo_administrador
@require_safe
def gestionar_catalogo(request, tipo):
    _, titulo, ancla, _ = obtener_catalogo(tipo)
    return render(request, 'edicion/catalogo.html', {
        'titulo': titulo,
        'regreso': enlace_seccion(ancla),
        'ancla': ancla,
        'tipo': tipo,
        'entradas': EntradaCatalogo.objects.filter(tipo=tipo),
    })


@never_cache
@solo_administrador
@require_http_methods(['GET', 'HEAD', 'POST'])
@override('es')
def configurar_catalogo(request, tipo, pk=None):
    clase_form, seccion, ancla, subelemento = obtener_catalogo(tipo)
    if pk is None:
        entrada = EntradaCatalogo(tipo=tipo)
    else:
        entrada = get_object_or_404(EntradaCatalogo, tipo=tipo, pk=pk)

    datos = request.POST if request.method == 'POST' else None
    archivos = request.FILES if datos is not None else None
    form = clase_form(datos, instance=entrada)
    detalles = DetallesFormSet(datos, instance=entrada)
    datos_especificaciones = (
        datos if tipo == EntradaCatalogo.Tipo.SERVICIO and datos is not None and 'especificaciones-TOTAL_FORMS' in datos
        else None
    )
    especificaciones = (
        EspecificacionesServicioFormSet(datos_especificaciones, instance=entrada)
        if tipo == EntradaCatalogo.Tipo.SERVICIO
        else None
    )
    filas = [(fila, obtener_fotos_formset(fila, datos, archivos)) for fila in detalles.forms]
    if datos is not None:
        valido = form.is_valid()
        detalles_validos = detalles.is_valid()
        especificaciones_validas = datos_especificaciones is None or especificaciones.is_valid()
        fotos_validas = [
            fotos.is_valid() for fila, fotos in filas
            if not getattr(fila, 'cleaned_data', {}).get('DELETE')
        ]
        if valido and detalles_validos and especificaciones_validas and all(fotos_validas):
            formsets_fotos = [
                fotos for fila, fotos in filas if not getattr(fila, 'cleaned_data', {}).get('DELETE')
            ]
            existentes = {
                fila_foto.instance.archivo.name
                for fs in formsets_fotos
                for fila_foto in fs.forms
                if fila_foto.instance.pk and fila_foto.instance.archivo and fila_foto.instance.archivo.name
            }
            pks_detalles = {id(fila.instance): fila.instance.pk for fila, _ in filas}
            pks_fotos = {
                id(fila_foto.instance): fila_foto.instance.pk
                for fs in formsets_fotos
                for fila_foto in fs.forms
            }
            try:
                with transaction.atomic():
                    if pk is not None:
                        # Bloquea la entrada para que no se elimine mientras se guardan sus detalles.
                        get_object_or_404(EntradaCatalogo.objects.select_for_update(), tipo=tipo, pk=pk)
                    form.save()
                    detalles.save()
                    if datos_especificaciones is not None:
                        especificaciones.save()
                    for fotos in formsets_fotos:
                        fotos.save()
                return redirect(enlace_seccion(ancla))
            except (StorageException, ImproperlyConfigured, httpx.HTTPError, OSError) as error:
                logger.exception('Error al subir imágenes del catálogo "%s".', tipo)
                if pk is None:
                    entrada.pk = None
                for fila, _ in filas:
                    fila.instance.pk = pks_detalles.get(id(fila.instance))
                _limpiar_subidas_fallidas(formsets_fotos, existentes, pks_fotos)
                form.add_error(None, _mensaje_error_storage(error, 'las imágenes'))

    plantilla = detalles.empty_form
    return render(request, 'edicion/editar.html', {
        'titulo': f'Editar {tipo}' if pk is not None else f'Agregar {tipo}',
        'regreso': reverse('gestionar_catalogo', kwargs={'tipo': tipo}),
        'etiqueta_regreso': seccion,
        'enlace_eliminar': reverse('eliminar_catalogo', args=[tipo, pk]) if pk is not None else '',
        'tipo_catalogo': tipo,
        'form': form,
        'detalles': detalles,
        'especificaciones': especificaciones,
        'filas': filas,
        'plantilla_detalle': plantilla,
        'plantilla_fotos': obtener_fotos_formset(plantilla),
        'subelemento': subelemento,
    })


@never_cache
@solo_administrador
@require_http_methods(['GET', 'HEAD', 'POST'])
@override('es')
def configurar_especificaciones_servicio(request, pk):
    servicio = get_object_or_404(EntradaCatalogo, tipo=EntradaCatalogo.Tipo.SERVICIO, pk=pk)
    datos = request.POST if request.method == 'POST' else None
    especificaciones = EspecificacionesServicioFormSet(datos, instance=servicio)
    if datos is not None and especificaciones.is_valid():
        with transaction.atomic():
            especificaciones.save()
        messages.success(request, f'Se actualizaron las características técnicas de «{servicio.titulo}».')
        return redirect(enlace_seccion('servicios'))

    return render(request, 'edicion/editar.html', {
        'titulo': f'Ficha técnica · {servicio.titulo}',
        'regreso': enlace_seccion('servicios'),
        'especificaciones': especificaciones,
    })


@never_cache
@solo_administrador
@require_http_methods(['GET', 'HEAD', 'POST'])
def eliminar_catalogo(request, tipo, pk):
    _, seccion, _, _ = obtener_catalogo(tipo)
    if request.method == 'POST':
        with transaction.atomic():
            entrada = get_object_or_404(EntradaCatalogo.objects.select_for_update(), tipo=tipo, pk=pk)
            entrada.delete()
        messages.success(request, f'Se eliminó «{entrada.titulo}» del catálogo.')
        return redirect('gestionar_catalogo', tipo=tipo)

    entrada = get_object_or_404(EntradaCatalogo, tipo=tipo, pk=pk)
    return render(request, 'edicion/eliminar_catalogo.html', {
        'titulo': f'Eliminar {tipo}',
        'regreso': reverse('gestionar_catalogo', args=[tipo]),
        'etiqueta_regreso': seccion,
        'entrada': entrada,
        'tipo': tipo,
    })


@never_cache
@solo_administrador
@require_http_methods(['GET', 'HEAD', 'POST'])
@override('es')
def configurar_datos(request, seccion):
    if seccion not in SECCIONES:
        raise Http404
    if seccion == 'apariencia':
        return redirect(f"{reverse('configurar_cuenta')}#paleta-colores")

    empresa = DatosEmpresa.objects.get(pk=1)
    regreso = enlace_seccion(seccion)
    datos = request.POST if request.method == 'POST' else None
    form = DatosEmpresaForm(datos, instance=empresa, seccion=seccion)
    campos = CamposEmpresaFormSet(datos, instance=empresa) if seccion == 'sobre-nosotros' else None
    if datos is not None:
        valido = form.is_valid()
        campos_validos = campos is None or campos.is_valid()
        if valido and campos_validos:
            with transaction.atomic():
                # Actualiza solo los campos de esta sección si hay otros editores abiertos.
                empresa = form.save(commit=False)
                empresa.save(update_fields=list(form.fields))
                if campos is not None:
                    campos.save()
            return redirect(regreso)

    return render(request, 'edicion/editar.html', {
        'titulo': f'Editar {SECCIONES[seccion]}',
        'regreso': regreso,
        'form': form,
        'campos': campos,
        'editar_carrusel': (
            reverse('configurar_carrusel', args=[seccion])
            if seccion in ('servicios', 'proyectos', 'sobre-nosotros')
            else ''
        ),
        'enlace_buzon': reverse('buzon_mensajes') if seccion == 'contacto' else '',
    })


@never_cache
@solo_administrador
@require_http_methods(['GET', 'HEAD', 'POST'])
@override('es')
def configurar_carrusel(request, seccion):
    if seccion not in CarruselSeccion.Seccion.values:
        raise Http404

    carrusel = CarruselSeccion.objects.filter(pk=seccion).first() or CarruselSeccion(seccion=seccion)
    datos = request.POST if request.method == 'POST' else None
    archivos = request.FILES if datos is not None else None
    form = CarruselSeccionForm(datos, instance=carrusel)
    fotos = FotosCarruselFormSet(datos, archivos, instance=carrusel, queryset=FotoCarrusel.objects.all())
    if datos is not None:
        valido = form.is_valid()
        fotos_validas = fotos.is_valid()
        if valido and fotos_validas:
            existentes = {
                fila.instance.archivo.name
                for fila in fotos.forms
                if fila.instance.pk and fila.instance.archivo and fila.instance.archivo.name
            }
            pks_fotos = {id(fila.instance): fila.instance.pk for fila in fotos.forms}
            try:
                with transaction.atomic():
                    form.save()
                    originales = [fila.instance.pk for fila in fotos.initial_forms]
                    actuales = set(carrusel.fotos.values_list('pk', flat=True))
                    if len(originales) == len(actuales) and set(originales) == actuales:
                        fotos.save()
                        return redirect(enlace_seccion(seccion))
                    transaction.set_rollback(True)
                    form.add_error(None, 'Las imágenes cambiaron. Recarga este editor para continuar.')
            except (StorageException, ImproperlyConfigured, httpx.HTTPError, OSError) as error:
                logger.exception('Error al subir imágenes del carrusel "%s".', seccion)
                _limpiar_subidas_fallidas([fotos], existentes, pks_fotos)
                form.add_error(None, _mensaje_error_storage(error, 'las imágenes del carrusel'))

    return render(request, 'edicion/editar.html', {
        'titulo': f'Carrusel de {carrusel.get_seccion_display()}',
        'regreso': enlace_seccion(seccion),
        'form': form,
        'fotos_carrusel': fotos,
    })


@sensitive_post_parameters('contrasena_actual', 'password')
@never_cache
@solo_administrador
@require_http_methods(['GET', 'HEAD', 'POST'])
@override('es')
def configurar_cuenta(request):
    admin_sitio = request.user.administracion_sacmin
    empresa = DatosEmpresa.objects.get(pk=1)
    accion = request.POST.get('accion') if request.method == 'POST' else None

    if accion == 'paleta_colores':
        form = ConfigurarCuentaForm(None, usuario=request.user)
        form_correo = CorreoSolicitudesAdminForm(instance=admin_sitio)
        if 'restaurar_paleta' in request.POST:
            empresa.paleta_colores = PALETA_POR_DEFECTO
            empresa.save(update_fields=['paleta_colores'])
            messages.success(request, 'Se restauró la paleta de colores original del sitio.')
            return redirect(f"{reverse('configurar_cuenta')}#paleta-colores")
        form_paleta = PaletaSitioForm(request.POST, instance=empresa)
        if form_paleta.is_valid():
            actualizada = form_paleta.save(commit=False)
            actualizada.save(update_fields=['paleta_colores'])
            nombre_paleta = PALETAS_POR_CODIGO[actualizada.paleta_colores]['nombre']
            messages.success(
                request,
                f'Se aplicó la paleta "{nombre_paleta}" para todos los visitantes.',
            )
            return redirect(f"{reverse('configurar_cuenta')}#paleta-colores")
    elif accion == 'correo_solicitudes':
        form_correo = CorreoSolicitudesAdminForm(request.POST, instance=admin_sitio)
        form = ConfigurarCuentaForm(None, usuario=request.user)
        form_paleta = PaletaSitioForm(instance=empresa)
        if form_correo.is_valid():
            actualizado = form_correo.save()
            messages.success(
                request,
                f'Las solicitudes de servicio ahora llegarán a {actualizado.correo_solicitudes}.',
            )
            return redirect('configurar_cuenta')
    else:
        datos = request.POST if request.method == 'POST' else None
        form = ConfigurarCuentaForm(datos, usuario=request.user)
        form_correo = CorreoSolicitudesAdminForm(instance=admin_sitio)
        form_paleta = PaletaSitioForm(instance=empresa)
        if datos is not None and form.is_valid():
            usuario = form.guardar()
            if usuario is not None:
                update_session_auth_hash(request, usuario)
                messages.success(request, 'Se guardaron los cambios de tu cuenta.')
                return redirect('configurar_cuenta')

    return render(request, 'edicion/editar.html', {
        'titulo': 'Configurar cuenta',
        'regreso': enlace_seccion('inicio'),
        'form': form,
        'form_correo_solicitudes': form_correo,
        'form_paleta': form_paleta,
        'catalogo_paletas': PALETAS_SITIO,
        'enlace_buzon': reverse('buzon_mensajes'),
    })


@never_cache
@solo_administrador
@require_safe
def buzon_mensajes(request):
    estado = request.GET.get('estado', 'todas')
    if estado not in ('todas', 'nuevas', 'pendientes', 'respondidas'):
        estado = 'todas'

    solicitudes = SolicitudServicio.objects.annotate(total_respuestas=Count('respuestas'))
    if estado == 'nuevas':
        solicitudes = solicitudes.filter(leida=False)
    elif estado == 'pendientes':
        solicitudes = solicitudes.filter(respondida=False)
    elif estado == 'respondidas':
        solicitudes = solicitudes.filter(respondida=True)

    contadores = {
        'todas': SolicitudServicio.objects.count(),
        'nuevas': SolicitudServicio.objects.filter(leida=False).count(),
        'pendientes': SolicitudServicio.objects.filter(respondida=False).count(),
        'respondidas': SolicitudServicio.objects.filter(respondida=True).count(),
    }

    return render(request, 'edicion/buzon.html', {
        'titulo': 'Buzón de mensajes',
        'regreso': enlace_seccion('contacto'),
        'estado': estado,
        'contadores': contadores,
        'solicitudes': solicitudes,
        'correo_solicitudes_admin': obtener_correo_solicitudes_admin(),
    })


def _enviar_respuesta_correo(solicitud, asunto, mensaje):
    empresa = DatosEmpresa.objects.filter(pk=1).first()
    saludo = f'Hola {solicitud.nombre},' if solicitud.nombre else 'Hola,'
    texto_plano = (
        f'{saludo}\n\n'
        f'{mensaje}\n\n'
        '--- Tu solicitud original ---\n'
        f'{solicitud.descripcion}\n\n'
        'Saludos,\n'
        'Equipo SACMIN SpA'
    )
    if empresa and (empresa.correo or empresa.telefono):
        contacto_empresa = ' · '.join(dato for dato in (empresa.correo, empresa.telefono) if dato)
        texto_plano = f'{texto_plano}\n{contacto_empresa}'

    cuerpo_html = render_to_string('correos/respuesta_solicitud.html', {
        'saludo': saludo,
        'mensaje': mensaje,
        'solicitud': solicitud,
        'empresa': empresa,
    })
    reply_to = [empresa.correo] if empresa and empresa.correo else None
    correo = EmailMultiAlternatives(
        subject=asunto,
        body=texto_plano,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[solicitud.correo],
        reply_to=reply_to,
    )
    correo.attach_alternative(cuerpo_html, 'text/html')
    enviar_correo_sistema(correo)


@never_cache
@solo_administrador
@require_http_methods(['GET', 'HEAD', 'POST'])
@override('es')
def detalle_mensaje(request, pk):
    solicitud = get_object_or_404(
        SolicitudServicio.objects.prefetch_related('respuestas'),
        pk=pk,
    )
    if request.method in ('GET', 'HEAD') and not solicitud.leida:
        solicitud.leida = True
        solicitud.save(update_fields=['leida'])

    if request.method == 'POST':
        accion = request.POST.get('accion', 'responder')
        if accion == 'no_leida':
            solicitud.leida = False
            solicitud.save(update_fields=['leida'])
            messages.info(request, 'La solicitud volvió a marcarse como no leída.')
            return redirect('buzon_mensajes')
        if accion == 'eliminar':
            solicitud.delete()
            messages.success(request, 'Se eliminó la solicitud del buzón.')
            return redirect('buzon_mensajes')

        form = RespuestaSolicitudForm(request.POST)
        if form.is_valid():
            asunto = form.cleaned_data['asunto']
            mensaje = form.cleaned_data['mensaje']
            try:
                _enviar_respuesta_correo(solicitud, asunto, mensaje)
            except (smtplib.SMTPException, OSError) as error:
                form.add_error(
                    None,
                    f'No se pudo enviar el correo electrónico ({error}). Revisa la configuración SMTP en .env.',
                )
            else:
                with transaction.atomic():
                    RespuestaSolicitud.objects.create(
                        solicitud=solicitud,
                        administrador=request.user,
                        correo_destino=solicitud.correo,
                        asunto=asunto,
                        mensaje=mensaje,
                    )
                    solicitud.respondida = True
                    solicitud.respondida_en = timezone.now()
                    solicitud.leida = True
                    solicitud.save(update_fields=['respondida', 'respondida_en', 'leida'])
                messages.success(request, f'Respuesta enviada por correo a {solicitud.correo}.')
                return redirect('detalle_mensaje', pk=solicitud.pk)
    else:
        form = RespuestaSolicitudForm(initial={
            'asunto': 'Respuesta a tu solicitud de servicio - SACMIN SpA',
        })

    return render(request, 'edicion/mensaje.html', {
        'titulo': f'Solicitud de {solicitud.nombre or solicitud.correo}',
        'regreso': reverse('buzon_mensajes'),
        'etiqueta_regreso': 'Volver al buzón',
        'solicitud': solicitud,
        'respuestas': solicitud.respuestas.all(),
        'form': form,
        'correo_consola': getattr(settings, 'MODO_CORREO_CONSOLA', False),
    })
