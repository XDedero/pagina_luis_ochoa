from django.db import migrations, models


def actualizar_correo_administrador(apps, schema_editor):
    alias = schema_editor.connection.alias
    AdministradorSitio = apps.get_model('app_web', 'AdministradorSitio')
    AdministradorSitio.objects.using(alias).filter(
        correo_solicitudes='csmiller2026@gmail.com',
    ).update(correo_solicitudes='pendejonmierdero@gmail.com')


class Migration(migrations.Migration):

    dependencies = [
        ('app_web', '0009_cuenta_solicitudes_y_correo_admin'),
    ]

    operations = [
        migrations.AlterField(
            model_name='administradorsitio',
            name='correo_solicitudes',
            field=models.EmailField(
                default='pendejonmierdero@gmail.com',
                max_length=254,
                verbose_name='correo de recepción de solicitudes',
            ),
        ),
        migrations.RunPython(actualizar_correo_administrador, migrations.RunPython.noop),
    ]
