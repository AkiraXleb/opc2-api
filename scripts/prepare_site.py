"""Generate a publishable demo or explicitly authorized production catalog."""
from pathlib import Path
import argparse,copy,hashlib,json,re,shutil,tempfile
from urllib.parse import urlsplit
import yaml
from build import build,serial,write,VALIDATOR,ROOT
from build_v2 import build as build_v2

def load(p): return json.loads(p.read_text(encoding="utf-8"))
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def https(value):
    try:
        u=urlsplit(value)
        return u.scheme=="https" and bool(u.hostname) and not u.username and not u.password
    except (ValueError,TypeError): return False
def project_config():
    cfg=load(ROOT/"config/project.json")
    repo=cfg.get("github_repository")
    if repo is not None and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}",repo):
        raise ValueError("github_repository debe ser OWNER/REPO o null")
    return cfg

def validate_sources(g,allowed,media_allowed):
    VALIDATOR.validate(g)
    for src in g["sources"]:
        if src["url"] not in allowed or not src["rights"].strip():raise ValueError("Fuente no aprobada: "+src["url"])
    required=["serial","name","region"]
    for k in ("developers","release_date","release_date_scope"):
        if g.get(k):required.append(k)
    if g["players"].get("total_max") is not None or any(v is not None for v in g["players"].values()):required.append("players")
    if g["rating"].get("score") is not None:required.append("rating")
    for k,v in g["media"].items():
        if v:
            required.append("media."+k)
            for url in v if isinstance(v,list) else [v]:
                if url not in media_allowed or not https(url):raise ValueError("URL multimedia no aprobada: "+url)
    for field in required:
        if not any(any(f==field or field.startswith(f+".") for f in s["fields"]) for s in g["sources"]):
            raise ValueError("Sin procedencia aprobada para "+field)

def apply_correction(g,c):
    field=c["field"];value=c["value"]
    if field in ("name","region","developers","rating","release_date"):
        g[field]=value
        if field=="release_date":g["release_date_scope"]="unspecified"
    elif field=="players":
        g["players"]["total_max"]=value
    elif field in ("media.cover_2d","media.cover_3d","media.background","media.logo","media.screenshots"):
        g["media"][field.split(".")[1]]=value
    else:raise ValueError("Campo no admitido: "+field)
    src=c["source"].copy();src["fields"]=[field]+(["release_date_scope"] if field=="release_date" else [])
    g["sources"].append(src)
    VALIDATOR.validate(g)

def production_games(cfg):
    cat=ROOT/"data/production-games.json"; approval=ROOT/"data/production-approval.json"
    if cfg.get("public_catalog_enabled") is not True or not cat.is_file() or not approval.is_file():
        raise ValueError("PUBLICACIÓN BLOQUEADA: falta autorización explícita y catálogo aprobado.")
    a=load(approval)
    if a.get("approved") is not True or a.get("catalog_sha256")!=digest(cat):raise ValueError("PUBLICACIÓN BLOQUEADA: hash de catálogo no aprobado.")
    allow=set(a.get("approved_sources",[]));media=set(a.get("approved_media_urls",[]))
    if not allow or not all(https(u) for u in allow):raise ValueError("Fuentes aprobadas inválidas")
    games=load(cat)
    if not isinstance(games,dict) or not games:raise ValueError("Catálogo de producción vacío o inválido")
    for k,g in games.items():
        if serial(k)!=k or g["serial"]!=k:raise ValueError("Serial incorrecto")
        validate_sources(g,allow,media)
    approved=a.get("approved_corrections",{})
    files={p.name:p for p in (ROOT/"corrections/approved").glob("*.json")}
    if set(files)!=set(approved):raise ValueError("Correcciones pendientes de autorización o registro")
    for name,p in sorted(files.items()):
        if digest(p)!=approved[name]:raise ValueError("Corrección modificada desde su aprobación")
        c=load(p)
        if not c.get("reviewed_by") or not https(c.get("issue")) or not https(c.get("evidence")):
            raise ValueError("Falta revisión, issue o evidencia")
        if c["source"]["url"] not in allow:raise ValueError("Fuente de corrección no aprobada")
        g=games[c["serial"]];apply_correction(g,c);validate_sources(g,allow,media)
    return games

def write_catalog(out,games):
    groups={}
    for k,g in games.items():groups.setdefault(k.split("-")[0],{})[k]=g
    manifest={}
    for prefix,group in sorted(groups.items()):
        path=f"games/{prefix}.json";h=write(out/path,group)
        if (out/path).stat().st_size>25*1024*1024:raise ValueError("Grupo demasiado grande")
        manifest[prefix]={"path":path,"count":len(group),"sha256":h}
    version=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:16]
    write(out/"index.json",{"schema_version":"1.0","mode":"production","count":len(games),"groups":manifest,"catalog_version":version})
    write(out/"version.json",{"schema_version":"1.0","catalog_version":version})
    (out/".opc2-generated").touch()

def prepare(mode,out):
    cfg=project_config();out=out.resolve()
    if out.exists() and not (out/".opc2-generated").is_file():raise ValueError("Destino no generado por OPC2")
    prod=production_games(cfg) if mode=="production" else None
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/"site"
        if prod is None:
            build(argparse.Namespace(input=ROOT/"data/demo.yaml",enrichment=ROOT/"data/demo-enrichment.json",out=stage,provider="OPC2 demo ficticio",source_url="https://example.invalid/",rights="Datos ficticios de demostración; no son registros de juegos reales.",mode="demo",allow_media=False))
        else:
            stage.mkdir();write_catalog(stage,prod)
        build_v2(stage,stage/"v2",{},[],{})
        shutil.copytree(ROOT/"templates",stage,dirs_exist_ok=True)
        shutil.copytree(ROOT/"assets",stage/"assets")
        for filename in ("LICENSE","NOTICE"):shutil.copy2(ROOT/filename,stage/filename)
        (stage/"v2"/"repository-config.js").write_text("window.OPC2_REPOSITORY = "+json.dumps(cfg["github_repository"])+";\n",encoding="utf-8")
        message="DEMO — datos ficticios. El catálogo real se mantiene en revisión privada." if mode=="demo" else "Catálogo autorizado para publicación."
        (stage/"index.html").write_text(f'<!doctype html><html lang="es"><meta charset="utf-8"><title>OPC2 API</title><style>body{{background:#080e16;color:#e6eff9;font-family:system-ui;text-align:center;padding:4rem 1rem}}img{{width:min(740px,100%)}}a{{color:#7ce7e2}}</style><img src="assets/opc2-api-logo.png" alt="OPC2 API"><p>{message}</p><p><a href="v2/explorer.html">Explorer 2.0</a> · <a href="v2/index.json">Manifiesto JSON v2</a> · <a href="index.json">API v1</a></p><p>Creado por AkiraXleb · <a href="LICENSE">PolyForm Noncommercial 1.0.0</a> · <a href="NOTICE">Créditos</a></p></html>',encoding="utf-8")
        (stage/"_headers").write_text("/*\n  Access-Control-Allow-Origin: *\n  X-Content-Type-Options: nosniff\n  Cache-Control: public, max-age=300\n/v2/objects/*\n  Cache-Control: public, max-age=31536000, immutable\n/v2/index.json\n  Cache-Control: no-cache\n",encoding="utf-8")
        if out.exists():shutil.rmtree(out)
        shutil.move(str(stage),str(out))
    print("Sitio preparado:",mode,out)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--mode",choices=("demo","production"),default="demo");p.add_argument("--out",type=Path,default=ROOT/"public");a=p.parse_args();prepare(a.mode,a.out)
if __name__=="__main__":main()
