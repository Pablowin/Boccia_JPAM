"""Puente entre la aplicación Streamlit y el paquete de base de datos."""

import sys
from pathlib import Path


_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from boccia.config import PATH_DB
from boccia.db.conexion import crear_tablas
from boccia.db.repositorio import (
    actualizar_equipo,
    actualizar_jugador,
    crear_equipo,
    crear_jugador,
    crear_partido,
    eliminar_equipo,
    eliminar_jugador,
    fotos_finales,
    guardar_parcial,
    lanzamientos_blanca,
    listar_competiciones,
    listar_equipos,
    listar_jugadores,
    listar_partidos,
    listar_penalizaciones,
    obtener_dependencias_equipo,
    obtener_dependencias_jugador,
    resumen_partido,
)

__all__ = (
    "actualizar_equipo",
    "actualizar_jugador",
    "crear_equipo",
    "crear_jugador",
    "crear_partido",
    "eliminar_equipo",
    "eliminar_jugador",
    "fotos_finales",
    "guardar_parcial_pista",
    "inicializar_base_datos",
    "lanzamientos_blanca",
    "listar_competiciones",
    "listar_equipos",
    "listar_jugadores",
    "listar_partidos",
    "listar_penalizaciones",
    "obtener_dependencias_equipo",
    "obtener_dependencias_jugador",
    "resumen_partido",
)


def inicializar_base_datos() -> None:
    PATH_DB.parent.mkdir(parents=True, exist_ok=True)
    crear_tablas()


def guardar_parcial_pista(
    id_partido: int,
    num_parcial: int,
    historial: list[dict],
    penalizaciones: list[dict],
    tiros_penalizacion: list[dict],
    jugador_por_box: dict[int, int],
) -> int:
    """Pasa el historial de la pista al formato de la base de datos y guarda el parcial.

    - Cada lanzamiento va a observacion y su foto a posicion.
    - Las bolas retiradas por una infracción (reglamento 16.1) se guardan con retirada = 1.
    - Cada bola de penalización (16.2: al final del parcial, con la pista vacía, al
      cuadro diana) va a la tabla penalizacion con el jugador del box que la lanzó.
    """
    def jugador(box: int | None) -> int:
        id_jugador = jugador_por_box.get(box)
        if id_jugador is None:
            raise ValueError(f"No hay ningún jugador asignado al box {box}.")
        return id_jugador

    retiradas = {p["bola"] for p in penalizaciones if p.get("bola") and p.get("fase", "juego") == "juego"}
    lanzamientos = [{
        "id_jugador": jugador(h["bola"].get("box")),
        "id_bola": h["bola"]["id"],
        "foto": h["foto"],
        "box": h["bola"].get("box"),
        "posicion_box": h.get("pos_box"),
        "llegada": h.get("tipo"),
        "retirada": h["bola"]["id"] in retiradas,
    } for h in historial]
    tiros = [{
        "id_jugador": jugador(t.get("box")),
        "id_bola": t["bola"],
        "x": None if t.get("fuera") else t["x"],
        "y": None if t.get("fuera") else t["y"],
    } for t in tiros_penalizacion]
    return guardar_parcial(id_partido, num_parcial, lanzamientos, tiros)
