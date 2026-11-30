import sqlite3

import streamlit as st

from componentes.base_datos import (
    crear_partido,
    inicializar_base_datos,
    listar_equipos,
)
from componentes.estilo import aplicar_estilo, cabecera


st.set_page_config(page_title="Nuevo partido · Boccia", page_icon="🏁", layout="wide")
aplicar_estilo()
inicializar_base_datos()

with st.container(key="cabecera"):
    st.html(cabecera("Nuevo partido"))

st.write("Asigna los equipos que competirán en los lados rojo y azul.")

equipos = listar_equipos()
equipos_por_nombre = {
    equipo["nombre_equipo"]: equipo["id_equipo"] for equipo in equipos
}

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
    with st.form("formulario_partido"):
        nombre_partido = st.text_input(
            "Nombre del partido *",
            placeholder="Ejemplo: Final campeonato",
        )
        col_rojo, col_azul = st.columns(2)
        with col_rojo:
            equipo_rojo = st.selectbox(
                "Equipo rojo *",
                options=list(equipos_por_nombre),
                index=None,
                placeholder="Escribe para buscar un equipo...",
            )
        with col_azul:
            equipo_azul = st.selectbox(
                "Equipo azul *",
                options=list(equipos_por_nombre),
                index=None,
                placeholder="Escribe para buscar un equipo...",
            )
        enviado = st.form_submit_button(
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

        if errores:
            for error in errores:
                st.error(error)
        else:
            try:
                crear_partido(
                    nombre_partido,
                    equipos_por_nombre[equipo_rojo],
                    equipos_por_nombre[equipo_azul],
                )
            except ValueError as error:
                st.error(str(error))
            except sqlite3.IntegrityError:
                st.error(
                    "No se pudo crear el partido: uno de los equipos ya no está "
                    "disponible. Actualiza la página e inténtalo de nuevo."
                )
            else:
                st.success(
                    f"Partido «{nombre_partido.strip()}» creado: "
                    f"{equipo_rojo} (rojo) contra {equipo_azul} (azul)."
                )