PALETA_POR_DEFECTO = 'acero_ambar'

PALETAS_SITIO = (
    {
        'codigo': 'acero_ambar',
        'nombre': 'Grafito y Amarillo Anaranjado (Original)',
        'descripcion': 'Difuminado de amarillo anaranjado a la izquierda hacia negro grafito a la derecha, botones naranjos y letras amarillas.',
        'muestras': ['#e99c0c', '#000000', '#b34600', '#a33e00', '#ffe159'],
    },
    {
        'codigo': 'azul_cobalto',
        'nombre': 'Cobalto Eléctrico',
        'descripcion': 'Azul marino profundo con acentos celeste eléctrico.',
        'muestras': ['#0f1b2d', '#16263d', '#38bdf8', '#1e4976', '#f0f7ff'],
    },
    {
        'codigo': 'cobre_industrial',
        'nombre': 'Cobre y Grafito',
        'descripcion': 'Grafito oscuro combinado con tonos cobre de bobinado.',
        'muestras': ['#221e1f', '#2e282a', '#e5854f', '#6b4638', '#f8f4f2'],
    },
    {
        'codigo': 'verde_austral',
        'nombre': 'Bosque Austral',
        'descripcion': 'Verde pino oscuro del sur con acentos dorados.',
        'muestras': ['#162420', '#20342f', '#eab354', '#2b594d', '#f1f8f6'],
    },
    {
        'codigo': 'pizarra_esmeralda',
        'nombre': 'Titanio y Esmeralda',
        'descripcion': 'Gris titanio neutro con verde esmeralda técnico.',
        'muestras': ['#1d232a', '#27303a', '#34d399', '#26534a', '#f3f6f9'],
    },
    {
        'codigo': 'marfil_acero',
        'nombre': 'Claridad Industrial',
        'descripcion': 'Fondo claro técnico con tarjetas blancas, azul acero y ámbar.',
        'muestras': ['#eef2f6', '#ffffff', '#e09119', '#24476b', '#16202a'],
    },
    {
        'codigo': 'noche_violeta',
        'nombre': 'Medianoche Violeta',
        'descripcion': 'Azul tinta con iluminación lavanda y tarjetas color ciruela.',
        'muestras': ['#1b1930', '#28243f', '#cab5ff', '#56418b', '#f5f0ff'],
    },
    {
        'codigo': 'oceano_turquesa',
        'nombre': 'Océano y Turquesa',
        'descripcion': 'Azul petróleo con reflejos turquesa y cabeceras azul profundo.',
        'muestras': ['#10252d', '#1a343d', '#66e2ce', '#21606b', '#eefcfb'],
    },
    {
        'codigo': 'arena_terracota',
        'nombre': 'Arena y Terracota',
        'descripcion': 'Arena clara y marfil con botones terracota y cabeceras arcilla.',
        'muestras': ['#f6eee4', '#fffaf4', '#f1a177', '#874631', '#3a2923'],
    },
    {
        'codigo': 'niebla_salvia',
        'nombre': 'Niebla y Salvia',
        'descripcion': 'Blanco mineral y salvia suave con detalles verde bosque.',
        'muestras': ['#edf3ee', '#fafffa', '#add7ae', '#345c4a', '#20342c'],
    },
)

OPCIONES_PALETA = [(paleta['codigo'], paleta['nombre']) for paleta in PALETAS_SITIO]
PALETAS_POR_CODIGO = {paleta['codigo']: paleta for paleta in PALETAS_SITIO}
