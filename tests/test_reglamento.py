"""Reglas del reglamento World Boccia 2025-2028 que aplica la pista.

Uso, desde la raíz: python -m pytest tests/test_reglamento.py
(o sin pytest: python tests/test_reglamento.py)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from componentes.pista import (CRUZ, boxes_de, en_cuadro_diana, en_zona_no_valida, pendientes_penalizacion,  # noqa: E402
                               punto_cruz, puntos_penalizacion, recolocar_blanca, siguiente_penalizacion,
                               siguientes)


def bola(id_, x=None, y=None, fuera=False):
    return {"id": id_, "color": id_[0], "box": 3, "x": x, "y": y, "fuera": fuera}


# ── 10.11: blanca empujada fuera ─────────────────────────────────────────────
def test_blanca_sacada_va_a_la_cruz():
    base = [bola("B", 2.0, 7.0), bola("R1", 2.1, 6.8)]
    trabajo = [bola("B", fuera=True), bola("R1", 2.1, 6.8), bola("A1", 2.0, 7.0)]
    assert recolocar_blanca(base, trabajo, "A1")
    blanca = trabajo[0]
    assert (blanca["x"], blanca["y"], blanca["fuera"]) == (*CRUZ, False)
    assert blanca["zona"] == "4I56"


def test_blanca_en_zona_no_valida_va_a_la_cruz():
    base = [bola("B", 3.0, 2.5)]
    trabajo = [bola("B", 3.0, 1.0), bola("R1", 3.0, 2.4)]      # empujada detrás de la V
    assert en_zona_no_valida(3.0, 1.0) and not en_zona_no_valida(3.0, 2.0)
    assert recolocar_blanca(base, trabajo, "R1")
    assert (trabajo[0]["x"], trabajo[0]["y"]) == CRUZ


def test_cruz_ocupada_delante_de_la_cruz():
    trabajo = [bola("B", fuera=True), bola("R1", 3.0, 5.0)]
    x, y = punto_cruz(trabajo)
    assert x == CRUZ[0] and y < CRUZ[1]                         # hacia la línea de lanzamiento
    assert abs((CRUZ[1] - y) - 0.09) < 0.011                   # justo una bola por delante


def test_lanzamiento_de_la_blanca_fuera_no_se_recoloca():
    # Si la propia blanca sale al lanzarla es no válida (10.5): no va a la cruz.
    assert not recolocar_blanca([], [bola("B", fuera=True)], "B")


def test_blanca_que_ya_estaba_fuera_no_se_mueve():
    base = [bola("B", fuera=True)]
    trabajo = [bola("B", fuera=True), bola("R1", 3.0, 4.0)]
    assert not recolocar_blanca(base, trabajo, "R1")
    assert trabajo[0]["fuera"]


def test_blanca_dentro_no_se_toca():
    base = [bola("B", 3.0, 6.0)]
    trabajo = [bola("B", 3.3, 6.4), bola("R1", 3.0, 6.0)]
    assert not recolocar_blanca(base, trabajo, "R1")
    assert (trabajo[0]["x"], trabajo[0]["y"]) == (3.3, 6.4)


# ── 16.2: bolas de penalización ─────────────────────────────────────────────
def test_cuadro_diana():
    assert en_cuadro_diana(3.0, 5.0)
    assert en_cuadro_diana(3.12, 4.88)
    assert not en_cuadro_diana(3.14, 5.0)                       # tocaría la línea (radio 4,25 cm)
    assert not en_cuadro_diana(None, None)


def test_orden_alterno_empieza_quien_recibio_la_primera():
    # Infracciones: azul (bola para rojo), azul (rojo), rojo (azul).
    inf = [{"color": "A", "bolas": 1}, {"color": "A", "bolas": 1}, {"color": "R", "bolas": 1}]
    tiros = []
    orden = []
    while (c := siguiente_penalizacion(inf, tiros)) is not None:
        orden.append(c)
        tiros.append({"color": c, "dentro": c == "R"})
    assert orden == ["R", "A", "R"]
    assert pendientes_penalizacion(inf, tiros) == {"R": 0, "A": 0}
    assert puntos_penalizacion(tiros) == {"R": 2, "A": 0}


def test_tarjeta_y_retirada_sin_bolas_no_dan_turno():
    inf = [{"color": "R", "bolas": 0, "tarjeta": True}]
    assert siguiente_penalizacion(inf, []) is None


def test_penalizacion_durante_la_fase_de_penalizaciones():
    # 16.2.4: infracción mientras se lanza -> otra bola para el contrario.
    inf = [{"color": "R", "bolas": 1}]
    tiros = [{"color": "A", "dentro": False}]
    inf.append({"color": "A", "bolas": 1})
    assert siguiente_penalizacion(inf, tiros) == "R"


def test_boxes_en_fase_de_penalizacion():
    # Parejas: rojo en 2 y 4, azul en 3 y 5. Al rojo le quedan 2 bolas y las lanza desde el box 4.
    boxes = boxes_de("Parejas", 1, [], box_penalizacion=4, pendientes={"R": 2, "A": 1})
    assert [b["restantes"] for b in boxes] == [0] * 6               # no quedan bolas de juego
    assert [b["pen"] for b in boxes] == [0, 0, 1, 2, 0, 0]          # azul espera en su primer box (3)
    assert [b["pen_activa"] for b in boxes] == [False, False, False, True, False, False]
    assert not any(b["blanca"] or b["diana"] for b in boxes)
    assert siguientes([], ("R", "R3")) == {"R": "R3", "A": None}
    # Sin penalizaciones: 6 bolas por color, nunca más.
    assert siguientes([bola(f"R{i}", 1, 1) for i in range(1, 7)]) == {"R": None, "A": "A1"}


def test_bolas_de_penalizacion_se_ven_en_el_box_del_no_penalizado():
    # Individual: infracción del rojo durante el juego -> bola de penalización para el azul (box 4).
    lanzadas = [bola("B", 3.0, 5.0), {**bola("A1", 3.1, 5.0), "box": 4}]
    pendientes = pendientes_penalizacion([{"color": "R", "bolas": 1}], [])
    boxes = {b["numero"]: b for b in boxes_de("Individual", 1, lanzadas, pendientes=pendientes)}
    assert boxes[4]["pen"] == 1 and not boxes[4]["pen_activa"]     # se ve, pero no se lanza aún (16.2)
    assert boxes[3]["pen"] == 0                                      # el penalizado no recibe nada
    assert (boxes[4]["cupo"], boxes[4]["restantes"]) == (6, 5)       # las bolas de juego no cambian


def test_bolas_de_penalizacion_en_el_box_elegido():
    # Equipos: azul en 2, 4 y 6. Sin elegir, al primero; si se elige uno válido, a ese.
    pend = {"R": 0, "A": 2}
    assert [b["pen"] for b in boxes_de("Equipos", 1, [], pendientes=pend)] == [0, 2, 0, 0, 0, 0]
    elegido = boxes_de("Equipos", 1, [], pendientes=pend, boxes_pen={"A": 6, "R": 4})   # 4 es azul: no vale para R
    assert [b["pen"] for b in elegido] == [0, 0, 0, 0, 0, 2]


def test_bolas_de_penalizacion_al_deshacer_y_al_terminar():
    inf = [{"color": "R", "bolas": 1}]
    # Ya lanzada la única bola: no queda ninguna en el box.
    pend = pendientes_penalizacion(inf, [{"color": "A", "dentro": True}])
    assert sum(b["pen"] for b in boxes_de("Individual", 1, [], box_penalizacion=0, pendientes=pend)) == 0
    # «Atrás» quita la infracción: los pendientes se recalculan y desaparece del box.
    assert sum(b["pen"] for b in boxes_de("Individual", 1, [], pendientes=pendientes_penalizacion([], []))) == 0
    # Partido terminado: no se dibujan.
    assert sum(b["pen"] for b in boxes_de("Individual", 1, [], activo=False,
                                          pendientes=pendientes_penalizacion(inf, []))) == 0


if __name__ == "__main__":
    pruebas = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for prueba in pruebas:
        prueba()
        print("OK", prueba.__name__)
    print(f"{len(pruebas)} pruebas superadas")
