"""Añade equipos y jugadores de ejemplo para probar todas las modalidades."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from boccia.config import PATH_DB
from boccia.db.conexion import crear_tablas
from boccia.db.repositorio import (
    crear_equipo,
    crear_jugador,
    listar_equipos,
    listar_jugadores,
)


JUGADORES_DEMO = {
    "Demo Boccia Rojo": ("Demo Rojo 1", "Demo Rojo 2", "Demo Rojo 3"),
    "Demo Boccia Azul": ("Demo Azul 1", "Demo Azul 2", "Demo Azul 3"),
}


def crear_datos_demo(ruta: Path = PATH_DB) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    crear_tablas(ruta)

    equipos = {
        equipo["nombre_equipo"]: equipo["id_equipo"]
        for equipo in listar_equipos(ruta)
    }
    for nombre_equipo in JUGADORES_DEMO:
        if nombre_equipo not in equipos:
            crear_equipo(nombre_equipo, ruta)

    equipos = {
        equipo["nombre_equipo"]: equipo["id_equipo"]
        for equipo in listar_equipos(ruta)
    }
    jugadores_existentes = {
        (jugador["id_equipo"], jugador["nombre_jugador"])
        for jugador in listar_jugadores(ruta)
    }

    for nombre_equipo, nombres_jugadores in JUGADORES_DEMO.items():
        id_equipo = equipos[nombre_equipo]
        for nombre_jugador in nombres_jugadores:
            if (id_equipo, nombre_jugador) not in jugadores_existentes:
                crear_jugador(nombre_jugador, id_equipo, ruta=ruta)

    print("Datos demo listos para Individual, Parejas y Equipos (clases BC1–BC4).")


if __name__ == "__main__":
    crear_datos_demo()
