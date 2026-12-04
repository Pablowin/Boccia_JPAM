import datetime
import sqlite3

import streamlit as st

from componentes.base_datos import (
    crear_partido,
    inicializar_base_datos,
    listar_competiciones,
    listar_equipos,
    listar_jugadores,
)
from componentes.estilo import aplicar_estilo, cabecera
from componentes.pista import MODALIDADES


CLASES_POR_MODALIDAD = {
    "Individual": ("BC1", "BC2", "BC3", "BC4"),
    "Parejas": ("BC3", "BC4"),
    "Equipos": ("BC1", "BC2"),
}
COLOR_LADO = {"rojo": "R", "azul": "A"}
# Sugerencias para el tipo de competición (se puede escribir cualquier otra).
COMPETICIONES_BASE = ("Liga", "Campeonato de España", "Copa", "Torneo internacional", "Amistoso",
                      "Entrenamiento")


st.set_page_config(page_title="Nuevo partido · Boccia", page_icon="🏁", layout="wide")
aplicar_estilo()
inicializar_base_datos()

with st.container(key="cabecera"):
    st.html(cabecera("Nuevo partido"))

st.write("Configura el partido y los equipos que competirán en los lados rojo y azul.")

equipos = listar_equipos()
equipos_por_id = {equipo["id_equipo"]: equipo["nombre_equipo"] for equipo in equipos}

if len(equipos) < 2:
    if equipos:
        st.warning("Registra un segundo equipo antes de crear un partido.")
    else:
        st.warning("Antes de crear un partido, registra al menos dos equipos.")
    st.page_link(
        "pages/1_Jugadores.py",
        label="Ir a Jugadores y registrar equipos",
        icon="👤",
    )
else:
    modalidad = st.selectbox("Tipo de partido *", list(MODALIDADES))
    clase = st.selectbox("Clase *", CLASES_POR_MODALIDAD[modalidad])
    nombre_partido = st.text_input(
        "Nombre del partido *",
        placeholder="Ejemplo: Final campeonato",
    )
    col_competicion, col_fecha = st.columns([3, 1])
    with col_competicion:
        competicion = st.selectbox(
            "Competición",
            options=list(dict.fromkeys([*listar_competiciones(), *COMPETICIONES_BASE])),
            index=None,
            accept_new_options=True,
            placeholder="Elige o escribe el tipo de competición...",
            help="Sirve para filtrar el análisis por tipo de competición.",
        )
    with col_fecha:
        fecha = st.date_input("Fecha", value=datetime.date.today(), format="DD/MM/YYYY")

    col_rojo, col_azul = st.columns(2)
    with col_rojo:
        equipo_rojo = st.selectbox(
            "Equipo rojo *",
            options=list(equipos_por_id),
            format_func=equipos_por_id.__getitem__,
            index=None,
            placeholder="Escribe para buscar un equipo...",
        )
    with col_azul:
        equipo_azul = st.selectbox(
            "Equipo azul *",
            options=list(equipos_por_id),
            format_func=equipos_por_id.__getitem__,
            index=None,
            placeholder="Escribe para buscar un equipo...",
        )

    jugadores = listar_jugadores()
    jugadores_por_equipo = {
        id_equipo: [
            jugador for jugador in jugadores if jugador["id_equipo"] == id_equipo
        ]
        for id_equipo in equipos_por_id
    }
    asignaciones: dict[str, list[dict[str, int | str | None]]] = {
        "rojo": [],
        "azul": [],
    }
    # Boxes de cada lado según la modalidad (Individual: 1, Parejas: 2, Equipos: 3).
    boxes_lado = {
        lado: [n for n, c in MODALIDADES[modalidad]["boxes"].items() if c == color]
        for lado, color in COLOR_LADO.items()
    }

    st.markdown("### Integrantes y boxes")
    for lado, id_equipo, columna in (
        ("rojo", equipo_rojo, col_rojo),
        ("azul", equipo_azul, col_azul),
    ):
        with columna:
            st.markdown(f"**Equipo {lado}**")
            if id_equipo is None:
                st.caption("Selecciona el equipo para asignar sus integrantes.")
                continue
            jugadores_lado = jugadores_por_equipo[id_equipo]
            if len(jugadores_lado) < len(boxes_lado[lado]):
                st.warning(
                    f"El equipo {equipos_por_id[id_equipo]} necesita al menos "
                    f"{len(boxes_lado[lado])} jugador(es) registrados para {modalidad.lower()}."
                )
            opciones_jugador = [jugador["id_jugador"] for jugador in jugadores_lado]
            nombres_jugadores = {
                jugador["id_jugador"]: jugador["nombre_jugador"]
                for jugador in jugadores_lado
            }
            for indice, _ in enumerate(boxes_lado[lado], start=1):
                c_jugador, c_box = st.columns([3, 1])
                with c_jugador:
                    id_jugador = st.selectbox(
                        f"Integrante {indice} ({lado})",
                        options=opciones_jugador,
                        format_func=nombres_jugadores.__getitem__,
                        index=None,
                        placeholder="Selecciona un jugador",
                        key=f"jugador_{modalidad}_{lado}_{id_equipo}_{indice}",
                    )
                with c_box:
                    box_seleccionado = st.selectbox(
                        f"Box {indice} ({lado})",
                        options=boxes_lado[lado],
                        index=indice - 1,
                        key=f"box_{modalidad}_{lado}_{indice}",
                    )
                asignaciones[lado].append(
                    {
                        "id_jugador": id_jugador,
                        "nombre_jugador": (
                            nombres_jugadores.get(id_jugador)
                            if id_jugador is not None
                            else None
                        ),
                        "box": box_seleccionado,
                    }
                )

    enviado = st.button(
        "Crear partido",
        type="primary",
        width="stretch",
    )

    if enviado:
        errores = []
        if not nombre_partido.strip():
            errores.append("El nombre del partido es obligatorio.")
        if equipo_rojo is None:
            errores.append("Selecciona el equipo rojo.")
        if equipo_azul is None:
            errores.append("Selecciona el equipo azul.")
        if (
            equipo_rojo is not None
            and equipo_azul is not None
            and equipo_rojo == equipo_azul
        ):
            errores.append("Los equipos rojo y azul deben ser diferentes.")

        for lado in ("rojo", "azul"):
            seleccionados = asignaciones[lado]
            if any(asignacion["id_jugador"] is None for asignacion in seleccionados):
                errores.append(f"Selecciona todos los integrantes del equipo {lado}.")
            ids_jugadores = [
                asignacion["id_jugador"]
                for asignacion in seleccionados
                if asignacion["id_jugador"] is not None
            ]
            if len(ids_jugadores) != len(set(ids_jugadores)):
                errores.append(
                    f"Cada integrante del equipo {lado} debe ser distinto."
                )
            boxes = [asignacion["box"] for asignacion in seleccionados]
            if len(boxes) != len(set(boxes)):
                errores.append(f"Asigna un box distinto a cada integrante {lado}.")

        if errores:
            for error in errores:
                st.error(error)
        else:
            try:
                id_partido = crear_partido(
                    nombre_partido,
                    equipo_rojo,
                    equipo_azul,
                    modalidad=modalidad,
                    clase=clase,
                    competicion=competicion,
                    fecha=fecha.isoformat() if fecha else None,
                )
            except ValueError as error:
                st.error(str(error))
            except sqlite3.IntegrityError:
                st.error(
                    "No se pudo crear el partido: uno de los equipos ya no está "
                    "disponible. Actualiza la página e inténtalo de nuevo."
                )
            else:
                st.session_state["modalidad"] = modalidad
                st.session_state["partido"] = {
                    "parcial": 1,
                    "resultados": [],
                    "nombre": nombre_partido.strip(),
                    "clase": clase,
                    "modalidad": modalidad,
                    "equipo_rojo": equipos_por_id[equipo_rojo],
                    "equipo_azul": equipos_por_id[equipo_azul],
                    "integrantes": asignaciones,
                    "id_partido": id_partido,
                    "jugador_por_box": {
                        asignacion["box"]: asignacion["id_jugador"]
                        for integrantes in asignaciones.values()
                        for asignacion in integrantes
                    },
                }
                st.session_state["registro"] = {
                    "base": [],
                    "trabajo": [],
                    "lanzada": None,
                    "historial": [],
                    "version": (
                        st.session_state.get("registro", {}).get("version", 0) + 1
                    ),
                    "puntos": {"R": 0, "A": 0},
                    "puntos_base": {"R": 0, "A": 0},
                }
                st.session_state["mensaje_inicio_partido"] = (
                    f"Partido «{nombre_partido.strip()}» creado: "
                    f"{equipos_por_id[equipo_rojo]} (rojo) contra "
                    f"{equipos_por_id[equipo_azul]} (azul)."
                )
                st.switch_page("pages/3_Registro_lanzamientos.py")
