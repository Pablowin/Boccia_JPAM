"""Pista de boccia interactiva para el registro de lanzamientos.

Es un componente de Streamlit hecho a mano (HTML + SVG + JavaScript, sin
compilar nada) que permite hacer clic y arrastrar las bolas desde su box hasta
la pista. El dibujo y la interacción están en ``pista_frontend/index.html``.

Formato de una bola: ``{"id": "R2", "color": "R", "box": 3, "x": 2.35,
"y": 4.1, "fuera": False, "zona": "3I45", "dist": 0.42}``, con x/y en metros
y el origen en la esquina izquierda de la línea de lanzamiento (igual que
``zona_a_xy``). ``dist`` es la distancia a la blanca.
"""

import math
from pathlib import Path

import streamlit.components.v1 as components

BOLAS_POR_COLOR = 6
# Medio ancho del pasillo (m) entre el box y la blanca: una bola cuyo centro
# quede a menos de esta distancia de la recta tapa el paso. Diámetro real de
# una bola de boccia ≈ 8,5 cm, más un pequeño margen. Mismo valor que en el JS.
MEDIO_PASO = 0.10
TIPOS_LANZAMIENTO = ["Normal", "Salto", "Aérea"]
# Posición del lanzador dentro del box: y (m) del punto de salida del tiro.
# La línea de lanzamiento es y = 0 y el box llega hasta y = -2,5. Mismo valor que POS_Y en el JS.
POSICIONES_BOX = {"Delante": -0.42, "Medio": -1.25, "Atrás": -2.08}
# Distancia máxima entre centros para considerar que una bola está encima de otra (m).
DIST_ENCIMA = 0.12

# Líneas oficiales (m). Mismos valores que CRUZ, LADO_DIANA y RADIO_REAL en el JS.
ANCHO, LARGO = 6.0, 10.0
CRUZ = (3.0, 5.0)
LADO_DIANA = 0.35            # medida interior del cuadro diana (reglamento 16.2.1)
RADIO_BOLA = 0.0425          # bola reglamentaria: unos 8,5 cm de diámetro
CONTRARIO = {"R": "A", "A": "R"}

# Infracciones del reglamento (16) que se registran en la pista:
# nombre -> (bolas de penalización para el contrario, retirada de la bola, tarjeta amarilla).
INFRACCIONES = {
    "Bola de penalización": (1, False, False),
    "Retirada de la bola": (0, True, False),
    "Bola de penalización + retirada": (1, True, False),
    "Bola de penalización + tarjeta amarilla": (1, False, True),
    "Tarjeta amarilla": (0, False, True),
}

# Boxes de cada lado y número de parciales por modalidad.
# Por confirmar con el reglamento del proyecto (docs/reglamento.md).
MODALIDADES = {
    "Individual": {"boxes": {3: "R", 4: "A"}, "parciales": 4},
    "Parejas": {"boxes": {2: "R", 3: "A", 4: "R", 5: "A"}, "parciales": 4},
    "Equipos": {"boxes": {1: "R", 2: "A", 3: "R", 4: "A", 5: "R", 6: "A"}, "parciales": 6},
}

_FRONTEND = Path(__file__).parent / "pista_frontend"
_pista = components.declare_component("pista_boccia", path=str(_FRONTEND))


def box_diana(modalidad: str, parcial: int) -> int:
    """Box desde el que se lanza la blanca en cada parcial."""
    if modalidad == "Individual":
        return 3 if parcial % 2 else 4          # rojo en los impares, azul en los pares
    if modalidad == "Parejas":
        return 2 + (parcial - 1) % 4            # boxes 2, 3, 4, 5
    return 1 + (parcial - 1) % 6                # boxes 1 a 6


def boxes_color(modalidad: str, color: str) -> list[int]:
    """Boxes de un color en la modalidad, de menor a mayor."""
    return sorted(n for n, c in MODALIDADES[modalidad]["boxes"].items() if c == color)


def box_penalizacion_de(modalidad: str, color: str, elegido: int | None = None) -> int:
    """Box donde esperan las bolas de penalización de ``color``: el elegido si es de ese
    color; si no, el primero de ese color."""
    opciones = boxes_color(modalidad, color)
    return elegido if elegido in opciones else opciones[0]


def boxes_de(modalidad: str, parcial: int, bolas: list[dict], activo: bool = True,
             box_penalizacion: int | None = None, pendientes: dict | None = None,
             boxes_pen: dict | None = None) -> list[dict]:
    """Estado de los 6 boxes: color, bolas de juego que le quedan, si guarda la blanca y
    bolas de penalización que tiene esperando.

    - ``pendientes``: bolas de penalización que le quedan por lanzar a cada color
      (``pendientes_penalizacion``). Aparecen en su box desde que se conceden, marcadas
      con «P», pero solo se lanzan al final del parcial (reglamento 16.2). Van al box
      ``boxes_pen[color]`` o, si no se ha elegido, al primero de ese color.
    - ``box_penalizacion``: fase de bolas de penalización; box que lanza ahora (0 = ninguno).
      No hay bolas de juego ni blanca, y solo se puede lanzar una bola de penalización
      de ese box.

    Cada box: ``cupo`` y ``restantes`` (bolas de juego), ``pen`` (bolas de penalización
    esperando en ese box) y ``pen_activa`` (si se puede lanzar una de ellas ahora).
    """
    asignacion = MODALIDADES[modalidad]["boxes"]
    por_box = BOLAS_POR_COLOR // (len(asignacion) // 2)
    diana = box_diana(modalidad, parcial)
    fase_pen = box_penalizacion is not None
    blanca_pendiente = activo and not fase_pen and not any(b["color"] == "B" for b in bolas)
    pendientes = pendientes or {}
    turno = asignacion.get(box_penalizacion) if fase_pen else None
    donde = {c: box_penalizacion if c == turno else box_penalizacion_de(modalidad, c, (boxes_pen or {}).get(c))
             for c in ("R", "A")}
    boxes = []
    for numero in range(1, 7):
        color = asignacion.get(numero)
        if fase_pen:
            cupo = lanzadas = 0
        else:
            cupo = por_box if color else 0
            lanzadas = sum(1 for b in bolas if b.get("box") == numero and b["color"] == color)
        pen = max(pendientes.get(color, 0), 0) if activo and color and donde[color] == numero else 0
        boxes.append({
            "numero": numero,
            "color": color,
            "cupo": cupo,
            "restantes": cupo - lanzadas if activo else 0,
            "diana": numero == diana and not fase_pen,
            "blanca": blanca_pendiente and numero == diana,
            "pen": pen,
            "pen_activa": fase_pen and numero == box_penalizacion and pen > 0,
        })
    return boxes


def siguientes(bolas: list[dict], penalizacion: tuple[str, str] | None = None) -> dict:
    """Id que recibirá la próxima bola de cada color (None si ya no quedan).

    En la fase de penalizaciones, ``penalizacion = (color, id_bola)``: solo lanza ese color.
    """
    if penalizacion:
        color, id_bola = penalizacion
        return {c: id_bola if c == color else None for c in ("R", "A")}
    res = {}
    for color in ("R", "A"):
        n = sum(b["color"] == color for b in bolas)
        res[color] = f"{color}{n + 1}" if n < BOLAS_POR_COLOR else None
    return res


# ── Reglamento: blanca fuera (10.11) ────────────────────────────────────────
def zona(x: float | None, y: float | None) -> str:
    """(x, y) en metros -> código de zona, p. ej. (1.25, 3.5) -> "2I34". Igual que ``zona`` del JS."""
    if x is None or y is None or not (0 <= x <= ANCHO and 0 <= y <= LARGO):
        return "F"
    col = min(math.floor(x), int(ANCHO) - 1) + 1
    lado = "I" if x - (col - 1) < 0.5 else "D"
    ini = min(math.floor(y), int(LARGO) - 1)
    return f"{col}{lado}{ini}{ini + 1}"


def en_zona_no_valida(x: float, y: float) -> bool:
    """Entre la línea de lanzamiento y la V (la V va de (0, 3) a (3, 1,5) y a (6, 3))."""
    return y < 3 - 0.5 * min(x, ANCHO - x)


def punto_cruz(bolas: list[dict]) -> tuple[float, float]:
    """Dónde se coloca la blanca sacada del campo (reglamento 10.11.1 y 10.11.2).

    En la cruz; si ya hay una bola cubriéndola, lo más cerca posible delante de la
    cruz (hacia la línea de lanzamiento) y centrada entre las líneas laterales.
    """
    def ocupado(y: float) -> bool:
        return any(b["id"] != "B" and not b.get("fuera") and b.get("x") is not None
                   and math.hypot(b["x"] - CRUZ[0], b["y"] - y) < 2 * RADIO_BOLA for b in bolas)
    y = CRUZ[1]
    while y > 0 and ocupado(y):
        y = round(y - 0.01, 2)
    return CRUZ[0], y


def recolocar_blanca(base: list[dict], trabajo: list[dict], lanzada: str | None) -> bool:
    """Si la blanca, que estaba en juego, ha salido del campo o ha quedado en la zona no
    válida, la pone en la cruz (``punto_cruz``). Cambia ``trabajo``; devuelve si la ha movido.

    No se aplica al propio lanzamiento de la blanca: esa blanca es no válida (10.5).
    """
    if lanzada == "B":
        return False
    antes = next((b for b in base if b["id"] == "B"), None)
    ahora = next((b for b in trabajo if b["id"] == "B"), None)
    if not antes or antes.get("fuera") or not ahora:
        return False
    if not ahora.get("fuera") and ahora.get("x") is not None and not en_zona_no_valida(ahora["x"], ahora["y"]):
        return False
    x, y = punto_cruz(trabajo)
    ahora.update(x=x, y=y, fuera=False, zona=zona(x, y), dist=None, recolocada=True)
    for b in trabajo:
        if b["id"] != "B" and not b.get("fuera") and b.get("x") is not None:
            b["dist"] = round(math.hypot(b["x"] - x, b["y"] - y), 2)
    return True


# ── Reglamento: bolas de penalización (16.2) ────────────────────────────────
def en_cuadro_diana(x: float | None, y: float | None) -> bool:
    """La bola puntúa si se detiene dentro del cuadro diana sin tocar sus líneas (16.2.1)."""
    if x is None or y is None:
        return False
    margen = LADO_DIANA / 2 - RADIO_BOLA
    return abs(x - CRUZ[0]) < margen and abs(y - CRUZ[1]) < margen


def bolas_concedidas(infracciones: list[dict]) -> list[str]:
    """Color que lanza cada bola de penalización, en el orden en que se concedieron."""
    return [CONTRARIO[i["color"]] for i in infracciones for _ in range(i.get("bolas", 0))]


def pendientes_penalizacion(infracciones: list[dict], tiros: list[dict]) -> dict:
    """Bolas de penalización que le quedan por lanzar a cada color."""
    concedidas = bolas_concedidas(infracciones)
    return {c: concedidas.count(c) - sum(t["color"] == c for t in tiros) for c in ("R", "A")}


def siguiente_penalizacion(infracciones: list[dict], tiros: list[dict]) -> str | None:
    """Color que lanza la próxima bola de penalización (16.2.3), o None si no quedan.

    Empieza quien recibió la primera y luego se alterna mientras al otro le queden.
    """
    quedan = pendientes_penalizacion(infracciones, tiros)
    if not any(n > 0 for n in quedan.values()):
        return None
    if not tiros:
        return bolas_concedidas(infracciones)[0]
    ultimo = tiros[-1]["color"]
    return CONTRARIO[ultimo] if quedan[CONTRARIO[ultimo]] > 0 else ultimo


def puntos_penalizacion(tiros: list[dict]) -> dict:
    """Puntos conseguidos con las bolas de penalización (1 por bola dentro del cuadro diana)."""
    return {c: sum(1 for t in tiros if t["color"] == c and t.get("dentro")) for c in ("R", "A")}


def puntuacion(bolas: list[dict]) -> dict:
    """Puntos provisionales del parcial (misma regla que ``puntuacion`` del JS)."""
    res = {"R": 0, "A": 0}
    blanca = next((b for b in bolas if b["id"] == "B" and not b["fuera"]), None)
    if not blanca:
        return res
    d = [(b, math.hypot(b["x"] - blanca["x"], b["y"] - blanca["y"]))
         for b in bolas if b["color"] != "B" and not b["fuera"]]
    minimo = {c: min((x for b, x in d if b["color"] == c), default=math.inf) for c in ("R", "A")}
    dr, da = minimo["R"], minimo["A"]
    if dr == da == math.inf:
        return res
    eps = 0.005
    if abs(dr - da) <= eps:
        for b, x in d:
            if abs(x - dr) <= eps:
                res[b["color"]] += 1
        return res
    gana, limite = ("R", da) if dr < da else ("A", dr)
    res[gana] = sum(1 for b, x in d if b["color"] == gana and x < limite - eps)
    return res


def encima_de(bola: dict, bolas: list[dict]) -> str | None:
    """Id de la bola más cercana sobre la que está ``bola`` (None si no hay ninguna a ``DIST_ENCIMA``)."""
    if bola.get("fuera") or bola.get("x") is None:
        return None
    cerca = [(math.hypot(b["x"] - bola["x"], b["y"] - bola["y"]), b["id"]) for b in bolas
             if b["id"] != bola["id"] and not b["fuera"] and b.get("x") is not None]
    cerca = [c for c in cerca if c[0] < DIST_ENCIMA]
    return min(cerca)[1] if cerca else None


def analizar_lanzamiento(bola: dict | None, previas: list[dict], pos: str = "Medio") -> dict:
    """Ángulo del lanzamiento y si el paso hacia la blanca estaba obstruido.

    - Origen del tiro: centro del box (x = box - 0,5) a la profundidad de ``pos``
      (``POSICIONES_BOX``: Delante / Medio / Atrás).
    - ``angulo``: grados respecto a la perpendicular a la línea de lanzamiento,
      positivo hacia la derecha del lanzador, hasta donde quedó la bola.
    - ``angulo_blanca``: igual, pero hacia la blanca.
    - ``obstruido``: alguna bola (de ``previas``, la foto antes del tiro) entre el
      box y la blanca a menos de ``MEDIO_PASO`` de la recta. None si no aplica.
    """
    vacio = {"angulo": None, "angulo_blanca": None, "obstruido": None, "obstaculos": [], "pos_box": pos}
    if not bola or not bola.get("box"):
        return vacio
    ox, oy = bola["box"] - 0.5, POSICIONES_BOX.get(pos, POSICIONES_BOX["Medio"])
    res = dict(vacio)
    if not bola["fuera"] and bola.get("x") is not None:
        res["angulo"] = round(math.degrees(math.atan2(bola["x"] - ox, bola["y"] - oy)), 1)
    blanca = next((b for b in previas if b["id"] == "B" and not b["fuera"]), None)
    if bola["id"] == "B" or not blanca:
        return res
    dx, dy = blanca["x"] - ox, blanca["y"] - oy
    largo = math.hypot(dx, dy)
    res["angulo_blanca"] = round(math.degrees(math.atan2(dx, dy)), 1)
    obst = []
    for b in previas:
        if b["id"] in ("B", bola["id"]) or b["fuera"]:
            continue
        t = ((b["x"] - ox) * dx + (b["y"] - oy) * dy) / largo
        if 0 < t < largo and abs((b["x"] - ox) * dy - (b["y"] - oy) * dx) / largo < MEDIO_PASO:
            obst.append(b["id"])
    res["obstruido"] = bool(obst)
    res["obstaculos"] = obst
    return res


def fmt_angulo(a: float | None) -> str:
    if a is None:
        return "—"
    if abs(a) < 0.5:
        return "0°"
    return f"{abs(a):.0f}° {'D' if a > 0 else 'I'}"


def pista_interactiva(
    *,
    base: list[dict],
    trabajo: list[dict],
    lanzada: str | None,
    boxes: list[dict],
    siguientes: dict,
    orden: int,
    version: int,
    rejilla: bool = True,
    pos: str = "Medio",
    pos_boxes: dict | None = None,
    modo: str = "juego",
    alto: int = 1250,
    key: str | None = None,
) -> dict | None:
    """Dibuja la pista y devuelve el estado de las bolas tras la última interacción.

    - ``base``: foto confirmada con el último «Siguiente» (para marcar bolas movidas).
    - ``trabajo``: posiciones actuales, aún sin confirmar.
    - ``lanzada``: id de la bola lanzada en este turno, o None.
    - ``boxes``: salida de :func:`boxes_de` (con las bolas de penalización pendientes).
    - ``siguientes``: salida de :func:`siguientes`.
    - ``version``: se incrementa cada vez que Python cambia el estado
      (Siguiente, Cancelar...). El componente solo se resincroniza entonces.
    - ``modo``: ``"juego"`` o ``"penalizacion"`` (pista vacía, lanzamiento al
      cuadro diana; reglamento 16.2).

    Devuelve ``{"version", "lanzada", "bolas", "puntos": {"R", "A"}}``.
    Streamlit conserva el último valor entre reruns, así que hay que
    descartarlo si su ``version`` no coincide con la actual.
    """
    return _pista(
        base=base,
        trabajo=trabajo,
        lanzada=lanzada,
        boxes=boxes,
        siguientes=siguientes,
        orden=orden,
        version=version,
        rejilla=rejilla,
        pos=pos,
        pos_boxes=pos_boxes or {},
        modo=modo,
        alto=alto,
        key=key,
        default=None,
    )
