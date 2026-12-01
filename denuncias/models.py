from django.conf import settings
from django.db import models


class Denuncia(models.Model):
    """UP-33 · Denuncia de un anuncio o de su vendedor, hecha desde el detalle."""

    class Tipo(models.TextChoices):
        ANUNCIO = "anuncio", "Este anuncio"
        VENDEDOR = "vendedor", "Al vendedor"

    class Motivo(models.TextChoices):
        PROHIBIDO = "prohibido", "Producto o servicio prohibido (tareas, trabajos, tutorías)"
        ESTAFA = "estafa", "Posible estafa"
        INAPROPIADO = "inapropiado", "Contenido inapropiado"
        PRECIO = "precio", "Precio engañoso"
        OTRO = "otro", "Otro"

    denunciante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="denuncias_hechas",
    )
    # Si el vendedor borra el anuncio, la denuncia se conserva (queda sin enlace).
    anuncio = models.ForeignKey(
        "anuncios.Anuncio",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="denuncias",
    )
    # Copias tomadas al denunciar, para no perder la evidencia.
    vendedor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="denuncias_recibidas",
    )
    titulo_anuncio = models.CharField("título del anuncio", max_length=150)

    tipo = models.CharField("qué denuncio", max_length=20, choices=Tipo.choices)
    motivo = models.CharField(max_length=20, choices=Motivo.choices)
    detalle = models.TextField(blank=True, max_length=500)

    atendida = models.BooleanField(default=False)
    atendida_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="denuncias_atendidas",
    )
    atendida_en = models.DateTimeField("atendida en", null=True, blank=True)

    creado_en = models.DateTimeField("fecha", auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
        verbose_name = "Denuncia"
        verbose_name_plural = "Denuncias"
        constraints = [
            # Una sola denuncia por persona y anuncio, sea del anuncio o del vendedor.
            models.UniqueConstraint(
                fields=["denunciante", "anuncio"], name="denuncia_una_por_anuncio"
            ),
        ]

    def __str__(self):
        return f"{self.get_motivo_display()} · {self.titulo_anuncio}"
