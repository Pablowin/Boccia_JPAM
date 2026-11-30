import sqlite3
from datetime import date

import streamlit as st

from componentes.base_datos import (
    actualizar_equipo,
    actualizar_jugador,
    crear_equipo,
    crear_jugador,
    eliminar_equipo,
    eliminar_jugador,
    inicializar_base_datos,
    listar_equipos,
    listar_jugadores,
    obtener_dependencias_equipo,
    obtener_dependencias_jugador,
)
from componentes.estilo import aplicar_estilo, cabecera


def validar_anyo_nacimiento(texto: str) -> tuple[int | None, list[str]]:
    if not texto.strip():
        return None, []

    try:
        anyo = int(texto.strip())
    except ValueError:
        return None, ["El año de nacimiento debe ser un número entero."]

    anyo_actual = date.today().year
    if not 1900 <= anyo <= anyo_actual:
        return None, [f"El año de nacimiento debe estar entre 1900 y {anyo_actual}."]
    return anyo, []


@st.dialog("Confirmar eliminación")
def mostrar_confirmacion_eliminacion(tipo: str, id_registro: int, nombre: str) -> None:
    st.write(f"Registro seleccionado: **{nombre}**.")
    st.warning("Esta acción no se puede deshacer.")

    if tipo == "equipo":
        dependencias = obtener_dependencias_equipo(id_registro)
        jugadores_asociados = dependencias["jugadores"]
        partidos_asociados = dependencias["partidos"]
        if jugadores_asociados or partidos_asociados:
            st.error(
                "No se puede eliminar este equipo mientras tenga registros "
                "dependientes. No se ha eliminado ningún dato."
            )
            if jugadores_asociados:
                st.markdown("**Jugadores asociados:**")
                for jugador in jugadores_asociados:
                    st.text(jugador["nombre_jugador"])
            if partidos_asociados:
                st.markdown("**Partidos asociados:**")
                for partido in partidos_asociados:
                    st.text(f'{partido["nombre_partido"]} ({partido["lado"]})')
            accion = None
        else:
            accion = eliminar_equipo
    else:
        partidos_asociados = obtener_dependencias_jugador(id_registro)
        if partidos_asociados:
            st.error(
                "No se puede eliminar este jugador porque tiene lanzamientos "
                "registrados. No se ha eliminado ningún dato."
            )
            st.markdown("**Partidos con lanzamientos del jugador:**")
            for partido in partidos_asociados:
                st.text(
                    f'{partido["nombre_partido"]}: '
                    f'{partido["lanzamientos"]} lanzamiento(s)'
                )
            accion = None
        else:
            accion = eliminar_jugador

    if accion is None:
        if st.button("Cerrar", key=f"cerrar_borrado_{tipo}_{id_registro}"):
            st.session_state.pop("borrado_pendiente", None)
            st.rerun()
        return

    col_confirmar, col_cancelar = st.columns(2)
    with col_confirmar:
        confirmar = st.button(
            "Sí, eliminar",
            type="primary",
            key=f"confirmar_borrado_{tipo}_{id_registro}",
            width="stretch",
        )
    with col_cancelar:
        cancelar = st.button(
            "Cancelar",
            key=f"cancelar_borrado_{tipo}_{id_registro}",
            width="stretch",
        )

    if cancelar:
        st.session_state.pop("borrado_pendiente", None)
        st.rerun()

    if confirmar:
        try:
            accion(id_registro)
        except ValueError as error:
            st.error(str(error))
        except sqlite3.IntegrityError:
            st.error(
                "No se pudo eliminar porque el registro tiene dependencias. "
                "Actualiza la página e inténtalo de nuevo."
            )
        else:
            st.session_state.pop("borrado_pendiente", None)
            st.session_state.pop(
                "equipo_seleccionado" if tipo == "equipo" else "jugador_seleccionado",
                None,
            )
            st.session_state["mensaje_gestion"] = (
                f"{'Equipo' if tipo == 'equipo' else 'Jugador'} eliminado."
            )
            st.rerun()


st.set_page_config(page_title="Jugadores · Boccia", page_icon="👤", layout="wide")
aplicar_estilo()
inicializar_base_datos()

with st.container(key="cabecera"):
    st.html(cabecera("Jugadores y equipos"))

mensaje_gestion = st.session_state.pop("mensaje_gestion", None)
if mensaje_gestion:
    st.success(mensaje_gestion)

col_equipo, col_jugador = st.columns(2, gap="large")

with col_equipo:
    st.subheader("Registrar equipo")
    with st.form("formulario_equipo"):
        nombre_equipo = st.text_input("Nombre del equipo *")
        equipo_enviado = st.form_submit_button(
            "Registrar equipo",
            type="primary",
            width="stretch",
        )

    if equipo_enviado:
        if not nombre_equipo.strip():
            st.error("No se pudo registrar: indica el nombre del equipo.")
        else:
            try:
                crear_equipo(nombre_equipo)
            except ValueError as error:
                st.error(str(error))
            except sqlite3.IntegrityError:
                st.error("No se pudo registrar el equipo porque ese nombre ya existe.")
            else:
                st.success(f"Equipo «{nombre_equipo.strip()}» registrado.")

equipos = listar_equipos()
equipos_por_nombre = {
    equipo["nombre_equipo"]: equipo["id_equipo"] for equipo in equipos
}

with col_jugador:
    st.subheader("Registrar jugador")
    with st.form("formulario_jugador"):
        nombre_jugador = st.text_input("Nombre del jugador *")
        nombre_seleccionado = st.selectbox(
            "Equipo *",
            options=list(equipos_por_nombre),
            index=None,
            placeholder="Escribe para buscar un equipo...",
            help="Empieza a escribir para filtrar los equipos registrados.",
        )
        anyo_texto = st.text_input(
            "Año de nacimiento (opcional)",
            placeholder="Ejemplo: 2001",
        )
        jugador_enviado = st.form_submit_button(
            "Registrar jugador",
            type="primary",
            width="stretch",
        )

    if jugador_enviado:
        errores = []
        if not nombre_jugador.strip():
            errores.append("El nombre del jugador es obligatorio.")
        if nombre_seleccionado is None:
            errores.append("Selecciona un equipo registrado.")

        anyo_nacimiento, errores_anyo = validar_anyo_nacimiento(anyo_texto)
        errores.extend(errores_anyo)

        if errores:
            for error in errores:
                st.error(error)
        else:
            try:
                crear_jugador(
                    nombre_jugador,
                    equipos_por_nombre[nombre_seleccionado],
                    anyo_nacimiento,
                )
            except sqlite3.IntegrityError:
                st.error(
                    "No se pudo registrar el jugador: el equipo seleccionado "
                    "ya no está disponible. Actualiza la página e inténtalo de nuevo."
                )
            else:
                st.success(f"Jugador «{nombre_jugador.strip()}» registrado.")

st.divider()
st.markdown("## Gestionar registros")

equipos = listar_equipos()
jugadores = listar_jugadores()
equipos_por_id = {equipo["id_equipo"]: equipo for equipo in equipos}
jugadores_por_id = {jugador["id_jugador"]: jugador for jugador in jugadores}
ids_equipos = list(equipos_por_id)
ids_jugadores = list(jugadores_por_id)

selector_equipo, selector_jugador = st.columns(2, gap="large")
with selector_equipo:
    id_equipo_seleccionado = st.selectbox(
        "Equipo que quieres gestionar",
        options=ids_equipos,
        format_func=lambda id_: equipos_por_id[id_]["nombre_equipo"],
        index=0 if ids_equipos else None,
        placeholder="No hay equipos registrados",
        key="equipo_seleccionado",
    )
with selector_jugador:
    id_jugador_seleccionado = st.selectbox(
        "Jugador que quieres gestionar",
        options=ids_jugadores,
        format_func=lambda id_: jugadores_por_id[id_]["nombre_jugador"],
        index=0 if ids_jugadores else None,
        placeholder="No hay jugadores registrados",
        key="jugador_seleccionado",
    )

col_editar_equipo, col_editar_jugador = st.columns(2, gap="large")

with col_editar_equipo:
    st.markdown("### Equipo")
    equipo_actual = equipos_por_id.get(id_equipo_seleccionado)
    if equipo_actual is None:
        st.info("Registra un equipo para poder editarlo.")
    else:
        id_equipo = equipo_actual["id_equipo"]
        with st.form(f"formulario_editar_equipo_{id_equipo}"):
            nuevo_nombre_equipo = st.text_input(
                "Nombre del equipo",
                value=equipo_actual["nombre_equipo"],
                key=f"nombre_editar_equipo_{id_equipo}",
            )
            equipo_editado = st.form_submit_button(
                "Guardar cambios del equipo",
                width="stretch",
            )

        if equipo_editado:
            if not nuevo_nombre_equipo.strip():
                st.error("El nombre del equipo es obligatorio.")
            else:
                try:
                    actualizar_equipo(id_equipo, nuevo_nombre_equipo)
                except ValueError as error:
                    st.error(str(error))
                except sqlite3.IntegrityError:
                    st.error("No se pudo actualizar: ya existe un equipo con ese nombre.")
                else:
                    st.session_state["mensaje_gestion"] = "Equipo actualizado correctamente."
                    st.rerun()

        if st.button(
            "Eliminar equipo",
            key=f"solicitar_borrado_equipo_{id_equipo}",
            width="stretch",
        ):
            st.session_state["borrado_pendiente"] = (
                "equipo",
                id_equipo,
                equipo_actual["nombre_equipo"],
            )
            st.rerun()

    jugador_actual = jugadores_por_id.get(id_jugador_seleccionado)
    if jugador_actual is not None:
        equipo_jugador = equipos_por_id.get(jugador_actual["id_equipo"])
        if equipo_jugador is not None:
            with st.container(border=True):
                st.markdown("**Equipo del jugador seleccionado**")
                st.text(equipo_jugador["nombre_equipo"])

with col_editar_jugador:
    st.markdown("### Jugador")
    jugador_actual = jugadores_por_id.get(id_jugador_seleccionado)
    if jugador_actual is None:
        st.info("Registra un jugador para poder editarlo.")
    elif not equipos:
        st.info("Registra un equipo para poder asignarlo al jugador.")
    else:
        id_jugador = jugador_actual["id_jugador"]
        with st.form(f"formulario_editar_jugador_{id_jugador}"):
            nuevo_nombre_jugador = st.text_input(
                "Nombre del jugador",
                value=jugador_actual["nombre_jugador"],
                key=f"nombre_editar_jugador_{id_jugador}",
            )
            nuevo_id_equipo = st.selectbox(
                "Equipo del jugador",
                options=ids_equipos,
                format_func=lambda id_: equipos_por_id[id_]["nombre_equipo"],
                index=ids_equipos.index(jugador_actual["id_equipo"]),
                key=f"equipo_editar_jugador_{id_jugador}",
            )
            nuevo_anyo_texto = st.text_input(
                "Año de nacimiento (opcional)",
                value=str(jugador_actual["anyo_nacimiento"] or ""),
                key=f"anyo_editar_jugador_{id_jugador}",
            )
            jugador_editado = st.form_submit_button(
                "Guardar cambios del jugador",
                width="stretch",
            )

        if jugador_editado:
            errores = []
            if not nuevo_nombre_jugador.strip():
                errores.append("El nombre del jugador es obligatorio.")
            nuevo_anyo, errores_anyo = validar_anyo_nacimiento(nuevo_anyo_texto)
            errores.extend(errores_anyo)

            if errores:
                for error in errores:
                    st.error(error)
            else:
                try:
                    actualizar_jugador(
                        id_jugador,
                        nuevo_nombre_jugador,
                        nuevo_id_equipo,
                        nuevo_anyo,
                    )
                except ValueError as error:
                    st.error(str(error))
                except sqlite3.IntegrityError:
                    st.error(
                        "No se pudo actualizar: el equipo seleccionado ya no está disponible."
                    )
                else:
                    st.session_state["mensaje_gestion"] = (
                        "Jugador actualizado correctamente."
                    )
                    st.rerun()

    if jugador_actual is not None:
        if st.button(
            "Eliminar jugador",
            key=f"solicitar_borrado_jugador_{jugador_actual['id_jugador']}",
            width="stretch",
        ):
            st.session_state["borrado_pendiente"] = (
                "jugador",
                jugador_actual["id_jugador"],
                jugador_actual["nombre_jugador"],
            )
            st.rerun()

    equipo_actual = equipos_por_id.get(id_equipo_seleccionado)
    if equipo_actual is not None:
        jugadores_del_equipo = [
            jugador
            for jugador in jugadores
            if jugador["id_equipo"] == equipo_actual["id_equipo"]
        ]
        with st.container(border=True):
            st.markdown("**Jugadores del equipo seleccionado**")
            st.caption(equipo_actual["nombre_equipo"])
            if jugadores_del_equipo:
                st.dataframe(
                    [
                        {
                            "Jugador": jugador["nombre_jugador"],
                            "Año de nacimiento": jugador["anyo_nacimiento"] or "—",
                            "Relación": "Equipo seleccionado",
                        }
                        for jugador in jugadores_del_equipo
                    ],
                    hide_index=True,
                    width="stretch",
                )
            else:
                st.info("Este equipo todavía no tiene jugadores asignados.")

borrado_pendiente = st.session_state.get("borrado_pendiente")
if borrado_pendiente:
    mostrar_confirmacion_eliminacion(*borrado_pendiente)