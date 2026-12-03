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
    boxes = boxes_de("Parejas", 1, [], box_penalizacion=4)
    assert [b["restantes"] for b in boxes] == [0, 0, 0, 1, 0, 0]
    assert not any(b["blanca"] or b["diana"] for b in boxes)
    assert siguientes([], ("R", "R3")) == {"R": "R3", "A": None}
    # Sin penalizaciones: 6 bolas por color, nunca más.
    assert siguientes([bola(f"R{i}", 1, 1) for i in range(1, 7)]) == {"R": None, "A": "A1"}


if __name__ == "__main__":
    pruebas = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for prueba in pruebas:
        prueba()
        print("OK", prueba.__name__)
    print(f"{len(pruebas)} pruebas superadas")
