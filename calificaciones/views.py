from django.contrib.auth.decorators import login_required
from django.shortcuts import render


# ---- Provisional (UP-49). Gonzalo la reemplaza en UP-38 ----
@login_required
def calificar(request, pk):
    return render(request, "pendiente.html", {
        "titulo": f"Calificar la compra del anuncio #{pk}", "responsable": "Gonzalo", "jira": "UP-38",
    })
