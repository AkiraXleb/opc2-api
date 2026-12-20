# OPC2 API v1.0 — generador y catálogo de revisión

**Nuevo:** lee README-IMPORTACION.md para el catálogo masivo real de revisión y las instrucciones de prueba. La sección original a continuación explica la demo y el generador.

API estática para el frontend OPC2. Los usuarios finales no necesitan cuentas, tokens ni API keys. Este repositorio **no está desplegado** y contiene únicamente dos ediciones de demostración. La ampliación del catálogo depende de fuentes y permisos verificados.

## Ejecutar en Windows (PowerShell)

Requiere Python 3.11+.

```powershell
py -m pip install -r requirements.txt
py -m unittest discover -s tests -v
py scripts/build.py --input data/demo.yaml --enrichment data/demo-enrichment.json --provider "PCSX2 Wiki" --source-url "https://wiki.pcsx2.net/SLUS-21050" --rights "Hechos de ejemplo; sin imágenes ni textos copiados"
py -m http.server 8000 --directory public
```

Abre http://localhost:8000/index.json y http://localhost:8000/games/SLUS.json .
Para detener el servidor: Ctrl+C.

## Contrato de API

- `/version.json`: versión del esquema y huella del catálogo.
- `/index.json`: inventario de grupos, número de ediciones y SHA-256 por grupo.
- `/games/SLUS.json`: mapa de seriales a fichas (igual para SLES, SCES, SLPM, etc.).
- El cliente normaliza `SLUS_210.50` a `SLUS-21050` y usa sus cuatro primeras letras para elegir el grupo. Mantener los sufijos de edición.
- El cliente descarga únicamente su grupo, guarda en caché y compara el SHA-256 y la versión en futuras actualizaciones.
- Un valor null significa desconocido/no disponible. Un array vacío significa sin elementos disponibles. No confundir un dato desconocido con cero jugadores.
- Las puntuaciones son sobre 100 y conservan fuente y votos. Una puntuación combinada de IGDB no equivale a una de Metacritic.
- `release_date` corresponde a la edición/región, no necesariamente al lanzamiento mundial.
- `media.video_url` se reserva para v1.1 y actualmente debe ser null.
- `region` conserva la clasificación original de PCSX2; no es una inferencia de país.
- La API no contiene ROMs, BIOS, imágenes comerciales ni vídeos.

El esquema completo está en schema/game.schema.json.

## Catálogo real

1. Descargar o exportar GameIndex.yaml desde la fuente oficial de PCSX2: https://github.com/PCSX2/pcsx2/blob/master/bin/resources/GameIndex.yaml
2. Revisar licencia, atribución y permisos del conjunto antes de publicarlo; conservar avisos necesarios. Elegir una revisión fija y registrarla en la URL de procedencia.
3. Guardar ese archivo localmente en data/GameIndex.yaml.
4. Preparar data/approved-enrichment.json, con el mismo formato que demo-enrichment.json. Debe registrar fuentes y derechos para cada grupo de campos. El generador acepta nombre/región/serial desde YAML y combina datos adicionales mediante el serial. No adivina coincidencias.
5. Ejecutar:

```powershell
py scripts/build.py --input data/GameIndex.yaml --enrichment data/approved-enrichment.json --mode production --provider "PCSX2" --source-url "https://github.com/PCSX2/pcsx2/blob/master/bin/resources/GameIndex.yaml" --rights "REEMPLAZAR por licencia y atribución verificadas"
```

No uses ese texto de ejemplo como prueba de permisos. Si aún no tienes enriquecimiento, omite ese argumento. Para importar referencias multimedia revisadas, usa `--allow-media`: es una confirmación del operador, no una verificación legal automática. El generador no descarga ni replica imágenes automáticamente. Los campos desconocidos permanecen vacíos.

### IGDB opcional (solo en el generador)

Requiere credenciales de aplicación, autorización para el uso previsto y un mapa de equivalencias revisado. Consulta https://api-docs.igdb.com/ . Nunca guardes tokens en el JSON, código, GitHub ni cliente OPC2.

El mapa JSON usa seriales como claves y objetos con `igdb_id` numérico real y `release_region` numérico según el catálogo documentado de regiones de IGDB. Sin región confirmada, no asignar una fecha. El mapa de ejemplo está vacío deliberadamente: no hay coincidencias inventadas. Una misma obra puede vincularse a varias ediciones.

Define IGDB_CLIENT_ID e IGDB_ACCESS_TOKEN como variables de entorno o secretos de CI. Con un mapa revisado:

```powershell
py scripts/igdb_import.py --map data/igdb-map.json --out data/approved-enrichment.json --rights "REEMPLAZAR por condiciones verificadas"
```

El importador consulta por lotes, limita el ritmo de peticiones y reintenta errores transitorios. Devuelve datos de jugadores específicos de PS2 cuando existen, puntuación agregada de IGDB (puede cubrir varias plataformas), desarrolladores y fechas regionales. No importa medios sin revisión. No se ha ensayado en vivo contra IGDB porque no se proporcionaron credenciales.

### Candidatos de imágenes

- https://github.com/xlenore/ps2-covers (2D/3D)
- https://github.com/Luden02/psx-ps2-opl-art-database (fondos, capturas, logos)

Son fuentes públicas, pero eso no equivale a permiso de redistribuir. Mantenerlas deshabilitadas hasta comprobar condiciones de acceso y uso; después agregar URLs concretas al enriquecimiento, con trazabilidad. No hay enlaces inventados en la demo.

## Cloudflare Pages / GitHub

- Subir este directorio como raíz de un repositorio propio. El workflow valida y produce un artefacto demo; no publica automáticamente.
- Para una prueba, generar public/ localmente y usar Direct Upload de Cloudflare Pages con ese directorio.
- Para producción, usar una compilación/CI con las fuentes aprobadas, revisar la salida y desplegar public/. No publicar data/, scripts/, secretos o archivos internos.
- El catálogo se divide por prefijos para evitar miles de ficheros. Cloudflare Pages Free admite hasta 20.000 archivos y un máximo de 25 MiB por archivo a la fecha de diseño. El script rechaza grupos demasiado grandes.
- Las peticiones a archivos estáticos no requieren Workers ni funciones.
- No hay actualizaciones programadas hasta definir origen, política de licencias y credenciales del proyecto.

## Próximas tareas

- Medir cobertura real por campo y serial sobre una copia aprobada del catálogo.
- Revisar mapeo de ediciones, campos faltantes y compatibilidad de varios discos.
- Integrar referencias autorizadas de imágenes y comprobar disponibilidad.
- Automatizar actualización del catálogo completo en CI después de validar fuentes.
- Integrar lector HTTP/caché en OPC2.
- v1.1: vídeos autorizados descargables individualmente.

La generación está probada con datos de ejemplo. Este no es aún un catálogo completo ni una API publicada.
