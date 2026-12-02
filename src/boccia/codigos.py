"""Códigos numéricos que se guardan en la base de datos y su significado.

Los textos de POSICION_BOX y LLEGADA son los mismos que usa la pista
(POSICIONES_BOX y TIPOS_LANZAMIENTO en app/componentes/pista.py).
Si se añade un código, hay que ampliar también su CHECK en schema.sql.
"""

POSICION_BOX = {1: "Delante", 2: "Medio", 3: "Atrás"}

EXTREMIDAD = {
    1: "Mano derecha",
    2: "Mano izquierda",
    3: "Ambas manos",
    4: "Pie derecho",
    5: "Pie izquierdo",
    6: "Ambos pies",
    7: "Canaleta",
}

LLEGADA = {1: "Normal", 2: "Salto", 3: "Aérea"}


def a_codigo(tabla: dict[int, str], texto: str | None) -> int | None:
    """Texto -> número para guardar en la base de datos (None se queda en None)."""
    if texto is None:
        return None
    for codigo, nombre in tabla.items():
        if nombre == texto:
            return codigo
    raise ValueError(f"{texto!r} no es válido. Opciones: {', '.join(tabla.values())}")


def a_texto(tabla: dict[int, str], codigo: int | None) -> str | None:
    """Número leído de la base de datos -> texto para mostrar (None se queda en None)."""
    return None if codigo is None else tabla[codigo]