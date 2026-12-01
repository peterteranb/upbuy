from django import forms


class ModeracionForm(forms.Form):
    """Aprobar o rechazar un anuncio. Rechazar exige un motivo."""

    ACCIONES = [("aprobar", "Aprobar"), ("rechazar", "Rechazar")]

    accion = forms.ChoiceField(choices=ACCIONES)
    motivo = forms.CharField(
        label="Motivo del rechazo",
        required=False,
        max_length=500,
        widget=forms.Textarea(attrs={
            "rows": 3,
            "placeholder": "Ej.: la foto no muestra el producto real.",
        }),
        help_text="Obligatorio para rechazar. El vendedor lo verá en Mis anuncios.",
    )

    def clean(self):
        datos = super().clean()
        if datos.get("accion") == "rechazar" and not datos.get("motivo", "").strip():
            self.add_error("motivo", "Escribe el motivo del rechazo.")
        return datos
