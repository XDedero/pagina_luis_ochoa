from django.contrib import admin

from .models import RespuestaSolicitud, SolicitudServicio


class RespuestaSolicitudInline(admin.TabularInline):
    model = RespuestaSolicitud
    extra = 0
    readonly_fields = ('administrador', 'correo_destino', 'asunto', 'mensaje', 'enviada_en')


@admin.register(SolicitudServicio)
class SolicitudServicioAdmin(admin.ModelAdmin):
    list_display = ('correo', 'usuario', 'nombre', 'telefono', 'notificacion_enviada', 'leida', 'respondida', 'creada_en')
    list_filter = ('notificacion_enviada', 'leida', 'respondida', 'creada_en')
    search_fields = ('nombre', 'correo', 'telefono', 'descripcion', 'usuario__username')
    readonly_fields = ('creada_en', 'respondida_en')
    inlines = [RespuestaSolicitudInline]
