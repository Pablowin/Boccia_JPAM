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


def total_bolas(extra: dict | None) -> dict:
    """Bolas de cada color en el parcial: 6 más las extra por penalizaciones del contrario."""
    extra = extra or {}
    return {c: BOLAS_POR_COLOR + extra.get(c, 0) for c in ("R", "A")}


def boxes_de(modalidad: str, parcial: int, bolas: list[dict], activo: bool = True,
             extra: dict | None = None) -> list[dict]:
    """Estado de los 6 boxes: color, cuántas bolas le quedan y si guarda la blanca.

    Las bolas extra (penalización) se asignan al primer box de cada color.
    """
    asignacion = MODALIDADES[modalidad]["boxes"]
    por_box = BOLAS_POR_COLOR // (len(asignacion) // 2)
    primer_box = {c: min(n for n, col in asignacion.items() if col == c) for c in ("R", "A")}
    extra = extra or {}
    diana = box_diana(modalidad, parcial)
    blanca_pendiente = activo and not any(b["color"] == "B" for b in bolas)
    boxes = []
    for numero in range(1, 7):
        color = asignacion.get(numero)
        cupo = por_box if color else 0
        if color and primer_box[color] == numero:
            cupo += extra.get(color, 0)
        lanzadas = sum(1 for b in bolas if b.get("box") == numero and b["color"] == color)
        boxes.append({
            "numero": numero,
            "color": color,
            "cupo": cupo,
            "restantes": cupo - lanzadas if activo else 0,
            "diana": numero == diana,
            "blanca": blanca_pendiente and numero == diana,
        })
    return boxes


def siguientes(bolas: list[dict], extra: dict | None = None) -> dict:
    """Id que recibirá la próxima bola de cada color (None si ya no quedan)."""
    total = total_bolas(extra)
    res = {}
    for color in ("R", "A"):
        n = sum(b["color"] == color for b in bolas)
        res[color] = f"{color}{n + 1}" if n < total[color] else None
    return res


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
    alto: int = 1250,
    key: str | None = None,
) -> dict | None:
    """Dibuja la pista y devuelve el estado de las bolas tras la última interacción.

    - ``base``: foto confirmada con el último «Siguiente» (para marcar bolas movidas).
    - ``trabajo``: posiciones actuales, aún sin confirmar.
    - ``lanzada``: id de la bola lanzada en este turno, o None.
    - ``boxes``: salida de :func:`boxes_de`.
    - ``siguientes``: salida de :func:`siguientes`.
    - ``version``: se incrementa cada vez que Python cambia el estado
      (Siguiente, Cancelar...). El componente solo se resincroniza entonces.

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
        alto=alto,
        key=key,
        default=None,
    )
