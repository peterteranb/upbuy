/* Fondo animado de UPBuy (UP-50, fase 1). Guia: docs/frontend/GUIA-DISENO.md.
   Bolas de color difuminadas que flotan, rebotan en los bordes y chocan entre si;
   donde se cruzan, los colores se mezclan con "screen". Todo el difuminado sale de
   degradados radiales: sin filtros CSS ni SVG.
   Si este archivo falla o el JS esta desactivado, queda el fondo de manchas en CSS:
   la clase "upb-fondo-js" en <html> (que apaga esas manchas) se pone recien despues
   de dibujar el primer cuadro. */
(function () {
  "use strict";

  var FONDO = "#0B132B";
  var FPS = 30;
  var ESCALA = 0.5;          // el canvas trabaja a media resolucion: todo es difuso
  var NUCLEO = 0.5;          // radio de choque = la mitad del radio visible
  var VELOCIDAD = [10, 18];  // px de pantalla por segundo: lento
  var MOVIL = 768;

  // Opacidad en el centro de cada bola, elegida para que el texto pase AA donde se cruzan.
  var BOLAS = [
    { rgb: [91, 192, 222], alfa: 0.20, radio: 0.42 }, // celeste
    { rgb: [47, 109, 181], alfa: 0.26, radio: 0.46 }, // azul intermedio
    { rgb: [58, 80, 107], alfa: 0.45, radio: 0.50 },  // acero
    { rgb: [217, 119, 6], alfa: 0.10, radio: 0.34 },  // naranja tenue
    { rgb: [28, 37, 65], alfa: 0.60, radio: 0.48 },   // marino
    { rgb: [91, 192, 222], alfa: 0.16, radio: 0.30 }, // celeste chica
    { rgb: [47, 109, 181], alfa: 0.20, radio: 0.32 }  // azul chica
  ];

  var canvas = document.createElement("canvas");
  var ctx = canvas.getContext && canvas.getContext("2d");
  if (!ctx) {
    return; // sin canvas: queda el fondo CSS
  }

  var reducir = window.matchMedia("(prefers-reduced-motion: reduce)");
  var ancho = 0;
  var alto = 0;
  var bolas = [];
  var cuadro = null;
  var ultimo = 0;

  canvas.className = "upb-fondo";
  canvas.setAttribute("aria-hidden", "true");
  document.body.insertBefore(canvas, document.body.firstChild);

  function azar(min, max) {
    return min + Math.random() * (max - min);
  }

  // Cada bola se pinta una sola vez en su propio canvas; en cada cuadro solo se copia.
  function sprite(rgb, alfa, r) {
    var lado = Math.max(2, Math.ceil(r * 2));
    var s = document.createElement("canvas");
    s.width = s.height = lado;
    var c = s.getContext("2d");
    var color = rgb.join(",");
    var g = c.createRadialGradient(r, r, 0, r, r, r);
    g.addColorStop(0, "rgba(" + color + "," + alfa + ")");
    g.addColorStop(0.35, "rgba(" + color + "," + alfa * 0.75 + ")");
    g.addColorStop(0.7, "rgba(" + color + "," + alfa * 0.25 + ")");
    g.addColorStop(1, "rgba(" + color + ",0)");
    c.fillStyle = g;
    c.fillRect(0, 0, lado, lado);
    return s;
  }

  function crearBolas() {
    var cantidad = window.innerWidth < MOVIL ? 4 : BOLAS.length;
    var base = Math.max(ancho, alto);
    // En un celular angosto, el nucleo no puede ser mas ancho que la pantalla.
    var nucleoMax = Math.min(ancho, alto) * 0.25;
    var anteriores = bolas;
    bolas = BOLAS.slice(0, cantidad).map(function (def, i) {
      var r = def.radio * base;
      var previa = anteriores[i];
      var angulo = azar(0, Math.PI * 2);
      var v = azar(VELOCIDAD[0], VELOCIDAD[1]) * ESCALA;
      return {
        x: previa ? Math.min(previa.x, ancho) : azar(0, ancho),
        y: previa ? Math.min(previa.y, alto) : azar(0, alto),
        vx: previa ? previa.vx : Math.cos(angulo) * v,
        vy: previa ? previa.vy : Math.sin(angulo) * v,
        r: r,
        nucleo: Math.min(r * NUCLEO, nucleoMax),
        masa: r * r,
        imagen: sprite(def.rgb, def.alfa, r)
      };
    });
  }

  function ajustar() {
    ancho = Math.max(1, Math.round(window.innerWidth * ESCALA));
    alto = Math.max(1, Math.round(window.innerHeight * ESCALA));
    canvas.width = ancho;
    canvas.height = alto;
    crearBolas();
  }

  function mover(dt) {
    var i, j, a, b;
    for (i = 0; i < bolas.length; i++) {
      a = bolas[i];
      a.x += a.vx * dt;
      a.y += a.vy * dt;
      // Rebote en los bordes, con el nucleo (la parte difusa puede salirse).
      if (a.x < a.nucleo) { a.x = a.nucleo; a.vx = Math.abs(a.vx); }
      if (a.x > ancho - a.nucleo) { a.x = ancho - a.nucleo; a.vx = -Math.abs(a.vx); }
      if (a.y < a.nucleo) { a.y = a.nucleo; a.vy = Math.abs(a.vy); }
      if (a.y > alto - a.nucleo) { a.y = alto - a.nucleo; a.vy = -Math.abs(a.vy); }
    }
    // Choques elasticos entre bolas (masa segun el tamano).
    for (i = 0; i < bolas.length; i++) {
      for (j = i + 1; j < bolas.length; j++) {
        a = bolas[i];
        b = bolas[j];
        var dx = b.x - a.x;
        var dy = b.y - a.y;
        var minimo = a.nucleo + b.nucleo;
        var d2 = dx * dx + dy * dy;
        if (d2 >= minimo * minimo || d2 === 0) {
          continue;
        }
        var d = Math.sqrt(d2);
        var nx = dx / d;
        var ny = dy / d;
        // Separarlas para que no queden encimadas.
        var solape = (minimo - d) / 2;
        a.x -= nx * solape; a.y -= ny * solape;
        b.x += nx * solape; b.y += ny * solape;
        // Solo si se acercan, intercambian velocidad sobre la normal.
        var acercan = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny;
        if (acercan <= 0) {
          continue;
        }
        var impulso = (2 * acercan) / (a.masa + b.masa);
        a.vx -= impulso * b.masa * nx; a.vy -= impulso * b.masa * ny;
        b.vx += impulso * a.masa * nx; b.vy += impulso * a.masa * ny;
      }
    }
  }

  function dibujar() {
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = FONDO;
    ctx.fillRect(0, 0, ancho, alto);
    ctx.globalCompositeOperation = "screen";
    for (var i = 0; i < bolas.length; i++) {
      var b = bolas[i];
      ctx.drawImage(b.imagen, b.x - b.r, b.y - b.r);
    }
  }

  function paso(ahora) {
    cuadro = window.requestAnimationFrame(paso);
    if (ahora - ultimo < 1000 / FPS - 1) {
      return; // como maximo ~30 cuadros por segundo
    }
    // Tope de 0,1 s para que no "salten" al volver de una pausa larga.
    var dt = Math.min((ahora - ultimo) / 1000, 0.1);
    ultimo = ahora;
    mover(dt);
    dibujar();
  }

  function detener() {
    if (cuadro !== null) {
      window.cancelAnimationFrame(cuadro);
      cuadro = null;
    }
  }

  function iniciar() {
    detener();
    dibujar();
    if (reducir.matches || document.hidden) {
      return; // reducir movimiento: un solo cuadro y quieto
    }
    ultimo = performance.now();
    cuadro = window.requestAnimationFrame(paso);
  }

  var pendiente = false;
  window.addEventListener("resize", function () {
    if (pendiente) {
      return;
    }
    pendiente = true;
    window.requestAnimationFrame(function () {
      pendiente = false;
      ajustar();
      dibujar();
    });
  });

  document.addEventListener("visibilitychange", function () {
    if (document.hidden) {
      detener();
    } else {
      iniciar();
    }
  });

  if (reducir.addEventListener) {
    reducir.addEventListener("change", iniciar);
  } else if (reducir.addListener) {
    reducir.addListener(iniciar); // Safari viejo
  }

  ajustar();
  iniciar();
  document.documentElement.classList.add("upb-fondo-js");
})();

/* Parallax del hero del catalogo (UP-50, fase 2). Guia: docs/frontend/GUIA-DISENO.md.
   Cada capa decorativa (.upb-hero [data-upb-parallax]) se desplaza con translate3d segun su
   factor (0,1 a 0,3) mientras se hace scroll. Solo desde 992 px y sin "reducir movimiento":
   en el celular, o si cambia la preferencia, las capas vuelven a su lugar y quedan quietas. */
(function () {
  "use strict";

  var hero = document.querySelector(".upb-hero");
  if (!hero || !window.matchMedia) {
    return;
  }
  var capas = Array.prototype.slice.call(hero.querySelectorAll("[data-upb-parallax]"));
  if (!capas.length) {
    return;
  }

  var activo = window.matchMedia("(min-width: 992px) and (prefers-reduced-motion: no-preference)");
  var pendiente = false;
  var escuchando = false;

  function aplicar() {
    pendiente = false;
    var caja = hero.getBoundingClientRect();
    // Fuera de la pantalla no hace falta mover nada.
    if (caja.bottom < 0 || caja.top > window.innerHeight) {
      return;
    }
    var desplazado = -caja.top; // 0 con el hero arriba del todo; crece al bajar
    for (var i = 0; i < capas.length; i++) {
      var factor = parseFloat(capas[i].getAttribute("data-upb-parallax")) || 0;
      capas[i].style.transform = "translate3d(0," + (desplazado * factor).toFixed(1) + "px,0)";
    }
  }

  function alHacerScroll() {
    if (!pendiente) {
      pendiente = true;
      window.requestAnimationFrame(aplicar);
    }
  }

  function actualizar() {
    if (activo.matches && !escuchando) {
      window.addEventListener("scroll", alHacerScroll, { passive: true });
      escuchando = true;
      aplicar();
    } else if (!activo.matches && escuchando) {
      window.removeEventListener("scroll", alHacerScroll);
      escuchando = false;
      for (var i = 0; i < capas.length; i++) {
        capas[i].style.transform = ""; // quietas en su lugar
      }
    }
  }

  if (activo.addEventListener) {
    activo.addEventListener("change", actualizar);
  } else if (activo.addListener) {
    activo.addListener(actualizar); // Safari viejo
  }
  actualizar();
})();
