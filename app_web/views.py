from io import BytesIO

from django.contrib import messages
from django.contrib.auth import login, logout
from django.db.models import Prefetch
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from PIL import Image

from .forms import InicioSesionForm, RegistroForm, SolicitudServicioForm
from .models import CarruselSeccion, DatosEmpresa, DetalleCatalogo, EntradaCatalogo, FotoCatalogo, FotoCarrusel


def contexto_apariencia(request):
    return {'color_texto_sitio': DatosEmpresa.objects.filter(pk=1).values_list('color_texto', flat=True).first()}


@require_http_methods(['GET', 'HEAD', 'POST'])
def pagina(request):
    form = SolicitudServicioForm(request.POST if request.method == 'POST' else None)
    if form.is_bound and form.is_valid():
        form.save()
        messages.success(request, 'Recibimos tu solicitud. Te responderemos al correo electrónico que indicaste.')
        return redirect(f"{reverse('inicio')}#contacto")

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
    })


@require_safe
def seccion(request, ancla):
    return redirect(f"{reverse('inicio')}#{ancla}")


@sensitive_post_parameters('password')
@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect('inicio')

    form = InicioSesionForm(request.POST if request.method == 'POST' else None, request=request)
    if form.is_bound and form.is_valid():
        login(request, form.usuario)
        return redirect('inicio')

    return render(request, 'acceso.html', {'form': form})


@sensitive_post_parameters('password')
@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def crear_cuenta(request):
    if request.user.is_authenticated:
        return redirect('inicio')

    form = RegistroForm(request.POST if request.method == 'POST' else None)
    if form.is_bound and form.is_valid():
        usuario = form.save()
        if usuario is not None:
            login(request, usuario)
            return redirect('inicio')

    return render(request, 'acceso.html', {'form': form, 'registro': True})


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
