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
    listar_equipos,
    listar_jugadores,
    listar_partidos,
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
    "inicializar_base_datos",
    "listar_equipos",
    "listar_jugadores",
    "listar_partidos",
    "obtener_dependencias_equipo",
    "obtener_dependencias_jugador",
    "resumen_partido",
)


def inicializar_base_datos() -> None:
    PATH_DB.parent.mkdir(parents=True, exist_ok=True)
    crear_tablas()
