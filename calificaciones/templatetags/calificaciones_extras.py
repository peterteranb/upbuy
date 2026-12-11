from django import template
from django.db.models import Avg

register = template.Library()


@register.simple_tag
def promedio_estrellas(vendedor):
    promedio = vendedor.calificaciones_recibidas.aggregate(Avg("estrellas"))["estrellas__avg"]
    return round(promedio, 1) if promedio is not None else None