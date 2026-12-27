<p align="center">
  <img src="assets/opc2-api-logo.png" alt="OPC2 API" width="760">
</p>

<h1 align="center">OPC2 API</h1>

<p align="center">Catálogo estático y versionado de metadatos para bibliotecas de PlayStation 2.</p>

<p align="center"><a href="README.md">English</a> · <a href="docs/ARCHITECTURE.md">Arquitectura</a> · <a href="docs/CONTRIBUTING.md">Contribuir</a></p>

## Estado

OPC2 API identifica juegos por serial, relaciona ediciones regionales, conserva la procedencia de sus datos y sincroniza archivos JSON por hash. No necesita un servidor dedicado ni tokens en el cliente.

La **beta pública** contiene datos reales de 12.917 ediciones y 11.345 fichas de título: desarrollador en el 85,8 %, jugadores en el 69,4 % y fecha en el 65,7 %. El sitio generado está en la rama `gh-pages`. Los datos marcados «(sin contrastar)» proceden de una sola fuente o de un registro sin confirmar, y puede haber errores. Cada ficha nombra la fuente de cada campo y [`DATA-LICENSES.txt`](https://github.com/AkiraXleb/opc2-api/blob/gh-pages/DATA-LICENSES.txt) reúne las condiciones. No se distribuyen carátulas, ROMs ni otros medios de terceros.

## Uso local

```powershell
py -m pip install -r requirements.txt
py scripts/prepare_site.py --mode demo
py -m http.server 8000 --directory public
```

- [Inicio](http://localhost:8000/)
- [Explorer 2.0](http://localhost:8000/v2/explorer.html)
- [Documentación de API](http://localhost:8000/api.html)
- [Fuentes y permisos](http://localhost:8000/fuentes.html)
- [Solicitar retirada](http://localhost:8000/retirada.html)
- [API v2](http://localhost:8000/v2/index.json)
- [API v1 compatible](http://localhost:8000/index.json)

La demo utiliza seriales ficticios, como `DEMO-00001`.
Si también utilizas la revisión privada, sirve la demo en un puerto local distinto, por ejemplo 8003, para separar el almacenamiento del navegador por origen.

La beta privada requiere el manifiesto vigente en cada sesión. Con el servidor beta iniciado, el cliente Python permite consultar una edición con `py scripts/catalog_v2.py --cache cache-opc2/beta get SLUS-21050 --url http://localhost:8002/v2/`. Si hay una actualización conocida incompleta, se bloquea la consulta de la versión anterior.

## Correcciones comunitarias

Configura `github_repository` en `config/project.json` para habilitar el envío de propuestas a GitHub. El usuario necesita una cuenta de GitHub y debe confirmar el envío. Un Issue no modifica el catálogo: hace falta revisión y aprobación.

## Estado y publicación

Las pruebas y la generación de demo están automatizadas. La beta pública usa solo las fuentes de `config/public-beta.json`. Siguen pendientes las carátulas y otros recursos multimedia, la integración nativa con OPC2 y la aprobación del catálogo de producción. Consulta [la guía de publicación](docs/DEPLOYMENT.md).

OPC2 API es independiente y no está afiliada a Sony, PlayStation, PCSX2 ni los proveedores de metadatos. Cada fuente conserva sus derechos.


## Créditos de las fuentes y baja

Cada ficha nombra y enlaza sus fuentes. Si creaste o mantienes una fuente que usamos, puedes pedir la baja con el
[formulario de baja](https://github.com/AkiraXleb/opc2-api/issues/new?template=source-removal.yml). El motivo es opcional.
Cuando confirmemos que eres responsable de la fuente, retiraremos sus datos y enlaces del catálogo.

## Licencia y créditos

El código original y la documentación asociada de esta revisión se ofrecen bajo la [licencia PolyForm Noncommercial 1.0.0](LICENSE).

**Creado por AkiraXleb y los colaboradores de OPC2.** Se permite el uso, modificación y redistribución no comerciales conforme a la licencia. Las copias, incluso modificadas, deben conservar el aviso obligatorio de autoría y copyright de [NOTICE](NOTICE), junto con los términos de licencia o su URL.

La venta y otros usos comerciales fuera de los fines permitidos por la licencia requieren autorización independiente de los titulares de derechos correspondientes. La licencia incluye permisos específicos para determinadas entidades sin fines de lucro, educativas y públicas. El código fuente está disponible, pero no se trata de una licencia de código abierto aprobada por la OSI. Se agradece un crédito visible adicional.

El nombre y el logotipo OPC2 quedan fuera de la licencia del software. Los datos y recursos de terceros conservan sus propios derechos. Este cambio no revoca permisos previamente concedidos para versiones anteriores.

## Donaciones

OPC2 API se desarrolla para facilitar el acceso a los metadatos y el mantenimiento de las bibliotecas de PS2. Si el proyecto te resulta útil, las donaciones voluntarias pueden apoyar su desarrollo, mantenimiento e infraestructura.

**Los enlaces de donación todavía no están disponibles.** Se agregarán aquí cuando exista una cuenta de financiación oficial. Donar es completamente opcional y nunca condiciona el acceso al software.

También puedes colaborar reportando información incorrecta, contribuyendo código o dando una estrella al repositorio.

## Source rights validation / Validación de permisos

[Source policy and audit guide / Guía de auditoría](docs/RIGHTS.md). Production remains blocked pending explicit authorization.
