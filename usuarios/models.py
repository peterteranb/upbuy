import os
import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("El correo es obligatorio")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


def ruta_carnet(usuario, nombre):
    """UP-53: nombre al azar para que la dirección de la foto del carnet no se pueda adivinar."""
    extension = os.path.splitext(nombre)[1].lower()
    return f"verificaciones/{uuid.uuid4().hex}{extension}"


class Usuario(AbstractUser):
    """Usuario del marketplace: inicia sesión con su correo, no con username."""

    username = None
    email = models.EmailField("correo", unique=True)
    email_verificado = models.BooleanField("correo verificado", default=False)
    carrera = models.CharField("carrera", max_length=80, blank=True)
    foto = models.ImageField("foto", upload_to="perfiles/%Y/%m/", blank=True)

    # ---- UP-53 · HU-33 Verificar que quien vende es estudiante ----
    class Verificacion(models.TextChoices):
        SIN_ENVIAR = "sin_enviar", "Sin verificar"
        PENDIENTE = "pendiente", "Verificación pendiente"
        APROBADA = "aprobada", "Estudiante verificado"
        RECHAZADA = "rechazada", "Verificación rechazada"

    # null=True: las cuentas sin código guardan NULL y no chocan con unique (criterio 4).
    codigo_upb = models.CharField("código UPB", max_length=10, unique=True, null=True, blank=True)
    carnet = models.ImageField("foto del carnet", upload_to=ruta_carnet, blank=True)
    verificacion = models.CharField(
        "verificación de estudiante", max_length=10,
        choices=Verificacion.choices, default=Verificacion.SIN_ENVIAR,
    )
    verificacion_motivo = models.TextField("motivo del rechazo", blank=True)
    verificacion_enviada_en = models.DateTimeField("verificación enviada en", null=True, blank=True)
    verificacion_revisada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="verificaciones_revisadas", verbose_name="verificación revisada por",
    )
    verificacion_revisada_en = models.DateTimeField("verificación revisada en", null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UsuarioManager()

    def __str__(self):
        return self.email

    @property
    def es_estudiante_verificado(self):
        return self.verificacion == self.Verificacion.APROBADA
