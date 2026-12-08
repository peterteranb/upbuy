from django import forms


class MensajeForm(forms.Form):
    """Mensaje de texto del chat (UP-35). Los adjuntos los agrega UP-37."""

    texto = forms.CharField(
        max_length=2000,
        strip=True,
        error_messages={"required": "Escribe un mensaje antes de enviarlo."},
        widget=forms.Textarea(attrs={
            "rows": 1,
            "class": "form-control",
            "placeholder": "Escribe un mensaje…",
            "aria-label": "Mensaje",
        }),
    )
