import os

from django import forms
from PIL import Image

# ---- UP-37 · HU-24 Fotos y videos en el chat ----
EXTENSIONES_FOTO = {".jpg", ".jpeg", ".png"}
EXTENSIONES_VIDEO = {".mp4"}
MAXIMO_FOTO = 5 * 1024 * 1024  # 5 MB
MAXIMO_VIDEO = 20 * 1024 * 1024  # 20 MB
ERROR_FORMATO = "Solo se aceptan fotos JPG o PNG y videos MP4."


def tipo_de_archivo(nombre):
    """Devuelve "foto", "video" o "" según la extensión del archivo."""
    extension = os.path.splitext(nombre or "")[1].lower()
    if extension in EXTENSIONES_FOTO:
        return "foto"
    if extension in EXTENSIONES_VIDEO:
        return "video"
    return ""


class MensajeForm(forms.Form):
    """Mensaje del chat (UP-35): texto, un archivo adjunto (UP-37) o ambos."""

    texto = forms.CharField(
        max_length=2000,
        required=False,
        strip=True,
        widget=forms.Textarea(attrs={
            "rows": 1,
            "class": "form-control",
            "placeholder": "Escribe un mensaje…",
            "aria-label": "Mensaje",
        }),
    )
    archivo = forms.FileField(
        required=False,
        widget=forms.FileInput(attrs={
            "accept": ".jpg,.jpeg,.png,.mp4,image/jpeg,image/png,video/mp4",
            "class": "d-none",
        }),
    )

    def clean_archivo(self):
        archivo = self.cleaned_data.get("archivo")
        if not archivo:
            return archivo

        tipo = tipo_de_archivo(archivo.name)
        if tipo == "foto":
            if archivo.size > MAXIMO_FOTO:
                raise forms.ValidationError("La foto pesa más de 5 MB. Elige una más liviana.")
            # La extensión no basta: se revisa que de verdad sea una imagen JPG o PNG.
            try:
                imagen = Image.open(archivo)
                formato = imagen.format
                imagen.verify()
            except Exception:
                raise forms.ValidationError(ERROR_FORMATO)
            finally:
                archivo.seek(0)
            if formato not in ("JPEG", "PNG"):
                raise forms.ValidationError(ERROR_FORMATO)
        elif tipo == "video":
            if archivo.size > MAXIMO_VIDEO:
                raise forms.ValidationError("El video pesa más de 20 MB. Elige uno más corto.")
            # Un MP4 tiene la marca "ftyp" en los bytes 4 a 8.
            cabecera = archivo.read(12)
            archivo.seek(0)
            if cabecera[4:8] != b"ftyp":
                raise forms.ValidationError(ERROR_FORMATO)
        else:
            raise forms.ValidationError(ERROR_FORMATO)
        return archivo

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("texto") and not cleaned.get("archivo") and not self.has_error("archivo"):
            self.add_error("texto", "Escribe un mensaje antes de enviarlo.")
        return cleaned

    def primer_error(self):
        """El primer error, para responder al chat que envía con fetch."""
        for errores in self.errors.values():
            return errores[0]
        return ""
