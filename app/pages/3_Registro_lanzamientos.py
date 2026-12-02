"""Registro de lanzamientos sobre la pista.

Mientras se juega, el parcial se guarda en st.session_state; al cerrarlo
(«Siguiente parcial» o «Terminar partido») se guarda en la base de datos.
"""

import copy
import math
import sqlite3

import streamlit as st

from componentes.base_datos import guardar_parcial_pista

from componentes.estilo import (NOMBRES, aplicar_estilo, cabecera, marcador, tabla_secuencia,
                                tarjeta_lanzamiento)
from componentes.pista import (MODALIDADES, POSICIONES_BOX, TIPOS_LANZAMIENTO, analizar_lanzamiento, box_diana,
                               boxes_de, encima_de, pista_interactiva, puntuacion, siguientes, total_bolas)

st.set_page_config(page_title="Registro de lanzamientos · Boccia", page_icon="🎯", layout="wide")
aplicar_estilo()

SIN_PUNTOS = {"R": 0, "A": 0}
CONTRARIO = {"R": "A", "A": "R"}
# Lo que se restaura al deshacer un lanzamiento o una penalización confirmados.
CLAVES_DESHACER = ("base", "historial", "puntos_base", "extra", "penalizaciones")


# ── Estado ──────────────────────────────────────────────────────────────────
def nuevo_parcial(version: int = 0) -> dict:
    return {"base": [], "trabajo": [], "lanzada": None, "historial": [], "version": version,
            "puntos": dict(SIN_PUNTOS), "puntos_base": dict(SIN_PUNTOS),
            "extra": dict(SIN_PUNTOS), "penalizaciones": [], "deshacer": []}


st.session_state.setdefault("modalidad", "Individual")
st.session_state.setdefault("rejilla", False)
st.session_state.setdefault("partido", {"parcial": 1, "resultados": []})
st.session_state.setdefault("registro", nuevo_parcial())
st.session_state.setdefault("tipo_lanz", TIPOS_LANZAMIENTO[0])
st.session_state.setdefault("pos_box", "Medio")
for _k, _v in nuevo_parcial().items():          # sesiones abiertas con la versión anterior
    st.session_state.registro.setdefault(_k, copy.deepcopy(_v))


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


# ── Acciones de los botones ─────────────────────────────────────────────────
def _confirmar(reg: dict) -> None:
    """Pasa el lanzamiento en curso al historial con su análisis (ángulo, paso, tipo)."""
    bola = next(b for b in reg["trabajo"] if b["id"] == reg["lanzada"])
    bola["encima_de"] = encima_de(bola, reg["trabajo"]) if bola.get("encima") else None
    reg["historial"].append({
        "orden": len(reg["historial"]) + 1,
        "bola": copy.deepcopy(bola),
        "movidas": bolas_movidas(reg),
        "puntos": dict(reg["puntos"]),
        "tipo": st.session_state.get("tipo_lanz") or TIPOS_LANZAMIENTO[0],
        **analizar_lanzamiento(bola, reg["base"], st.session_state.pos_box),   # base = foto justo antes del tiro
        "foto": copy.deepcopy(reg["trabajo"]),
    })
    reg["base"] = copy.deepcopy(reg["trabajo"])
    reg["puntos_base"] = dict(reg["puntos"])
    reg["lanzada"] = None
    reg["version"] += 1
    st.session_state.tipo_lanz = TIPOS_LANZAMIENTO[0]


def siguiente() -> None:
    reg = st.session_state.registro
    if not reg["lanzada"]:
        return
    guardar_deshacer(reg)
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


def penalizar(color: str, n_bolas: int, bola_id: str | None) -> None:
    """Penalización a ``color``: el contrario recibe ``n_bolas`` extra y, si se indica,
    la bola ``bola_id`` se retira (queda fuera, marcada como penalizada)."""
    reg = st.session_state.registro
    guardar_deshacer(reg)
    reg["extra"][CONTRARIO[color]] += n_bolas
    reg["penalizaciones"].append({"orden": len(reg["historial"]) + 1, "color": color,
                                  "bolas": n_bolas, "bola": bola_id})
    if bola_id:
        listas = [reg["trabajo"]] if bola_id == reg["lanzada"] else [reg["trabajo"], reg["base"]]
        for lista in listas:
            for b in lista:
                if b["id"] == bola_id:
                    b.update(fuera=True, x=None, y=None, zona="F", dist=None, penalizada=True)
        reg["puntos"] = puntuacion(reg["trabajo"])
        if bola_id == reg["lanzada"]:
            _confirmar(reg)
            return
        reg["puntos_base"] = puntuacion(reg["base"])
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
                                  reg["penalizaciones"], partido.get("jugador_por_box", {}))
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
        "lanzamientos": [{k: v for k, v in h.items() if k != "foto"} for h in reg["historial"]],
        "penalizaciones": copy.deepcopy(reg["penalizaciones"]),
        "extra": dict(reg["extra"]),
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


def nuevo_partido() -> None:
    st.session_state.partido = {"parcial": 1, "resultados": []}
    reiniciar_parcial()


# ── Datos para pintar ───────────────────────────────────────────────────────
partido, reg = st.session_state.partido, st.session_state.registro
modalidad = st.session_state.modalidad
n_parciales = MODALIDADES[modalidad]["parciales"]
terminado = partido["parcial"] > n_parciales or partido.get("finalizado", False)
parcial = min(partido["parcial"], n_parciales)
bolas_color = total_bolas(reg["extra"])
n_lanz = 1 + bolas_color["R"] + bolas_color["A"]

with st.container(key="cabecera"):
    cab_izq, cab_der = st.columns([3, 2], vertical_alignment="center")
    cab_izq.html(cabecera("Registro de lanzamientos"))
    controles = cab_der.container()     # se rellena después de leer la pista (ver abajo)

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
    if partido["modalidad"] == "Equipos":
        filas_integrantes = [
            {
                "Equipo": partido[f"equipo_{lado}"],
                "Integrante": integrante["nombre_jugador"],
                "Box": integrante["box"],
            }
            for lado, integrantes in partido["integrantes"].items()
            for integrante in integrantes
        ]
        st.dataframe(filas_integrantes, hide_index=True, width="stretch")

col_pista, col_panel = st.columns([6, 5], gap="large")

# Última posición usada en cada box (por lanzamiento confirmado), para dibujarla en el box.
pos_boxes = {h["bola"]["box"]: h.get("pos_box") for h in reg["historial"] if h["bola"].get("box")}

with col_pista:
    valor = pista_interactiva(
        base=reg["base"],
        trabajo=reg["trabajo"],
        lanzada=reg["lanzada"],
        boxes=boxes_de(modalidad, partido["parcial"], reg["base"], activo=not terminado, extra=reg["extra"]),
        siguientes=siguientes(reg["base"], reg["extra"]),
        orden=len(reg["historial"]) + 1,
        version=reg["version"],
        rejilla=st.session_state.rejilla,
        pos=st.session_state.pos_box,
        pos_boxes=pos_boxes,
        key="pista_registro",
    )

# Streamlit devuelve el último valor del componente aunque sea de antes de un
# Siguiente/Cancelar; solo se acepta si es de la versión actual.
if valor and valor.get("version") == reg["version"]:
    reg["trabajo"] = valor["bolas"]
    reg["lanzada"] = valor["lanzada"]
    reg["puntos"] = valor["puntos"]

en_juego = bool(reg["trabajo"]) or bool(partido["resultados"])
completo = not terminado and len(reg["base"]) == n_lanz and not reg["lanzada"]
lanzada = next((b for b in reg["trabajo"] if b["id"] == reg["lanzada"]), None)
blanca_pendiente = not any(b["color"] == "B" for b in reg["trabajo"])
totales = {c: sum(r[c] for r in partido["resultados"]) for c in ("R", "A")}
modalidad_fijada = bool(partido.get("nombre")) or en_juego
if partido.get("nombre"):
    ayuda_modalidad = "Se fija al crear el partido"
elif en_juego:
    ayuda_modalidad = "Se fija al empezar el partido"
else:
    ayuda_modalidad = None

with controles:
    c1, c2 = st.columns([3, 2], vertical_alignment="center")
    c1.segmented_control("Modalidad", list(MODALIDADES), key="modalidad", required=True,
                         disabled=modalidad_fijada, label_visibility="collapsed",
                         help=ayuda_modalidad)
    c2.toggle("Rejilla de zonas", key="rejilla")

with col_panel:
    st.html(marcador(
        totales=totales,
        provisional=reg["puntos"],
        restantes={c: bolas_color[c] - sum(b["color"] == c for b in reg["trabajo"]) for c in ("R", "A")},
        parcial=parcial,
        n_parciales=n_parciales,
        lanzamiento=len(reg["historial"]) + 1,
        resultados=partido["resultados"],
        terminado=terminado,
        bolas=bolas_color,
    ))

    with st.container(key="tarjeta_actual"):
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
            n_lanz=n_lanz,
        ))
        if terminado:
            st.button("Nuevo partido", type="primary", icon=":material/add:", width="stretch",
                      on_click=nuevo_partido)
        else:
            st.segmented_control("Posición en el box", list(POSICIONES_BOX), key="pos_box", required=True,
                                 help="Desde dónde lanza el atleta dentro de su box. Se guarda con cada "
                                      "lanzamiento y cambia el ángulo y el paso a la blanca.")
            if lanzada:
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
                pen_color = st.segmented_control("Lado penalizado", ["R", "A"], default=color_def, required=True,
                                                 format_func=lambda c: NOMBRES[c], key=f"pen_color_{v}")
                pen_n = st.segmented_control(f"Bolas extra para el lado {NOMBRES[CONTRARIO[pen_color]].lower()}",
                                             [1, 2], default=1, required=True, key=f"pen_n_{v}")
                candidatas = [b["id"] for b in reg["trabajo"] if b["color"] == pen_color and not b["fuera"]]
                opciones = ["Ninguna"] + candidatas
                por_defecto = reg["lanzada"] if reg["lanzada"] in candidatas else "Ninguna"
                pen_bola = st.selectbox("Bola que se retira (queda fuera como penalización)", opciones,
                                        index=opciones.index(por_defecto), key=f"pen_bola_{v}_{pen_color}")
                st.button("Aplicar penalización", type="primary", icon=":material/gavel:", width="stretch",
                          on_click=penalizar,
                          args=(pen_color, pen_n, None if pen_bola == "Ninguna" else pen_bola))

            if not terminado:
                st.button("Siguiente parcial", key="btn_sig_parcial", icon=":material/skip_next:", width="stretch",
                          type="primary" if completo else "secondary", on_click=cerrar_parcial,
                          disabled=bool(reg["lanzada"]) or not reg["historial"],
                          help="Guarda este parcial con el marcador actual y pasa al siguiente.")

# Secuencia del parcial: ancho completo y tipografía grande.
if not terminado:
    with st.container(key="tarjeta_secuencia"):
        st.html(tabla_secuencia(reg["historial"], reg["penalizaciones"]))

    a1, a2, a3, _ = st.columns([1, 1, 1, 2])
    a1.button("Reiniciar parcial", icon=":material/restart_alt:", type="tertiary", on_click=reiniciar_parcial)
    a2.button("Terminar partido", key="btn_terminar", icon=":material/sports_score:", type="secondary",
              on_click=terminar_partido, disabled=not (partido["resultados"] or reg["historial"]),
              help="Cierra el partido ahora, guarda el parcial en curso y muestra el ganador.")
    a3.button("Nuevo partido", icon=":material/add_circle:", type="tertiary", on_click=nuevo_partido)
