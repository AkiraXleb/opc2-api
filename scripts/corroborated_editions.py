"""Apply only reviewed GDX/GameDB facts independently confirmed in PSX Datacenter."""
from datetime import date
from pathlib import Path
import re
import shutil

from build import ROOT, VALIDATOR, serial
import validate_rights as rights


PROVIDERS = ("gdx", "gamedb", "psxdc")
FIELDS = {"developers", "players", "release_date", "release_date_scope"}
PAGE = re.compile(r"https://psxdatacenter\.com/psx2/games2/[A-Za-z0-9-]+\.html")


def checked_file(meta, directory):
    path = (ROOT / meta["path"]).resolve()
    if not path.is_relative_to((ROOT / directory).resolve()) or not path.is_file() or rights.sha(path) != meta["sha256"]:
        raise ValueError("Evidencia de fuentes contrastadas ausente o modificada: " + meta["path"])
    return path


def configure_preview(policy, providers):
    """Keep all three rules pending during the unfiltered historical-data pass."""
    rules = {r["id"]: r for r in policy["rules"]}
    for provider in PROVIDERS:
        if provider not in providers:
            continue
        rule = rules.get(provider, {})
        approval = rule.get("local_review", {})
        settings = providers[provider]
        fields = set(approval.get("fields", []))
        settings["enabled"] = bool(settings.get("enabled") and rule.get("status") != "denied"
                                   and approval.get("status") == "approved"
                                   and approval.get("scope") == "psxdc_corroborated"
                                   and fields and fields <= FIELDS.intersection(rule.get("fields", []))
                                   and all(approval.get(k) for k in ("reviewed_by", "permission_notes", "selection", "notice"))
                                   and settings["url"] == approval.get("provider_url"))
        if settings["enabled"]:
            checked_file(approval["notice"], "licenses")
        elif settings.get("status") != "denied":
            settings["status"] = "permission_pending"
    if not providers.get("psxdc", {}).get("enabled"):
        for provider in ("gdx", "gamedb"):
            if provider in providers:
                providers[provider]["enabled"] = False
                if providers[provider].get("status") != "denied":
                    providers[provider]["status"] = "permission_pending"
    if not any(providers.get(p, {}).get("enabled") for p in ("gdx", "gamedb")):
        if "psxdc" in providers:
            providers["psxdc"]["enabled"] = False


def regions_match(local, external):
    return (external == local or (external == "PAL" and local.startswith("PAL-") and local != "PAL-Unk")
            or (external == "NTSC-U/C" and local == "NTSC-U") or (external == "KOREAN" and local == "NTSC-K"))


def apply_evidence(games, original, policy, providers):
    active = {p for p in PROVIDERS if providers.get(p, {}).get("enabled")}
    if "psxdc" not in active or not active.intersection({"gdx", "gamedb"}):
        return
    rules = {r["id"]: r for r in policy["rules"]}
    metadata = rules["psxdc"]["local_review"]["selection"]
    for provider in active:
        if rules[provider]["status"] == "denied" or rules[provider]["local_review"]["selection"] != metadata:
            raise ValueError("Aprobación de selección incoherente: " + provider)
    evidence = rights.load(checked_file(metadata, "private"))
    if evidence["review_version"] != rights.load(ROOT / "review/index.json")["catalog_version"]:
        raise ValueError("La selección contrastada corresponde a otra revisión")
    for snapshot in evidence["snapshots"]:
        checked_file(snapshot, "private")
    # This policy is already a private copy, and historical filtering has finished.
    # Approval here applies only to the explicit, hash-checked records below.
    for provider in active:
        rules[provider]["status"] = "approved"
        rules[provider]["fields"] = rules[provider]["local_review"]["fields"]
    seen = set()
    for record in evidence["records"]:
        key = record["serial"]
        if key in seen:
            raise ValueError("Selección contrastada duplicada: " + key)
        seen.add(key)
        if key not in games:
            continue
        base, game = original[key], games[key]
        page = record["page"]
        if (base["name"] != record["name"] or base["region"] != record["region"]
                or not regions_match(base["region"], record["original_region"])
                or not PAGE.fullmatch(page) or serial(Path(page).stem) != key):
            raise ValueError("Identidad contrastada incompatible: " + key)
        for field, fact in record["fields"].items():
            if field not in {"developers", "players", "release_date"}:
                raise ValueError("Campo fuera del alcance contrastado: " + field)
            fields = [field, "release_date_scope"] if field == "release_date" else [field]
            if not set(fields) <= set(rules["psxdc"]["fields"]) or rights.present(game, field):
                continue
            if not fact["providers"] or not set(fact["providers"]) <= {"gamedb", "gdx"}:
                raise ValueError("Proveedor contrastado inválido")
            sources = [p for p in fact["providers"] if p in active and set(fields) <= set(rules[p]["fields"])]
            if not sources:
                continue
            value = fact["value"]
            if field == "release_date":
                date.fromisoformat(value)
                if fact["scope"] != "regional":
                    raise ValueError("Fecha contrastada sin alcance regional")
                game[field] = value
                game["release_date_scope"] = "regional"
            elif field == "players":
                if type(value) is not int or value < 1:
                    raise ValueError("Máximo de jugadores inválido")
                game["players"]["total_max"] = value
            else:
                if not isinstance(value, list) or not value or not all(isinstance(x, str) and x.strip() for x in value):
                    raise ValueError("Crédito de desarrollo inválido")
                game[field] = value
            note = (f"Valor factual contrastado con el registro PS2 {key}, región {record['original_region']}, "
                    f"título e identificador compatibles. Registro original: {page}. "
                    f"Alcance: {fact['scope']}; confianza: media (fuentes posiblemente relacionadas). "
                    f"Revisión local {evidence['checked_on']}; datos seleccionados y normalizados por OPC2 API.")
            if fact.get("resolution") == "publisher_role":
                if field != "developers":
                    raise ValueError("Resolución editorial aplicada a un campo incorrecto")
                note += " Crédito explícito de desarrollo distinto del crédito editorial; conflicto histórico revisado."
            game["sources"].append({"provider": "PlayStation Datacenter", "url": page, "fields": fields,
                                    "rights": "Metadatos factuales con reconocimiento de origen; https://psxdatacenter.com/main.html. " + note})
            for provider in sources:
                rule = rules[provider]
                name = "GameDB-PS2" if provider == "gamedb" else "GDX OPL Games Infos"
                game["sources"].append({"provider": name, "url": rule["url"], "fields": fields,
                                        "rights": rule["license"] + ". " + note + " Derechos de otros proveedores pendientes para datos no contrastados."})
        VALIDATOR.validate(game)
        rights.validate_game(game, policy, set())


def copy_notice(stage, policy, providers):
    if providers.get("psxdc", {}).get("enabled"):
        rule = next(r for r in policy["rules"] if r["id"] == "psxdc")
        notice = checked_file(rule["local_review"]["notice"], "licenses")
        shutil.copy2(notice, stage / "licenses/PS2-corroborated-notice.txt")
