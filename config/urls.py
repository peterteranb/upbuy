"""URLs principales de UPBuy.

Los nombres de las rutas son un contrato del equipo (docs/sprint-1/PLAN-SPRINT-1.md, sección 5.1).
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("catalogo.urls")),
    path("cuenta/", include("usuarios.urls")),
    path("anuncios/", include("anuncios.urls")),
    path("moderacion/", include("moderacion.urls")),
    path("denuncias/", include("denuncias.urls")),
    path("chat/", include("chat.urls")),
    path("calificaciones/", include("calificaciones.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif settings.SERVIR_MEDIA:
    # UP-59 · En el servidor (DEBUG=False) solo se sirven las fotos públicas de anuncios y perfiles.
    # Los archivos del chat (media/chat/) quedan fuera: se entregan con chat:archivo, que
    # comprueba que quien los pide participa en la conversación.
    urlpatterns += [
        re_path(r"^media/(?P<path>(?:anuncios|perfiles)/.+)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]
