import mimetypes
from pathlib import PurePosixPath

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible
from storage3.exceptions import StorageException
from supabase import create_client


@deconstructible
class SupabaseStorage(Storage):
    """Backend de almacenamiento para guardar y servir imágenes desde Supabase Storage."""

    def __init__(self, supabase_url=None, supabase_key=None, bucket_name=None):
        self.supabase_url = (supabase_url or getattr(settings, 'SUPABASE_URL', '')).strip()
        self.supabase_key = (supabase_key or getattr(settings, 'SUPABASE_SERVICE_ROLE_KEY', '')).strip()
        self.bucket_name = (bucket_name or getattr(settings, 'SUPABASE_BUCKET', 'imagenes')).strip() or 'imagenes'
        self._cliente = None
        self._bucket_verificado = False

    def _normalizar_ruta(self, name):
        ruta = PurePosixPath(str(name).replace('\\', '/')).as_posix().lstrip('/')
        return ruta

    def _obtener_cliente(self):
        if self._cliente is None:
            if not self.supabase_url or not self.supabase_key:
                raise ImproperlyConfigured(
                    'Faltan SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY para usar Supabase Storage.'
                )
            self._cliente = create_client(self.supabase_url, self.supabase_key)
        return self._cliente

    def _bucket(self):
        return self._obtener_cliente().storage.from_(self.bucket_name)

    def asegurar_bucket(self):
        if self._bucket_verificado:
            return
        cliente = self._obtener_cliente()
        try:
            cliente.storage.get_bucket(self.bucket_name)
        except StorageException:
            cliente.storage.create_bucket(
                self.bucket_name,
                name=self.bucket_name,
                options={
                    'public': True,
                    'allowed_mime_types': ['image/webp', 'image/avif', 'image/png', 'image/jpeg'],
                },
            )
        self._bucket_verificado = True

    def get_available_name(self, name, max_length=None):
        ruta = self._normalizar_ruta(name)
        disponible = super().get_available_name(ruta, max_length=max_length)
        return self._normalizar_ruta(disponible)

    def _save(self, name, content):
        self.asegurar_bucket()
        ruta = self._normalizar_ruta(name)
        content.seek(0)
        datos = content.read()
        content_type = mimetypes.guess_type(ruta)[0] or 'image/webp'
        self._bucket().upload(
            ruta,
            datos,
            file_options={
                'content-type': content_type,
                'cache-control': '31536000',
                'upsert': 'true',
            },
        )
        return ruta

    def _open(self, name, mode='rb'):
        ruta = self._normalizar_ruta(name)
        datos = self._bucket().download(ruta)
        return ContentFile(datos, name=ruta)

    def delete(self, name):
        if not name:
            return
        ruta = self._normalizar_ruta(name)
        try:
            self._bucket().remove([ruta])
        except StorageException:
            pass

    def exists(self, name):
        if not name:
            return False
        ruta = self._normalizar_ruta(name)
        return bool(self._bucket().exists(ruta))

    def size(self, name):
        ruta = self._normalizar_ruta(name)
        info = self._bucket().info(ruta)
        if isinstance(info, dict):
            return int(info.get('size') or info.get('metadata', {}).get('size') or 0)
        return 0

    def url(self, name):
        if not name:
            return ''
        ruta = self._normalizar_ruta(name)
        return self._bucket().get_public_url(ruta)
