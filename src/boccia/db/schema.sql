-- Esquema de la base de datos de Boccia (SQLite).
-- Se puede ejecutar varias veces: no borra datos existentes.

CREATE TABLE IF NOT EXISTS equipo (
    id_equipo     INTEGER PRIMARY KEY,
    nombre_equipo TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS jugador (
    id_jugador      INTEGER PRIMARY KEY,
    nombre_jugador  TEXT NOT NULL,
    id_equipo       INTEGER NOT NULL REFERENCES equipo (id_equipo),
    anyo_nacimiento INTEGER
);

-- id_equipo1 es el rojo e id_equipo2 el azul.
-- modalidad (Individual / Parejas / Equipos), clase (BC1-BC4), competicion (Liga,
-- Campeonato de España...) y fecha (AAAA-MM-DD) son opcionales: sirven para filtrar el análisis.
-- En bases de datos antiguas, conexion.crear_tablas añade estas columnas si faltan.
CREATE TABLE IF NOT EXISTS partido (
    id_partido     INTEGER PRIMARY KEY,
    id_equipo1     INTEGER NOT NULL REFERENCES equipo (id_equipo),
    id_equipo2     INTEGER NOT NULL REFERENCES equipo (id_equipo),
    nombre_partido TEXT NOT NULL,
    modalidad      TEXT,
    clase          TEXT,
    competicion    TEXT,
    fecha          TEXT,
    CHECK (id_equipo1 <> id_equipo2)
);

CREATE TABLE IF NOT EXISTS parcial (
    id_parcial  INTEGER PRIMARY KEY,
    id_partido  INTEGER NOT NULL REFERENCES partido (id_partido) ON DELETE CASCADE,
    num_parcial INTEGER NOT NULL CHECK (num_parcial >= 1),
    UNIQUE (id_partido, num_parcial)
);

CREATE TABLE IF NOT EXISTS bola (
    id_bola TEXT PRIMARY KEY NOT NULL,
    color   TEXT NOT NULL CHECK (color IN ('B', 'R', 'A'))
);

-- Cada observación es un lanzamiento; id_bola es la bola que se lanza.
CREATE TABLE IF NOT EXISTS observacion (
    id_observacion INTEGER PRIMARY KEY,
    id_parcial     INTEGER NOT NULL REFERENCES parcial (id_parcial) ON DELETE CASCADE,
    id_jugador     INTEGER NOT NULL REFERENCES jugador (id_jugador),
    id_bola        TEXT NOT NULL REFERENCES bola (id_bola),
    box            INTEGER CHECK (box BETWEEN 1 AND 6),
    posicion_box   INTEGER CHECK (posicion_box BETWEEN 1 AND 3),
    extremidad     INTEGER CHECK (extremidad BETWEEN 1 AND 7),
    llegada        INTEGER CHECK (llegada BETWEEN 1 AND 3),
    retirada       INTEGER NOT NULL DEFAULT 0 CHECK (retirada IN (0, 1))
);

-- Cada bola se lanza una vez por parcial, salvo la blanca, que puede relanzarse (10.5.2).
CREATE UNIQUE INDEX IF NOT EXISTS uq_observacion_bola 
    ON observacion (id_parcial, id_bola) WHERE id_bola <> 'B';

-- Foto de la pista tras el lanzamiento: una fila por cada bola lanzada hasta entonces.
-- Coordenadas del centro de la bola en CENTÍMETROS enteros. Origen: esquina izquierda
-- de la línea de lanzamiento. x e y vacías = bola fuera.
CREATE TABLE IF NOT EXISTS posicion (
    id_observacion INTEGER NOT NULL REFERENCES observacion (id_observacion) ON DELETE CASCADE,
    id_bola        TEXT NOT NULL REFERENCES bola (id_bola),
    x              INTEGER CHECK (x IS NULL OR (typeof(x) = 'integer' AND x BETWEEN 0 AND 600)),
    y              INTEGER CHECK (y IS NULL OR (typeof(y) = 'integer' AND y BETWEEN 0 AND 1000)),
    elevacion      INTEGER NOT NULL DEFAULT 0 CHECK (elevacion IN (0, 1)),
    PRIMARY KEY (id_observacion, id_bola),
    CHECK ((x IS NULL) = (y IS NULL))
);

-- Lanzamiento de penalización (reglamento 16.2): se lanza al FINAL del parcial, con la
-- pista vacía, hacia el cuadro diana de 35 x 35 cm centrado en la cruz (300, 500).
-- id_jugador = quien lanza (el beneficiado). Puede repetir cualquiera de sus 6 bolas.
-- El punto no se guarda: se calcula con x e y. x e y vacías = bola fuera.
CREATE TABLE IF NOT EXISTS penalizacion (
    id_penalizacion INTEGER PRIMARY KEY,
    id_parcial      INTEGER NOT NULL REFERENCES parcial (id_parcial) ON DELETE CASCADE,
    id_jugador      INTEGER NOT NULL REFERENCES jugador (id_jugador),
    id_bola         TEXT NOT NULL REFERENCES bola (id_bola) CHECK (id_bola <> 'B'),
    x               INTEGER CHECK (x IS NULL OR (typeof(x) = 'integer' AND x BETWEEN 0 AND 600)),
    y               INTEGER CHECK (y IS NULL OR (typeof(y) = 'integer' AND y BETWEEN 0 AND 1000)),
    CHECK ((x IS NULL) = (y IS NULL))
);

INSERT OR IGNORE INTO bola (id_bola, color) VALUES
    ('B', 'B'),
    ('R1', 'R'), ('R2', 'R'), ('R3', 'R'), ('R4', 'R'), ('R5', 'R'), ('R6', 'R'),
    ('A1', 'A'), ('A2', 'A'), ('A3', 'A'), ('A4', 'A'), ('A5', 'A'), ('A6', 'A');