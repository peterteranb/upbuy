import mimetypes
import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, OuterRef, Q, Subquery
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from anuncios.models import Anuncio

from .forms import MensajeForm, tipo_de_archivo
from .models import Conversacion, Mensaje


# ---- UP-36 · HU-23 Mis conversaciones ----
@login_required
def lista(request):
    """Conversaciones en las que participo, la del último mensaje primero."""
    usuario = request.user
    ultimo = Mensaje.objects.filter(conversacion=OuterRef("pk")).order_by("-enviado_en", "-id")
    conversaciones = list(
        Conversacion.objects.filter(Q(comprador=usuario) | Q(vendedor=usuario))
        .select_related("anuncio", "comprador", "vendedor")
        .prefetch_related("anuncio__fotos")
        .annotate(
            no_leidos=Count("mensajes", filter=Q(mensajes__leido=False) & ~Q(mensajes__autor=usuario)),
            ultimo_texto=Subquery(ultimo.values("texto")[:1]),
            ultimo_archivo=Subquery(ultimo.values("archivo")[:1]),
            ultimo_autor=Subquery(ultimo.values("autor")[:1]),
            ultimo_en=Subquery(ultimo.values("enviado_en")[:1]),
        )
        .order_by(F("ultimo_en").desc(nulls_last=True), "-actualizado_en")
    )
    for conversacion in conversaciones:
        conversacion.otro = conversacion.otro_participante(usuario)
        conversacion.foto = next(iter(conversacion.anuncio.fotos.all()), None)
    return render(request, "chat/lista.html", {"conversaciones": conversaciones})


# ---- UP-35 · HU-22 Chat con el vendedor ----

def _conversacion_del_usuario(request, pk):
    """La conversación solo existe para sus dos participantes; para cualquier otro, 404."""
    conversacion = get_object_or_404(
        Conversacion.objects.select_related("anuncio", "comprador", "vendedor"), pk=pk
    )
    if not conversacion.participa(request.user):
        raise Http404
    return conversacion


def mensaje_a_dict(mensaje, usuario):
    """Forma JSON de un mensaje, con su archivo adjunto si tiene (UP-37)."""
    datos = {
        "id": mensaje.id,
        "texto": mensaje.texto,
        "mio": mensaje.autor_id == usuario.pk,
        "hora": timezone.localtime(mensaje.enviado_en).strftime("%d/%m %H:%M"),
        "archivo": "",
        "tipo": "",
    }
    if mensaje.archivo:
        datos["archivo"] = reverse("chat:archivo", args=[mensaje.pk])
        datos["tipo"] = tipo_de_archivo(mensaje.archivo.name)
    return datos


def _marcar_leidos(conversacion, usuario):
    """Al abrir o consultar el chat, los mensajes de la otra persona quedan leídos (lo usa UP-36)."""
    conversacion.mensajes.filter(leido=False).exclude(autor=usuario).update(leido=True)


@login_required
@require_POST
def iniciar(request, pk):
    """«Contactar al vendedor»: abre la conversación de este anuncio, o la que ya existía."""
    anuncio = get_object_or_404(Anuncio, pk=pk, estado=Anuncio.Estado.ACTIVO)
    if anuncio.vendedor_id == request.user.pk:
        messages.error(request, "No puedes abrir un chat con tu propio anuncio.")
        return redirect("catalogo:detalle", pk=anuncio.pk)
    conversacion, _ = Conversacion.objects.get_or_create(
        anuncio=anuncio,
        comprador=request.user,
        defaults={"vendedor": anuncio.vendedor},
    )
    return redirect("chat:conversacion", pk=conversacion.pk)


@login_required
def conversacion(request, pk):
    conversacion = _conversacion_del_usuario(request, pk)
    form = MensajeForm(request.POST or None, request.FILES or None)
    es_fetch = request.headers.get("x-requested-with") == "fetch"

    if request.method == "POST":
        if form.is_valid():
            mensaje = Mensaje.objects.create(
                conversacion=conversacion,
                autor=request.user,
                texto=form.cleaned_data["texto"],
                archivo=form.cleaned_data["archivo"] or "",
            )
            conversacion.save(update_fields=["actualizado_en"])
            if es_fetch:
                return JsonResponse({"mensaje": mensaje_a_dict(mensaje, request.user)}, status=201)
            return redirect("chat:conversacion", pk=conversacion.pk)
        if es_fetch:
            return JsonResponse({"error": form.primer_error()}, status=400)

    # UP-57: se toma el primer no leido ANTES de marcarlos como leidos.
    no_leidos = conversacion.mensajes.filter(leido=False).exclude(autor=request.user)
    primer_no_leido = no_leidos.order_by("id").values_list("id", flat=True).first()
    cantidad_no_leidos = no_leidos.count()
    _marcar_leidos(conversacion, request.user)
    mensajes_chat = list(conversacion.mensajes.select_related("autor"))
    for mensaje in mensajes_chat:
        mensaje.tipo_adjunto = tipo_de_archivo(mensaje.archivo.name) if mensaje.archivo else ""
    return render(request, "chat/conversacion.html", {
        "conversacion": conversacion,
        "anuncio": conversacion.anuncio,
        "otro": conversacion.otro_participante(request.user),
        "mensajes_chat": mensajes_chat,
        "primer_no_leido": primer_no_leido,
        "cantidad_no_leidos": cantidad_no_leidos,
        "form": form,
    })


@login_required
def mensajes(request, pk):
    """Mensajes en JSON. El chat la consulta cada 3 segundos con ?despues=<id del último>."""
    conversacion = _conversacion_del_usuario(request, pk)
    nuevos = conversacion.mensajes.all()
    despues = request.GET.get("despues", "")
    if despues.isdigit():
        nuevos = nuevos.filter(id__gt=int(despues))
    _marcar_leidos(conversacion, request.user)
    return JsonResponse({"mensajes": [mensaje_a_dict(m, request.user) for m in nuevos]})


# ---- UP-37 · HU-24 Fotos y videos en el chat ----
@login_required
def archivo(request, pk):
    """Entrega el archivo de un mensaje solo a los dos participantes (criterio 5).

    No se usa la URL de media/ directa, porque cualquiera que la tuviera podría abrirla.
    """
    mensaje = get_object_or_404(Mensaje.objects.select_related("conversacion"), pk=pk)
    if not mensaje.archivo or not mensaje.conversacion.participa(request.user):
        raise Http404
    respuesta = _responder_archivo(request, mensaje.archivo)
    respuesta["Cache-Control"] = "private, max-age=3600"
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta


def _responder_archivo(request, campo):
    """Envía el archivo completo o solo el pedazo que pide el navegador (cabecera Range).

    Safari (iPhone) solo reproduce un video si el servidor acepta pedidos por partes.
    """
    tamano = campo.size
    tipo = mimetypes.guess_type(campo.name)[0] or "application/octet-stream"
    rango = re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("Range", "").strip())

    if not rango or not any(rango.groups()):
        respuesta = FileResponse(campo.open("rb"), content_type=tipo)
        respuesta["Accept-Ranges"] = "bytes"
        return respuesta

    desde, hasta = rango.groups()
    if desde:
        inicio = int(desde)
        fin = min(int(hasta), tamano - 1) if hasta else tamano - 1
    else:  # "bytes=-500": los últimos 500 bytes
        inicio = max(tamano - int(hasta), 0)
        fin = tamano - 1
    if inicio > fin or inicio >= tamano:
        respuesta = HttpResponse(status=416)
        respuesta["Content-Range"] = f"bytes */{tamano}"
        return respuesta

    with campo.open("rb") as archivo:
        archivo.seek(inicio)
        datos = archivo.read(fin - inicio + 1)
    respuesta = HttpResponse(datos, status=206, content_type=tipo)
    respuesta["Content-Range"] = f"bytes {inicio}-{fin}/{tamano}"
    respuesta["Accept-Ranges"] = "bytes"
    return respuesta
