"""UP-50 · Fase 3 del rediseño: pulido por página, hecho en static/css/tema.css."""
import re

from django.conf import settings
from django.test import SimpleTestCase


def bloque(css, selector):
    """Devuelve el cuerpo de la primera regla cuyo selector termina en `selector {`."""
    coincidencia = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    return coincidencia.group(1) if coincidencia else ""


class PulidoTemaTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.css = (settings.BASE_DIR / "static" / "css" / "tema.css").read_text(encoding="utf-8")

    def test_etiqueta_activo_tiene_clase_propia_en_celeste(self):
        regla = bloque(self.css, ".upb-etiqueta-activo")
        self.assertIn("background-color: var(--upb-celeste)", regla)
        self.assertIn("color: var(--upb-noche)", regla)

    def test_aprobar_y_confirmar_vendido_son_el_boton_principal(self):
        regla = bloque(self.css, ".btn-success")
        self.assertIn("--bs-btn-bg: var(--upb-naranja)", regla)
        self.assertIn("--bs-btn-color: var(--upb-noche)", regla)

    def test_estrellas_de_calificar_son_neumorficas_y_la_elegida_queda_hundida(self):
        self.assertIn(".btn-outline-warning,\n.btn-light,", self.css)
        self.assertIn(".btn-check:checked + .btn-outline-warning {", self.css)
        self.assertIn("outline: 2px solid var(--upb-celeste)", bloque(self.css, ".btn-check:focus-visible + .btn"))

    def test_precio_del_detalle_en_arena(self):
        self.assertIn("color: var(--upb-arena)", bloque(self.css, "p.display-6.fw-bold"))

    def test_estrellas_de_resenas_en_arena(self):
        self.assertIn("color: var(--upb-arena) !important", bloque(self.css, ".text-warning"))

    def test_flechas_del_carrusel_visibles_en_modo_oscuro(self):
        regla = bloque(self.css, ".carousel-control-next-icon")
        self.assertIn("filter: none", regla)
        self.assertIn("background-color: rgba(11, 19, 43, .65)", regla)

    def test_conversacion_sin_leer_marcada_en_celeste(self):
        self.assertIn("var(--upb-celeste)", bloque(self.css, ".list-group-item-action.fw-semibold"))

    def test_reducir_movimiento_sigue_al_final(self):
        """El bloque de «reducir movimiento» queda después del pulido, para que gane siempre."""
        self.assertLess(self.css.index("15. Pulido por pagina"), self.css.index("13. Reducir movimiento"))
