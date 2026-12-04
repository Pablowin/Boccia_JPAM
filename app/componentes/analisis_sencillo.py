"""Vista sencilla del análisis: unas pocas preguntas, cada una con su respuesta en una frase y un gráfico.

Pensada para quien no quiere códigos ni tablas: palabras normales («golpe fuerte» en
vez de «acción explosiva DES-B»), «6 de cada 10» en vez de porcentajes con decimales
y solo tres filtros. La vista detallada (todas las pestañas) sigue en la página.
"""

from html import escape

import pandas as pd
import streamlit as st

from boccia.analisis import graficos as gr
from boccia.analisis import metricas as me

CONFIG = {"displayModeBar": False}

# Los tipos de tiro dichos con palabras normales.
TIPO = {
    "COL": "Colocar sin tocar",
    "REF": "Colocar tocando otra",
    "DES-B": "Golpear bolas",
    "DES-J": "Mover la blanca",
    "COM": "Golpe combinado",
    "INV": "Bola fuera",
    "PEN": "Retirada (sanción)",
}
TODOS, TODAS = "Todos los jugadores", "Todas"
CORTA, MEDIA, LARGA = "Corta (menos de 4,5 m)", "Media (de 4,5 a 6,5 m)", "Larga (más de 6,5 m)"

CSS = """
<style>
.st-key-s_filtros, [class*="st-key-sec_"] { background:#fff; border:1px solid var(--bx-borde); border-radius:20px;
  padding:20px 24px 14px; box-shadow:0 1px 2px rgba(16,24,40,.04), 0 6px 18px rgba(16,24,40,.05); }
.st-key-s_filtros { padding:14px 22px 6px; }
.st-key-s_filtros [data-testid="stWidgetLabel"] p { font-size:.95rem; font-weight:700; color:var(--bx-texto); }
.bx-preg { font-size:1.35rem; font-weight:800; color:var(--bx-texto); line-height:1.25; margin:0 0 6px; }
.bx-resp { font-size:1.08rem; line-height:1.6; color:#334155; margin:0 0 4px; }
.bx-resp b { color:var(--bx-texto); background:linear-gradient(transparent 58%, #FFE58A 58%); padding:0 2px; }
.bx-base { font-size:.85rem; color:var(--bx-suave); margin-top:2px; }
.bx-tiles { display:grid; grid-template-columns:repeat(4, minmax(0, 1fr)); gap:14px; margin:2px 0 6px; }
.bx-tile { background:#fff; border:1px solid var(--bx-borde); border-radius:18px; padding:16px 20px;
  box-shadow:0 1px 2px rgba(16,24,40,.04); }
.bx-tile .k { font-size:.92rem; font-weight:700; color:var(--bx-suave); }
.bx-tile .v { font-size:2.05rem; font-weight:800; color:var(--bx-texto); line-height:1.15; margin:4px 0 2px;
  white-space:nowrap; }
.bx-tile .n { font-size:.88rem; color:var(--bx-suave); }
@media (max-width: 900px) { .bx-tiles { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
</style>
"""


# ── Piezas ──────────────────────────────────────────────────────────────────
def _dec(v: float, decimales: int = 1) -> str:
    return f"{v:.{decimales}f}".replace(".", ",")


def _veces(frac: float) -> str:
    """0,63 -> «6 de cada 10 veces» (y «casi nunca» / «casi siempre» en los extremos)."""
    if pd.isna(frac):
        return "—"
    n = round(10 * frac)
    if n == 0:
        return "casi nunca" if frac > 0 else "nunca"
    if n == 10:
        return "casi siempre" if frac < 1 else "siempre"
    return f"{n} de cada 10 veces"


def _de10(frac: float) -> str:
    return "—" if pd.isna(frac) else f"{round(10 * frac)} de cada 10"


def _pregunta(texto: str) -> None:
    st.html(f'<div class="bx-preg">{texto}</div>')


def _respuesta(*frases: str) -> None:
    frases = [f for f in frases if f]
    if frases:
        st.html("".join(f'<div class="bx-resp">{f}</div>' for f in frases))


def _base_txt(texto: str) -> None:
    st.html(f'<div class="bx-base">{texto}</div>')


def _grafico(fig, key: str) -> None:
    st.plotly_chart(fig, width="stretch", config=CONFIG, key=key, theme=None)


def _tiles(tiles: list[tuple[str, str, str]]) -> None:
    st.html('<div class="bx-tiles">' + "".join(
        f'<div class="bx-tile"><div class="k">{escape(k)}</div><div class="v">{escape(v)}</div>'
        f'<div class="n">{escape(n)}</div></div>' for k, v, n in tiles) + "</div>")


def _n(n: float) -> str:
    return f"{int(n):,}".replace(",", ".")


# ── Vista ───────────────────────────────────────────────────────────────────
def mostrar(datos: me.Datos, fuente: str) -> None:
    st.html(CSS)
    L = datos.lanzamientos
    P = datos.partidos[datos.partidos["jugado"]].copy()
    P["competicion"] = P["competicion"].fillna("Sin indicar")
    P["temporada"] = P["fecha"].dt.year

    # ── Filtros: de quién, competición y temporada ──
    jugadores = sorted(L["nombre_jugador"].dropna().unique())
    equipos = sorted(L["nombre_equipo"].dropna().unique())
    quienes = [TODOS] + [f"Jugador · {j}" for j in jugadores] + [f"Equipo · {e}" for e in equipos]
    temporadas = sorted(int(a) for a in P["temporada"].dropna().unique())
    with st.container(key="s_filtros"):
        f1, f2, f3 = st.columns([1.6, 1, 0.8])
        quien = f1.selectbox("¿De quién?", quienes, key=f"s_quien_{fuente}",
                             help="Elige un jugador o un equipo para ver solo sus datos. Puedes escribir para "
                                  "buscar.")
        comp = f2.selectbox("Competición", [TODAS] + sorted(P["competicion"].unique()), key=f"s_comp_{fuente}")
        if temporadas:
            temp = f3.selectbox("Temporada", [TODAS] + [str(a) for a in temporadas], key=f"s_temp_{fuente}")
        else:
            temp = f3.selectbox("Temporada", ["Sin fechas"], disabled=True, key=f"s_sin_temp_{fuente}")

    P_f = P if comp == TODAS else P[P["competicion"] == comp]
    if temporadas and temp != TODAS:
        P_f = P_f[P_f["temporada"] == int(temp)]
    base = L[L["id_partido"].isin(P_f["id_partido"])]
    nombre = tipo_foco = None
    if quien == TODOS:
        propios = base
    else:
        tipo_foco, nombre = quien.split(" · ", 1)
        col = "nombre_jugador" if tipo_foco == "Jugador" else "nombre_equipo"
        propios = base[base[col] == nombre]
    if propios.empty:
        donde = " y ".join(x for x in (comp if comp != TODAS else "", temp if temp not in (TODAS, "Sin fechas")
                                       else "") if x)
        st.info(f"{'No hay datos de ' + nombre if nombre else 'No hay partidos'} con esa selección"
                f"{' (' + donde + ')' if donde else ''}. Prueba con otra competición o temporada.")
        return

    tiros = propios[~propios["es_blanca"] & ~propios["tipo_tiro"].eq("PEN")]
    n_part = propios["id_partido"].nunique()
    parc = propios.drop_duplicates("id_parcial")

    # ── Cuatro datos de un vistazo ──
    colocar = tiros[tiros["tipo_tiro"].isin(["COL", "REF"])]["dist_blanca"].dropna()
    fuertes = tiros["explosiva"].mean() if len(tiros) else float("nan")
    if nombre:
        ganados = parc["resultado_parcial"].eq("Ganado")
        t2 = ("Parciales ganados", _de10(ganados.mean()), f"{_n(ganados.sum())} de {_n(len(parc))} parciales")
    else:
        t2 = ("Parciales jugados", _n(len(parc)), f"en {_n(n_part)} partidos")
    _tiles([
        ("Partidos", _n(n_part), f"jugados por {nombre}" if nombre else
         (comp if comp != TODAS else "todas las competiciones") + (f" · {temp}" if temporadas and temp != TODAS
                                                                     else "")),
        t2,
        ("Distancia a la blanca", f"{100 * colocar.median():.0f} cm" if len(colocar) else "—",
         "lo normal al colocar una bola"),
        ("Golpes fuertes", _de10(fuertes), "tiros golpean otras bolas"),
    ])

    _seccion_blanca(propios, nombre, fuente, L)
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        _seccion_color(P_f, base, nombre, tipo_foco)
    with c2:
        _seccion_fuerte_aire(tiros)
        _seccion_que_tiro(tiros)
    _seccion_por_parcial(tiros, propios, nombre)
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        _seccion_despues(tiros, nombre, datos.lanzamientos)
    with c2:
        _seccion_ranking(base, nombre, tipo_foco)

    with st.expander("¿Qué significa cada cosa?", icon=":material/help:"):
        st.markdown(
            "- **Golpe fuerte**: un tiro que mueve otras bolas o la blanca (más de 10 cm).\n"
            "- **Por el aire**: la bola se lanza alta y cae sin rodar hasta el sitio.\n"
            "- **Colocar sin tocar / tocando otra**: dejar la bola cerca de la blanca, sin tocar nada o "
            "apoyándose en otra bola.\n"
            "- **El tiro sale bien**: después de lanzarlo, quien tira va mejor en el marcador del parcial que "
            "antes.\n"
            "- **Camino libre / tapado**: si hay o no bolas entre el box de quien lanza y la blanca.\n"
            "- **Distancia a la blanca**: lo normal (la mitad de las bolas quedan más cerca y la otra mitad más "
            "lejos).\n\n"
            "¿Quieres más detalle (todos los filtros, cruces de variables, partido a partido)? Activa "
            "**Vista detallada** arriba a la derecha.")


# ── 1. Blanca ───────────────────────────────────────────────────────────────
def _seccion_blanca(propios: pd.DataFrame, nombre: str | None, fuente: str, L: pd.DataFrame) -> None:
    with st.container(key="sec_blanca"):
        B = propios[propios["blanca_valida"]]
        c_txt, c_mapa = st.columns([1.25, 1], gap="large")
        with c_txt:
            _pregunta("¿Dónde se lanza la blanca?")
            res = st.segmented_control("Parciales", ["Todos", "Ganados", "Perdidos"], default="Todos",
                                       required=True, key="s_blanca_res")
            nums = [str(p) for p in sorted(L["num_parcial"].dropna().unique())]
            parcial = st.segmented_control("Parcial número", ["Todos"] + nums, default="Todos", required=True,
                                           key=f"s_blanca_parc_{fuente}")
            if res != "Todos":
                B = B[B["resultado_parcial"] == res[:-1]]
            if parcial != "Todos":
                B = B[B["num_parcial"] == int(parcial)]
            B = B.dropna(subset=["x", "y"])
            if B.empty:
                _respuesta("No hay blancas con esta selección.")
            else:
                lado = pd.cut(B["x"], [-1, 2, 4, 99], labels=["a la izquierda", "al centro", "a la derecha"])
                lados = lado.value_counts(normalize=True)
                largo = pd.cut(B["y"], [-1, 4.5, 6.5, 99], labels=[CORTA, MEDIA, LARGA])
                largos = largo.value_counts(normalize=True).reindex([CORTA, MEDIA, LARGA]).fillna(0)
                donde = f"<b>{lados.idxmax()}</b>" if lados.max() >= 0.45 else "<b>repartida a lo ancho</b>"
                distancia = largos.idxmax().split(" (")[0].lower()
                quien = f"{escape(nombre)} lanza" if nombre else "Se lanza"
                frases = [f"{quien} la blanca sobre todo {donde} y a distancia <b>{distancia}</b> "
                          f"({_de10(largos.max())} blancas)."]
                if res == "Todos":
                    gana = B["resultado_parcial"].eq("Ganado").mean()
                    quien_gana = f"Cuando {escape(nombre)} lanza la blanca, gana" if nombre else                         "Quien lanza la blanca gana"
                    frases.append(f"{quien_gana} el parcial <b>{_veces(gana)}</b>.")
                _respuesta(*frases)
                st.html('<div class="bx-base" style="margin-top:14px;font-weight:700;color:var(--bx-texto)">'
                        "¿Corta, media o larga?</div>")
                _grafico(gr.barras_simples(100 * largos, destacar=largos.idxmax()), "s_blanca_largo")
                pocas = " · son pocas, tómalo con cautela" if len(B) < 10 else ""
                _base_txt(f"Basado en {_n(len(B))} blancas{pocas}. Distancias medidas desde la línea de "
                          "lanzamiento.")
        with c_mapa:
            _grafico(gr.mapa_calor_pista(B, "celdas", False, alto=620, etiqueta="blancas", barra=False),
                     "s_blanca_mapa")
            _base_txt("Las casillas más claras son donde más cae la blanca. Abajo, los boxes desde donde se "
                      "lanza.")


# ── 2. Color ────────────────────────────────────────────────────────────────
def _seccion_color(P_f: pd.DataFrame, base: pd.DataFrame, nombre: str | None, tipo_foco: str | None) -> None:
    with st.container(key="sec_color"):
        _pregunta("¿Rojo o azul?")
        partidos = P_f[P_f["id_partido"].isin(base["id_partido"])]
        colores = gr.COLOR_LADO_NOMBRE
        if nombre:
            tabla = me.eleccion_color(partidos, base, "jugador" if tipo_foco == "Jugador" else "equipo")
            tabla = tabla[tabla["nombre"] == nombre].set_index("lado_nombre").reindex(["Rojo", "Azul"])
            if tabla["partidos"].fillna(0).sum() == 0:
                _respuesta("Sin partidos con esta selección.")
                return
            rojo = tabla.at["Rojo", "porcentaje"] / 100 if pd.notna(tabla.at["Rojo", "porcentaje"]) else 0
            frases = [f"{escape(nombre)} juega con <b>rojo {_veces(rojo)}</b>."]
            gana = {c: tabla.at[c, "pct_victorias"] for c in ("Rojo", "Azul")
                    if pd.notna(tabla.at[c, "partidos"]) and tabla.at[c, "partidos"] >= 3}
            if len(gana) == 2 and abs(gana["Rojo"] - gana["Azul"]) >= 10:
                mejor = max(gana, key=gana.get)
                frases.append(f"Le va mejor con <b>{mejor.lower()}</b>: gana {_veces(gana[mejor] / 100)} "
                              f"(con {('azul' if mejor == 'Rojo' else 'rojo')}, "
                              f"{_veces(gana['Azul' if mejor == 'Rojo' else 'Rojo'] / 100)}).")
            elif len(gana) == 2:
                frases.append("Gana más o menos lo mismo con un color que con otro.")
            _respuesta(*frases)
            serie = tabla["porcentaje"].fillna(0).rename(index={"Rojo": "Con rojo", "Azul": "Con azul"})
            _grafico(gr.barras_simples(serie, color={"Con rojo": colores["Rojo"], "Con azul": colores["Azul"]}),
                     "s_color_foco")
            _base_txt(f"Basado en {_n(tabla['partidos'].sum())} partidos.")
        else:
            tabla = me.eleccion_color(partidos, base, "equipo")
            reparto = tabla.pivot_table(index="nombre", columns="lado_nombre", values="porcentaje", fill_value=0) \
                .reindex(columns=["Rojo", "Azul"], fill_value=0).sort_values("Rojo", ascending=False)
            ganador = partidos["ganador"].value_counts()
            n = ganador.sum()
            frases = []
            if n:
                r, a = ganador.get("R", 0) / n, ganador.get("A", 0) / n
                if abs(r - a) < 0.08:
                    frases.append("Ganar no depende del color: <b>rojo y azul ganan más o menos lo mismo</b>.")
                else:
                    mejor, peor = ("rojo", "azul") if r > a else ("azul", "rojo")
                    frases.append(f"Gana más el <b>{mejor}</b>: {_veces(max(r, a))}, frente a "
                                  f"{_veces(min(r, a))} el {peor}.")
            frases.append("Con qué color juega cada equipo:")
            _respuesta(*frases)
            _grafico(gr.reparto_lista(reparto, colores), "s_color_equipos")
            _base_txt(f"Basado en {_n(len(partidos))} partidos.")


# ── 3. Golpes fuertes frente a tiros por el aire ────────────────────────────
def _seccion_fuerte_aire(tiros: pd.DataFrame) -> None:
    with st.container(key="sec_aire"):
        _pregunta("¿Golpes fuertes o tiros por el aire?")
        n_fuerte, n_aire = int(tiros["explosiva"].sum()), int(tiros["aerea"].sum())
        if n_aire == 0 and n_fuerte == 0:
            _respuesta("Ni golpes fuertes ni tiros por el aire con esta selección.")
            return
        if n_aire == 0:
            _respuesta(f"Hay <b>{_n(n_fuerte)} golpes fuertes</b> y ningún tiro por el aire.")
        else:
            r = n_fuerte / n_aire
            txt = f"<b>{_dec(r)} golpes fuertes</b>" if abs(r - round(r)) >= 0.05 else \
                f"<b>{round(r)} golpe{'s' if round(r) != 1 else ''} fuerte{'s' if round(r) != 1 else ''}</b>"
            _respuesta(f"Por cada tiro por el aire hay {txt}.")
        serie = pd.Series({"Golpes fuertes": n_fuerte, "Por el aire": n_aire})
        _grafico(gr.barras_simples(serie, color={"Golpes fuertes": gr.SERIE, "Por el aire": gr.GRIS_SUAVE},
                                   sufijo=" tiros"), "s_aire")
        _base_txt(f"De {_n(len(tiros))} tiros de color.")


# ── 4. Golpes fuertes por parcial ───────────────────────────────────────────
SEPARAR = {
    "No separar": None,
    "Cómo acabó el parcial": ("resultado_parcial",
                              {"Ganado": "Parcial ganado", "Empatado": "Parcial empatado",
                               "Perdido": "Parcial perdido"}, gr.COLOR_RESULTADO),
    "Cómo iba el partido": ("situacion_partido",
                            {"Ganando": "Iba ganando", "Empatando": "Iba empatado", "Perdiendo": "Iba perdiendo"},
                            gr.COLOR_SITUACION),
}


def _seccion_por_parcial(tiros: pd.DataFrame, propios: pd.DataFrame, nombre: str | None) -> None:
    with st.container(key="sec_parcial"):
        n_parc = propios.groupby("num_parcial")["id_parcial"].nunique()
        X = tiros[tiros["explosiva"]]
        _pregunta("¿Cuántos golpes fuertes hay en cada parcial?")
        sep = st.segmented_control("Separar según", list(SEPARAR), default="No separar", required=True,
                                   key="s_parcial_sep",
                                   help="Cómo acabó el parcial para quien lanza, o cómo iba el partido justo "
                                        "antes del golpe.")
        c_txt, c_graf = st.columns([1, 1.6], gap="large")
        with c_txt:
            media = len(X) / max(1, propios["id_parcial"].nunique())
            de_quien = f" de {escape(nombre)}" if nombre else " (sumando los dos lados)"
            frases = [f"De media hay <b>{_dec(media)} golpes fuertes{de_quien}</b> en cada parcial."]
            por_parc = X.groupby("num_parcial").size().reindex(n_parc.index, fill_value=0) / n_parc
            if len(por_parc) > 1 and por_parc.max() > 0:
                if (por_parc.max() - por_parc.min()) < 0.12 * por_parc.mean():
                    frases.append("Es <b>parecido en todos los parciales</b>.")
                else:
                    frases.append(f"Donde más hay es en el <b>parcial {por_parc.idxmax()}</b> "
                                  f"({_dec(por_parc.max())} por parcial) y donde menos, en el "
                                  f"<b>parcial {por_parc.idxmin()}</b> ({_dec(por_parc.min())}).")
            if SEPARAR[sep] and len(X):
                col, nombres, _ = SEPARAR[sep]
                cuenta = X[col].value_counts(normalize=True)
                frase_grupo = {"resultado_parcial": lambda k: f"en parciales que acaban <b>{k.lower()}s</b>",
                               "situacion_partido": lambda k: f"cuando quien golpea <b>iba "
                                                              f"{'empatado' if k == 'Empatando' else k.lower()}"
                                                              f"</b> en el partido"}[col]
                frases.append(f"La mayoría llegan {frase_grupo(cuenta.idxmax())} ({_de10(cuenta.max())}).")
            _respuesta(*frases)
        with c_graf:
            if X.empty:
                _grafico(gr.vacio("No hay golpes fuertes con esta selección"), "s_parcial_vacio")
            else:
                if SEPARAR[sep]:
                    col, nombres, colores = SEPARAR[sep]
                    tabla = X.groupby(["num_parcial", col]).size().unstack(fill_value=0)
                    tabla = tabla.reindex(columns=[k for k in nombres if k in tabla.columns])
                    tabla = tabla.reindex(n_parc.index, fill_value=0).div(n_parc, axis=0)
                    tabla = tabla.rename(columns=nombres)
                    colores = {nombres[k]: v for k, v in colores.items()}
                else:
                    tabla = (X.groupby("num_parcial").size().reindex(n_parc.index, fill_value=0) / n_parc) \
                        .to_frame("Golpes fuertes")
                    colores = None
                tabla.index = [f"Parcial {p}" for p in tabla.index]
                _grafico(gr.columnas_simples(tabla, colores), "s_parcial")
                _base_txt("Golpes fuertes por parcial jugado (media).")


# ── 5. Qué tiro sale mejor ──────────────────────────────────────────────────
def _seccion_que_tiro(tiros: pd.DataFrame) -> None:
    with st.container(key="sec_tiro"):
        _pregunta("¿Qué tiro sale mejor?")
        t = tiros[tiros["tipo_tiro"].isin(["COL", "REF", "DES-B", "DES-J", "COM"])]
        g = t.groupby("tipo_tiro")["efecto"].agg(n="size", bien=lambda s: s.gt(0).mean())
        g = g[g["n"] >= 10].sort_values("bien", ascending=False)
        if g.empty:
            _respuesta("Hacen falta más tiros para saberlo.")
            return
        mejor = g.index[0]
        frases = [f"El que más veces sale bien es <b>{TIPO[mejor].lower()}</b>: {_veces(g.at[mejor, 'bien'])}."]
        libre = t[t["espacio"].eq("ONO")]["efecto"]
        tapado = t[t["espacio"].eq("OT")]["efecto"]
        if len(libre) >= 10 and len(tapado) >= 10:
            a, b = libre.gt(0).mean(), tapado.gt(0).mean()
            if abs(a - b) >= 0.05:
                frases.append(f"Con el camino <b>{'libre' if a > b else 'tapado'}</b> sale mejor: "
                              f"{_veces(max(a, b))}, frente a {_veces(min(a, b))} con el camino "
                              f"{'tapado' if a > b else 'libre'}.")
        _respuesta(*frases)
        serie = (100 * g["bien"]).rename(index=TIPO)
        _grafico(gr.barras_simples(serie, destacar=TIPO[mejor]), "s_tiro")
        _base_txt("Veces que el tiro mejora el marcador del parcial para quien lo lanza. Solo tipos con 10 tiros "
                  "o más.")


# ── 6. Qué pasa después ─────────────────────────────────────────────────────
DESPUES = {
    "Deja una bola pegada": ("deja una bola pegada a la blanca (a menos de 15 cm)",
                             lambda t: t["dist_blanca"] < me.EN_EL_BLANCO),
    "Da un golpe fuerte": ("da un golpe fuerte", lambda t: t["explosiva"]),
    "Tira por el aire": ("tira por el aire", lambda t: t["aerea"]),
}


def _seccion_despues(tiros: pd.DataFrame, nombre: str | None, todos: pd.DataFrame) -> None:
    with st.container(key="sec_despues"):
        _pregunta("¿Qué hace el rival después?")
        cuando = st.segmented_control("Cuando alguien…", list(DESPUES), default="Deja una bola pegada",
                                      required=True, key="s_despues")
        texto, mascara = DESPUES[cuando]
        pares = me.tabla_siguiente(todos, tiros[mascara(tiros)], "sig_rival")
        if pares.empty:
            _respuesta("No hay casos con esta selección.")
            return
        pares = pares[~pares["tipo_tiro"].eq("PEN")]
        reparto = pares["tipo_tiro"].map(TIPO).value_counts(normalize=True)
        sale_bien = pares["efecto"].gt(0).mean()
        quien = escape(nombre) if nombre else "un jugador"
        _respuesta(f"Cuando {quien} {texto}, lo que más hace el rival después es "
                   f"<b>{reparto.index[0].lower()}</b> ({_de10(reparto.iloc[0])}).",
                   f"Esa respuesta le sale bien al rival <b>{_veces(sale_bien)}</b>.")
        _grafico(gr.barras_simples(100 * reparto, destacar=reparto.index[0]), "s_despues_graf")
        _base_txt(f"Basado en {_n(len(pares))} casos.")


# ── 7. Quién deja la bola más cerca ─────────────────────────────────────────
def _seccion_ranking(base: pd.DataFrame, nombre: str | None, tipo_foco: str | None) -> None:
    with st.container(key="sec_ranking"):
        _pregunta("¿Quién deja la bola más cerca?")
        t = base[base["tipo_tiro"].isin(["COL", "REF"]) & base["dist_blanca"].notna()]
        g = t.groupby("nombre_jugador")["dist_blanca"].agg(["median", "size"])
        minimo = 20 if (g["size"] >= 20).sum() >= 5 else 5
        cm = (100 * g[g["size"] >= minimo].sort_values("median")["median"]).round()
        if cm.empty:
            _respuesta("Hacen falta más tiros para hacer la clasificación.")
            return
        puesto = {j: i + 1 for i, j in enumerate(cm.index)}
        frases = [f"<b>{escape(cm.index[0])}</b> es quien la deja más cerca: normalmente a "
                  f"<b>{cm.iloc[0]:.0f} cm</b> de la blanca."]
        top = cm.head(10)
        destacar = top.index[0]
        if nombre and tipo_foco == "Jugador":
            if nombre not in cm.index:
                frases.append(f"{escape(nombre)} no tiene tiros suficientes para entrar en la lista.")
            else:
                destacar = nombre
                if nombre != cm.index[0]:
                    frases.append(f"{escape(nombre)} está en el puesto <b>{puesto[nombre]} de {len(cm)}</b> "
                                  f"({cm[nombre]:.0f} cm).")
                if nombre not in top.index:
                    top = pd.concat([top, cm[[nombre]]])
        elif nombre:
            del_equipo = [j for j in cm.index if j in set(base.loc[base["nombre_equipo"] == nombre, "nombre_jugador"])]
            if del_equipo:
                mejor = del_equipo[0]
                frases.append(f"De {escape(nombre)}, quien mejor coloca es <b>{escape(mejor)}</b> "
                              f"(puesto {puesto[mejor]} de {len(cm)}).")
                top = pd.concat([top, cm[[j for j in del_equipo if j not in top.index]]])
                destacar = del_equipo
        _respuesta(*frases)
        _grafico(gr.barras_simples(top, sufijo=" cm", destacar=destacar), "s_ranking")
        _base_txt(f"Distancia normal al colocar una bola. Solo jugadores con {minimo} colocaciones o más.")
