"""Métricas del análisis: de la base de datos a un DataFrame con una fila por lanzamiento.

La pista guarda, tras cada lanzamiento, la posición de TODAS las bolas (tabla
``posicion``). Comparando la foto de antes y la de después de cada tiro se
deducen las variables de la «Tabla de categorías y códigos Boccia» que no se
registran a mano:

- 5. Espacio disponible: OT, OPI, OPD, OPID, ONO (bolas en la línea box -> blanca).
- 6. Apoyo de bolas en el espacio: ABS, ABN (bolas junto a la blanca).
- 9A. Tipo de tiro: COL, REF, DES-B, DES-J, COM, INV (fuera) y PEN (retirada).
- 9B. Primer contacto: SC, PP, PR, JAC, SIM.
- 9C. Secuencia de contactos: S0, S1, S2.
- 10. Puntuación del parcial después del lanzamiento (y antes, y su efecto).

Además: situación del parcial y del partido EN ESE MOMENTO (desde el punto de
vista de quien lanza), bolas restantes, resultado final del parcial y del
partido, y el siguiente lanzamiento (propio y del rival) para las secuencias.

Todas las distancias van en metros. Nada de Streamlit aquí: solo pandas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from boccia.codigos import EXTREMIDAD, LLEGADA, POSICION_BOX
from boccia.config import PATH_DB
from boccia.db import repositorio

# ── Parámetros (m) ──────────────────────────────────────────────────────────
ANCHO, LARGO = 6.0, 10.0
CRUZ = (3.0, 5.0)
RADIO = 0.0425                    # bola reglamentaria: ~8,5 cm de diámetro
DIAMETRO = 2 * RADIO
LADO_DIANA = 0.35                 # cuadro diana de las bolas de penalización (16.2.1)
BOLAS_POR_COLOR = 6
# Profundidad del lanzador dentro del box (y < 0). Mismos valores que POSICIONES_BOX de la pista.
Y_POSICION_BOX = {"Delante": -0.42, "Medio": -1.25, "Atrás": -2.08}

UMBRAL_TOQUE = 0.02               # una bola que se mueve más de esto ha sido tocada
UMBRAL_RELEVANTE = 0.10           # desplazamiento «relevante» (tabla de códigos, 9A)
DESPLAZAMIENTO_FUERA = 1.0        # cuánto cuenta una bola sacada de la pista
DIST_CONTACTO = DIAMETRO + 0.02   # la bola lanzada queda pegada a otra = contacto
RADIO_APOYO = 0.40                # bolas a menos de esto de la blanca = apoyo disponible
EN_EL_BLANCO = 0.15               # bola «en el blanco»: a menos de 15 cm de la blanca

# ── Catálogos (orden fijo: el color de cada categoría no cambia al filtrar) ──
TIPOS_TIRO = {
    "COL": "Colocación directa",
    "REF": "Tiro con referencia",
    "DES-B": "Desplazamiento de bola(s)",
    "DES-J": "Desplazamiento del jack",
    "COM": "Acción combinada",
    "INV": "Bola fuera",
    "PEN": "Retirada por penalización",
}
TIPOS_EXPLOSIVOS = ("DES-B", "DES-J", "COM")
CONTACTOS = {"SC": "Sin contacto", "PP": "Primera bola propia", "PR": "Primera bola rival",
             "JAC": "Jack", "SIM": "Contacto simultáneo"}
SECUENCIAS = {"S0": "Sin contacto", "S1": "Contacto único", "S2": "Contacto múltiple"}
ESPACIOS = {"ONO": "No obstaculiza", "OPI": "Parcial izquierda", "OPD": "Parcial derecha",
            "OPID": "Parcial ambos lados", "OT": "Obstaculiza totalmente"}
APOYOS = {"ABS": "Apoyo disponible", "ABN": "Apoyo no disponible"}
SITUACIONES = ("Ganando", "Empatando", "Perdiendo")
EFECTOS = ("Mejora", "Igual", "Empeora")
RESULTADOS = ("Ganado", "Empatado", "Perdido")
NOMBRE_LADO = {"R": "Rojo", "A": "Azul"}
CONTRARIO = {"R": "A", "A": "R"}


@dataclass
class Datos:
    """Todo lo que necesita el panel de análisis."""
    lanzamientos: pd.DataFrame      # una fila por lanzamiento (incluida la blanca)
    partidos: pd.DataFrame          # una fila por partido, con su resultado final
    parciales: pd.DataFrame         # una fila por parcial, con su resultado final
    penalizaciones: pd.DataFrame    # bolas de penalización (16.2)
    posiciones: pd.DataFrame        # todas las fotos de la pista (m)


# ── Geometría y reglas ──────────────────────────────────────────────────────
def zona(x: float | None, y: float | None) -> str:
    """(x, y) en metros -> código de zona de la tabla (p. ej. "2I34"); "F" = fuera."""
    if x is None or y is None or (isinstance(x, float) and math.isnan(x)) \
            or not (0 <= x <= ANCHO and 0 <= y <= LARGO):
        return "F"
    col = min(math.floor(x), int(ANCHO) - 1) + 1
    lado = "I" if x - (col - 1) < 0.5 else "D"
    ini = min(math.floor(y), int(LARGO) - 1)
    return f"{col}{lado}{ini}{ini + 1}"


def en_cuadro_diana(x: float | None, y: float | None) -> bool:
    if x is None or y is None or pd.isna(x) or pd.isna(y):
        return False
    margen = LADO_DIANA / 2 - RADIO
    return abs(x - CRUZ[0]) < margen and abs(y - CRUZ[1]) < margen


def puntuacion(foto: dict[str, tuple]) -> dict[str, int]:
    """Puntos del parcial con la foto ``{id_bola: (x, y)}`` (None = fuera).

    Misma regla que ``puntuacion`` de la pista: puntúa el color más cercano a la
    blanca, una por cada bola más cerca que la mejor del rival; empate = 1 y 1.
    """
    res = {"R": 0, "A": 0}
    blanca = foto.get("B")
    if not blanca or blanca[0] is None:
        return res
    d = [(b[0], math.hypot(p[0] - blanca[0], p[1] - blanca[1]))
         for b, p in foto.items() if b != "B" and p[0] is not None]
    minimo = {c: min((x for col, x in d if col == c), default=math.inf) for c in ("R", "A")}
    dr, da = minimo["R"], minimo["A"]
    if dr == da == math.inf:
        return res
    eps = 0.005
    if abs(dr - da) <= eps:
        for col, x in d:
            if abs(x - dr) <= eps:
                res[col] += 1
        return res
    gana, limite = ("R", da) if dr < da else ("A", dr)
    res[gana] = sum(1 for col, x in d if col == gana and x < limite - eps)
    return res


def _situacion(margen: int) -> str:
    return SITUACIONES[0] if margen > 0 else SITUACIONES[2] if margen < 0 else SITUACIONES[1]


def _resultado(margen: int) -> str:
    return RESULTADOS[0] if margen > 0 else RESULTADOS[2] if margen < 0 else RESULTADOS[1]


def _dist(p, q) -> float:
    return math.hypot(p[0] - q[0], p[1] - q[1])


def _mas_cercana(foto: dict, color: str) -> float:
    """Distancia a la blanca de la bola más cercana de ``color`` (nan si no hay)."""
    blanca = foto.get("B")
    if not blanca or blanca[0] is None:
        return math.nan
    ds = [_dist(p, blanca) for b, p in foto.items() if b[0] == color and b != "B" and p[0] is not None]
    return min(ds) if ds else math.nan


def espacio_disponible(antes: dict, box: int | None, lado: str) -> str | None:
    """5. Espacio disponible: bolas en la línea de tiro hacia la blanca.

    Referencia (tabla de códigos): centro de la línea delantera del box -> blanca.
    Una bola cuyo centro queda a menos de un radio de la recta la tapa entera (OT);
    a menos de un diámetro la tapa en parte, a la izquierda o a la derecha del
    lanzador (OPI / OPD / OPID). Si no, ONO.
    """
    blanca = antes.get("B")
    if box is None or pd.isna(box) or not blanca or blanca[0] is None:
        return None
    ox, oy = float(box) - 0.5, 0.0
    dx, dy = blanca[0] - ox, blanca[1] - oy
    largo = math.hypot(dx, dy)
    if largo < 1e-6:
        return "ONO"
    izq = der = total = False
    for b, p in antes.items():
        if b == "B" or p[0] is None:
            continue
        t = ((p[0] - ox) * dx + (p[1] - oy) * dy) / largo
        if not 0 < t < largo - RADIO:
            continue
        lateral = ((p[0] - ox) * dy - (p[1] - oy) * dx) / largo     # > 0: a la derecha del lanzador
        if abs(lateral) < RADIO:
            total = True
        elif abs(lateral) < DIAMETRO + RADIO:
            der |= lateral > 0
            izq |= lateral < 0
    if total:
        return "OT"
    if izq and der:
        return "OPID"
    return "OPI" if izq else "OPD" if der else "ONO"


def apoyo(antes: dict) -> str | None:
    """6. Apoyo de bolas en el espacio: alguna bola de color a menos de RADIO_APOYO de la blanca."""
    blanca = antes.get("B")
    if not blanca or blanca[0] is None:
        return None
    cerca = any(b != "B" and p[0] is not None and _dist(p, blanca) < RADIO_APOYO for b, p in antes.items())
    return "ABS" if cerca else "ABN"


def _primer_contacto(tocadas: list[str], antes: dict, origen: tuple, final: tuple | None,
                     aerea: bool, lado: str) -> str:
    """9B. Primer elemento contactado, por orden a lo largo de la trayectoria.

    Las bolas tocadas se ordenan por su distancia al punto de salida (o al punto
    de caída si el tiro es aéreo). Si las dos primeras están casi a la vez -> SIM.
    """
    if not tocadas:
        return "SC"
    ref = final if (aerea and final) else origen
    orden = sorted(tocadas, key=lambda b: _dist(antes[b], ref) if antes.get(b) and antes[b][0] is not None
                   else math.inf)
    if len(orden) > 1 and antes.get(orden[1]) and antes[orden[1]][0] is not None \
            and abs(_dist(antes[orden[1]], ref) - _dist(antes[orden[0]], ref)) < RADIO:
        return "SIM"
    primera = orden[0]
    if primera == "B":
        return "JAC"
    return "PP" if primera[0] == lado else "PR"


# ── Carga ───────────────────────────────────────────────────────────────────
def _fotos(posiciones: pd.DataFrame) -> dict[int, dict[str, tuple]]:
    """id_observacion -> {id_bola: (x, y, elevada)} en metros; x e y None si está fuera."""
    fotos: dict[int, dict[str, tuple]] = {}
    for fila in posiciones.itertuples(index=False):
        x = None if pd.isna(fila.x) else fila.x / 100
        y = None if pd.isna(fila.y) else fila.y / 100
        fotos.setdefault(fila.id_observacion, {})[fila.id_bola] = (x, y, bool(fila.elevacion))
    return fotos


def cargar(ruta=PATH_DB) -> Datos:
    """Lee la base de datos y calcula todas las variables del análisis."""
    lanz = pd.DataFrame([dict(f) for f in repositorio.lanzamientos_analisis(ruta)])
    pos = pd.DataFrame([dict(f) for f in repositorio.posiciones_analisis(ruta)])
    partidos = pd.DataFrame([dict(f) for f in repositorio.partidos_analisis(ruta)])
    pen = pd.DataFrame([dict(f) for f in repositorio.listar_penalizaciones(ruta=ruta)])
    if pen.empty:
        pen = pd.DataFrame(columns=["id_partido", "num_parcial", "id_penalizacion", "id_jugador",
                                    "id_bola", "color", "x", "y"])
    pen["x_m"], pen["y_m"] = pen["x"] / 100, pen["y"] / 100
    pen["dentro"] = [en_cuadro_diana(x, y) for x, y in zip(pen["x_m"], pen["y_m"])]
    if pos.empty:
        pos = pd.DataFrame(columns=["id_observacion", "id_bola", "color", "x", "y", "elevacion"])

    if lanz.empty:
        vacio = pd.DataFrame()
        return Datos(vacio, _partidos_vacios(partidos), vacio, pen, pos)

    lanz = _enriquecer(lanz, _fotos(pos), pen)
    parciales = _parciales(lanz, pen)
    lanz = _situaciones(lanz, parciales)
    partidos = _resultado_partidos(partidos, parciales)
    lanz = lanz.merge(partidos[["id_partido", "margen_final_R"]], on="id_partido", how="left")
    signo = lanz["lado"].map({"R": 1, "A": -1})
    lanz["resultado_partido"] = [_resultado(int(m * s)) if pd.notna(m) else None
                                 for m, s in zip(lanz["margen_final_R"], signo)]
    lanz = lanz.drop(columns="margen_final_R")
    lanz = _siguientes(lanz)
    lanz["hover"] = _hover(lanz)
    pos = pos.assign(x_m=pos["x"] / 100, y_m=pos["y"] / 100)
    return Datos(lanz, partidos, parciales, pen, pos)


def _partidos_vacios(partidos: pd.DataFrame) -> pd.DataFrame:
    if partidos.empty:
        return partidos
    return partidos.assign(puntos_R=0, puntos_A=0, margen_final_R=0, ganador=None, jugado=False)


def _enriquecer(lanz: pd.DataFrame, fotos: dict, pen: pd.DataFrame) -> pd.DataFrame:
    """Variables de cada lanzamiento comparando la foto de antes y la de después."""
    lanz = lanz.sort_values(["id_partido", "num_parcial", "id_observacion"]).reset_index(drop=True)
    lanz["posicion_box"] = lanz["posicion_box"].map(POSICION_BOX)
    lanz["extremidad"] = lanz["extremidad"].map(EXTREMIDAD)
    lanz["llegada"] = lanz["llegada"].map(LLEGADA).fillna("Normal")
    lanz["es_blanca"] = lanz["id_bola"].eq("B")
    lanz["orden"] = lanz.groupby("id_parcial").cumcount() + 1
    ultima_blanca = lanz[lanz["es_blanca"]].groupby("id_parcial")["id_observacion"].max()
    lanz["blanca_valida"] = lanz["es_blanca"] & lanz["id_observacion"].eq(lanz["id_parcial"].map(ultima_blanca))

    filas = []
    for _, grupo in lanz.groupby("id_parcial", sort=False):
        antes: dict = {}
        lanzadas = {"R": 0, "A": 0}
        for fila in grupo.itertuples(index=False):
            despues = fotos.get(fila.id_observacion, {})
            filas.append(_variables_tiro(fila, antes, despues, lanzadas))
            if fila.color in lanzadas:
                lanzadas[fila.color] += 1
            antes = despues
    extra = pd.DataFrame(filas, index=lanz.index)
    lanz = pd.concat([lanz, extra], axis=1)
    lanz["explosiva"] = lanz["tipo_tiro"].isin(TIPOS_EXPLOSIVOS)
    lanz["aerea"] = lanz["llegada"].eq("Aérea")
    lanz["en_el_blanco"] = lanz["dist_blanca"].lt(EN_EL_BLANCO) & ~lanz["es_blanca"]
    lanz["lado_nombre"] = lanz["lado"].map(NOMBRE_LADO)
    lanz["rival"] = [r if l == "R" else a for l, r, a in zip(lanz["lado"], lanz["equipo_azul"], lanz["equipo_rojo"])]
    lanz["fecha"] = pd.to_datetime(lanz["fecha"], errors="coerce")
    return lanz


def _variables_tiro(fila, antes: dict, despues: dict, lanzadas: dict) -> dict:
    lado, bola = fila.lado, fila.id_bola
    propio = lanzadas[lado]
    rival = lanzadas[CONTRARIO[lado]]
    final = despues.get(bola, (None, None, False))
    fuera = final[0] is None
    origen = (float(fila.box) - 0.5 if pd.notna(fila.box) else 3.0,
              Y_POSICION_BOX.get(fila.posicion_box, -1.25))

    # Bolas que se han movido (sin contar la lanzada).
    movidas: dict[str, float] = {}
    for b, p in antes.items():
        if b == bola:
            continue
        q = despues.get(b, p)
        if p[0] is None and q[0] is None:
            continue
        if p[0] is None or q[0] is None:
            movidas[b] = DESPLAZAMIENTO_FUERA
        else:
            d = _dist(p, q)
            if d > UMBRAL_TOQUE:
                movidas[b] = d
    relevantes = {b: d for b, d in movidas.items() if d >= UMBRAL_RELEVANTE}
    pegadas = [] if fuera else [b for b, p in antes.items()
                                if b != bola and b not in movidas and p[0] is not None
                                and despues.get(b, p)[0] is not None and _dist(despues[b], final) < DIST_CONTACTO]
    tocadas = list(movidas) + pegadas

    if fila.retirada:
        tipo = "PEN"
    elif fila.color == "B":
        tipo = "INV" if fuera else "COL"
    elif fuera and not relevantes:
        tipo = "INV"
    else:
        jack = "B" in relevantes
        color = any(b != "B" for b in relevantes)
        tipo = "COM" if jack and color else "DES-J" if jack else "DES-B" if color else \
            "REF" if tocadas else "COL"

    pts_antes, pts_despues = puntuacion(antes), puntuacion(despues)
    margen_antes = pts_antes[lado] - pts_antes[CONTRARIO[lado]]
    margen_despues = pts_despues[lado] - pts_despues[CONTRARIO[lado]]
    efecto = margen_despues - margen_antes
    blanca = despues.get("B")
    dist_blanca = (_dist(final, blanca) if not fuera and blanca and blanca[0] is not None
                   and bola != "B" else math.nan)
    mejor_propia_antes = _mas_cercana(antes, lado)
    mejor_propia_despues = _mas_cercana(despues, lado)
    mejor_rival_antes = _mas_cercana(antes, CONTRARIO[lado])
    mejor_rival_despues = _mas_cercana(despues, CONTRARIO[lado])

    return {
        "x": final[0], "y": final[1], "fuera": fuera, "zona": zona(final[0], final[1]),
        "zona_columna": None if fuera else zona(final[0], final[1])[:2],
        "elevada": bool(final[2]),
        "dist_blanca": dist_blanca,
        # Posición final respecto a la blanca (cm): x a la derecha del lanzador, y hacia el fondo.
        "dx": (final[0] - blanca[0]) * 100 if not math.isnan(dist_blanca) else math.nan,
        "dy": (final[1] - blanca[1]) * 100 if not math.isnan(dist_blanca) else math.nan,
        "tipo_tiro": tipo,
        "contacto": "SC" if fila.color == "B" else _primer_contacto(
            tocadas, antes, origen, None if fuera else final, fila.llegada == "Aérea", lado),
        "secuencia": "S0" if not tocadas or fila.color == "B" else "S1" if len(tocadas) == 1 else "S2",
        "bolas_tocadas": len(tocadas),
        "bolas_desplazadas": len(relevantes),
        "jack_desplazado": "B" in relevantes,
        "desplazamiento_total": round(sum(min(d, DESPLAZAMIENTO_FUERA) for d in movidas.values()), 3),
        "rivales_desplazadas": sum(1 for b in relevantes if b != "B" and b[0] != lado),
        "propias_desplazadas": sum(1 for b in relevantes if b != "B" and b[0] == lado),
        "espacio": None if fila.color == "B" else espacio_disponible(antes, fila.box, lado),
        "apoyo": None if fila.color == "B" else apoyo(antes),
        "pts_R_antes": pts_antes["R"], "pts_A_antes": pts_antes["A"],
        "pts_R": pts_despues["R"], "pts_A": pts_despues["A"],
        "puntuacion_codigo": f"P{pts_despues['R']}{pts_despues['A']}",
        "margen_parcial_antes": margen_antes,
        "margen_parcial_despues": margen_despues,
        "efecto": efecto,
        "efecto_txt": EFECTOS[0] if efecto > 0 else EFECTOS[2] if efecto < 0 else EFECTOS[1],
        "situacion_parcial": _situacion(margen_antes),
        "mejora_distancia": (mejor_propia_antes - mejor_propia_despues
                             if not math.isnan(mejor_propia_antes) and not math.isnan(mejor_propia_despues)
                             else math.nan),
        "rival_alejada": (mejor_rival_despues - mejor_rival_antes
                          if not math.isnan(mejor_rival_antes) and not math.isnan(mejor_rival_despues)
                          else math.nan),
        "propias_restantes": BOLAS_POR_COLOR - propio,
        "rival_restantes": BOLAS_POR_COLOR - rival,
    }


def _parciales(lanz: pd.DataFrame, pen: pd.DataFrame) -> pd.DataFrame:
    """Resultado final de cada parcial: última foto del juego + bolas de penalización dentro."""
    ultimo = lanz.sort_values("id_observacion").groupby("id_parcial").tail(1)
    par = ultimo[["id_parcial", "id_partido", "num_parcial", "pts_R", "pts_A"]].rename(
        columns={"pts_R": "juego_R", "pts_A": "juego_A"})
    if not pen.empty:
        dentro = pen[pen["dentro"]].groupby(["id_partido", "num_parcial", "color"]).size().unstack(fill_value=0)
        dentro = dentro.reindex(columns=["R", "A"], fill_value=0).add_prefix("pen_").reset_index()
        par = par.merge(dentro, on=["id_partido", "num_parcial"], how="left")
    for c in ("pen_R", "pen_A"):
        par[c] = par.get(c, 0)
        par[c] = par[c].fillna(0).astype(int)
    par["puntos_R"] = par["juego_R"] + par["pen_R"]
    par["puntos_A"] = par["juego_A"] + par["pen_A"]
    par["margen_R"] = par["puntos_R"] - par["puntos_A"]
    par["ganador"] = par["margen_R"].map(lambda m: "R" if m > 0 else "A" if m < 0 else "E")
    blancas = lanz[lanz["blanca_valida"]].set_index("id_parcial")
    par["lado_blanca"] = par["id_parcial"].map(blancas["lado"])
    par["jugador_blanca"] = par["id_parcial"].map(blancas["nombre_jugador"])
    par["blanca_x"] = par["id_parcial"].map(blancas["x"])
    par["blanca_y"] = par["id_parcial"].map(blancas["y"])
    par = par.sort_values(["id_partido", "num_parcial"]).reset_index(drop=True)
    # Marcador del partido al EMPEZAR cada parcial (parciales anteriores cerrados).
    par["acum_R_previo"] = par.groupby("id_partido")["puntos_R"].cumsum() - par["puntos_R"]
    par["acum_A_previo"] = par.groupby("id_partido")["puntos_A"].cumsum() - par["puntos_A"]
    return par


def _situaciones(lanz: pd.DataFrame, par: pd.DataFrame) -> pd.DataFrame:
    """Situación del partido en el momento del tiro y resultado final del parcial."""
    p = par.set_index("id_parcial")
    signo = lanz["lado"].map({"R": 1, "A": -1})
    previo = (lanz["id_parcial"].map(p["acum_R_previo"]) - lanz["id_parcial"].map(p["acum_A_previo"])) * signo
    lanz["margen_partido_cerrado"] = previo.astype(int)
    # En vivo = parciales cerrados + lo que va del parcial en curso.
    lanz["margen_partido_antes"] = (previo + lanz["margen_parcial_antes"]).astype(int)
    lanz["situacion_partido"] = lanz["margen_partido_antes"].map(_situacion)
    lanz["marcador_partido_antes"] = [
        f"{int(r + pr)}-{int(a + pa)}" for r, a, pr, pa in zip(
            lanz["id_parcial"].map(p["acum_R_previo"]), lanz["id_parcial"].map(p["acum_A_previo"]),
            lanz["pts_R_antes"], lanz["pts_A_antes"])]
    margen_final = lanz["id_parcial"].map(p["margen_R"]) * signo
    lanz["resultado_parcial"] = margen_final.map(lambda m: _resultado(int(m)))
    lanz["parcial_con_blanca"] = lanz["id_parcial"].map(p["lado_blanca"]).eq(lanz["lado"])
    return lanz


def _resultado_partidos(partidos: pd.DataFrame, par: pd.DataFrame) -> pd.DataFrame:
    tot = par.groupby("id_partido")[["puntos_R", "puntos_A"]].sum()
    n = par.groupby("id_partido").size().rename("n_parciales")
    partidos = partidos.merge(tot, left_on="id_partido", right_index=True, how="left") \
        .merge(n, left_on="id_partido", right_index=True, how="left")
    partidos["jugado"] = partidos["n_parciales"].notna()
    partidos[["puntos_R", "puntos_A", "n_parciales"]] = partidos[["puntos_R", "puntos_A", "n_parciales"]] \
        .fillna(0).astype(int)
    partidos["margen_final_R"] = (partidos["puntos_R"] - partidos["puntos_A"]).where(partidos["jugado"])
    partidos["ganador"] = [None if not j else "R" if m > 0 else "A" if m < 0 else "E"
                           for j, m in zip(partidos["jugado"], partidos["margen_final_R"])]
    partidos["fecha"] = pd.to_datetime(partidos["fecha"], errors="coerce")
    return partidos


def _hover(lanz: pd.DataFrame) -> list[str]:
    """Texto del tooltip de cada lanzamiento en los gráficos de pista."""
    textos = []
    for r in lanz.itertuples():
        dist = "" if pd.isna(r.dist_blanca) else f" · a {100 * r.dist_blanca:.0f} cm de la blanca"
        textos.append(
            f"<b>{r.id_bola}</b> · {r.nombre_jugador} ({NOMBRE_LADO[r.lado].lower()}){dist}<br>"
            f"{r.nombre_partido} · parcial {r.num_parcial} · lanzamiento {r.orden}<br>"
            f"{r.tipo_tiro} · {TIPOS_TIRO.get(r.tipo_tiro, '')} · {r.llegada}<br>"
            f"Parcial {r.pts_R}-{r.pts_A} · partido antes {r.marcador_partido_antes} · {r.resultado_parcial}")
    return textos


def _siguientes(lanz: pd.DataFrame) -> pd.DataFrame:
    """Índice del siguiente lanzamiento del parcial: cualquiera, el del rival y el propio."""
    sig_cualquiera, sig_rival, sig_propio = [], [], []
    for _, g in lanz.groupby("id_parcial", sort=False):
        idx, lados = list(g.index), list(g["lado"])
        juego = list(~g["es_blanca"])
        for i in range(len(idx)):
            sig_cualquiera.append(next((idx[j] for j in range(i + 1, len(idx)) if juego[j]), None))
            sig_rival.append(next((idx[j] for j in range(i + 1, len(idx)) if juego[j] and lados[j] != lados[i]),
                                  None))
            sig_propio.append(next((idx[j] for j in range(i + 1, len(idx)) if juego[j] and lados[j] == lados[i]),
                                   None))
    orden = [i for _, g in lanz.groupby("id_parcial", sort=False) for i in g.index]
    serie = lambda v: pd.Series(v, index=orden, dtype="Int64").reindex(lanz.index)
    lanz["sig_cualquiera"] = serie(sig_cualquiera)
    lanz["sig_rival"] = serie(sig_rival)
    lanz["sig_propio"] = serie(sig_propio)
    return lanz


# ── Agregados para los gráficos ─────────────────────────────────────────────
def eleccion_color(partidos: pd.DataFrame, lanz: pd.DataFrame, por: str = "equipo") -> pd.DataFrame:
    """Veces que cada equipo (o jugador) juega con rojo y con azul, y cuánto gana con cada uno.

    En boccia, quien gana el sorteo elige color (reglamento 10.1): rojo lanza la
    blanca en el primer parcial.
    """
    jugados = partidos[partidos["jugado"]]
    if por == "jugador" and not lanz.empty:
        base = lanz[["id_partido", "nombre_jugador", "lado"]].drop_duplicates() \
            .rename(columns={"nombre_jugador": "nombre"})
    else:
        base = pd.concat([
            jugados[["id_partido", "equipo_rojo"]].rename(columns={"equipo_rojo": "nombre"}).assign(lado="R"),
            jugados[["id_partido", "equipo_azul"]].rename(columns={"equipo_azul": "nombre"}).assign(lado="A"),
        ])
    base = base.merge(jugados[["id_partido", "ganador"]], on="id_partido")
    base["gana"] = base["ganador"].eq(base["lado"])
    tabla = base.groupby(["nombre", "lado"]).agg(partidos=("id_partido", "nunique"), ganados=("gana", "sum")) \
        .reset_index()
    total = tabla.groupby("nombre")["partidos"].transform("sum")
    tabla["porcentaje"] = 100 * tabla["partidos"] / total
    tabla["pct_victorias"] = 100 * tabla["ganados"] / tabla["partidos"]
    tabla["lado_nombre"] = tabla["lado"].map(NOMBRE_LADO)
    return tabla


def tabla_siguiente(lanz: pd.DataFrame, disparadores: pd.DataFrame, cual: str = "sig_rival") -> pd.DataFrame:
    """Para cada lanzamiento disparador, el lanzamiento que viene después (``cual``)."""
    idx = disparadores[cual].dropna().astype(int)
    if idx.empty:
        return pd.DataFrame()
    despues = lanz.loc[idx.values].reset_index(drop=True)
    antes = disparadores.loc[idx.index].reset_index(drop=True)
    return pd.concat([antes.add_prefix("d_"), despues], axis=1)


def ratio(a: float, b: float) -> float:
    """a / b sin dividir por cero (nan si b = 0)."""
    return a / b if b else math.nan


# ── Ficha de jugador ────────────────────────────────────────────────────────
@dataclass
class Perfil:
    """Un jugador frente a una referencia (el resto de jugadores u otro jugador).

    Las tablas llevan columnas ``jugador`` y ``ref`` (en %) y ``n_jugador`` / ``n_ref``
    (lanzamientos en los que se basa cada valor; por debajo de ``minimo`` el valor es nan).
    """
    resumen: dict          # métrica -> (jugador, ref)
    repertorio: pd.DataFrame
    riesgo: pd.DataFrame
    eficacia: pd.DataFrame
    lado_preferido: tuple  # (lado, % de sus partidos)


def _tasa(a: pd.DataFrame, b: pd.DataFrame, col: str, orden, indicador, minimo: int,
          nombre=lambda k: k) -> pd.DataFrame:
    filas = []
    for k in orden:
        ga, gb = a[a[col] == k], b[b[col] == k]
        if not len(ga) and not len(gb):
            continue
        filas.append({"cat": nombre(k), "n_jugador": len(ga), "n_ref": len(gb),
                      "jugador": 100 * indicador(ga).mean() if len(ga) >= minimo else math.nan,
                      "ref": 100 * indicador(gb).mean() if len(gb) >= minimo else math.nan})
    return pd.DataFrame(filas, columns=["cat", "n_jugador", "n_ref", "jugador", "ref"]).set_index("cat")


def perfil_jugador(tiros: pd.DataFrame, nombre: str, referencia: str | None = None, minimo: int = 3) -> Perfil:
    """``tiros``: lanzamientos de color ya filtrados, de TODOS los jugadores."""
    a = tiros[tiros["nombre_jugador"] == nombre]
    b = tiros[tiros["nombre_jugador"] == referencia] if referencia else tiros[tiros["nombre_jugador"] != nombre]

    def ganados(t: pd.DataFrame) -> float:
        # Un parcial cuenta una vez por lado (el resultado es del lado, no de cada tiro).
        par = t.drop_duplicates(["id_parcial", "lado"])
        return 100 * par["resultado_parcial"].eq("Ganado").mean() if len(par) else math.nan

    def mediana_cm(t: pd.DataFrame) -> float:
        return 100 * t["dist_blanca"].median() if t["dist_blanca"].notna().any() else math.nan

    def media_pct(t: pd.DataFrame, s: pd.Series) -> float:
        return 100 * s.mean() if len(t) else math.nan

    resumen = {
        "dist": (mediana_cm(a), mediana_cm(b)),
        "mejora": (media_pct(a, a["efecto"].gt(0)), media_pct(b, b["efecto"].gt(0))),
        "explosiva": (media_pct(a, a["explosiva"]), media_pct(b, b["explosiva"])),
        "aerea": (media_pct(a, a["aerea"]), media_pct(b, b["aerea"])),
        "ganados": (ganados(a), ganados(b)),
        "tiros": (len(a), len(b)),
        "parciales": (a["id_parcial"].nunique(), b["id_parcial"].nunique()),
        "partidos": (a["id_partido"].nunique(), b["id_partido"].nunique()),
    }
    repertorio = pd.DataFrame({
        "jugador": 100 * a["tipo_tiro"].value_counts(normalize=True),
        "ref": 100 * b["tipo_tiro"].value_counts(normalize=True),
        "n_jugador": a["tipo_tiro"].value_counts(), "n_ref": b["tipo_tiro"].value_counts(),
    }).reindex([t for t in TIPOS_TIRO if t in set(a["tipo_tiro"]) | set(b["tipo_tiro"])]).fillna(0)
    riesgo = pd.concat([
        _tasa(a, b, "situacion_parcial", SITUACIONES, lambda g: g["explosiva"], minimo,
              lambda k: f"{k} el parcial"),
        _tasa(a, b, "situacion_partido", SITUACIONES, lambda g: g["explosiva"], minimo,
              lambda k: f"{k} el partido"),
    ])
    eficacia = _tasa(a, b, "tipo_tiro", [t for t in TIPOS_TIRO if t not in ("INV", "PEN")],
                     lambda g: g["efecto"].gt(0), minimo)
    lados = a.drop_duplicates("id_partido")["lado"].value_counts(normalize=True)
    lado_preferido = (lados.index[0], 100 * lados.iloc[0]) if len(lados) else (None, math.nan)
    return Perfil(resumen, repertorio, riesgo, eficacia, lado_preferido)


def resumen_blancas(blancas: pd.DataFrame, por: str) -> pd.DataFrame:
    """Una fila por grupo (``por``): nº de blancas, profundidad, lado, zona más repetida y % ganados."""
    d = blancas.dropna(subset=[por])
    if d.empty:
        return pd.DataFrame()
    return d.groupby(por).agg(
        blancas=("id_observacion", "size"),
        profundidad=("y", "mean"),
        izquierda=("x", lambda s: 100 * s.dropna().lt(ANCHO / 2).mean() if s.notna().any() else math.nan),
        zona=("zona", lambda s: s.dropna().mode().iloc[0] if s.notna().any() else ""),
        ganados=("resultado_parcial", lambda s: 100 * s.eq("Ganado").mean()),
    )


def ranking_jugadores(tiros: pd.DataFrame, minimo: int = 10) -> pd.DataFrame:
    """Una fila por jugador (con ``minimo`` tiros de color o más) con sus indicadores principales."""
    if tiros.empty:
        return pd.DataFrame()
    g = tiros.groupby("nombre_jugador")
    r = pd.DataFrame({
        "equipo": g["nombre_equipo"].agg(lambda s: ", ".join(sorted(s.dropna().unique()))),
        "partidos": g["id_partido"].nunique(),
        "tiros": g.size(),
        "dist": 100 * g["dist_blanca"].median(),
        "mejora": 100 * g["efecto"].apply(lambda s: s.gt(0).mean()),
        "explosivas": 100 * g["explosiva"].mean(),
        "aereas": 100 * g["aerea"].mean(),
    })
    # El resultado es del parcial: cuenta una vez por jugador y parcial.
    par = tiros.drop_duplicates(["id_parcial", "nombre_jugador"])
    r["ganados"] = 100 * par.groupby("nombre_jugador")["resultado_parcial"].apply(lambda s: s.eq("Ganado").mean())
    return r[r["tiros"] >= minimo].sort_values("mejora", ascending=False)


def evolucion(tiros: pd.DataFrame, nombre: str, referencia: str | None = None, minimo: int = 5) -> pd.DataFrame:
    """Mediana de distancia a la blanca (cm) de las colocaciones (COL/REF) por trimestre.

    Columnas ``jugador`` / ``ref`` (nan con menos de ``minimo`` tiros en el trimestre) y sus n.
    """
    t = tiros[tiros["tipo_tiro"].isin(["COL", "REF"]) & tiros["fecha"].notna() & tiros["dist_blanca"].notna()]
    if t.empty:
        return pd.DataFrame(columns=["jugador", "n_jugador", "ref", "n_ref"])
    periodo = t["fecha"].dt.to_period("Q")
    es_a = t["nombre_jugador"].eq(nombre)
    es_b = t["nombre_jugador"].eq(referencia) if referencia else ~es_a

    def por_periodo(m: pd.Series) -> tuple[pd.Series, pd.Series]:
        g = t.loc[m, "dist_blanca"].groupby(periodo[m])
        return 100 * g.median(), g.size()

    (ma, na), (mb, nb) = por_periodo(es_a), por_periodo(es_b)
    df = pd.DataFrame({"jugador": ma, "n_jugador": na, "ref": mb, "n_ref": nb}).sort_index()
    df[["n_jugador", "n_ref"]] = df[["n_jugador", "n_ref"]].fillna(0).astype(int)
    df.loc[df["n_jugador"] < minimo, "jugador"] = math.nan
    df.loc[df["n_ref"] < minimo, "ref"] = math.nan
    df = df.dropna(subset=["jugador", "ref"], how="all")
    df.index = [f"{p.year} T{p.quarter}" for p in df.index]
    return df
