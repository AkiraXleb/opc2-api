"""Add same-serial and title facts without independent confirmation to the private beta only.

Controlled by config/beta-options.json. Production and the confirmed-source
review never call this module, and the source policy is not changed.
"""
from collections import Counter
from datetime import date
import re

from build import ROOT, VALIDATOR
from corroborated_editions import PAGE
import validate_rights as rights


URLS = {"gdx": "https://github.com/GDX-X/OPL-Games-Infos-Database-Project", "gamedb": "https://github.com/niemasd/GameDB-PS2",
        "tom": "https://github.com/Tom-Bruise/PS2-OPL-CFG-Database"}
NAMES = {"tom": "Tom-Bruise OPL CFG", "wikipedia": "Wikipedia", "madb": "Media Arts Database", "wikidata": "Wikidata CC0", "psxdc": "PlayStation Datacenter", "gamedb": "GameDB-PS2", "gdx": "GDX OPL Games Infos"}
FIELDS = {"developers", "players", "release_date"}
WIKIDATA = re.compile(r"https://www\.wikidata\.org/entity/Q[1-9][0-9]*")
LINKS = {"wikipedia": re.compile(r"https://(en|ja)\.wikipedia\.org/w/index\.php\?title=[^\s&?#]+&oldid=[1-9][0-9]*"),
         "madb": re.compile(r"https://mediaarts-db\.artmuseums\.go\.jp/id/M[1-9][0-9]*")}
OPEN_LICENSES = {"tom": "GPL-3.0", "wikidata": "CC0-1.0", "wikipedia": "CC-BY-SA-4.0", "madb": "MADB Lab terms compatible with CC BY 4.0"}
RIGHTS = {"tom": "Tom-Bruise, Veritas83 y ScreenScraper; GPL-3.0 declarada en el repositorio, condiciones de ScreenScraper pendientes. Solo beta privada.",
          "wikidata": "Datos estructurados CC0.", "wikipedia": "Wikipedia y sus colaboradores, CC BY-SA 4.0; datos seleccionados y normalizados. Solo beta privada.",
          "madb": "Agency for Cultural Affairs, MADB Lab; condiciones compatibles con CC BY 4.0; datos seleccionados y normalizados. Solo beta privada."}
MAINTAINER = "Respuesta favorable del mantenedor; derechos de sus fuentes originales pendientes. Solo beta privada."
LABEL = " (sin contrastar)"
NOTES = {
    "exact_serial": "Registro del mismo serial, sin confirmación independiente.",
    "exact_matches_review": "Registro del mismo serial; otra fuente registra un valor distinto.",
    "publisher_ignored": "Registro del mismo serial; otra fuente registraba al editor en lugar del desarrollador.",
    "japanese_exact_date": "Fecha del registro del mismo serial; otra fuente registra una fecha distinta.",
    "gdx_only": "Registrado solo por GDX-X para este serial.",
    "wikidata_title": "Crédito del título PS2, sin confirmación por serial.",
    "wikidata_matches_candidate": "Dato del título que coincide con otro registro de esta edición.",
    "wikidata_publisher_ignored": "Crédito del título PS2; otra fuente registraba al editor en lugar del desarrollador.",
    "wikidata_single_player_mode": "El título solo registra modo de un jugador; ninguna fuente de la edición lo contradice.",
    "wikipedia_matches_candidate": "Dato de la lista de juegos que coincide con otro registro de esta edición.",
    "wikipedia_japanese_title": "Fecha japonesa de la lista de juegos, identificada por el título exacto.",
    "wikipedia_title": "Crédito del título en la lista de juegos, sin confirmación por serial.",
    "opl_cfg_agrees": "Tom-Bruise y GDX-X registran el mismo máximo para este serial.",
    "opl_cfg_only": "Registrado solo por Tom-Bruise para este serial.",
    "opl_cfg_differs": "Registro de Tom-Bruise para este serial; GDX-X registra un valor distinto.",
    "madb_product_code": "Paquete japonés con el mismo código de producto, sin otra confirmación.",
}
OPTIONS = ROOT / "config/beta-options.json"


def load_options(path=OPTIONS):
    options = rights.load(path).get("uncorroborated", {}) if path.is_file() else {}
    return options if options.get("enabled") is True else None


def checked_file(meta):
    path = (ROOT / meta["path"]).resolve()
    if not path.is_relative_to((ROOT / "private").resolve()) or not path.is_file() or rights.sha(path) != meta["sha256"]:
        raise ValueError("Selección sin contrastar ausente o modificada: " + meta["path"])
    return path


def set_value(game, field, fact):
    value = fact["value"]
    if field == "players":
        if type(value) is not int or value < 1:
            raise ValueError("Cantidad de jugadores inválida")
        game["players"]["total_max"] = value
    elif field == "release_date":
        date.fromisoformat(value)
        if fact["scope"] not in ("regional", "unspecified"):
            raise ValueError("Alcance de fecha inválido")
        game["release_date"], game["release_date_scope"] = value, fact["scope"]
    else:
        if not isinstance(value, list) or not value or not all(isinstance(v, str) and v.strip() for v in value):
            raise ValueError("Desarrollador inválido")
        game["developers"] = list(value)


def apply_evidence(games, original, policy, providers, options):
    counts = Counter()
    if not options:
        return counts
    selected = set(options["providers"])
    if not selected or not selected <= set(NAMES):
        raise ValueError("Proveedor sin contrastar no admitido")
    rules = {r["id"]: r for r in policy["rules"]}
    active = {p for p in selected if providers.get(p, {}).get("enabled") and rules[p]["status"] != "denied"
              and (rules[p].get("maintainer_response") == "positive" or rules[p]["license"] == OPEN_LICENSES.get(p))}
    # Earlier selections prevail: same-serial records come before title matches.
    for selection in options["selections"]:
        counts.update(apply_selection(games, original, rules, active, rights.load(checked_file(selection))))
    return counts


def source_url(provider, record, fact):
    if provider in URLS:
        return URLS[provider]
    if provider in LINKS:
        url, pattern = fact.get("link"), LINKS[provider]
    elif provider == "psxdc":
        url, pattern = record["page"], PAGE
    else:
        url, pattern = "https://www.wikidata.org/entity/" + str(record.get("qid")), WIKIDATA
    if not re.fullmatch(pattern, url or ""):
        raise ValueError("Enlace de procedencia inválido: " + record["serial"])
    return url


def apply_selection(games, original, rules, active, evidence):
    counts = Counter()
    if evidence["review_version"] != rights.load(ROOT / "review/index.json")["catalog_version"]:
        raise ValueError("La selección sin contrastar corresponde a otra revisión")
    for snapshot in evidence["snapshots"]:
        checked_file(snapshot)
    seen = set()
    for record in evidence["records"]:
        key = record["serial"]
        if key in seen:
            raise ValueError("Selección sin contrastar duplicada: " + key)
        seen.add(key)
        if key not in games:
            continue
        if (original[key]["name"], original[key]["region"]) != (record["name"], record["region"]):
            raise ValueError("Identidad incompatible: " + key)
        game = games[key]
        for field, fact in record["fields"].items():
            if field not in FIELDS or not set(fact["providers"]) <= set(NAMES):
                raise ValueError("Campo o proveedor fuera del alcance")
            fields = [field, "release_date_scope"] if field == "release_date" else [field]
            owners = [p for p in fact["providers"] if p in active and set(fields) <= set(rules[p]["fields"])]
            # Reviewed values always prevail over this step.
            if not owners or rights.present(game, field):
                continue
            set_value(game, field, fact)
            for provider in owners:
                game["sources"].append({"provider": NAMES[provider] + LABEL, "url": source_url(provider, record, fact), "fields": fields,
                                        "rights": NOTES[fact["decision"]] + " " + RIGHTS.get(provider, MAINTAINER)})
            counts[field] += 1
        VALIDATOR.validate(game)
    return counts
