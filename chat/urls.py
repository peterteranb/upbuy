from django.urls import path

from . import views

app_name = "chat"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("anuncio/<int:pk>/", views.iniciar, name="iniciar"),
    path("<int:pk>/", views.conversacion, name="conversacion"),
    path("<int:pk>/mensajes/", views.mensajes, name="mensajes"),
    path("mensaje/<int:pk>/archivo/", views.archivo, name="archivo"),
]
