from getpass import getpass

from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from app_web.forms import RegistroForm
from app_web.models import AdministradorSitio


class Command(BaseCommand):
    help = 'Crea la cuenta única que puede editar la página de SACMIN.'

    def add_arguments(self, parser):
        parser.add_argument('--correo', default='administrador@sacmin.example')

    def handle(self, *args, **options):
        if AdministradorSitio.objects.exists():
            self.stdout.write('La cuenta administradora ya está configurada.')
            return

        form = RegistroForm({
            'username': 'administrador',
            'email': options['correo'],
            'password': getpass('Contraseña inicial de administrador: '),
        })
        if not form.is_valid():
            raise CommandError(form.errors.as_text())

        try:
            with transaction.atomic():
                usuario = form.save()
                if usuario is None:
                    raise CommandError(form.errors.as_text())
                AdministradorSitio.objects.create(usuario=usuario)
        except IntegrityError:
            if not AdministradorSitio.objects.exists():
                raise
            raise CommandError('La cuenta administradora ya está configurada.') from None

        self.stdout.write(self.style.SUCCESS(f'Cuenta administradora creada para {usuario.email}.'))
