"""
URL configuration for proyecto_pagina project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path

from app_web.models import FotoCarrusel
from app_web.views import (
    animacion_3d, cerrar_sesion, confirmar_cambio_contrasena, crear_cuenta, imagen_publicada,
    iniciar_sesion, pagina, seccion, solicitar_cambio_contrasena,
)
from app_web.vistas_edicion import (
    buzon_mensajes, configurar_carrusel, configurar_catalogo, configurar_cuenta, configurar_datos,
    configurar_especificaciones_servicio, detalle_mensaje, eliminar_catalogo, gestionar_catalogo,
)

urlpatterns = [
    path('', pagina, name='inicio'),
    path('servicios/', seccion, {'ancla': 'servicios'}, name='servicios'),
    path('equipos/', seccion, {'ancla': 'equipos'}, name='equipos'),
    path('proyectos/', seccion, {'ancla': 'proyectos'}, name='proyectos'),
    path('sobre-nosotros/', seccion, {'ancla': 'sobre-nosotros'}, name='sobre_nosotros'),
    path('contacto/', seccion, {'ancla': 'contacto'}, name='contacto'),
    path('iniciar-sesion/', iniciar_sesion, name='iniciar_sesion'),
    path('crear-cuenta/', crear_cuenta, name='crear_cuenta'),
    path('cerrar-sesion/', cerrar_sesion, name='cerrar_sesion'),
    path('cambiar-contrasena/', solicitar_cambio_contrasena, name='solicitar_cambio_contrasena'),
    path('cambiar-contrasena/<uidb64>/<token>/', confirmar_cambio_contrasena, name='confirmar_cambio_contrasena'),
    path('configuracion/cuenta/', configurar_cuenta, name='configurar_cuenta'),
    path('configuracion/buzon/', buzon_mensajes, name='buzon_mensajes'),
    path('configuracion/buzon/<int:pk>/', detalle_mensaje, name='detalle_mensaje'),
    path('configuracion/carrusel/<slug:seccion>/', configurar_carrusel, name='configurar_carrusel'),
    path('configuracion/pagina/<slug:seccion>/', configurar_datos, name='configurar_datos'),
    path('configuracion/catalogo/servicio/<int:pk>/especificaciones/', configurar_especificaciones_servicio,
         name='configurar_especificaciones_servicio'),
    path('configuracion/catalogo/<str:tipo>/', gestionar_catalogo, name='gestionar_catalogo'),
    path('configuracion/catalogo/<str:tipo>/agregar/', configurar_catalogo, name='agregar_catalogo'),
    path('configuracion/catalogo/<str:tipo>/<int:pk>/', configurar_catalogo, name='editar_catalogo'),
    path('configuracion/catalogo/<str:tipo>/<int:pk>/eliminar/', eliminar_catalogo, name='eliminar_catalogo'),
    path('imagenes/catalogo/<int:pk>.webp', imagen_publicada, name='foto_catalogo'),
    path('imagenes/catalogo/<int:pk>.png', imagen_publicada, {'formato': 'png'}, name='foto_catalogo_compatible'),
    path('imagenes/carrusel/<int:pk>.webp', imagen_publicada, {'modelo': FotoCarrusel}, name='foto_carrusel'),
    path('imagenes/carrusel/<int:pk>.png', imagen_publicada,
         {'modelo': FotoCarrusel, 'formato': 'png'}, name='foto_carrusel_compatible'),
    path('animaciones-3d/<slug:slug>/', animacion_3d, name='animacion_3d'),
    path('admin/', admin.site.urls),
]

if settings.DEBUG and not settings.USANDO_SUPABASE_STORAGE:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
