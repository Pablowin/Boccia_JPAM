"""Consultas y operaciones de escritura para la base de datos."""

import sqlite3

from boccia.config import PATH_DB
from boccia.db.conexion import conectar


def listar_equipos(ruta=PATH_DB) -> list[sqlite3.Row]:
    with conectar(ruta) as con:
        return con.execute(
            """
            SELECT id_equipo, nombre_equipo
            FROM equipo
            ORDER BY nombre_equipo COLLATE NOCASE
            """
        ).fetchall()


def crear_equipo(nombre_equipo: str, ruta=PATH_DB) -> None:
    nombre = nombre_equipo.strip()
    if not nombre:
        raise ValueError("El nombre del equipo es obligatorio.")

    with conectar(ruta) as con:
        existe = con.execute(
            "SELECT 1 FROM equipo WHERE nombre_equipo COLLATE NOCASE = ?",
            (nombre,),
        ).fetchone()
        if existe:
            raise ValueError("Ya existe un equipo con ese nombre.")
        con.execute("INSERT INTO equipo (nombre_equipo) VALUES (?)", (nombre,))


def listar_jugadores(ruta=PATH_DB) -> list[sqlite3.Row]:
    with conectar(ruta) as con:
        return con.execute(
            """
            SELECT
                j.id_jugador,
                j.nombre_jugador,
                j.id_equipo,
                e.nombre_equipo,
                j.anyo_nacimiento
            FROM jugador AS j
            JOIN equipo AS e ON e.id_equipo = j.id_equipo
            ORDER BY j.nombre_jugador COLLATE NOCASE
            """
        ).fetchall()


def actualizar_equipo(id_equipo: int, nombre_equipo: str, ruta=PATH_DB) -> None:
    nombre = nombre_equipo.strip()
    if not nombre:
        raise ValueError("El nombre del equipo es obligatorio.")

    with conectar(ruta) as con:
        existe = con.execute(
            """
            SELECT 1
            FROM equipo
            WHERE nombre_equipo COLLATE NOCASE = ? AND id_equipo <> ?
            """,
            (nombre, id_equipo),
        ).fetchone()
        if existe:
            raise ValueError("Ya existe otro equipo con ese nombre.")

        cursor = con.execute(
            "UPDATE equipo SET nombre_equipo = ? WHERE id_equipo = ?",
            (nombre, id_equipo),
        )
        if cursor.rowcount == 0:
            raise ValueError("El equipo seleccionado ya no existe.")


def actualizar_jugador(
    id_jugador: int,
    nombre_jugador: str,
    id_equipo: int,
    anyo_nacimiento: int | None = None,
    ruta=PATH_DB,
) -> None:
    nombre = nombre_jugador.strip()
    if not nombre:
        raise ValueError("El nombre del jugador es obligatorio.")

    with conectar(ruta) as con:
        cursor = con.execute(
            """
            UPDATE jugador
            SET nombre_jugador = ?, id_equipo = ?, anyo_nacimiento = ?
            WHERE id_jugador = ?
            """,
            (nombre, id_equipo, anyo_nacimiento, id_jugador),
        )
        if cursor.rowcount == 0:
            raise ValueError("El jugador seleccionado ya no existe.")


def obtener_dependencias_equipo(
    id_equipo: int, ruta=PATH_DB
) -> dict[str, list[sqlite3.Row]]:
    with conectar(ruta) as con:
        jugadores = con.execute(
            """
            SELECT id_jugador, nombre_jugador
            FROM jugador
            WHERE id_equipo = ?
            ORDER BY nombre_jugador COLLATE NOCASE
            """,
            (id_equipo,),
        ).fetchall()
        partidos = con.execute(
            """
            SELECT
                id_partido,
                nombre_partido,
                CASE
                    WHEN id_equipo1 = ? THEN 'rojo'
                    ELSE 'azul'
                END AS lado
            FROM partido
            WHERE id_equipo1 = ? OR id_equipo2 = ?
            ORDER BY id_partido
            """,
            (id_equipo, id_equipo, id_equipo),
        ).fetchall()
    return {"jugadores": jugadores, "partidos": partidos}


def obtener_dependencias_jugador(
    id_jugador: int, ruta=PATH_DB
) -> list[sqlite3.Row]:
    with conectar(ruta) as con:
        return con.execute(
            """
            SELECT
                p.id_partido,
                p.nombre_partido,
                COUNT(o.id_observacion) AS lanzamientos
            FROM observacion AS o
            JOIN parcial AS pa ON pa.id_parcial = o.id_parcial
            JOIN partido AS p ON p.id_partido = pa.id_partido
            WHERE o.id_jugador = ?
            GROUP BY p.id_partido, p.nombre_partido
            ORDER BY p.id_partido
            """,
            (id_jugador,),
        ).fetchall()


def eliminar_equipo(id_equipo: int, ruta=PATH_DB) -> None:
    with conectar(ruta) as con:
        existe = con.execute(
            "SELECT 1 FROM equipo WHERE id_equipo = ?", (id_equipo,)
        ).fetchone()
        if not existe:
            raise ValueError("El equipo seleccionado ya no existe.")

        tiene_jugadores = con.execute(
            "SELECT 1 FROM jugador WHERE id_equipo = ? LIMIT 1",
            (id_equipo,),
        ).fetchone()
        tiene_partidos = con.execute(
            """
            SELECT 1 FROM partido
            WHERE id_equipo1 = ? OR id_equipo2 = ?
            LIMIT 1
            """,
            (id_equipo, id_equipo),
        ).fetchone()
        if tiene_jugadores or tiene_partidos:
            raise ValueError(
                "No se puede eliminar el equipo mientras tenga jugadores o "
                "partidos asociados."
            )

        con.execute("DELETE FROM equipo WHERE id_equipo = ?", (id_equipo,))


def eliminar_jugador(id_jugador: int, ruta=PATH_DB) -> None:
    with conectar(ruta) as con:
        existe = con.execute(
            "SELECT 1 FROM jugador WHERE id_jugador = ?", (id_jugador,)
        ).fetchone()
        if not existe:
            raise ValueError("El jugador seleccionado ya no existe.")

        tiene_lanzamientos = con.execute(
            "SELECT 1 FROM observacion WHERE id_jugador = ? LIMIT 1",
            (id_jugador,),
        ).fetchone()
        if tiene_lanzamientos:
            raise ValueError(
                "No se puede eliminar el jugador porque tiene lanzamientos "
                "registrados."
            )

        con.execute("DELETE FROM jugador WHERE id_jugador = ?", (id_jugador,))


def listar_partidos(ruta=PATH_DB) -> list[sqlite3.Row]:
    with conectar(ruta) as con:
        return con.execute(
            """
            SELECT
                p.id_partido,
                p.nombre_partido,
                rojo.nombre_equipo AS equipo_rojo,
                azul.nombre_equipo AS equipo_azul
            FROM partido AS p
            JOIN equipo AS rojo ON rojo.id_equipo = p.id_equipo1
            JOIN equipo AS azul ON azul.id_equipo = p.id_equipo2
            ORDER BY p.id_partido DESC
            """
        ).fetchall()


def resumen_partido(id_partido: int, ruta=PATH_DB) -> sqlite3.Row:
    with conectar(ruta) as con:
        return con.execute(
            """
            SELECT
                COUNT(DISTINCT p.id_parcial) AS parciales,
                COUNT(o.id_observacion) AS lanzamientos,
                COUNT(DISTINCT o.id_jugador) AS jugadores
            FROM parcial AS p
            LEFT JOIN observacion AS o ON o.id_parcial = p.id_parcial
            WHERE p.id_partido = ?
            """,
            (id_partido,),
        ).fetchone()


def crear_jugador(
    nombre_jugador: str,
    id_equipo: int,
    anyo_nacimiento: int | None = None,
    ruta=PATH_DB,
) -> None:
    nombre = nombre_jugador.strip()
    if not nombre:
        raise ValueError("El nombre del jugador es obligatorio.")

    with conectar(ruta) as con:
        con.execute(
            """
            INSERT INTO jugador (nombre_jugador, id_equipo, anyo_nacimiento)
            VALUES (?, ?, ?)
            """,
            (nombre, id_equipo, anyo_nacimiento),
        )


def crear_partido(
    nombre_partido: str,
    id_equipo_rojo: int,
    id_equipo_azul: int,
    ruta=PATH_DB,
) -> None:
    nombre = nombre_partido.strip()
    if not nombre:
        raise ValueError("El nombre del partido es obligatorio.")
    if id_equipo_rojo == id_equipo_azul:
        raise ValueError("Los equipos rojo y azul deben ser diferentes.")

    with conectar(ruta) as con:
        con.execute(
            """
            INSERT INTO partido (id_equipo1, id_equipo2, nombre_partido)
            VALUES (?, ?, ?)
            """,
            (id_equipo_rojo, id_equipo_azul, nombre),
        )