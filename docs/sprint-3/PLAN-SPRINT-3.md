# UPBuy · Sprint 3

**Fechas:** lunes 7 dic → **jueves 17 dic** (Review y Retro). Entrega final: viernes 18 dic.
**Objetivo:** comprador y vendedor chatean con fotos y videos, cierran la venta y se califican.
**Roles:** PO Raúl · SM Uriel · Developers: Uriel, Santiago y Gonzalo. Raúl revisa los PR y prueba los criterios (cargó el Sprint 2).
**Estimación:** 1 punto = 1 hora.

![Gantt del Sprint 3](gantt-sprint-3.png)

## Sprint Backlog (25 h)

| Jira | Historia | h | Responsable | Rama | Depende de |
|---|---|---|---|---|---|
| UP-49 | Fundación del Sprint 3 (bloqueante) | — | Uriel | `UP-49-fundacion-s3` | — |
| UP-35 | HU-22 Chat con el vendedor (Must) | 8 | Uriel | `UP-35-chat` | UP-49 |
| UP-36 | HU-23 Mis conversaciones (Must) | 3 | Santiago | `UP-36-conversaciones` | UP-49 |
| UP-37 | HU-24 Fotos y videos en el chat (Should) | 5 | Santiago | `UP-37-adjuntos-chat` | UP-35 en main |
| UP-21 | HU-08 Marcar como vendido (Should) | 2 | Gonzalo | `UP-21-vendido` | UP-49 |
| UP-38 | HU-25 Calificar al vendedor (Should) | 5 | Gonzalo | `UP-38-calificar` | UP-21 en main |
| UP-39 | HU-26 Ver las reseñas del vendedor (Should) | 2 | Gonzalo | `UP-39-resenas` | UP-38 en main |

## Calendario

| Cuándo | Qué |
|---|---|
| **Lun 7** | Sprint 2 cerrado y Sprint 3 iniciado en Jira (hecho). PR de UP-49 abierto. |
| **Mar 8, 21:00** | Fundación (UP-49) en main. **Nadie crea su rama antes de esto.** |
| Mié 9 – Jue 10 | Uriel: chat · Santiago: Mis conversaciones · Gonzalo: vendido. |
| **Jue 10, 21:00** | PR de UP-36 y UP-21. |
| **Vie 11, 21:00** | PR de UP-35 (chat). |
| Sáb 12 – Lun 14 | Santiago: fotos y videos (desde el lunes, con el chat en main) · Gonzalo: calificar. |
| **Lun 14, 21:00** | PR de UP-38. |
| **Mar 15, 21:00** | PR de UP-37 y UP-39. Raúl: `cargar_demo` con chats y calificaciones. |
| **Mié 16** | Todo en main, prueba completa en 360 px. Etiqueta `sprint-3`. |
| **Jue 17** | Review, Retro y cierre del sprint en Jira. |

**Camino crítico:** UP-49 → UP-21 → UP-38 → UP-39 y UP-49 → UP-35 → UP-37. **Holgura:** el miércoles 16.
**Si algo se atrasa**, se recorta primero UP-37 (fotos y videos, Should). El chat de texto (Must) no se recorta.

## Qué deja la fundación (UP-49)

- **App `chat`:** `Conversacion` (anuncio, comprador, vendedor, `actualizado_en`; una por anuncio y comprador; nadie chatea consigo mismo) y `Mensaje` (conversación, autor, texto, archivo, `leido`, `enviado_en`; no puede estar vacío). Métodos `participa(usuario)` y `otro_participante(usuario)`.
- **App `calificaciones`:** `Calificacion` (anuncio único, comprador, vendedor, estrellas de 1 a 5, comentario de hasta 500 caracteres).
- **Anuncio:** `comprador` (opcional, `related_name="compras"`) y `vendido_en`.
- **Rutas del contrato con vistas provisionales:**

| Nombre | URL | Dueño |
|---|---|---|
| `chat:lista` | `/chat/` | Santiago (UP-36) |
| `chat:iniciar` | `/chat/anuncio/<pk>/` (POST) | Uriel (UP-35) |
| `chat:conversacion` | `/chat/<pk>/` | Uriel (UP-35) |
| `chat:mensajes` | `/chat/<pk>/mensajes/` (JSON) | Uriel (UP-35) |
| `anuncios:marcar_vendido` | `/anuncios/<pk>/vendido/` | Gonzalo (UP-21) |
| `calificaciones:calificar` | `/calificaciones/anuncio/<pk>/` | Gonzalo (UP-38) |

- **Plantillas compartidas** (cada dueño solo edita la suya):
  - `chat/_boton_contactar.html` → en el detalle (UP-35)
  - `calificaciones/_resumen_vendedor.html` → en el detalle (UP-39)
  - `anuncios/_boton_vendido.html` → en Mis anuncios (UP-21)
- **Menú:** enlace «Mis conversaciones».

## Decisiones técnicas

- **Chat sin recargar:** la página de la conversación pide `chat:mensajes` cada 3 segundos con `fetch` y agrega los nuevos (parámetro `despues=<id del último mensaje>`). Sin Channels ni WebSockets.
- **Archivos del chat (UP-37):** no se muestran con la URL de `media/` directa, porque cualquiera podría abrirla. Se sirven con una vista que antes comprueba que el usuario participa en la conversación.
- **Marcar vendido (UP-21):** el comprador se elige entre `anuncio.conversaciones` (quienes escribieron). Se guarda `estado=vendido`, `comprador` y `vendido_en`.
- **Calificar (UP-38):** el enlace aparece al comprador de un anuncio vendido que todavía no tiene calificación.
- **Reseñas (UP-39):** el promedio sale de `vendedor.calificaciones_recibidas` con `Avg("estrellas")`, redondeado a un decimal.

## Definición de Terminado (igual que en el Sprint 2)

1. Cumple todos los criterios de aceptación de Jira.
2. Está en main por un PR revisado por otro integrante.
3. Tiene pruebas (una o más por criterio) y pasa toda la suite.
4. Se ve bien en 360 px, sin scroll horizontal.
5. Está en Done en Jira.
