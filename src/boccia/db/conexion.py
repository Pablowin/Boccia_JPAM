"""Conexión con la base de datos SQLite."""

import sqlite3
from contextlib import contextmanager

from boccia.config import PATH_DB, PATH_SCHEMA


@contextmanager
def conectar(ruta=PATH_DB):
    """Abre la base de datos, guarda los cambios al terminar y la cierra.

    Si algo falla, deshace todos los cambios.
    """
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row               # permite fila["nombre_equipo"]
    con.execute("PRAGMA foreign_keys = ON")     # SQLite no las comprueba por defecto
    try:
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


# Columnas añadidas después de crear la primera versión de la base de datos.
# CREATE TABLE IF NOT EXISTS no las añade a una tabla que ya existe, así que se
# añaden aquí con ALTER TABLE (solo si faltan).
COLUMNAS_NUEVAS = {
    "partido": {"modalidad": "TEXT", "clase": "TEXT", "competicion": "TEXT", "fecha": "TEXT"},
}


def crear_tablas(ruta=PATH_DB):
    """Crea las tablas y columnas que falten. No borra datos."""
    with conectar(ruta) as con:
        con.executescript(PATH_SCHEMA.read_text(encoding="utf-8"))
        for tabla, columnas in COLUMNAS_NUEVAS.items():
            existentes = {fila["name"] for fila in con.execute(f"PRAGMA table_info({tabla})")}
            for nombre, tipo in columnas.items():
                if nombre not in existentes:
                    con.execute(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {tipo}")