# Boccia_JPAM

## Ejecutar la aplicación

Instala las dependencias y arranca Streamlit desde la raíz del repositorio:

```bash
python -m pip install -r requirements.txt
streamlit run app\Inicio.py
```

La pantalla **Inicio** da acceso a las distintas secciones. En **Reglamento** se
muestra el PDF español `World-Boccia-Rules-2025-2028-v1.1-Spanish-Spain.pdf`.
La aplicación lo busca en `docs`, `data/raw` y la carpeta `Downloads` del
usuario; si no está en esas ubicaciones, permite cargarlo desde la propia
pantalla. El PDF se visualiza en la aplicación y no se copia al repositorio.

Las pantallas **Jugadores** y **Nuevo partido** crean sus registros en SQLite.
Los equipos se registran desde Jugadores y se pueden buscar escribiendo en los
desplegables. Para crear un partido se requieren un nombre, dos equipos
distintos, una modalidad y una clase. Individual admite BC1–BC4, Parejas BC3 o
BC4 y Equipos BC1 o BC2. En la modalidad Equipos se asignan tres integrantes y
un box a cada jugador por equipo. Tras crearlo, la aplicación abre el registro
de lanzamientos; esta pantalla sigue accesible desde Inicio, aunque no aparece
en el índice lateral. La modalidad, la clase y las asignaciones se mantienen
solo durante la sesión y todavía no se guardan en SQLite.