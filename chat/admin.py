from django.contrib import admin

from .models import Conversacion, Mensaje


class MensajeInline(admin.TabularInline):
    model = Mensaje
    extra = 0


@admin.register(Conversacion)
class ConversacionAdmin(admin.ModelAdmin):
    list_display = ("anuncio", "comprador", "vendedor", "actualizado_en")
    search_fields = ("anuncio__titulo", "comprador__email", "vendedor__email")
    inlines = [MensajeInline]
