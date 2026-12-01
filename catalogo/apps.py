from django.apps import AppConfig


class CatalogoConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'catalogo'

    def ready(self):
        from django.db.backends.signals import connection_created

        from .busqueda import registrar_mayusculas

        connection_created.connect(registrar_mayusculas, dispatch_uid="upb_mayusculas")
