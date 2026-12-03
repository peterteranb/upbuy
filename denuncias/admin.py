from django.contrib import admin, messages
from django.utils import timezone

from .models import Denuncia


@admin.register(Denuncia)
class DenunciaAdmin(admin.ModelAdmin):
    """UP-33 · El administrador ve las denuncias y las marca como atendidas."""

    list_display = (
        "creado_en", "titulo_anuncio", "tipo", "motivo", "denunciante", "vendedor", "atendida",
    )
    list_filter = ("atendida", "motivo", "tipo")
    search_fields = ("titulo_anuncio", "detalle", "denunciante__email", "vendedor__email")
    actions = ["marcar_como_atendida"]

    # Lo que escribió el denunciante no se modifica: solo se marca como atendida.
    readonly_fields = (
        "creado_en", "denunciante", "tipo", "motivo", "detalle",
        "anuncio", "titulo_anuncio", "vendedor", "atendida_por", "atendida_en",
    )
    fields = readonly_fields[:-2] + ("atendida", "atendida_por", "atendida_en")

    def has_add_permission(self, request):
        return False  # Las denuncias solo se crean desde el sitio.

    @admin.action(description="Marcar como atendida", permissions=["change"])
    def marcar_como_atendida(self, request, queryset):
        total = queryset.filter(atendida=False).update(
            atendida=True, atendida_por=request.user, atendida_en=timezone.now()
        )
        self.message_user(request, f"Denuncias marcadas como atendidas: {total}.", messages.SUCCESS)

    def save_model(self, request, obj, form, change):
        if "atendida" in form.changed_data:
            obj.atendida_por = request.user if obj.atendida else None
            obj.atendida_en = timezone.now() if obj.atendida else None
        super().save_model(request, obj, form, change)
