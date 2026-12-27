"""Resolve reviewed edition conflicts using exact PSXDC pages and additional evidence."""
from datetime import date
from pathlib import Path
import re
import shutil
import unicodedata

from build import ROOT, VALIDATOR, serial
from corroborated_editions import PAGE, checked_file
import validate_rights as rights


FEATURE_LABELS = ("NUMBER OF PLAYERS", "MULTI-TAP FUNCTION COMPATIBLE", "NETWORK ADAPTOR (ETHERNET) COMPATIBLE")
FIELDS = {"developers", "players", "release_date", "release_date_scope"}
WIKI_METHODS = {"psxdc_wikidata_agreement", "psxdc_wikidata_title_credit", "psxdc_wikidata_title_date", "serial_date_qualifier", "psxdc_credit_contradiction", "wikidata_serial_crosscheck"}
PUBLISHER_URL = re.compile(r"https://(?:sony\.mediaroom\.com/[A-Za-z0-9.-]+|blog\.playstation\.com/(?:[A-Za-z0-9/-]+)?|www\.psillustrated\.com/psillustrated/news\.php/[0-9]+|ir\.take2games\.com/static-files/[a-f0-9-]+|news\.capcomusa\.com/lets/browse/[A-Za-z0-9-]+|www\.nintendoworldreport\.com/news/[0-9]+/[A-Za-z0-9-]+|www\.mortalkombatonline\.com/t/classic2/[A-Za-z0-9-]+/[A-Za-z0-9]+)(?:\?[A-Za-z0-9=&]+|#page=[0-9]+)?")
WIKI_ONLY_METHODS = {"serial_date_qualifier", "wikidata_serial_crosscheck"}
SERIAL_CATALOG_URL = re.compile(r"https://gamefaqs\.gamespot\.com/ps2/[0-9]+-[A-Za-z0-9-]+/data")
COMPANY_SUFFIXES = {"inc", "incorporated", "ltd", "limited", "corp", "corporation", "co", "company", "llc", "gmbh", "plc"}
SUPPORT_URL = re.compile(r"https://(?:ugefortegnelser\.dbc\.dk/DBFU2007-26-bog\.pdf|manuals\.plus/m/[a-f0-9]+\.pdf|game\.watch\.impress\.co\.jp/docs/20050309/ea\.htm)(?:#page=[0-9]+)?")


def bound(value):
    match = re.fullmatch(r"([1-9]\d*)(?:\s*(?:-|or|to)\s*([1-9]\d*))?\s*players?", value.strip(), re.I)
    if not match:
        return None
    maximum = int(match[2] or match[1])
    return maximum if maximum >= int(match[1]) else None


def feature_max(rows):
    if set(rows) != set(FEATURE_LABELS):
        return None
    primary = bound(rows[FEATURE_LABELS[0]])
    if primary is None:
        return None
    extra = []
    for label in FEATURE_LABELS[1:]:
        raw = rows[label]
        if raw.casefold() == "no":
            continue
        match = re.fullmatch(r"Yes\s*\(\s*(.*?)\s*\)", raw, re.I)
        value = bound(match[1]) if match else None
        if value is None:
            return None
        extra.append(value)
    return max([primary] + extra) if extra else None


def company_key(name):
    tokens = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", name).casefold())
    while len(tokens) > 1 and tokens[-1] in COMPANY_SUFFIXES:
        tokens.pop()
    return "".join(tokens)


def serial_market(key, region):
    if region == "NTSC-U" and key.startswith(("SLUS-", "SCUS-")):
        return "US"
    if region == "NTSC-J" and key.startswith(("SLPM-", "SLPS-", "SCPS-")):
        return "JP"
    if region == "PAL-A":
        return "AU"
    if region.startswith("PAL-") and region not in {"PAL-Unk", "PAL-IN", "PAL-AF", "PAL-IR"}:
        return "EU"
    return None


def approved(rule, provider, review_key):
    review = rule.get(review_key, {})
    return bool(provider.get("enabled") and rule.get("status") == "approved" and review.get("status") == "approved"
                and set(review.get("fields", [])) <= FIELDS.intersection(rule.get("fields", []))
                and review.get("selection") and review.get("notice"))


def apply_evidence(games, original, policy, providers, review_key="worldwide_review"):
    rules = {r["id"]: r for r in policy["rules"]}
    if not approved(rules.get("psxdc", {}), providers.get("psxdc", {}), review_key):
        return
    active = {p for p in ("gdx", "gamedb", "wikidata", "psxdc") if approved(rules.get(p, {}), providers.get(p, {}), review_key)}
    metadata = rules["psxdc"][review_key]["selection"]
    for provider in active:
        if rules[provider][review_key]["selection"] != metadata:
            raise ValueError("Selección de conflictos incoherente: " + provider)
    evidence = rights.load(checked_file(metadata, "private"))
    if evidence["review_version"] != rights.load(ROOT / "review/index.json")["catalog_version"]:
        raise ValueError("La selección mundial corresponde a otra revisión")
    for snapshot in evidence["snapshots"]:
        checked_file(snapshot, "private")
    seen = set()
    for record in evidence["records"]:
        key = record["serial"]
        if key in seen:
            raise ValueError("Selección mundial duplicada: " + key)
        seen.add(key)
        if key not in games:
            continue
        base, game = original[key], games[key]
        page = record["source_page"]
        if (base["name"] != record["name"] or base["region"] != record["region"]
                or not PAGE.fullmatch(page) or serial(Path(page).stem) != key):
            raise ValueError("Identidad mundial incompatible: " + key)
        for field, fact in record["fields"].items():
            if field not in {"developers", "players", "release_date"}:
                raise ValueError("Campo mundial fuera del alcance")
            fields = [field, "release_date_scope"] if field == "release_date" else [field]
            if rights.present(game, field) or not set(fields) <= set(rules["psxdc"][review_key]["fields"]):
                continue
            method = fact["method"]
            value = fact["value"]
            raw_sources = fact["candidate_sources"]
            if not set(raw_sources) <= {"gdx", "gamedb"}:
                raise ValueError("Proveedor de conflicto inválido")
            candidates = [p for p in raw_sources if p in active and set(fields) <= set(rules[p][review_key]["fields"])]
            if method == "psxdc_feature_max":
                if field != "players" or feature_max(fact["feature_rows"]) != value:
                    raise ValueError("Máximo PSX Datacenter incoherente")
                detail = "Máximo numérico explícito de los campos de jugadores y compatibilidad registrados: " + "; ".join(f"{label}: {fact['feature_rows'][label]}" for label in FEATURE_LABELS) + "."
            elif method == "psxdc_manufacturer_max":
                if field != "players" or fact["value"] != fact.get("explicit_page_max") or fact.get("support_url") != page:
                    raise ValueError("Máximo del fabricante inválido")
                detail = "Cifra explícita de juego simultáneo en la descripción del fabricante conservada en la ficha exacta, incluidos modos mediante cable iLink."
            elif method == "psxdc_manual_max":
                if field != "players" or not SUPPORT_URL.fullmatch(fact.get("support_url", "")) or fact["value"] != fact.get("explicit_page_max"):
                    raise ValueError("Máximo contrastado con manual inválido")
                detail = "Máximo explícito en la ficha de edición, corroborado por documentación original o entrevista de la edición PS2: " + fact["support_url"] + "."
            elif method == "psxdc_serial_date_crosscheck":
                support = fact.get("catalog_support", [])
                market = serial_market(key, record["region"])
                if field != "release_date" or not market or not support or any(
                        x["serial"] != key or x["market"] != market or x["value"] != value or not SERIAL_CATALOG_URL.fullmatch(x["url"]) for x in support):
                    raise ValueError("Contraste de fecha por serial inválido")
                if not candidates:
                    continue
                detail = "Fecha de la ficha exacta PSX Datacenter contrastada con un registro de publicación del mismo serial, mercado y día: " + ", ".join(sorted({x["url"] for x in support})) + "."
            elif method == "psxdc_player_catalog":
                support = fact.get("catalog_support", {})
                if field != "players" or support.get("serial") != key or support.get("market") != serial_market(key, record["region"]) or not support.get("market") or not SERIAL_CATALOG_URL.fullmatch(support.get("url", "")) or support.get("online") != "No Online Multiplayer" or bound(support.get("local", "")) != value:
                    raise ValueError("Contraste de jugadores por serial inválido")
                if not candidates:
                    continue
                detail = "Máximo registrado en la ficha de edición contrastado con la ficha PS2 del mismo serial, sin modo multijugador en red: " + support["url"] + "."
            elif method == "psxdc_company_equivalence":
                historical = fact.get("historical", [])
                if field != "developers" or not isinstance(value, list) or not historical or len(value) != len(historical) or historical != base.get("developers") or not str(fact.get("support_url", "")).startswith("https://") or sorted(map(company_key, value)) != sorted(map(company_key, historical)):
                    raise ValueError("Equivalencia de razón social inválida")
                if not candidates:
                    continue
                detail = "Crédito explícito de la ficha exacta; la discrepancia se limita a la razón social y su puntuación. Nombre contrastado en " + fact["support_url"] + "."
            elif method == "psxdc_developer_crosscheck":
                support = fact.get("catalog_support", {})
                if field != "developers" or support.get("serial") != key or support.get("market") != serial_market(key, record["region"]) or not support.get("market") or not SERIAL_CATALOG_URL.fullmatch(support.get("url", "")) or len(value) != 1 or company_key(value[0]) != company_key(support.get("developer", "")):
                    raise ValueError("Contraste de estudio por serial inválido")
                if not candidates:
                    continue
                detail = "Crédito de desarrollo del serial contrastado con el campo PS2 de desarrollo del catálogo de ediciones: " + support["url"] + "."
            elif method == "publisher_corroboration":
                if field not in {"developers", "release_date"} or not fact.get("publisher_support") or not candidates:
                    continue
                detail = ("Crédito de desarrollo de la ficha exacta contrastado con el comunicado oficial de lanzamiento." if field == "developers" else "Fecha regional del registro exacto contrastada con el comunicado de lanzamiento del editor.")
            elif method in WIKI_METHODS:
                if "wikidata" not in active or not set(fields) <= set(rules["wikidata"][review_key]["fields"]):
                    continue
                if method not in WIKI_ONLY_METHODS | {"psxdc_credit_contradiction"} and not candidates:
                    continue
                if method in {"psxdc_wikidata_title_credit", "psxdc_wikidata_title_date"} and set(candidates) != {"gdx", "gamedb"}:
                    continue
                qid = record["qid"] or ""
                if not re.fullmatch(r"Q[1-9][0-9]*", qid) or not fact["statements"] or not all(
                        re.fullmatch(r"https?://www\.wikidata\.org/entity/statement/" + qid + r"-[A-Za-z0-9-]+", s["id"], re.I) for s in fact["statements"]):
                    raise ValueError("Declaración Wikidata mundial inválida")
                if method == "serial_date_qualifier":
                    if field != "release_date" or not record["exact_identifiers"]:
                        raise ValueError("Fecha Wikidata sin identificador de edición")
                    detail = "Fecha completa como calificador del identificador exacto de edición Wikidata."
                elif method == "wikidata_serial_crosscheck":
                    support = fact.get("catalog_support", [])
                    market = serial_market(key, record["region"])
                    if field != "release_date" or not market or not support or any(x["serial"] != key or x["market"] != market or x["value"] != value or not SERIAL_CATALOG_URL.fullmatch(x["url"]) for x in support):
                        raise ValueError("Fecha Wikidata regional sin contraste exacto")
                    detail = "Fecha de declaración Wikidata PS2 con precisión de día y mercado explícito, contrastada en el registro de publicación por serial: " + ", ".join(sorted({x["url"] for x in support})) + ". La ficha PSX Datacenter identifica la edición y mantiene su candidato discrepante en la revisión privada."
                elif method == "psxdc_credit_contradiction":
                    if field != "developers" or not SUPPORT_URL.fullmatch(fact.get("support_url", "")):
                        raise ValueError("Crédito bibliográfico inválido")
                    detail = "Crédito de desarrollo de título PS2 de Wikidata, confirmado en el texto de la ficha exacta y en el registro bibliográfico del disco PS2: " + fact["support_url"] + ". La cabecera de la ficha presenta un candidato discrepante."
                    if fact.get("identity_support"):
                        if not fact["identity_support"].startswith("https://"):
                            raise ValueError("Prueba de alias inválida")
                        detail += " Denominación localizada contrastada en " + fact["identity_support"] + "."
                elif method == "psxdc_wikidata_title_credit":
                    detail = "Crédito Wikidata de desarrollo a nivel de título; ficha PS2 del serial y ambos candidatos contrastan el rol de la edición."
                elif method == "psxdc_wikidata_title_date":
                    detail = "Fecha completa única de título con plataforma PS2 exclusiva en Wikidata; la ficha exacta PSX Datacenter acredita su alcance regional."
                else:
                    detail = "Declaración Wikidata explícita para PS2 o única plataforma registrada PS2, coincidente con el dato de la ficha de edición."
                if field == "release_date":
                    regions = sorted({r for s in fact["statements"] for r in s["regions"]})
                    if regions:
                        detail += " Mercado del calificador Wikidata: " + ", ".join(regions) + "."
            else:
                raise ValueError("Método de conflicto no admitido")
            official = fact.get("publisher_support")
            if official:
                if (official["serial"] != key or official["field"] != field or official["value"] != value or base["region"] != "NTSC-U"
                        or not PUBLISHER_URL.fullmatch(official["url"])):
                    raise ValueError("Evidencia de editor incompatible")
                detail += (f" Confirmación de publicación del editor o desarrollador para Norteamérica: {official['url']}." if review_key != "worldwide_review" else f" Confirmación del comunicado oficial de Sony Computer Entertainment para Norteamérica: {official['url']}.")
            if field == "release_date":
                parsed = date.fromisoformat(value)
                if fact["scope"] != "regional" or not 1999 <= parsed.year <= 2015:
                    raise ValueError("Fecha mundial inválida")
                game["release_date_scope"] = "regional"
                game[field] = value
            elif field == "players":
                if fact["scope"] != "edition" or type(value) is not int or value < 1:
                    raise ValueError("Máximo mundial inválido")
                game["players"]["total_max"] = value
            else:
                if fact["scope"] != "edition" or not isinstance(value, list) or not value or not all(isinstance(v, str) and v.strip() for v in value):
                    raise ValueError("Crédito mundial inválido")
                game[field] = value
            confidence = "alta" if official or method in {"serial_date_qualifier", "psxdc_manual_max", "psxdc_manufacturer_max"} else "media"
            note = (f"Edición {key}, región {record['region']}, título y serial contrastados. {detail} "
                    f"Alcance: {fact['scope']}; confianza: {confidence}. Revisión {evidence['checked_on']}. "
                    "Conflicto histórico registrado; metadatos seleccionados y normalizados por OPC2 API.")
            if method not in WIKI_ONLY_METHODS:
                game["sources"].append({"provider": "PlayStation Datacenter", "url": page, "fields": fields,
                                        "rights": "Metadatos factuales con reconocimiento de origen; https://psxdatacenter.com/main.html. " + note})
                for provider in candidates:
                    name = "GameDB-PS2" if provider == "gamedb" else "GDX OPL Games Infos"
                    game["sources"].append({"provider": name, "url": rules[provider]["url"], "fields": fields,
                                            "rights": rules[provider]["license"] + f". Ficha exacta: {page}. " + note})
            if method in WIKI_METHODS:
                statement_links = ", ".join(s["id"].replace("http://", "https://", 1) for s in fact["statements"])
                game["sources"].append({"provider": "Wikidata (CC0)", "url": "https://www.wikidata.org/entity/" + record["qid"],
                                        "fields": fields, "rights": f"Datos estructurados CC0. Declaraciones: {statement_links}. Ficha de contraste: {page}. " + note})
        VALIDATOR.validate(game)
        rights.validate_game(game, policy, set())


def copy_notice(stage, policy, providers):
    if providers.get("psxdc", {}).get("enabled"):
        rule = next((r for r in policy["rules"] if r["id"] == "psxdc"), {})
        review = rule.get("worldwide_review", {})
        if review.get("status") == "approved":
            notice = checked_file(review["notice"], "licenses")
            shutil.copy2(notice, stage / "licenses/Worldwide-conflicts-notice.txt")
        followup = rule.get("followup_review", {})
        if followup.get("status") == "approved":
            shutil.copy2(checked_file(followup["notice"], "licenses"), stage / "licenses/Followup-conflicts-notice.txt")
        serial_review = rule.get("serial_review", {})
        if serial_review.get("status") == "approved":
            shutil.copy2(checked_file(serial_review["notice"], "licenses"), stage / "licenses/Serial-conflicts-notice.txt")
