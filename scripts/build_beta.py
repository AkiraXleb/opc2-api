"""Local build of a separate beta candidate, not production approval."""
import copy, hashlib, json, re, shutil, tempfile
from pathlib import Path
from urllib.parse import urlsplit
from build import ROOT, write, VALIDATOR
from build_v2 import build as build_v2
import validate_rights as rights
from site_pages import configure_client, write_pages
from prepare_site import project_config
from wikidata_editions import apply_evidence, load_evidence
import madb_editions
import corroborated_editions
import rcgs_editions
import worldwide_conflicts
import uncorroborated_editions
import public_beta

def provider_url(url, provider, serial, field):
    if not isinstance(url,str):return False
    p=urlsplit(url)
    if p.scheme!="https" or p.netloc!="raw.githubusercontent.com" or p.query or p.fragment:return False
    if provider=="xlenore":
        suffix={"cover_2d":f"default/{serial}.jpg","cover_3d":f"3d/{serial}.png"}.get(field)
        return suffix is not None and p.path=="/xlenore/ps2-covers/main/covers/"+suffix
    if provider=="luden":
        return p.path.startswith("/Luden02/psx-ps2-opl-art-database/main/PS2/")
    if provider=="libretro-art":
        return p.path.startswith("/libretro-thumbnails/Sony_-_PlayStation_2/")
    return False

def preview_policy(policy, cfg):
    p=copy.deepcopy(policy)
    effective=copy.deepcopy(cfg)
    rules={r["id"]:r for r in p["rules"]}
    for provider,settings in effective.items():
        rule=rules.get(provider)
        settings["enabled"]=bool(settings["enabled"] is True and rule and rule["status"]!="denied")
        if rule and rule.get("url") and rule["url"]!=settings["url"]:
            settings["enabled"]=False
        if rule and rule["status"]=="denied":settings["status"]="denied"
    for r in p["rules"]:
        provider=r["id"]
        if r["status"]=="denied":continue
        if provider not in ("pcsx2","wikidata","madb") or not effective.get(provider,{}).get("enabled"):
            r["status"]="pending"
        elif provider=="pcsx2" and r["status"]=="pending":
            if r.get("maintainer_response")=="positive":r["status"]="approved"
            else:effective[provider]["enabled"]=False
        elif provider=="wikidata" and r["status"]!="approved":
            effective[provider]["enabled"]=False
            effective[provider]["status"]=r["status"]
        elif provider=="madb":
            if madb_editions.local_approval(r, effective[provider]):
                r["status"]="approved"
            else:
                effective[provider]["enabled"]=False
                effective[provider]["status"]="permission_pending"
    corroborated_editions.configure_preview(p,effective)
    rcgs_editions.configure_preview(p,effective)
    return p,effective

def make_beta(original, policy, cfg, wikidata_evidence=None, uncorroborated=None, counts=None):
    # Preview exceptions cannot override a withdrawal or expand production rights.
    p,cfg=preview_policy(policy,cfg)
    games=rights.filtered_candidate(original,p)
    apply_evidence(games,original,p,wikidata_evidence)
    madb_editions.apply_evidence(games,original,p)
    corroborated_editions.apply_evidence(games,original,p,cfg)
    rcgs_editions.apply_evidence(games,original,p,cfg)
    worldwide_conflicts.apply_evidence(games,original,p,cfg)
    rcgs_editions.apply_evidence(games,original,p,cfg, review_key="followup_review")
    worldwide_conflicts.apply_evidence(games,original,p,cfg, review_key="followup_review")
    worldwide_conflicts.apply_evidence(games,original,p,cfg, review_key="serial_review")
    added=uncorroborated_editions.apply_evidence(games,original,p,cfg,uncorroborated)
    if counts is not None:counts.update(added)
    refs={}
    for k,g in games.items():
        for s in g["sources"]:
            if s["url"]==cfg["pcsx2"]["url"]:
                s["rights"]="Respuesta favorable de PCSX2 para nombre, serial y región; GPL y créditos originales; permisos anteriores pendientes."
        for field,value in original[k]["media"].items():
            for u in value if isinstance(value,list) else [value]:
                for provider in ("xlenore","luden","libretro-art"):
                    if not cfg[provider]["enabled"] or not provider_url(u,provider,k,field):continue
                    if not any(s["url"]==cfg[provider]["url"] and rights.relevant(s,"media."+field) for s in original[k]["sources"]):continue
                    if provider=="xlenore":
                        g["media"][field]=u
                        existing=next((s for s in g["sources"] if s["url"]==cfg[provider]["url"]),None)
                        if existing and "media."+field not in existing["fields"]:existing["fields"].append("media."+field)
                        elif existing:continue
                        else:g["sources"].append({"provider":"xlenore PS2 Covers","url":cfg[provider]["url"],"fields":["media."+field],"rights":"Enlace externo de descarga documentado en README; permiso específico pendiente. No se redistribuye el archivo."})
                    else:
                        # External site navigation only: point to the corresponding
                        # GitHub file page, not an embedded or auto-downloaded image.
                        parts=urlsplit(u).path.split("/")
                        if len(parts)<5:continue
                        page="https://github.com/"+"/".join(parts[1:3])+"/blob/"+"/".join(parts[3:])
                        refs.setdefault(k,[]).append({"provider":provider,"field":field,"url":page,"status":"permission_pending"})
        VALIDATOR.validate(g)
    return games,refs

def build_beta(out=None, public=False):
    cfg=rights.load(ROOT/"config/beta-sources.json")
    profile=public_beta.load_profile() if public else None
    if public:cfg=public_beta.select_sources(cfg,profile)
    original=rights.load_catalog(ROOT/"review")
    policy=rights.policy(ROOT/"config/source-policy.json")
    options=uncorroborated_editions.load_options();added={}
    games,refs=make_beta(original,policy,cfg,load_evidence(),options,added)
    _,cfg=preview_policy(policy,cfg)
    # These sources only take part in the uncorroborated step.
    for provider in {"wikipedia","tom"}-set((options or {}).get("providers",[])):cfg.pop(provider,None)
    if options:
        for provider in options["providers"]:
            if cfg[provider]["enabled"] and provider not in uncorroborated_editions.OPEN_LICENSES:cfg[provider]["status"]="includes_uncorroborated_facts_local"
    if public:games,cfg=public_beta.prepare(games,cfg,profile)
    out=Path(out) if out is not None else (ROOT/"public-beta" if public else ROOT/"private"/"beta-site")
    if out.exists() and not (out/".opc2-generated").is_file():raise ValueError("Destino no generado")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/"site";stage.mkdir()
        groups={}
        for k,g in games.items():groups.setdefault(k.split("-")[0],{})[k]=g
        manifest={}
        for k,group in sorted(groups.items()):
            path=f"games/{k}.json";manifest[k]={"path":path,"count":len(group),"sha256":write(stage/path,group)}
        version=hashlib.sha256(json.dumps({"groups":manifest,"providers":cfg,"refs":refs},sort_keys=True).encode()).hexdigest()[:16]
        write(stage/"index.json",{"schema_version":"1.0","mode":"beta","count":len(games),"groups":manifest,"catalog_version":version})
        write(stage/"version.json",{"schema_version":"1.0","catalog_version":version})
        refgroups={}
        for k,v in refs.items():refgroups.setdefault(k.split("-")[0],{})[k]=v
        navigation={}
        for k,v in sorted(refgroups.items()):
            h=write(stage/"references"/(k+".json"),v)
            navigation[k]={"sha256":h,"count":len(v)}
        build_v2(stage,stage/"v2",{},[],{},navigation=navigation)
        shutil.copytree(ROOT/"templates",stage,dirs_exist_ok=True)
        shutil.copytree(ROOT/"assets",stage/"assets")
        for name in ("LICENSE","NOTICE"):shutil.copy2(ROOT/name,stage/name)
        (stage/"licenses").mkdir()
        for n in ("PCSX2-notice.txt","GPL-3.0.txt","PCSX2-data-credits.txt"):shutil.copy2(ROOT/"licenses"/n,stage/"licenses"/n)
        madb_editions.copy_notice(stage,policy,cfg)
        corroborated_editions.copy_notice(stage,policy,cfg)
        rcgs_editions.copy_notice(stage,policy,cfg)
        worldwide_conflicts.copy_notice(stage,policy,cfg)
        if cfg.get("wikipedia",{}).get("enabled"):shutil.copy2(ROOT/"licenses/Wikipedia-notice.txt",stage/"licenses")
        if cfg.get("tom",{}).get("enabled"):shutil.copy2(ROOT/"licenses/Tom-Bruise-notice.txt",stage/"licenses")
        write(stage/"providers.json",cfg)
        report={"editions":len(games),"groups":len(groups),"fields":{f:sum(rights.present(g,f) for g in games.values()) for f in rights.FIELDS},"editions_with_navigation_links":len(refs),"navigation_links":sum(map(len,refs.values())),"catalog_version":version,"production_approved":False}
        if options:report["uncorroborated_fields"]=added
        write(stage/"coverage.json",report)
        repository=project_config()["github_repository"]
        (stage/"v2"/"repository-config.js").write_text("window.OPC2_REPOSITORY = "+json.dumps(repository)+";\n",encoding="utf8")
        # The beta must obtain the current manifest online; no stale offline catalog fallback.
        configure_client(stage,"beta")
        e=stage/"v2/explorer.html"
        html=e.read_text(encoding="utf8")
        html=html.replace('if("serviceWorker" in navigator)navigator.serviceWorker.register("./sw.js").catch(()=>{});','')
        banner='<aside style="background:#43331c;color:#ffe7b1;padding:10px;text-align:center;font:600 14px system-ui">Beta de revisión · Permisos pendientes</aside>'
        if public:banner=banner.replace("Beta de revisión · Permisos pendientes",public_beta.BANNER)
        html=re.sub(r'(<body\b[^>]*>)',lambda m:m.group(1)+banner,html,count=1,flags=re.I)
        # Only display pending media as regular outbound links, never load automatically.
        html=html.replace('function renderDetail(){','function renderDetail(){queueMicrotask(addExternalLinks);')
        html=html.replace('</script>\n</body>', '''async function addExternalLinks(){
const g=state.selected, detail=$("detail"),m=state.manifest;if(!g)return;
try{const data=await OPC2V2.navigation(m,g.serial.split("-")[0]);if(state.selected!==g||state.manifest!==m||!data[g.serial]?.length)return;
if(detail.querySelector("[data-navigation]"))return;
const box=elem("details");box.dataset.navigation="true";box.append(elem("summary","","Recursos externos (abrir sitio original)"));for(const v of data[g.serial]){
const u=new URL(v.url);if(u.protocol!=="https:"||u.hostname!=="github.com")continue;
const a=elem("a","",v.provider+" · "+v.field);a.href=u.href;a.target="_blank";a.rel="noopener noreferrer";a.style.display="block";box.append(a);}
detail.append(box);
}catch{}}
</script>\n</body>''')
        if 'async function addExternalLinks' not in html:
            raise ValueError("No se pudo incorporar enlaces externos")
        if public:html=public_beta.summary_cards(html)
        e.write_text(html,encoding="utf8")
        # Remove legacy explorer rather than serving incorrect beta UI; redirect to v2.
        (stage/"explorer.html").write_text('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=v2/explorer.html"><a href="v2/explorer.html">Explorer</a>',encoding="utf8")
        write_pages(stage,"public-beta" if public else "beta",repository,providers=cfg)
        (stage/"_headers").write_text("/*\n  Cache-Control: no-store\n  X-Content-Type-Options: nosniff\n  Access-Control-Allow-Origin: *\n",encoding="utf8")
        (stage/"v2/sw.js").unlink(missing_ok=True)
        if public:public_beta.finish(stage,cfg,profile)
        (stage/".opc2-generated").touch()
        if out.exists():shutil.rmtree(out)
        shutil.move(str(stage),str(out))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return report
if __name__=="__main__":build_beta()
