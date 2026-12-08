from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render


# ---- Provisionales (UP-49). Se reemplazan en UP-35 (Uriel) y UP-36 (Santiago) ----
@login_required
def lista(request):
    return render(request, "pendiente.html", {
        "titulo": "Mis conversaciones", "responsable": "Santiago", "jira": "UP-36",
    })


@login_required
def iniciar(request, pk):
    return render(request, "pendiente.html", {
        "titulo": f"Contactar al vendedor del anuncio #{pk}", "responsable": "Uriel", "jira": "UP-35",
    })


@login_required
def conversacion(request, pk):
    return render(request, "pendiente.html", {
        "titulo": f"Conversación #{pk}", "responsable": "Uriel", "jira": "UP-35",
    })


@login_required
def mensajes(request, pk):
    """Devuelve los mensajes en JSON; el chat la consulta cada 3 segundos (UP-35)."""
    return JsonResponse({"mensajes": []})
