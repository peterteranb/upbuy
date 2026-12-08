from django.conf import settings
from django.db import models
from django.db.models import F, Q

from anuncios.models import Anuncio


class Conversacion(models.Model):
    """Chat entre un comprador y el vendedor de un anuncio. Hay una sola por anuncio y comprador."""

    anuncio = models.ForeignKey(Anuncio, on_delete=models.CASCADE, related_name="conversaciones")
    comprador = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversaciones_como_comprador"
    )
    vendedor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversaciones_como_vendedor"
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    # Se actualiza con cada mensaje nuevo: sirve para ordenar «Mis conversaciones» (UP-36).
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-actualizado_en"]
        verbose_name = "Conversación"
        verbose_name_plural = "Conversaciones"
        constraints = [
            models.UniqueConstraint(fields=["anuncio", "comprador"], name="conversacion_unica_por_comprador"),
            models.CheckConstraint(condition=~Q(comprador=F("vendedor")), name="conversacion_sin_autochat"),
        ]

    def __str__(self):
        return f"{self.anuncio.titulo} · {self.comprador} ↔ {self.vendedor}"

    def participa(self, usuario):
        return usuario.pk in (self.comprador_id, self.vendedor_id)

    def otro_participante(self, usuario):
        return self.vendedor if usuario.pk == self.comprador_id else self.comprador


class Mensaje(models.Model):
    """Mensaje de una conversación. Lleva texto, un archivo (foto o video, UP-37) o ambos."""

    conversacion = models.ForeignKey(Conversacion, on_delete=models.CASCADE, related_name="mensajes")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mensajes")
    texto = models.TextField(blank=True)
    archivo = models.FileField(upload_to="chat/%Y/%m/", blank=True)
    leido = models.BooleanField(default=False)
    enviado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["enviado_en", "id"]
        verbose_name = "Mensaje"
        verbose_name_plural = "Mensajes"
        constraints = [
            models.CheckConstraint(condition=~Q(texto="") | ~Q(archivo=""), name="mensaje_no_vacio"),
        ]

    def __str__(self):
        return f"Mensaje de {self.autor} en {self.conversacion_id}"
