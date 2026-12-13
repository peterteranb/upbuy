from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth import get_user_model
from anuncios.models import Anuncio

from .forms import CalificacionForm
from .models import Calificacion

# ---- UP-38 · HU-25 Calificar al vendedor ----
@login_required
def calificar(request, pk):
    anuncio = get_object_or_404(
        Anuncio.objects.select_related("vendedor").exclude(vendedor=request.user),
        pk=pk,
        estado=Anuncio.Estado.VENDIDO,
        comprador=request.user,
    )

    calificacion = Calificacion.objects.filter(anuncio=anuncio).first()
    if calificacion:
        return render(request, "calificaciones/calificar.html", {
            "anuncio": anuncio,
            "calificacion": calificacion,
        })

    form = CalificacionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        calificacion = form.save(commit=False)
        calificacion.anuncio = anuncio
        calificacion.comprador = request.user
        calificacion.vendedor = anuncio.vendedor
        calificacion.save()
        messages.success(request, "¡Gracias! Tu calificación fue enviada.")
        return redirect("calificaciones:calificar", pk=anuncio.pk)

    return render(request, "calificaciones/calificar.html", {
        "anuncio": anuncio,
        "form": form,
    })


# ---- UP-39 · HU-26 Ver las reseñas del vendedor ----
def perfil_vendedor(request, pk):
    vendedor = get_object_or_404(get_user_model(), pk=pk, is_active=True)
    return render(request, "calificaciones/vendedor.html", {
        "vendedor": vendedor,
        "resenas": vendedor.calificaciones_recibidas.select_related("anuncio").order_by("-creado_en", "-id"),
    })
