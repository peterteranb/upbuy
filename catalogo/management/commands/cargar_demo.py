"""Carga datos de demostración: 3 usuarios verificados, 12 anuncios publicados (11 activos y 1 vendido)
y 3 en revisión, con fotos, más un moderador (moderador@upb.edu, is_staff, que en el admin solo puede
ver y atender denuncias).

Sprint 3 (UP-58), para mostrar el ciclo completo sin preparar nada a mano:
- una conversación de Diego con Ana sobre la Calculadora Casio, con 3 mensajes (la Casio sigue activa,
  para venderla y calificarla en vivo durante la demo);
- una venta: la Polera de Ana vendida a Valeria, con una calificación de 4 estrellas y comentario.

Uso:
    python manage.py cargar_demo           # crea lo que falte (se puede correr varias veces)
    python manage.py cargar_demo --borrar  # elimina solo los datos de demo
"""
import textwrap
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, ImageDraw, ImageFont

from anuncios.models import Anuncio, Categoria, FotoAnuncio
from calificaciones.models import Calificacion
from chat.models import Conversacion, Mensaje

Usuario = get_user_model()
P = Anuncio.PuntoEntrega
E = Anuncio.EstadoProducto

CLAVE_DEMO = "Demo12345"

USUARIOS = [
    {"email": "demo1@upb.edu", "first_name": "Ana", "last_name": "Quiroga",
     "carrera": "Ingeniería de Sistemas", "codigo_upb": "100001"},
    {"email": "demo2@upb.edu", "first_name": "Diego", "last_name": "Rojas",
     "carrera": "Administración de Empresas", "codigo_upb": "100002"},
    {"email": "demo3@upb.edu", "first_name": "Valeria", "last_name": "Mendoza",
     "carrera": "Ingeniería Industrial", "codigo_upb": "100003"},
]

# (vendedor, categoría, título, precio Bs, estado_producto, punto_entrega, horario, descripción, n.º fotos)
ANUNCIOS = [
    ("demo1@upb.edu", "Tecnología", "Calculadora Casio fx-991LA CW", "280", E.COMO_NUEVO, P.BIBLIOTECA,
     "Lunes a viernes, 12:00 a 14:00",
     "La usé un semestre para Cálculo II. Funciona perfecto, con tapa y manual.", 3),
    ("demo2@upb.edu", "Libros", "Cálculo de una variable – Stewart, 8.ª ed.", "150", E.USADO, P.BIBLIOTECA,
     "", "Tiene algunas notas con lápiz en los primeros capítulos. Sin hojas rotas.", 2),
    ("demo3@upb.edu", "Comida", "Salteñas de pollo por encargo (docena)", "84", E.NUEVO, P.ENTRADA,
     "Martes y jueves, 10:00 a 11:00",
     "Hechas en casa el mismo día. Haz tu pedido con un día de anticipación.", 1),
    ("demo1@upb.edu", "Ropa", "Polera oficial UPB talla M", "90", E.COMO_NUEVO, P.CAMPUS,
     "", "Polera azul con el logo bordado. Me quedó grande, la usé dos veces.", 2),
    ("demo2@upb.edu", "Postres", "Brownies caseros (caja de 6)", "30", E.NUEVO, P.CAMPUS,
     "Lunes a viernes, 15:00 a 17:00", "Con nueces y chispas de chocolate.", 1),
    ("demo3@upb.edu", "Libros", "Física Universitaria Sears-Zemansky Vol. 1", "180", E.USADO, P.A_CONVENIR,
     "", "Edición 14. Buen estado general, tapa un poco gastada.", 2),
    # Regla del negocio: no se permite vender tareas, trabajos ni tutorías.
    ("demo1@upb.edu", "Servicios", "Impresión y anillado de documentos", "15", E.NUEVO, P.BIBLIOTECA,
     "Lunes a viernes, 9:00 a 18:00",
     "Impresión a color y blanco y negro, anillado y empastado. Precio por anillado.", 1),
    ("demo2@upb.edu", "Tecnología", "Mouse inalámbrico Logitech M170", "75", E.USADO, P.ENTRADA,
     "", "Incluye el receptor USB. Pilas nuevas.", 2),
    ("demo3@upb.edu", "Entradas", "Entrada para la Noche de Talentos UPB", "50", E.NUEVO, P.CAMPUS,
     "", "Una entrada general. No puedo ir por un viaje.", 1),
    ("demo1@upb.edu", "Postres", "Torta de chocolate entera (12 porciones)", "120", E.NUEVO, P.A_CONVENIR,
     "Viernes, 16:00 a 18:00", "Por encargo, ideal para cumpleaños. Avisa con dos días.", 3),
    ("demo2@upb.edu", "Ropa", "Bata de laboratorio talla S", "70", E.COMO_NUEVO, P.CAMPUS,
     "", "Bata blanca manga larga, usada en un semestre de Química.", 1),
    ("demo3@upb.edu", "Otros", "Kit de dibujo técnico (escuadras y compás)", "60", E.USADO, P.ENTRADA,
     "Lunes a miércoles, 12:30 a 13:30", "Escuadras de 30 cm, compás metálico y transportador.", 2),
]

# Sprint 2: anuncios que esperan moderación, para la demo de UP-29 (mismo formato que ANUNCIOS).
ANUNCIOS_EN_REVISION = [
    ("demo1@upb.edu", "Tecnología", "Audífonos Bluetooth JBL Tune 510", "220", E.COMO_NUEVO, P.ENTRADA,
     "", "Batería de 40 horas. Incluyen el cable de carga.", 1),
    ("demo2@upb.edu", "Comida", "Empanadas de queso (media docena)", "36", E.NUEVO, P.CAMPUS,
     "Miércoles, 10:00 a 11:00", "Horneadas el mismo día. Pedido hasta el martes.", 1),
    ("demo3@upb.edu", "Libros", "Química General – Chang, 12.ª ed.", "160", E.USADO, P.BIBLIOTECA,
     "", "Con algunas páginas subrayadas. Sin hojas sueltas.", 1),
]

# UP-58: conversación de Diego (comprador) con Ana (vendedora) sobre un anuncio que sigue activo.
CONVERSACION = {
    "anuncio": "Calculadora Casio fx-991LA CW",
    "vendedor": "demo1@upb.edu",
    "comprador": "demo2@upb.edu",
    # (autor, texto, minutos atrás, leído)
    "mensajes": [
        ("demo2@upb.edu", "Hola Ana, ¿la calculadora sigue disponible? ¿Viene con la tapa?", 95, True),
        ("demo1@upb.edu", "Hola Diego, sí, sigue disponible y viene con la tapa y el manual.", 80, True),
        ("demo2@upb.edu", "¡Genial! ¿Nos vemos mañana a las 12:30 en la biblioteca?", 70, False),
    ],
}

# UP-58: venta ya cerrada y calificada.
VENTA = {
    "anuncio": "Polera oficial UPB talla M",
    "vendedor": "demo1@upb.edu",
    "comprador": "demo3@upb.edu",
    "dias_atras": 2,
    "estrellas": 4,
    "comentario": "Ana fue muy amable y puntual. La polera estaba tal como en las fotos.",
}

MODERADOR = {"email": "moderador@upb.edu", "first_name": "Moderador", "last_name": "UPBuy"}

# UP-50: grises oscuros con un toque azulado, para que las fotos combinen con el tema oscuro.
COLORES = [
    (30, 36, 51),   # #1E2433
    (35, 42, 56),   # #232A38
    (42, 49, 64),   # #2A3140
    (27, 31, 42),   # #1B1F2A
]
COLOR_TITULO = (238, 242, 248)  # #EEF2F8, texto del tema
COLOR_PIE = (244, 214, 176)     # #F4D6B0, arena


def _fuente(tamano):
    """Fuente del sistema con tildes; la de Pillow por defecto no las tiene."""
    for nombre in ("arial.ttf", "DejaVuSans.ttf", "Arial.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(nombre, tamano)
        except OSError:
            continue
    return ImageFont.load_default(size=tamano)


def _imagen(titulo, color, numero):
    """JPEG de 800x600 de color sólido con el título escrito."""
    img = Image.new("RGB", (800, 600), color)
    dibujo = ImageDraw.Draw(img)
    fuente = _fuente(44)
    fuente_chica = _fuente(22)
    texto = "\n".join(textwrap.wrap(titulo, width=24))
    dibujo.multiline_text((400, 280), texto, font=fuente, fill=COLOR_TITULO, anchor="mm",
                          align="center", spacing=12)
    dibujo.text((400, 540), f"UPBuy · foto {numero}", font=fuente_chica,
                fill=COLOR_PIE, anchor="mm")
    salida = BytesIO()
    img.save(salida, format="JPEG", quality=85)
    return ContentFile(salida.getvalue())


class Command(BaseCommand):
    help = "Crea usuarios y anuncios de demostración (idempotente). Con --borrar los elimina."

    def add_arguments(self, parser):
        parser.add_argument("--borrar", action="store_true",
                            help="Elimina solo los usuarios de demo, sus anuncios y fotos.")

    def handle(self, *args, **opciones):
        if opciones["borrar"]:
            self.borrar()
        else:
            self.cargar()

    def borrar(self):
        correos = [u["email"] for u in USUARIOS] + [MODERADOR["email"]]
        fotos = FotoAnuncio.objects.filter(anuncio__vendedor__email__in=correos)
        n_fotos = 0
        for foto in fotos:
            foto.imagen.delete(save=False)  # borra el archivo, no solo la fila
            n_fotos += 1
        n_anuncios = Anuncio.objects.filter(vendedor__email__in=correos).count()
        n_conversaciones = Conversacion.objects.filter(vendedor__email__in=correos).count()
        n_calificaciones = Calificacion.objects.filter(vendedor__email__in=correos).count()
        # CASCADE: anuncios, fotos, conversaciones con sus mensajes y calificaciones.
        Usuario.objects.filter(email__in=correos).delete()
        self.stdout.write(self.style.SUCCESS(
            f"Datos de demo eliminados: {n_anuncios} anuncios, {n_fotos} fotos, "
            f"{n_conversaciones} conversaciones y {n_calificaciones} calificaciones."
        ))

    @transaction.atomic
    def cargar(self):
        categorias = {c.nombre: c for c in Categoria.objects.all()}
        faltan = {a[1] for a in ANUNCIOS + ANUNCIOS_EN_REVISION} - categorias.keys()
        if faltan:
            raise CommandError(f"Faltan categorías (¿corriste migrate?): {', '.join(sorted(faltan))}")

        usuarios = {}
        for datos in USUARIOS:
            usuario, _ = Usuario.objects.update_or_create(
                email=datos["email"],
                # UP-58: estudiantes verificados (UP-53), para que puedan publicar en la demo.
                defaults={**datos, "email_verificado": True, "is_active": True,
                          "verificacion": Usuario.Verificacion.APROBADA},
            )
            if not usuario.check_password(CLAVE_DEMO):
                usuario.set_password(CLAVE_DEMO)
                usuario.save(update_fields=["password"])
            usuarios[datos["email"]] = usuario

        moderador, _ = Usuario.objects.update_or_create(
            email=MODERADOR["email"],
            defaults={**MODERADOR, "email_verificado": True, "is_active": True, "is_staff": True},
        )
        if not moderador.check_password(CLAVE_DEMO):
            moderador.set_password(CLAVE_DEMO)
            moderador.save(update_fields=["password"])
        # UP-33: en el admin solo puede ver y atender denuncias.
        moderador.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="denuncias", codename__in=["view_denuncia", "change_denuncia"],
        ))

        lista = [(a, Anuncio.Estado.ACTIVO) for a in ANUNCIOS]
        lista += [(a, Anuncio.Estado.EN_REVISION) for a in ANUNCIOS_EN_REVISION]

        creados = 0
        ahora = timezone.now()
        for i, ((correo, cat, titulo, precio, estado_p, punto, horario, desc, n_fotos), estado) in enumerate(lista):
            anuncio, creado = Anuncio.objects.get_or_create(
                vendedor=usuarios[correo],
                titulo=titulo,
                defaults={
                    "categoria": categorias[cat],
                    "descripcion": desc,
                    "precio": Decimal(precio),
                    "estado_producto": estado_p,
                    "punto_entrega": punto,
                    "horario_entrega": horario,
                    "estado": estado,
                },
            )
            if creado:
                creados += 1
                # Fechas escalonadas en los últimos días para que el orden del catálogo sea realista.
                Anuncio.objects.filter(pk=anuncio.pk).update(creado_en=ahora - timedelta(hours=6 * (i + 1)))
            if not anuncio.fotos.exists():
                color = COLORES[i % len(COLORES)]
                for orden in range(n_fotos):
                    foto = FotoAnuncio(anuncio=anuncio, orden=orden)
                    foto.imagen.save(f"demo-{slugify(titulo)}-{orden + 1}.jpg",
                                     _imagen(titulo, color, orden + 1), save=False)
                    foto.save()

        self.cargar_conversacion(usuarios, ahora)
        self.cargar_venta(usuarios, ahora)

        self.stdout.write(self.style.SUCCESS(
            f"Demo lista: {len(usuarios)} usuarios y el moderador {MODERADOR['email']} (clave {CLAVE_DEMO}), "
            f"{creados} anuncios nuevos, {len(lista) - creados} ya existían, "
            f"1 conversación con {len(CONVERSACION['mensajes'])} mensajes y 1 venta calificada."
        ))

    def cargar_conversacion(self, usuarios, ahora):
        """UP-58 · Diego le escribe a Ana por la Casio. El anuncio no se toca: sigue activo."""
        vendedor = usuarios[CONVERSACION["vendedor"]]
        anuncio = Anuncio.objects.get(vendedor=vendedor, titulo=CONVERSACION["anuncio"])
        conversacion, _ = Conversacion.objects.get_or_create(
            anuncio=anuncio,
            comprador=usuarios[CONVERSACION["comprador"]],
            defaults={"vendedor": vendedor},
        )
        if conversacion.mensajes.exists():
            return  # ya se cargó antes: no se duplican los mensajes
        for autor, texto, minutos, leido in CONVERSACION["mensajes"]:
            mensaje = Mensaje.objects.create(
                conversacion=conversacion, autor=usuarios[autor], texto=texto, leido=leido,
            )
            # enviado_en es auto_now_add: se ajusta después para que la charla tenga horas realistas.
            Mensaje.objects.filter(pk=mensaje.pk).update(enviado_en=ahora - timedelta(minutes=minutos))
        ultimo = ahora - timedelta(minutes=CONVERSACION["mensajes"][-1][2])
        Conversacion.objects.filter(pk=conversacion.pk).update(actualizado_en=ultimo)

    def cargar_venta(self, usuarios, ahora):
        """UP-58 · La Polera de Ana, vendida a Valeria y calificada con 4 estrellas."""
        vendedor = usuarios[VENTA["vendedor"]]
        comprador = usuarios[VENTA["comprador"]]
        anuncio = Anuncio.objects.get(vendedor=vendedor, titulo=VENTA["anuncio"])
        vendido_en = anuncio.vendido_en or ahora - timedelta(days=VENTA["dias_atras"])
        Anuncio.objects.filter(pk=anuncio.pk).update(
            estado=Anuncio.Estado.VENDIDO, comprador=comprador, vendido_en=vendido_en,
        )
        calificacion, creada = Calificacion.objects.get_or_create(
            anuncio=anuncio,
            defaults={
                "comprador": comprador,
                "vendedor": vendedor,
                "estrellas": VENTA["estrellas"],
                "comentario": VENTA["comentario"],
            },
        )
        if creada:
            Calificacion.objects.filter(pk=calificacion.pk).update(creado_en=vendido_en + timedelta(hours=3))