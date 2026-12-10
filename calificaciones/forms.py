from django import forms

from .models import Calificacion


class CalificacionForm(forms.ModelForm):
    estrellas = forms.TypedChoiceField(
        label="¿Cuántas estrellas le das?",
        choices=[(n, f"{n} ★") for n in range(1, 6)],
        coerce=int,
        widget=forms.RadioSelect(attrs={"class": "btn-check"}),
        error_messages={
            "required": "Elige de 1 a 5 estrellas.",
            "invalid_choice": "Elige de 1 a 5 estrellas.",
        },
    )

    class Meta:
        model = Calificacion
        fields = ["estrellas", "comentario"]
        labels = {"comentario": "Comentario"}
        widgets = {
            "comentario": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
        }
        error_messages = {
            "comentario": {"max_length": "El comentario puede tener hasta 500 caracteres."},
        }

    def full_clean(self):
        super().full_clean()
        for nombre in self.errors:
            if nombre in self.fields:
                self.fields[nombre].widget.attrs["class"] += " is-invalid"