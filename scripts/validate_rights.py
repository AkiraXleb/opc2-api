"""Conservative, offline source-policy audit. No legal authorization is inferred."""
import argparse, collections, copy, hashlib, json, re
from pathlib import Path
from build import ROOT, VALIDATOR, serial

BASE = ("serial", "name", "region")
FIELDS = BASE + ("developers", "players", "rating", "release_date", "release_date_scope",
                  "media.cover_2d", "media.cover_3d", "media.background", "media.logo",
                  "media.screenshots", "media.video_url")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def policy(path):
    p = load(path)
    if p.get("version") != 1 or not isinstance(p.get("rules"), list):
        raise ValueError("Política inválida")
    ids, urls = set(), set()
    for r in p["rules"]:
        if (not r.get("id") or r["id"] in ids or r.get("status") not in ("approved","pending","denied")
            or not r.get("fields") or not set(r["fields"]) <= set(FIELDS)
            or not all(isinstance(r.get(k),str) and r[k].strip() for k in ("license","credit","evidence"))
            or not r["evidence"].startswith("https://")):
            raise ValueError("Regla inválida")
        ids.add(r["id"])
        url = r.get("url")
        if url:
            if url in urls or not url.startswith("https://") or r.get("match"):
                raise ValueError("URL de regla inválida o duplicada")
            urls.add(url)
        elif (r["id"], r.get("match")) not in {("wikidata", "wikidata_entity"), ("madb", "madb_package"), ("psxdc", "psxdc_page"), ("rcgs", "rcgs_package"), ("wikipedia", "wikipedia_revision")}:
            raise ValueError("Regla sin URL exacta")
        if r["id"] == "madb" and (r.get("match") != "madb_package"
                or not set(r["fields"]) <= {"release_date", "release_date_scope", "players", "developers"}):
            raise ValueError("Ámbito MADB local inválido")
        if r["id"] == "psxdc" and (r.get("match") != "psxdc_page"
                or not set(r["fields"]) <= {"release_date", "release_date_scope", "players", "developers"}):
            raise ValueError("Ámbito PlayStation Datacenter inválido")
        if r["id"] == "rcgs" and (r.get("match") != "rcgs_package"
                or not set(r["fields"]) <= {"release_date", "release_date_scope", "players", "developers"}):
            raise ValueError("Ámbito RCGS inválido")
        if r["id"] == "wikipedia" and (r.get("match") != "wikipedia_revision"
                or not set(r["fields"]) <= {"release_date", "release_date_scope", "developers"}):
            raise ValueError("Ámbito Wikipedia inválido")
        if r["status"] == "approved" and r["id"] != "wikidata":
            if not all(isinstance(r.get(k),str) and r[k].strip() for k in ("reviewed_by","permission_notes","notice_file","notice_sha256")):
                raise ValueError("Aprobación sin revisor y justificación")
        if r["id"] == "wikidata" and (r.get("match") != "wikidata_entity" or not set(r["fields"]) <= {"developers","release_date","release_date_scope","players"}):
            raise ValueError("Ámbito Wikidata inválido")
    return p

def get_rule(src,p):
    for r in p["rules"]:
        if r.get("url") == src["url"] or (r.get("match") == "wikidata_entity" and
            re.fullmatch(r"https://www\.wikidata\.org/entity/Q[1-9][0-9]*",src["url"])) or (r.get("match") == "madb_package" and
            re.fullmatch(r"https://mediaarts-db\.artmuseums\.go\.jp/id/M[1-9][0-9]*",src["url"])) or (r.get("match") == "psxdc_page" and
            re.fullmatch(r"https://psxdatacenter\.com/psx2/games2/[A-Za-z0-9-]+\.html",src["url"])) or (r.get("match") == "rcgs_package" and
            re.fullmatch(r"https://collection\.rcgs\.jp/resource/PACKAGE[0-9]+",src["url"])) or (r.get("match") == "wikipedia_revision" and
            re.fullmatch(r"https://(en|ja)\.wikipedia\.org/w/index\.php\?title=[^\s&?#]+&oldid=[1-9][0-9]*",src["url"])):
            return r
    return None

def relevant(s,field):
    return any(field == f or field.startswith(f+".") or f.startswith(field+".") for f in s["fields"])

def present(g,field):
    if field in BASE: return True
    if field.startswith("media."): return bool(g["media"][field.split(".")[1]])
    if field=="players": return any(v is not None for v in g[field].values())
    if field=="rating": return any(v is not None for k,v in g[field].items() if k!="alternatives") or bool(g[field].get("alternatives"))
    return bool(g.get(field))

def field_status(g,field,p,media_allowed):
    sources=[s for s in g["sources"] if relevant(s,field)]
    if not sources: return "missing_provenance", []
    if not any(any(field == f or field.startswith(f+".") for f in s["fields"]) for s in sources): return "missing_provenance",[]
    rules=[get_rule(s,p) for s in sources]
    ids=[r["id"] if r else "unknown" for r in rules]
    if any(r is None for r in rules): return "unknown_source",ids
    if any(r["status"]=="denied" for r in rules): return "denied",ids
    if any(r["status"]!="approved" or field not in r["fields"] for r in rules): return "pending",ids
    # Each media URL needs individual approval in addition to the source.
    if field.startswith("media."):
        v=g["media"][field.split(".")[1]]
        if not all(u in media_allowed for u in (v if isinstance(v,list) else [v])):
            return "media_url_pending",ids
    return "approved",ids

def validate_game(g,p,media_allowed):
    for f in FIELDS:
        if present(g,f):
            status,ids=field_status(g,f,p,media_allowed)
            if status!="approved": raise ValueError(f"{g['serial']} {f}: {status} ({', '.join(ids)})")
    # Even unused source entries cannot carry an unapproved attribution.
    for s in g["sources"]:
        r=get_rule(s,p)
        if not r or r["status"]!="approved":
            raise ValueError(f"{g['serial']}: fuente no aprobada: {s['url']}")
    # Alternatives are not mapped individually to sources in v1.
    if g["rating"].get("alternatives"):
        raise ValueError(f"{g['serial']}: calificaciones alternativas sin procedencia individual")

def load_catalog(path):
    if path.is_file(): return load(path)
    m=load(path/"index.json");games={}
    for group in m["groups"].values():
        f=(path/group["path"]).resolve()
        if not f.is_relative_to(path.resolve()) or sha(f)!=group["sha256"]:
            raise ValueError("Grupo fuera del catálogo o hash inválido")
        data=load(f)
        if len(data)!=group["count"] or set(data)&set(games): raise ValueError("Grupo inválido o duplicado")
        games.update(data)
    if len(games)!=m["count"]: raise ValueError("Cantidad de registros inválida")
    return games

def audit(games,p):
    counts={f:collections.Counter() for f in FIELDS};sources=collections.Counter();ready=complete=0
    for key,g in games.items():
        VALIDATOR.validate(g)
        if serial(key)!=key or g["serial"]!=key: raise ValueError("Serial inválido")
        states={}
        for f in FIELDS:
            if present(g,f):
                st,ids=field_status(g,f,p,set())
                if f=="rating" and g[f].get("alternatives") and st=="approved": st="ambiguous_alternatives"
                counts[f][st]+=1;states[f]=st
                sources.update(set(ids))
        ready+=all(states[f]=="approved" for f in BASE)
        complete+=all(v=="approved" for v in states.values())
    return {"total_editions":len(games),"identity_approved":ready,"all_present_fields_approved":complete,
            "fields":{k:dict(v) for k,v in counts.items()},"source_field_occurrences":dict(sources),
            "notes":"Auditoría de permisos registrada, no dictamen legal ni verificación de identidad/enlaces; ninguna URL multimedia se aprueba automáticamente."}

def filtered_candidate(games,p):
    """Produce a private candidate, never an approval or deployable site."""
    result={}
    for key,g in games.items():
        approved={f for f in FIELDS if present(g,f) and field_status(g,f,p,set())[0]=="approved"}
        if not set(BASE)<=approved:continue
        if g["rating"].get("alternatives"):approved.discard("rating")
        if "release_date" not in approved:approved.discard("release_date_scope")
        out=copy.deepcopy(g)
        for f in FIELDS:
            if f in approved or f in BASE:continue
            if f.startswith("media."):
                k=f.split(".")[1];out["media"][k]=[] if k=="screenshots" else None
            elif f=="players":out[f]={k:None for k in g[f]}
            elif f=="rating":out[f]={"score":None,"source":None,"votes":None}
            elif f=="developers":out[f]=[]
            elif f in out:out[f]=None
        out["players"].setdefault("total_max",None)
        out["sources"]=[]
        for src in g["sources"]:
            rule=get_rule(src,p)
            if rule and rule["status"]=="approved":
                fields=[f for f in FIELDS if f in approved and relevant(src,f)]
                if fields:out["sources"].append(dict(src,fields=fields))
        VALIDATOR.validate(out);validate_game(out,p,set());result[key]=out
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog",type=Path,required=True)
    parser.add_argument("--policy",type=Path,default=ROOT/"config/source-policy.json")
    parser.add_argument("--report",type=Path,default=ROOT/"private/rights-report.json")
    parser.add_argument("--candidate",type=Path,help="Archivo privado opcional, sin aprobación ni multimedia")
    a=parser.parse_args();p=policy(a.policy);games=load_catalog(a.catalog);r=audit(games,p);r["policy_sha256"]=sha(a.policy)
    if a.candidate:
        if a.candidate.resolve() in (a.catalog.resolve(),a.report.resolve(),a.policy.resolve()) or (a.catalog.is_dir() and a.candidate.resolve().is_relative_to(a.catalog.resolve())):
            raise ValueError("Destino de candidato debe ser independiente")
        candidate=filtered_candidate(games,p);a.candidate.parent.mkdir(parents=True,exist_ok=True)
        a.candidate.write_text(json.dumps(candidate,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        r["candidate_editions"]=len(candidate)
    if a.report.resolve() in (a.catalog.resolve(),a.policy.resolve()) or (a.catalog.is_dir() and a.report.resolve().is_relative_to(a.catalog.resolve())):
        raise ValueError("Destino de informe debe ser independiente")
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
