"""Registro de lanzamientos sobre la pista.

Mientras se juega, el parcial se guarda en st.session_state; al cerrarlo
(«Siguiente parcial» o «Terminar partido») se guarda en la base de datos.

Reglamento World Boccia 2025-2028 aplicado en la pista:
- 10.11: si la blanca sale del campo (o queda en la zona no válida) durante el
  parcial, se coloca en la cruz (o lo más cerca posible delante de ella).
- 16: las infracciones pueden dar bolas de penalización al contrario, retirar la
  bola lanzada y/o tarjeta amarilla. Las bolas de penalización se lanzan al
  FINAL del parcial, con la pista vacía, al cuadro diana: 1 punto si quedan dentro.
"""

import copy
import math
import sqlite3

import streamlit as st

from componentes.base_datos import guardar_parcial_pista

from componentes.estilo import (NOMBRES, aplicar_estilo, aviso_sin_partido, cabecera, marcador, tabla_secuencia,
                                tarjeta_lanzamiento, tarjeta_penalizacion)
from componentes.pista import (BOLAS_POR_COLOR, CONTRARIO, INFRACCIONES, MODALIDADES, POSICIONES_BOX,
                               TIPOS_LANZAMIENTO, analizar_lanzamiento, bolas_concedidas, box_diana,
                               box_penalizacion_de, boxes_color, boxes_de, en_cuadro_diana, encima_de,
                               pendientes_penalizacion, pista_interactiva, puntos_penalizacion, puntuacion,
                               recolocar_blanca, siguiente_penalizacion, siguientes)

st.set_page_config(page_title="Registro de lanzamientos · Boccia", page_icon="🎯", layout="wide")
aplicar_estilo()

SIN_PUNTOS = {"R": 0, "A": 0}
N_LANZ = 1 + 2 * BOLAS_POR_COLOR
# Lo que se restaura al deshacer un lanzamiento o una penalización confirmados.
CLAVES_DESHACER = ("base", "historial", "puntos_base", "penalizaciones", "fase", "tiros_pen", "puntos_juego")


# ── Estado ──────────────────────────────────────────────────────────────────
def nuevo_parcial(version: int = 0) -> dict:
    """Estado de un parcial.

    - ``fase``: ``"juego"`` (blanca + 12 bolas) o ``"penalizacion"`` (bolas de penalización).
    - ``penalizaciones``: infracciones del parcial (ver ``penalizar``).
    - ``tiros_pen``: bolas de penalización ya lanzadas, con ``dentro`` = puntúa.
    - ``puntos_juego``: resultado del juego al pasar a la fase de penalizaciones.
    """
    return {"base": [], "trabajo": [], "lanzada": None, "historial": [], "version": version,
            "puntos": dict(SIN_PUNTOS), "puntos_base": dict(SIN_PUNTOS),
            "penalizaciones": [], "deshacer": [],
            "fase": "juego", "tiros_pen": [], "puntos_juego": dict(SIN_PUNTOS)}


st.session_state.setdefault("modalidad", "Individual")
st.session_state.setdefault("rejilla", False)
st.session_state.setdefault("partido", {"parcial": 1, "resultados": []})
st.session_state.setdefault("registro", nuevo_parcial())
st.session_state.setdefault("tipo_lanz", TIPOS_LANZAMIENTO[0])
st.session_state.setdefault("pos_box", "Medio")
for _k, _v in nuevo_parcial().items():          # sesiones abiertas con la versión anterior
    st.session_state.registro.setdefault(_k, copy.deepcopy(_v))

# La pista solo se abre con un partido creado en «Nuevo partido» (con su id en la base de
# datos y sus jugadores por box); si no, no habría dónde guardar los lanzamientos.
if not st.session_state.partido.get("id_partido"):
    with st.container(key="cabecera"):
        st.html(cabecera("Registro de lanzamientos"))
    st.html(aviso_sin_partido())
    _, centro, _ = st.columns([1.3, 1, 1.3])
    with centro.container(key="sin_partido_cta"):
        st.page_link("pages/2_Nuevo_partido.py", label="Crear un partido", icon=":material/sports_score:",
                     width="stretch")
    st.stop()


def se_movio(antes: dict | None, ahora: dict) -> bool:
    if antes is None:
        return False
    if antes["fuera"] or ahora["fuera"]:
        return antes["fuera"] != ahora["fuera"]
    return math.hypot(ahora["x"] - antes["x"], ahora["y"] - antes["y"]) > 0.01


def bolas_movidas(reg: dict) -> list[str]:
    """Bolas (distintas de la lanzada) que han cambiado respecto a la última foto confirmada."""
    previas = {b["id"]: b for b in reg["base"]}
    return [b["id"] for b in reg["trabajo"]
            if b["id"] != reg["lanzada"] and se_movio(previas.get(b["id"]), b)]


def guardar_deshacer(reg: dict) -> None:
    reg["deshacer"].append({k: copy.deepcopy(reg[k]) for k in CLAVES_DESHACER})


def en_penalizaciones(reg: dict) -> bool:
    return reg["fase"] == "penalizacion"


def tiro_provisional(bola: dict | None) -> list[dict]:
    """La bola de penalización que está en la pista, como tiro sin confirmar (para el marcador)."""
    if not bola:
        return []
    dentro = not bola["fuera"] and not bola.get("penalizada") and en_cuadro_diana(bola.get("x"), bola.get("y"))
    return [{"color": bola["color"], "dentro": dentro}]


def puntos_con_penalizacion(reg: dict, extra: list[dict] = ()) -> dict:
    """Resultado del parcial: puntos del juego + 1 por bola de penalización en el cuadro diana."""
    pen = puntos_penalizacion(reg["tiros_pen"] + list(extra))
    return {c: reg["puntos_juego"][c] + pen[c] for c in ("R", "A")}


def turno_penalizacion(reg: dict, modalidad: str) -> tuple[str | None, int | None, str | None]:
    """(color, box, bola) de la próxima bola de penalización, o (None, None, None) si no quedan.

    El box y la bola los elige el usuario en el panel (por defecto, el primer box y la bola 1).
    """
    lanzada = next((b for b in reg["trabajo"] if b["id"] == reg["lanzada"]), None)
    color = lanzada["color"] if lanzada else siguiente_penalizacion(reg["penalizaciones"], reg["tiros_pen"])
    if color is None:
        return None, None, None
    box = box_penalizacion_de(modalidad, color, st.session_state.get(f"pen_box_{color}"))
    bola = st.session_state.get(f"pen_bola_{color}") or f"{color}1"
    return color, box, bola


def bola_retirable(reg: dict, color: str) -> str | None:
    """Bola que se puede retirar por una infracción de ``color`` (reglamento 16.1.2: solo la
    que se está lanzando). Si ya se confirmó, vale el último lanzamiento si es de ese color."""
    if reg["lanzada"]:
        lanzada = next((b for b in reg["trabajo"] if b["id"] == reg["lanzada"]), None)
        return reg["lanzada"] if lanzada and lanzada["color"] == color else None
    if not en_penalizaciones(reg) and reg["historial"]:
        ultima = reg["historial"][-1]["bola"]
        if ultima["color"] == color and not ultima.get("penalizada"):
            return ultima["id"]
    return None


# ── Acciones de los botones ─────────────────────────────────────────────────
def integrante_de_lanzamiento(
    partido: dict, modalidad: str, bola: dict | None
) -> dict | None:
    if not bola or not bola.get("box"):
        return None

    color = bola["color"]
    if color == "B":
        color = MODALIDADES[modalidad]["boxes"].get(bola["box"])
    lado = {"R": "rojo", "A": "azul"}.get(color)
    if lado is None:
        return None

    return next(
        (
            integrante
            for integrante in partido.get("integrantes", {}).get(lado, [])
            if integrante.get("box") == bola["box"]
        ),
        None,
    )


def _confirmar(reg: dict) -> None:
    """Pasa el lanzamiento en curso al historial con su análisis (ángulo, paso, tipo)."""
    bola = next(b for b in reg["trabajo"] if b["id"] == reg["lanzada"])
    integrante = integrante_de_lanzamiento(
        st.session_state.partido,
        st.session_state.modalidad,
        bola,
    )
    bola["encima_de"] = encima_de(bola, reg["trabajo"]) if bola.get("encima") else None
    blanca_a_cruz = any(b["id"] == "B" and b.get("recolocada") for b in reg["trabajo"])
    for b in reg["trabajo"]:
        b.pop("recolocada", None)
    reg["historial"].append({
        "orden": len(reg["historial"]) + 1,
        "bola": copy.deepcopy(bola),
        "id_jugador": integrante.get("id_jugador") if integrante else None,
        "nombre_jugador": integrante.get("nombre_jugador") if integrante else None,
        "movidas": bolas_movidas(reg),
        "puntos": dict(reg["puntos"]),
        "tipo": st.session_state.get("tipo_lanz") or TIPOS_LANZAMIENTO[0],
        "blanca_a_cruz": blanca_a_cruz,
        **analizar_lanzamiento(bola, reg["base"], st.session_state.pos_box),   # base = foto justo antes del tiro
        "foto": copy.deepcopy(reg["trabajo"]),
    })
    reg["base"] = copy.deepcopy(reg["trabajo"])
    reg["puntos_base"] = dict(reg["puntos"])
    reg["lanzada"] = None
    reg["version"] += 1
    st.session_state.tipo_lanz = TIPOS_LANZAMIENTO[0]


def _confirmar_penalizacion(reg: dict) -> None:
    """Anota la bola de penalización en curso y la recoge de la pista (16.2.2)."""
    bola = next(b for b in reg["trabajo"] if b["id"] == reg["lanzada"])
    fuera = bool(bola["fuera"]) or bola.get("x") is None
    reg["tiros_pen"].append({
        "color": bola["color"], "box": bola.get("box"), "bola": bola["id"],
        "x": None if fuera else bola["x"], "y": None if fuera else bola["y"], "fuera": fuera,
        "dentro": tiro_provisional(bola)[0]["dentro"], "pos_box": st.session_state.pos_box,
    })
    reg["base"], reg["trabajo"] = [], []
    reg["puntos_base"] = puntos_con_penalizacion(reg)
    reg["puntos"] = dict(reg["puntos_base"])
    reg["lanzada"] = None
    reg["version"] += 1


def siguiente() -> None:
    reg = st.session_state.registro
    if not reg["lanzada"]:
        return
    guardar_deshacer(reg)
    if en_penalizaciones(reg):
        _confirmar_penalizacion(reg)
    else:
        _confirmar(reg)


def cancelar() -> None:
    """Vuelve a la última foto confirmada, sin tocar nada más."""
    reg = st.session_state.registro
    reg["trabajo"] = copy.deepcopy(reg["base"])
    reg["puntos"] = dict(reg["puntos_base"])
    reg["lanzada"] = None
    reg["version"] += 1
    st.session_state.tipo_lanz = TIPOS_LANZAMIENTO[0]


def atras() -> None:
    """Flecha atrás: descarta el lanzamiento en curso o, si no hay, deshace el último confirmado."""
    reg = st.session_state.registro
    if reg["lanzada"] or reg["trabajo"] != reg["base"]:
        cancelar()
        return
    if not reg["deshacer"]:
        return
    reg.update(reg["deshacer"].pop())
    cancelar()


def alternar_encima() -> None:
    """Marca o desmarca que la bola lanzada se ha quedado encima de otra."""
    reg = st.session_state.registro
    bola = next((b for b in reg["trabajo"] if b["id"] == reg["lanzada"]), None)
    if bola:
        bola["encima"] = not bola.get("encima")
        reg["version"] += 1


def penalizar(color: str, tipo: str) -> None:
    """Infracción del lado ``color`` con la sanción ``tipo`` (claves de ``INFRACCIONES``).

    - Bolas de penalización: se suman a las pendientes del contrario y se lanzan al
      final del parcial (``pasar_a_penalizaciones``).
    - Retirada (16.1): la bola que se está lanzando queda fuera, marcada como penalizada.
    - Tarjeta amarilla (16.3): queda anotada; con dos, aviso de descalificación.
    """
    reg = st.session_state.registro
    n_bolas, retira, tarjeta = INFRACCIONES[tipo]
    bola_id = bola_retirable(reg, color) if retira else None
    guardar_deshacer(reg)
    reg["penalizaciones"].append({"orden": len(reg["historial"]) + 1, "fase": reg["fase"], "color": color,
                                  "tipo": tipo, "bolas": n_bolas, "bola": bola_id, "tarjeta": tarjeta})
    if bola_id:
        es_lanzada = bola_id == reg["lanzada"]
        for lista in ([reg["trabajo"]] if es_lanzada else [reg["trabajo"], reg["base"]]):
            for b in lista:
                if b["id"] == bola_id:
                    b.update(fuera=True, x=None, y=None, zona="F", dist=None, penalizada=True)
        if es_lanzada and en_penalizaciones(reg):
            _confirmar_penalizacion(reg)
            return
        reg["puntos"] = puntuacion(reg["trabajo"])
        if es_lanzada:
            _confirmar(reg)
            return
        reg["historial"][-1]["bola"]["penalizada"] = True
        reg["puntos_base"] = puntuacion(reg["base"])
    elif en_penalizaciones(reg):
        reg["puntos"] = puntos_con_penalizacion(
            reg, tiro_provisional(next((b for b in reg["trabajo"] if b["id"] == reg["lanzada"]), None)))
    reg["version"] += 1


def pasar_a_penalizaciones() -> None:
    """Fin del juego del parcial: se apunta el resultado, se vacía la pista y empiezan
    las bolas de penalización (16.2.1, 10.15.2)."""
    reg = st.session_state.registro
    if reg["lanzada"] or en_penalizaciones(reg):
        return
    guardar_deshacer(reg)
    reg["fase"] = "penalizacion"
    reg["puntos_juego"] = dict(reg["puntos_base"])
    reg["base"], reg["trabajo"] = [], []
    reg["puntos"] = dict(reg["puntos_base"])
    reg["version"] += 1


def reiniciar_parcial() -> None:
    st.session_state.registro = nuevo_parcial(st.session_state.registro["version"] + 1)
    st.session_state.tipo_lanz = TIPOS_LANZAMIENTO[0]


def _guardar_parcial() -> bool:
    """Guarda el parcial en curso (resultado y todos sus lanzamientos) y pasa al siguiente.

    Devuelve False si no se ha podido guardar en la base de datos (el parcial sigue abierto).
    """
    partido, reg = st.session_state.partido, st.session_state.registro
    if partido.get("id_partido"):
        try:
            guardar_parcial_pista(partido["id_partido"], partido["parcial"], reg["historial"],
                                  reg["penalizaciones"], reg["tiros_pen"], partido.get("jugador_por_box", {}))
        except (ValueError, sqlite3.Error) as error:
            st.session_state["error_guardado"] = (
                f"No se ha podido guardar el parcial {partido['parcial']}: {error}")
            return False
    else:
        st.session_state["error_guardado"] = (
            "Este partido no se creó desde «Nuevo partido», así que el parcial "
            "no se ha guardado en la base de datos.")
    partido["resultados"].append({
        "parcial": partido["parcial"], **reg["puntos_base"],
        "puntos_juego": dict(reg["puntos_juego"] if en_penalizaciones(reg) else reg["puntos_base"]),
        "lanzamientos": [{k: v for k, v in h.items() if k != "foto"} for h in reg["historial"]],
        "penalizaciones": copy.deepcopy(reg["penalizaciones"]),
        "tiros_pen": copy.deepcopy(reg["tiros_pen"]),
    })
    partido["parcial"] += 1
    reiniciar_parcial()
    return True


def cerrar_parcial() -> None:
    _guardar_parcial()


def terminar_partido() -> None:
    """Termina el partido ahora: guarda el parcial en curso (si tiene lanzamientos) y cierra el marcador."""
    if st.session_state.registro["historial"] and not _guardar_parcial():
        return
    st.session_state.partido["finalizado"] = True
    reiniciar_parcial()


# ── Datos para pintar ───────────────────────────────────────────────────────
partido, reg = st.session_state.partido, st.session_state.registro
modalidad = st.session_state.modalidad
n_parciales = MODALIDADES[modalidad]["parciales"]
terminado = partido["parcial"] > n_parciales or partido.get("finalizado", False)
parcial = min(partido["parcial"], n_parciales)
fase_pen = en_penalizaciones(reg)
color_pen, box_pen, bola_pen = turno_penalizacion(reg, modalidad) if fase_pen else (None, None, None)
# Bolas de penalización que le quedan a cada lado: se ven en su box desde que se conceden
# (marcadas con «P») y se lanzan al final del parcial (16.2). Se recalculan a partir de
# penalizaciones y tiros_pen, así que «Atrás» también las devuelve a su estado anterior.
pendientes = pendientes_penalizacion(reg["penalizaciones"], reg["tiros_pen"])

with st.container(key="cabecera"):
    cab_izq, cab_der = st.columns([4, 1], vertical_alignment="center")
    cab_izq.html(cabecera("Registro de lanzamientos"))
    cab_der.toggle("Rejilla de zonas", key="rejilla")

mensaje_inicio = st.session_state.pop("mensaje_inicio_partido", None)
if mensaje_inicio:
    st.success(mensaje_inicio)
error_guardado = st.session_state.pop("error_guardado", None)
if error_guardado:
    st.error(error_guardado)

if partido.get("nombre"):
    st.markdown(
        f"**{partido['nombre']}** · {partido['modalidad']} {partido['clase']}  \n"
        f"🔴 {partido['equipo_rojo']} · 🔵 {partido['equipo_azul']}"
    )
    filas_integrantes = [
        {
            "Equipo": partido[f"equipo_{lado}"],
            "Integrante": integrante["nombre_jugador"],
            "Box": integrante["box"],
        }
        for lado, integrantes in partido.get("integrantes", {}).items()
        for integrante in integrantes
    ]
    if filas_integrantes:
        st.dataframe(filas_integrantes, hide_index=True, width="stretch")

# Tarjetas amarillas del partido (16.3.2: dos al mismo atleta = descalificación).
tarjetas = {c: sum(1 for p in [*(p for r in partido["resultados"] for p in r.get("penalizaciones", [])),
                               *reg["penalizaciones"]] if p.get("tarjeta") and p["color"] == c)
            for c in ("R", "A")}
for _c, _n in tarjetas.items():
    if _n >= 2:
        st.warning(f"El lado {NOMBRES[_c].lower()} acumula {_n} tarjetas amarillas. Si son del mismo atleta, "
                   "queda descalificado y el partido se pierde (reglamento 16.3.2).", icon=":material/style:")

col_pista, col_panel = st.columns([6, 5], gap="large")

# Última posición usada en cada box (por lanzamiento confirmado), para dibujarla en el box.
pos_boxes = {} if fase_pen else {h["bola"]["box"]: h.get("pos_box") for h in reg["historial"] if h["bola"].get("box")}

with col_pista:
    valor = pista_interactiva(
        base=reg["base"],
        trabajo=reg["trabajo"],
        lanzada=reg["lanzada"],
        boxes=boxes_de(modalidad, partido["parcial"], reg["base"], activo=not terminado,
                       box_penalizacion=(box_pen or 0) if fase_pen else None, pendientes=pendientes,
                       boxes_pen={c: st.session_state.get(f"pen_box_{c}") for c in ("R", "A")}),
        siguientes=siguientes(reg["base"], (color_pen, bola_pen) if fase_pen else None),
        orden=len(reg["historial"]) + 1,
        version=reg["version"],
        rejilla=st.session_state.rejilla,
        pos=st.session_state.pos_box,
        pos_boxes=pos_boxes,
        modo="penalizacion" if fase_pen else "juego",
        key="pista_registro",
    )

# Streamlit devuelve el último valor del componente aunque sea de antes de un
# Siguiente/Cancelar; solo se acepta si es de la versión actual.
if valor and valor.get("version") == reg["version"]:
    reg["trabajo"] = valor["bolas"]
    reg["lanzada"] = valor["lanzada"]
    if fase_pen:
        reg["puntos"] = puntos_con_penalizacion(
            reg, tiro_provisional(next((b for b in reg["trabajo"] if b["id"] == reg["lanzada"]), None)))
    else:
        reg["puntos"] = valor["puntos"]
        # Red de seguridad de la regla 10.11 (la pista ya la aplica al soltar la bola).
        if recolocar_blanca(reg["base"], reg["trabajo"], reg["lanzada"]):
            reg["puntos"] = puntuacion(reg["trabajo"])
            reg["version"] += 1
            st.rerun()

en_juego = bool(reg["trabajo"]) or bool(reg["historial"]) or bool(partido["resultados"])
lanzada = next((b for b in reg["trabajo"] if b["id"] == reg["lanzada"]), None)
n_pendientes = sum(pendientes.values())
if fase_pen:
    completo = not terminado and color_pen is None and not reg["lanzada"]
else:
    completo = not terminado and len(reg["base"]) == N_LANZ and not reg["lanzada"]
blanca_pendiente = not fase_pen and not any(b["color"] == "B" for b in reg["trabajo"])
integrante_lanzamiento = integrante_de_lanzamiento(partido, modalidad, lanzada)
totales = {c: sum(r[c] for r in partido["resultados"]) for c in ("R", "A")}

with col_panel:
    if fase_pen:
        lanzadas_color = {c: sum(h["bola"]["color"] == c for h in reg["historial"]) for c in ("R", "A")}
    else:
        lanzadas_color = {c: sum(b["color"] == c for b in reg["trabajo"]) for c in ("R", "A")}
    st.html(marcador(
        totales=totales,
        provisional=reg["puntos"],
        restantes={c: BOLAS_POR_COLOR - lanzadas_color[c] for c in ("R", "A")},
        parcial=parcial,
        n_parciales=n_parciales,
        lanzamiento=len(reg["historial"]) + 1,
        resultados=partido["resultados"],
        terminado=terminado,
        pendientes=pendientes,
        fase_pen=fase_pen,
        nombre_rojo=partido.get("equipo_rojo"),
        nombre_azul=partido.get("equipo_azul"),
    ))

    with st.container(key="tarjeta_actual"):
        if fase_pen and not terminado:
            st.html(tarjeta_penalizacion(
                color=color_pen,
                n=len(reg["tiros_pen"]) + 1,
                total=len(bolas_concedidas(reg["penalizaciones"])),
                bola=lanzada,
                dentro=bool(tiro_provisional(lanzada) and tiro_provisional(lanzada)[0]["dentro"]),
                puntos_juego=reg["puntos_juego"],
                puntos_pen=puntos_penalizacion(reg["tiros_pen"] + tiro_provisional(lanzada)),
                box=box_pen,
            ))
        else:
            st.html(tarjeta_lanzamiento(
                lanzamiento=len(reg["historial"]) + 1,
                bola=lanzada,
                movidas=bolas_movidas(reg) if lanzada else [],
                puntos=reg["puntos"],
                box_blanca=box_diana(modalidad, partido["parcial"]) if blanca_pendiente else None,
                completo=completo,
                terminado=terminado,
                totales=totales,
                analisis=analizar_lanzamiento(lanzada, reg["base"], st.session_state.pos_box),
                n_lanz=N_LANZ,
                n_pendientes=n_pendientes,
                blanca_a_cruz=any(b["id"] == "B" and b.get("recolocada") for b in reg["trabajo"]),
                jugador=integrante_lanzamiento.get("nombre_jugador") if integrante_lanzamiento else None,
                nombre_rojo=partido.get("equipo_rojo"),
                nombre_azul=partido.get("equipo_azul"),
            ))
        if terminado:
            with st.container(key="sin_partido_cta"):     # mismo estilo dorado que el aviso sin partido
                st.page_link("pages/2_Nuevo_partido.py", label="Nuevo partido", icon=":material/add:",
                             width="stretch")
        else:
            if fase_pen and color_pen:
                # Quién lanza la bola de penalización y cuál de sus 6 bolas (16.2.2).
                s1, s2 = st.columns([2, 3], vertical_alignment="bottom")
                s1.selectbox(f"Box ({NOMBRES[color_pen].lower()})", boxes_color(modalidad, color_pen),
                             key=f"pen_box_{color_pen}", disabled=lanzada is not None,
                             format_func=lambda n: f"Box {n}")
                s2.segmented_control("Bola de penalización", [f"{color_pen}{i}" for i in range(1, 7)],
                                     key=f"pen_bola_{color_pen}", default=f"{color_pen}1", required=True,
                                     disabled=lanzada is not None,
                                     help="El competidor elige cualquiera de sus seis bolas de color.")
            st.segmented_control("Posición en el box", list(POSICIONES_BOX), key="pos_box", required=True,
                                 help="Desde dónde lanza el atleta dentro de su box. Se guarda con cada "
                                      "lanzamiento y cambia el ángulo y el paso a la blanca.")
            if lanzada and not fase_pen:
                t1, t2 = st.columns([3, 2], vertical_alignment="bottom")
                t1.segmented_control("Tipo de lanzamiento", TIPOS_LANZAMIENTO, key="tipo_lanz", required=True,
                                     help="Normal: rodada. Salto: la bola bota antes de llegar. "
                                          "Aérea: va por el aire hasta la zona de destino.")
                t2.button("Encima de otra bola", icon=":material/layers:", width="stretch",
                          type="primary" if lanzada.get("encima") else "secondary", on_click=alternar_encima,
                          help="Marca que la bola se ha quedado apoyada sobre otra. Colócala sobre ella.")

            b1, b2, b3 = st.columns([1.4, 1, 1.5])
            b1.button("Siguiente", type="primary", icon=":material/arrow_forward:", width="stretch",
                      on_click=siguiente, disabled=lanzada is None)
            hay_cambios = bool(reg["lanzada"]) or reg["trabajo"] != reg["base"]
            b2.button("Atrás", icon=":material/arrow_back:", width="stretch", on_click=atras,
                      disabled=not hay_cambios and not reg["deshacer"],
                      help="Descarta el lanzamiento en curso; si no hay, deshace el último confirmado.")

            with b3.popover("Penalización", icon=":material/gavel:", width="stretch", disabled=terminado):
                v = f'{reg["version"]}_{reg["lanzada"]}'     # los valores por defecto siguen a la bola lanzada
                color_def = lanzada["color"] if lanzada and lanzada["color"] in ("R", "A") else "R"
                pen_color = st.segmented_control("Lado que comete la infracción", ["R", "A"], default=color_def,
                                                 required=True, format_func=lambda c: NOMBRES[c],
                                                 key=f"pen_color_{v}")
                retirable = bola_retirable(reg, pen_color)
                tipos = [t for t, (_, retira, _) in INFRACCIONES.items() if retirable or not retira]
                pen_tipo = st.radio("Sanción (reglamento 16)", tipos, key=f"pen_tipo_{v}_{pen_color}")
                n_bolas, retira, tarjeta = INFRACCIONES[pen_tipo]
                notas = []
                if n_bolas:
                    notas.append(f"+{n_bolas} bola de penalización para el lado "
                                 f"{NOMBRES[CONTRARIO[pen_color]].lower()}: se lanza al final del parcial, "
                                 "con la pista vacía, al cuadro diana (16.2).")
                if retira:
                    notas.append(f"Se retira la bola {retirable}: queda fuera como bola perdida (16.1).")
                elif not retirable:
                    notas.append("La retirada solo se aplica a la bola que se está lanzando (16.1.2).")
                if tarjeta:
                    notas.append(f"Tarjeta amarilla al lado {NOMBRES[pen_color].lower()} (16.3).")
                st.caption(" ".join(notas))
                st.button("Aplicar penalización", type="primary", icon=":material/gavel:", width="stretch",
                          on_click=penalizar, args=(pen_color, pen_tipo))

            if not fase_pen and n_pendientes:
                # Paso del flujo (se puede deshacer con «Atrás»): se queda en el panel.
                st.button(f"Bolas de penalización ({n_pendientes})", key="btn_penalizaciones",
                          icon=":material/sports_score:", width="stretch",
                          type="primary" if completo else "secondary", on_click=pasar_a_penalizaciones,
                          disabled=bool(reg["lanzada"]) or not reg["historial"],
                          help="Termina el juego del parcial, vacía la pista y lanza las bolas de "
                               "penalización al cuadro diana (reglamento 16.2).")

# Secuencia del parcial: ancho completo y tipografía grande.
if not terminado:
    with st.container(key="tarjeta_secuencia"):
        st.html(tabla_secuencia(reg["historial"], reg["penalizaciones"], reg["tiros_pen"]))

    # «Siguiente parcial» va aquí abajo, lejos de «Siguiente», y pide confirmación:
    # guarda el parcial en la base de datos y no se puede deshacer.
    a0, a1, a2, a3, _ = st.columns([1.3, 1.2, 1, 1, 1.5], vertical_alignment="center")
    puede_cerrar = not reg["lanzada"] and bool(reg["historial"]) and not (fase_pen and n_pendientes > 0)
    if fase_pen and n_pendientes:
        ayuda_cerrar = "Lanza antes las bolas de penalización que quedan."
    elif not fase_pen and n_pendientes:
        ayuda_cerrar = "Quedan bolas de penalización: lánzalas antes con el botón del panel."
    else:
        ayuda_cerrar = "Guarda este parcial en la base de datos y pasa al siguiente (pide confirmación)."
    with a0.popover("Siguiente parcial", icon=":material/skip_next:", width="stretch", key="pop_sig_parcial",
                    disabled=not puede_cerrar or bool(n_pendientes), help=ayuda_cerrar):
        st.markdown(f"**¿Cerrar el parcial {parcial}?**")
        st.caption(f"Resultado: rojo {reg['puntos_base']['R']} – {reg['puntos_base']['A']} azul. "
                   "Se guarda en la base de datos y ya no se puede deshacer.")
        st.button(f"Sí, guardar y pasar al parcial {parcial + 1}" if parcial < n_parciales
                  else "Sí, guardar el último parcial", key="btn_sig_parcial", type="primary",
                  icon=":material/check:", width="stretch", on_click=cerrar_parcial)
    a1.button("Terminar partido", key="btn_terminar", icon=":material/sports_score:", type="secondary",
              width="stretch", on_click=terminar_partido, disabled=not (partido["resultados"] or reg["historial"]),
              help="Cierra el partido ahora, guarda el parcial en curso y muestra el ganador.")
    a2.button("Reiniciar parcial", icon=":material/restart_alt:", type="tertiary", on_click=reiniciar_parcial)
    a3.page_link("pages/2_Nuevo_partido.py", label="Nuevo partido", icon=":material/add_circle:")
