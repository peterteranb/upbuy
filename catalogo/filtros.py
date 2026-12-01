"""Filtros del catálogo (UP-27): precio mínimo y máximo, estado del producto y punto de entrega.

La categoría y la búsqueda (UP-26) se leen en la vista; aquí se combinan con los demás filtros
para armar las etiquetas «×», la paginación y los enlaces que deben conservarlos.
"""
from django import forms
from django.template.defaultfilters import floatformat
from django.utils.http import urlencode

from anuncios.models import Anuncio

PRECIO_INVALIDO = "Escribe un precio válido."
RANGO_INVALIDO = "El precio mínimo no puede ser mayor que el máximo."

# Orden de los parámetros en las direcciones y en las etiquetas.
ORDEN = ["categoria", "q", "precio_min", "precio_max", "estado", "punto"]
DEL_PANEL = ["precio_min", "precio_max", "estado", "punto"]


def _campo_precio(etiqueta):
    return forms.DecimalField(
        label=etiqueta,
        required=False,
        min_value=0,
        max_digits=10,
        decimal_places=2,
        error_messages={
            clave: PRECIO_INVALIDO
            for clave in ("invalid", "min_value", "max_digits", "max_decimal_places", "max_whole_digits")
        },
        widget=forms.NumberInput(attrs={"min": "0", "step": "0.01", "inputmode": "decimal"}),
    )


class FiltrosForm(forms.Form):
    precio_min = _campo_precio("Precio mínimo")
    precio_max = _campo_precio("Precio máximo")
    estado = forms.ChoiceField(
        label="Estado del producto",
        required=False,
        choices=[("", "Cualquiera")] + Anuncio.EstadoProducto.choices,
    )
    punto = forms.ChoiceField(
        label="Punto de entrega",
        required=False,
        choices=[("", "Cualquiera")] + Anuncio.PuntoEntrega.choices,
    )

    def __init__(self, data=None, *args, **kwargs):
        if data is not None:
            # Un valor inventado en la dirección (p. ej. ?estado=xyz) se ignora en silencio.
            data = data.copy()
            for campo, validos in (("estado", Anuncio.EstadoProducto.values),
                                   ("punto", Anuncio.PuntoEntrega.values)):
                if data.get(campo) not in validos:
                    data.pop(campo, None)
        super().__init__(data, *args, **kwargs)
        for campo in self.fields.values():
            clase = "form-select" if isinstance(campo.widget, forms.Select) else "form-control"
            campo.widget.attrs["class"] = clase

    def clean(self):
        datos = super().clean()
        minimo, maximo = datos.get("precio_min"), datos.get("precio_max")
        if minimo is not None and maximo is not None and minimo > maximo:
            # El rango no se aplica: se quitan los dos precios.
            datos.pop("precio_min")
            datos.pop("precio_max")
            raise forms.ValidationError(RANGO_INVALIDO, code="rango")
        return datos

    def full_clean(self):
        super().full_clean()
        invalidos = set(self.errors)
        if self.non_field_errors():
            invalidos |= {"precio_min", "precio_max"}
        for nombre in invalidos & set(self.fields):
            self.fields[nombre].widget.attrs["class"] += " is-invalid"

    def aplicados(self):
        """Solo los filtros válidos que se aplican: {campo: valor}.

        Aunque haya errores, Django deja en cleaned_data los campos que sí son válidos.
        """
        self.is_valid()
        datos = getattr(self, "cleaned_data", {})
        return {campo: datos[campo] for campo in DEL_PANEL if datos.get(campo) not in (None, "")}


def aplicar(anuncios, aplicados):
    if "precio_min" in aplicados:
        anuncios = anuncios.filter(precio__gte=aplicados["precio_min"])
    if "precio_max" in aplicados:
        anuncios = anuncios.filter(precio__lte=aplicados["precio_max"])
    if "estado" in aplicados:
        anuncios = anuncios.filter(estado_producto=aplicados["estado"])
    if "punto" in aplicados:
        anuncios = anuncios.filter(punto_entrega=aplicados["punto"])
    return anuncios


def _texto_etiqueta(campo, valor, categoria=None):
    if campo == "categoria":
        return categoria.nombre
    if campo == "q":
        return f'"{valor}"'
    if campo == "precio_min":
        return f"Desde Bs {floatformat(valor, -2)}"
    if campo == "precio_max":
        return f"Hasta Bs {floatformat(valor, -2)}"
    if campo == "estado":
        return Anuncio.EstadoProducto(valor).label
    return Anuncio.PuntoEntrega(valor).label


def url_sin(parametros, *quitar):
    """La dirección del catálogo (solo la parte «?…») sin los parámetros indicados."""
    resto = {k: v for k, v in parametros.items() if k not in quitar}
    return f"?{urlencode(resto)}" if resto else ""


def estado_de_filtros(categoria, q, aplicados):
    """Todo lo que la plantilla necesita para mostrar y conservar los filtros activos."""
    valores = {"categoria": categoria.slug if categoria else None, "q": q or None}
    valores.update({campo: str(valor) for campo, valor in aplicados.items()})
    parametros = {campo: valores[campo] for campo in ORDEN if valores.get(campo)}

    etiquetas = [
        {"texto": _texto_etiqueta(campo, aplicados.get(campo, valor), categoria),
         "quitar": url_sin(parametros, campo)}
        for campo, valor in parametros.items()
    ]
    return {
        "parametros": urlencode(parametros),
        "etiquetas": etiquetas,
        "filtros_panel": sum(1 for campo in DEL_PANEL if campo in parametros),
        # Lo que deben conservar los botones de categoría y el buscador.
        "parametros_sin_categoria": urlencode({k: v for k, v in parametros.items() if k != "categoria"}),
        "ocultos_busqueda": [(k, v) for k, v in parametros.items() if k != "q"],
        "url_sin_busqueda": url_sin(parametros, "q"),
    }
