import streamlit as st

from componentes.base_datos import (
    inicializar_base_datos,
    listar_partidos,
    resumen_partido,
)
from componentes.estilo import aplicar_estilo, cabecera


st.set_page_config(page_title="Análisis · Boccia", page_icon="📊", layout="wide")
aplicar_estilo()
inicializar_base_datos()

with st.container(key="cabecera"):
    st.html(cabecera("Análisis", etiquetas=["Vista preliminar"]))

st.write(
    "Resumen visual de los partidos. Los contadores ya consultan SQLite; "
    "los filtros secundarios y los gráficos son el esqueleto para la siguiente fase."
)

partidos = listar_partidos()
if not partidos:
    st.info("Todavía no hay partidos registrados para analizar.")
    st.page_link(
        "pages/2_Nuevo_partido.py",
        label="Crear un partido",
        icon="🏁",
    )
else:
    partidos_por_id = {partido["id_partido"]: partido for partido in partidos}
    filtro_partido, filtro_equipo, filtro_parcial, filtro_color = st.columns(4)

    with filtro_partido:
        id_partido = st.selectbox(
            "Partido",
            options=list(partidos_por_id),
            format_func=lambda id_: (
                f"{partidos_por_id[id_]['nombre_partido']} · "
                f"{partidos_por_id[id_]['equipo_rojo']} vs "
                f"{partidos_por_id[id_]['equipo_azul']}"
            ),
        )

    partido = partidos_por_id[id_partido]
    resumen = resumen_partido(id_partido)

    with filtro_equipo:
        st.selectbox(
            "Equipo",
            options=["Ambos equipos", partido["equipo_rojo"], partido["equipo_azul"]],
            disabled=True,
            help="Se habilitará al conectar los filtros con las visualizaciones.",
        )
    with filtro_parcial:
        st.selectbox(
            "Parcial",
            options=["Todos los parciales"],
            disabled=True,
            help="Se habilitará al conectar los filtros con las visualizaciones.",
        )
    with filtro_color:
        st.selectbox(
            "Color de bola",
            options=["Todos los colores", "Blanca", "Roja", "Azul"],
            disabled=True,
            help="Se habilitará al conectar los filtros con las visualizaciones.",
        )

    metricas = st.columns(4)
    metricas[0].metric("Partidos registrados", len(partidos))
    metricas[1].metric("Lanzamientos del partido", resumen["lanzamientos"])
    metricas[2].metric("Parciales", resumen["parciales"])
    metricas[3].metric("Jugadores participantes", resumen["jugadores"])

    if not resumen["lanzamientos"]:
        st.info(
            f"«{partido['nombre_partido']}» todavía no tiene lanzamientos "
            "guardados en la base de datos. Los gráficos aparecerán cuando "
            "haya datos registrados."
        )

    st.markdown("### Visualizaciones")
    columna_izquierda, columna_derecha = st.columns(2, gap="large")
    with columna_izquierda:
        with st.container(border=True):
            st.markdown("#### Lanzamientos por color")
            st.caption("Comparativa de bolas blancas, rojas y azules.")
            st.info("Gráfico pendiente de implementar.")
        with st.container(border=True):
            st.markdown("#### Distribución en la pista")
            st.caption("Posiciones de las bolas registradas sobre la pista.")
            st.info("Visualización de posiciones pendiente de implementar.")
    with columna_derecha:
        with st.container(border=True):
            st.markdown("#### Lanzamientos por parcial")
            st.caption("Actividad y secuencia de lanzamientos en cada parcial.")
            st.info("Gráfico pendiente de implementar.")
        with st.container(border=True):
            st.markdown("#### Análisis por box y extremidad")
            st.caption("Distribución según box y extremidad de lanzamiento.")
            st.info("Gráficos pendientes de implementar.")

    with st.container(border=True):
        st.markdown("#### Detalle de lanzamientos")
        st.caption(
            "La tabla mostrará el parcial, jugador, bola, box, posición y "
            "coordenadas registradas."
        )
        st.info("Tabla pendiente de implementar.")