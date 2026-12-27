"""Human-readable portal pages shared by generated catalog modes."""
from html import escape
from urllib.parse import quote
import json


def configure_client(out, mode):
    client=out/"v2/catalog-v2.js"
    text=client.read_text(encoding="utf-8")
    marker='const MODE="review";'
    if marker not in text:raise ValueError("No se pudo configurar el modo del cliente v2")
    client.write_text(text.replace(marker,"const MODE="+json.dumps(mode)+";",1),encoding="utf-8")


def render_page(title, body):
    return f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · OPC2 API</title>
<style>
:root{{color-scheme:dark;font:16px/1.6 system-ui;background:#0b111b;color:#eaf1ff}}
body{{margin:0}}main{{max-width:920px;margin:auto;padding:2rem 1.25rem}}
header{{border-bottom:1px solid #29384d;padding:1rem 1.25rem;background:#131d2c}}
nav{{max-width:920px;margin:auto;display:flex;gap:1.4rem;flex-wrap:wrap}}
a{{color:#66ddda}}a:focus-visible{{outline:2px solid #83aaff}}h1{{line-height:1.2}}
img{{display:block;width:min(100%,740px);margin:0 auto 1.5rem}}code{{overflow-wrap:anywhere}}
article{{background:#131d2c;border:1px solid #29384d;border-radius:12px;padding:1rem 1.25rem;margin:1rem 0}}
dt{{font-weight:bold}}dd{{margin:0 0 1rem;color:#c3d0e3}}footer{{color:#96a9c3;margin-top:2rem}}
</style></head><body><header><nav aria-label="Navegación principal">
<a href="index.html">Inicio</a><a href="v2/explorer.html">Explorer</a><a href="api.html">API</a>
<a href="fuentes.html">Fuentes y permisos</a><a href="retirada.html">Retirada</a></nav></header>
<main>{body}<footer>AkiraXleb · OPC2 API · Proyecto independiente no comercial<br>
<a href="LICENSE">Licencia</a> · <a href="NOTICE">Créditos</a></footer></main></body></html>'''


def removal_link(repository, source=""):
    """Link to the withdrawal form, which is reserved for the owners of a source."""
    url = f"https://github.com/{repository}/issues/new?template=source-removal.yml"
    return escape(url + ("&source=" + quote(source, safe="") if source else ""), quote=True)


def write_pages(out, mode, repository, *, providers=None, credits=()):
    descriptions={
        "demo":"Demostración con datos ficticios. El catálogo real permanece en revisión privada.",
        "beta":"Beta de revisión con metadatos y enlaces externos. Persisten permisos pendientes.",
        "public-beta":"Beta pública con datos reales de fuentes acreditadas. Puede contener errores; los datos marcados «(sin contrastar)» proceden de una sola fuente o de un registro sin confirmar.",
        "review":"Revisión privada de fuentes con respuesta favorable o CC0. Publicación pendiente.",
        "production":"Catálogo autorizado para publicación conforme al registro de aprobación.",
    }
    description=descriptions[mode]
    index=f'''<img src="assets/opc2-api-logo.png" alt="OPC2 API"><h1>Catálogo de metadatos PlayStation 2</h1>
<p>{description}</p><p><a href="v2/explorer.html">Abrir Explorer 2.0</a></p>
<article><h2>API estática</h2><p>Consulta ediciones por serial y sincroniza los metadatos con archivos versionados.</p>
<a href="api.html">Documentación de la API</a></article>
<article><h2>Fuentes y derechos</h2><p>Consulta las procedencias, los créditos y las condiciones de uso.</p>
<a href="fuentes.html">Fuentes y permisos</a> · <a href="retirada.html">Solicitar retirada</a></article>'''
    sync_note=("La beta requiere obtener el manifiesto vigente en cada sesión. Si no está disponible, la consulta debe detenerse."
               if mode in ("beta","public-beta") else "El cliente puede consultar una caché validada sin conexión cuando no hay una actualización pendiente.")
    api=f'''<h1>Documentación de la API</h1><p>{description}</p>
<article><h2>API v1 · Compatible</h2><p><code>index.json</code> enumera los grupos de seriales y sus hashes SHA-256.
Cada grupo en <code>games/&lt;PREFIJO&gt;.json</code> contiene fichas por serial.</p>
<a href="index.json">Abrir índice JSON v1</a></article>
<article><h2>API v2 · Versionada</h2><p>El manifiesto proporciona los hashes, tamaños y rutas de los objetos inmutables.
Los grupos <code>editions/</code>, <code>titles/</code> y <code>sources</code> permiten reconstruir una edición.
Verifica todos los objetos antes de confirmar un manifiesto nuevo. {sync_note}</p>
<a href="v2/index.json">Abrir manifiesto JSON v2</a></article>
<p>Los seriales identifican ediciones. Los valores desconocidos se representan con valores nulos o listas vacías.</p>'''
    sources=f'<h1>Fuentes y permisos</h1><p>{description}</p>'
    if providers is not None:
        statuses={"maintainer_positive_upstream_pending":"Respuesta favorable; derechos anteriores pendientes",
                  "CC0-1.0":"CC0, datos estructurados dentro del alcance registrado",
                  "CC-BY-4.0-compatible-local":"Condiciones compatibles con CC BY 4.0; metadatos de paquetes, revisión local",
                  "corroborated_facts_local":"Permiso registrado y metadatos contrastados; revisión local",
                  "includes_uncorroborated_facts_local":"Permiso del mantenedor; incluye datos sin contrastar, solo beta privada",
                  "GPL-3.0-upstream-pending":"GPL-3.0 declarada; condiciones de ScreenScraper pendientes; solo beta privada",
                  "CC-BY-SA-4.0":"CC BY-SA 4.0; datos sin contrastar, solo beta privada",
                  "CC-BY-4.0-compatible":"Condiciones compatibles con CC BY 4.0",
                  "corroborated_facts":"Permiso registrado y metadatos contrastados",
                  "includes_uncorroborated_facts":"Permiso del mantenedor; incluye datos sin contrastar",
                  "GPL-3.0-upstream-unconfirmed":"GPL-3.0 declarada en el repositorio; condiciones de ScreenScraper sin confirmar",
                  "CC-BY-SA-4.0-shared":"CC BY-SA 4.0; incluye datos sin contrastar",
                  "upstream_denied":"Fuente anterior retirada",
                  "documented_downloader_use_specific_permission_pending":"Uso documentado por descargadores; permiso específico pendiente",
                  "archival_collection_permission_pending":"Permiso de la colección pendiente",
                  "permission_pending":"Permiso pendiente", "denied":"Fuente denegada"}
        kinds={"identity":"Identidad de la edición", "structured_facts":"Datos estructurados",
               "external_cover_links":"Enlaces de carátulas externas", "external_navigation_only":"Navegación al sitio original"}
        for key,provider in providers.items():
            name=escape(key);enabled=provider["enabled"]
            if enabled:name=f'<a href="{escape(provider["url"],quote=True)}">{name}</a>'
            status=escape(statuses.get(provider["status"],provider["status"]))
            kind=escape(kinds.get(provider["kind"],provider["kind"]))
            leave=f'<p><a href="{removal_link(repository,provider["url"])}">Soy el creador y quiero darme de baja</a></p>' if enabled and repository else ""
            sources+=f'<article><h2>{name}</h2><dl><dt>Uso</dt><dd>{kind}</dd><dt>Estado</dt><dd>{"Habilitada" if enabled else "Deshabilitada"} · {status}</dd><dt>Créditos</dt><dd>{escape(provider["credit"])}</dd></dl>{leave}</article>'
        if mode in ("beta","public-beta"):sources+='<p><a href="providers.json">Política de fuentes en JSON</a> · <a href="coverage.json">Cobertura en JSON</a></p>'
        if (out/"licenses/PCSX2-data-credits.txt").is_file():sources+='<p><a href="licenses/PCSX2-data-credits.txt">Créditos de PCSX2 y fuentes originales</a> · <a href="licenses/GPL-3.0.txt">GPL-3.0</a> · <a href="licenses/PCSX2-notice.txt">Aviso de PCSX2</a></p>'
        if (out/"licenses/MADB-notice.txt").is_file():sources+='<p><a href="licenses/MADB-notice.txt">Atribución y condiciones de MADB</a></p>'
        if (out/"licenses/PS2-corroborated-notice.txt").is_file():sources+='<p><a href="licenses/PS2-corroborated-notice.txt">Atribución y condiciones de GDX-X, GameDB-PS2 y PlayStation Datacenter</a></p>'
        if (out/"licenses/Tom-Bruise-notice.txt").is_file():sources+='<p><a href="licenses/Tom-Bruise-notice.txt">Atribución de Tom-Bruise, Veritas83 y ScreenScraper</a></p>'
        if (out/"licenses/Wikipedia-notice.txt").is_file():sources+='<p><a href="licenses/Wikipedia-notice.txt">Atribución de Wikipedia (CC BY-SA 4.0)</a></p>'
        if (out/"licenses/RCGS-notice.txt").is_file():sources+='<p><a href="licenses/RCGS-notice.txt">Atribución de RCGS Collection (CC0)</a></p>'
        if (out/"licenses/Worldwide-conflicts-notice.txt").is_file():sources+='<p><a href="licenses/Worldwide-conflicts-notice.txt">Revisión de conflictos regionales y créditos</a></p>'
        if (out/"licenses/Followup-conflicts-notice.txt").is_file():sources+='<p><a href="licenses/Followup-conflicts-notice.txt">Revisión adicional de conflictos e identidades</a></p>'
        if (out/"licenses/Serial-conflicts-notice.txt").is_file():sources+='<p><a href="licenses/Serial-conflicts-notice.txt">Contraste de datos por serial y mercado</a></p>'
    if mode=="public-beta":sources+='<p><a href="DATA-LICENSES.txt">Licencias y condiciones de los datos</a></p>'
    for credit in credits:
        sources+=f'<article><h2>{escape(credit["id"])}</h2><p>{escape(credit["credit"])} · {escape(credit["license"])}</p><a href="{escape(credit["evidence"],quote=True)}">Evidencia registrada</a>'
        if credit.get("notice"):sources+=f' · <a href="{escape(credit["notice"],quote=True)}">Aviso de licencia</a>'
        if repository:sources+=f'<p><a href="{removal_link(repository,credit["evidence"])}">Soy el creador y quiero darme de baja</a></p>'
        sources+='</article>'
    if mode=="demo":sources+='<p>Los dos registros de la demo son ficticios. No incorporan catálogos privados ni medios externos.</p>'
    sources+='<p>Los datos y medios de terceros conservan sus derechos. Un enlace activo no demuestra autorización ni exactitud.</p>'
    withdrawal='''<h1>Solicitar retirada</h1>
<article><h2>Soy el creador de una fuente</h2><p>Si creaste o mantienes un repositorio o una base de datos que usamos, puedes darte de baja.
Puedes explicar el motivo o indicar solo que no quieres participar. Retiraremos tus datos y tus enlaces del catálogo.</p>
<p>Para evitar bajas falsas, abre la solicitud con la cuenta propietaria del repositorio o indica cómo comprobar que eres su responsable.</p>
<p>If you created or maintain a source we use, you can opt out. A reason is optional.</p>{form}</article>
<h2>Otros casos</h2><p>Indica el proveedor, URL, serial o campo afectado, y el motivo de la solicitud.
Evita publicar datos personales o documentación confidencial en Issues.</p>
<p>Tras revisar la solicitud, el mantenedor puede deshabilitar la fuente y regenerar el catálogo. La retirada se aplica a las versiones actualizadas y a las cachés gestionadas por los clientes compatibles. Las copias descargadas por terceros quedan fuera de ese control.</p>'''.format(form=f'<p><a href="{removal_link(repository)}">Quiero darme de baja / Opt out</a></p>' if repository else "")
    if repository:
        url=f'https://github.com/{repository}/issues/new?title='+quote('Solicitud de retirada / Removal request')
        withdrawal+=f'<p><a href="{escape(url,quote=True)}">Abrir solicitud en GitHub</a></p>'
    for filename,title,body in (("index.html","Inicio",index),("api.html","API",api),("fuentes.html","Fuentes y permisos",sources),("retirada.html","Retirada",withdrawal)):
        (out/filename).write_text(render_page(title,body),encoding="utf-8")
