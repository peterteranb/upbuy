from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from anuncios.models import Anuncio


class Calificacion(models.Model):
    """Calificación que deja el comprador de una venta. Una sola por anuncio vendido (UP-38)."""

    anuncio = models.OneToOneField(Anuncio, on_delete=models.CASCADE, related_name="calificacion")
    comprador = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calificaciones_hechas"
    )
    vendedor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calificaciones_recibidas"
    )
    estrellas = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comentario = models.CharField(max_length=500, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
        verbose_name = "Calificación"
        verbose_name_plural = "Calificaciones"
        constraints = [
            models.CheckConstraint(condition=Q(estrellas__gte=1, estrellas__lte=5), name="calificacion_estrellas_1_a_5"),
            models.CheckConstraint(condition=~Q(comprador=F("vendedor")), name="calificacion_no_a_si_mismo"),
        ]

    def __str__(self):
        return f"{self.estrellas}★ a {self.vendedor} por {self.anuncio.titulo}"
