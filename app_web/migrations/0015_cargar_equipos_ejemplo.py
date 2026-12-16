from django.db import migrations


EQUIPOS_EJEMPLO = (
    {
        'nombre': 'Analizador de calidad eléctrica',
        'caracteristicas': (
            (
                'Medición de armónicos y potencia',
                'Registra tensiones, corrientes y factor de potencia en tableros trifásicos de planta.',
                ('Panel de medición eléctrica', 'Pinzas amperimétricas trifásicas'),
            ),
            (
                'Registro continuo en carga',
                'Captura microcortes, transientes y picos de demanda durante jornadas reales de operación.',
                ('Captura de eventos en tablero', 'Monitoreo de carga industrial'),
            ),
            (
                'Seguridad industrial CAT IV',
                'Instrumento portátil con sensores flexibles para pruebas seguras sin detener procesos.',
                ('Conexión aislada de prueba', 'Verificación de protecciones'),
            ),
        ),
    },
    {
        'nombre': 'Alineador láser de ejes',
        'caracteristicas': (
            (
                'Precisión centesimal en acoplamientos',
                'Mide desalineación angular y paralela entre motores, bombas y reductores industriales.',
                ('Cabezales láser en eje', 'Lectura de tolerancias'),
            ),
            (
                'Ajuste en tiempo real',
                'Guía la corrección con calces calibrados para reducir vibración y desgaste prematuro.',
                ('Calibración de base motora', 'Alineación de acoplamiento'),
            ),
            (
                'Respaldo técnico de montaje',
                'Entrega comparativa de estado inicial y final para historial de mantenimiento preventivo.',
                ('Medición comparativa', 'Equipo alineado en servicio'),
            ),
        ),
    },
    {
        'nombre': 'Cámara termográfica industrial',
        'caracteristicas': (
            (
                'Detección de puntos calientes',
                'Identifica falsos contactos, bornes sobrecalentados y desequilibrios en tableros de fuerza.',
                ('Inspección infrarroja de tablero', 'Revisión de contactores'),
            ),
            (
                'Diagnóstico sin contacto',
                'Evalúa equipos energizados y partes móviles a distancia segura sin interrumpir la producción.',
                ('Termografía de motor eléctrico', 'Medición en transmisión mecánica'),
            ),
            (
                'Control térmico preventivo',
                'Documenta temperaturas de operación en rodamientos, acoples y alimentadores principales.',
                ('Registro térmico de rodamiento', 'Comparativa de temperatura'),
            ),
        ),
    },
)


def cargar_equipos(apps, schema_editor):
    alias = schema_editor.connection.alias
    entradas = apps.get_model('app_web', 'EntradaCatalogo').objects.using(alias)
    detalles = apps.get_model('app_web', 'DetalleCatalogo').objects.using(alias)
    fotos = apps.get_model('app_web', 'FotoCatalogo').objects.using(alias)

    if entradas.filter(tipo='equipo').exists():
        return

    for equipo in EQUIPOS_EJEMPLO:
        entrada = entradas.create(tipo='equipo', titulo=equipo['nombre'])
        for titulo, descripcion, titulos_fotos in equipo['caracteristicas']:
            detalle = detalles.create(entrada=entrada, titulo=titulo, descripcion=descripcion)
            fotos.bulk_create([fotos.model(detalle=detalle, titulo=foto_titulo) for foto_titulo in titulos_fotos])


class Migration(migrations.Migration):
    dependencies = [('app_web', '0014_seccion_equipos')]

    operations = [migrations.RunPython(cargar_equipos, migrations.RunPython.noop)]
