# Arquitectura / Architecture

- v1: `index.json` referencia archivos `games/<PREFIX>.json`.
- v2: `v2/index.json` contiene manifiesto, versión y hashes SHA-256. `files["editions/"+prefix]` localiza registros; `files["titles/"+title_id[4]]` localiza las fichas; `files.sources` resuelve sus referencias.
- Los objetos inmutables viven en `v2/objects/<sha256>.json`. La sincronización verifica bytes y hashes, reutiliza objetos idénticos y cambia el manifiesto local solo cuando se completó el catálogo.
- Los seriales son claves persistentes. Los ID de título derivados pueden cambiar si se corrige una agrupación.
- Los campos explícitamente compartidos se reconstruyen mediante `shared_original` y `defaults`; el cliente diferenciará valores registrados de candidatos heredados.
- La agrupación conservadora combina título normalizado exacto y desarrolladores corroborados; no presupone que todas las variantes regionales sean iguales. Carátula y fecha regional se conservan.
- Las alternativas de otra edición no son datos comprobados de la edición seleccionada. La procedencia permite identificar el serial donante.
- `catalog_v2.py` es el cliente de referencia Python; OPC2 en Godot/C# aún requiere su propia integración.
- No se incluye el catálogo privado. El ejemplo generado es ficticio; no se puede usar como catálogo PS2 real.
- El service worker conserva el shell y el cliente usa IndexedDB para el catálogo. No almacena imágenes externas sin conexión.

Para generar la demo, ejecutar `python scripts/prepare_site.py --mode demo`. Para producción, leer [DEPLOYMENT.md](DEPLOYMENT.md).
