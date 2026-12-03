from django import forms

from .models import Denuncia


class DenunciaForm(forms.ModelForm):
    class Meta:
        model = Denuncia
        fields = ["tipo", "motivo", "detalle"]
        labels = {
            "tipo": "¿Qué denuncias?",
            "motivo": "Motivo",
            "detalle": "Detalle",
        }
        widgets = {
            "tipo": forms.RadioSelect(attrs={"class": "form-check-input"}),
            "motivo": forms.RadioSelect(attrs={"class": "form-check-input"}),
            "detalle": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
        }
        error_messages = {
            "motivo": {"required": "Elige un motivo."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Sin la opción vacía «---------»: solo las opciones de Jira.
        self.fields["tipo"].choices = Denuncia.Tipo.choices
        self.fields["tipo"].initial = Denuncia.Tipo.ANUNCIO
        self.fields["motivo"].choices = Denuncia.Motivo.choices

    def full_clean(self):
        super().full_clean()
        for nombre in self.errors:
            if nombre in self.fields:
                self.fields[nombre].widget.attrs["class"] += " is-invalid"
