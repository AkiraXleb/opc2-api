"""Build a strictly local preview of maintainer-supported sources.

The public production policy is not changed. PCSX2's response does not
resolve all upstream rights; this preview is not a publication approval.
"""
import json, shutil, tempfile
from pathlib import Path
from build import ROOT, write
from build_v2 import build as build_v2
import validate_rights as rights
from build_beta import preview_policy
from site_pages import configure_client, write_pages
from wikidata_editions import apply_evidence, load_evidence
import madb_editions
import corroborated_editions
import rcgs_editions
import worldwide_conflicts

def build_preview(out=None):
    source = ROOT / "review"
    out = Path(out) if out is not None else ROOT / "private" / "confirmed-review"
    policy_path = ROOT / "config/source-policy.json"
    policy = rights.policy(policy_path)
    # Scope this exception to the local preview, never to production.
    local_policy, providers = preview_policy(policy, rights.load(ROOT/"config/beta-sources.json"))
    pcsx2 = next(r for r in local_policy["rules"] if r["id"] == "pcsx2")
    games = rights.load_catalog(source)
    filtered = rights.filtered_candidate(games, local_policy)
    apply_evidence(filtered,games,local_policy,load_evidence())
    madb_editions.apply_evidence(filtered,games,local_policy)
    corroborated_editions.apply_evidence(filtered,games,local_policy,providers)
    rcgs_editions.apply_evidence(filtered,games,local_policy,providers)
    worldwide_conflicts.apply_evidence(filtered,games,local_policy,providers)
    rcgs_editions.apply_evidence(filtered,games,local_policy,providers, review_key="followup_review")
    worldwide_conflicts.apply_evidence(filtered,games,local_policy,providers, review_key="followup_review")
    worldwide_conflicts.apply_evidence(filtered,games,local_policy,providers, review_key="serial_review")
    for g in filtered.values():
        for s in g["sources"]:
            if s["url"] == pcsx2["url"]:
                s["rights"] = "PCSX2: respuesta favorable para serial, nombre y región; conservar GPL y créditos. Derechos de fuentes anteriores pendientes; solo revisión privada."
        rights.validate_game(g, local_policy, set())
    counts = {f: sum(rights.present(g, f) for g in filtered.values()) for f in rights.FIELDS}
    if any(counts[f] for f in rights.FIELDS if f.startswith("media.") or f == "rating"):
        raise ValueError("Pending media or ratings leaked into preview")
    if out.exists() and not (out / ".opc2-generated").is_file():
        raise ValueError("Destino no generado por OPC2")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "site"
        stage.mkdir()
        groups = {}
        for k, g in filtered.items():
            groups.setdefault(k.split("-")[0], {})[k] = g
        manifest = {}
        for prefix, group in sorted(groups.items()):
            path = f"games/{prefix}.json"
            manifest[prefix] = {"path":path,"count":len(group),"sha256":write(stage/path,group)}
        import hashlib
        version=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:16]
        write(stage/"index.json",{"schema_version":"1.0","mode":"review","count":len(filtered),"groups":manifest,"catalog_version":version})
        write(stage/"version.json",{"schema_version":"1.0","catalog_version":version})
        # No art paths, external grouping evidence, or edition types.
        v2=build_v2(stage,stage/"v2",{},[],{})
        shutil.copytree(ROOT/"templates",stage,dirs_exist_ok=True)
        configure_client(stage,"review")
        shutil.copytree(ROOT/"assets",stage/"assets")
        (stage/"v2"/"repository-config.js").write_text("window.OPC2_REPOSITORY = null;\n",encoding="utf-8")
        for name in ("explorer.html","v2/explorer.html"):
            p=stage/name
            html=p.read_text(encoding="utf-8")
            banner='<aside style="background:#68451c;color:#fff;padding:12px;text-align:center;font:600 14px system-ui">Revisión privada · Fuentes revisadas · No publicar: derechos anteriores pendientes.</aside>'
            import re
            html=re.sub(r'(<body\b[^>]*>)',lambda m:m.group(1)+banner,html,count=1,flags=re.I)
            p.write_text(html,encoding="utf-8")
        shutil.copy2(ROOT/"LICENSE",stage/"LICENSE")
        shutil.copy2(ROOT/"NOTICE",stage/"NOTICE")
        (stage/"licenses").mkdir()
        for n in ("PCSX2-notice.txt","GPL-3.0.txt","PCSX2-data-credits.txt"):
            shutil.copy2(ROOT/"licenses"/n,stage/"licenses"/n)
        madb_editions.copy_notice(stage,policy,providers)
        corroborated_editions.copy_notice(stage,policy,providers)
        rcgs_editions.copy_notice(stage,policy,providers)
        worldwide_conflicts.copy_notice(stage,policy,providers)
        report={"mode":"private_maintainer_response_preview","public_release_approved":False,
                "source_policy_sha256":rights.sha(policy_path),"edition_count":len(filtered),
                "group_count":len(groups),"title_count":v2["title_count"],"fields":counts,
                "sources": {"PCSX2":"positive maintainer response; upstream rights unresolved","Wikidata":"CC0 structured data",
                            "PlayStation Datacenter":"no objection; no directly attributed values in existing catalog"},
                "catalog_version":version}
        if providers.get("madb",{}).get("enabled"):
            report["sources"]["MADB"]="CC BY 4.0 compatible; locally reviewed package facts"
        for provider in corroborated_editions.PROVIDERS:
            if providers.get(provider,{}).get("enabled"):
                name = "PlayStation Datacenter" if provider == "psxdc" else provider
                report["sources"][name]="Locally reviewed factual metadata with exact PlayStation Datacenter package evidence"
        if providers.get("rcgs",{}).get("enabled"):
            report["sources"]["RCGS"]="CC0 metadata; exact physical PS2 package evidence"
        write(stage/"coverage.json",report)
        for key in ("xlenore","luden","libretro-art"):providers[key]["enabled"]=False
        write_pages(stage,"review",None,providers=providers)
        (stage/".opc2-generated").touch()
        if out.exists(): shutil.rmtree(out)
        shutil.move(str(stage),str(out))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return report

if __name__ == "__main__":
    build_preview()
