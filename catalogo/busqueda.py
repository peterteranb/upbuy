"""Búsqueda por palabra clave del catálogo (UP-26).

SQLite solo ignora mayúsculas en letras sin tilde: «CÁLCULO» no encuentra «cálculo».
Por eso se compara todo en mayúsculas: en SQLite con una función de Python
(que sí entiende tildes y eñes) y en PostgreSQL con su UPPER normal.
"""
from django.db.models import Func, Q, TextField

LARGO_MAXIMO = 100
FUNCION_SQLITE = "UPB_MAYUSCULAS"


def _mayusculas(texto):
    return texto.upper() if texto is not None else None


def registrar_mayusculas(sender, connection, **kwargs):
    """Se conecta a `connection_created`: registra la función en cada conexión SQLite."""
    if connection.vendor == "sqlite":
        connection.connection.create_function(FUNCION_SQLITE, 1, _mayusculas, deterministic=True)


class Mayusculas(Func):
    function = "UPPER"
    output_field = TextField()

    def as_sqlite(self, compiler, connection, **extra_context):
        return super().as_sql(compiler, connection, function=FUNCION_SQLITE, **extra_context)


def limpiar_consulta(texto):
    """Quita los espacios de los bordes y recorta a LARGO_MAXIMO caracteres."""
    return (texto or "").strip()[:LARGO_MAXIMO]


def buscar(anuncios, consulta):
    """Cada palabra debe estar en el título o en la descripción, sin importar mayúsculas."""
    palabras = consulta.upper().split()
    if not palabras:
        return anuncios
    anuncios = anuncios.annotate(
        _titulo_mayus=Mayusculas("titulo"),
        _descripcion_mayus=Mayusculas("descripcion"),
    )
    for palabra in palabras:
        anuncios = anuncios.filter(
            Q(_titulo_mayus__contains=palabra) | Q(_descripcion_mayus__contains=palabra)
        )
    return anuncios
