# OPC2 API — importación masiva (revisión local)

Fecha de importación: 19 de diciembre de 2026.

Esto es un **catálogo de revisión**, no un servicio publicado: 12.917 ediciones de PCSX2 (incluye regiones, demos y reediciones, no 12.917 títulos únicos), agrupadas en 35 archivos JSON. Las coincidencias de imágenes se realizan por serial; las puntuaciones históricas se vinculan por título PS2 y no certifican una edición regional concreta. El usuario final no requiere API key para leer estos JSON.

## Probar ahora

En PowerShell, abre la carpeta opc2-api:

```powershell
py -m http.server 8000 --directory review
```

Abre:

- http://localhost:8000/index.json
- http://localhost:8000/games/SLUS.json
- http://localhost:8000/games/SLES.json
- http://localhost:8000/version.json

En el grupo SLUS busca `SLUS-21050`. Para parar: Ctrl+C.

## Cobertura y significado

Consulta `imports/catalog-coverage.json` para los recuentos exactos y `imports/source-coverage.json` para la cobertura de origen. El juego puede contar con alguno de los campos pero no todos.

- Nombre y región provienen de GameIndex.yaml.
- La puntuación CFG conserva la escala original en raw_score y scale, kind=stars. score permanece normalizado para compatibilidad, no es una nota de críticos. Si existe una nota histórica de críticos PS2 por título, se muestra como principal con kind=critic y scope=platform_title; las estrellas originales quedan en alternatives.
- Los jugadores CFG se guardan en `players.total_max`, sin asumir local/online. No se conoce esa separación para estos datos.
- Las fechas CFG son generales, con `release_date_scope: "unspecified"`. No se garantiza una fecha regional. No se reutilizan automáticamente entre seriales. GameDB-PS2 complementa fechas y desarrolladores que faltan cuando coinciden serial y título normalizado, sin sobrescribir los existentes.
- Los enlaces de imágenes son candidatos encontrados en árboles públicos del repositorio de cada proveedor; no hay copias de imágenes en el ZIP. Se verificaron por HTTP dos recursos de Burnout 3 (una portada y una captura), no la disponibilidad de todos. El árbol OPL quedó truncado por GitHub en SLUS_216.58, por lo que la cobertura de capturas y fondos es conservadora e incompleta. Las dos listas de portadas xlenore no están truncadas.
- Los vídeos permanecen en null para v1.1.
- Se descartó un CFG duplicado conflictivo (SLUS-21629); se conserva la ficha base de PCSX2.

## Procedencia

- PCSX2: https://github.com/PCSX2/pcsx2/blob/master/bin/resources/GameIndex.yaml (consultado 2026-12-19). Repositorio GPL-3.0+; aviso en licenses/PCSX2-notice.txt.
- Tom-Bruise OPL CFG: https://github.com/Tom-Bruise/PS2-OPL-CFG-Database , revisión master consultada 2026-12-19. Repositorio declara GNU GPL-3.0, texto en licenses/OPL-CFG-GPL-3.0.txt. Sus datos se originan en una base previa y ScreenScraper; se excluyeron descripciones. Es necesaria una revisión de condiciones del origen para redistribuir el conjunto.
- OPL art: https://github.com/Luden02/psx-ps2-opl-art-database , árbol PS2 2470ed1c5324385a38138d791e50a9836435398a.
- Portadas: https://github.com/xlenore/ps2-covers , árboles 2D 95077019971f523127f51161e45f221088d9dc4d y 3D 5c9626c696e2f4ab4d91b4e6e339105d6e1354fc.
- No se usaron datos IGDB ni credenciales.

## Regenerar catálogo local

```powershell
py -m pip install -r requirements.txt
py scripts/build.py --input imports/GameIndex.yaml --enrichment imports/review-enrichment-v3.json --out review --mode review --provider PCSX2 --source-url "https://github.com/PCSX2/pcsx2/blob/master/bin/resources/GameIndex.yaml" --rights "PCSX2 GPL-3.0+; revisar avisos antes de publicar" --allow-media
```

El argumento --allow-media se usa aquí solo para generar referencias candidatas de revisión local; no autoriza redistribuirlas ni supone hacer hotlink en producción. La revisión no se publica automáticamente.

El script scripts/merge_sources.py permite repetir el cruce si se descargan de nuevo el ZIP CFG y los tres árboles JSON. Usa --help para argumentos. Se incluyen snapshots de GameIndex y el enriquecimiento derivado, no los archivos fuente de imágenes ni el ZIP CFG. El workflow del starter sigue publicando únicamente un artefacto demo y no despliega nada.

Antes de publicar: validar derechos y límites de acceso de cada proveedor, mejorar puntuaciones/fechas/jugadores, completar el árbol OPL, verificar enlaces y generar una salida production separada. No desplegar review/ como producción sin dicha revisión.

## Revisión 2

- GameDB-PS2: https://github.com/niemasd/GameDB-PS2 (PS2.data.json).
- Puntuaciones históricas: https://github.com/ChristopherSJames/Video-Game-Releases-DEC-2016 (Video_Games_Sales_as_at_22_Dec_2016.csv); coincidencias únicas por título y PS2, sin búsqueda difusa. No es fuente en tiempo real.
- Imágenes adicionales: https://github.com/libretro/libretro-database (Redump PS2 DAT; coincidencias por serial exacto) y https://github.com/libretro-thumbnails/Sony_-_PlayStation_2 (árbol de miniaturas). Solo se rellenan campos vacíos con una ruta inequívoca.
- scripts/enrich_review_v2.py permite repetir el cruce con una revisión anterior y los snapshots descargados. imports/revision-2-report.json incluye hashes y recuentos.
- Todas las fuentes adicionales y las imágenes conservan carácter de candidatos para revisión local; no se ha validado autorización para publicación ni comprobado cada URL por HTTP. Los jugadores y vídeos siguen sin fuente adicional validada.


## Revisión 3 — búsqueda ampliada (19/12/2026)
Se conserva el catálogo anterior. No se incluyen descripciones copiadas, imágenes, ROMs ni vídeos. Las nuevas fuentes contienen datos candidatos para revisión, no autorizaciones de publicación.

### Fuentes cruzadas
- GDX: https://github.com/GDX-X/OPL-Games-Infos-Database-Project — PS2DB.xml (12.107 registros). Coincidencia por serial único y título normalizado, para juegos clasificados como Games; fechas solo si coinciden inglés/alemán o una fecha con GameDB. No asumir fecha regional. El autor permite uso en proyectos PS2 y pide crédito, pero hay fuentes subyacentes (Redump, PSXDatacenter, ScreenScraper) cuyos permisos deben confirmarse. La escala 1–5 de Rating se infiere de los valores observados; no son notas Metacritic.
- GameDB-PS2: https://github.com/niemasd/GameDB-PS2 — corroboración de fechas; derechos subyacentes pendientes.
- Tom-Bruise v1.1-tb: https://github.com/Tom-Bruise/PS2-OPL-CFG-Database/releases/tag/v1.1-tb — comparada, sin datos adicionales únicos tras cruces.
- Wikidata https://www.wikidata.org/wiki/Wikidata:Data_access — datos estructurados CC0; consulta en imports/wikidata.rq. Coincidencias por título PS2 único, no por serial de edición. Desarrolladores, fecha y jugadores de título son candidatos, no prueba de un port o región.
- LaunchBox https://gamesdb.launchbox-app.com/Metadata.zip — exportación de 4.788 registros PS2, título exacto único de juego Released; campos de fecha, jugadores, desarrollador y puntuación comunitaria. No se encontró autorización explícita de redistribución; revisión local únicamente. No se copiaron descripciones ni medios.
- Luden02: árbol Git completo de PS2 del commit e14b9abce3cc42a06bb4ad2e4056e289c8872a07, 72.995 rutas; se rellenan huecos por serial exacto. Se comprobaron rutas de Luden02, xlenore y Libretro en árboles completos, no se garantiza su disponibilidad futura ni sus licencias.
- MobyGames y el CSV de terceros basado en sus datos, y lichtmetzger/ps2-opl-cfg (principalmente MobyGames), fueron examinados pero no incorporados: https://www.mobygames.com/api/subscribe/ y https://www.mobygames.com/info/terms/ limitan el uso y la redistribución.
- ScreenScraper: https://www.screenscraper.fr/webapi2.php requiere credenciales de desarrollador y limita la integración a aplicaciones gratuitas salvo autorización. Solicitar permiso expreso para redistribución centralizada de catálogo. No se ha solicitado ni usado acceso privado.
- IGDB y TheGamesDB: no se incorporaron en esta revisión; requieren evaluación de acceso y condiciones. No se considera que un repositorio público conceda derechos sobre obras gráficas.
- Imágenes: no se confirmó licencia de los titulares de carátulas/capturas; no publicar el conjunto como API pública sin revisión. La nota histórica Metacritic 2016 anterior también queda pendiente de derechos.

### Auditoría
imports/revision-3-report.json contiene recuentos, conflictos, hashes y comprobación de rutas. imports/missing-fields.csv enumera cada serial con huecos (sin vídeo, reservado para una futura versión). imports/http-sample.json contiene una muestra reproducible de comprobación HTTP, no una verificación individual de las decenas de miles de enlaces. scripts/check_media_http.py permite repetirla. No se reemplazaron los valores ya presentes ante conflictos. Explorer actualizado conserva únicamente cantidad de jugadores en pantalla.

El directorio review es exclusivamente de revisión. Para producción, aprobar fuentes y campos por separado; la presencia de una URL no implica permiso de uso ni disponibilidad HTTP.
