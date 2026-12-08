from django.db import migrations


SERVICIOS = (
    {
        'nombre': 'Electricidad industrial',
        'areas': (
            (
                'Tableros y distribución eléctrica',
                'Montaje y renovación de tableros de fuerza y control, canalizaciones y alimentadores industriales.',
                ('Tablero de fuerza', 'Canalizaciones eléctricas', 'Montaje del tablero'),
            ),
            (
                'Automatización y control',
                'Integración de PLC, sensores y variadores de frecuencia para monitorear y controlar los procesos.',
                ('Gabinete de control', 'Sensores de proceso', 'Variadores de frecuencia'),
            ),
            (
                'Diagnóstico y mantenimiento eléctrico',
                'Inspección de circuitos, detección de fallas y mantenimiento preventivo de motores y equipos eléctricos.',
                ('Inspección de circuitos', 'Medición eléctrica', 'Revisión de motores'),
            ),
        ),
    },
    {
        'nombre': 'Mecánica industrial',
        'areas': (
            (
                'Montaje y alineación de maquinaria',
                'Instalación, nivelación y alineación de motores, reductores y otros equipos de planta.',
                ('Preparación de la base', 'Alineación de ejes', 'Maquinaria instalada'),
            ),
            (
                'Mantenimiento de equipos rotativos',
                'Inspección y reparación de bombas, ventiladores, rodamientos y sistemas de transmisión.',
                ('Inspección de la bomba', 'Cambio de rodamientos', 'Conjunto rotativo armado'),
            ),
            (
                'Soldadura y fabricación metálica',
                'Fabricación y reparación de soportes, protecciones y componentes metálicos para equipos e instalaciones.',
                ('Preparación de piezas', 'Uniones soldadas', 'Estructura terminada'),
            ),
        ),
    },
)

PROYECTOS = (
    {
        'sector': 'Procesamiento de alimentos',
        'cliente': 'Alimentos Ranco Claro',
        'titulo': 'Modernización de una línea de envasado',
        'descripcion': 'Se renovó el tablero de control y se integraron sensores, variadores de frecuencia y una interfaz de operación para coordinar el transporte y el llenado.',
        'fotos': ('Tablero de control', 'Sensores en la línea', 'Puesta en marcha del envasado'),
    },
    {
        'sector': 'Industria maderera',
        'cliente': 'Forestal Canelo Austral',
        'titulo': 'Reparación de un sistema de transporte',
        'descripcion': 'Se cambiaron rodamientos y acoples, se repararon soportes y se alinearon los accionamientos de la cinta antes de la puesta en marcha.',
        'fotos': ('Cinta transportadora', 'Reparación de soportes', 'Alineación del accionamiento'),
    },
    {
        'sector': 'Tratamiento de aguas',
        'cliente': 'Aguas Bruma Sur',
        'titulo': 'Montaje de una estación de bombeo',
        'descripcion': 'Se instalaron y alinearon bombas centrífugas, se montó el tablero de fuerza y se verificó el control por nivel mediante pruebas de operación.',
        'fotos': ('Bombas centrífugas', 'Tablero de fuerza', 'Pruebas de operación'),
    },
    {
        'sector': 'Manufactura y embalaje',
        'cliente': 'Envases Mirador del Calle-Calle',
        'titulo': 'Adecuación eléctrica para una nueva línea',
        'descripcion': 'Se instalaron alimentadores, canalizaciones y protecciones para los nuevos equipos, y se realizaron pruebas antes de conectar la línea a producción.',
        'fotos': ('Canalizaciones de la línea', 'Protecciones eléctricas', 'Conexión de los equipos'),
    },
)


def cargar_contenido(apps, schema_editor):
    alias = schema_editor.connection.alias
    empresas = apps.get_model('app_web', 'DatosEmpresa').objects.using(alias)
    campos = apps.get_model('app_web', 'CampoEmpresa').objects.using(alias)
    entradas = apps.get_model('app_web', 'EntradaCatalogo').objects.using(alias)
    detalles = apps.get_model('app_web', 'DetalleCatalogo').objects.using(alias)
    fotos = apps.get_model('app_web', 'FotoCatalogo').objects.using(alias)

    empresa, creada = empresas.get_or_create(pk=1, defaults={
        'portada_rotulo': 'SACMIN SpA · Valdivia, Chile',
        'portada_titulo': 'Electricidad y mecánica industrial',
        'portada_descripcion': 'Montaje y mantenimiento de equipos, instalaciones eléctricas y sistemas de control para plantas industriales.',
        'descripcion': (
            'SACMIN SpA es una empresa de Valdivia, en la Región de Los Ríos, que inició sus actividades '
            'en 2014. Su propietario es Luis Ochoa.\n\n'
            'Nos dedicamos al montaje y mantenimiento de instalaciones eléctricas y equipos mecánicos. '
            'Nuestras especialidades incluyen tableros de fuerza y control, automatización, alineación '
            'de maquinaria, mantenimiento de equipos rotativos y fabricación metálica.'
        ),
        'contacto_descripcion': 'Cuéntanos qué servicio necesitas y déjanos un medio de contacto.',
        'correo': 'contacto@sacmin.example',
        'telefono': '+56 9 0000 0000',
        'contacto_nota': 'Correo y teléfono de ejemplo.',
    })
    if creada:
        campos.bulk_create([
            campos.model(empresa=empresa, etiqueta='Inicio de actividades', valor='2014'),
            campos.model(empresa=empresa, etiqueta='Propietario', valor='Luis Ochoa'),
            campos.model(empresa=empresa, etiqueta='Ubicación', valor='Valdivia, Chile'),
        ])

    if not entradas.filter(tipo='servicio').exists():
        for servicio in SERVICIOS:
            entrada = entradas.create(tipo='servicio', titulo=servicio['nombre'])
            for titulo, descripcion, titulos_fotos in servicio['areas']:
                detalle = detalles.create(entrada=entrada, titulo=titulo, descripcion=descripcion)
                fotos.bulk_create([fotos.model(detalle=detalle, titulo=titulo) for titulo in titulos_fotos])

    if not entradas.filter(tipo='proyecto').exists():
        for proyecto in PROYECTOS:
            datos = {clave: valor for clave, valor in proyecto.items() if clave != 'fotos'}
            entradas.create(tipo='proyecto', fotos_originales=[
                {'titulo': titulo} for titulo in proyecto['fotos']
            ], **datos)


class Migration(migrations.Migration):
    dependencies = [('app_web', '0003_contenido_administrable')]

    operations = [migrations.RunPython(cargar_contenido, migrations.RunPython.noop)]
