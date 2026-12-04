"""Crea una base de datos de DEMOSTRACIÓN con partidos de boccia simulados.

Uso, desde la raíz del proyecto:

    python scripts/crear_partidos_demo.py [--ruta data/demo.db] [--partidos 72] [--semilla 7]

- Nunca toca data/boccia.db: escribe en otra base de datos (por defecto data/demo.db),
  que se borra y se vuelve a crear en cada ejecución.
- Usa las mismas funciones de escritura que la app (repositorio.crear_partido,
  guardar_parcial...), así que los datos tienen exactamente el formato real: una
  observación por lanzamiento y la foto de TODAS las bolas tras cada lanzamiento.
- Es determinista: con la misma semilla salen los mismos partidos.

La simulación es sencilla pero coherente con el reglamento, para que el panel de
análisis tenga señales con sentido:
- Orden de juego (10.6-10.8): la blanca y la primera bola las lanza el mismo lado;
  después lanza el lado que está más lejos de la blanca (si empatan, el último que
  lanzó) hasta que se queda sin bolas.
- Blanca no válida (10.5): si sale o queda delante de la V, la relanza el contrario.
- Blanca fuera durante el parcial (10.11): va a la cruz o, si está tapada, delante.
- Bolas de penalización (16.2) al final del parcial, al cuadro diana de 35 x 35 cm.
- Física de choques simplificada: una bola rodando empuja a la primera que toca y
  le transmite parte de su recorrido según el ángulo del golpe (choques en cadena).

Cada jugador tiene un estilo (colocador, golpeador, aéreo, canaleta, bloqueador,
conservador, remontador...) que cambia qué tiro elige según la situación (bola rival
en el blanco, paso tapado, marcador). Los partidos se reparten en dos temporadas
(2025 y 2026) y algunos jugadores mejoran o empeoran su precisión con el tiempo.
"""

import argparse
import math
import random
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from boccia.config import PATH_DB  # noqa: E402
from boccia.db import repositorio as repo  # noqa: E402
from boccia.db.conexion import crear_tablas  # noqa: E402

RUTA_DEMO = ROOT / "data" / "demo.db"

# ── Pista (metros; origen en la esquina izquierda de la línea de lanzamiento) ──
ANCHO, LARGO = 6.0, 10.0
CRUZ = (3.0, 5.0)
RADIO = 0.0425                       # bola reglamentaria: ~8,5 cm de diámetro
DIAM = 2 * RADIO
MARGEN_DIANA = 0.35 / 2 - RADIO      # 16.2.1: dentro del cuadro sin tocar sus líneas
POSICIONES_BOX = {"Delante": -0.42, "Medio": -1.25, "Atrás": -2.08}

# Boxes de cada lado, parciales y bolas por box (igual que MODALIDADES en la pista).
MODALIDADES = {
    "Individual": {"boxes": {3: "R", 4: "A"}, "parciales": 4},
    "Parejas": {"boxes": {2: "R", 3: "A", 4: "R", 5: "A"}, "parciales": 4},
    "Equipos": {"boxes": {1: "R", 2: "A", 3: "R", 4: "A", 5: "R", 6: "A"}, "parciales": 6},
}
CONTRARIO = {"R": "A", "A": "R"}


def box_diana(modalidad: str, parcial: int) -> int:
    """Box que lanza la blanca en cada parcial (igual que pista.box_diana)."""
    if modalidad == "Individual":
        return 3 if parcial % 2 else 4
    if modalidad == "Parejas":
        return 2 + (parcial - 1) % 4
    return 1 + (parcial - 1) % 6


# ── Jugadores y estilos ─────────────────────────────────────────────────────
@dataclass(frozen=True)
class Estilo:
    nombre: str
    precision: float      # error típico (m) de un arrime: cuanto menor, más preciso
    agresividad: float    # peso del golpe (tiro explosivo) cuando hay bola rival cerca
    aereo: float          # peso del tiro aéreo / con bote cuando el paso está tapado
    presion: float        # cuánto sube la agresividad si va perdiendo el partido
    ventaja: float = 1.0  # multiplica las ganas de golpear cuando va GANANDO el partido
    bloqueo: float = 0.0  # probabilidad de dejar el arrime corto, tapando el paso del rival
    sangre_fria: float = 1.0  # error cuando va perdiendo el partido (<1: afina más bajo presión)


COLOCADOR = Estilo("Colocador/a", 0.08, 0.12, 0.10, 0.3)
GOLPEADOR = Estilo("Golpeador/a", 0.17, 0.50, 0.10, 4.0)
AEREO = Estilo("Especialista aéreo", 0.12, 0.15, 0.75, 0.6)
CANALETA = Estilo("Canaleta (BC3)", 0.07, 0.18, 0.05, 0.4)
EQUILIBRADO = Estilo("Equilibrado/a", 0.14, 0.25, 0.25, 0.8)
IRREGULAR = Estilo("Irregular", 0.21, 0.20, 0.15, 1.0)
BLOQUEADOR = Estilo("Bloqueador/a", 0.10, 0.15, 0.10, 0.5, bloqueo=0.95)
CONSERVADOR = Estilo("Conservador/a", 0.11, 0.40, 0.15, 0.3, ventaja=0.05)
REMONTADOR = Estilo("Remontador/a", 0.15, 0.30, 0.25, 1.5, sangre_fria=0.5)


@dataclass(frozen=True)
class Jugador:
    club: str
    nombre: str
    clase: str
    estilo: Estilo
    extremidad: str
    blanca: str           # profundidad preferida de la blanca: corta / media / larga
    rojo: float           # probabilidad de elegir rojo si gana el sorteo
    faltas: float         # tendencia relativa a cometer infracciones
    pos: tuple = (0.45, 0.4, 0.15)   # pesos de Delante / Medio / Atrás
    destacado: bool = False          # juega más partidos individuales
    progreso: float = 0.0            # cambio del error por año desde 2025 (-0.3 = 30 % más preciso cada año)


JUGADORES = [
    Jugador("Itsaso Boccia", "Ane Etxeberria", "BC2", COLOCADOR, "Mano derecha", "larga", 0.95, 0.4,
            (0.75, 0.2, 0.05), destacado=True),
    Jugador("Itsaso Boccia", "Unai Goikoetxea", "BC2", EQUILIBRADO, "Mano derecha", "media", 0.5, 1.0),
    Jugador("Itsaso Boccia", "Leire Arana", "BC1", IRREGULAR, "Pie derecho", "corta", 0.5, 1.2, progreso=-0.25),
    Jugador("Mendi Taldea", "Ibon Mendizabal", "BC2", GOLPEADOR, "Mano izquierda", "media", 0.1, 1.6,
            (0.6, 0.35, 0.05), destacado=True),
    Jugador("Mendi Taldea", "Mikel Uriarte", "BC2", EQUILIBRADO, "Mano derecha", "larga", 0.55, 1.0, progreso=0.25),
    Jugador("Mendi Taldea", "Nerea Olano", "BC1", IRREGULAR, "Mano derecha", "corta", 0.5, 1.0),
    Jugador("Ibai Kirol", "Irati Lasa", "BC3", CANALETA, "Canaleta", "corta", 0.65, 0.6, (0.2, 0.7, 0.1)),
    Jugador("Ibai Kirol", "Aitor Zubia", "BC3", CANALETA, "Canaleta", "media", 0.5, 0.8, (0.2, 0.7, 0.1)),
    Jugador("Ibai Kirol", "Oier Ibarra", "BC2", EQUILIBRADO, "Mano derecha", "media", 0.4, 1.0),
    Jugador("Haize Club", "Haizea Sarasola", "BC2", AEREO, "Mano derecha", "media", 0.15, 0.8,
            (0.15, 0.35, 0.5), destacado=True),
    Jugador("Haize Club", "Iñigo Arrieta", "BC2", EQUILIBRADO, "Mano izquierda", "larga", 0.5, 1.0),
    Jugador("Haize Club", "Peio Agirre", "BC1", IRREGULAR, "Pie izquierdo", "media", 0.5, 1.3),
    Jugador("Elur Boccia", "Uxue Larrañaga", "BC4", AEREO, "Ambas manos", "corta", 0.6, 0.7, (0.2, 0.4, 0.4)),
    Jugador("Elur Boccia", "Gorka Elizondo", "BC4", COLOCADOR, "Mano derecha", "media", 0.5, 0.8),
    Jugador("Elur Boccia", "Ander Zabaleta", "BC2", EQUILIBRADO, "Mano derecha", "media", 0.5, 1.0),
    Jugador("Ekaitz Adaptado", "Itziar Otxoa", "BC4", GOLPEADOR, "Mano derecha", "larga", 0.35, 1.4,
            (0.65, 0.3, 0.05)),
    Jugador("Ekaitz Adaptado", "Aritz Bengoetxea", "BC4", EQUILIBRADO, "Mano izquierda", "media", 0.5, 1.0),
    Jugador("Ekaitz Adaptado", "June Aldasoro", "BC2", COLOCADOR, "Mano derecha", "corta", 0.7, 0.7,
            (0.7, 0.25, 0.05)),
    Jugador("Basoa BC", "Maialen Iriondo", "BC3", CANALETA, "Canaleta", "larga", 0.5, 0.7, (0.2, 0.7, 0.1)),
    Jugador("Basoa BC", "Xabier Gaztelu", "BC3", CANALETA, "Canaleta", "media", 0.45, 1.0, (0.2, 0.7, 0.1)),
    Jugador("Basoa BC", "Eneko Ugarte", "BC2", GOLPEADOR, "Mano derecha", "media", 0.5, 1.2),
    Jugador("Lurra Kirol", "Garazi Txurruka", "BC1", IRREGULAR, "Mano derecha", "media", 0.5, 1.0),
    Jugador("Lurra Kirol", "Julen Altuna", "BC2", EQUILIBRADO, "Mano derecha", "media", 0.5, 1.0),
    Jugador("Lurra Kirol", "Amaia Ezeiza", "BC2", AEREO, "Mano izquierda", "larga", 0.45, 0.9, (0.2, 0.4, 0.4)),
    # Clubes nuevos (estilos bloqueador, conservador y remontador; y una jugadora que mejora mucho).
    Jugador("Gaztelu BC", "Olatz Mugika", "BC2", BLOQUEADOR, "Mano derecha", "corta", 0.75, 0.6,
            (0.55, 0.4, 0.05), destacado=True),
    Jugador("Gaztelu BC", "Beñat Arregi", "BC2", REMONTADOR, "Mano izquierda", "media", 0.3, 1.0,
            (0.5, 0.4, 0.1), destacado=True),
    Jugador("Gaztelu BC", "Nahia Lertxundi", "BC1", CONSERVADOR, "Pie derecho", "larga", 0.5, 0.9),
    Jugador("Itsas Aurre", "Markel Iturbe", "BC4", CONSERVADOR, "Mano derecha", "media", 0.6, 0.8),
    Jugador("Itsas Aurre", "Ainhoa Zubizarreta", "BC4", BLOQUEADOR, "Ambas manos", "corta", 0.4, 0.7,
            (0.5, 0.45, 0.05)),
    Jugador("Itsas Aurre", "Kerman Etxabe", "BC2", IRREGULAR, "Mano derecha", "media", 0.5, 1.1,
            destacado=True, progreso=-0.4),
]

# Competiciones de cada temporada: (nombre, peso, primer día, último día, rondas). Fechas de 2026;
# la temporada 2025 repite el calendario un año antes.
COMPETICIONES = [
    ("Liga Euskadi", 0.34, date(2026, 1, 17), date(2026, 5, 30), None),
    ("Copa del Rey", 0.14, date(2026, 3, 6), date(2026, 3, 8), ["Octavos", "Cuartos", "Semifinal", "Final"]),
    ("Campeonato de España", 0.20, date(2026, 6, 11), date(2026, 6, 14),
     ["Fase de grupos", "Fase de grupos", "Cuartos", "Semifinal", "Final"]),
    ("Torneo internacional", 0.14, date(2026, 10, 2), date(2026, 10, 4), ["Grupo A", "Grupo B", "Semifinal", "Final"]),
    ("Entrenamiento", 0.18, date(2026, 1, 8), date(2026, 11, 20), None),
]
TEMPORADAS = (2025, 2026)
INICIO = date(2025, 1, 1)            # referencia para el progreso de cada jugador


# ── Geometría ───────────────────────────────────────────────────────────────
def dentro_pista(x: float, y: float) -> bool:
    return 0 <= x <= ANCHO and 0 <= y <= LARGO


def en_zona_no_valida(x: float, y: float) -> bool:
    """Entre la línea de lanzamiento y la V (igual que pista.en_zona_no_valida)."""
    return y < 3 - 0.5 * min(x, ANCHO - x)


def distancia(a: dict, b: dict) -> float:
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def unitario(dx: float, dy: float) -> tuple[float, float, float]:
    largo = math.hypot(dx, dy) or 1e-9
    return dx / largo, dy / largo, largo


def puntuacion(bolas: list[dict]) -> dict:
    """Puntos del parcial con la misma regla que pista.puntuacion."""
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


# ── Simulación de un parcial ────────────────────────────────────────────────
class Parcial:
    """Juega un parcial y devuelve los lanzamientos y penalizaciones con el formato de guardar_parcial."""

    def __init__(self, rng: random.Random, modalidad: str, num: int, jugadores_box: dict[int, Jugador],
                 ids_box: dict[int, int], marcador: dict, fecha: date = INICIO):
        self.rng = rng
        self.anios = (fecha - INICIO).days / 365
        self.modalidad = modalidad
        self.num = num
        self.boxes = MODALIDADES[modalidad]["boxes"]
        self.jug = jugadores_box
        self.ids = ids_box
        self.marcador = marcador                  # puntos del partido antes de este parcial
        por_box = 6 // (len(self.boxes) // 2)
        self.restantes = {box: por_box for box in self.boxes}
        self.contador = {"R": 0, "A": 0}
        self.bolas: list[dict] = []
        self.lanzamientos: list[dict] = []
        self.penalizaciones: list[dict] = []
        self.pendientes = {"R": 0, "A": 0}        # bolas de penalización concedidas
        self.ultimo_lado: str | None = None
        self.infracciones = self._planificar_infracciones()

    # -- utilidades ---------------------------------------------------------
    def blanca(self) -> dict | None:
        return next((b for b in self.bolas if b["id"] == "B" and not b["fuera"]), None)

    def en_juego(self, color: str | None = None) -> list[dict]:
        return [b for b in self.bolas if not b["fuera"] and b["id"] != "B" and (color is None or b["color"] == color)]

    def dist_minima(self, color: str) -> float:
        blanca = self.blanca()
        return min((distancia(b, blanca) for b in self.en_juego(color)), default=math.inf)

    def precision(self, jugador: Jugador) -> float:
        """Error típico del jugador en la fecha del partido (su ``progreso`` lo cambia con los años)."""
        return jugador.estilo.precision * max(0.5, 1 + jugador.progreso * self.anios)

    def origen(self, box: int, pos: str) -> tuple[float, float]:
        return box - 0.5, POSICIONES_BOX[pos]

    def sacar_si_fuera(self, bola: dict) -> None:
        if bola["fuera"] or not dentro_pista(bola["x"], bola["y"]):
            bola.update(fuera=True, x=None, y=None, encima=False, sobre=None)

    def foto(self) -> list[dict]:
        return [{"id": b["id"], "x": None if b["fuera"] else round(b["x"], 2),
                 "y": None if b["fuera"] else round(b["y"], 2), "fuera": b["fuera"],
                 "encima": bool(b.get("encima")) and not b["fuera"]} for b in self.bolas]

    def bolas_en_paso(self, ox: float, oy: float, tx: float, ty: float, excluir=()) -> list[dict]:
        """Bolas que tapan la línea recta entre el origen del tiro y (tx, ty), de cerca a lejos."""
        ux, uy, largo = unitario(tx - ox, ty - oy)
        tapan = []
        for b in self.bolas:
            if b["fuera"] or b["id"] in excluir:
                continue
            t = (b["x"] - ox) * ux + (b["y"] - oy) * uy
            perp = abs((b["x"] - ox) * uy - (b["y"] - oy) * ux)
            if 0 < t < largo - 0.05 and perp < DIAM * 0.95:
                tapan.append((t, b))
        return [b for _, b in sorted(tapan, key=lambda par: par[0])]

    # -- física -------------------------------------------------------------
    def rodar(self, bola: dict, ux: float, uy: float, recorrido: float, prof: int = 0) -> None:
        """Hace rodar ``bola`` ``recorrido`` metros en la dirección (ux, uy), con choques en cadena.

        La primera bola que toca sale en la dirección del choque con parte del recorrido que
        quedaba (más cuanto más de frente); la que rueda sigue por la tangente con lo que sobra.
        """
        # Si alguien estaba apoyado encima de esta bola, se cae al moverla.
        for o in self.bolas:
            if o.get("sobre") == bola["id"] and not o["fuera"]:
                ang = self.rng.uniform(0, 2 * math.pi)
                o.update(x=o["x"] + 0.09 * math.cos(ang), y=o["y"] + 0.09 * math.sin(ang), encima=False, sobre=None)
                self.sacar_si_fuera(o)
        bola["encima"], bola["sobre"] = False, None
        if recorrido <= 0.005:
            return
        x0, y0 = bola["x"], bola["y"]
        choque = None
        for o in self.bolas:
            if o is bola or o["fuera"]:
                continue
            cx, cy = o["x"] - x0, o["y"] - y0
            t = cx * ux + cy * uy
            if t <= 0:
                continue
            perp2 = cx * cx + cy * cy - t * t
            if perp2 >= DIAM * DIAM:
                continue
            tc = t - math.sqrt(DIAM * DIAM - perp2)
            if -1e-9 <= tc < recorrido and (choque is None or tc < choque[0]):
                choque = (tc, o)
        if choque is None or prof >= 6:
            bola["x"], bola["y"] = x0 + ux * recorrido, y0 + uy * recorrido
            self.sacar_si_fuera(bola)
            return
        tc, otra = choque
        px, py = x0 + ux * tc, y0 + uy * tc
        bola["x"], bola["y"] = px, py
        nx, ny, _ = unitario(otra["x"] - px, otra["y"] - py)
        cos = max(0.0, ux * nx + uy * ny)
        resto = recorrido - tc
        factor = 1.2 if otra["id"] == "B" else 1.0           # la blanca pesa menos
        self.rodar(otra, nx, ny, resto * cos * cos * 0.75 * factor, prof + 1)
        tx, ty = ux - cos * nx, uy - cos * ny
        tx, ty, nt = unitario(tx, ty)
        sigue = resto * (1 - cos * cos) * 0.5 + resto * cos * cos * 0.04
        if nt > 1e-6 and sigue > 0.005 and not bola["fuera"]:
            self.rodar(bola, tx, ty, sigue, prof + 1)
        self.sacar_si_fuera(bola)

    def caer(self, bola: dict, x: float, y: float, ux: float, uy: float) -> None:
        """Bola aérea: cae en (x, y) sin tocar nada antes; si cae sobre otra, la empuja o se queda encima."""
        bola["x"], bola["y"] = x, y
        if not dentro_pista(x, y):
            self.sacar_si_fuera(bola)
            return
        cerca = sorted(((distancia(bola, o), o) for o in self.bolas
                        if o is not bola and not o["fuera"]), key=lambda par: par[0])
        if cerca and cerca[0][0] < DIAM:
            d, otra = cerca[0]
            if otra["id"] != "B" and d < 0.06 and self.rng.random() < 0.4:
                bola.update(encima=True, sobre=otra["id"])      # se queda apoyada encima
                return
            nx, ny, _ = unitario(otra["x"] - x, otra["y"] - y)
            self.rodar(otra, nx, ny, DIAM - d + self.rng.uniform(0.03, 0.3))
        self.rodar(bola, ux, uy, self.rng.uniform(0.02, 0.15))

    def separar(self) -> None:
        """Deshace solapes que hayan quedado tras los choques (salvo bolas apoyadas encima de otra)."""
        for _ in range(25):
            movida = False
            en_pista = [b for b in self.bolas if not b["fuera"]]
            for i, a in enumerate(en_pista):
                for b in en_pista[i + 1:]:
                    if a.get("sobre") == b["id"] or b.get("sobre") == a["id"] or a["fuera"] or b["fuera"]:
                        continue
                    d = distancia(a, b)
                    if d < DIAM - 0.002:
                        mueve, fija = (a, b) if b["id"] == "B" else (b, a)
                        ux, uy, _ = unitario(mueve["x"] - fija["x"], mueve["y"] - fija["y"]) if d > 1e-6                             else (1.0, 0.0, 0.0)
                        mueve["x"], mueve["y"] = fija["x"] + ux * (DIAM + 0.003), fija["y"] + uy * (DIAM + 0.003)
                        self.sacar_si_fuera(mueve)
                        movida = True
            if not movida:
                return

    def punto_libre(self, ox: float, oy: float, blanca: dict, excluir: str) -> tuple[float, float] | None:
        """Punto cerca de la blanca al que se puede llegar rodando sin tocar ninguna bola."""
        hx, hy, _ = unitario(ox - blanca["x"], oy - blanca["y"])
        mejor = None
        for r in (0.07, 0.12, 0.18, 0.26, 0.36):
            for k in range(-5, 6):
                ang = math.radians(30 * k)
                rx, ry = hx * math.cos(ang) - hy * math.sin(ang), hx * math.sin(ang) + hy * math.cos(ang)
                px, py = blanca["x"] + rx * r, blanca["y"] + ry * r
                if not dentro_pista(px, py) or en_zona_no_valida(px, py):
                    continue
                if any(not b["fuera"] and b["id"] != excluir and math.hypot(b["x"] - px, b["y"] - py) < DIAM + 0.01
                       for b in self.bolas):
                    continue
                if self.bolas_en_paso(ox, oy, px, py, excluir=(excluir,)):
                    continue
                coste = r + 0.02 * abs(k)            # mejor delante de la blanca que detrás
                if mejor is None or coste < mejor[0]:
                    mejor = (coste, px, py)
            if mejor:
                return mejor[1], mejor[2]
        return None

    def blanca_a_cruz(self) -> None:
        """10.11: blanca fuera o delante de la V durante el parcial -> a la cruz (o justo delante)."""
        blanca = next(b for b in self.bolas if b["id"] == "B")
        if not blanca["fuera"] and not en_zona_no_valida(blanca["x"], blanca["y"]):
            return
        y = CRUZ[1]
        while y > 0 and any(not b["fuera"] and b["id"] != "B" and math.hypot(b["x"] - CRUZ[0], b["y"] - y) < DIAM
                            for b in self.bolas):
            y = round(y - 0.01, 2)
        blanca.update(x=CRUZ[0], y=y, fuera=False, encima=False, sobre=None)

    # -- infracciones (reglamento 16) -----------------------------------------
    def _planificar_infracciones(self) -> list[dict]:
        """~1 de cada 6 parciales tiene una infracción (a veces dos)."""
        rng, res = self.rng, []
        if rng.random() > 0.17:
            return res
        for _ in range(2 if rng.random() < 0.15 else 1):
            pesos = {box: j.faltas for box, j in self.jug.items()}
            box = rng.choices(list(pesos), weights=list(pesos.values()))[0]
            tipo = rng.choices(["bola", "bola+retirada", "retirada"], weights=[0.55, 0.25, 0.2])[0]
            por_box = 6 // (len(self.boxes) // 2)
            res.append({"box": box, "color": self.boxes[box], "turno": rng.randint(1, por_box), "tipo": tipo})
        return res

    def infraccion_en(self, box: int) -> dict | None:
        lanzadas = sum(1 for l in self.lanzamientos if l["box"] == box and l["id_bola"] != "B")
        for inf in self.infracciones:
            if inf["box"] == box and inf["turno"] == lanzadas + 1 and not inf.get("hecha"):
                inf["hecha"] = True
                return inf
        return None

    # -- lanzamientos ---------------------------------------------------------
    def elegir_pos(self, jugador: Jugador, accion: str) -> str:
        pesos = list(jugador.pos)
        if accion in ("aerea", "salto"):
            pesos[2] += 0.5
        elif accion in ("golpe", "arrastre"):
            pesos[0] += 0.4
        return self.rng.choices(list(POSICIONES_BOX), weights=pesos)[0]

    def registrar(self, box: int, bola: dict, pos: str, llegada: str, retirada: bool = False) -> None:
        jugador = self.jug[box]
        self.lanzamientos.append({
            "id_jugador": self.ids[box], "id_bola": bola["id"], "foto": self.foto(), "box": box,
            "posicion_box": pos, "extremidad": jugador.extremidad, "llegada": llegada, "retirada": retirada,
        })

    def lanzar_blanca(self) -> str:
        """Lanza la blanca (con relanzamientos si no es válida). Devuelve el color que la lanzó primero."""
        rng = self.rng
        box = box_diana(self.modalidad, self.num)
        lado_diana = self.boxes[box]
        for intento in range(3):
            jugador = self.jug[box]
            prof = {"corta": (3.9, 0.35), "media": (5.5, 0.5), "larga": (7.7, 0.5)}[jugador.blanca]
            tx = min(5.4, max(0.6, rng.gauss(3.0, 0.9)))
            ty = rng.gauss(*prof)
            x, y = tx + rng.gauss(0, 0.22), ty + rng.gauss(0, 0.25)
            if intento < 2 and rng.random() < 0.07:           # despiste: corta de más o se pasa
                y += rng.choice([-1, 1]) * rng.uniform(2.3, 3.5)
            valida = dentro_pista(x, y) and not en_zona_no_valida(x, y)
            if intento == 2 and not valida:                    # el tercer intento siempre vale
                x, y = 3.0 + rng.gauss(0, 0.5), 5.0 + rng.gauss(0, 0.6)
                valida = True
            pos = rng.choices(list(POSICIONES_BOX), weights=jugador.pos)[0]
            self.bolas = [b for b in self.bolas if b["id"] != "B"]
            blanca = {"id": "B", "color": "B", "x": x, "y": y, "fuera": False, "encima": False, "sobre": None}
            self.bolas.append(blanca)
            self.sacar_si_fuera(blanca)
            self.registrar(box, blanca, pos, "Normal")
            if valida:
                return lado_diana
            # 10.5: la relanza el lado contrario (siguiente box de ese color).
            otro = CONTRARIO[self.boxes[box]]
            candidatos = sorted(n for n, c in self.boxes.items() if c == otro)
            box = next((n for n in candidatos if n > box), candidatos[0])
        return lado_diana

    def decidir(self, jugador: Jugador, box: int, lado: str) -> tuple[str, dict | None]:
        """Elige la intención del tiro según el estilo y la situación. Devuelve (acción, bola objetivo)."""
        rng, e = self.rng, jugador.estilo
        blanca = self.blanca()
        ox, oy = self.origen(box, "Medio")
        propias, rivales = self.en_juego(lado), self.en_juego(CONTRARIO[lado])
        d_prop, d_riv = self.dist_minima(lado), self.dist_minima(CONTRARIO[lado])
        tapado = bool(self.bolas_en_paso(ox, oy, blanca["x"], blanca["y"], excluir=("B",)))
        margen = self.marcador[lado] - self.marcador[CONTRARIO[lado]]
        pesos: dict[str, float] = {"arrime": 0.35 if tapado else 1.0}
        objetivo_golpe = min(rivales, key=lambda b: distancia(b, blanca)) if rivales else None
        if rivales and d_riv < 0.6:
            golpe = e.agresividad * (3.0 if d_riv < 0.15 else 1.0)
            golpe *= 1.6 if sum(distancia(b, blanca) < 0.3 for b in rivales) > 1 else 1.0
            if margen < 0:
                golpe *= 1 + e.presion * min(3, -margen) / 2
            elif margen > 0:
                golpe *= e.ventaja                    # el conservador no arriesga si va ganando
            if tapado:
                golpe *= 1.3
            pesos["golpe"] = golpe
        if tapado or d_riv < 0.2:
            pesos["aerea"] = e.aereo * (1.5 if tapado else 1.0)
            if tapado and jugador.extremidad != "Canaleta":
                pesos["salto"] = 0.1 + e.aereo * 0.3
        detras = [b for b in propias if b["y"] > blanca["y"] and distancia(b, blanca) < 1.2]
        if detras and d_riv < d_prop:
            pesos["arrastre"] = 0.3 * (1 + e.agresividad)
        delante = [b for b in propias if b["y"] < blanca["y"] and distancia(b, blanca) < 0.8]
        if delante and d_riv < d_prop:
            pesos["empuje"] = 0.25
        accion = rng.choices(list(pesos), weights=list(pesos.values()))[0]
        objetivo = {"golpe": objetivo_golpe, "empuje": min(delante, key=lambda b: distancia(b, blanca)) if delante
                    else None}.get(accion)
        return accion, objetivo

    def lanzar_color(self, box: int, lado: str) -> None:
        rng = self.rng
        jugador = self.jug[box]
        e = jugador.estilo
        self.contador[lado] += 1
        self.restantes[box] -= 1
        bola = {"id": f"{lado}{self.contador[lado]}", "color": lado, "x": None, "y": None,
                "fuera": False, "encima": False, "sobre": None}

        infraccion = self.infraccion_en(box)
        if infraccion:
            if "bola" in infraccion["tipo"]:
                self.pendientes[CONTRARIO[lado]] += 1
            if "retirada" in infraccion["tipo"]:         # 16.1: se retira la bola que se lanza
                bola["fuera"] = True
                self.bolas.append(bola)
                self.registrar(box, bola, rng.choices(list(POSICIONES_BOX), weights=jugador.pos)[0],
                               "Normal", retirada=True)
                return

        accion, objetivo = self.decidir(jugador, box, lado)
        pos = self.elegir_pos(jugador, accion)
        ox, oy = self.origen(box, pos)
        bola["x"], bola["y"] = ox, oy
        self.bolas.append(bola)
        blanca = self.blanca()
        margen = self.marcador[lado] - self.marcador[CONTRARIO[lado]]
        if e.sangre_fria == 1.0:
            nervios = 1.15 if margen <= -2 else 1.0
        else:                                         # remontador: afina perdiendo, se relaja ganando
            nervios = e.sangre_fria if margen < 0 else 2 - e.sangre_fria
        llegada = "Normal"
        precision = self.precision(jugador)

        if accion in ("arrime", "aerea", "salto"):
            # Punto deseado: justo delante de la blanca (o encima de la bola rival, si es aérea).
            if accion == "aerea" and objetivo is None and self.dist_minima(CONTRARIO[lado]) < 0.2 \
                    and rng.random() < 0.5:
                rival = min(self.en_juego(CONTRARIO[lado]), key=lambda b: distancia(b, blanca))
                tx, ty = rival["x"], rival["y"]
            else:
                hx, hy, _ = unitario(ox - blanca["x"], oy - blanca["y"])
                avance = rng.uniform(0.05, 0.18)
                tx, ty = blanca["x"] + hx * avance, blanca["y"] + hy * avance
                if accion == "arrime" and rng.random() < e.bloqueo:
                    # Bloqueo: se queda corta delante de la blanca, en el camino de los boxes rivales.
                    rivales_box = [n for n, c in self.boxes.items() if c != lado]
                    rx = sum(rivales_box) / len(rivales_box) - 0.5
                    hx, hy, _ = unitario(rx - blanca["x"], POSICIONES_BOX["Medio"] - blanca["y"])
                    avance = rng.uniform(0.14, 0.3)
                    tx, ty = blanca["x"] + hx * avance, blanca["y"] + hy * avance
                else:
                    # Los jugadores precisos buscan un hueco libre junto a la blanca; el resto, a veces.
                    listo = e.precision <= 0.1 or rng.random() < 0.55 or (e.ventaja < 1 and margen > 0)
                    if accion != "aerea" and listo:
                        libre = self.punto_libre(ox, oy, blanca, bola["id"])
                        if libre:
                            tx, ty = libre
            ux, uy, largo = unitario(tx - ox, ty - oy)
            sigma = precision * (0.6 + 0.09 * largo) * nervios * (1.15 if accion != "arrime" else 1.0)
            err_l, err_p = rng.gauss(0, sigma), rng.gauss(0, sigma * 0.55)
            if rng.random() < 0.025:                     # error grave: se pasa mucho
                err_l += rng.uniform(2, 5)
            lx, ly = tx + ux * err_l + uy * err_p, ty + uy * err_l - ux * err_p
            if accion == "aerea":
                llegada = "Aérea"
                self.caer(bola, lx, ly, ux, uy)
            elif accion == "salto":
                llegada = "Salto"
                tapan = self.bolas_en_paso(ox, oy, lx, ly, excluir=(bola["id"],))
                if tapan:                                 # bota por encima de la primera bola
                    salto = tapan[0]
                    t = (salto["x"] - ox) * ux + (salto["y"] - oy) * uy + rng.uniform(0.12, 0.3)
                    bola["x"], bola["y"] = ox + ux * t, oy + uy * t
                vx, vy, resto = unitario(lx - bola["x"], ly - bola["y"])
                self.rodar(bola, vx, vy, resto)
            else:
                vx, vy, resto = unitario(lx - ox, ly - oy)
                self.rodar(bola, vx, vy, resto)
        else:
            # Golpe (explosivo), arrastre de la blanca o empuje de una bola propia.
            diana = blanca if accion == "arrastre" else objetivo
            sigma_lat = (precision * 0.55 + 0.02) * nervios
            ux, uy, largo = unitario(diana["x"] - ox, diana["y"] - oy)
            err = rng.gauss(0, sigma_lat)
            ax, ay = diana["x"] + uy * err, diana["y"] - ux * err
            vx, vy, largo = unitario(ax - ox, ay - oy)
            extra = {"golpe": rng.uniform(1.0, 3.2), "arrastre": rng.uniform(0.35, 1.0),
                     "empuje": rng.uniform(0.3, 0.8)}[accion]
            self.rodar(bola, vx, vy, largo + extra)

        # Bola de color que no pasa la V: no vale (queda fuera).
        if not bola["fuera"] and en_zona_no_valida(bola["x"], bola["y"]):
            bola.update(fuera=True, x=None, y=None, encima=False, sobre=None)
        self.separar()
        self.blanca_a_cruz()
        self.separar()
        self.registrar(box, bola, pos, llegada)

    def elegir_box(self, lado: str) -> int:
        """En parejas y equipos, qué integrante lanza: con un problema delante, el más agresivo o aéreo."""
        candidatos = [n for n, c in self.boxes.items() if c == lado and self.restantes[n] > 0]
        if len(candidatos) == 1:
            return candidatos[0]
        blanca = self.blanca()
        problema = self.dist_minima(CONTRARIO[lado]) < min(0.2, self.dist_minima(lado))

        def valor(n: int) -> float:
            e = self.jug[n].estilo
            base = max(e.agresividad * 1.5, e.aereo) if problema else 0.05 / e.precision
            tapado = self.bolas_en_paso(n - 0.5, -1.25, blanca["x"], blanca["y"], excluir=("B",))
            return base * (0.6 if tapado else 1.0) + 0.04 * self.restantes[n] + self.rng.uniform(0, 0.35)
        return max(candidatos, key=valor)

    def jugar(self) -> dict:
        rng = self.rng
        lado_blanca = self.lanzar_blanca()
        primera = True
        while any(self.restantes.values()):
            quedan = {c: sum(self.restantes[n] for n, col in self.boxes.items() if col == c) for c in ("R", "A")}
            if primera:
                lado = lado_blanca
            elif not quedan["R"] or not quedan["A"]:
                lado = "R" if quedan["R"] else "A"
            else:
                dr, da = self.dist_minima("R"), self.dist_minima("A")
                if dr == da or abs(dr - da) < 1e-9:
                    lado = self.ultimo_lado            # equidistantes: repite el último que lanzó
                else:
                    lado = "R" if dr > da else "A"     # lanza el que está más lejos
            if primera:
                box = box_diana(self.modalidad, self.num)
                if self.boxes[box] != lado or not self.restantes[box]:
                    box = self.elegir_box(lado)
                primera = False
            else:
                box = self.elegir_box(lado)
            self.lanzar_color(box, lado)
            self.ultimo_lado = lado

        puntos = puntuacion(self.foto_metros())
        # 16.2: bolas de penalización al final, pista vacía, al cuadro diana.
        orden = []
        for inf in self.infracciones:
            if inf.get("hecha") and "bola" in inf["tipo"]:
                orden.append(CONTRARIO[inf["color"]])
        for color in orden:
            boxes_color = [n for n, c in self.boxes.items() if c == color]
            box = rng.choice(boxes_color)
            dentro = rng.random() < 0.45
            if dentro:
                x, y = CRUZ[0] + rng.uniform(-0.12, 0.12), CRUZ[1] + rng.uniform(-0.12, 0.12)
            elif rng.random() < 0.06:
                x = y = None
            else:
                while True:
                    x, y = CRUZ[0] + rng.gauss(0, 0.3), CRUZ[1] + rng.gauss(0, 0.35)
                    if max(abs(x - CRUZ[0]), abs(y - CRUZ[1])) > 0.15:
                        break
            if x is not None:
                x, y = round(x, 2), round(y, 2)
                puntos[color] += abs(x - CRUZ[0]) < MARGEN_DIANA and abs(y - CRUZ[1]) < MARGEN_DIANA
            self.penalizaciones.append({"id_jugador": self.ids[box], "id_bola": f"{color}{rng.randint(1, 6)}",
                                        "x": x, "y": y})
        return {"lanzamientos": self.lanzamientos, "penalizaciones": self.penalizaciones, "puntos": puntos}

    def foto_metros(self) -> list[dict]:
        return [{"id": b["id"], "color": b["color"], "fuera": b["fuera"],
                 "x": None if b["fuera"] else round(b["x"], 2), "y": None if b["fuera"] else round(b["y"], 2)}
                for b in self.bolas]


# ── Calendario de partidos ──────────────────────────────────────────────────
def calendario(rng: random.Random, n: int) -> list[dict]:
    """Partidos a simular: 2/3 individuales, el resto parejas (BC3/BC4) y equipos (BC1/BC2)."""
    por_club: dict[str, list[Jugador]] = {}
    for j in JUGADORES:
        por_club.setdefault(j.club, []).append(j)
    parejas = {clase: [c for c, js in por_club.items() if sum(j.clase == clase for j in js) >= 2]
               for clase in ("BC3", "BC4")}
    equipos = [c for c, js in por_club.items() if sum(j.clase in ("BC1", "BC2") for j in js) >= 3
               and any(j.clase == "BC1" for j in js)]

    partidos = []
    for i in range(n):
        tipo = rng.choices(["Individual", "Parejas", "Equipos"], weights=[4, 1, 1])[0] if i >= 3 else \
            ["Individual", "Parejas", "Equipos"][i]
        if tipo == "Individual":
            clase = rng.choices(["BC2", "BC1", "BC3", "BC4"], weights=[0.6, 0.13, 0.13, 0.14])[0]
            opciones = [j for j in JUGADORES if j.clase == clase]
            pesos = [3 if j.destacado else 1 for j in opciones]
            a = rng.choices(opciones, weights=pesos)[0]
            resto = [j for j in opciones if j.club != a.club]
            b = rng.choices(resto, weights=[3 if j.destacado else 1 for j in resto])[0]
            lados = ([a], [b])
        elif tipo == "Parejas":
            clase = rng.choice(["BC3", "BC4"])
            c1, c2 = rng.sample(parejas[clase], 2)
            lados = tuple([j for j in por_club[c] if j.clase == clase][:2] for c in (c1, c2))
        else:
            clase = "BC2"
            c1, c2 = rng.sample(equipos, 2)
            lados = tuple([j for j in por_club[c] if j.clase in ("BC1", "BC2")][:3] for c in (c1, c2))

        comp = rng.choices(COMPETICIONES, weights=[c[1] for c in COMPETICIONES])[0]
        nombre_comp, _, ini, fin, rondas = comp
        anio = TEMPORADAS[i % len(TEMPORADAS)]
        ini, fin = ini.replace(year=anio), fin.replace(year=anio)
        fecha = ini + timedelta(days=rng.randint(0, (fin - ini).days))
        partidos.append({"modalidad": tipo, "clase": clase, "lados": lados, "competicion": nombre_comp,
                         "fecha": fecha, "rondas": rondas, "temporada": anio})

    partidos.sort(key=lambda p: p["fecha"])
    jornadas: dict[tuple, int] = {}
    for p in partidos:
        clave = (p["competicion"], p["temporada"])
        jornadas[clave] = jornadas.get(clave, 0) + 1
        k = jornadas[clave]
        if p["competicion"] == "Liga Euskadi":
            ronda = f"Jornada {k}"
        elif p["competicion"] == "Entrenamiento":
            ronda = p["fecha"].strftime("%d/%m")
        else:
            ronda = p["rondas"][min(k - 1, len(p["rondas"]) - 1)]
        p["nombre"] = f"{p['competicion']} {p['temporada']} · {ronda}"
    return partidos


def sorteo_colores(rng: random.Random, lados: tuple[list[Jugador], list[Jugador]]) -> tuple[list, list]:
    """Sorteo: el ganador elige color según su preferencia. Devuelve (lado rojo, lado azul)."""
    ganador, perdedor = (lados[0], lados[1]) if rng.random() < 0.5 else (lados[1], lados[0])
    elige_rojo = rng.random() < ganador[0].rojo
    return (ganador, perdedor) if elige_rojo else (perdedor, ganador)


# ── Programa principal ──────────────────────────────────────────────────────
def crear_partidos_demo(ruta: Path = RUTA_DEMO, n_partidos: int = 72, semilla: int = 7) -> dict:
    ruta = Path(ruta).resolve()
    if ruta == Path(PATH_DB).resolve():
        raise SystemExit("La demo no puede escribirse en la base de datos real (data/boccia.db).")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    for sufijo in ("", "-journal", "-wal", "-shm"):
        Path(f"{ruta}{sufijo}").unlink(missing_ok=True)
    crear_tablas(ruta)

    rng = random.Random(semilla)
    for club in dict.fromkeys(j.club for j in JUGADORES):
        repo.crear_equipo(club, ruta)
    id_club = {e["nombre_equipo"]: e["id_equipo"] for e in repo.listar_equipos(ruta)}
    for j in JUGADORES:
        repo.crear_jugador(j.nombre, id_club[j.club], rng.randint(1975, 2008), ruta=ruta)
    id_jug = {f["nombre_jugador"]: f["id_jugador"] for f in repo.listar_jugadores(ruta)}

    resumen = {"partidos": 0, "parciales": 0, "lanzamientos": 0, "penalizaciones": 0}
    for p in calendario(rng, n_partidos):
        rojos, azules = sorteo_colores(rng, p["lados"])
        id_partido = repo.crear_partido(p["nombre"], id_club[rojos[0].club], id_club[azules[0].club], ruta,
                                        modalidad=p["modalidad"], clase=p["clase"], competicion=p["competicion"],
                                        fecha=p["fecha"].isoformat())
        boxes = MODALIDADES[p["modalidad"]]["boxes"]
        jugadores_box, cola = {}, {"R": list(rojos), "A": list(azules)}
        for n in sorted(boxes):
            jugadores_box[n] = cola[boxes[n]].pop(0)
        ids_box = {n: id_jug[j.nombre] for n, j in jugadores_box.items()}

        marcador = {"R": 0, "A": 0}
        for num in range(1, MODALIDADES[p["modalidad"]]["parciales"] + 1):
            parcial = Parcial(rng, p["modalidad"], num, jugadores_box, ids_box, dict(marcador), p["fecha"])
            res = parcial.jugar()
            repo.guardar_parcial(id_partido, num, res["lanzamientos"], res["penalizaciones"], ruta=ruta)
            for c in ("R", "A"):
                marcador[c] += res["puntos"][c]
            resumen["parciales"] += 1
            resumen["lanzamientos"] += len(res["lanzamientos"])
            resumen["penalizaciones"] += len(res["penalizaciones"])
        resumen["partidos"] += 1
    return resumen


def main() -> None:
    parser = argparse.ArgumentParser(description="Crea una base de datos de demostración con partidos simulados.")
    parser.add_argument("--ruta", type=Path, default=RUTA_DEMO, help="Base de datos a crear (por defecto data/demo.db).")
    parser.add_argument("--partidos", type=int, default=72, help="Número de partidos (por defecto 72).")
    parser.add_argument("--semilla", type=int, default=7, help="Semilla aleatoria (mismos datos con la misma).")
    args = parser.parse_args()
    r = crear_partidos_demo(args.ruta, args.partidos, args.semilla)
    print(f"Demo creada en {Path(args.ruta).resolve()}")
    print(f"{r['partidos']} partidos, {r['parciales']} parciales, {r['lanzamientos']} lanzamientos, "
          f"{r['penalizaciones']} bolas de penalizacion")


if __name__ == "__main__":
    main()
