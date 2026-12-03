"""Piezas visuales de la página de inicio: banda decorativa y guía «Cómo funciona».

st.html elimina los <svg> en línea, así que los dibujos van como <img> con data URI.
Colores: los mismos que la pista del registro (pista_frontend/index.html).
"""

import base64
from html import escape

from componentes.pista import MODALIDADES

# Degradados de las bolas (como en la pista).
_DEFS_BOLAS = """
    <radialGradient id="gB" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#fff"/><stop offset=".7" stop-color="#eee"/><stop offset="1" stop-color="#c4c4c4"/></radialGradient>
    <radialGradient id="gR" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#ff8080"/><stop offset=".55" stop-color="#d62828"/><stop offset="1" stop-color="#8a1212"/></radialGradient>
    <radialGradient id="gA" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#86b4ff"/><stop offset=".55" stop-color="#1f4fc4"/><stop offset="1" stop-color="#0d266b"/></radialGradient>
    <filter id="sb" x="-60%" y="-60%" width="220%" height="220%"><feDropShadow dx="1.5" dy="2.5" stdDeviation="2" flood-opacity=".45"/></filter>
    <radialGradient id="halo"><stop offset=".45" stop-color="#F5B700" stop-opacity=".9"/><stop offset="1" stop-color="#F5B700" stop-opacity="0"/></radialGradient>"""


def _img(svg: str, clase: str) -> str:
    datos = base64.b64encode(svg.strip().encode("utf-8")).decode("ascii")
    return f'<img class="{clase}" alt="" src="data:image/svg+xml;base64,{datos}">'


def _bola(color: str, x: float, y: float, r: float = 13, num: str = "") -> str:
    borde = ' stroke="#6d5b45" stroke-width="1.2"' if color == "B" else ""
    txt = (f'<text x="{x}" y="{y + r * 0.38}" font-size="{r * 1.05:.0f}" font-weight="800" fill="#fff" '
           f'text-anchor="middle" font-family="sans-serif">{num}</text>') if num else ""
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#g{color})"{borde} filter="url(#sb)"/>{txt}'


# ── Banda superior: la pista vista en horizontal, con una jugada ────────────
def banda() -> str:
    """Pista de boccia en horizontal (boxes a la izquierda) con un lanzamiento hacia la blanca."""
    tablas = "".join(f'<line x1="0" y1="{y}" x2="1400" y2="{y}" stroke="#8A6236" stroke-opacity=".14"/>'
                     for y in range(14, 220, 22))
    juntas = "".join(f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y + 22}" stroke="#8A6236" stroke-opacity=".16"/>'
                     for i, y in enumerate(range(14, 220, 22)) for x in (180 + (i * 137) % 260, 640 + (i * 211) % 300,
                                                                          1050 + (i * 97) % 250))
    boxes = []
    for i in range(6):                      # 6 boxes apilados a la izquierda (lanzan hacia la derecha)
        y = 14 + i * 32
        color = {2: "#C42B2B", 3: "#2350C0"}.get(i, "#8C6A44")
        boxes.append(f'<rect x="14" y="{y}" width="150" height="32" fill="{color}" fill-opacity=".85"/>'
                     f'<text x="34" y="{y + 22}" font-size="17" font-weight="800" fill="#fff" fill-opacity=".85" '
                     f'font-family="sans-serif">{i + 1}</text>')
    svg = f"""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 220" preserveAspectRatio="xMidYMid slice">
  <defs>{_DEFS_BOLAS}
    <linearGradient id="suelo" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#D7AE76"/><stop offset=".5" stop-color="#E3BE89"/><stop offset="1" stop-color="#CFA36A"/></linearGradient>
    <linearGradient id="sombra" x1="0" y1="0" x2="1" y2="0"><stop offset=".6" stop-color="#0F1E33" stop-opacity="0"/><stop offset="1" stop-color="#0F1E33" stop-opacity=".55"/></linearGradient>
  </defs>
  <rect width="1400" height="220" fill="#0A1119"/>
  <rect x="14" y="14" width="1372" height="192" fill="url(#suelo)"/>
  {tablas}{juntas}
  {"".join(boxes)}
  <g stroke="#fff" fill="none">
    <rect x="14" y="14" width="1372" height="192" stroke-width="4"/>
    <line x1="164" y1="14" x2="164" y2="206" stroke-width="6"/>
    <polyline points="420,14 300,110 420,206" stroke-width="4"/>
    <rect x="767" y="101" width="18" height="18" stroke-width="2"/>
    <path d="M770 110h12M776 104v12" stroke-width="2"/>
  </g>
  <path d="M90 110 Q 420 -10 742 96" fill="none" stroke="#F5B700" stroke-width="3.5" stroke-dasharray="9 8"/>
  <circle cx="815" cy="104" r="40" fill="url(#halo)" opacity=".55"/>
  {_bola("A", 540, 160, 14)}{_bola("R", 640, 62, 14)}
  {_bola("B", 815, 104, 11)}
  {_bola("R", 788, 120, 14)}{_bola("A", 846, 86, 14)}{_bola("R", 752, 98, 14)}{_bola("A", 860, 132, 14)}
  {_bola("R", 990, 58, 14)}{_bola("A", 1120, 150, 14)}
  <rect width="1400" height="220" fill="url(#sombra)"/>
</svg>"""
    return _img(svg, "bx-banda")


# ── Cómo funciona: crear un partido ─────────────────────────────────────────
def _mini_boxes(asignacion: dict[int, str]) -> str:
    celdas = "".join(f'<i class="{asignacion.get(n, "")}">{n}</i>' for n in range(1, 7))
    return f'<div class="bx-miniboxes">{celdas}</div>'


def guia_crear() -> str:
    """Los pasos de «Nuevo partido» dibujados como una mini interfaz."""
    pasos = [
        ("1", "Tipo y clase", '<div class="bx-chips"><b>Individual</b><span>Parejas</span><span>Equipos</span></div>'
                              '<div class="bx-chips"><span>BC1</span><b>BC2</b><span>BC3</span><span>BC4</span></div>'),
        ("2", "Nombre y equipos", '<div class="bx-mini-in">Final · Jornada 3</div>'
                                  '<div class="bx-vs"><em class="R">Equipo rojo</em><small>vs</small>'
                                  '<em class="A">Equipo azul</em></div>'),
        ("3", "Jugadores en su box", _mini_boxes(MODALIDADES["Individual"]["boxes"])
         + '<div class="bx-jug"><span class="R">Ane · box 3</span><span class="A">Iker · box 4</span></div>'),
        ("4", "Crear partido", '<div class="bx-mini-btn">🏁 Crear partido</div>'
                               '<div class="bx-mini-nota">Se abre la pista con el partido enlazado.</div>'),
    ]
    tarjetas = "".join(f'<div class="bx-paso"><div class="bx-paso-h"><b>{n}</b>{escape(t)}</div>{cuerpo}</div>'
                       for n, t, cuerpo in pasos)
    filas = []
    for nombre, datos in MODALIDADES.items():
        filas.append(f'<div class="bx-mod"><span class="bx-mod-n">{nombre}</span>{_mini_boxes(datos["boxes"])}'
                     f'<span class="bx-mod-p">{datos["parciales"]} parciales</span></div>')
    return f"""
    <div class="bx-flujo">{tarjetas}</div>
    <div class="bx-mods"><div class="bx-mods-t">Boxes que usa cada modalidad</div>{"".join(filas)}</div>"""


# ── Cómo funciona: la pista interactiva ─────────────────────────────────────
def _marca(n: int, x: float, y: float) -> str:
    return (f'<circle cx="{x}" cy="{y}" r="13" fill="#F5B700" stroke="#1b1b1b" stroke-width="2"/>'
            f'<text x="{x}" y="{y + 5}" font-size="15" font-weight="800" fill="#1b1b1b" text-anchor="middle" '
            f'font-family="sans-serif">{n}</text>')


def _svg_pista_guia() -> str:
    """Pista vertical (como en el registro) con marcas numeradas que explica la leyenda."""
    m = 53.33                                 # px por metro

    def X(v): return round(30 + v * m, 1)
    def Y(v): return round(583 - v * m, 1)
    tablas = "".join(f'<line x1="{x}" y1="50" x2="{x}" y2="716" stroke="#8A6236" stroke-opacity=".16"/>'
                     for x in range(46, 350, 16))
    boxes = "".join(
        f'<rect x="{X(i)}" y="{Y(0)}" width="{m:.1f}" height="{2.5 * m:.1f}" '
        f'fill="{ {2: "#C42B2B", 3: "#2350C0"}.get(i, "#8C6A44") }" fill-opacity=".86"/>'
        f'<text x="{X(i + 0.5)}" y="{Y(-2.2)}" font-size="20" font-weight="800" fill="#fff" fill-opacity=".9" '
        f'text-anchor="middle" font-family="sans-serif">{i + 1}</text>' for i in range(6))
    divisiones = "".join(f'<line x1="{X(i)}" y1="{Y(0)}" x2="{X(i)}" y2="{Y(-2.5)}" stroke="#fff" stroke-width="2"/>'
                         for i in range(1, 6))
    o3, o4 = (X(2.5), Y(-1.25)), (X(3.5), Y(-1.25))
    blanca = (X(3.3), Y(7.1))
    return f"""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 380 740">
  <defs>{_DEFS_BOLAS}
    <linearGradient id="suelo" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#E3BE89"/><stop offset="1" stop-color="#CFA36A"/></linearGradient>
  </defs>
  <rect x="0" y="0" width="380" height="740" rx="18" fill="#152030"/>
  <rect x="30" y="10" width="320" height="30" rx="8" fill="#ffffff" fill-opacity=".05" stroke="#fff" stroke-opacity=".3" stroke-dasharray="6 5"/>
  <text x="190" y="30" font-size="13" fill="#8FA3B8" text-anchor="middle" font-family="sans-serif">Fuera</text>
  {_bola("R", 54, 25, 9)}
  <rect x="30" y="50" width="320" height="666" fill="url(#suelo)"/>{tablas}
  {boxes}{divisiones}
  <g stroke="#fff" fill="none">
    <rect x="30" y="50" width="320" height="666" stroke-width="3"/>
    <line x1="30" y1="{Y(0)}" x2="350" y2="{Y(0)}" stroke-width="5"/>
    <polyline points="{X(0)},{Y(3)} {X(3)},{Y(1.5)} {X(6)},{Y(3)}" stroke-width="3.5"/>
  </g>
  <rect x="{X(3) - 9.3}" y="{Y(5) - 9.3}" width="18.6" height="18.6" fill="#F5B700" fill-opacity=".35" stroke="#F5B700" stroke-width="2.5"/>
  <path d="M{X(3) - 5} {Y(5)}h10M{X(3)} {Y(5) - 5}v10" stroke="#fff" stroke-width="1.5"/>
  <line x1="{o4[0]}" y1="{o4[1]}" x2="{blanca[0]}" y2="{blanca[1]}" stroke="#16A34A" stroke-opacity=".3" stroke-width="10" stroke-linecap="round"/>
  <line x1="{o4[0]}" y1="{o4[1]}" x2="{blanca[0]}" y2="{blanca[1]}" stroke="#0E7A3E" stroke-width="2" stroke-dasharray="6 5"/>
  <line x1="{o3[0]}" y1="{o3[1]}" x2="{X(3.05)}" y2="{Y(7.35)}" stroke="#F5B700" stroke-width="2.5"/>
  <circle cx="{X(3.05)}" cy="{Y(7.35)}" r="24" fill="url(#halo)" opacity=".8"/>
  <circle cx="{X(2.6)}" cy="{Y(6.2)}" r="12" fill="none" stroke="#fff" stroke-width="2" stroke-dasharray="4 3"/>
  <line x1="{X(2.6)}" y1="{Y(6.2)}" x2="{X(2.15)}" y2="{Y(5.85)}" stroke="#fff" stroke-width="1.6" stroke-dasharray="3 4"/>
  {_bola("A", X(2.15), Y(5.85), 12, "2")}
  {_bola("B", *blanca, 10)}
  {_bola("A", X(3.75), Y(6.75), 12, "1")}
  {_bola("R", X(3.05), Y(7.35), 12, "2")}
  <circle cx="{X(3.05)}" cy="{Y(7.35)}" r="17" fill="none" stroke="#F5B700" stroke-width="3"/>
  <g transform="translate({X(3.05)} {Y(7.35) - 34})">
    <rect x="-62" y="-13" width="124" height="26" rx="13" fill="#0A1119" fill-opacity=".9"/>
    <text y="5" font-size="13" font-weight="700" fill="#fff" text-anchor="middle" font-family="sans-serif">4I78 · 0,27 m</text>
  </g>
  {_marca(1, X(2.5), Y(-0.55))}{_marca(2, X(4.65), Y(8.05))}{_marca(3, X(3.95), Y(3.4))}
  {_marca(4, X(2.35), Y(6.95))}{_marca(5, X(1.35), Y(6.2))}{_marca(6, 330, 25)}{_marca(7, X(3.75), Y(4.65))}
</svg>"""


def guia_pista() -> str:
    """Dibujo de la pista con marcas numeradas y su leyenda."""
    leyenda = [
        ("Lanza desde el box", "Arrastra la bola desde su box hasta donde se ha parado (o haz clic en la bola "
                               "y luego en la pista). La blanca sale del box que le toca."),
        ("Zona y distancia", "Al soltarla ves su zona (p. ej. 4I78) y la distancia a la blanca en metros."),
        ("Paso y ángulo", "La franja verde indica que el camino a la blanca está libre (roja si hay bolas en "
                          "medio). La línea dorada es el tiro, con su ángulo."),
        ("Puntos en vivo", "Las bolas con halo son las que puntúan ahora: el marcador se recalcula solo."),
        ("Choques", "Si el tiro mueve otras bolas, arrástralas a su nueva posición: queda su rastro."),
        ("Fuera", "Las bolas que salen van a la franja «Fuera». Si sacan la blanca, va sola a la cruz."),
        ("Penalizaciones", "Al final del parcial, la pista se vacía y las bolas de penalización se lanzan "
                           "al cuadro diana: +1 si quedan dentro."),
    ]
    items = "".join(f'<li><b>{i}</b><div><span>{escape(t)}</span><small>{escape(d)}</small></div></li>'
                    for i, (t, d) in enumerate(leyenda, 1))
    return (f'<div class="bx-guia-pista">{_img(_svg_pista_guia(), "bx-guia-img")}'
            f'<ol class="bx-leyenda">{items}</ol></div>')


# ── Cómo funciona: los botones durante el parcial ───────────────────────────
def guia_parcial() -> str:
    botones = [
        ("➡️", "Siguiente", "Confirma el lanzamiento y guarda la foto de la pista."),
        ("↩️", "Atrás", "Descarta el lanzamiento en curso o deshace el último confirmado."),
        ("⚖️", "Penalización", "Infracciones del reglamento: bola de penalización, retirada o tarjeta."),
        ("🎯", "Bolas de penalización", "Cuando hay, se lanzan al final del parcial al cuadro diana."),
        ("⏭️", "Siguiente parcial", "Abajo del todo. Pide confirmación y guarda el parcial en la base de datos."),
    ]
    tarjetas = "".join(f'<div class="bx-boton"><div class="bx-boton-ico">{ico}</div><span>{escape(t)}</span>'
                       f'<small>{escape(d)}</small></div>' for ico, t, d in botones)
    return f'<div class="bx-botones">{tarjetas}</div>'


CSS_GUIA = """
<style>
/* ── Banda superior ── */
.bx-banda { display: block; width: 100%; height: 150px; object-fit: cover; border-radius: 20px;
  box-shadow: 0 14px 32px rgba(15,30,51,.22); margin: 2px 0 6px; }

/* ── Pestañas de «Cómo funciona» ── */
.st-key-como_funciona [data-testid="stTab"] { padding: 10px 6px; }
.st-key-como_funciona [data-testid="stTab"] p { font-size: 1.15rem; font-weight: 700; }

/* Crear un partido */
.bx-flujo { display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; }
.bx-paso { position: relative; padding: 18px; border-radius: 18px; background: #fff; border: 1px solid var(--bx-borde);
  box-shadow: 0 6px 18px rgba(16,24,40,.05); }
.bx-paso:not(:last-child)::after { content: "→"; position: absolute; right: -16px; top: 42%; font-size: 1.4rem;
  font-weight: 800; color: #94A3B8; }
.bx-paso-h { display: flex; align-items: center; gap: 10px; font-size: 1.08rem; font-weight: 800; color: var(--bx-texto);
  margin-bottom: 14px; }
.bx-paso-h b { display: grid; place-items: center; width: 30px; height: 30px; border-radius: 50%; background: #0F1E33;
  color: #fff; font-size: .95rem; }
.bx-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
.bx-chips span, .bx-chips b { padding: 5px 10px; border-radius: 9px; font-size: .86rem; border: 1px solid var(--bx-borde);
  color: var(--bx-suave); background: #F6F8FB; }
.bx-chips b { background: #0F1E33; color: #fff; border-color: #0F1E33; }
.bx-mini-in { padding: 8px 12px; border-radius: 10px; border: 1px solid var(--bx-borde); background: #F6F8FB;
  font-size: .9rem; color: var(--bx-texto); margin-bottom: 10px; }
.bx-vs { display: flex; align-items: center; gap: 8px; }
.bx-vs em { flex: 1; font-style: normal; text-align: center; padding: 8px 6px; border-radius: 10px; color: #fff;
  font-size: .86rem; font-weight: 700; }
.bx-vs em.R, .bx-jug .R { background: linear-gradient(135deg, #E23636, #A51A1A); }
.bx-vs em.A, .bx-jug .A { background: linear-gradient(135deg, #3168E3, #153A99); }
.bx-vs small { font-weight: 800; color: var(--bx-suave); }
.bx-miniboxes { display: grid; grid-template-columns: repeat(6, 1fr); gap: 3px; padding: 4px; border-radius: 10px;
  background: #C9A06A; }
.bx-miniboxes i { display: grid; place-items: center; height: 34px; border-radius: 4px; font-style: normal;
  font-weight: 800; font-size: .85rem; color: rgba(255,255,255,.9); background: #8C6A44; }
.bx-miniboxes i.R { background: #C42B2B; } .bx-miniboxes i.A { background: #2350C0; }
.bx-jug { display: flex; gap: 6px; margin-top: 8px; }
.bx-jug span { flex: 1; text-align: center; padding: 5px; border-radius: 8px; color: #fff; font-size: .8rem; font-weight: 700; }
.bx-mini-btn { padding: 12px; border-radius: 12px; text-align: center; font-weight: 800; background: var(--bx-oro);
  color: #1b1b1b; box-shadow: 0 6px 14px rgba(245,183,0,.35); }
.bx-mini-nota { margin-top: 10px; font-size: .9rem; color: var(--bx-suave); }
.bx-mods { margin-top: 18px; padding: 18px 20px; border-radius: 18px; background: #F6F8FB; border: 1px solid var(--bx-borde); }
.bx-mods-t { font-size: .8rem; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; color: var(--bx-suave);
  margin-bottom: 10px; }
.bx-mod { display: grid; grid-template-columns: 120px 1fr 110px; align-items: center; gap: 16px; padding: 6px 0; }
.bx-mod-n { font-weight: 800; color: var(--bx-texto); font-size: 1.02rem; }
.bx-mod-p { font-size: .92rem; color: var(--bx-suave); text-align: right; }
@media (max-width: 1100px) { .bx-flujo { grid-template-columns: repeat(2, 1fr); } .bx-paso::after { display: none; } }

/* Pista interactiva */
.bx-guia-pista { display: grid; grid-template-columns: minmax(240px, 340px) 1fr; gap: 30px; align-items: start; }
.bx-guia-img { width: 100%; border-radius: 18px; box-shadow: 0 12px 28px rgba(15,30,51,.25); }
.bx-leyenda { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
.bx-leyenda li { display: flex; gap: 14px; align-items: flex-start; padding: 14px 16px; border-radius: 14px;
  background: #fff; border: 1px solid var(--bx-borde); }
.bx-leyenda li > b { flex: none; display: grid; place-items: center; width: 32px; height: 32px; border-radius: 50%;
  background: var(--bx-oro); color: #1b1b1b; font-weight: 800; border: 2px solid #1b1b1b; }
.bx-leyenda span { display: block; font-size: 1.06rem; font-weight: 800; color: var(--bx-texto); }
.bx-leyenda small { display: block; margin-top: 2px; font-size: .97rem; line-height: 1.45; color: var(--bx-suave); }
@media (max-width: 1000px) { .bx-guia-pista { grid-template-columns: 1fr; } .bx-guia-img { max-width: 340px; } }

/* Durante el parcial */
.bx-botones { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; }
.bx-boton { padding: 18px; border-radius: 16px; background: #fff; border: 1px solid var(--bx-borde); }
.bx-boton-ico { font-size: 1.7rem; }
.bx-boton span { display: block; margin-top: 8px; font-size: 1.05rem; font-weight: 800; color: var(--bx-texto); }
.bx-boton small { display: block; margin-top: 4px; font-size: .93rem; line-height: 1.45; color: var(--bx-suave); }
@media (max-width: 1100px) { .bx-botones { grid-template-columns: repeat(2, 1fr); } }
</style>
"""
