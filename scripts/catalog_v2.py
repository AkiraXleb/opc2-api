"""Client reference: atomic catalog sync, SHA-256 validation, offline lookup and local proposals."""
import argparse,hashlib,json,re,os,tempfile,urllib.request,urllib.error
from pathlib import Path

def atomic(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        f.write(data);tmp=f.name
    try:os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def sha(b):return hashlib.sha256(b).hexdigest()
def parse(b):return json.loads(b)
def raw_edition(e,t,registry):
    g={"serial":e["serial"],"region":e["region"],"name":t["name"],**e["values"]}
    for f in e["shared_original"]:g[f]=t["defaults"][f]
    g["sources"]=[{**registry[s["id"]],"fields":s["fields"]} for s in e["sources"]]
    return g
def resolve(e,t,registry,editions):
    import copy
    g=copy.deepcopy(raw_edition(e,t,registry)); provenance={}; inherited={}
    def refs(serial,field):
        obj=editions.get(serial)
        if not obj:return []
        return [s["id"] for s in obj["sources"] if any(f==field or field.startswith(f+".") or f.startswith(field+".") for f in s["fields"])]
    for f in ("developers","rating","players","release_date","media.cover_2d","media.cover_3d","media.background","media.logo","media.screenshots"):
        v=g["media"].get(f[6:]) if f.startswith("media.") else g[f]
        present=v.get("score") is not None if f=="rating" else v.get("total_max") is not None if f=="players" else bool(v)
        provenance[f]={"status":"recorded_candidate" if present else "missing","serial":e["serial"],"source_ids":refs(e["serial"],f) if present else []}
    for f,v in t["defaults"].items():
        if provenance[f]["status"]=="missing":
            if f=="players":g[f]={**g[f],"total_max":v["total_max"]}
            else:g[f]=copy.deepcopy(v)
            donors=t["donors"][f]
            provenance[f]={"status":"shared_title_candidate","serials":donors,"source_ids":sorted({i for s in donors for i in refs(s,f)})};inherited[f]=donors
    alternatives={}
    for f,urls in e.get("media_alternatives",{}).items():
        alternatives[f]=[{"value":u,"serial":e["serial"],"status":"same_serial_candidate","provider":"Luden02 OPL Art Database"} for u in urls]
        if not g["media"].get(f) and urls:
            g["media"][f]=urls[0];provenance["media."+f]={"status":"same_serial_candidate","serial":e["serial"],"provider":"Luden02 OPL Art Database"};inherited["media."+f]=[e["serial"]]
    for f,choices in t["media_fallbacks"].items():
        options=[{**x,"status":"shared_title_candidate","source_ids":refs(x["serial"],"media."+f)} for x in choices if x["serial"]!=e["serial"] and x["value"]!=g["media"].get(f)]
        if options:
            alternatives.setdefault(f,[]).extend(options)
            if not g["media"].get(f):
                x=options[0];g["media"][f]=copy.deepcopy(x["value"]);provenance["media."+f]={"status":x["status"],"serial":x["serial"],"source_ids":x["source_ids"]};inherited["media."+f]=[x["serial"]]
    g.update(title_id=e["title_id"],related_editions=t["editions"],provenance=provenance,inherited=inherited,media_alternatives=alternatives,source_registry={i:registry[i] for p in list(provenance.values())+[x for opts in alternatives.values() for x in opts] for i in p.get("source_ids",[]) if i in registry})
    return g

class Catalog:
    def __init__(self,cache,*,inspect_beta=False):
        self.cache=Path(cache);self.manifest=None;self.inspect_beta=inspect_beta
    def load(self):
        if (self.cache/"update-pending").exists():raise ValueError("Hay una actualización pendiente; sincronice el catálogo")
        m=parse((self.cache/"index.json").read_bytes());self.validate(m)
        if m["mode"]=="beta" and not self.inspect_beta:raise ValueError("La beta requiere sincronizar el manifiesto vigente")
        self.manifest=m;return m
    @staticmethod
    def validate(m):
        if m.get("schema_version")!="2.0" or m.get("mode") not in ("review","demo","production","beta"):raise ValueError("Esquema o modo no admitido")
        if "sources" not in m.get("files",{}):raise ValueError("Falta registro de fuentes")
        for k,v in m["files"].items():
            h=v.get("sha256","")
            if not re.fullmatch("[a-f0-9]{64}",h) or v.get("path")!="objects/"+h+".json" or not 0<v.get("bytes",0)<=25*1024*1024:raise ValueError("Objeto inválido")
    def fetch(self,url):
        request=urllib.request.Request(url,headers={"Cache-Control":"no-cache"})
        with urllib.request.urlopen(request,timeout=20) as r:return r.read(25*1024*1024+1)
    def sync(self,base):
        from urllib.parse import urlsplit
        u=urlsplit(base)
        if u.scheme!="https" and not(u.scheme=="http" and u.hostname in ("localhost","127.0.0.1","::1")):raise ValueError("Use HTTPS o localhost")
        self.manifest=None
        base=base.rstrip("/")+"/"
        pending=self.cache/"update-pending"
        try:
            b=self.fetch(base+"index.json")
        except urllib.error.HTTPError as err:
            if err.code not in (429,500,502,503,504):
                atomic(pending,b"manifest unavailable\n")
            raise
        previous=self.cache/"index.json"
        try:m=parse(b);self.validate(m)
        except (ValueError,TypeError,AttributeError):
            atomic(pending,b"invalid manifest\n")
            raise
        if previous.exists():
            try:old_mode=parse(previous.read_bytes()).get("mode")
            except (ValueError,AttributeError):old_mode=None
            if old_mode and old_mode!=m["mode"]:raise ValueError("Use una caché independiente para cada modo")
        if not previous.exists() or previous.read_bytes()!=b:
            atomic(pending,b"manifest changed\n")
        downloaded=0;reused=0
        for meta in m["files"].values():
            p=self.cache/meta["path"]
            if p.exists() and sha(p.read_bytes())==meta["sha256"]:reused+=1;continue
            obj=self.fetch(base+meta["path"])
            if len(obj)!=meta["bytes"] or sha(obj)!=meta["sha256"]:raise ValueError("Objeto corrupto: "+meta["path"])
            parse(obj);atomic(p,obj);downloaded+=1
        # Commit manifest only when every object is available and validated.
        atomic(previous,b)
        # Keep only the verified objects referenced by the current manifest.
        active={v["sha256"]+".json" for v in m["files"].values()}
        for p in (self.cache/"objects").glob("*.json"):
            if re.fullmatch(r"[a-f0-9]{64}\.json",p.name) and p.name not in active:p.unlink()
        pending.unlink(missing_ok=True);self.manifest=m
        return {"catalog_version":m["catalog_version"],"downloaded":downloaded,"reused":reused}
    def object(self,key):
        if (self.cache/"update-pending").exists():self.manifest=None
        if self.manifest is None:self.load()
        meta=self.manifest["files"][key];b=(self.cache/meta["path"]).read_bytes()
        if sha(b)!=meta["sha256"]:raise ValueError("Objeto local corrupto")
        return parse(b)
    def get(self,s,raw=False):
        s=s.upper().strip().replace("_","-").replace(".","")
        if not re.fullmatch(r"[A-Z0-9]{3,4}-[A-Z0-9]{4,5}(?:[A-Z0-9-]+)?",s):raise ValueError("Serial inválido")
        e=self.object("editions/"+s.split("-")[0])[s];t=self.object("titles/"+e["title_id"][4])[e["title_id"]];r=self.object("sources")
        if raw:return raw_edition(e,t,r)
        editions={s:e}
        for donor in t["editions"]:
            if donor not in editions:editions[donor]=self.object("editions/"+donor.split("-")[0])[donor]
        return resolve(e,t,r,editions)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cache",type=Path,default=Path("cache-opc2")); sub=p.add_subparsers(dest="cmd",required=True)
    sync=sub.add_parser("sync");sync.add_argument("url")
    get=sub.add_parser("get");get.add_argument("serial");get.add_argument("--raw",action="store_true");get.add_argument("--url",help="Sincroniza antes de consultar; obligatorio para beta")
    prop=sub.add_parser("propose");prop.add_argument("serial");prop.add_argument("field",choices=["developers","players","rating","release_date","media.cover_2d","media.cover_3d","media.screenshots","media.logo","media.background"]);prop.add_argument("value");prop.add_argument("source");prop.add_argument("--out",type=Path,required=True)
    prop.add_argument("--url",help="Sincroniza antes de proponer; obligatorio para beta")
    a=p.parse_args();c=Catalog(a.cache)
    if a.cmd!="sync" and a.url:c.sync(a.url)
    if a.cmd=="sync":result=c.sync(a.url)
    elif a.cmd=="get":result=c.get(a.serial,a.raw)
    else:
        g=c.get(a.serial,True);result={"serial":g["serial"],"field":a.field,"proposed_value":json.loads(a.value),"evidence":a.source,"status":"pending_review","catalog_version":c.manifest["catalog_version"]}
        if a.out.exists():raise FileExistsError(a.out)
        atomic(a.out,(json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode())
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
