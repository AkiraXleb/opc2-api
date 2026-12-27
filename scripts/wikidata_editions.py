"""Apply reviewed CC0 edition facts to private previews without altering the base review."""
import re
import unicodedata
from datetime import date
from urllib.parse import urlsplit

from build import ROOT, VALIDATOR, serial
import validate_rights as rights


EVIDENCE_FILE = ROOT / "imports/wikidata-editions.json"
ALLOWED_FIELDS = {"developers", "players", "release_date"}
IDENTIFIER_PROPERTIES = {"P2606", "P7707", "P9636", "P13351", "P528"}


def identifier_serial(property_id, value):
    if property_id not in IDENTIFIER_PROPERTIES or not isinstance(value, str):
        raise ValueError("Propiedad de identificador Wikidata inválida")
    if property_id == "P7707":
        parsed = urlsplit(value)
        if (parsed.scheme not in {"http", "https"} or parsed.netloc not in {"psxdatacenter.com", "www.psxdatacenter.com"}
                or parsed.query or parsed.fragment or not re.fullmatch(r"/psx2/games2/[A-Za-z0-9]{3,4}-[A-Za-z0-9-]{4,12}\.html", parsed.path)):
            raise ValueError("Identificador PS2 de DataCenter inválido")
        value = parsed.path.rsplit("/", 1)[-1].removesuffix(".html")
    if property_id == "P9636" and not re.fullmatch(r"(?:SLPM|SLPS|SCPS)[-_ ]?\d{5}", value, re.IGNORECASE):
        raise ValueError("Identificador de la base japonesa inválido")
    return serial(value)


def verified_snapshot(root, path, expected_hash):
    snapshot = (root / path).resolve()
    if not snapshot.is_relative_to((root / "private").resolve()) or rights.sha(snapshot) != expected_hash:
        raise ValueError("Snapshot Wikidata inválido: " + path)
    return rights.load(snapshot)


def binding(row, name):
    return row.get(name, {}).get("value", "")


def madb_package_serial(product):
    normalized = unicodedata.normalize("NFKC", product).strip().upper()
    normalized = re.sub(r"\s+", "-", normalized)
    return serial(normalized)


def madb_package_links(identifier_rows, package_rows):
    """Join an actual Japanese physical PS2 package to the Wikidata identifier."""
    by_id = {}
    for row in identifier_rows:
        identifier = binding(row, "identifier")
        entity = binding(row, "game")
        qid = entity.rsplit("/", 1)[-1]
        if (binding(row, "property") != "P7886" or not re.fullmatch(r"[MC]\d+", identifier)
                or not re.fullmatch(r"https?://www\.wikidata\.org/entity/Q[1-9]\d*", entity)
                or binding(row, "rank").endswith("DeprecatedRank")
                or binding(row, "platform").rsplit("/", 1)[-1] not in {"", "Q10680"}):
            continue
        by_id.setdefault(identifier, set()).add(qid)
    links = set()
    for row in package_rows:
        package = binding(row, "package")
        if (not re.fullmatch(r"https://mediaarts-db\.artmuseums\.go\.jp/id/M\d+", package)
                or binding(row, "platform") != "PlayStation 2" or binding(row, "genre") != "物理パッケージ"
                or not re.search(r"[都道府県]", binding(row, "location"))):
            continue
        try:
            key = madb_package_serial(binding(row, "product"))
        except ValueError:
            continue
        for relation in ("package", "variation", "work"):
            link = binding(row, relation)
            if not re.fullmatch(r"https://mediaarts-db\.artmuseums\.go\.jp/id/[MC]\d+", link):
                continue
            identifier = link.rsplit("/", 1)[-1]
            for qid in by_id.get(identifier, ()):
                links.add((key, qid, identifier, package))
    return links


def load_evidence(path=EVIDENCE_FILE, root=ROOT):
    if not path.is_file():
        return {}
    evidence = rights.load(path)
    if evidence["review_version"] != rights.load(root / "review/index.json")["catalog_version"]:
        raise ValueError("La evidencia Wikidata corresponde a otra revisión")
    snapshot = verified_snapshot(root, evidence["identifier_snapshot"], evidence["identifier_sha256"])
    if "statement_snapshot" in evidence:
        verified_snapshot(root, evidence["statement_snapshot"], evidence["statement_sha256"])
    for meta in evidence.get("additional_statement_snapshots", []):
        verified_snapshot(root, meta["path"], meta["sha256"])
    identifiers = set()
    alternative_rows = []
    for meta in evidence.get("alternative_identifier_snapshots", []):
        alternative_rows.extend(verified_snapshot(root, meta["path"], meta["sha256"])["results"]["bindings"])
    for row in snapshot["results"]["bindings"] + alternative_rows:
        prop = row.get("property", {}).get("value", "P2606")
        value = row["identifier"]["value"]
        try:
            identifiers.add((identifier_serial(prop, value), row["game"]["value"].rsplit("/", 1)[-1], prop, value))
        except ValueError:
            continue
    madb_links = set()
    if "madb_identifiers" in evidence or "madb_packages" in evidence:
        identity_meta, package_meta = evidence["madb_identifiers"], evidence["madb_packages"]
        identity_rows = verified_snapshot(root, identity_meta["path"], identity_meta["sha256"])["results"]["bindings"]
        package_rows = verified_snapshot(root, package_meta["path"], package_meta["sha256"])["results"]["bindings"]
        madb_links = madb_package_links(identity_rows, package_rows)
    for record in evidence["records"]:
        for fact in record["fields"].values():
            prop = fact.get("identifier_property", record.get("identifier_property", "P2606"))
            value = fact.get("identifier_value", record.get("identifier_value"))
            if prop == "P7886":
                supported = record["market"] == "Japan" and (record["serial"], record["qid"], value, fact.get("package_url")) in madb_links
            elif value is None and prop == "P2606":
                supported = any(i[:3] == (record["serial"], record["qid"], prop) for i in identifiers)
            else:
                supported = (record["serial"], record["qid"], prop, value) in identifiers
            if not supported:
                raise ValueError("Identificador Wikidata no respaldado: " + record["serial"])
    return evidence


def region_matches(serial_number, region, market):
    if not isinstance(region, str):
        return False
    prefix = serial_number.split("-")[0]
    if market == "Japan":
        return region == "NTSC-J" and prefix in {"SLPM", "SLPS", "SCPS"}
    if market == "North America":
        return region == "NTSC-U" and prefix in {"SLUS", "SCUS"}
    if market == "South Korea":
        return region == "NTSC-K" and prefix in {"SLKA", "SCKA"}
    if market == "Europe":
        return prefix in {"SLES", "SCES"} and region.startswith("PAL-") and region not in {"PAL-A", "PAL-Unk", "PAL-IN", "PAL-AF", "PAL-IR"}
    return False


def record_region_matches(record):
    if region_matches(record["serial"], record["region"], record["market"]):
        return True
    # Non-standard package codes have no dependable region prefix. Their exact
    # Japanese package or directly reviewed release must establish their market.
    if record["region"] != "NTSC-J" or record["market"] != "Japan":
        return False
    proof = record.get("special_region_evidence", {})
    if proof.get("serial") != record["serial"] or not isinstance(proof.get("notes"), str) or not proof["notes"].strip():
        return False
    if proof.get("method") == "madb_package":
        return all(f.get("identifier_property") == "P7886" and f.get("package_url") == proof.get("package_url")
                   for f in record["fields"].values())
    if proof.get("method") == "reviewed_ps2_package":
        return (len(proof.get("corroboration_urls", [])) >= 2
                and all(urlsplit(url).scheme == "https" for url in proof["corroboration_urls"])
                and all(f.get("identifier_property") == "P7707" for f in record["fields"].values()))
    return False


def apply_evidence(games, original, policy, evidence):
    if not evidence:
        return
    rule = next((r for r in policy["rules"] if r["id"] == "wikidata"), None)
    if not rule or rule["status"] != "approved":
        return
    seen = set()
    for record in evidence["records"]:
        key = record["serial"]
        if key in seen:
            raise ValueError("Evidencia Wikidata duplicada: " + key)
        seen.add(key)
        if key not in original or key not in games:
            continue
        base = original[key]
        if (base["name"] != record["name"] or base["region"] != record["region"]
                or not re.fullmatch(r"Q[1-9][0-9]*", record["qid"])
                or record["platform"] != "PlayStation 2"
                or not record_region_matches(record)):
            raise ValueError("Identidad Wikidata incompatible: " + key)
        if not set(record["fields"]) <= ALLOWED_FIELDS:
            raise ValueError("Campo Wikidata fuera del alcance")
        game = games[key]
        for field, fact in record["fields"].items():
            if fact.get("status") == "withheld":
                if not isinstance(fact.get("review_note"), str) or not fact["review_note"].strip():
                    raise ValueError("Candidato Wikidata suspendido sin motivo")
                continue
            fields = [field]
            if field == "release_date":
                fields.append("release_date_scope")
            if not set(fields) <= set(rule["fields"]) or rights.present(game, field):
                continue
            value = fact["value"]
            if not all(isinstance(fact.get(k), str) and fact[k].strip() for k in ("evidence", "scope", "confidence")):
                raise ValueError("Falta procedencia Wikidata")
            if field == "release_date":
                date.fromisoformat(value)
                if fact["scope"] not in ("regional", "unspecified"):
                    raise ValueError("Alcance de fecha inválido")
                game["release_date_scope"] = fact["scope"]
                game[field] = value
            elif field == "players":
                if type(value) is not int or value < 1:
                    raise ValueError("Cantidad de jugadores inválida")
                game["players"]["total_max"] = value
            else:
                if not isinstance(value, list) or not value or not all(isinstance(v, str) and v.strip() for v in value):
                    raise ValueError("Desarrollador Wikidata inválido")
                game[field] = value
            provenance = (
                f"Datos estructurados CC0; {fact.get('identifier_property', record.get('identifier_property', 'P2606'))} "
                f"{key}, plataforma PS2 y mercado {record['market']} corroborados. "
                f"{fact['evidence']} Alcance: {fact['scope']}; confianza: {fact['confidence']}. "
                f"Consulta {evidence['checked_on']}."
            )
            game["sources"].append({"provider": "Wikidata (CC0)", "url": "https://www.wikidata.org/entity/" + record["qid"],
                                    "fields": fields, "rights": provenance})
        VALIDATOR.validate(game)
        rights.validate_game(game, policy, set())
