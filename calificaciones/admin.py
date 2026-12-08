from django.contrib import admin

from .models import Calificacion


@admin.register(Calificacion)
class CalificacionAdmin(admin.ModelAdmin):
    list_display = ("anuncio", "vendedor", "comprador", "estrellas", "creado_en")
    list_filter = ("estrellas",)
