"""Apply locally approved MADB physical-package facts to private previews."""
from collections import defaultdict
from datetime import date
import re
import shutil
import unicodedata

from build import ROOT, VALIDATOR
import validate_rights as rights
from wikidata_editions import binding, madb_package_serial, region_matches


FIELDS = {"release_date", "release_date_scope", "players", "developers"}
TERMS = "https://mediag.bunka.go.jp/madb_lab/user_terms/"
PACKAGE_URL = r"https://mediaarts-db\.artmuseums\.go\.jp/id/M[1-9][0-9]*"
RCGS_URL = r"https://collection\.rcgs\.jp/resource/PACKAGE[0-9]+"


def checked_file(meta, directory):
    path = (ROOT / meta["path"]).resolve()
    if not path.is_relative_to((ROOT / directory).resolve()) or not path.is_file() or rights.sha(path) != meta["sha256"]:
        raise ValueError("Evidencia MADB ausente o modificada: " + meta["path"])
    return path


def local_approval(rule, provider):
    approval = rule.get("local_review", {})
    if (rule["status"] == "denied" or approval.get("status") != "approved"
            or provider.get("url") != TERMS or rule.get("evidence") != TERMS
            or not set(rule["fields"]) <= FIELDS
            or not all(approval.get(k) for k in ("reviewed_by", "checked_on", "snapshot_date", "permission_notes", "snapshot", "players_snapshot", "notice"))):
        return False
    checked_file(approval["notice"], "licenses")
    return True


def normalized_title(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def package_candidates(rows):
    by_serial = defaultdict(list)
    by_package = defaultdict(set)
    for row in rows:
        url = binding(row, "package")
        if not re.fullmatch(PACKAGE_URL, url):
            continue
        product = binding(row, "product")
        try:
            key = madb_package_serial(product)
        except ValueError:
            key = product  # retain incompatible product identifiers as ambiguity
        by_package[url].add(key)
        by_serial[key].append(row)
    return by_serial, by_package


def player_max(value):
    # The data contains separate statements for modes; use the largest explicit
    # bound across all statements, keeping the original text in the evidence.
    text = unicodedata.normalize("NFKC", value).strip().rsplit(":", 1)[-1].strip()
    match = re.fullmatch(r"([1-9]\d*)(?:\s*[-‐–]\s*([1-9]\d*))?\s*(?:players?|人)", text, re.IGNORECASE)
    if not match:
        return None
    low, high = int(match[1]), int(match[2] or match[1])
    return high if low <= high else None


def developer_credit(value):
    """Only extract explicitly labelled development credits, never generic creator/publisher."""
    text = unicodedata.normalize("NFKC", value).strip()
    prefix = r"(?:企画[・/]?)?開発(?:元|[・/](?:発売|販売)元?)?"
    match = re.fullmatch(prefix + r"\s*[:/]?\s*(.+)", text)
    if not match:
        match = re.fullmatch(r"\[" + prefix + r"\]\s*(.+)", text)
    if not match:
        match = re.fullmatch(r"(.+?)\s*[\[「](?:企画[・/]?)?開発(?:元|[・/](?:発売|販売)元?)?[\]」]", text)
    if not match:
        match = re.fullmatch(r"(.+?)\s*\[(?:developer|development & planning)\]", text, re.IGNORECASE)
    if not match:
        match = re.fullmatch(r"(?:created and )?developed(?: and distributed in Japan exclusively)? by (.+)", text, re.IGNORECASE)
    if not match:
        return None
    name = match[1].strip()
    # Mixed role statements, unstructured company lists and source sentences
    # with extra credits require manual review.
    if (not name or re.search(r"制作|販売|発売|開発|[\[\]「」:/;]|\band\b", name, re.IGNORECASE)
            or re.search(r"\bINC\.\s+[^,]", name, re.IGNORECASE)
            or re.search(r"\.\s+[A-Z]{2,}", name)):
        return None
    if re.search(r"[、,]", name) and not re.search(r",\s*(?:Inc\.?|Ltd\.?|Co\.)", name, re.IGNORECASE):
        return None
    return name


def apply_evidence(games, original, policy):
    rule = next((r for r in policy["rules"] if r["id"] == "madb"), None)
    if not rule or rule["status"] != "approved":
        return {}
    approval = rule["local_review"]
    snapshot = checked_file(approval["snapshot"], "private")
    rows = rights.load(snapshot)["results"]["bindings"]
    by_serial, by_package = package_candidates(rows)
    players_snapshot = checked_file(approval["players_snapshot"], "private")
    player_rows, _ = package_candidates(rights.load(players_snapshot)["results"]["bindings"])
    report = {}
    for key, candidates in sorted(by_serial.items()):
        if key not in games:
            continue
        game, base = games[key], original[key]
        urls = {binding(r, "package") for r in candidates}
        dates = {binding(r, "date") for r in candidates}
        labels = {binding(r, "label") for r in candidates}
        upstream = {binding(r, "dataUrl") for r in candidates}
        creators = {binding(r, "creator") for r in candidates} - {""}
        player_candidates = player_rows.get(key, [])
        player_values = {binding(r, "players") for r in player_candidates}
        entry = {"name": base["name"], "packages": sorted(urls), "dates": sorted(dates),
                 "labels": sorted(labels), "historical_date": base.get("release_date"),
                 "existing_date": game.get("release_date"), "upstream": sorted(upstream),
                 "creators": sorted(creators), "players": sorted(player_values),
                 "historical_developers": base.get("developers"), "historical_players": base.get("players")}
        report[key] = entry
        if not region_matches(key, base["region"], "Japan"):
            entry["status"] = "market_unverified"
            continue
        if len(urls) != 1 or len(by_package[next(iter(urls))]) != 1:
            entry["status"] = "ambiguous_package"
            continue
        if not all(binding(r, "platform") == "PlayStation 2" and binding(r, "genre") == "物理パッケージ"
                   and re.search(r"[都道府県]", binding(r, "location")) for r in candidates):
            entry["status"] = "package_scope_unverified"
            continue
        if not normalized_title(base["name"]) or normalized_title(base["name"]) not in {normalized_title(label) for label in labels}:
            entry["status"] = "title_requires_review"
            continue
        if len(upstream) != 1 or not re.fullmatch(RCGS_URL, next(iter(upstream))):
            entry["status"] = "upstream_unverified"
            continue
        url = next(iter(urls))
        credit = (f"Fuente: Agency for Cultural Affairs, MADB Lab (https://mediag.bunka.go.jp/madb_lab/); datos seleccionados y normalizados por OPC2 API. "
                  f"Condiciones compatibles con CC BY 4.0: {TERMS}; https://creativecommons.org/licenses/by/4.0/. "
                  f"Metadatos de RCGS Collection (CC0): {next(iter(upstream))}; https://collection.rcgs.jp/page/about. "
                  f"Paquete físico PS2, número de producto {key}, título y lugar de publicación en Japón corroborados. Consulta {approval['snapshot_date']}. ")
        entry["status"] = "identity_verified"
        entry["release_date"] = apply_date(game, base, rule, dates, url, credit)
        entry["players_status"] = apply_players(game, base, rule, player_candidates, player_values, urls, upstream, url, credit)
        entry["developers"] = apply_developers(game, base, rule, creators, url, credit)
        VALIDATOR.validate(game)
        rights.validate_game(game, policy, set())
    return report


def record_source(game, fields, url, credit, detail):
    game["sources"].append({"provider": "MADB Lab (CC BY 4.0 compatible)", "url": url,
                            "fields": fields, "rights": credit + detail})


def apply_date(game, base, rule, dates, url, credit):
    if not {"release_date", "release_date_scope"} <= set(rule["fields"]):
        return "not_permitted"
    if len(dates) != 1 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", next(iter(dates))):
        return "date_missing_or_ambiguous"
    value = next(iter(dates))
    try:
        published = date.fromisoformat(value)
    except ValueError:
        return "invalid_date"
    if not 2000 <= published.year <= 2013:
        return "date_requires_period_review"
    if game.get("release_date"):
        return "already_recorded" if game["release_date"] == value else "existing_date_conflict"
    if base.get("release_date") and base["release_date"] != value:
        return "historical_date_conflict"
    game["release_date"] = value
    game["release_date_scope"] = "regional"
    record_source(game, ["release_date", "release_date_scope"], url, credit,
                  "schema:datePublished. Alcance: regional; confianza: alta.")
    return "applied"


def apply_players(game, base, rule, candidates, values, urls, upstream, url, credit):
    if "players" not in rule["fields"]:
        return "not_permitted"
    if not candidates:
        return "missing"
    if ({binding(r, "package") for r in candidates} != urls or {binding(r, "dataUrl") for r in candidates} != upstream
            or not all(binding(r, "platform") == "PlayStation 2" and binding(r, "genre") == "物理パッケージ"
                       and re.search(r"[都道府県]", binding(r, "location")) for r in candidates)):
        return "player_package_unverified"
    bounds = [player_max(value) for value in values]
    if not bounds or any(value is None for value in bounds):
        return "player_count_ambiguous"
    maximum = max(bounds)
    if rights.present(game, "players"):
        return "already_recorded" if game["players"].get("total_max") == maximum else "existing_players_conflict"
    previous = base["players"].get("total_max")
    if previous is not None and previous != maximum:
        return "historical_players_conflict"
    game["players"]["total_max"] = maximum
    record_source(game, ["players"], url, credit, "schema:numberOfPlayers: " + " / ".join(sorted(values))
                  + ". Alcance: máximo registrado del paquete, sin inferir modos; confianza: alta.")
    return "applied"


def apply_developers(game, base, rule, creators, url, credit):
    if "developers" not in rule["fields"]:
        return "not_permitted"
    explicit = {value: developer_credit(value) for value in creators
                if re.search(r"開発|develop", value, re.IGNORECASE)}
    if not explicit:
        return "developer_role_missing"
    if None in explicit.values() or len({normalized_title(value) for value in explicit.values()}) != 1:
        return "developer_credit_requires_review"
    value = sorted(explicit.values())[0]
    if game["developers"]:
        return "already_recorded" if {normalized_title(x) for x in game["developers"]} == {normalized_title(value)} else "existing_developer_conflict"
    if base["developers"] and {normalized_title(x) for x in base["developers"]} != {normalized_title(value)}:
        return "historical_developer_conflict"
    game["developers"] = [value]
    record_source(game, ["developers"], url, credit, "schema:creator con rol explícito de desarrollo: "
                  + " / ".join(sorted(explicit)) + ". Alcance: crédito de desarrollo del paquete PS2; confianza: alta.")
    return "applied"


def copy_notice(stage, policy, providers):
    if providers.get("madb", {}).get("enabled"):
        rule = next(r for r in policy["rules"] if r["id"] == "madb")
        notice = checked_file(rule["local_review"]["notice"], "licenses")
        shutil.copy2(notice, stage / "licenses/MADB-notice.txt")
