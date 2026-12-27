"""Public beta profile: selected sources, public wording and a final content check.

It does not approve the production catalog: public_catalog_enabled is not
changed, and a source withdrawn in source-policy.json is also removed here.
"""
import copy
import re
from pathlib import Path

from build import ROOT
import validate_rights as rights


PROFILE = ROOT / "config/public-beta.json"
BANNER = "Beta pública · Los datos pueden contener errores"
STATUSES = {
    "CC-BY-4.0-compatible-local": "CC-BY-4.0-compatible",
    "corroborated_facts_local": "corroborated_facts",
    "includes_uncorroborated_facts_local": "includes_uncorroborated_facts",
    "GPL-3.0-upstream-pending": "GPL-3.0-upstream-unconfirmed",
    "CC-BY-SA-4.0": "CC-BY-SA-4.0-shared",
}
# Phrases of the private review, with their public wording. Conditions that are
# still unconfirmed stay stated as such.
WORDING = (
    (" Solo beta privada.", ""),
    ("Revisión local ", "Revisión "),
    (" Alcance: revisión local OPC2 API.", ""),
    (" y se usan solo en la beta privada", ""),
    (" Antes de publicarlos hay que revisar las obligaciones de atribución y compartir igual.",
     " Los datos tomados de Wikipedia se ofrecen bajo la misma licencia."),
    ("Los campos seleccionados corresponden exclusivamente a la revisión local. Los derechos de producción mantienen su estado vigente.",
     "Los derechos de terceros se conservan."),
    (" La aprobación de los campos seleccionados es local; los estados de producción se mantienen.", ""),
    (" se preservan en la evidencia privada", " se conservan en el registro de revisión"),
    ("se conservan en la evidencia privada. Aprobación local de los campos seleccionados, sin ampliar derechos de otros datos.",
     "se conservan en el registro de revisión, sin ampliar derechos de otros datos."),
    ("Este candidato local no constituye autorización de las fuentes anteriores.",
     "Esta beta no constituye autorización de las fuentes anteriores."),
)
FORBIDDEN = re.compile(
    r"beta privada|evidencia privada|revisión local|candidato local|(?<![\w/])private/|respuestas-permisos|"
    r"[A-Za-z]:\\+(?:Users|OPC2)|[\w.+-]+@[\w-]+\.[a-z]{2,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|BEGIN [A-Z ]*PRIVATE KEY", re.I)
TEXT = {".json", ".html", ".js", ".txt", ".css", ".svg", ""}


def load_profile(path=PROFILE):
    profile = rights.load(path)
    if not profile.get("sources") or not isinstance(profile["sources"], list):
        raise ValueError("Perfil de beta pública sin fuentes")
    return profile


def select_sources(cfg, profile):
    unknown = set(profile["sources"]) - set(cfg)
    if unknown:
        raise ValueError("Fuentes desconocidas en la beta pública: " + ", ".join(sorted(unknown)))
    selected = copy.deepcopy(cfg)
    for name, settings in selected.items():
        settings["enabled"] = settings["enabled"] is True and name in profile["sources"]
    return selected


def public_text(text):
    for private, public in WORDING:
        text = text.replace(private, public)
    return text


def prepare(games, cfg, profile):
    """Return the records and sources with public wording, without excluded sources."""
    games = copy.deepcopy(games)
    for game in games.values():
        for source in game["sources"]:
            source["rights"] = public_text(source["rights"])
    providers = {}
    for name, settings in cfg.items():
        if name in profile["sources"] and settings["enabled"]:
            providers[name] = {**settings, "status": STATUSES.get(settings["status"], settings["status"])}
    return games, providers


def summary_cards(html):
    """Show the fields this beta contains instead of covers, screenshots and ratings."""
    for old, new in (
        ("<span>Carátulas 2D</span>", "<span>Desarrolladores</span>"),
        ("<span>Capturas</span>", "<span>Fechas de salida</span>"),
        ("<span>Calificaciones</span>", "<span>Cantidad de jugadores</span>"),
        ('[["covers","cover2"],["shots","screenshots"],["ratings","rating"]]',
         '[["covers","developer"],["shots","date"],["ratings","players"]]'),
    ):
        if html.count(old) != 1:
            raise ValueError("No se pudo preparar el resumen de la beta pública")
        html = html.replace(old, new)
    return html


def finish(stage, providers, profile):
    """Add the public files and stop the build if private content remains."""
    for notice in sorted((stage / "licenses").glob("*.txt")):
        if notice.name != "GPL-3.0.txt" and notice.name != "PCSX2-notice.txt":
            notice.write_text(public_text(notice.read_text(encoding="utf-8")), encoding="utf-8")
    lines = [
        "OPC2 API · Licencias y condiciones de los datos / Data licences",
        "",
        "La licencia PolyForm Noncommercial del archivo LICENSE cubre solo el código y la documentación de OPC2 API.",
        "Los datos conservan las condiciones de cada fuente. Cada ficha indica qué fuente aporta cada campo.",
        "The LICENSE file covers the OPC2 API code only. Data keeps the terms of each source, named per field in every record.",
        "",
    ]
    for name, settings in providers.items():
        lines += [f"{name}: {settings['status']}", f"  Créditos / Credits: {settings['credit']}", f"  {settings['url']}"]
    lines += [
        "",
        "GPL-3.0: PCSX2, GameDB-PS2 y Tom-Bruise. Texto en licenses/GPL-3.0.txt.",
        "GDX-X: permiso para metadatos seleccionados en proyectos de PS2 no comerciales.",
        "Wikipedia: CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/",
        "MADB: condiciones compatibles con CC BY 4.0, https://creativecommons.org/licenses/by/4.0/",
        "Wikidata y RCGS Collection: CC0 1.0, https://creativecommons.org/publicdomain/zero/1.0/",
        "Los derechos de las fuentes originales citadas por los mantenedores siguen sin confirmarse en algunos casos.",
        "No se incluyen carátulas, ROM, BIOS ni otros medios de terceros.",
        "",
        "Los creadores de una fuente pueden pedir la baja en retirada.html / Source owners can opt out in retirada.html",
    ]
    (stage / "DATA-LICENSES.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (stage / ".nojekyll").touch()
    check(stage)


def check(stage):
    problems = []
    for path in sorted(Path(stage).rglob("*")):
        if path.is_file() and path.suffix in TEXT:
            match = FORBIDDEN.search(path.read_text(encoding="utf-8"))
            if match:
                problems.append(f"{path.relative_to(stage).as_posix()}: {match.group(0)}")
    if problems:
        raise ValueError("Contenido privado en la beta pública: " + "; ".join(problems[:10]))
