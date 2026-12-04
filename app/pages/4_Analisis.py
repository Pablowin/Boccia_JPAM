"""Panel de análisis de partidos.

Toda la lógica está en src/boccia/analisis: ``metricas`` calcula una fila por
lanzamiento (tipo de tiro, espacio, apoyo, situación del parcial y del partido...)
y ``graficos`` devuelve las figuras. Aquí solo van los filtros y la maquetación.
"""

from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from componentes.base_datos import PATH_DB, inicializar_base_datos
from componentes.estilo import aplicar_estilo, cabecera

from boccia.analisis import graficos as gr
from boccia.analisis import metricas as me
from componentes.analisis_sencillo import mostrar as vista_sencilla  # después de base_datos (src/ en la ruta)

st.set_page_config(page_title="Análisis · Boccia", page_icon="📊", layout="wide")
aplicar_estilo()
inicializar_base_datos()

PATH_DEMO = Path(PATH_DB).parent / "demo.db"
CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"],
          "toImageButtonOptions": {"format": "png", "scale": 2}}

st.html("""
<style>
.st-key-filtros { background:#fff; border:1px solid var(--bx-borde); border-radius:18px; padding:14px 18px 6px;
  box-shadow:0 1px 2px rgba(16,24,40,.04), 0 6px 18px rgba(16,24,40,.05); }
.st-key-filtros [data-testid="stWidgetLabel"] p { font-size:.74rem; font-weight:800; letter-spacing:.08em;
  text-transform:uppercase; color:var(--bx-suave); }
[data-testid="stMetric"] { background:#fff; border:1px solid var(--bx-borde); border-radius:16px; padding:12px 16px;
  box-shadow:0 1px 2px rgba(16,24,40,.04); }
[data-testid="stMetricLabel"] p { font-size:.7rem; font-weight:800; letter-spacing:.04em; text-transform:uppercase;
  color:var(--bx-suave); }
[data-testid="stMetricValue"] { font-weight:800; color:var(--bx-texto); }
.bx-insight { display:flex; gap:12px; align-items:flex-start; background:linear-gradient(135deg,#0F2742,#1B3A63);
  color:#fff; border-radius:16px; padding:14px 18px; margin:2px 0 10px; box-shadow:0 8px 22px rgba(15,39,66,.18); }
.bx-insight b { color:#F5B700; }
.bx-insight .ico { font-size:1.3rem; line-height:1.2; }
.bx-insight ul { margin:0; padding-left:1.1rem; } .bx-insight li { margin:2px 0; }
.bx-seccion { font-size:.74rem; font-weight:800; letter-spacing:.14em; text-transform:uppercase;
  color:var(--bx-suave); margin:6px 0 2px; }
.bx-nota { font-size:.84rem; color:var(--bx-suave); }
.stTabs [data-baseweb="tab-list"] { gap:18px; flex-wrap:wrap; }
.stTabs [data-baseweb="tab"] p { font-size:.95rem; font-weight:700; }
.bx-panel { margin:4px 0 -6px; }
.bx-panel b { font-size:1rem; color:var(--bx-texto); }
.bx-panel .dato { font-size:.82rem; color:var(--bx-suave); white-space:nowrap; overflow:hidden;
  text-overflow:ellipsis; }
.bx-panel i { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:7px; }
.bx-ficha { display:flex; align-items:center; gap:18px; background:#fff; border:1px solid var(--bx-borde);
  border-radius:18px; padding:16px 20px; margin:4px 0 12px; box-shadow:0 1px 2px rgba(16,24,40,.04); }
.bx-ficha .avatar { width:58px; height:58px; border-radius:50%; display:flex; align-items:center;
  justify-content:center; font-weight:800; font-size:1.3rem; color:#fff; flex:none; }
.bx-ficha .nombre { font-size:1.45rem; font-weight:800; color:var(--bx-texto); line-height:1.15; }
.bx-ficha .chips { display:flex; gap:6px; flex-wrap:wrap; margin-top:6px; }
.bx-ficha .chip { font-size:.78rem; font-weight:700; padding:3px 10px; border-radius:999px;
  background:#EEF2F7; color:#334155; }
[data-testid="stHorizontalBlock"]:has([data-testid="stMetricDelta"]) [data-testid="stMetric"] {
  min-height:128px; }
.bx-intro { font-size:.9rem; color:var(--bx-suave); margin:2px 0 6px; }
.bx-ambito { display:flex; flex-wrap:wrap; align-items:center; gap:6px; font-size:.86rem; color:var(--bx-suave);
  min-height:38px; }
.bx-ambito b { color:var(--bx-texto); }
.bx-ambito .f { font-size:.76rem; font-weight:700; padding:3px 10px; border-radius:999px; background:#E8EEF6;
  color:#1E3A5F; border:1px solid #D3DEEC; }
.bx-aviso { background:#FFF8E1; border:1px solid #F5DFA0; border-radius:14px; padding:12px 16px; color:#5B4A12;
  font-size:.92rem; }
.bx-aviso b { color:#3D3008; }
</style>
""")


@st.cache_data(show_spinner="Calculando métricas de todos los lanzamientos…")
def cargar(ruta: str, marca: float) -> me.Datos:
    """``marca`` (fecha de modificación del fichero) invalida la caché al guardar un parcial."""
    return me.cargar(ruta)


def insight(*frases: str, icono: str = "💡") -> None:
    frases = [f for f in frases if f]
    if not frases:
        return
    cuerpo = frases[0] if len(frases) == 1 else "<ul>" + "".join(f"<li>{f}</li>" for f in frases) + "</ul>"
    st.html(f'<div class="bx-insight"><div class="ico">{icono}</div><div>{cuerpo}</div></div>')


def pct(a: float, b: float) -> str:
    return f"{100 * a / b:.0f} %" if b else "—"


def n_es(n: float) -> str:
    """Número con separador de miles a la española: 4252 -> 4.252."""
    return f"{int(n):,}".replace(",", ".")


def intro(texto: str) -> None:
    """Una línea al principio de cada pestaña: qué pregunta responde."""
    st.html(f'<div class="bx-intro">{texto}</div>')


def grafico(fig, key: str) -> None:
    st.plotly_chart(fig, width="stretch", config=CONFIG, key=key, theme=None)


# ── Fuente de datos ─────────────────────────────────────────────────────────
REAL, DEMO = "Partidos registrados", "Demo · partidos simulados"
fuentes = {REAL: Path(PATH_DB)}
if PATH_DEMO.exists():
    fuentes[DEMO] = PATH_DEMO


def ir_a_demo() -> None:
    st.session_state["fuente_analisis"] = DEMO


def crear_demo() -> None:
    """Genera data/demo.db con el script de la demo (nunca toca la base de datos real)."""
    import importlib.util
    script = Path(__file__).resolve().parents[2] / "scripts" / "crear_partidos_demo.py"
    spec = importlib.util.spec_from_file_location("crear_partidos_demo", script)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    modulo.crear_partidos_demo(PATH_DEMO)
    st.session_state["fuente_analisis"] = DEMO


with st.container(key="cabecera"):
    c_tit, c_fuente, c_vista = st.columns([2.6, 2, 0.9], vertical_alignment="center")
    detallada = c_vista.toggle("Vista detallada", key="vista_detallada",
                               help="Todas las pestañas, filtros y cruces de variables, para ir más a fondo. "
                                    "Apagada: la vista sencilla, con lo esencial.")
    fuente = c_fuente.segmented_control(
        "Datos", list(fuentes), required=True, label_visibility="collapsed", key="fuente_analisis",
        default=None if "fuente_analisis" in st.session_state else list(fuentes)[0]) \
        if len(fuentes) > 1 else list(fuentes)[0]
    ruta = fuentes[fuente]
    datos = cargar(str(ruta), ruta.stat().st_mtime if ruta.exists() else 0.0)
    L = datos.lanzamientos
    n_jugados = int(datos.partidos["jugado"].sum()) if not datos.partidos.empty else 0
    etiquetas = [f"{n_es(n_jugados)} partidos", f"{n_es(len(L))} lanzamientos"]
    c_tit.html(cabecera("Análisis", etiquetas=etiquetas))

if fuente == REAL and n_jugados < 5:
    with st.container(key="aviso_demo"):
        a1, a2 = st.columns([4, 1], vertical_alignment="center")
        a1.html(f'<div class="bx-aviso"><b>{"Solo hay " + str(n_jugados) if n_jugados else "Aún no hay"} '
                f'partido{"" if n_jugados == 1 else "s"} registrado{"" if n_jugados == 1 else "s"}.</b> Con tan '
                "pocos datos los gráficos dicen poco: prueba la demo, con partidos simulados de dos temporadas "
                "(no se mezclan con los tuyos).</div>")
        if DEMO in fuentes:
            a2.button("Ver la demo", on_click=ir_a_demo, type="primary", icon=":material/play_circle:",
                      width="stretch")
        else:
            a2.button("Crear la demo", on_click=crear_demo, type="primary", icon=":material/auto_awesome:",
                      width="stretch", help="Genera data/demo.db con 72 partidos simulados (tarda unos segundos).")

if L.empty:
    st.info("Todavía no hay lanzamientos guardados. Registra un partido (o genera la demo con "
            "`python scripts/crear_partidos_demo.py`) y los gráficos aparecerán aquí.")
    st.page_link("pages/2_Nuevo_partido.py", label="Crear un partido", icon=":material/sports_score:")
    st.stop()

if not detallada:
    vista_sencilla(datos, fuente)
    st.stop()

# ── Filtros ─────────────────────────────────────────────────────────────────
P = datos.partidos[datos.partidos["jugado"]].copy()
for col in ("competicion", "clase", "modalidad"):
    P[col] = P[col].fillna("Sin indicar")


def en(serie: pd.Series, seleccion) -> pd.Series:
    """Máscara «está en la selección»; sin selección, todo vale."""
    return serie.isin(seleccion) if seleccion else pd.Series(True, index=serie.index)


def opciones(col: str) -> list[str]:
    return sorted(P[col].unique())


def restablecer_filtros() -> None:
    for k in list(st.session_state):
        if str(k).startswith(("f_", "persp_")):
            del st.session_state[k]


fechas_p = P["fecha"].dropna()
fmin, fmax = (fechas_p.min().date(), fechas_p.max().date()) if fechas_p.nunique() > 1 else (None, None)
with st.container(key="filtros"):
    f1, f2, f3, f4, f5 = st.columns([1.15, 0.8, 0.95, 1.35, 1.5])
    sel_comp = f1.multiselect("Competición", opciones("competicion"), placeholder="Todas", key=f"f_comp_{fuente}")
    sel_clase = f2.multiselect("Clase", opciones("clase"), placeholder="Todas", key=f"f_clase_{fuente}")
    sel_mod = f3.multiselect("Modalidad", opciones("modalidad"), placeholder="Todas", key=f"f_mod_{fuente}")
    if fmin:
        sel_fechas = f4.slider("Fechas", fmin, fmax, (fmin, fmax), format="DD/MM/YY", key=f"f_fechas_{fuente}",
                               help="Rango de fechas de los partidos.")
    else:
        sel_fechas = None
        f4.selectbox("Fechas", ["Sin fechas"], disabled=True, key=f"f_sin_fechas_{fuente}",
                     help="Estos partidos no tienen fecha (se indica al crear el partido).")
    fechas_activas = bool(fmin) and tuple(sel_fechas) != (fmin, fmax)
    jugadores = sorted(L["nombre_jugador"].unique())
    equipos = sorted(L["nombre_equipo"].unique())
    focos = ["Todos"] + [f"Jugador · {j}" for j in jugadores] + [f"Equipo · {e}" for e in equipos]
    foco = f5.selectbox("Analizar a", focos, key=f"f_foco_{fuente}",
                        help="Elige un jugador o equipo para separar sus lanzamientos (propios) de los de sus "
                             "rivales.")

    P_f = P[en(P["competicion"], sel_comp) & en(P["clase"], sel_clase) & en(P["modalidad"], sel_mod)]
    if fechas_activas:
        P_f = P_f[P_f["fecha"].dt.date.between(*sel_fechas)]
    base = L[L["id_partido"].isin(P_f["id_partido"])]
    if foco != "Todos":
        tipo_foco, nombre_foco = foco.split(" · ", 1)
        col_foco = "nombre_jugador" if tipo_foco == "Jugador" else "nombre_equipo"
        # Lado del foco en cada partido (para saber quién es «rival»).
        lado_foco = base[base[col_foco] == nombre_foco].groupby("id_partido")["lado"].first()
        base = base[base["id_partido"].isin(lado_foco.index)]
        es_foco_lado = base["lado"].eq(base["id_partido"].map(lado_foco))
        es_propio = base[col_foco].eq(nombre_foco) if tipo_foco == "Jugador" else es_foco_lado
    else:
        nombre_foco, es_propio, es_foco_lado = None, pd.Series(True, index=base.index), None

    g1, g2, g3 = st.columns([1.6, 1.4, 1.4])
    perspectiva = g1.segmented_control(
        "Lanzamientos de", ["Propios", "Rivales", "Todos"], default="Propios" if nombre_foco else "Todos",
        required=True, disabled=nombre_foco is None, key=f"persp_{nombre_foco}",
        help="Propios: los del jugador/equipo elegido. Rivales: los de quien juega contra él.")
    nombres_partido = {r.id_partido: f"{r.nombre_partido} · {r.equipo_rojo} vs {r.equipo_azul}"
                       for r in P_f.itertuples() if r.id_partido in set(base["id_partido"])}
    sel_part = g2.multiselect("Partidos", list(nombres_partido), format_func=nombres_partido.get,
                              placeholder="Todos", key=f"f_part_{fuente}")
    parciales_disp = sorted(base["num_parcial"].unique())
    sel_parc = g3.pills("Parcial", parciales_disp, selection_mode="multi", format_func=lambda p: f"P{p}",
                        help="Sin selección = todos los parciales.", key=f"f_parc_{fuente}")

    claves_ctx = [f"f_{c}_{fuente}" for c in ("sit_parc", "sit_part", "res")]
    n_ctx = sum(bool(st.session_state.get(k)) for k in claves_ctx) + \
        (tuple(st.session_state.get(f"f_rest_{fuente}", (0, 6))) != (0, 6))
    etiqueta_ctx = "Contexto del lanzamiento: marcador en ese momento, resultado y bolas restantes" + \
        (f" · {n_ctx} filtro{'s' if n_ctx > 1 else ''} activo{'s' if n_ctx > 1 else ''}" if n_ctx else "")
    with st.expander(etiqueta_ctx, icon=":material/tune:", expanded=bool(n_ctx)):
        h1, h2, h3, h4 = st.columns(4)
        sel_sit_parc = h1.pills("Situación en el parcial", list(me.SITUACIONES), selection_mode="multi",
                                key=claves_ctx[0],
                                help="Marcador del parcial justo ANTES del lanzamiento, visto por quien lanza.")
        sel_sit_part = h2.pills("Situación en el partido", list(me.SITUACIONES), selection_mode="multi",
                                key=claves_ctx[1],
                                help="Marcador del partido en ese momento: parciales cerrados + lo que va del "
                                     "parcial en curso. Puede no coincidir con el del parcial.")
        sel_res = h3.pills("Resultado final del parcial", list(me.RESULTADOS), selection_mode="multi",
                           key=claves_ctx[2], help="Cómo terminó el parcial para quien lanza.")
        sel_rest = h4.slider("Bolas propias restantes (antes del tiro)", 0, 6, (0, 6), key=f"f_rest_{fuente}")

def filtrar(t: pd.DataFrame) -> pd.DataFrame:
    """Aplica los filtros de partido, parcial y contexto (no los de foco/perspectiva)."""
    m = en(t["id_partido"], sel_part) & en(t["num_parcial"], sel_parc) & en(t["situacion_parcial"], sel_sit_parc) \
        & en(t["situacion_partido"], sel_sit_part) & en(t["resultado_parcial"], sel_res)
    if sel_rest != (0, 6):
        m &= t["propias_restantes"].between(*sel_rest) | t["es_blanca"]
    return t[m]


# Todos los jugadores con los filtros generales (para la ficha de jugador, que compara con el resto).
G = filtrar(L[L["id_partido"].isin(P_f["id_partido"])])
if nombre_foco and perspectiva != "Todos":
    base = base[es_propio if perspectiva == "Propios" else ~(es_foco_lado if es_foco_lado is not None else es_propio)]
D = filtrar(base)                       # lanzamientos filtrados (incluida la blanca)
J = D[~D["es_blanca"]]                  # solo bolas de color
ids_partido = D["id_partido"].unique()
PAR = datos.parciales[datos.parciales["id_partido"].isin(ids_partido) & en(datos.parciales["num_parcial"], sel_parc)]
n_parciales_jugados = D.groupby("num_parcial")["id_parcial"].nunique()

GJ = G[~G["es_blanca"]]                 # tiros de color de todos los jugadores (ficha y ranking)

activos = []
if sel_comp:
    activos.append(", ".join(sel_comp))
if sel_clase:
    activos.append(", ".join(sel_clase))
if sel_mod:
    activos.append(", ".join(sel_mod))
if fechas_activas:
    activos.append(f"{sel_fechas[0]:%d/%m/%y} – {sel_fechas[1]:%d/%m/%y}")
if nombre_foco:
    activos.append(f"{nombre_foco} · {perspectiva.lower()}")
if sel_part:
    activos.append(f"{len(sel_part)} partido{'s' if len(sel_part) > 1 else ''}")
if sel_parc:
    activos.append(" ".join(f"P{p}" for p in sorted(sel_parc)))
for nombre_ctx, sel in (("parcial", sel_sit_parc), ("partido", sel_sit_part)):
    if sel:
        activos.append(f"{' / '.join(x.lower() for x in sel)} el {nombre_ctx}")
if sel_res:
    activos.append("parcial " + " / ".join(x.lower() for x in sel_res))
if sel_rest != (0, 6):
    activos.append(f"{sel_rest[0]}–{sel_rest[1]} bolas restantes")
with st.container(key="ambito"):
    a1, a2 = st.columns([5, 1], vertical_alignment="center")
    a1.html(f'<div class="bx-ambito">Mostrando <b>{n_es(len(D))}</b> de {n_es(len(L))} lanzamientos · '
            f'<b>{n_es(len(ids_partido))}</b> de {n_es(n_jugados)} partidos'
            + "".join(f'<span class="f">{escape(a)}</span>' for a in activos) + "</div>")
    a2.button("Restablecer", on_click=restablecer_filtros, disabled=not activos, icon=":material/restart_alt:",
              type="tertiary", width="stretch", help="Quita todos los filtros.")

if D.empty:
    st.warning("Ningún lanzamiento cumple todos los filtros. Quita alguno (o pulsa «Restablecer») para ver los "
               "gráficos.")
    st.stop()

(t_resumen, t_jugador, t_blanca, t_color, t_explosivas, t_relaciones, t_secuencias, t_precision,
 t_datos) = st.tabs([":material/dashboard: Resumen", ":material/person: Jugador",
                     ":material/radio_button_unchecked: Blanca", ":material/palette: Color",
                     ":material/bolt: Explosivas y aéreas", ":material/hub: Relaciones",
                     ":material/account_tree: Secuencias", ":material/my_location: Precisión",
                     ":material/table: Datos"])

# ── 1. Resumen ──────────────────────────────────────────────────────────────
with t_resumen:
    intro("La foto general con los filtros de arriba y, para cada partido, el marcador tiro a tiro.")
    n_exp, n_aer = int(J["explosiva"].sum()), int(J["aerea"].sum())
    k = st.columns(6)
    k[0].metric("Partidos", n_es(len(ids_partido)))
    k[1].metric("Parciales", n_es(D["id_parcial"].nunique()))
    k[2].metric("Tiros de color", n_es(len(J)))
    k[3].metric("A la blanca", f"{100 * J['dist_blanca'].median():.0f} cm"
                if J["dist_blanca"].notna().any() else "—", help="Distancia mediana de las bolas a la blanca.")
    k[4].metric("Explosivas", n_es(n_exp), f"{pct(n_exp, len(J))} de los tiros", delta_color="off", delta_arrow="off")
    k[5].metric("Ratio exp. : aér.", f"{me.ratio(n_exp, n_aer):.2f}" if n_aer else "—",
                f"{n_es(n_aer)} tiro{'s' if n_aer != 1 else ''} aéreo{'s' if n_aer != 1 else ''}", delta_color="off", delta_arrow="off", help="Acciones explosivas por cada tiro aéreo.")

    frases = []
    if nombre_foco:
        par_foco = D.drop_duplicates("id_parcial")
        ganados = par_foco["resultado_parcial"].eq("Ganado").mean() if perspectiva != "Rivales" else \
            par_foco["resultado_parcial"].eq("Perdido").mean()
        frases.append(f"<b>{nombre_foco}</b> gana el <b>{100 * ganados:.0f} %</b> de los parciales filtrados.")
    if len(J):
        top = J["tipo_tiro"].value_counts()
        frases.append(f"Tiro más habitual: <b>{top.index[0]} · {me.TIPOS_TIRO[top.index[0]]}</b> "
                      f"({pct(top.iloc[0], len(J))}).")
        mejora = J.groupby("tipo_tiro")["efecto"].apply(lambda s: s.gt(0).mean())
        mejora = mejora[J["tipo_tiro"].value_counts().reindex(mejora.index) >= 5]
        if len(mejora):
            frases.append(f"El que más veces mejora el marcador: <b>{mejora.idxmax()}</b> "
                          f"({100 * mejora.max():.0f} % de las veces).")
    insight(*frases)

    st.html('<div class="bx-seccion">Partidos · pulsa uno para ver su marcador tiro a tiro</div>')
    tabla_p = P_f[P_f["id_partido"].isin(ids_partido)].sort_values(["fecha", "id_partido"], ascending=False)
    vista_p = pd.DataFrame({
        "Fecha": tabla_p["fecha"], "Partido": tabla_p["nombre_partido"],
        "Modalidad": tabla_p["modalidad"] + " · " + tabla_p["clase"],
        "Rojo": "🔴 " + tabla_p["equipo_rojo"],
        "Resultado": tabla_p["puntos_R"].astype(str) + " – " + tabla_p["puntos_A"].astype(str),
        "Azul": "🔵 " + tabla_p["equipo_azul"]})
    eleccion = st.dataframe(
        vista_p, hide_index=True, width="stretch", height=min(318, 38 + 35 * len(vista_p)), on_select="rerun",
        selection_mode="single-row", key=f"tabla_partidos_{fuente}", column_config={
            "Fecha": st.column_config.DateColumn(format="DD/MM/YYYY", width="small"),
            "Resultado": st.column_config.TextColumn(width="small")})
    filas = list(eleccion.selection.rows) if eleccion else []
    id_mom = tabla_p["id_partido"].iloc[filas[0] if filas and filas[0] < len(tabla_p) else 0]
    fila_p = P_f.set_index("id_partido").loc[id_mom]
    st.html(f'<div class="bx-seccion">Marcador lanzamiento a lanzamiento · {escape(str(fila_p["nombre_partido"]))}'
            "</div>")
    # Se dibuja el partido completo (sin filtros de lanzamiento) para no romper la secuencia.
    completo = L[(L["id_partido"] == id_mom) & ~L["es_blanca"]]
    grafico(gr.momentum(completo, fila_p["equipo_rojo"], fila_p["equipo_azul"],
                        fila_p["puntos_R"] - fila_p["puntos_A"]), "momentum")
    st.caption(f"Resultado final: {fila_p['equipo_rojo']} {fila_p['puntos_R']} – {fila_p['puntos_A']} "
               f"{fila_p['equipo_azul']}. La línea fina oscila porque siempre lanza el lado que va perdiendo el "
               "parcial. Rombos = acciones explosivas, triángulos = tiros aéreos "
               "(color = lado que lanza).")

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.html('<div class="bx-seccion">Puntos medios por parcial</div>')
        grafico(gr.puntos_por_parcial(PAR, {"R": "Lado rojo", "A": "Lado azul"}), "pts_parcial")
    with c2:
        st.html('<div class="bx-seccion">Tipos de tiro</div>')
        dist_tipo = 100 * J["tipo_tiro"].value_counts(normalize=True)
        grafico(gr.barras_categoria(dist_tipo, "tipo_tiro", gr.COLOR_TIPO, alto=320), "tipos")

    ranking = me.ranking_jugadores(GJ)
    if len(ranking):
        st.html('<div class="bx-seccion">Jugadores · ordenados por % de tiros que mejoran el marcador</div>')
        st.dataframe(ranking.reset_index(), hide_index=True, width="stretch",
                     height=min(460, 38 + 35 * len(ranking)), column_config={
            "nombre_jugador": st.column_config.TextColumn("Jugador", width=150, pinned=True),
            "equipo": st.column_config.TextColumn("Equipo", width=125),
            "partidos": st.column_config.NumberColumn("Partidos", width="small"),
            "tiros": st.column_config.NumberColumn("Tiros", width="small"),
            "dist": st.column_config.NumberColumn("A la blanca", format="%.0f cm", width="small",
                                                  help="Mediana de distancia de sus bolas de color a la blanca."),
            "mejora": st.column_config.ProgressColumn("Mejora el marcador", format="%.0f %%", min_value=0,
                                                      max_value=100),
            "explosivas": st.column_config.ProgressColumn("Explosivas", format="%.0f %%", min_value=0,
                                                          max_value=100, width="small"),
            "aereas": st.column_config.ProgressColumn("Aéreas", format="%.0f %%", min_value=0, max_value=100,
                                                      width="small"),
            "ganados": st.column_config.ProgressColumn("Parciales ganados", format="%.0f %%", min_value=0,
                                                       max_value=100)})
        st.caption("Con todos los jugadores (sin «Analizar a»), solo los que tienen 10 tiros o más. Pulsa una "
                   "columna para ordenar; la ficha completa está en la pestaña «Jugador».")

# ── 2. Jugador: ficha frente al resto (o frente a otro jugador) ───────────────
INDICADORES = {  # clave del perfil: (título, formato, ¿mejor si sube? (None = neutro), ayuda)
    "dist": ("A la blanca", "{:.0f} cm", False, "Distancia mediana de sus bolas de color a la blanca."),
    "mejora": ("Mejora el marcador", "{:.0f} %", True,
               "Tiros tras los que su lado queda mejor en el parcial que antes de lanzar."),
    "explosiva": ("Explosivas", "{:.0f} %", None, "Parte de sus tiros que son acciones explosivas."),
    "aerea": ("Aéreas", "{:.0f} %", None, "Parte de sus tiros que van por el aire."),
    "ganados": ("Parciales ganados", "{:.0f} %", True, "Parciales que ha jugado y ha ganado su lado."),
}
with t_jugador:
    intro("La ficha de un jugador frente al resto (o cara a cara con otro): qué tira, cuándo arriesga, qué "
          "le funciona y cómo evoluciona.")
    tiros_por = GJ["nombre_jugador"].value_counts()
    if tiros_por.empty:
        st.info("No hay lanzamientos de color con estos filtros.")
    else:
        lista = sorted(tiros_por.index)
        if nombre_foco and tipo_foco == "Jugador" and nombre_foco in tiros_por:
            defecto = nombre_foco
        elif nombre_foco and tipo_foco == "Equipo" and (GJ["nombre_equipo"] == nombre_foco).any():
            defecto = GJ.loc[GJ["nombre_equipo"] == nombre_foco, "nombre_jugador"].value_counts().index[0]
        else:
            defecto = tiros_por.index[0]
        j1, j2 = st.columns(2)
        jug = j1.selectbox("Jugador", lista, index=lista.index(defecto), key=f"ficha_jug_{defecto}",
                           help="Por defecto, el jugador elegido en «Analizar a».")
        opciones_ref = ["Resto de jugadores"] + [j for j in lista if j != jug]
        ref = j2.selectbox("Comparar con", opciones_ref, key=f"ficha_ref_{jug}",
                           help="La media del resto de jugadores o un jugador concreto (cara a cara).")
        otro = None if ref == opciones_ref[0] else ref
        nombre_ref, ref_txt = ("Resto de jugadores", "el resto") if otro is None else (otro, otro)
        pf = me.perfil_jugador(GJ, jug, otro)
        A = GJ[GJ["nombre_jugador"] == jug]
        r = pf.resumen

        lado, pct_lado = pf.lado_preferido
        chips = [", ".join(sorted(A["nombre_equipo"].unique())),
                 *(f"Clase {c}" for c in sorted(A["clase"].dropna().unique())),
                 f"{r['partidos'][0]} partidos · {r['parciales'][0]} parciales · {n_es(r['tiros'][0])} tiros de color"]
        if lado:
            chips.append(f"Juega con {me.NOMBRE_LADO[lado].lower()} el {pct_lado:.0f} % de las veces")
        iniciales = "".join(t[0] for t in jug.split()[:2]).upper()
        st.html(f'<div class="bx-ficha"><div class="avatar" style="background:{gr.COLOR_LADO.get(lado, gr.SERIE)}">'
                f'{escape(iniciales)}</div><div><div class="nombre">{escape(jug)}</div><div class="chips">'
                + "".join(f'<span class="chip">{escape(c)}</span>' for c in chips) + "</div></div></div>")

        k = st.columns(len(INDICADORES))
        for c, (clave, (titulo, fmt, sube, ayuda)) in zip(k, INDICADORES.items()):
            a, b = r[clave]
            if pd.isna(a):
                c.metric(titulo, "—", help=ayuda)
                continue
            unidad = " cm" if clave == "dist" else " pp"
            dif = round(a - b) if pd.notna(b) else None
            if dif == 0:
                c.metric(titulo, fmt.format(a), f"igual que {ref_txt}", help=ayuda, delta_color="off",
                         delta_arrow="off")
                continue
            delta = f"{dif:+d}{unidad} vs {ref_txt}" if dif is not None else None
            c.metric(titulo, fmt.format(a), delta, help=ayuda,
                     delta_color="off" if sube is None else ("normal" if sube else "inverse"))

        frases = []
        da, db = r["dist"]
        if pd.notna(da) and pd.notna(db) and round(da) != round(db):
            frases.append(f"Deja la bola a <b>{da:.0f} cm</b> de la blanca (mediana): <b>{abs(da - db):.0f} cm más "
                          f"{'cerca' if da < db else 'lejos'}</b> que {ref_txt}.")
        rep = pf.repertorio
        if len(rep):
            dif = rep["jugador"] - rep["ref"]
            t = dif.abs().idxmax()
            frases.append(f"Usa <b>{'más' if dif[t] > 0 else 'menos'} {t} · {me.TIPOS_TIRO[t]}</b>: "
                          f"{rep.at[t, 'jugador']:.0f} % de sus tiros ({ref_txt}: {rep.at[t, 'ref']:.0f} %).")
        rg = pf.riesgo.dropna(subset=["jugador", "ref"])
        if len(rg):
            dif = rg["jugador"] - rg["ref"]
            sit = dif.idxmax()
            if dif[sit] >= 5:
                frases.append(f"Cuando va <b>{sit.lower()}</b>, el <b>{rg.at[sit, 'jugador']:.0f} %</b> de sus tiros "
                              f"son explosivos ({ref_txt}: {rg.at[sit, 'ref']:.0f} %).")
        ef = pf.eficacia.dropna(subset=["jugador"])
        ef = ef[ef["n_jugador"] >= 8]          # con 3 tiros, un 100 % no dice nada
        if len(ef):
            t = ef["jugador"].idxmax()
            frases.append(f"Su tiro más eficaz: <b>{t} · {me.TIPOS_TIRO[t]}</b> (mejora el marcador el "
                          f"{ef.at[t, 'jugador']:.0f} % de las veces, en {int(ef.at[t, 'n_jugador'])} tiros).")
        insight(*frases, icono="🧭")

        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.html('<div class="bx-seccion">Repertorio · % de sus tiros de cada tipo</div>')
            grafico(gr.comparacion(pf.repertorio, jug, nombre_ref, "tipo_tiro"), "ficha_repertorio")
        with c2:
            st.html('<div class="bx-seccion">¿Cuándo arriesga? · % de tiros explosivos según el marcador</div>')
            grafico(gr.comparacion(pf.riesgo, jug, nombre_ref), "ficha_riesgo")
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.html('<div class="bx-seccion">Eficacia · % de cada tipo de tiro que mejora el marcador</div>')
            grafico(gr.comparacion(pf.eficacia, jug, nombre_ref, "tipo_tiro"), "ficha_eficacia")
            st.caption("Solo tipos con 3 tiros o más. Pasa el ratón por los puntos para ver cuántos son.")
        with c2:
            st.html('<div class="bx-seccion">Dónde deja sus colocaciones respecto a la blanca</div>')
            grafico(gr.diana(A[A["tipo_tiro"].isin(["COL", "REF"])], "tipo_tiro", alto=430), "ficha_diana")
        evo = me.evolucion(GJ, jug, otro)
        st.html('<div class="bx-seccion">Evolución · distancia de sus colocaciones a la blanca por trimestre</div>')
        c1, c2 = st.columns([2.2, 1], gap="large")
        with c1:
            grafico(gr.evolucion(evo, jug, nombre_ref), "ficha_evolucion")
        with c2:
            serie = evo["jugador"].dropna()
            if len(serie) >= 2:
                cambio = serie.iloc[-1] - serie.iloc[0]
                tendencia = "mejorado" if cambio < -2 else ("empeorado" if cambio > 2 else "mantenido")
                insight(f"Ha <b>{tendencia}</b>: de <b>{serie.iloc[0]:.0f} cm</b> ({serie.index[0]}) a "
                        f"<b>{serie.iloc[-1]:.0f} cm</b> ({serie.index[-1]}).",
                        f"{ref_txt[0].upper() + ref_txt[1:]}: {evo['ref'].dropna().median():.0f} cm de mediana en "
                        "el mismo periodo." if evo["ref"].notna().any() else "", icono="📈")
            st.caption("Solo colocaciones (COL y REF) y trimestres con 5 o más. Usa el filtro «Fechas» para "
                       "acotar el periodo.")
        c1, c2 = st.columns(2, gap="large")
        with c1:
            Bj = G[G["es_blanca"] & G["blanca_valida"] & G["nombre_jugador"].eq(jug)]
            st.html(f'<div class="bx-seccion">Sus blancas ({len(Bj)})</div>')
            grafico(gr.mapa_calor_pista(Bj, "celdas", True, alto=760, etiqueta="blancas"), "ficha_blanca")
        with c2:
            st.html(f'<div class="bx-seccion">Dónde quedan sus bolas de color ({len(A)})</div>')
            grafico(gr.mapa_calor_pista(A, "densidad", False, alto=760), "ficha_bolas")
    st.caption("La ficha usa los filtros generales (competición, partidos, parcial y contexto), pero no "
               "«Analizar a» ni «Lanzamientos de»: siempre compara a un jugador con los demás.")

# ── 3. Blanca ───────────────────────────────────────────────────────────────
COMPARAR_BLANCA = {"Sin comparar": None, "Resultado del parcial": "resultado_parcial",
                   "Situación en el partido": "situacion_partido", "Parcial": "num_parcial", "Color": "lado_nombre"}
COLOR_GRUPO = {**gr.COLOR_RESULTADO, **gr.COLOR_SITUACION, **gr.COLOR_LADO_NOMBRE}
with t_blanca:
    intro("Dónde se lanza la blanca. Con «Comparar» se ven los mapas por resultado, situación, parcial o "
          "color, uno al lado del otro.")
    B = D[D["es_blanca"]]
    c_ctrl1, c_ctrl2, c_ctrl3, c_ctrl4 = st.columns([1.3, 1.3, 1, 1], vertical_alignment="bottom")
    modo = c_ctrl1.segmented_control("Vista", ["Zonas de la tabla", "Densidad"], default="Zonas de la tabla",
                                     required=True, key="blanca_modo")
    comparar = c_ctrl2.selectbox("Comparar", list(COMPARAR_BLANCA), key="blanca_comparar",
                                 help="Un mapa por grupo, uno al lado del otro y con la misma escala "
                                      "(% de las blancas de cada grupo).")
    solo_validas = c_ctrl3.toggle("Solo blancas válidas", value=True,
                                  help="Descarta los intentos no válidos que se relanzan (10.5).")
    ver_puntos = c_ctrl4.toggle("Ver cada lanzamiento", value=False,
                                help="Dibuja cada blanca encima del mapa (pasa el ratón para ver quién y cuándo).")
    if solo_validas:
        B = B[B["blanca_valida"]]
    modo_mapa = "densidad" if modo == "Densidad" else "celdas"
    col_cmp = COMPARAR_BLANCA[comparar]
    if col_cmp:
        grupos = [(k, B[B[col_cmp] == k]) for k in gr.orden(col_cmp, B[col_cmp].dropna())]
        grupos = [(k, g) for k, g in grupos if len(g)]
        zmax = gr.escala_comun([g for _, g in grupos], modo_mapa)
        por_fila = len(grupos) if len(grupos) <= 4 else 3
        alto_mapa = {1: 900, 2: 860, 3: 600, 4: 460}[max(1, por_fila)]
        for i0 in range(0, len(grupos), por_fila):
            columnas = st.columns(por_fila, gap="medium")
            for j, ((k, g), c) in enumerate(zip(grupos[i0:i0 + por_fila], columnas)):
                nombre = f"Parcial {k}" if col_cmp == "num_parcial" else str(k)
                punto = f'<i style="background:{COLOR_GRUPO[k]}"></i>' if k in COLOR_GRUPO else ""
                prof = g["y"].mean()
                dato = f"{len(g)} blancas" + (f" · {prof:.1f} m de media" if pd.notna(prof) else "") + \
                       (" · pocas, orientativo" if len(g) < 10 else "")
                c.html(f'<div class="bx-panel"><div>{punto}<b>{escape(nombre)}</b></div>'
                       f'<div class="dato" title="{dato}">{dato}</div></div>')
                with c:
                    grafico(gr.mapa_calor_pista(g, modo_mapa, ver_puntos, alto=alto_mapa, etiqueta="blancas",
                                                porcentaje=True, zmax=zmax, barra=i0 == 0 and j == 0, boxes=False),
                            f"blanca_cmp_{col_cmp}_{k}")
        res = me.resumen_blancas(B, col_cmp).reindex([k for k, _ in grupos])
        c1, c2 = st.columns([1, 1.3], gap="large")
        with c1:
            fiables = res[res["blancas"] >= 10]
            frases = []
            if len(fiables) >= 2:
                hondo, corto = fiables["profundidad"].idxmax(), fiables["profundidad"].idxmin()
                cuando, corto_txt = {
                    "resultado_parcial": (lambda k: f"en los parciales {k.lower()}s", lambda k: f"{k.lower()}s"),
                    "situacion_partido": (lambda k: f"cuando va {k.lower()} el partido", lambda k: k.lower()),
                    "num_parcial": (lambda k: f"en el parcial {k}", lambda k: f"P{k}"),
                    "lado_nombre": (lambda k: f"con {k.lower()}", lambda k: k.lower()),
                }[col_cmp]
                frases.append(f"La blanca va más profunda <b>{cuando(hondo)}</b> "
                              f"({fiables.at[hondo, 'profundidad']:.1f} m) y más corta <b>{cuando(corto)}</b> "
                              f"({fiables.at[corto, 'profundidad']:.1f} m).")
                frases.append("Zona más repetida: " + " · ".join(
                    f"{corto_txt(k)} <b>{z}</b>" for k, z in fiables["zona"].items() if z) + ".")
            insight(*frases, icono="⚪")
        with c2:
            tabla = res.reset_index().rename(columns={col_cmp: "grupo"})
            tabla["grupo"] = [f"Parcial {k}" if col_cmp == "num_parcial" else str(k) for k in tabla["grupo"]]
            if col_cmp == "resultado_parcial":
                tabla = tabla.drop(columns="ganados")   # sería 100 % / 0 % por definición
            st.dataframe(tabla, width="stretch", hide_index=True, column_config={
                "grupo": st.column_config.TextColumn(comparar),
                "blancas": st.column_config.NumberColumn("Blancas"),
                "profundidad": st.column_config.NumberColumn("Profundidad media", format="%.1f m"),
                "izquierda": st.column_config.NumberColumn("Mitad izquierda", format="%.0f %%"),
                "zona": st.column_config.TextColumn("Zona más repetida"),
                "ganados": st.column_config.ProgressColumn("Parciales ganados", format="%.0f %%",
                                                           min_value=0, max_value=100)})
    else:
        col_mapa, col_info = st.columns([1, 1.1], gap="large")
        with col_mapa:
            grafico(gr.mapa_calor_pista(B, modo_mapa, ver_puntos, alto=940, etiqueta="blancas"), "mapa_blanca")
        with col_info:
            Bv = B.dropna(subset=["x"])
            n_b, n_todas = len(B), int(D["es_blanca"].sum())
            m = st.columns(3)
            m[0].metric("Blancas", n_b)
            m[1].metric("Profundidad", f"{Bv['y'].mean():.1f} m" if len(Bv) else "—",
                        help="Distancia media desde la línea de lanzamiento.")
            m[2].metric("Relanzadas", n_todas - int(D["blanca_valida"].sum()),
                        help="Intentos no válidos (fuera o en la zona no válida) que se repitieron.")
            if len(Bv):
                zonas = Bv["zona"].value_counts()
                gana = B["resultado_parcial"].eq("Ganado").mean()
                insight(f"Zona más repetida: <b>{zonas.index[0]}</b> ({pct(zonas.iloc[0], len(Bv))} de las blancas).",
                        f"Quien lanza la blanca gana el <b>{100 * gana:.0f} %</b> de esos parciales.",
                        f"Lado preferido: <b>{'izquierdo' if (Bv['x'] < 3).mean() > 0.5 else 'derecho'}</b> "
                        f"({pct(max((Bv['x'] < 3).sum(), (Bv['x'] >= 3).sum()), len(Bv))}); "
                        f"franja <b>{int(Bv['y'].mode().iloc[0])}-{int(Bv['y'].mode().iloc[0]) + 1} m</b>.",
                        icono="⚪")
                st.html('<div class="bx-seccion">Profundidad (franja de la línea de lanzamiento)</div>')
                franjas = Bv["y"].astype(int).map(lambda y: f"{y}-{y + 1} m").value_counts(normalize=True) * 100
                franjas = franjas.reindex(sorted(franjas.index, key=lambda t: int(t.split("-")[0])))
                grafico(gr.barras_categoria(franjas, "franja", alto=280), "franjas_blanca")
                st.html('<div class="bx-seccion">Por lanzador</div>')
                por = B.groupby("nombre_jugador").agg(
                    blancas=("id_observacion", "size"),
                    profundidad=("y", "mean"),
                    ganados=("resultado_parcial", lambda s: 100 * s.eq("Ganado").mean())) \
                    .sort_values("blancas", ascending=False)
                st.dataframe(por.reset_index(), width="stretch", hide_index=True, column_config={
                    "nombre_jugador": st.column_config.TextColumn("Lanzador", width="medium"),
                    "blancas": st.column_config.NumberColumn("Blancas", width="small"),
                    "profundidad": st.column_config.NumberColumn("Profundidad media", format="%.1f m"),
                    "ganados": st.column_config.ProgressColumn("Parciales ganados", format="%.0f %%",
                                                               min_value=0, max_value=100)})
    st.caption("Las celdas son las zonas de la tabla de códigos: columna 1-6, mitad izquierda (I) o derecha (D) "
               "y franja de 1 m desde la línea de lanzamiento (p. ej. 3D45). Usa «Comparar» para ver los mapas "
               "por resultado, situación, parcial o color, uno al lado del otro.")

# ── 4. Color ────────────────────────────────────────────────────────────────
with t_color:
    intro("Con qué color juega cada equipo o jugador y cuánto gana con cada uno.")
    por_color = st.segmented_control("Ver por", ["Equipo", "Jugador"], default="Jugador", required=True,
                                     key="color_por")
    tabla_color = me.eleccion_color(P_f[P_f["id_partido"].isin(ids_partido)], D,
                                    "jugador" if por_color == "Jugador" else "equipo")
    if nombre_foco and por_color == "Jugador" and tipo_foco == "Jugador":
        tabla_color = tabla_color[tabla_color["nombre"] == nombre_foco] if perspectiva == "Propios" else tabla_color
    tot = tabla_color.groupby("lado")["partidos"].sum()
    k = st.columns(3)
    k[0].metric("Partidos con rojo", int(tot.get("R", 0)), pct(tot.get("R", 0), tot.sum()), delta_color="off", delta_arrow="off")
    k[1].metric("Partidos con azul", int(tot.get("A", 0)), pct(tot.get("A", 0), tot.sum()), delta_color="off", delta_arrow="off")
    gan = tabla_color.groupby("lado")[["ganados", "partidos"]].sum()
    if not gan.empty:
        mejor = (gan["ganados"] / gan["partidos"]).idxmax()
        k[2].metric("Color con más victorias", me.NOMBRE_LADO[mejor],
                    f"{pct(gan.loc[mejor, 'ganados'], gan.loc[mejor, 'partidos'])} ganados", delta_color="off", delta_arrow="off")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.html('<div class="bx-seccion">Porcentaje de elección de color</div>')
        grafico(gr.eleccion_color(tabla_color), "eleccion_color")
    with c2:
        st.html('<div class="bx-seccion">Victorias según el color</div>')
        grafico(gr.victorias_por_color(tabla_color), "victorias_color")
    st.caption("El rojo lanza la blanca en el primer parcial. La app guarda el color con el que juega cada "
               "equipo en cada partido (no quién ganó el sorteo).")

# ── 5. Explosivas y aéreas ──────────────────────────────────────────────────
with t_explosivas:
    intro("Tiros que desplazan bolas o el jack: cuántos hay, en qué momento del parcial y del partido, y "
          "cómo se reparten frente a los tiros aéreos.")
    e1, e2, e3 = st.columns([2, 1.2, 1])
    tipos_exp = e1.multiselect("Tipos de tiro que cuentan como acción explosiva", list(me.TIPOS_TIRO),
                               default=list(me.TIPOS_EXPLOSIVOS),
                               format_func=lambda t: f"{t} · {me.TIPOS_TIRO[t]}",
                               help="Por defecto, los tiros que desplazan bolas o el jack de forma relevante "
                                    "(9A de la tabla de códigos). Puedes añadir o quitar tipos.")
    intensidad = e2.slider("Intensidad mínima (m desplazados)", 0.0, 2.0, 0.0, 0.1,
                           help="Suma de lo que se mueven las demás bolas con el tiro. Sube el valor para "
                                "quedarte solo con los golpes más fuertes.")
    media = e3.segmented_control("Mostrar", ["Media por parcial", "Total"], default="Media por parcial",
                                 required=True, key="exp_media") == "Media por parcial"
    JE = J.assign(explosiva=J["tipo_tiro"].isin(tipos_exp) & J["desplazamiento_total"].ge(intensidad))
    X = JE[JE["explosiva"]]
    n_exp, n_aer = len(X), int(JE["aerea"].sum())
    k = st.columns(4)
    k[0].metric("Acciones explosivas", n_es(n_exp), f"{pct(n_exp, len(JE))} de los tiros", delta_color="off", delta_arrow="off")
    k[1].metric("Por parcial", f"{n_exp / max(1, JE['id_parcial'].nunique()):.2f}")
    k[2].metric("Tiros aéreos", n_es(n_aer), f"{pct(n_aer, len(JE))} de los tiros", delta_color="off", delta_arrow="off")
    k[3].metric("Ratio explosivas : aéreas", f"{me.ratio(n_exp, n_aer):.2f} : 1" if n_aer else "—")

    c1, c2 = st.columns([1.35, 1], gap="large")
    with c1:
        st.html('<div class="bx-seccion">Acciones explosivas por parcial</div>')
        grafico(gr.acciones_por_parcial(X, n_parciales_jugados, media), "exp_parcial")
    with c2:
        st.html('<div class="bx-seccion">% de tiros explosivos según el marcador en ese momento</div>')
        grafico(gr.matriz_situacion(JE, "explosiva"), "exp_situacion")
        st.caption("Filas: cómo iba el PARCIAL antes del tiro. Columnas: cómo iba el PARTIDO (parciales "
                   "cerrados + parcial en curso). No siempre coinciden. Celdas con menos de 3 tiros en blanco.")
    if len(X):
        sit = X.groupby(["situacion_parcial", "situacion_partido"]).size()
        (a, b), n = sit.idxmax(), sit.max()
        res = X["resultado_parcial"].value_counts(normalize=True)
        insight(f"La mayoría de las acciones explosivas llegan <b>{a.lower()} el parcial</b> y "
                f"<b>{b.lower()} el partido</b> ({pct(n, len(X))}).",
                f"Mueven de media <b>{X['desplazamiento_total'].mean():.2f} m</b> de bolas y desplazan "
                f"<b>{X['rivales_desplazadas'].mean():.1f}</b> bolas rivales por tiro.",
                f"Los parciales con acciones explosivas acaban <b>{res.idxmax().lower()}s</b> el "
                f"{100 * res.max():.0f} % de las veces (para quien lanza).", icono="💥")

    st.html('<div class="bx-seccion">Explosivas frente a aéreas</div>')
    c1, c2 = st.columns([1.1, 1], gap="large")
    por_j = JE.groupby("nombre_jugador").agg(explosivas=("explosiva", "sum"), aereas=("aerea", "sum"),
                                             lanzamientos=("id_observacion", "size"),
                                             parciales=("id_parcial", "nunique")).reset_index()
    por_j["explosivas_pp"] = por_j["explosivas"] / por_j["parciales"]
    por_j["aereas_pp"] = por_j["aereas"] / por_j["parciales"]
    por_j["ratio"] = por_j["explosivas"] / por_j["aereas"].replace(0, float("nan"))
    with c1:
        grafico(gr.ratio_jugadores(por_j, nombre_foco if nombre_foco and tipo_foco == "Jugador" else None),
                "ratio_jug")
        st.caption("Tamaño = nº de lanzamientos. Solo se rotulan los extremos; pasa el ratón para ver el resto.")
    with c2:
        grafico(gr.ratio_por_parcial(JE, n_parciales_jugados), "ratio_parcial")
        st.caption("Encima de cada parcial, el ratio explosivas : aéreas.")

# ── 6. Relaciones ───────────────────────────────────────────────────────────
VARIABLES = ["posicion_box", "espacio", "apoyo", "tipo_tiro", "llegada", "contacto", "secuencia", "zona_columna",
             "situacion_parcial", "situacion_partido", "resultado_parcial", "lado_nombre", "num_parcial", "box",
             "nombre_jugador", "propias_restantes"]
with t_relaciones:
    intro("Cómo se combinan posición en el box, espacio, apoyo, tipo de tiro y zona, y qué pasa después con"
          " el marcador.")
    st.html('<div class="bx-seccion">Combinación de variables → efecto en el marcador</div>')
    dims = st.multiselect("Variables (en orden, de izquierda a derecha)", VARIABLES,
                          default=["posicion_box", "espacio", "apoyo", "tipo_tiro"], max_selections=5,
                          format_func=gr.nombre_var)
    grafico(gr.categorias_paralelas(J, dims), "parcats")
    st.caption("Cada hilo es un grupo de lanzamientos con la misma combinación; el color dice qué pasó con el "
               "marcador del parcial (verde mejora, gris igual, naranja empeora, para quien lanza). Arrastra las "
               "categorías para reordenarlas y pasa el ratón para ver cuántos son.")

    st.html('<div class="bx-seccion">Tabla cruzada</div>')
    r1, r2, r3 = st.columns(3)
    fila = r1.selectbox("Filas", VARIABLES, index=VARIABLES.index("espacio"), format_func=gr.nombre_var)
    colu = r2.selectbox("Columnas", VARIABLES, index=VARIABLES.index("tipo_tiro"), format_func=gr.nombre_var)
    metricas_cruce = {"n": "Nº de lanzamientos", "mejora": "% que mejora el marcador",
                      "dist": "Distancia media a la blanca", "explosiva": "% acciones explosivas",
                      "ganado": "% parciales ganados"}
    metrica = r3.selectbox("Valor de cada celda", list(metricas_cruce), index=1, format_func=metricas_cruce.get)
    grafico(gr.matriz_cruzada(J, fila, colu, metrica), "cruce")

    with st.expander("¿Cómo se calculan estas variables?", icon=":material/help:"):
        st.markdown(f"""
Se deducen comparando la foto de la pista **antes** y **después** de cada lanzamiento, con los códigos de la
*Tabla de categorías y códigos Boccia*:

- **Espacio disponible (5)**: línea desde el centro de la línea delantera del box hasta la blanca. Una bola a
  menos de un radio de esa línea la tapa del todo (**OT**); a menos de un diámetro y medio, en parte por la
  izquierda o la derecha del lanzador (**OPI / OPD / OPID**). Si no, **ONO**.
- **Apoyo (6)**: **ABS** si hay alguna bola de color a menos de {int(me.RADIO_APOYO * 100)} cm de la blanca.
- **Tipo de tiro (9A)**: desplazamiento *relevante* = más de {int(me.UMBRAL_RELEVANTE * 100)} cm (o sacarla de
  la pista). **DES-B** mueve bolas de color, **DES-J** el jack, **COM** ambos. Si solo toca (se mueve algo menos
  o queda pegada), **REF**; si no toca nada, **COL**. **INV** = fuera; **PEN** = retirada por penalización.
- **Primer contacto (9B)**: de las bolas tocadas, la más cercana al punto de salida (al punto de caída si es
  aéreo). **SIM** si las dos primeras están casi a la misma distancia.
- **Acción explosiva**: por defecto DES-B, DES-J y COM (se puede cambiar en su pestaña).
""")

# ── 7. Secuencias ───────────────────────────────────────────────────────────
DISPAROS = {
    "blanco": "Coloca una bola en el blanco",
    "explosiva": "Hace una acción explosiva",
    "aerea": "Hace un tiro aéreo",
    "adelante": "Se pone por delante en el parcial",
    "tipo": "Hace un tipo de tiro concreto",
    "todo": "Cualquier lanzamiento",
}
with t_secuencias:
    intro("Qué pasa después de una situación: la respuesta del rival o el siguiente tiro propio.")
    st.html('<div class="bx-seccion">¿Qué pasa después de…?</div>')
    s1, s2, s3, s4 = st.columns([0.9, 1.5, 1.1, 2.1])
    quien = s1.segmented_control("Quién", ["Propio", "Rival"] if nombre_foco else ["Cualquiera"],
                                 default="Propio" if nombre_foco else "Cualquiera", required=True,
                                 key=f"seq_quien_{nombre_foco}",
                                 help="Con un jugador o equipo elegido arriba, analiza sus lanzamientos o los "
                                      "de sus rivales.")
    disparo = s2.selectbox("Cuando", list(DISPAROS), format_func=DISPAROS.get)
    if disparo == "blanco":
        umbral = s3.slider("A menos de (cm)", 5, 50, int(me.EN_EL_BLANCO * 100), 5)
    elif disparo == "tipo":
        tipo_disp = s3.selectbox("Tipo", list(me.TIPOS_TIRO), format_func=lambda t: f"{t} · {me.TIPOS_TIRO[t]}")
    respuesta = s4.segmented_control("Mirar", ["Respuesta del rival", "Siguiente propio", "Siguiente tiro"],
                                     default="Respuesta del rival", required=True, key="seq_resp")

    # Disparadores: con el foco, se miran todos los tiros de sus partidos (propios o rivales).
    T = L[L["id_partido"].isin(base["id_partido"]) & ~L["es_blanca"]]
    if nombre_foco:
        lado_p = T["id_partido"].map(lado_foco)
        propio_T = T[col_foco].eq(nombre_foco) if tipo_foco == "Jugador" else T["lado"].eq(lado_p)
        rival_T = T["lado"].ne(lado_p)
        T = T[propio_T if quien == "Propio" else rival_T]
    T = filtrar(T)
    mascara = {
        "blanco": lambda t: t["dist_blanca"] < (umbral / 100 if disparo == "blanco" else 0),
        "explosiva": lambda t: t["explosiva"],
        "aerea": lambda t: t["aerea"],
        "adelante": lambda t: t["margen_parcial_antes"].le(0) & t["margen_parcial_despues"].gt(0),
        "tipo": lambda t: t["tipo_tiro"].eq(tipo_disp if disparo == "tipo" else ""),
        "todo": lambda t: pd.Series(True, index=t.index),
    }[disparo]
    disparadores = T[mascara(T)]
    col_sig = {"Respuesta del rival": "sig_rival", "Siguiente propio": "sig_propio",
               "Siguiente tiro": "sig_cualquiera"}[respuesta]
    pares = me.tabla_siguiente(L, disparadores, col_sig)

    k = st.columns(5)
    k[0].metric("Situaciones", n_es(len(disparadores)))
    k[1].metric("Con respuesta", n_es(len(pares)), help="Las que tienen un lanzamiento después en el mismo parcial.")
    if len(pares):
        k[2].metric("Responde explosivo", pct(pares["explosiva"].sum(), len(pares)))
        k[3].metric("La respuesta mejora", pct(pares["efecto"].gt(0).sum(), len(pares)),
                    help="Para quien hace la respuesta: mejora su marcador del parcial.")
        k[4].metric("Respuesta a la blanca", f"{100 * pares['dist_blanca'].median():.0f} cm"
                    if pares["dist_blanca"].notna().any() else "—", help="Mediana de distancia final.")
    etiqueta = DISPAROS[disparo] + (f" (< {umbral} cm)" if disparo == "blanco" else "")
    c1, c2 = st.columns([1.5, 1], gap="large")
    with c1:
        grafico(gr.sankey_secuencia(pares, f"{quien}: {etiqueta.lower()}"), "sankey")
    with c2:
        if len(pares):
            st.html('<div class="bx-seccion">Cómo llega la respuesta</div>')
            grafico(gr.barras_categoria(100 * pares["llegada"].value_counts(normalize=True), "llegada",
                                        alto=200), "seq_llegada")
            st.html('<div class="bx-seccion">Según bolas que le quedan a quien responde</div>')
            g = pares.groupby("propias_restantes").agg(n=("efecto", "size"),
                                                       mejora=("efecto", lambda s: 100 * s.gt(0).mean()))
            st.dataframe(g.sort_index(ascending=False).reset_index(), width="stretch", hide_index=True,
                         column_config={
                "propias_restantes": st.column_config.NumberColumn("Bolas que le quedan"),
                "n": st.column_config.NumberColumn("Respuestas"),
                "mejora": st.column_config.ProgressColumn("Mejora el marcador", format="%.0f %%",
                                                          min_value=0, max_value=100)})
    if len(pares):
        top = pares["tipo_tiro"].value_counts()
        insight(f"Cuando {('el rival' if quien == 'Rival' else nombre_foco) if nombre_foco else 'un lado'} "
                f"{etiqueta[0].lower() + etiqueta[1:]}, lo más habitual después es "
                f"<b>{top.index[0]} · {me.TIPOS_TIRO[top.index[0]]}</b> ({pct(top.iloc[0], len(pares))}).",
                f"Esa respuesta consigue mejorar el marcador el <b>{pct(pares['efecto'].gt(0).sum(), len(pares))}"
                f"</b> de las veces.", icono="🔁")
        with st.expander("Ver la cadena de cada situación", icon=":material/list:"):
            vista = pares[["nombre_partido", "num_parcial", "d_id_bola", "d_nombre_jugador", "d_tipo_tiro",
                           "d_dist_blanca", "id_bola", "nombre_jugador", "tipo_tiro", "llegada", "dist_blanca",
                           "efecto_txt", "marcador_partido_antes"]].copy()
            vista[["d_dist_blanca", "dist_blanca"]] = (vista[["d_dist_blanca", "dist_blanca"]] * 100).round()
            st.dataframe(vista, hide_index=True, width="stretch", column_config={
                "nombre_partido": "Partido", "num_parcial": "Parcial", "d_id_bola": "Bola",
                "d_nombre_jugador": "Lanza", "d_tipo_tiro": "Tipo", "d_dist_blanca": "cm a la blanca",
                "id_bola": "→ Bola", "nombre_jugador": "→ Lanza", "tipo_tiro": "→ Tipo", "llegada": "→ Llegada",
                "dist_blanca": "→ cm a la blanca", "efecto_txt": "→ Efecto", "marcador_partido_antes": "Partido"})
    st.caption("Los filtros de arriba (parcial, situación, resultado y bolas restantes) se aplican a la situación "
               "de partida; la respuesta es el siguiente lanzamiento del mismo parcial.")

# ── 8. Precisión ────────────────────────────────────────────────────────────
with t_precision:
    intro("Dónde queda cada bola respecto a la blanca y quién la deja más cerca.")
    p1, p2 = st.columns([1, 2])
    color_por = p1.segmented_control("Color", ["Tipo de tiro", "Lado"], default="Tipo de tiro", required=True,
                                     key="prec_color")
    tipos_prec = p2.multiselect("Tipos de tiro", list(me.TIPOS_TIRO), default=["COL", "REF"],
                                format_func=lambda t: f"{t} · {me.TIPOS_TIRO[t]}", key="prec_tipos")
    Q = J[J["tipo_tiro"].isin(tipos_prec)] if tipos_prec else J
    c1, c2 = st.columns([1, 1], gap="large")
    with c1:
        st.html('<div class="bx-seccion">Dónde queda cada bola respecto a la blanca</div>')
        grafico(gr.diana(Q, "lado" if color_por == "Lado" else "tipo_tiro", alto=600), "diana")
        if Q["dist_blanca"].notna().any():
            dist = Q["dist_blanca"].dropna()
            corto = (Q["dy"] < 0).mean()
            insight(f"<b>{pct((dist < 0.15).sum(), len(dist))}</b> de las bolas quedan a menos de 15 cm "
                    f"y <b>{pct((dist < 0.3).sum(), len(dist))}</b> a menos de 30 cm.",
                    f"Se quedan <b>{'cortas' if corto > 0.5 else 'largas'}</b> el {100 * max(corto, 1 - corto):.0f} "
                    "% de las veces (por delante o por detrás de la blanca).", icono="🎯")
    with c2:
        st.html('<div class="bx-seccion">Distancia final a la blanca por jugador</div>')
        grafico(gr.distancia_jugadores(Q), "dist_jug")
    c1, c2 = st.columns([1, 1], gap="large")
    with c1:
        st.html('<div class="bx-seccion">Todas las bolas sobre la pista</div>')
        grafico(gr.bolas_en_pista(Q, "lado" if color_por == "Lado" else "tipo_tiro", alto=900), "bolas_pista")
    with c2:
        st.html('<div class="bx-seccion">Mapa de calor de las bolas de color</div>')
        grafico(gr.mapa_calor_pista(Q, "densidad", False, alto=900), "calor_bolas")

# ── 9. Datos ────────────────────────────────────────────────────────────────
with t_datos:
    intro("Todos los lanzamientos filtrados, para revisarlos o descargarlos.")
    columnas = {
        "nombre_partido": "Partido", "competicion": "Competición", "fecha": "Fecha", "num_parcial": "Parcial",
        "orden": "Nº", "id_bola": "Bola", "nombre_jugador": "Jugador", "lado_nombre": "Lado", "box": "Box",
        "posicion_box": "Posición box", "llegada": "Llegada", "zona": "Zona", "dist_blanca": "A la blanca (m)",
        "tipo_tiro": "Tipo (9A)", "contacto": "Contacto (9B)", "secuencia": "Secuencia (9C)",
        "espacio": "Espacio (5)", "apoyo": "Apoyo (6)", "puntuacion_codigo": "Puntuación (10)",
        "efecto_txt": "Efecto", "situacion_parcial": "Situación parcial", "situacion_partido": "Situación partido",
        "marcador_partido_antes": "Partido antes", "resultado_parcial": "Resultado parcial",
        "propias_restantes": "Propias restantes", "desplazamiento_total": "Desplazamiento (m)",
    }
    tabla = D[list(columnas)].rename(columns=columnas)
    st.dataframe(tabla, hide_index=True, width="stretch", height=560, column_config={
        "Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
        "A la blanca (m)": st.column_config.NumberColumn(format="%.2f"),
        "Desplazamiento (m)": st.column_config.NumberColumn(format="%.2f")})
    st.download_button("Descargar CSV", tabla.to_csv(index=False).encode("utf-8-sig"),
                       file_name="boccia_lanzamientos.csv", mime="text/csv", icon=":material/download:")
