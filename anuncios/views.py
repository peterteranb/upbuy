from django.contrib import messages
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
import os

from .forms import AnuncioForm, VendidoForm
from .models import Anuncio, FotoAnuncio


@login_required
def publicar(request):
    if not request.user.email_verificado:
        messages.warning(request, "Verifica tu correo para poder publicar.")
        return redirect("catalogo:lista")
    # UP-53: solo los estudiantes verificados pueden vender.
    if not request.user.es_estudiante_verificado:
        return render(request, "usuarios/verificacion_requerida.html", status=403)

    if request.method == "POST":
        form = AnuncioForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                anuncio = form.save(commit=False)
                anuncio.vendedor = request.user
                anuncio.estado = Anuncio.Estado.EN_REVISION
                anuncio.save()
                for orden, foto in enumerate(form.cleaned_data["fotos"]):
                    FotoAnuncio.objects.create(anuncio=anuncio, imagen=foto, orden=orden)
            messages.success(request, "Tu anuncio fue enviado a revisión.")
            return redirect("anuncios:mis_anuncios")
    else:
        form = AnuncioForm()

    return render(request, "anuncios/publicar.html", {"form": form})



@login_required
def mis_anuncios(request):
    anuncios = (
        Anuncio.objects
        .filter(vendedor=request.user)
        .select_related("categoria")
        .prefetch_related("fotos")
        .order_by("-creado_en")
    )

    return render(
        request,
        "anuncios/mis_anuncios.html",
        {
            "anuncios": anuncios,
        }
    )



def _archivos_de(fotos):
    """Guarda dónde están los archivos para borrarlos después de borrar las filas."""
    return [(foto.imagen.storage, foto.imagen.name) for foto in fotos]


def _borrar_archivos(archivos):
    for storage, nombre in archivos:
        storage.delete(nombre)


# ---- UP-20 · Editar o eliminar mis anuncios ----
@login_required
def editar(request, pk):
    # Solo el dueño: para cualquier otro usuario, 404.
    anuncio = get_object_or_404(Anuncio, pk=pk, vendedor=request.user)
    if anuncio.estado == Anuncio.Estado.VENDIDO:
        messages.warning(request, "Un anuncio vendido no se puede editar.")
        return redirect("anuncios:mis_anuncios")

    if request.method == "POST":
        form = AnuncioForm(request.POST, request.FILES, instance=anuncio, fotos_obligatorias=False)
        if form.is_valid():
            fotos_nuevas = form.cleaned_data["fotos"]
            with transaction.atomic():
                anuncio = form.save(commit=False)
                # Vuelve a revisión como si nadie lo hubiera revisado.
                anuncio.estado = Anuncio.Estado.EN_REVISION
                anuncio.motivo_rechazo = ""
                anuncio.revisado_por = None
                anuncio.revisado_en = None
                anuncio.save()
                if fotos_nuevas:
                    # Las fotos nuevas reemplazan a las anteriores.
                    archivos_viejos = _archivos_de(anuncio.fotos.all())
                    anuncio.fotos.all().delete()
                    for orden, foto in enumerate(fotos_nuevas):
                        FotoAnuncio.objects.create(anuncio=anuncio, imagen=foto, orden=orden)
                    # Los archivos se borran solo si la base de datos confirmó los cambios.
                    transaction.on_commit(lambda: _borrar_archivos(archivos_viejos))
            messages.success(request, "Cambios guardados. Tu anuncio volvió a revisión.")
            return redirect("anuncios:mis_anuncios")
    else:
        form = AnuncioForm(instance=anuncio, fotos_obligatorias=False)

    return render(request, "anuncios/publicar.html", {
        "form": form,
        "editando": True,
        "fotos_actuales": anuncio.fotos.all(),
    })


@login_required
def eliminar(request, pk):
    anuncio = get_object_or_404(Anuncio, pk=pk, vendedor=request.user)

    # Abrir el enlace (GET) solo muestra la confirmación; borra únicamente el POST.
    if request.method == "POST":
        archivos = _archivos_de(anuncio.fotos.all())
        with transaction.atomic():
            anuncio.delete()
            transaction.on_commit(lambda: _borrar_archivos(archivos))
        messages.success(request, "Anuncio eliminado.")
        return redirect("anuncios:mis_anuncios")

    return render(request, "anuncios/eliminar.html", {"anuncio": anuncio})

# ---- UP-21 · Marcar un anuncio como vendido ----
@login_required
def marcar_vendido(request, pk):
    anuncio = get_object_or_404(Anuncio, pk=pk, vendedor=request.user)
    if anuncio.estado != Anuncio.Estado.ACTIVO:
        messages.warning(request, "Solo puedes marcar como vendido un anuncio activo.")
        return redirect("anuncios:mis_anuncios")

    if request.method == "POST":
        form = VendidoForm(request.POST, anuncio=anuncio)
        if form.is_valid():
            anuncio.estado = Anuncio.Estado.VENDIDO
            anuncio.comprador = form.cleaned_data["comprador"]
            anuncio.vendido_en = timezone.now()
            anuncio.save()
            if anuncio.comprador:
                messages.success(request, "Anuncio marcado como vendido.")
            else:
                messages.success(
                    request,
                    "Anuncio marcado como vendido. Nadie podrá calificar esta venta porque no elegiste comprador.",
                )
            return redirect("anuncios:mis_anuncios")
    else:
        form = VendidoForm(anuncio=anuncio)

    return render(request, "anuncios/marcar_vendido.html", {
        "anuncio": anuncio,
        "form": form,
        "hay_compradores": form.fields["comprador"].queryset.exists(),
    })




# ---- UP-55 · HU-35 Volver a publicar un anuncio vendido ----
@login_required
@require_POST
def volver_a_publicar(request, pk):
    original = get_object_or_404(
        Anuncio, pk=pk, vendedor=request.user, estado=Anuncio.Estado.VENDIDO
    )
    if not request.user.es_estudiante_verificado:
        return render(request, "usuarios/verificacion_requerida.html", status=403)

    with transaction.atomic():
        copia = Anuncio.objects.create(
            vendedor=request.user,
            categoria=original.categoria,
            titulo=original.titulo,
            descripcion=original.descripcion,
            estado_producto=original.estado_producto,
            precio=original.precio,
            punto_entrega=original.punto_entrega,
            horario_entrega=original.horario_entrega,
            estado=Anuncio.Estado.EN_REVISION,
        )
        for foto in original.fotos.all():
            with foto.imagen.open("rb") as archivo:
                nueva = FotoAnuncio(anuncio=copia, orden=foto.orden)
                nueva.imagen.save(os.path.basename(foto.imagen.name), ContentFile(archivo.read()))

    messages.success(request, f"Publicamos una copia de «{original.titulo}». Está en revisión.")
    return redirect("anuncios:mis_anuncios")