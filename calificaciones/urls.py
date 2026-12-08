from django.urls import path

from . import views

app_name = "calificaciones"

urlpatterns = [
    path("anuncio/<int:pk>/", views.calificar, name="calificar"),
]
