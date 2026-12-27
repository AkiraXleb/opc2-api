# Validación de procedencia y permisos

La política `config/source-policy.json` clasifica fuentes por URL y campo, no por el nombre que declare el proveedor ni por que el enlace responda. Solo los datos estructurados de Wikidata (CC0) están admitidos inicialmente, dentro del alcance especificado; esto no prueba que cada coincidencia sea correcta. El resto está pendiente (no significa prohibición legal).

## Prueba local (PowerShell, desde la raíz del repositorio)

```powershell
py -m pip install -r requirements.txt
py -m unittest discover -s tests -v
py scripts/validate_rights.py --catalog review --report private/rights-report.json --candidate private/rights-candidate.json
```

Si el catálogo privado está en otro directorio, sustituir `review` por la ruta que contiene su index.json y games/, o el JSON de ediciones. No importar el directorio review/ al repositorio público. El auditor valida hashes de los grupos y esquema; informa por campo y registra el hash de la política. El candidato es opcional y privado, no contiene multimedia ni calificaciones alternativas ambiguas y excluye registros cuya identidad (serial, nombre, región) no esté aprobada. No se modifican los datos originales.

Resultado de la revisión inicial sobre 12.917 ediciones: 0 identidades aprobadas mientras PCSX2 esté pendiente; 42 campos de desarrollador, 2 de jugadores y 4 de fecha con fuente CC0 admitida. No se pierden los registros originales. La cobertura y la aprobación son conceptos distintos.

## Aprobación manual

No cambiar estados para hacer que pase el validador. Para una fuente externa:
1. Verificar permiso aplicable a los datos concretos y su redistribución pública, incluyendo las fuentes anteriores, la licencia aplicable y la atribución.
2. Registrar evidencia, responsable (`reviewed_by`), justificación (`permission_notes`), licencia y campos concretos. Guardar aviso y texto de licencia en `licenses/`, con ruta `notice_file` y SHA-256 exacto `notice_sha256`. Cumplir además todos los requisitos aplicables, incluida la disponibilidad de la fuente de material GPL cuando corresponda; el programa no puede verificar jurídicamente ese cumplimiento.
3. Solo entonces marcar `status: approved`. Los estados `pending`, `denied` y cualquier URL desconocida bloquean esos campos. Todas las fuentes que reclaman un campo deben estar aprobadas; no basta una sola.
4. Regenerar auditoría y candidato; revisar manualmente la exactitud y procedencia, corregir conflictos y comprobar los enlaces. No añadir recursos multimedia hasta tener autorización de la fuente y de cada URL.
5. Preparar `data/production-games.json` y `data/production-approval.json` explícitamente. Registrar SHA-256 del catálogo y de `config/source-policy.json`, además de las fuentes, URLs multimedia y correcciones autorizadas. Los hashes se obtienen con `Get-FileHash -Algorithm SHA256` (usar hexadecimal en minúsculas).
6. Una vez exista autorización real, el responsable puede habilitar `public_catalog_enabled` y ejecutar `py scripts/prepare_site.py --mode production`. El despliegue demo no cambia. El resultado incluye créditos de terceros y una copia de sus avisos verificados.

No se autoriza automáticamente una fuente por tener licencia GPL, estar disponible en GitHub, tener un enlace activo o declarar que es libre. Los avisos de terceros no quedan cubiertos por PolyForm Noncommercial. La licencia del código OPC2 permanece intacta.

Esta herramienta audita una política documentada, no determina derechos legales ni comprueba la veracidad de una autorización. La lista inicialmente aprobada no permite reconstruir una edición completa; el bloqueo es intencional.

## Respuestas del 20-12-2026

PCSX2 respondió favorablemente a la solicitud sobre nombres, seriales y regiones.
PlayStation Datacenter no presenta objeciones y solicita reconocimiento, aclarando
que no es titular de todos los derechos. El estado de producción de PCSX2 sigue
pendiente por las fuentes anteriores. El informe inicial está en
`private/rights-report-initial.json`. La revisión filtrada
`private/confirmed-review/` permite probar los datos de PCSX2 y Wikidata
sin mezclar datos de fuentes pendientes. No es una autorización de publicación.

## Revisión documental del 20-12-2026

La revisión de la documentación pública y de las respuestas registradas confirma las mismas decisiones de alcance. En la beta local se conservan los 12.917 seriales, nombres y regiones de PCSX2, los 42 desarrolladores, 2 cantidades máximas de jugadores y 4 fechas estructuradas de Wikidata, las 20.988 referencias directas de carátulas de xlenore y las 37.813 referencias de navegación de Luden02 y Libretro. Los cuatro valores de fecha de Wikidata tienen alcance regional sin especificar.

La revisión identificó CC BY-SA 4.0 en el repositorio [Libretro Database](https://github.com/libretro/libretro-database/blob/master/LICENSE) y MIT en el [repositorio de análisis histórico de puntuaciones](https://github.com/ChristopherSJames/Video-Game-Releases-DEC-2016). Los campos importados de sus fuentes anteriores y el material gráfico requieren la revisión específica ya pendiente. La [documentación de GDX](https://github.com/GDX-X/OPL-Games-Infos-Database-Project#credit) permite utilizar su archivo en proyectos PS2 y solicita reconocimiento; conserva fuentes anteriores cuyos derechos deben verificarse para esta modalidad.

Al reproducir el candidato en memoria se obtuvieron exactamente los registros y las referencias de la beta vigente. No se han identificado campos adicionales incorporables del inventario local con la evidencia de permisos actual. La política de producción sigue bloqueando la identidad completa, y únicamente los valores estructurados registrados de Wikidata satisfacen la política de campos aprobados. Consultar [Fuentes](SOURCES.md) para el alcance documental por proveedor. La evidencia y los recuentos de la auditoría permanecen en el directorio privado.

## Ampliación de datos estructurados Wikidata (20-12-2026)

La beta y la revisión filtrada admiten hechos CC0 revisados por edición a partir de `imports/wikidata-editions.json`. El generador `scripts/wikidata_editions.py` verifica el catálogo de origen, los hashes de las respuestas de consulta, el serial P2606, el mercado local y la política de campos antes de completar valores ausentes. La revisión original y las declaraciones conflictivas se conservan. Cada hecho añadido identifica la entidad, evidencia, alcance y confianza. Las fechas sin mercado explícito permanecen con alcance `unspecified`, y la cantidad máxima de jugadores requiere una declaración P1873 explícita. La identidad del catálogo y los enlaces multimedia mantienen su política anterior. La ampliación se aplica a las dos vistas privadas.

El informe por edición, las consultas SPARQL y sus respuestas quedan en `private/wikidata-2026-12-20/`. [Acceso a los datos Wikidata](https://www.wikidata.org/wiki/Wikidata:Data_access), [identificador PlayStation P2606](https://www.wikidata.org/wiki/Property:P2606) y [máximo de jugadores P1873](https://www.wikidata.org/wiki/Property:P1873).

La segunda revisión amplía la identificación con [P7707](https://www.wikidata.org/wiki/Property:P7707) (URL de PlayStation DataCenter, con ruta PS2 y serial exactos) y [P9636](https://www.wikidata.org/wiki/Property:P9636) (identificador de la base japonesa de software PlayStation). Los hechos incorporados siguen procediendo de declaraciones estructuradas CC0 de Wikidata. Las demás fuentes se usan para verificar correspondencias y conflictos, conforme a la política vigente. La consulta acotada de [P13351](https://www.wikidata.org/wiki/Property:P13351) y [P528](https://www.wikidata.org/wiki/Property:P528) devolvió cero seriales en esta búsqueda.

Los campos cuestionados pueden quedar suspendidos (`status: withheld`) en la evidencia privada, con el motivo documentado. El generador conserva el candidato y deja ausente el valor en las vistas privadas hasta resolver su atribución. El informe `private/wikidata-alternatives-2026-12-20/report.json` recoge las coincidencias, declaraciones, alternativas discutidas y verificaciones. Los snapshots anteriores se conservan.

La tercera ampliación verifica [P7886](https://www.wikidata.org/wiki/Property:P7886) mediante los paquetes físicos PS2 registrados en la base japonesa Media Arts Database. El cruce comprueba número de producto exacto, plataforma, título y lugar de publicación japonés. Una fecha incorporada debe ser una declaración estructurada de Wikidata con precisión de día coincidente con la fecha del paquete o un calificador de publicación del identificador exacto. Los códigos especiales se conservan con su formato original y requieren evidencia específica de mercado. Las declaraciones disputadas permanecen auditables.

Las declaraciones de esa ampliación proceden de Wikidata CC0. MADB Lab, de la Agencia para Asuntos Culturales de Japón, aporta corroboración de correspondencia y alcance bajo [sus condiciones de uso compatibles con CC BY 4.0](https://mediag.bunka.go.jp/madb_lab/user_terms/). Se identifica el paquete original, el cruce efectuado y su atribución en la procedencia. El informe, inventario de códigos especiales, consultas y respuestas se conservan en `private/wikidata-special-2026-12-20/`.

### MADB: metadatos directos de paquetes PS2 (21-12-2026)

La aprobación local registrada en `config/source-policy.json` y `config/beta-sources.json` permite fechas explícitas de publicación, máximos registrados de jugadores y créditos de desarrollo con rol explícito para paquetes físicos japoneses PS2. La política de producción conserva el estado `pending`. Los paquetes consultados enlazan a [RCGS Collection, que ofrece sus metadatos bajo CC0](https://collection.rcgs.jp/page/about). Se conserva el enlace MADB, el recurso RCGS, las condiciones, la atribución y la transformación realizada por OPC2 API. El aviso `licenses/MADB-notice.txt` se incorpora a las vistas privadas.

La selección exige número de producto, título normalizado y mercado compatibles, un único paquete inequívoco y una fuente RCGS registrada. Se conservan los conflictos históricos y campos ambiguos para revisión. Los créditos genéricos de creador/editor, las clasificaciones CERO, imágenes y demás medios quedan fuera de la incorporación. Consultas, respuestas completas con hashes, selección por serial y comprobaciones se guardan en `private/madb-direct-2026-12-21/`.

### GDX-X y GameDB-PS2: selección contrastada (21-12-2026)

Se registró el permiso de GDX-X para metadatos seleccionados de proyectos PS2 no comerciales y el de GameDB-PS2 bajo GPL-3.0. Se contrastan los datos con las fichas factuales de [PlayStation Datacenter](https://psxdatacenter.com/main.html), que pide atribución, usando el respaldo de fichas que GameDB publica. La selección exige coincidencia de serial, título, región y valor; las fuentes relacionadas conservan atribución y confianza media. La revisión local abarca solo los hechos contrastados de desarrollador, fecha regional y máximo registrado de jugadores. Las calificaciones, medios y demás datos de sus fuentes anteriores continúan pendientes. Las decisiones se registran en `private/gdx-gamedb-2026-12-21/` con evidencia y hashes. La producción conserva `pending` para las tres fuentes. El aviso `licenses/PS2-corroborated-notice.txt` acompaña a las vistas privadas.

### RCGS directo y conflictos históricos (21-12-2026)

[RCGS Collection](https://collection.rcgs.jp/page/about) ofrece sus metadatos bibliográficos bajo CC0 y pide atribución, vínculos a los recursos originales e indicación de cambios. La revisión local incorpora hechos de paquetes físicos PS2 japoneses con modelo exacto, título/variante y publicación verificados: fechas, máximo registrado de jugadores y roles explícitos de desarrollo. Conserva la URL del paquete y el aviso `licenses/RCGS-notice.txt`. Las imágenes, descripciones y clasificaciones de edad quedan fuera de esta aprobación. La selección y su evidencia se registran en `private/rcgs-direct-2026-12-21/`. La política de producción conserva su estado pendiente.

Se revisaron también los conflictos históricos de GDX/GameDB. Se admite el crédito de desarrollo cuando ambos candidatos y la ficha exacta distinguen explícitamente el desarrollador del editor coincidente con el candidato histórico. Los conflictos sin evidencia suficiente y los datos autorizados anteriores se conservan. Los informes de conflictos y coincidencias contienen la decisión por campo y serial.

## Baja solicitada por el creador de una fuente

1. Comprobar que quien abre la solicitud es responsable de la fuente: la cuenta debe ser propietaria del repositorio o aportar otra prueba verificable. Si no se puede comprobar, pedir la prueba en la misma solicitud. El motivo no es necesario para aceptarla.
2. Cambiar la fuente a `"status": "denied"` en `config/source-policy.json` y a `"enabled": false` en `config/beta-sources.json`.
3. Regenerar y verificar como se indica en la sección siguiente. Si una fuente deriva de la retirada, revisar también esos datos.
4. Responder en la solicitud cuando la versión actualizada esté publicada.

## Retirada y regeneración local

Una fuente con `status: denied` prevalece sobre las excepciones de la beta y de la revisión filtrada. Deshabilitar también su interruptor en `config/beta-sources.json` cuando exista. La política de producción mantiene su validación independiente. Regenerar `scripts/build_beta.py` y `scripts/build_confirmed_review.py`, verificar que la fuente retirada no figura en los datos ni en las referencias activas, y comprobar los manifiestos y sus hashes. Las páginas de fuentes informan de los proveedores deshabilitados sin ofrecer enlaces activos a ellos.

La beta exige el manifiesto vigente y valida las referencias de navegación con su hash. La actualización retira objetos obsoletos de las cachés gestionadas. Las copias históricas privadas conservan la trazabilidad y no deben servirse como versiones vigentes. La retirada del despliegue requiere autorización y no controla las copias descargadas por terceros.

## Comprobación técnica de enlaces multimedia

La comprobación se realiza sobre enlaces ya registrados de proveedores habilitados en la revisión, con las decisiones de permisos intactas. El validador utiliza HEAD sin seguir redirecciones automáticamente; no descarga archivos de imágenes. Los resultados y las listas de rutas se guardan exclusivamente en `private/`.

```powershell
py -B scripts/validate_v2_media.py --catalog review/v2 --out private/media-validation/sample.json --cache private/media-validation/head-cache.json --per-repo 8 --interval 1
py -B scripts/validate_v2_media.py --catalog review/v2 --out private/media-validation/tree-report.json --tree-dir private/media-validation/trees --interval 2
py -B scripts/validate_v2_media.py --catalog review/v2 --out private/media-validation/tree-report.json --tree-dir private/media-validation/trees --max-subtrees 12 --interval 2
py -B scripts/validate_v2_media.py --catalog review/v2 --out private/media-validation/head-batch.json --cache private/media-validation/head-cache.json --unresolved-from private/media-validation/tree-report.json --batch-size 30 --interval 1
py -B scripts/validate_v2_media.py --catalog review/v2 --out private/media-validation/summary.json --summary-from private/media-validation/tree-report.json --cache private/media-validation/head-cache.json --beta-site private/beta-site
```

- HEAD 200 con tipo de imagen acredita la respuesta técnica de esa URL en el momento registrado. Los 404/410 requieren contraste antes de retirar referencias. Las redirecciones, respuestas de otro tipo, fallos de red y límites quedan diferenciados.
- Los lotes por árbol Git contrastan rutas exactas en una revisión de los metadatos del repositorio. La existencia de una ruta no acredita una respuesta HTTP individual. Cuando GitHub devuelve `truncated`, la ausencia de una ruta queda pendiente salvo que se compruebe el subárbol completo correspondiente. Se reservan solicitudes de cuota y se reutilizan árboles y resultados HEAD por caché; `--fresh` fuerza una consulta nueva.
- En caso de 401, 403, 429, `Retry-After` o un fallo de conexión, detener el lote y revisar antes de reanudarlo. Los archivos de informes incluyen horas de consulta. No se eleva un permiso por un resultado HTTP favorable ni se reemplaza una portada por otra edición sin evidencia.
- Para lotes adicionales de HEAD se puede usar `--workers 3 --interval 1 --batch-size 200`, con un nombre de informe diferente y la misma caché. Cada ronda espera a que terminen las solicitudes activas, guarda sus resultados y pausa antes de la siguiente. El número máximo de solicitudes simultáneas es tres.

Referencias técnicas: [Git trees](https://docs.github.com/en/rest/git/trees), [límites de la API REST](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) y [buenas prácticas de GitHub](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api).

### Conflictos de ediciones internacionales (21-12-2026)

La aprobación local incorpora hechos de fichas PS2 por serial contrastados con [Wikidata CC0](https://www.wikidata.org/wiki/Wikidata:Data_access), GDX-X/GameDB-PS2 y comunicados de lanzamiento oficiales cuando coinciden. Se atribuyen los créditos de título como corroboración del rol de edición; las fechas regionales se acreditan mediante ficha de edición y mercado verificado. Los máximos de jugadores usan cifras explícitas registradas en los campos de compatibilidad de la ficha. La selección privada conserva las declaraciones, URL, alcance y confianza de cada campo; los comunicados aportan corroboración factual. El aviso `licenses/Worldwide-conflicts-notice.txt` acompaña a ambas vistas privadas. Los estados de producción permanecen vigentes.

### Seguimiento de conflictos e identidades (22-12-2026)

La revisión local adicional admite modelos únicos de paquetes físicos RCGS CC0 con denominación coincidente y mercado acreditado por publicación japonesa o formato NTSC J explícito. Los créditos y máximos de registros exactos PS2 se contrastan con declaraciones Wikidata y documentación primaria o bibliográfica, preservando las URL de corroboración y su alcance. `licenses/Followup-conflicts-notice.txt` acompaña a las vistas privadas; los permisos de producción conservan su estado.

### Revisión por serial y mercado (22-12-2026)

Se incorporan exclusivamente hechos seleccionados de fichas exactas PlayStation Datacenter y declaraciones estructuradas Wikidata CC0 comprobadas mediante registros de publicación por serial, mercado y código de barras cuando consta. Las fichas GameFAQs y comunicados originales son corroboración de los hechos de las fuentes ya revisadas; se conservan enlaces y alcance por campo, así como el aviso `licenses/Serial-conflicts-notice.txt`. Los estados de producción permanecen vigentes.
