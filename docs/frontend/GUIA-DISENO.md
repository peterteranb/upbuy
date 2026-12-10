# UPBuy · Guía de diseño (UP-50)

Tarea de Jira: **UP-50 · Rediseño visual con la paleta de UPBuy**, del Sprint 3. Responsable: Raúl.
Objetivo: que la app sea atractiva a la vista sin cansar. Tema oscuro, responsive y accesible.
**No cambia ningún texto, URL, nombre de campo, comportamiento ni regla de negocio.**

## 1. Colores (tokens)

| Token CSS | Valor | Uso |
| --- | --- | --- |
| `--upb-noche` | `#0B132B` | Fondo base de la página |
| `--upb-marino` | `#1C2541` | Superficies: navbar, tarjetas, campos y menús |
| `--upb-acero` | `#3A506B` | Bordes, separadores y fondo de botones secundarios. **Nunca para texto** |
| `--upb-celeste` | `#5BC0DE` | Acento: enlaces, foco, iconos activos y la etiqueta «Activo» |
| `--upb-arena` | `#F4D6B0` | Precios, títulos destacados y la etiqueta «En revisión» |
| `--upb-naranja` | `#D97706` | Botón principal (Publicar, Buscar, Enviar, Aprobar). **Siempre con texto `--upb-noche`** |
| `--upb-error` | `#F87171` | Errores de formulario y alertas de error |
| `--upb-exito` | `#4ADE80` | Mensajes de éxito |
| `--upb-texto` | `#EEF2F8` | Texto principal (confirmado por Raúl) |
| `--upb-texto-suave` | `#A9B8CC` | Texto secundario: fechas, ayudas, «Sin foto» (confirmado por Raúl) |

Contraste comprobado con la fórmula WCAG (mínimo AA = 4,5:1):
- Naranja con texto blanco: **3,8:1, no sirve**. Naranja con texto `#0B132B`: 4,9:1, sí.
- El naranja como texto sobre `#1C2541` da 4,0:1: no usarlo para texto chico.
- Sobre `#1C2541`, todos estos pasan:

| Color | Contraste |
| --- | --- |
| Celeste | 7,2:1 |
| Texto suave | 7,5:1 |
| Error | 5,5:1 |
| Éxito | 8,7:1 |

Tipografía: la de Bootstrap (fuente del sistema). **No agregar Google Fonts.**

## 2. Cómo aplicarlo con Bootstrap 5.3
- En `base.html`, `<html lang="es" data-bs-theme="dark">`: activa el modo oscuro nativo de Bootstrap.
- Archivo nuevo `static/css/tema.css`, cargado **después** de Bootstrap y de `upbuy.css`. Ahí:
  - se declaran los tokens;
  - se redefinen las variables de Bootstrap (`--bs-body-bg`, `--bs-body-color`, `--bs-primary`, `--bs-primary-rgb`, `--bs-link-color`, `--bs-border-color`, `--bs-danger`, `--bs-success`, `--bs-card-bg`, etc.).

  Así las clases que ya usan las plantillas (`btn-primary`, `card`, `badge`, `form-control`, `alert`) toman el tema **sin editar esas plantillas**.
- Sin frameworks nuevos ni build: CSS y un JS chico en `static/js/tema.js`, cargado con `defer` (fondo animado en la fase 1; el parallax se le suma en la fase 2).
- Iconos: Bootstrap Icons por CDN, solo si hace falta.

## 3. Elementos visuales

**Fondo animado con bolas de color (todas las páginas)**
- `<canvas>` fijo detrás de todo (`position: fixed; inset: 0; z-index: -1; pointer-events: none`), creado y animado por `static/js/tema.js`. No usar `background-attachment: fixed`, que se traba en el celular.
- 7 bolas grandes en escritorio y 4 con menos de 768 px: celeste, azul intermedio `#2F6DB5`, acero, naranja tenue, marino, y una celeste y una azul más chicas. Cada una es un degradado radial suave sobre `--upb-noche`, sin bordes duros.
- Se mueven lento (10 a 18 px por segundo), rebotan en los bordes y chocan entre sí (choque elástico; el radio de choque es la mitad del radio visible). Donde se cruzan, los colores se mezclan con `globalCompositeOperation = "screen"`.
- Opacidad en el centro de cada bola: celeste 20 %, azul 26 %, acero 45 %, marino 60 % y naranja 10 %. Están calculadas para que el texto pase AA aun donde se cruzan tres bolas. Si se suben, hay que volver a medir el contraste.
- **Sin filtros CSS ni SVG:** todo el difuminado sale de los degradados. Cada bola se pinta una vez en un canvas propio y en cada cuadro solo se copia; el canvas trabaja a media resolución.
- Rendimiento: como máximo 30 cuadros por segundo, en pausa cuando la pestaña no está visible (`visibilitychange`) y ajustado al redimensionar la ventana.
- Con «reducir movimiento» se dibuja un solo cuadro y no se anima.
- **Respaldo sin JS:** tres manchas en CSS (`html::before`, `html::after` y `body::before`), animadas solo con `transform` y `opacity`, en ciclos de 28 a 40 s (más lentas y sin la de acero en el celular). El JS pone la clase `upb-fondo-js` en `<html>` después de dibujar el primer cuadro, y esa clase apaga las manchas CSS.
- Grano encima de todo el fondo: ruido SVG en data URI (`body::after`) al 4 %.

**Tarjetas glassmorphism (`.card` y la tarjeta de anuncio)**
- `background: rgba(28, 37, 65, .35)`, `backdrop-filter: blur(20px) saturate(160%)` (más `-webkit-`), borde de 1 px en `rgba(91, 192, 222, .18)` y radio de 16 px.
- Borde superior más claro, `rgba(238, 242, 248, .30)`, como reflejo de luz, y un brillo interno sutil con `box-shadow` inset claro.
- **Tarjetas con formulario (`form.card` y `.card:has(form)`): fondo a .7**, para que el rojo de error pase AA con el fondo detrás. Primero se tiene que poder leer: si otra tarjeta queda difícil de leer, se le sube la opacidad a esa.
- Respaldo: `@supports not (backdrop-filter: blur(1px))` → fondo sólido `--upb-marino`.
- Al pasar el mouse sube 2–4 px y la sombra crece, **solo en lo que se puede abrir**: la tarjeta de anuncio del catálogo y las filas de la cola de moderación. Las tarjetas de formularios, perfil, chat y Mis anuncios quedan quietas. Solo en escritorio y sin «reducir movimiento».

**Botones neumorphism (secundarios)**
- Se aplica a `btn-outline-*`, `btn-light`, `btn-secondary`, los chips de categoría y el botón «Filtros».
- Fondo `--upb-marino` y radio de 12 px.
- Sombra: `6px 6px 12px rgba(5, 9, 20, .55), -4px -4px 10px rgba(58, 80, 107, .35)`.
- Presionado o activo (`:active`, `.active`, `aria-current="page"`): la misma sombra con `inset`, y el texto o borde en celeste.
- **El botón principal no es neumórfico:** naranja sólido, texto `--upb-noche` y una sombra normal suave.

**Hero del catálogo con parallax (solo `catalogo/lista.html`)**
- Va arriba del buscador, con 2 o 3 capas decorativas (manchas difusas celeste, acero y naranja) y el texto encima.
- **Los textos actuales del catálogo no cambian:** el `h1` «Anuncios recientes» sigue igual, porque las pruebas lo revisan. El hero puede sumar una bajada corta, que Raúl tiene que aprobar.
- Parallax con JS (`requestAnimationFrame`, `transform: translate3d`) y desplazamientos de 0,1 a 0,3 según la capa.
- **Solo en pantallas de 992 px o más y sin `prefers-reduced-motion`.** En el celular, las capas quedan quietas.

**Otros**
- Navbar: vidrio oscuro (`rgba(11, 19, 43, .7)` + blur), fija arriba, con el logo «UP**Buy**» y «Buy» en naranja.
- Foco visible en todo elemento interactivo: `outline: 2px solid var(--upb-celeste); outline-offset: 2px`.
- Etiquetas de estado de anuncio, con texto oscuro donde haga falta para el contraste. En la fase 1, `tema.css` recolorea de forma global `text-bg-warning`, `text-bg-danger` y `text-bg-secondary`; `text-bg-success` se mantiene verde (`--upb-exito`). «Activo» pasa a celeste en la fase 3, con una clase propia:

| Estado | Color |
| --- | --- |
| En revisión | arena |
| Activo | celeste, con una clase propia (fase 3) |
| Rechazado | error |
| Vendido | acero |

- Alertas (`partials/_mensajes.html`): fondo de vidrio con una barra a la izquierda del color del tipo.
- `@media (prefers-reduced-motion: reduce)`: sin transiciones, sin animaciones y sin parallax; el fondo animado queda quieto.

## 4. Fases (para no chocar con los PR del Sprint 3)
1. **Tema global:** `tema.css`, `tema.js` (fondo animado), `base.html`, `partials/_navbar.html`, `partials/_footer.html` y `partials/_mensajes.html`. Nada más.
2. **Catálogo:** el parallax en `static/js/tema.js`, `catalogo/lista.html` (hero) y `catalogo/_tarjeta_anuncio.html` (tarjeta glass).
3. **Pulido por página:** detalle, chat, Mis anuncios, calificaciones y moderación. **Recién cuando estén fusionados los PR de UP-21, UP-36, UP-37, UP-38 y UP-39.** Antes de tocar una plantilla, revisa con `git log` que nadie más la esté cambiando.

Una rama por fase, desde `main`: `UP-50-tema-global`, `UP-50-catalogo` y `UP-50-pulido`. Un PR por fase.

## 5. Cómo verificar cada fase
- `python manage.py check`, `makemigrations --check --dry-run` y `python manage.py test`: todo tiene que pasar igual que antes.
- Revisar a mano, con `cargar_demo`, a **360 px y en escritorio**, estas páginas:
  - catálogo, detalle, publicar, Mis anuncios, perfil;
  - login, registro, chat y moderación.
- Que no haya scroll horizontal y que todos los textos se lean.
- Activar «reducir movimiento» en el sistema y comprobar que no se mueve nada.
- Si una decisión de diseño no está en esta guía, **pregúntale a Raúl antes**.
