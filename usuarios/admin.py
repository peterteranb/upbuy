from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    model = Usuario
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "carrera", "email_verificado", "verificacion", "is_staff")
    list_filter = ("email_verificado", "verificacion", "is_staff", "is_active")
    search_fields = ("email", "first_name", "last_name", "carrera", "codigo_upb")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Datos personales", {"fields": ("first_name", "last_name", "carrera")}),
        ("Verificación de estudiante (UP-53)", {"fields": (
            "verificacion", "codigo_upb", "verificacion_motivo", "verificacion_enviada_en",
            "verificacion_revisada_por", "verificacion_revisada_en",
        )}),
        ("Permisos", {"fields": ("email_verificado", "is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Fechas", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),
    )
