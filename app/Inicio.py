import sqlite3

import streamlit as st

from componentes.base_datos import inicializar_base_datos, listar_equipos, listar_jugadores, listar_partidos
from componentes.estilo import aplicar_estilo, cabecera, contadores, cuerpo_tarjeta, estilo_inicio, titulo_seccion
from componentes.portada import CSS_GUIA, banda, guia_crear, guia_parcial, guia_pista


def _contar_bd() -> list[tuple[str, str]]:
    """Equipos, jugadores y partidos guardados (guiones si la base de datos no responde)."""
    try:
        inicializar_base_datos()
        return [(str(len(listar_equipos())), "Equipos"), (str(len(listar_jugadores())), "Jugadores"),
                (str(len(listar_partidos())), "Partidos")]
    except (sqlite3.Error, OSError):
        return [("—", "Equipos"), ("—", "Jugadores"), ("—", "Partidos")]


def _partido_en_curso() -> str | None:
    """Partido creado desde «Nuevo partido» y sin terminar (el único con el que se abre la pista)."""
    partido = st.session_state.get("partido") or {}
    if not partido.get("id_partido") or partido.get("finalizado"):
        return None
    return f'{partido["nombre"]} · parcial {partido.get("parcial", 1)}'


def _tarjeta(clave: str, pagina: str, icono: str, titulo: str, texto: str, tono: int, boton: str,
             deshabilitada: bool = False) -> None:
    with st.container(key=f"tarjeta_ini_{clave}"):
        st.html(cuerpo_tarjeta(icono, titulo, texto, tono))
        st.page_link(pagina, label=boton, icon=":material/lock:" if deshabilitada else ":material/arrow_forward:",
                     icon_position="right", width="stretch", disabled=deshabilitada)


def mostrar_inicio() -> None:
    st.set_page_config(
        page_title="Boccia JPAM",
        page_icon="🎯",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    aplicar_estilo()
    estilo_inicio()
    st.html(CSS_GUIA)
    st.sidebar.title("Boccia JPAM")
    st.sidebar.caption("Registro y análisis de partidos")

    en_curso = _partido_en_curso()
    with st.container(key="cabecera"):
        st.html(cabecera("Inicio", etiquetas=["Registro y análisis de partidos"]))
    st.html(banda())

    # Accesos directos: continuar el partido en curso (si lo hay) o empezar uno nuevo.
    with st.container(key="inicio_cta"):
        c1, c2, _ = st.columns([1, 1, 1.4])
        with c1.container(key="cta_principal"):
            if en_curso:
                st.page_link("pages/3_Registro_lanzamientos.py", label="Continuar el partido",
                             icon=":material/play_arrow:", width="stretch")
            else:
                st.page_link("pages/2_Nuevo_partido.py", label="Empezar un partido",
                             icon=":material/sports_score:", width="stretch")
        with c2:
            if en_curso:
                st.page_link("pages/2_Nuevo_partido.py", label="Nuevo partido", icon=":material/add:",
                             width="stretch")
            else:
                st.page_link("pages/4_Analisis.py", label="Ver análisis", icon=":material/monitoring:",
                             width="stretch")

    st.html(contadores(_contar_bd(), en_curso))

    st.html(titulo_seccion("Partido"))
    p1, p2, p3 = st.columns(3, gap="medium")
    with p1:
        _tarjeta("jugadores", "pages/1_Jugadores.py", "👤", "Jugadores y equipos",
                 "Da de alta los equipos y sus jugadores antes de crear un partido.", 1, "Gestionar jugadores")
    with p2:
        _tarjeta("nuevo", "pages/2_Nuevo_partido.py", "🏁", "Nuevo partido",
                 "Elige modalidad, clase y equipos, y asigna cada jugador a su box.", 2, "Crear partido")
    with p3:
        if en_curso:
            _tarjeta("registro", "pages/3_Registro_lanzamientos.py", "🎯", "Registro de lanzamientos",
                     f"Partido en curso: {en_curso}. Sigue anotando los lanzamientos.", 3, "Continuar registro")
        else:
            # La pista solo se abre con un partido creado: así todo queda guardado con sus jugadores.
            _tarjeta("registro", "pages/3_Registro_lanzamientos.py", "🎯", "Registro de lanzamientos",
                     "Se abre al crear un partido: cada lanzamiento queda guardado con su jugador y box.",
                     3, "Crea antes un partido", deshabilitada=True)

    st.html(titulo_seccion("Consulta"))
    q1, q2 = st.columns(2, gap="medium")
    with q1:
        _tarjeta("analisis", "pages/4_Analisis.py", "📊", "Análisis",
                 "Resultados por parcial, mapas de posiciones y estadísticas de los partidos.", 4, "Ver análisis")
    with q2:
        _tarjeta("reglamento", "pages/5_Reglamento.py", "📖", "Reglamento",
                 "Reglamento oficial World Boccia 2025-2028 en español.", 5, "Leer reglamento")

    st.html(titulo_seccion("Cómo funciona"))
    with st.container(key="como_funciona"):
        t1, t2, t3 = st.tabs(["🏁 Crear un partido", "🎯 La pista interactiva", "⏭️ Durante el parcial"])
        t1.html(guia_crear())
        t2.html(guia_pista())
        t3.html(guia_parcial())


paginas = st.navigation(
    [
        st.Page(mostrar_inicio, title="Inicio", icon="🏠"),
        st.Page("pages/1_Jugadores.py", title="Jugadores", icon="👤"),
        st.Page("pages/2_Nuevo_partido.py", title="Nuevo partido", icon="🏁"),
        st.Page(
            "pages/3_Registro_lanzamientos.py",
            title="Registro de lanzamientos",
            icon="📝",
            visibility="hidden",
        ),
        st.Page("pages/4_Analisis.py", title="Análisis", icon="📊"),
        st.Page("pages/5_Reglamento.py", title="Reglamento", icon="📖"),
    ]
)
paginas.run()
