from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from moderacion.views import solo_staff  # mismo permiso que la moderación de anuncios

from .forms import PerfilForm, RegistroForm, RevisionVerificacionForm, VerificacionForm
from .tokens import token_verificacion

Usuario = get_user_model()


def _enviar_correo_verificacion(request, usuario):
    uidb64 = urlsafe_base64_encode(force_bytes(usuario.pk))
    token = token_verificacion.make_token(usuario)
    enlace = request.build_absolute_uri(
        reverse("usuarios:verificar", kwargs={"uidb64": uidb64, "token": token})
    )
    cuerpo = render_to_string(
        "usuarios/correo_verificacion.txt", {"usuario": usuario, "enlace": enlace}
    )
    send_mail("Verifica tu cuenta de UPBuy", cuerpo, None, [usuario.email])


def registro(request):
    if request.user.is_authenticated:
        return redirect("catalogo:lista")

    if request.method == "POST":
        form = RegistroForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            _enviar_correo_verificacion(request, usuario)
            return redirect("usuarios:registro_enviado")
    else:
        form = RegistroForm()
    return render(request, "usuarios/registro.html", {"form": form})


def registro_enviado(request):
    return render(request, "usuarios/registro_enviado.html")


def verificar(request, uidb64, token):
    try:
        pk = force_str(urlsafe_base64_decode(uidb64))
        usuario = Usuario.objects.get(pk=pk)
    except (TypeError, ValueError, OverflowError, Usuario.DoesNotExist):
        usuario = None

    if usuario is not None and token_verificacion.check_token(usuario, token):
        if not usuario.email_verificado:
            usuario.email_verificado = True
            usuario.save(update_fields=["email_verificado"])
        messages.success(request, "Tu correo fue verificado. Ya puedes iniciar sesión.")
        return redirect("usuarios:login")

    return render(request, "usuarios/verificacion_invalida.html", status=400)


@login_required
def perfil(request):
    if request.method == "POST":
        form = PerfilForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Tu perfil fue actualizado.")
            return redirect("usuarios:perfil")
    else:
        form = PerfilForm(instance=request.user)
    return _render_perfil(request, form, VerificacionForm(instance=request.user))


def _render_perfil(request, form, verificacion_form):
    return render(request, "usuarios/perfil.html", {"form": form, "verificacion_form": verificacion_form})


# ---- UP-53 · HU-33 Verificar que quien vende es estudiante ----
@login_required
@require_POST
def enviar_verificacion(request):
    """Criterio 1: el estudiante envía su código y su carnet; la cuenta queda pendiente."""
    usuario = request.user
    if usuario.verificacion in (Usuario.Verificacion.PENDIENTE, Usuario.Verificacion.APROBADA):
        messages.info(request, "Tu verificación ya fue enviada.")
        return redirect("usuarios:perfil")
    form = VerificacionForm(request.POST, request.FILES, instance=usuario)
    if form.is_valid():
        form.save()
        messages.success(request, "Enviamos tus datos. El moderador revisará tu verificación.")
        return redirect("usuarios:perfil")
    return _render_perfil(request, PerfilForm(instance=usuario), form)


@login_required
def carnet(request, pk):
    """Criterio 5: la foto del carnet solo la ven su dueño y el moderador (staff)."""
    usuario = get_object_or_404(Usuario, pk=pk)
    if not usuario.carnet or not (request.user.pk == usuario.pk or request.user.is_staff):
        raise Http404
    respuesta = FileResponse(usuario.carnet.open("rb"))
    respuesta["Cache-Control"] = "private, no-store"
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta


@solo_staff
def verificaciones(request):
    """Criterio 2: cola de verificaciones pendientes, la más antigua primero."""
    pendientes = Usuario.objects.filter(
        verificacion=Usuario.Verificacion.PENDIENTE
    ).order_by("verificacion_enviada_en", "pk")
    return render(request, "usuarios/verificaciones.html", {"pendientes": pendientes})


@solo_staff
def revisar_verificacion(request, pk):
    """Criterio 2: el moderador aprueba o rechaza con un motivo."""
    usuario = get_object_or_404(Usuario, pk=pk, verificacion=Usuario.Verificacion.PENDIENTE)
    form = RevisionVerificacionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        aprobar = form.cleaned_data["decision"] == "aprobar"
        usuario.verificacion = Usuario.Verificacion.APROBADA if aprobar else Usuario.Verificacion.RECHAZADA
        usuario.verificacion_motivo = "" if aprobar else form.cleaned_data["motivo"].strip()
        usuario.verificacion_revisada_por = request.user
        usuario.verificacion_revisada_en = timezone.now()
        usuario.save(update_fields=[
            "verificacion", "verificacion_motivo", "verificacion_revisada_por", "verificacion_revisada_en",
        ])
        nombre = usuario.get_full_name() or usuario.email
        if aprobar:
            messages.success(request, f"{nombre} quedó verificado como estudiante.")
        else:
            messages.success(request, f"Se rechazó la verificación de {nombre}.")
        return redirect("usuarios:verificaciones")
    return render(request, "usuarios/revisar_verificacion.html", {"revisado": usuario, "form": form})