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


BOLAS_POR_COLOR = 6


def _es_extra(id_bola: str) -> bool:
    """R7, A8...: bolas extra que da la pista por una penalización."""
    return id_bola != "B" and int(id_bola[1:]) > BOLAS_POR_COLOR


def guardar_parcial_pista(
    id_partido: int,
    num_parcial: int,
    historial: list[dict],
    penalizaciones: list[dict],
    jugador_por_box: dict[int, int],
) -> int:
    """Pasa el historial de la pista al formato de la base de datos y guarda el parcial.

    - Cada lanzamiento va a observacion y su foto a posicion.
    - Las bolas extra (R7, A8...) van a la tabla penalizacion como una de las 6
      bolas de ese color (R7 -> R1, R8 -> R2...) y no salen en las fotos.
    - Las bolas retiradas por una penalización se guardan con retirada = 1.
    """
    retiradas = {p["bola"] for p in penalizaciones if p.get("bola")}
    lanzamientos, extra = [], []
    for h in historial:
        bola = h["bola"]
        id_jugador = jugador_por_box.get(bola.get("box"))
        if id_jugador is None:
            raise ValueError(f"No hay ningún jugador asignado al box {bola.get('box')}.")

        if _es_extra(bola["id"]):
            numero = (int(bola["id"][1:]) - 1) % BOLAS_POR_COLOR + 1
            fuera = bola.get("fuera") or bola.get("x") is None
            extra.append({
                "id_jugador": id_jugador,
                "id_bola": f"{bola['color']}{numero}",
                "x": None if fuera else bola["x"],
                "y": None if fuera else bola["y"],
            })
            continue

        lanzamientos.append({
            "id_jugador": id_jugador,
            "id_bola": bola["id"],
            "foto": [b for b in h["foto"] if not _es_extra(b["id"])],
            "box": bola.get("box"),
            "posicion_box": h.get("pos_box"),
            "llegada": h.get("tipo"),
            "retirada": bola["id"] in retiradas,
        })
    return guardar_parcial(id_partido, num_parcial, lanzamientos, extra)
