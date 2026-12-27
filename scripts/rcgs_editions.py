"""Apply reviewed CC0 facts from exact physical PS2 packages in RCGS Collection."""
from datetime import date
import re
import shutil

from build import VALIDATOR, ROOT
from corroborated_editions import checked_file
from wikidata_editions import madb_package_serial
import validate_rights as rights


TERMS = "https://collection.rcgs.jp/page/about"
PACKAGE = re.compile(r"https://collection\.rcgs\.jp/resource/PACKAGE[0-9]+")
FIELDS = {"developers", "players", "release_date", "release_date_scope"}
PREDICATES = {"release_date": "dcterms:issued y rcgs:Publication/dcterms:date",
              "players": "schema:numberOfPlayers",
              "developers": "rcgs:responsibilityStatement (rol explícito de desarrollo)"}


def configure_preview(policy, providers):
    settings = providers.get("rcgs")
    if not settings:
        return
    rule = next((r for r in policy["rules"] if r["id"] == "rcgs"), {})
    # MADB's locally selected facts explicitly depend on RCGS metadata.
    if rule.get("status") == "denied" and providers.get("madb", {}).get("enabled"):
        providers["madb"]["enabled"] = False
        providers["madb"]["status"] = "upstream_denied"
        next(r for r in policy["rules"] if r["id"] == "madb")["status"] = "pending"
    approval = rule.get("local_review", {})
    fields = set(approval.get("fields", []))
    settings["enabled"] = bool(settings.get("enabled") and rule.get("status") != "denied"
                               and rule.get("license") == "CC0-1.0" and rule.get("evidence") == TERMS
                               and settings["url"] == TERMS and approval.get("status") == "approved"
                               and fields and fields <= FIELDS.intersection(rule.get("fields", []))
                               and all(approval.get(k) for k in ("selection", "notice", "reviewed_by", "permission_notes")))
    if settings["enabled"]:
        checked_file(approval["notice"], "licenses")
    elif settings.get("status") != "denied":
        settings["status"] = "permission_pending"


def apply_evidence(games, original, policy, providers, review_key="local_review"):
    if not providers.get("rcgs", {}).get("enabled"):
        return
    rule = next(r for r in policy["rules"] if r["id"] == "rcgs")
    if rule["status"] == "denied":
        return
    approval = rule.get(review_key, {})
    if approval.get("status") != "approved":
        return
    if not set(approval.get("fields", [])) <= FIELDS.intersection(rule["fields"]):
        raise ValueError("Ámbito de revisión RCGS inválido")
    checked_file(approval["notice"], "licenses")
    evidence = rights.load(checked_file(approval["selection"], "private"))
    if evidence["review_version"] != rights.load(ROOT / "review/index.json")["catalog_version"]:
        raise ValueError("La selección RCGS corresponde a otra revisión")
    for snapshot in evidence["snapshots"]:
        checked_file(snapshot, "private")
    # Activate only in the effective private policy, after the historical filter.
    rule["status"] = "approved"
    rule["fields"] = approval["fields"]
    seen = set()
    for record in evidence["records"]:
        key = record["serial"]
        if key in seen:
            raise ValueError("Selección RCGS duplicada: " + key)
        seen.add(key)
        if key not in games:
            continue
        base, game = original[key], games[key]
        japanese_place = bool(record["places"] and all(re.search(r"[都道府県]", place) for place in record["places"]))
        explicit_format = (review_key == "followup_review" and record.get("market_basis") == "explicit_ntsc_j_format"
                           and record.get("format") == ["NTSC J"] and key.startswith(("SLPM-", "SLPS-", "SCPS-"))
                           and record["places"] == ["[Place of publication not identified]"])
        if (base["name"] != record["name"] or base["region"] != "NTSC-J" or record["region"] != base["region"]
                or not PACKAGE.fullmatch(record["package"]) or not record["model"]
                or not all(madb_package_serial(number) == key for number in record["model"])
                or not (japanese_place or explicit_format)):
            raise ValueError("Identidad o mercado RCGS incompatible: " + key)
        for field, fact in record["fields"].items():
            if field not in PREDICATES or fact["predicate"] != PREDICATES[field]:
                raise ValueError("Campo RCGS fuera del alcance aprobado")
            fields = [field, "release_date_scope"] if field == "release_date" else [field]
            if not set(fields) <= set(rule["fields"]) or rights.present(game, field):
                continue
            value = fact["value"]
            if field == "release_date":
                parsed = date.fromisoformat(value)
                if fact["scope"] != "regional" or not 2000 <= parsed.year <= 2013:
                    raise ValueError("Fecha RCGS sin alcance válido")
                game["release_date_scope"] = "regional"
                game[field] = value
            elif field == "players":
                if type(value) is not int or value < 1 or fact["scope"] != "edition":
                    raise ValueError("Máximo RCGS inválido")
                game["players"]["total_max"] = value
            else:
                if fact["scope"] != "edition" or not isinstance(value, list) or not value or not all(isinstance(v, str) and v.strip() for v in value):
                    raise ValueError("Crédito de desarrollo RCGS inválido")
                game[field] = value
            note = (f"RCGS Collection, Ritsumeikan Center for Game Studies (CC0-1.0): {TERMS}. "
                    f"{fact['predicate']}; paquete físico PS2, número de modelo {key}, mercado Japón y título/edición verificados. "
                    f"Alcance: {fact['scope']}; confianza: alta; consulta {evidence['checked_on']}. "
                    "Metadatos seleccionados y normalizados por OPC2 API, enlace al recurso original conservado.")
            if review_key == "followup_review":
                note += " Identidad adicional por modelo único y denominación del paquete; " + ("formato NTSC J explícito." if explicit_format else "publicación japonesa identificada.")
                if record.get("support_url"):
                    note += " Denominación de la edición contrastada en " + record["support_url"] + "."
            if fact.get("historical_conflict"):
                note += " Conflicto con candidato histórico revisado mediante evidencia directa de la edición."
            game["sources"].append({"provider": "RCGS Collection (CC0)", "url": record["package"], "fields": fields, "rights": note})
        VALIDATOR.validate(game)
        rights.validate_game(game, policy, set())


def copy_notice(stage, policy, providers):
    if providers.get("rcgs", {}).get("enabled"):
        rule = next(r for r in policy["rules"] if r["id"] == "rcgs")
        notice = checked_file(rule["local_review"]["notice"], "licenses")
        shutil.copy2(notice, stage / "licenses/RCGS-notice.txt")
        followup = rule.get("followup_review", {})
        if followup.get("status") == "approved":
            shutil.copy2(checked_file(followup["notice"], "licenses"), stage / "licenses/Followup-conflicts-notice.txt")
