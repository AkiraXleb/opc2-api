# OPC2 API — arquitectura 2.0 (revisión local)

## Probar
Desde opc2-api, ejecutar:
```powershell
py -m http.server 8000 --directory review
```
- Explorer nuevo: http://localhost:8000/v2/explorer.html
- Explorer anterior: http://localhost:8000/explorer.html
- Manifiesto v2: http://localhost:8000/v2/index.json

Se conserva intacto el contrato v1. La API v2 es un catálogo estático de revisión y no requiere backend. Los objetos se nombran por SHA-256 y no deben modificarse en su sitio. Conservar objetos antiguos durante actualizaciones y publicar el manifiesto al final.

## Estructura
- 12.917 ediciones, fichas de título agrupadas solo cuando hay evidencia suficiente.
- El nombre normalizado exacto y el acuerdo de desarrollador de al menos dos ediciones son necesarios (o corroboración del XML GDX por cada serial/título/desarrollador). Se excluyen demos, recopilatorios y variantes ambiguas; las diferencias de fecha excesivas impiden agrupar. No se usa matching difuso.
- Las ediciones no agrupadas no equivalen necesariamente a títulos distintos. El ID de un título se deriva del título normalizado o, si sigue aislado, del serial. Puede cambiar al corregir la agrupación; la clave persistente para OPC2 sigue siendo el serial.
- Cada edición conserva su nombre, región, fecha, carátulas y sus valores originales. Los datos compartidos por título se utilizan únicamente como candidato de respaldo cuando falta el campo. Si existen discrepancias, se conserva el valor original. Las imágenes de otra edición sólo son candidatas para fondos, logotipos y capturas; no se sustituyen carátulas regionales por otras regiones. Las rutas alternativas del mismo serial están separadas. Las puntuaciones de título mantienen escala y fuente; no se equiparan las estrellas comunitarias con notas de críticos.
- La procedencia por campo distingue candidato registrado, candidato heredado del título, alternativa del mismo serial y ausencia. Los identificadores remiten a fuentes candidatas, no a pruebas de veracidad ni permisos. Si hay varias fuentes en el dato original no se puede atribuir el valor individual con certeza.
- `files.sources` registra fuentes; `files["editions/PREFIJO"]` ediciones; `files["titles/"+title_id[4]]` fichas por shard. Cada entrada tiene ruta, hash, bytes y recuento. El manifiesto informa versión y estadísticas.
- Los campos que coinciden exactamente con los defaults aparecen en `shared_original`. Para recuperar el registro original, restaurarlos desde la ficha; el resto de los datos están en `values`. El nombre omitido coincide con el título. La fuente se resuelve por ID y conserva sus campos originales.
- Para OPC2: cliente de referencia en Python (sin dependencias externas). Aún no integrado en Godot/C#.

## Caché y sincronización
```powershell
py scripts/catalog_v2.py --cache cache-opc2 sync http://localhost:8000/v2/
py scripts/catalog_v2.py --cache cache-opc2 get SLUS-21050
py scripts/catalog_v2.py --cache cache-opc2 get SLUS-21050 --raw
```
La sincronización valida SHA-256 antes de guardar cada objeto y solo cambia el manifiesto local después de recibir todos los archivos. La segunda ejecución reutiliza objetos idénticos; los archivos antiguos se conservan. El cliente Python funciona sin conexión después de sincronizar. Explorer 2 utiliza IndexedDB por hash y service worker para la página en localhost/HTTPS; la disponibilidad offline del navegador depende de que el navegador mantenga la caché y la instalación del worker. No guarda imágenes externas offline.

## Verificar medios (sin descarga masiva)
```powershell
py scripts/validate_v2_media.py --out imports/media-v2-http.json
```
Por defecto muestra reproducible de 8 URLs por repositorio; `--all` permite revisión completa con pausa mínima de un segundo y detención ante HTTP 429. No publicar automáticamente resultados. HTTP 404/410 es faltante; errores de red, 429 y 5xx no son prueba de enlace roto. El Explorer intenta alternativas si falla una imagen, indicando el serial.

## Correcciones
El Explorer permite exportar una propuesta JSON con serial, campo, valor y evidencia. Se guarda localmente, no se aplica ni se envía. Para una plataforma comunitaria real aún falta moderación, almacenamiento y recepción de aportes.

## Generar y comprobar
```powershell
py scripts/build_v2.py
py -m unittest discover -s tests
```
El script usa el catálogo v1 de revisión y snapshots de tipos/evidencia GDX y árbol OPL de la revisión 3. Los campos originales se reconstruyen exactamente en las pruebas. No publica nada: permisos subyacentes e imágenes siguen pendientes, ver README-IMPORTACION.md.
