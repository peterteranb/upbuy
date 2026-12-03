from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from anuncios.models import Anuncio

from .forms import ModeracionForm


def solo_staff(vista):
    """Sin sesión: al inicio de sesión. Con sesión pero sin ser staff: 403."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura


@solo_staff
def cola(request):
    anuncios = (
        Anuncio.objects
        .filter(estado=Anuncio.Estado.EN_REVISION)
        .select_related("categoria", "vendedor")
        .prefetch_related("fotos")
        .order_by("creado_en", "pk")
    )
    return render(request, "moderacion/cola.html", {"anuncios": anuncios})


@solo_staff
def revisar(request, pk):
    # Un anuncio que ya no está en revisión responde 404.
    anuncio = get_object_or_404(
        Anuncio.objects.select_related("categoria", "vendedor"),
        pk=pk,
        estado=Anuncio.Estado.EN_REVISION,
    )

    if request.method == "POST":
        form = ModeracionForm(request.POST)
        if form.is_valid():
            anuncio.revisado_por = request.user
            anuncio.revisado_en = timezone.now()
            if form.cleaned_data["accion"] == "aprobar":
                anuncio.estado = Anuncio.Estado.ACTIVO
                anuncio.motivo_rechazo = ""
                messages.success(request, f"Aprobaste «{anuncio.titulo}». Ya está en el catálogo.")
            else:
                anuncio.estado = Anuncio.Estado.RECHAZADO
                anuncio.motivo_rechazo = form.cleaned_data["motivo"].strip()
                messages.info(request, f"Rechazaste «{anuncio.titulo}». El vendedor verá el motivo.")
            anuncio.save(update_fields=[
                "estado", "motivo_rechazo", "revisado_por", "revisado_en", "actualizado_en",
            ])
            return redirect("moderacion:cola")
    else:
        form = ModeracionForm()

    return render(request, "moderacion/revisar.html", {"anuncio": anuncio, "form": form})
