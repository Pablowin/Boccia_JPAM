"""Gráficos del análisis (Plotly).

Cada función recibe un DataFrame YA FILTRADO (salida de ``metricas``) y devuelve
una figura. Nada de Streamlit ni de SQL aquí.

Color (validado: separación para daltonismo deltaE >= 8 entre vecinos):
- Lados: rojo y azul de la app (identidad del lado, nunca otra cosa).
- Tipo de tiro: orden fijo de 5 tonos + grises para «fuera» y «retirada».
- Efecto / situación: verde (mejora) · gris · naranja (empeora), siempre con texto.
- Magnitud: una sola tonalidad (ámbar sobre la pista oscura, azul marino en claro).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from boccia.analisis.metricas import (ANCHO, APOYOS, CONTACTOS, CRUZ, EFECTOS, ESPACIOS, LADO_DIANA, LARGO,
                                      NOMBRE_LADO, RESULTADOS, SECUENCIAS, SITUACIONES, TIPOS_TIRO, zona)

# ── Paleta ──────────────────────────────────────────────────────────────────
COLOR_LADO = {"R": "#D62828", "A": "#1F4FC4"}
COLOR_LADO_NOMBRE = {"Rojo": "#D62828", "Azul": "#1F4FC4"}
COLOR_TIPO = {"COL": "#6a4ce2", "REF": "#f47230", "DES-B": "#00b894", "DES-J": "#f2a600",
              "COM": "#ee7fac", "INV": "#8a94a6", "PEN": "#475569"}
COLOR_EFECTO = {"Mejora": "#0aac23", "Igual": "#b8c0cc", "Empeora": "#f18a59"}
COLOR_SITUACION = {"Ganando": "#0aac23", "Empatando": "#b8c0cc", "Perdiendo": "#f18a59"}
COLOR_RESULTADO = {"Ganado": "#0aac23", "Empatado": "#b8c0cc", "Perdido": "#f18a59"}
SERIE = "#0F2742"                                  # una sola serie: azul marino de la app
TINTA, TINTA_2, REJILLA, EJE = "#16202B", "#64748B", "#E7EBF0", "#C2C9D3"
FUENTE = 'system-ui, -apple-system, "Segoe UI", sans-serif'
# Rampa secuencial clara (matrices) y rampa ámbar sobre la pista oscura (mapas de calor).
RAMPA_CLARA = [[0, "#EEF2F7"], [0.25, "#C9D6E6"], [0.5, "#8FA8C8"], [0.75, "#46679A"], [1, "#0F2742"]]
RAMPA_PISTA = [[0, "rgba(180,110,10,0.30)"], [0.25, "rgba(214,135,10,0.55)"], [0.5, "rgba(240,165,20,0.78)"],
               [0.75, "rgba(250,200,70,0.92)"], [1, "rgba(255,240,190,1)"]]
PISTA_FONDO, PISTA_MARCO, PISTA_LINEA = "#1C2838", "#0A1119", "rgba(255,255,255,0.92)"

ETIQUETAS = {
    "tipo_tiro": ("Tipo de tiro", TIPOS_TIRO), "contacto": ("Primer contacto", CONTACTOS),
    "secuencia": ("Secuencia de contactos", SECUENCIAS), "espacio": ("Espacio disponible", ESPACIOS),
    "apoyo": ("Apoyo", APOYOS), "posicion_box": ("Posición en el box", None), "llegada": ("Llegada", None),
    "zona_columna": ("Zona (columna)", None), "efecto_txt": ("Efecto en el marcador", None),
    "situacion_parcial": ("Situación en el parcial", None), "situacion_partido": ("Situación en el partido", None),
    "resultado_parcial": ("Resultado final del parcial", None), "lado_nombre": ("Lado", None),
    "nombre_jugador": ("Jugador", None), "num_parcial": ("Parcial", None), "box": ("Box", None),
    "extremidad": ("Extremidad", None), "propias_restantes": ("Bolas propias restantes", None),
}
ORDEN = {
    "tipo_tiro": list(TIPOS_TIRO), "contacto": list(CONTACTOS), "secuencia": list(SECUENCIAS),
    "espacio": list(ESPACIOS), "apoyo": list(APOYOS), "posicion_box": ["Delante", "Medio", "Atrás"],
    "llegada": ["Normal", "Salto", "Aérea"], "efecto_txt": list(EFECTOS),
    "situacion_parcial": list(SITUACIONES), "situacion_partido": list(SITUACIONES),
    "resultado_parcial": list(RESULTADOS), "lado_nombre": ["Rojo", "Azul"],
}


def nombre_var(col: str) -> str:
    return ETIQUETAS.get(col, (col, None))[0]


def _orden(col: str, valores) -> list:
    presentes = [v for v in pd.unique(pd.Series(list(valores)).dropna())]
    base = ORDEN.get(col)
    if base:
        return [v for v in base if v in presentes] + sorted(v for v in presentes if v not in base)
    try:
        return sorted(presentes)
    except TypeError:
        return presentes


def orden(col: str, valores) -> list:
    """Orden fijo de las categorías de una variable (el mismo en todos los gráficos)."""
    return _orden(col, valores)


def _base(fig: go.Figure, alto: int = 380, leyenda: bool = True, margen: dict | None = None) -> go.Figure:
    fig.update_layout(
        height=alto, font=dict(family=FUENTE, size=13, color=TINTA),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=margen or dict(l=10, r=10, t=36, b=10),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=EJE, font=dict(family=FUENTE, color=TINTA, size=13)),
        showlegend=leyenda,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title_text="",
                    font=dict(color=TINTA_2, size=12)),
        bargap=0.28, bargroupgap=0.08,
    )
    fig.update_xaxes(showgrid=False, linecolor=EJE, tickfont=dict(color=TINTA_2), title_font=dict(color=TINTA_2),
                     zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor=REJILLA, linecolor=EJE, tickfont=dict(color=TINTA_2), title_font=dict(color=TINTA_2),
                     zeroline=False, automargin=True)
    return fig


def vacio(texto: str = "Sin datos con estos filtros", alto: int = 260) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=texto, showarrow=False, font=dict(size=15, color=TINTA_2), x=0.5, y=0.5,
                       xref="paper", yref="paper")
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _base(fig, alto, leyenda=False)


# ── Pista ───────────────────────────────────────────────────────────────────
def pista(alto: int = 640, boxes: bool = True, rejilla: bool = True, rango_y: tuple | None = None) -> go.Figure:
    """Pista oficial vista desde arriba (m): línea de lanzamiento abajo, origen a la izquierda."""
    fig = go.Figure()
    y0 = -2.6 if boxes else -0.3
    formas = [
        dict(type="rect", x0=-0.25, y0=y0, x1=ANCHO + 0.25, y1=LARGO + 0.25, fillcolor=PISTA_MARCO,
             line_width=0, layer="below"),
        dict(type="rect", x0=0, y0=0, x1=ANCHO, y1=LARGO, fillcolor=PISTA_FONDO,
             line=dict(color=PISTA_LINEA, width=2), layer="below"),
    ]
    if rejilla:
        for x in np.arange(0.5, ANCHO, 0.5):
            formas.append(dict(type="line", x0=x, x1=x, y0=0, y1=LARGO, layer="below",
                               line=dict(color="rgba(255,255,255,0.07)" if x % 1 else "rgba(255,255,255,0.13)",
                                         width=1)))
        for y in range(1, int(LARGO)):
            formas.append(dict(type="line", x0=0, x1=ANCHO, y0=y, y1=y, layer="below",
                               line=dict(color="rgba(255,255,255,0.13)", width=1)))
    # Línea en V (zona no válida para la blanca), cruz y cuadro diana.
    formas.append(dict(type="path", path=f"M 0 3 L 3 1.5 L {ANCHO} 3", layer="below",
                       line=dict(color=PISTA_LINEA, width=2.5)))
    formas += [dict(type="line", x0=CRUZ[0] - 0.25, x1=CRUZ[0] + 0.25, y0=CRUZ[1], y1=CRUZ[1], layer="below",
                    line=dict(color=PISTA_LINEA, width=2)),
               dict(type="line", x0=CRUZ[0], x1=CRUZ[0], y0=CRUZ[1] - 0.25, y1=CRUZ[1] + 0.25, layer="below",
                    line=dict(color=PISTA_LINEA, width=2))]
    m = LADO_DIANA / 2
    formas.append(dict(type="rect", x0=CRUZ[0] - m, x1=CRUZ[0] + m, y0=CRUZ[1] - m, y1=CRUZ[1] + m,
                       layer="below", line=dict(color="rgba(255,255,255,0.55)", width=1, dash="dot")))
    if boxes:
        formas.append(dict(type="line", x0=0, x1=ANCHO, y0=0, y1=0, line=dict(color=PISTA_LINEA, width=4)))
        for n in range(1, 6):
            formas.append(dict(type="line", x0=n, x1=n, y0=-2.5, y1=0, layer="below",
                               line=dict(color="rgba(255,255,255,0.35)", width=1.5)))
        for n in range(1, 7):
            fig.add_annotation(x=n - 0.5, y=-2.25, text=f"Box {n}", showarrow=False,
                               font=dict(color="#8FA3B8", size=11))
    fig.update_layout(shapes=formas)
    # constrain="domain": se encoge el área del gráfico, nunca se amplían los rangos (si no, la
    # pista sale diminuta cuando el gráfico se dibuja en una pestaña oculta y luego cambia de tamaño).
    fig.update_xaxes(range=[-0.3, ANCHO + 0.3], visible=False, constrain="domain")
    fig.update_yaxes(range=list(rango_y) if rango_y else [y0 - 0.05, LARGO + 0.3], visible=False,
                     scaleanchor="x", scaleratio=1, constrain="domain", constraintoward="top")
    fig.update_layout(height=alto, margin=dict(l=0, r=0, t=8, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(family=FUENTE, color=TINTA),
                      hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=EJE, font=dict(family=FUENTE, color=TINTA)),
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(color=TINTA_2)),
                      dragmode="pan")
    return fig


BINS_DENSIDAD = 0.4


def _celdas(d: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Recuento por zona oficial (columnas de 0,5 m x franjas de 1 m): (centros x, centros y, z)."""
    cx = np.arange(0.25, ANCHO, 0.5)
    cy = np.arange(0.5, LARGO, 1.0)
    ix = np.clip((d["x"] / 0.5).astype(int), 0, len(cx) - 1)
    iy = np.clip(d["y"].astype(int), 0, len(cy) - 1)
    z = np.zeros((len(cy), len(cx)))
    np.add.at(z, (iy.to_numpy(), ix.to_numpy()), 1)
    return cx, cy, z


def escala_comun(grupos: list[pd.DataFrame], modo: str = "celdas", minimo: int = 10) -> float:
    """Máximo % (sobre el total de cada grupo) para pintar varios mapas con la MISMA escala.

    Los grupos con menos de ``minimo`` puntos no cuentan (con 2 blancas, una celda ya es el
    50 % y apagaría el resto de mapas); si todos son pequeños, cuentan todos.
    """
    validos = [g.dropna(subset=["x", "y"]) for g in grupos]
    grandes = [d for d in validos if len(d) >= minimo]
    tope = 0.0
    for d in grandes or validos:
        if d.empty:
            continue
        if modo == "densidad":
            h, _, _ = np.histogram2d(d["x"], d["y"], bins=[np.arange(0, ANCHO + BINS_DENSIDAD, BINS_DENSIDAD),
                                                           np.arange(0, LARGO + BINS_DENSIDAD, BINS_DENSIDAD)])
        else:
            h = _celdas(d)[2]
        tope = max(tope, 100 * h.max() / len(d))
    return tope or 1.0


def mapa_calor_pista(df: pd.DataFrame, modo: str = "celdas", puntos: bool = True, alto: int = 640,
                     etiqueta: str = "lanzamientos", *, porcentaje: bool = False, zmax: float | None = None,
                     barra: bool = True, boxes: bool = True) -> go.Figure:
    """Mapa de calor de posiciones finales (x, y en m) sobre la pista.

    - ``celdas``: recuento por zona oficial de la tabla de códigos (columna 1-6, mitad
      I/D, franja de 1 m): cada celda es un código como «3D45».
    - ``densidad``: estimación suave (contornos).

    Para comparar grupos de distinto tamaño: ``porcentaje=True`` (cada celda en % del
    grupo) y el mismo ``zmax`` en todos (ver ``escala_comun``).
    """
    fig = pista(alto=alto, boxes=boxes)
    d = df.dropna(subset=["x", "y"])
    if d.empty:
        fig.add_annotation(x=3, y=5.6, text="Sin datos con estos filtros", showarrow=False,
                           font=dict(color="#C9D4E0", size=15))
        return fig
    total = len(d)
    if modo == "densidad":
        # El nivel más bajo (sin datos) va transparente para que no tape la pista.
        escala = [[0, "rgba(0,0,0,0)"], [0.12, "rgba(0,0,0,0)"]] + \
                 [[0.12 + 0.88 * v, c] for v, c in RAMPA_PISTA[1:]]
        extra = dict(histnorm="percent") if porcentaje else {}
        if zmax is not None:
            extra.update(zauto=False, zmin=0, zmax=zmax, autocontour=False,
                         contours=dict(start=zmax * 0.06, end=zmax, size=zmax / 16, coloring="fill",
                                       showlines=False))
        else:
            extra.update(ncontours=16, contours=dict(coloring="fill", showlines=False))
        fig.add_trace(go.Histogram2dContour(
            x=d["x"], y=d["y"], colorscale=escala, showscale=False, hoverinfo="skip",
            xbins=dict(start=0, end=ANCHO, size=BINS_DENSIDAD), ybins=dict(start=0, end=LARGO, size=BINS_DENSIDAD),
            line=dict(width=0), **extra))
    else:
        cx, cy, z = _celdas(d)
        texto = [[zona(x, y) for x in cx] for y in cy]
        pct = 100 * z / total
        zz = np.where(z > 0, pct if porcentaje else z, np.nan)
        titulo = f"% de las {etiqueta} del grupo" if porcentaje else etiqueta.capitalize()
        fig.add_trace(go.Heatmap(
            x=cx, y=cy, z=zz, colorscale=RAMPA_PISTA, showscale=barra, xgap=2, ygap=2,
            customdata=np.dstack([texto, pct, z]), zmin=0, zmax=zmax if zmax is not None else np.nanmax(zz),
            colorbar=dict(title=dict(text=titulo, font=dict(color=TINTA_2, size=12), side="top"),
                          orientation="h", thickness=9, len=0.5, x=0.5, y=-0.01, yanchor="top",
                          tickfont=dict(color=TINTA_2), outlinewidth=0),
            hovertemplate="<b>%{customdata[2]:.0f}</b> " + etiqueta + " · %{customdata[1]:.0f} %<br>"
                          "Zona %{customdata[0]}<extra></extra>"))
        # Etiqueta solo en las celdas más frecuentes (rotulado selectivo).
        umbral = z.max() * 0.6 if z.max() >= 3 else math.inf
        for a in range(len(cy)):
            for b in range(len(cx)):
                if z[a, b] >= umbral:
                    fig.add_annotation(x=cx[b], y=cy[a], text=f"<b>{pct[a, b]:.0f}%</b>",
                                       showarrow=False, font=dict(color="#111923", size=11))
    if puntos:
        hover = d.get("hover", pd.Series([""] * len(d), index=d.index))
        fig.add_trace(go.Scatter(
            x=d["x"], y=d["y"], mode="markers", name=etiqueta.capitalize(), showlegend=False,
            marker=dict(size=6, color="rgba(255,255,255,0.85)", line=dict(color=PISTA_MARCO, width=1)),
            text=hover, hovertemplate="%{text}<extra></extra>"))
    fig.update_layout(margin=dict(l=0, r=0, t=8, b=56 if modo != "densidad" else 0))
    return fig


def bolas_en_pista(df: pd.DataFrame, color_por: str = "tipo_tiro", alto: int = 640) -> go.Figure:
    """Dónde quedó cada bola lanzada, coloreada por lado o por tipo de tiro."""
    fig = pista(alto=alto)
    d = df.dropna(subset=["x", "y"])
    if color_por == "lado":
        grupos = [(NOMBRE_LADO[l], COLOR_LADO[l], d[d["lado"] == l]) for l in ("R", "A")]
    else:
        grupos = [(f"{k} · {TIPOS_TIRO[k]}", COLOR_TIPO[k], d[d["tipo_tiro"] == k]) for k in TIPOS_TIRO]
    for nombre, color, g in grupos:
        if g.empty:
            continue
        fig.add_trace(go.Scatter(
            x=g["x"], y=g["y"], mode="markers", name=nombre,
            marker=dict(size=10, color=color, line=dict(color="rgba(255,255,255,0.85)", width=1.5)),
            text=g.get("hover"), hovertemplate="%{text}<extra></extra>"))
    return fig


def diana(df: pd.DataFrame, color_por: str = "lado", alto: int = 520) -> go.Figure:
    """Posición final de cada bola RESPECTO A LA BLANCA (cm): precisión a simple vista."""
    d = df.dropna(subset=["dx", "dy"])
    fig = go.Figure()
    # Escala según los datos: casi todas las bolas dentro, sin que un tiro perdido lo aplaste todo.
    alcance = float(np.hypot(d["dx"], d["dy"]).quantile(0.92)) if len(d) else 100
    lim = max(40.0, min(220.0, alcance * 1.15))
    anillos = [r for r in (15, 30, 50, 100, 200) if r <= lim]
    for r in anillos:
        fig.add_shape(type="circle", x0=-r, x1=r, y0=-r, y1=r, layer="below",
                      line=dict(color="#D5DCE5" if r != 15 else "#9DB0C8", width=1.2),
                      fillcolor="rgba(15,39,66,0.05)" if r == 15 else None)
        fig.add_annotation(x=0, y=r, text=f"{r} cm", showarrow=False, yanchor="bottom",
                           font=dict(size=10, color=TINTA_2), bgcolor="rgba(243,245,248,0.85)")
    if color_por == "lado":
        grupos = [(NOMBRE_LADO[l], COLOR_LADO[l], d[d["lado"] == l]) for l in ("R", "A")]
    else:
        grupos = [(f"{k} · {TIPOS_TIRO[k]}", COLOR_TIPO[k], d[d["tipo_tiro"] == k]) for k in TIPOS_TIRO]
    for nombre, color, g in grupos:
        if g.empty:
            continue
        fig.add_trace(go.Scatter(
            x=g["dx"], y=g["dy"], mode="markers", name=nombre, opacity=0.8,
            marker=dict(size=8, color=color, line=dict(color="#FFFFFF", width=1.2)),
            text=g.get("hover"), hovertemplate="%{text}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[0], y=[0], mode="markers", name="Blanca", showlegend=False, hoverinfo="skip",
                             marker=dict(size=16, color="#FFFFFF", line=dict(color="#6d5b45", width=2))))
    fig.update_xaxes(range=[-lim, lim], showgrid=False, zeroline=False, showticklabels=False, constrain="domain")
    fig.update_yaxes(range=[-lim, lim], showgrid=False, zeroline=False, scaleanchor="x", scaleratio=1,
                     showticklabels=False, constrain="domain")
    _base(fig, alto)
    fig.update_xaxes(showline=False)
    fig.update_yaxes(showline=False)
    fig.add_annotation(x=0, y=-lim + 4, text="↓ hacia la línea de lanzamiento", showarrow=False,
                       font=dict(size=11, color=TINTA_2))
    return fig


# ── Barras y matrices ───────────────────────────────────────────────────────
def eleccion_color(tabla: pd.DataFrame, alto: int | None = None) -> go.Figure:
    """Barra 100 % por equipo / jugador: qué parte de sus partidos juega con rojo y con azul."""
    if tabla.empty:
        return vacio()
    piv = tabla.pivot_table(index="nombre", columns="lado", values="porcentaje", fill_value=0)
    n = tabla.pivot_table(index="nombre", columns="lado", values="partidos", fill_value=0)
    piv = piv.reindex(columns=["R", "A"], fill_value=0)
    n = n.reindex(columns=["R", "A"], fill_value=0)
    piv = piv.sort_values(["R", "A"], ascending=False)
    n = n.loc[piv.index]
    fig = go.Figure()
    for l in ("R", "A"):
        fig.add_trace(go.Bar(
            y=piv.index, x=piv[l], orientation="h", name=f"Con {NOMBRE_LADO[l].lower()}",
            marker_color=COLOR_LADO[l], marker_line=dict(color="#FFFFFF", width=2), customdata=n[l],
            text=[f"{v:.0f} % · {k:.0f}" if v >= 18 else "" for v, k in zip(piv[l], n[l])], textposition="inside",
            insidetextanchor="middle", textfont=dict(color="#FFFFFF", size=12),
            hovertemplate="<b>%{x:.0f} %</b> con " + NOMBRE_LADO[l].lower() + " · %{customdata} partidos"
                          "<br>%{y}<extra></extra>"))
    fig.update_layout(barmode="stack", legend_traceorder="normal")
    fig.update_xaxes(range=[0, 100], ticksuffix=" %", showgrid=True, gridcolor="rgba(255,255,255,0)",
                     tickvals=[0, 25, 50, 75, 100])
    fig.update_yaxes(showgrid=False, autorange="reversed")
    return _base(fig, alto or max(220, 34 * len(piv) + 90))


def victorias_por_color(tabla: pd.DataFrame) -> go.Figure:
    if tabla.empty:
        return vacio()
    t = tabla.copy()
    tot = t.groupby("nombre")[["ganados", "partidos"]].sum()
    orden = (tot["ganados"] / tot["partidos"]).sort_values(ascending=False).index
    fig = go.Figure()
    for l in ("R", "A"):
        g = t[t["lado"] == l].set_index("nombre").reindex(orden)
        fig.add_trace(go.Bar(
            y=g.index, x=g["pct_victorias"].fillna(0), orientation="h", name=f"Con {NOMBRE_LADO[l].lower()}",
            marker_color=COLOR_LADO[l], customdata=np.stack([g["ganados"].fillna(0), g["partidos"].fillna(0)], 1),
            # «g/n» siempre visible: distingue 0 victorias de no haber jugado con ese color.
            text=["" if pd.isna(p) else f"{int(a)}/{int(p)}" for a, p in zip(g["ganados"], g["partidos"])],
            textposition="outside", cliponaxis=False, textfont=dict(color=TINTA_2, size=11),
            hovertemplate="<b>%{x:.0f} % de victorias</b> con " + NOMBRE_LADO[l].lower() +
                          "<br>%{customdata[0]:.0f} de %{customdata[1]:.0f} partidos · %{y}<extra></extra>"))
    fig.update_layout(barmode="group", legend_traceorder="normal")
    fig.update_xaxes(range=[0, 112], ticksuffix=" %", showgrid=True, gridcolor=REJILLA, tickvals=[0, 25, 50, 75, 100])
    fig.update_yaxes(showgrid=False, autorange="reversed")
    return _base(fig, max(240, 40 * len(orden) + 90))


def acciones_por_parcial(df: pd.DataFrame, n_parciales: pd.Series, media: bool = True) -> go.Figure:
    """Barras apiladas por parcial: nº de acciones de cada tipo (total o media por parcial jugado)."""
    if df.empty:
        return vacio()
    tabla = df.groupby(["num_parcial", "tipo_tiro"]).size().unstack(fill_value=0)
    if media:
        tabla = tabla.div(n_parciales.reindex(tabla.index).replace(0, np.nan), axis=0)
    fig = go.Figure()
    for k in TIPOS_TIRO:
        if k not in tabla:
            continue
        fig.add_trace(go.Bar(
            x=[f"Parcial {p}" for p in tabla.index], y=tabla[k], name=f"{k} · {TIPOS_TIRO[k]}",
            marker_color=COLOR_TIPO[k], marker_line=dict(color="#FFFFFF", width=2),
            hovertemplate="<b>%{y:.2f}</b> " + ("por parcial" if media else "acciones") +
                          f" · {TIPOS_TIRO[k]}<br>%{{x}}<extra></extra>"))
    tot = tabla.sum(axis=1)
    fig.add_trace(go.Scatter(x=[f"Parcial {p}" for p in tabla.index], y=tot, mode="text", showlegend=False,
                             text=[f"<b>{v:.1f}</b>" if media else f"<b>{v:.0f}</b>" for v in tot],
                             textposition="top center", textfont=dict(color=TINTA, size=13), hoverinfo="skip"))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(title_text="Media por parcial jugado" if media else "Nº de acciones",
                     range=[0, float(tot.max()) * 1.18 if len(tot) else 1])
    return _base(fig, 400)


def matriz_situacion(df: pd.DataFrame, valor: str = "explosiva", minimo: int = 3) -> go.Figure:
    """% de lanzamientos con ``valor`` según la situación en el parcial (filas) y en el partido (columnas)."""
    if df.empty:
        return vacio()
    g = df.groupby(["situacion_parcial", "situacion_partido"])[valor].agg(["mean", "size"])
    filas, cols = list(SITUACIONES), list(SITUACIONES)
    z = np.full((3, 3), np.nan)
    n = np.zeros((3, 3), dtype=int)
    for (a, b), r in g.iterrows():
        n[filas.index(a), cols.index(b)] = r["size"]
        if r["size"] >= minimo:
            z[filas.index(a), cols.index(b)] = 100 * r["mean"]
    texto = [[(f"<b>{z[i, j]:.0f} %</b><br><span style='font-size:11px'>n = {n[i, j]}</span>"
               if not np.isnan(z[i, j]) else (f"n = {n[i, j]}" if n[i, j] else "—")) for j in range(3)]
             for i in range(3)]
    fig = go.Figure(go.Heatmap(
        z=z, x=cols, y=filas,
        colorscale=RAMPA_CLARA, zmin=0, zmax=max(1, np.nanmax(z) if np.isfinite(z).any() else 1),
        text=texto, texttemplate="%{text}", textfont=dict(size=14), xgap=3, ygap=3, customdata=n,
        colorbar=dict(title=dict(text="%", font=dict(color=TINTA_2)), thickness=10, outlinewidth=0,
                      tickfont=dict(color=TINTA_2)),
        hovertemplate="<b>%{z:.0f} %</b> de %{customdata} lanzamientos<br>%{y} en el parcial · %{x} en el "
                      "partido<extra></extra>"))
    fig.update_yaxes(autorange="reversed", showgrid=False, title_text="Parcial (antes del tiro)")
    fig.update_xaxes(side="top", showline=False, title_text="Partido en ese momento")
    return _base(fig, 330, leyenda=False, margen=dict(l=10, r=10, t=10, b=10))


def ratio_jugadores(tabla: pd.DataFrame, destacado: str | None = None) -> go.Figure:
    """Explosivas frente a aéreas (por parcial jugado) de cada jugador; la diagonal es ratio 1:1.

    Solo se rotulan los extremos (los 3 más explosivos y los 3 más aéreos) y ``destacado``;
    el resto lleva su nombre en el tooltip.
    """
    if tabla.empty:
        return vacio()
    tabla = tabla.reset_index(drop=True)
    rotular = set(tabla.nlargest(3, "explosivas_pp").index) | set(tabla.nlargest(3, "aereas_pp").index)
    if destacado is not None:
        rotular |= set(tabla.index[tabla["nombre_jugador"] == destacado])
    m = float(max(tabla["aereas_pp"].max(), tabla["explosivas_pp"].max(), 0.5)) * 1.15
    fig = go.Figure()
    fig.add_shape(type="line", x0=0, y0=0, x1=m, y1=m, line=dict(color=EJE, width=1.5), layer="below")
    fig.add_annotation(x=m * 0.92, y=m * 0.92, text="1 : 1", showarrow=False, font=dict(color=TINTA_2, size=11),
                       textangle=-38, yshift=10)
    fig.add_annotation(x=m * 0.05, y=m * 0.97, text="Más explosivo ↑", showarrow=False, xanchor="left",
                       font=dict(color=TINTA_2, size=11))
    fig.add_annotation(x=m * 0.97, y=m * 0.05, text="Más aéreo →", showarrow=False, xanchor="right",
                       font=dict(color=TINTA_2, size=11))
    tam = 9 + 14 * np.sqrt(tabla["lanzamientos"] / tabla["lanzamientos"].max())
    color = [COLOR_TIPO["COM"] if n == destacado else SERIE for n in tabla["nombre_jugador"]]
    fig.add_trace(go.Scatter(
        x=tabla["aereas_pp"], y=tabla["explosivas_pp"], mode="markers",
        marker=dict(size=tam, color=color, opacity=0.8, line=dict(color="#FFFFFF", width=2)),
        customdata=np.stack([tabla["explosivas"], tabla["aereas"], tabla["ratio"], tabla["parciales"],
                             tabla["nombre_jugador"]], 1),
        hovertemplate="<b>%{customdata[4]}</b><br>Ratio explosivas / aéreas: <b>%{customdata[2]:.2f}</b>"
                      "<br>%{customdata[0]} explosivas · %{customdata[1]} aéreas"
                      "<br>en %{customdata[3]} parciales<extra></extra>", showlegend=False))
    orden = sorted(rotular, key=lambda i: (tabla.at[i, "nombre_jugador"] != destacado, -tabla.at[i, "explosivas_pp"]))
    obstaculos = list(zip(tabla["aereas_pp"], tabla["explosivas_pp"]))
    for i, (ax, ay, xa) in _colocar_etiquetas(tabla.loc[orden, "aereas_pp"], tabla.loc[orden, "explosivas_pp"],
                                              tabla.loc[orden, "nombre_jugador"], m, obstaculos).items():
        fig.add_annotation(x=tabla.at[i, "aereas_pp"], y=tabla.at[i, "explosivas_pp"], text=tabla.at[i, "nombre_jugador"],
                           ax=ax, ay=ay, xanchor=xa, showarrow=True, arrowhead=0, arrowwidth=1, arrowcolor=EJE,
                           standoff=6, font=dict(size=12, color=TINTA))
    pad = m * 0.04
    fig.update_xaxes(range=[-pad, m], title_text="Aéreas por parcial", showgrid=True, gridcolor=REJILLA,
                     zeroline=False)
    fig.update_yaxes(range=[-pad, m], title_text="Explosivas por parcial", zeroline=False)
    return _base(fig, 440, leyenda=False)


def _colocar_etiquetas(xs: pd.Series, ys: pd.Series, nombres: pd.Series, m: float,
                       obstaculos: list | None = None, ancho: float = 420, alto: float = 330) -> dict:
    """Coloca etiquetas sin que se pisen (voraz, en píxeles aproximados del área de dibujo).

    Entre etiquetas no se admite solape; con los puntos (``obstaculos``) se evita si se puede.
    Devuelve {índice: (ax, ay, xanchor)} con el desplazamiento en píxeles respecto al punto.
    """
    def pix(x, y):
        return x / m * ancho, alto - y / m * alto

    puntos = [(px - 8, py - 8, px + 8, py + 8) for px, py in (pix(x, y) for x, y in (obstaculos or []))]

    def choca(caja, cajas):
        return any(not (caja[2] < c[0] or caja[0] > c[2] or caja[3] < c[1] or caja[1] > c[3]) for c in cajas)

    candidatos = [(14, -16, "left"), (-14, -16, "right"), (14, 18, "left"), (-14, 18, "right"),
                  (24, -34, "left"), (-24, -34, "right"), (24, 36, "left"), (-24, 36, "right")]
    puestas, salida = [], {}
    for i, x, y, nombre in zip(xs.index, xs, ys, nombres):
        px, py = pix(x, y)
        w, h = 6.6 * len(str(nombre)) + 4, 16
        opciones = []
        for ax, ay, xa in candidatos:
            x0 = px + ax if xa == "left" else px + ax - w
            caja = (x0, py + ay - h / 2, x0 + w, py + ay + h / 2)
            dentro = caja[0] >= -30 and caja[2] <= ancho + 10 and caja[1] >= -10 and caja[3] <= alto
            if dentro and not choca(caja, puestas):
                opciones.append(((ax, ay, xa), caja, choca(caja, puntos)))
        if opciones:
            elegido, caja, _ = min(opciones, key=lambda o: o[2])  # primero las que no tapan puntos
            puestas.append(caja)
        else:
            elegido = candidatos[0]
        salida[i] = elegido
    return salida


def ratio_por_parcial(df: pd.DataFrame, n_parciales: pd.Series) -> go.Figure:
    """Explosivas y aéreas por número de parcial, de media por parcial jugado (misma unidad, un eje).

    Se divide por los parciales jugados de cada número: los parciales 5 y 6 solo existen en
    Equipos y, en total, saldrían siempre más bajos.
    """
    if df.empty:
        return vacio()
    g = df.groupby("num_parcial").agg(explosivas=("explosiva", "sum"), aereas=("aerea", "sum"))
    n = n_parciales.reindex(g.index).replace(0, np.nan)
    media = g.div(n, axis=0)
    x = [f"Parcial {p}" for p in g.index]
    fig = go.Figure()
    for col, nombre, color in (("explosivas", "Explosivas", COLOR_TIPO["DES-B"]),
                               ("aereas", "Aéreas", COLOR_TIPO["COL"])):
        fig.add_trace(go.Scatter(x=x, y=media[col], name=nombre, mode="lines+markers",
                                 line=dict(color=color, width=2), marker=dict(size=9, line=dict(color="#FFF", width=2)),
                                 customdata=g[col],
                                 hovertemplate=f"<b>%{{y:.2f}}</b> {nombre.lower()} por parcial "
                                               f"(%{{customdata}} en total)<extra></extra>"))
    r = g["explosivas"] / g["aereas"].replace(0, np.nan)
    for xi, yi, ri in zip(x, media.max(axis=1), r):
        if pd.notna(ri):
            fig.add_annotation(x=xi, y=yi, text=f"{ri:.1f} : 1", showarrow=False, yshift=18,
                               font=dict(size=11, color=TINTA_2))
    fig.update_yaxes(title_text="Media por parcial jugado", rangemode="tozero",
                     range=[0, float(media.max().max()) * 1.25 if len(media) else 1])
    fig.update_layout(hovermode="x unified")
    return _base(fig, 360)


def matriz_cruzada(df: pd.DataFrame, fila: str, col: str, metrica: str, minimo: int = 3) -> go.Figure:
    """Cruce de dos variables con una métrica por celda (nº, % mejora, distancia media...).

    Las celdas con menos de ``minimo`` lanzamientos no se colorean (solo se muestra su n).
    """
    d = df.dropna(subset=[fila, col])
    if d.empty:
        return vacio()
    funciones = {
        "n": ("Lanzamientos", lambda g: len(g), "{:.0f}"),
        "mejora": ("% que mejora el marcador", lambda g: 100 * g["efecto"].gt(0).mean(), "{:.0f} %"),
        "dist": ("Distancia media a la blanca (cm)", lambda g: 100 * g["dist_blanca"].mean(), "{:.0f}"),
        "explosiva": ("% acciones explosivas", lambda g: 100 * g["explosiva"].mean(), "{:.0f} %"),
        "ganado": ("% parciales ganados", lambda g: 100 * g["resultado_parcial"].eq("Ganado").mean(), "{:.0f} %"),
    }
    titulo, f, fmt = funciones[metrica]
    filas, cols = _orden(fila, d[fila]), _orden(col, d[col])
    z = np.full((len(filas), len(cols)), np.nan)
    n = np.zeros_like(z, dtype=int)
    for (a, b), g in d.groupby([fila, col]):
        i, j = filas.index(a), cols.index(b)
        n[i, j] = len(g)
        if metrica == "n" or len(g) >= minimo:
            z[i, j] = f(g)
    escala = RAMPA_CLARA[::-1] if metrica == "dist" else RAMPA_CLARA

    def celda(i: int, j: int) -> str:
        if metrica == "n":
            return "" if np.isnan(z[i, j]) else fmt.format(z[i, j])
        if np.isnan(z[i, j]):
            return f"<span style='font-size:11px'>n = {n[i, j]}</span>" if n[i, j] else ""
        return f"<b>{fmt.format(z[i, j])}</b><br><span style='font-size:10px'>n = {n[i, j]}</span>"

    texto = [[celda(i, j) for j in range(len(cols))] for i in range(len(filas))]
    fig = go.Figure(go.Heatmap(
        z=z, x=[str(c) for c in cols], y=[str(f_) for f_ in filas], colorscale=escala, text=texto,
        texttemplate="%{text}", textfont=dict(size=13), xgap=3, ygap=3, customdata=n, hoverongaps=False,
        colorbar=dict(title=dict(text="", font=dict(color=TINTA_2)), thickness=10, outlinewidth=0,
                      tickfont=dict(color=TINTA_2)),
        hovertemplate=f"<b>%{{z:.0f}}</b> · {titulo.lower()}<br>{nombre_var(fila)}: %{{y}}"
                      f"<br>{nombre_var(col)}: %{{x}}<br>n = %{{customdata}}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", title_text=nombre_var(fila), showgrid=False, type="category")
    fig.update_xaxes(title_text=nombre_var(col), side="top", type="category", showline=False)
    return _base(fig, max(300, 50 * len(filas) + 120), leyenda=False, margen=dict(l=10, r=10, t=10, b=10))


def categorias_paralelas(df: pd.DataFrame, dims: list[str]) -> go.Figure:
    """Flujo de lanzamientos a través de varias variables; el color es el efecto en el marcador."""
    d = df.dropna(subset=dims + ["efecto_txt"])
    if d.empty or not dims:
        return vacio()
    codigo = d["efecto_txt"].map({e: i for i, e in enumerate(EFECTOS)})
    dimensiones = []
    for c in dims:
        orden = _orden(c, d[c])
        dimensiones.append(go.parcats.Dimension(values=d[c].astype(str), label=nombre_var(c),
                                                categoryorder="array", categoryarray=[str(o) for o in orden]))
    dimensiones.append(go.parcats.Dimension(values=d["efecto_txt"], label="Efecto en el marcador",
                                            categoryorder="array", categoryarray=list(EFECTOS)))
    escala = [[0, COLOR_EFECTO["Mejora"]], [0.5, COLOR_EFECTO["Igual"]], [1, COLOR_EFECTO["Empeora"]]]
    fig = go.Figure(go.Parcats(
        dimensions=dimensiones, line=dict(color=codigo, colorscale=escala, cmin=0, cmax=2, shape="hspline"),
        hoveron="color", hoverinfo="count+probability", arrangement="freeform",
        labelfont=dict(size=13, color=TINTA), tickfont=dict(size=12, color=TINTA)))
    return _base(fig, 520, leyenda=False, margen=dict(l=40, r=40, t=40, b=20))


def sankey_secuencia(pares: pd.DataFrame, etiqueta_disparo: str) -> go.Figure:
    """Disparador -> qué tipo de tiro viene después -> qué efecto tiene ese tiro."""
    if pares.empty:
        return vacio("No hay lanzamientos posteriores para esta situación")
    tipos = [t for t in TIPOS_TIRO if t in set(pares["tipo_tiro"])]
    efectos = [e for e in EFECTOS if e in set(pares["efecto_txt"])]
    n_tipo = [int((pares["tipo_tiro"] == t).sum()) for t in tipos]
    n_efecto = [int((pares["efecto_txt"] == e).sum()) for e in efectos]
    total = len(pares)
    nodos = ([f"{total} situaciones"]
             + [f"{t} · {TIPOS_TIRO[t]} ({100 * n / total:.0f} %)" for t, n in zip(tipos, n_tipo)]
             + [f"{e} ({100 * n / total:.0f} %)" for e, n in zip(efectos, n_efecto)])
    colores = [SERIE] + [COLOR_TIPO[t] for t in tipos] + [COLOR_EFECTO[e] for e in efectos]
    src, dst, val, col = [], [], [], []
    for t, n in zip(tipos, n_tipo):
        src.append(0), dst.append(1 + tipos.index(t)), val.append(n), col.append(_alfa(COLOR_TIPO[t], 0.42))
    for (t, e), n in pares.groupby(["tipo_tiro", "efecto_txt"]).size().items():
        if t in tipos and e in efectos:
            src.append(1 + tipos.index(t)), dst.append(1 + len(tipos) + efectos.index(e))
            val.append(int(n)), col.append(_alfa(COLOR_EFECTO[e], 0.42))
    # Posiciones fijas: el orden de los tipos y efectos no cambia al filtrar.
    xs = [0.001] + [0.42] * len(tipos) + [0.999] * len(efectos)
    ys = [0.5] + _alturas(n_tipo) + _alturas(n_efecto)
    fig = go.Figure(go.Sankey(
        arrangement="fixed", valueformat=".0f", valuesuffix=" lanzamientos",
        node=dict(label=nodos, color=colores, pad=14, thickness=16, line=dict(color="#FFFFFF", width=1),
                  x=xs, y=ys, hovertemplate="<b>%{value}</b><br>%{label}<extra></extra>"),
        link=dict(source=src, target=dst, value=val, color=col,
                  hovertemplate="<b>%{value}</b><br>%{source.label} → %{target.label}<extra></extra>")))
    fig.update_layout(font=dict(size=13, color=TINTA))
    fig.add_annotation(x=0, y=1.06, xref="paper", yref="paper", text="<b>Situación</b>", showarrow=False,
                       xanchor="left", font=dict(size=12, color=TINTA_2), hovertext=etiqueta_disparo)
    fig.add_annotation(x=0.42, y=1.06, xref="paper", yref="paper", text="<b>Siguiente tiro</b>",
                       showarrow=False, xanchor="center", font=dict(size=12, color=TINTA_2))
    fig.add_annotation(x=1, y=1.06, xref="paper", yref="paper", text="<b>Efecto en el marcador</b>",
                       showarrow=False, xanchor="right", font=dict(size=12, color=TINTA_2))
    return _base(fig, 460, leyenda=False, margen=dict(l=10, r=10, t=40, b=10))


def _alturas(valores: list[int], hueco: float = 0.04) -> list[float]:
    """Centro (0-1, de arriba abajo) de cada nodo de una columna del Sankey, en orden."""
    total = sum(valores) or 1
    libre = 1 - hueco * (len(valores) - 1)
    ys, acum = [], 0.0
    for v in valores:
        alto = libre * v / total
        ys.append(min(0.999, max(0.001, acum + alto / 2)))
        acum += alto + hueco
    return ys


def _alfa(hex_: str, a: float) -> str:
    h = hex_.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def barras_categoria(serie: pd.Series, col: str, colores: dict | None = None, alto: int = 300,
                     sufijo: str = " %") -> go.Figure:
    """Barras horizontales de una distribución (en %), en el orden fijo de la variable."""
    if serie.empty:
        return vacio()
    orden = _orden(col, serie.index)
    s = serie.reindex(orden)
    etiquetas = [f"{k} · {ETIQUETAS[col][1][k]}" if ETIQUETAS.get(col, (0, None))[1] and k in ETIQUETAS[col][1]
                 else str(k) for k in s.index]
    fig = go.Figure(go.Bar(
        y=etiquetas, x=s.values, orientation="h",
        marker_color=[(colores or {}).get(k, SERIE) for k in s.index],
        text=[f"{v:.0f}{sufijo}" for v in s.values], textposition="outside", cliponaxis=False,
        textfont=dict(color=TINTA, size=12),
        hovertemplate="<b>%{x:.1f}" + sufijo + "</b><br>%{y}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showticklabels=False, range=[0, float(s.max()) * 1.25 if s.max() > 0 else 1])
    return _base(fig, alto, leyenda=False, margen=dict(l=10, r=30, t=10, b=10))


def momentum(df: pd.DataFrame, equipo_rojo: str, equipo_azul: str, margen_final: float | None = None) -> go.Figure:
    """Ventaja en el partido (rojo - azul) lanzamiento a lanzamiento.

    - Línea gruesa: marcador oficial (parciales ya cerrados). Cambia al terminar cada parcial.
    - Línea fina: «en vivo» = parciales cerrados + puntos provisionales del parcial en curso. Oscila
      mucho porque en boccia lanza siempre el lado que va perdiendo el parcial.
    - Rombos: acciones explosivas; triángulos: tiros aéreos (color = lado que lanza).
    """
    d = df.sort_values(["num_parcial", "id_observacion"]).reset_index(drop=True)
    if d.empty:
        return vacio()
    signo = d["lado"].map({"R": 1, "A": -1})
    vivo = (d["margen_partido_antes"] + d["efecto"]) * signo
    cerrado = d["margen_partido_cerrado"] * signo
    x = np.arange(1, len(d) + 1)
    fig = go.Figure()
    xs_of, ys_of = [], []
    for p, g in d.groupby("num_parcial"):
        i0, i1 = g.index.min() + 0.5, g.index.max() + 1.5
        if p % 2 == 0:
            fig.add_vrect(x0=i0, x1=i1, fillcolor="rgba(15,39,66,0.045)", line_width=0, layer="below")
        fig.add_annotation(x=(i0 + i1) / 2, y=1, yref="paper", text=f"Parcial {p}", showarrow=False,
                           yanchor="bottom", font=dict(size=11, color=TINTA_2))
        xs_of += [i0, i1]
        ys_of += [cerrado[g.index[0]]] * 2
    xs_of.append(len(d) + 0.5)
    ys_of.append(vivo.iloc[-1] if margen_final is None else margen_final)     # con bolas de penalización
    of = pd.Series(ys_of, dtype=float)
    fig.add_trace(go.Scatter(x=xs_of, y=of.clip(lower=0), mode="lines", line=dict(width=0, shape="hv"),
                             fill="tozeroy", fillcolor=_alfa(COLOR_LADO["R"], 0.16), hoverinfo="skip",
                             showlegend=False))
    fig.add_trace(go.Scatter(x=xs_of, y=of.clip(upper=0), mode="lines", line=dict(width=0, shape="hv"),
                             fill="tozeroy", fillcolor=_alfa(COLOR_LADO["A"], 0.16), hoverinfo="skip",
                             showlegend=False))
    fig.add_trace(go.Scatter(x=xs_of, y=ys_of, mode="lines", name="Marcador oficial (parciales cerrados)",
                             line=dict(color=SERIE, width=3.5, shape="hv"), hoverinfo="skip"))
    marcadores = [f"{a}-{b}" for a, b in _marcador(d)]
    texto = [f"<b>{m}</b> en vivo tras {r.id_bola} · {r.nombre_jugador}<br>{r.tipo_tiro} · "
             f"{TIPOS_TIRO.get(r.tipo_tiro, '')} · {r.llegada}" for m, r in zip(marcadores, d.itertuples())]
    fig.add_trace(go.Scatter(x=x, y=vivo, mode="lines+markers", name="En vivo (con el parcial en curso)",
                             line=dict(color="#8FA3B8", width=1.5, shape="hv"),
                             marker=dict(size=4, color="#8FA3B8"),
                             text=texto, hovertemplate="%{text}<extra></extra>"))
    for mascara, simbolo, nombre in ((d["explosiva"], "diamond", "Acción explosiva"),
                                     (d["aerea"], "triangle-up", "Tiro aéreo")):
        sel = d[mascara]
        if sel.empty:
            continue
        fig.add_trace(go.Scatter(
            x=x[sel.index], y=vivo[sel.index], mode="markers", name=nombre, hoverinfo="skip",
            marker=dict(symbol=simbolo, size=11, color=[COLOR_LADO[l] for l in sel["lado"]],
                        line=dict(color="#FFFFFF", width=1.5))))
    fig.add_hline(y=0, line=dict(color=EJE, width=1.5))
    lim = max(2, float(vivo.abs().max()) + 1)
    fig.add_annotation(x=0, xref="paper", y=lim * 0.92, text=f"▲ {equipo_rojo} por delante", showarrow=False,
                       xanchor="left", font=dict(size=11, color=COLOR_LADO["R"]))
    fig.add_annotation(x=0, xref="paper", y=-lim * 0.92, text=f"▼ {equipo_azul} por delante", showarrow=False,
                       xanchor="left", font=dict(size=11, color=COLOR_LADO["A"]))
    fig.update_yaxes(range=[-lim, lim], title_text="Ventaja (puntos)", dtick=1 if lim <= 8 else 2)
    fig.update_xaxes(title_text="Lanzamientos de color, en orden", showticklabels=False,
                     range=[0.5, len(d) + 0.6])
    _base(fig, 420, margen=dict(l=10, r=10, t=30, b=10))
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.14, x=0))
    return fig


def _marcador(d: pd.DataFrame):
    """Marcador (rojo, azul) del partido tras cada lanzamiento de ``d`` (ordenado)."""
    for r in d.itertuples():
        rojo, azul = map(int, r.marcador_partido_antes.split("-"))
        yield rojo - r.pts_R_antes + r.pts_R, azul - r.pts_A_antes + r.pts_A


def puntos_por_parcial(parciales: pd.DataFrame, nombres: dict) -> go.Figure:
    """Puntos medios por número de parcial de cada lado (barras agrupadas)."""
    if parciales.empty:
        return vacio()
    g = parciales.groupby("num_parcial")[["puntos_R", "puntos_A"]].mean()
    x = [f"Parcial {p}" for p in g.index]
    fig = go.Figure()
    for l in ("R", "A"):
        fig.add_trace(go.Bar(x=x, y=g[f"puntos_{l}"], name=nombres.get(l, NOMBRE_LADO[l]),
                             marker_color=COLOR_LADO[l],
                             hovertemplate="<b>%{y:.2f}</b> puntos de media<br>%{x}<extra></extra>"))
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Puntos por parcial (media)", rangemode="tozero")
    return _base(fig, 340)


def distancia_jugadores(df: pd.DataFrame) -> go.Figure:
    """Distancia final a la blanca (cm) de cada jugador: caja con todos los tiros."""
    d = df.dropna(subset=["dist_blanca"])
    if d.empty:
        return vacio()
    tope = float(100 * d["dist_blanca"].quantile(0.97)) * 1.1     # los tiros muy perdidos quedan fuera del eje
    orden = d.groupby("nombre_jugador")["dist_blanca"].median().sort_values().index
    fig = go.Figure()
    for nombre in orden:
        g = d[d["nombre_jugador"] == nombre]
        fig.add_trace(go.Box(
            x=100 * g["dist_blanca"], name=nombre, orientation="h", marker_color=SERIE, boxpoints="all",
            jitter=0.35, pointpos=0, marker=dict(size=5, opacity=0.45), line=dict(width=1.5),
            fillcolor="rgba(15,39,66,0.10)", showlegend=False,
            hovertemplate="<b>%{x:.0f} cm</b><br>%{y}<extra></extra>"))
    fig.update_xaxes(title_text="Distancia final a la blanca (cm) · mediana y cuartiles", range=[0, tope],
                     showgrid=True, gridcolor=REJILLA)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return _base(fig, max(260, 30 * len(orden) + 90), leyenda=False)


# ── Ficha de jugador ────────────────────────────────────────────────────────
COLOR_REF = "#9AA6B5"                              # la referencia (resto / otro jugador), en gris


def comparacion(tabla: pd.DataFrame, nombre_a: str, nombre_b: str, col: str | None = None,
                sufijo: str = " %", tope: float | None = None) -> go.Figure:
    """Gráfico de puntos «jugador frente a referencia» (columnas ``jugador`` y ``ref``).

    Una fila por categoría; la línea gris une los dos valores. Solo se rotula el valor
    del jugador (el de la referencia va en el tooltip).
    """
    t = tabla.dropna(subset=["jugador", "ref"], how="all")
    if t.empty:
        return vacio("Pocos lanzamientos para comparar")
    dic = ETIQUETAS.get(col, (None, None))[1] if col else None
    filas = [f"{k} · {dic[k]}" if dic and k in dic else str(k) for k in t.index]
    n_a = t["n_jugador"] if "n_jugador" in t else pd.Series(np.nan, index=t.index)
    n_b = t["n_ref"] if "n_ref" in t else pd.Series(np.nan, index=t.index)
    fig = go.Figure()
    xs, ys = [], []
    for y, a, b in zip(filas, t["jugador"], t["ref"]):
        if pd.notna(a) and pd.notna(b):
            xs += [a, b, None]
            ys += [y, y, None]
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=EJE, width=5), hoverinfo="skip",
                             showlegend=False))
    fig.add_trace(go.Scatter(
        x=t["ref"], y=filas, mode="markers", name=nombre_b,
        marker=dict(size=13, color=COLOR_REF, line=dict(color="#FFFFFF", width=2)),
        customdata=n_b, hovertemplate=f"<b>%{{x:.0f}}{sufijo}</b> · {nombre_b}<br>%{{y}} · n = %{{customdata}}"
                                      "<extra></extra>"))
    maximo = tope or float(np.nanmax(t[["jugador", "ref"]].to_numpy(dtype=float))) * 1.18 + 2

    def posicion(a: float, b: float) -> str:
        # A la derecha si va por delante de la referencia; a la izquierda si va por detrás y
        # hay sitio; si está pegado al eje, encima (si no, pisa el nombre de la fila).
        if pd.isna(b) or a >= b:
            return "middle right"
        return "middle left" if a >= maximo * 0.14 else "top center"

    lado = [posicion(a, b) for a, b in zip(t["jugador"], t["ref"])]
    fig.add_trace(go.Scatter(
        x=t["jugador"], y=filas, mode="markers+text", name=nombre_a,
        text=[f"{v:.0f}{sufijo}" if pd.notna(v) else "" for v in t["jugador"]], textposition=lado,
        textfont=dict(color=TINTA, size=12), cliponaxis=False,
        marker=dict(size=14, color=SERIE, line=dict(color="#FFFFFF", width=2)),
        customdata=n_a, hovertemplate=f"<b>%{{x:.0f}}{sufijo}</b> · {nombre_a}<br>%{{y}} · n = %{{customdata}}"
                                      "<extra></extra>"))
    fig.update_xaxes(range=[-maximo * 0.04, maximo], ticksuffix=sufijo, showgrid=True, gridcolor=REJILLA)
    fig.update_yaxes(autorange="reversed", showgrid=False, type="category")
    _base(fig, 44 * len(filas) + 90, margen=dict(l=10, r=24, t=36, b=10))
    fig.update_layout(legend=dict(traceorder="reversed"))
    return fig


def evolucion(tabla: pd.DataFrame, nombre_a: str, nombre_b: str) -> go.Figure:
    """Mediana de distancia a la blanca por trimestre: jugador frente a referencia (menos = mejor)."""
    if tabla.empty or tabla["jugador"].notna().sum() < 2:
        return vacio("Hacen falta al menos dos trimestres con 5 colocaciones o más", alto=300)
    x = list(tabla.index)
    validos = [i for i, v in enumerate(tabla["jugador"]) if pd.notna(v)]
    texto = [f"{v:.0f} cm" if i in (validos[0], validos[-1]) else "" for i, v in enumerate(tabla["jugador"])]
    # La etiqueta va al lado contrario de por donde llega (o sale) la línea, para no pisarla.
    vals = tabla["jugador"].to_numpy(dtype=float)
    posiciones = ["top center"] * len(vals)
    if len(validos) >= 2:
        i0, i1 = validos[0], validos[1]
        posiciones[i0] = "bottom center" if vals[i1] > vals[i0] else "top center"
        j0, j1 = validos[-2], validos[-1]
        posiciones[j1] = "bottom center" if vals[j0] > vals[j1] else "top center"
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=tabla["ref"], name=nombre_b, mode="lines+markers", connectgaps=True,
        line=dict(color=COLOR_REF, width=2), marker=dict(size=8, color=COLOR_REF, line=dict(color="#FFFFFF", width=2)),
        customdata=tabla["n_ref"], hovertemplate=f"<b>%{{y:.0f}} cm</b> · {nombre_b}<br>%{{x}} · %{{customdata}} "
                                                 "colocaciones<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=x, y=tabla["jugador"], name=nombre_a, mode="lines+markers+text", connectgaps=True, text=texto,
        textposition=posiciones, textfont=dict(color=TINTA, size=12), cliponaxis=False,
        line=dict(color=SERIE, width=2.5), marker=dict(size=10, color=SERIE, line=dict(color="#FFFFFF", width=2)),
        customdata=tabla["n_jugador"], hovertemplate=f"<b>%{{y:.0f}} cm</b> · {nombre_a}<br>%{{x}} · "
                                                     "%{customdata} colocaciones<extra></extra>"))
    tope = float(np.nanmax(tabla[["jugador", "ref"]].to_numpy(dtype=float))) * 1.25
    fig.add_annotation(x=0, xref="paper", y=tope * 0.97, text="↓ más cerca de la blanca = mejor", showarrow=False,
                       xanchor="left", yanchor="top", font=dict(size=11, color=TINTA_2))
    fig.update_yaxes(range=[0, tope], title_text="cm a la blanca (mediana)")
    fig.update_xaxes(type="category")
    _base(fig, 330)
    fig.update_layout(legend=dict(traceorder="reversed"))
    return fig


# ── Vista sencilla: pocos elementos, letra grande y todo rotulado ─────────────
GRIS_SUAVE = "#C3CCD8"


def _num(v: float, decimales: int) -> str:
    """Número a la española: 1740.5 -> «1.740,5»."""
    return f"{v:,.{decimales}f}".translate(str.maketrans(",.", ".,"))


def barras_simples(serie: pd.Series, color=SERIE, sufijo: str = " %", destacar=None, decimales: int = 0,
                   alto: int | None = None) -> go.Figure:
    """Barras horizontales con el valor escrito al final. ``destacar``: las que van en color (el resto en gris)."""
    s = serie.dropna()
    if s.empty:
        return vacio()
    if destacar is not None:
        marcar = {destacar} if isinstance(destacar, str) else set(destacar)
        colores = [SERIE if k in marcar else GRIS_SUAVE for k in s.index]
    elif isinstance(color, dict):
        colores = [color.get(k, SERIE) for k in s.index]
    else:
        colores = color
    texto = [_num(v, decimales) + sufijo for v in s.values]
    fig = go.Figure(go.Bar(
        y=[str(k) for k in s.index], x=s.values, orientation="h", marker_color=colores, text=texto,
        textposition="outside", cliponaxis=False, textfont=dict(size=15, color=TINTA),
        hovertemplate="%{y}: <b>%{text}</b><extra></extra>"))
    _base(fig, alto or 50 * len(s) + 24, leyenda=False, margen=dict(l=10, r=60, t=4, b=4))
    fig.update_layout(font=dict(size=15), bargap=0.32)
    fig.update_yaxes(autorange="reversed", showgrid=False, showline=False, tickfont=dict(size=15, color=TINTA),
                     ticksuffix="   ")
    fig.update_xaxes(visible=False, range=[0, float(s.max()) * 1.25 if s.max() > 0 else 1])
    return fig


def columnas_simples(tabla: pd.DataFrame, colores: dict | None = None, decimales: int = 1,
                     alto: int = 340) -> go.Figure:
    """Columnas por categoría (filas de ``tabla``); varias columnas de ``tabla`` se apilan.

    Encima de cada columna va el total; dentro de cada trozo, su valor si cabe.
    """
    if tabla.empty or not np.isfinite(tabla.to_numpy(dtype=float)).any():
        return vacio()
    x = [str(i) for i in tabla.index]
    varias = tabla.shape[1] > 1
    total = tabla.sum(axis=1)
    fig = go.Figure()
    for col in tabla.columns:
        v = tabla[col]
        fig.add_trace(go.Bar(
            x=x, y=v, name=str(col), marker_color=(colores or {}).get(col, SERIE),
            text=[_num(a, decimales) if varias and a >= total.max() * 0.09 else "" for a in v] if varias else None,
            textposition="inside", insidetextanchor="middle", textfont=dict(size=13, color="#FFFFFF"),
            hovertemplate=f"%{{x}} · {col}: <b>%{{y:.{decimales}f}}</b><extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=total, mode="text", text=[f"<b>{_num(t, decimales)}</b>" for t in total],
                             textposition="top center", textfont=dict(size=16, color=TINTA), hoverinfo="skip",
                             showlegend=False, cliponaxis=False))
    _base(fig, alto, leyenda=varias, margen=dict(l=10, r=10, t=40 if varias else 24, b=10))
    fig.update_layout(barmode="stack", font=dict(size=15), bargap=0.38)
    fig.update_yaxes(visible=False, range=[0, float(total.max()) * 1.22 or 1])
    fig.update_xaxes(tickfont=dict(size=15, color=TINTA), showline=False)
    return fig


def reparto_lista(tabla: pd.DataFrame, colores: dict, alto: int | None = None) -> go.Figure:
    """Una barra al 100 % por fila (p. ej. % con rojo y con azul de cada equipo), con el % escrito dentro."""
    if tabla.empty:
        return vacio()
    filas = [str(i) for i in tabla.index]
    fig = go.Figure()
    for col in tabla.columns:
        v = tabla[col].fillna(0)
        fig.add_trace(go.Bar(
            y=filas, x=v, name=str(col), orientation="h", marker_color=colores.get(col, SERIE),
            text=[f"{a:.0f} %" if a >= 12 else "" for a in v], textposition="inside", insidetextanchor="middle",
            textfont=dict(size=14, color="#FFFFFF"),
            hovertemplate=f"%{{y}} · {col}: <b>%{{x:.0f}} %</b><extra></extra>"))
    _base(fig, alto or 42 * len(filas) + 70, margen=dict(l=10, r=10, t=36, b=4))
    fig.update_layout(barmode="stack", font=dict(size=15), bargap=0.3, legend_traceorder="normal")
    fig.update_yaxes(autorange="reversed", showgrid=False, showline=False, tickfont=dict(size=15, color=TINTA),
                     ticksuffix="   ")
    fig.update_xaxes(visible=False, range=[0, 100])
    return fig
