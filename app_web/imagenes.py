from io import BytesIO

from PIL import Image, ImageOps


MAX_DIMENSION_IMAGEN = (1280, 1280)
CALIDAD_WEBP = 75


def optimizar_imagen_webp(origen):
    """Convierte y optimiza una imagen a WebP liviano conservando transparencia si existe."""
    if hasattr(origen, 'seek'):
        origen.seek(0)
    with Image.open(origen) as original:
        preparada = ImageOps.exif_transpose(original)
        modo = 'RGBA' if preparada.has_transparency_data else 'RGB'
        if preparada.mode != modo:
            preparada = preparada.convert(modo)
        preparada.thumbnail(MAX_DIMENSION_IMAGEN, Image.Resampling.LANCZOS)
        salida = BytesIO()
        preparada.save(
            salida,
            format='WEBP',
            quality=CALIDAD_WEBP,
            method=4,
            optimize=True,
        )
        return salida.getvalue(), *preparada.size
