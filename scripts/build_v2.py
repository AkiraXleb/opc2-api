"""Builds a conservative, normalized PS2 catalog alongside the compatibility v1 catalog."""
import argparse,collections,hashlib,json,re,unicodedata
from pathlib import Path
from urllib.parse import quote
from build import serial

def canonical(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_text(encoding="utf8"))
def norm(s):return " ".join(re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",s).casefold()))
def devkey(g):return tuple(sorted(norm(x) for x in g.get("developers",[]) if x.strip()))
def stable_id(key):return "ps2-"+digest(key.encode())[:24]
def eligible(g,types):
    n=g["name"];s=g["serial"]
    return (types.get(s) in (None,"Games") and s.split("-")[0] in {"SLES","SLUS","SCES","SCUS","SLPM","SLPS","SCPS","SCAJ","SCKA","SLKA","SLAJ","SCCS"} and len(norm(n))>=4 and not re.search(r"\b(demo|trial|taikenban|prototype|preview|beta|kiosk|sampler|coverdisc|bonus|compilation|collection|bundle|disc|disk|debug|test|promo|trade|sample|special edition|director.s cut|greatest hits|platinum|limited edition)\b",n,re.I))
def title_groups(games,types,evidence):
    buckets=collections.defaultdict(list); singles=[]
    for g in games.values():
        if eligible(g,types):buckets[norm(g["name"])].append(g)
        else:singles.append([g])
    for key,items in sorted(buckets.items()):
        known=[g for g in items if devkey(g)]
        keys={devkey(g) for g in known}
        years=[int(g["release_date"][:4]) for g in items if g.get("release_date")]
        # 2 independent edition records must agree (not necessarily independent sources).
        gdx=[evidence.get(g["serial"],{}) for g in items]
        gdxdev={norm(e.get("developer") or "") for e in gdx}
        # If two stored developers agree with a serial-specific GDX developer and every
        # edition matches GDX independently, group even if another stored developer conflicts.
        # Conflicting developer values are retained, never inherited.
        corroborated=(len(gdxdev)==1 and "" not in gdxdev and len(known)>=2 and
            sum(devkey(g)==(next(iter(gdxdev)),) for g in known)>=2 and
            all(e.get("type")=="Games" and key in {norm(t) for t in e.get("titles",[])} for e in gdx))
        if len(known)>=2 and (len(keys)==1 or corroborated) and (not years or max(years)-min(years)<=3):
            trusted=[g for g in items if devkey(g) or types.get(g["serial"])=="Games"]
            singles.append(trusted)
            singles.extend([g] for g in items if g not in trusted)
        else:singles.extend([g] for g in items)
    return singles

def unanimous(items,field,minimum=2):
    pairs=[(g["serial"],g[field]) for g in items if g.get(field) not in (None,[],{})]
    if len(pairs)<minimum:return None,[]
    if len({canonical(v) for _,v in pairs})!=1:return None,[]
    return pairs[0][1],[s for s,_ in pairs]

def media_alt(paths,games):
    out=collections.defaultdict(lambda:collections.defaultdict(list))
    for path in sorted(paths):
        parts=path.split("/")
        if len(parts)!=3 or parts[0]!="PS2":continue
        try:k=serial(parts[1])
        except ValueError:continue
        if k not in games or not parts[2].startswith(parts[1]+"_"):continue
        filename=parts[2][len(parts[1])+1:].upper()
        field="cover_2d" if filename=="COV.PNG" else "background" if re.fullmatch(r"BG_\d+\.PNG",filename) else "logo" if filename=="LGO.PNG" else None
        if not field:continue
        u="https://raw.githubusercontent.com/Luden02/psx-ps2-opl-art-database/main/"+quote(path,safe="/")
        if u!=games[k]["media"].get(field):out[k][field].append(u)
    return out

def build(base,out,types,paths,evidence=None,*,navigation=None):
    if out.resolve()==base.resolve():raise ValueError("Use directorio aparte para v2")
    index=load(base/"index.json");games={}
    for prefix,meta in index["groups"].items():
        b=(base/meta["path"]).read_bytes()
        if digest(b)!=meta["sha256"]:raise ValueError("Hash inválido: "+prefix)
        group=json.loads(b)
        if len(group)!=meta["count"] or set(group)&set(games):raise ValueError("Grupo inválido o duplicado: "+prefix)
        games.update(group)
    if len(games)!=index["count"]:raise ValueError("Recuento de ediciones inválido")
    groups=title_groups(games,types,evidence or {});sources={};titles={};editions={};alts=media_alt(paths,games);stats=collections.Counter()
    for items in groups:
        items=sorted(items,key=lambda g:g["serial"]); multi=len(items)>1
        key=("title:"+norm(items[0]["name"])) if multi else ("edition:"+items[0]["serial"])
        tid=stable_id(key)
        if tid in titles:raise ValueError("ID de título duplicado: "+tid)
        t=dict(id=tid,name=items[0]["name"],editions=[g["serial"] for g in items],grouping=("exact_title_gdx_corroboration" if len({devkey(g) for g in items if devkey(g)})>1 else "exact_title_developer_agreement") if multi else "standalone",defaults={},donors={},media_fallbacks={})
        if multi:
            stats["multi_edition_titles"]+=1;stats["grouped_editions"]+=len(items)
            for field in ("developers","players","rating"):
                if field=="players":
                    # Do not inherit online/local or infer missing values from other fields.
                    valid=[g for g in items if g["players"].get("total_max") is not None]
                    vals={g["players"]["total_max"] for g in valid}
                    if len(valid)>=2 and len(vals)==1:
                        t["defaults"][field]={"local_max":None,"online_max":None,"total_max":next(iter(vals))}
                        t["donors"][field]=[g["serial"] for g in valid]
                elif field=="rating":
                    scored=[g for g in items if g["rating"].get("score") is not None and g["rating"].get("scope")=="platform_title"]
                    values=[{k:v for k,v in g["rating"].items() if k!="alternatives"} for g in scored]
                    if values and len({canonical(x) for x in values})==1:
                        t["defaults"][field]=values[0];t["donors"][field]=[g["serial"] for g in scored]
                else:
                    v,donors=unanimous(items,field)
                    if v is not None:t["defaults"][field]=v;t["donors"][field]=donors
            for field in ("background","logo","screenshots"):
                candidates=[]
                for g in items:
                    v=g["media"].get(field)
                    if v:candidates.append((g["serial"],v))
                # store deterministic maximum 3 donors, never use other-region covers.
                for s,v in sorted(candidates,key=lambda a:(-len(a[1]) if isinstance(a[1],list) else -1,a[0]))[:3]:
                    t["media_fallbacks"].setdefault(field,[]).append({"serial":s,"value":v})
        titles[tid]=t
        for g in items:
            s=g["serial"]; e={"serial":s,"title_id":tid,"region":g["region"],"values":{k:v for k,v in g.items() if k not in ("serial","region","sources")},"shared_original":[],"sources":[]}
            if g["name"]==t["name"]:e["values"].pop("name")
            for field,v in t["defaults"].items():
                if e["values"].get(field)==v:
                    del e["values"][field];e["shared_original"].append(field);stats["deduplicated_values"]+=1
                elif field=="developers" and not g[field] or field=="players" and g[field].get("total_max") is None or field=="rating" and g[field].get("score") is None:
                    stats["inheritable_"+field]+=1
            for field in t["media_fallbacks"]:
                if not g["media"].get(field):stats["inheritable_"+field]+=1
            if s in alts:e["media_alternatives"]={k:v[:4] for k,v in alts[s].items()};stats["editions_with_exact_media_alternatives"]+=1
            for src in g["sources"]:
                obj={k:v for k,v in src.items() if k!="fields"}; sid="src-"+digest(canonical(obj))[:24];sources[sid]=obj
                e["sources"].append({"id":sid,"fields":src["fields"]})
            editions[s]=e
    out.mkdir(parents=True,exist_ok=True)
    manifest={"schema_version":"2.0","mode":index["mode"],"base_version":index["catalog_version"],"edition_count":len(editions),"title_count":len(titles),"files":{}}
    if navigation is not None:manifest["navigation"]=navigation
    def write(key,obj):
        b=canonical(obj);h=digest(b);filename="objects/"+h+".json";p=out/filename;p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists() or digest(p.read_bytes())!=h:p.write_bytes(b)
        manifest["files"][key]={"path":filename,"sha256":h,"bytes":len(b),"count":len(obj)}
    write("sources",sources)
    byprefix=collections.defaultdict(dict);byt=collections.defaultdict(dict)
    for s,e in editions.items():byprefix[s.split("-")[0]][s]=e
    for tid,t in titles.items():byt[tid[4]][tid]=t
    for k,v in sorted(byprefix.items()):write("editions/"+k,v)
    for k,v in sorted(byt.items()):write("titles/"+k,v)
    manifest["catalog_version"]=digest(canonical(manifest))[:16]
    manifest["statistics"]=dict(stats)
    (out/"index.json").write_bytes(canonical(manifest))
    print(json.dumps({"editions":len(editions),"titles":len(titles),"files":len(manifest["files"]),"bytes":sum(f["bytes"] for f in manifest["files"].values()),"stats":stats},indent=2))
    return manifest
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--base",type=Path,default=Path("review"));p.add_argument("--out",type=Path,default=Path("review/v2"));p.add_argument("--types",type=Path,default=Path("imports/edition-types.json"));p.add_argument("--art-paths",type=Path,default=Path("imports/art-paths.txt"));p.add_argument("--grouping-evidence",type=Path,default=Path("imports/grouping-evidence.json"));a=p.parse_args();build(a.base,a.out,load(a.types) if a.types.exists() else {},a.art_paths.read_text(encoding="utf8").splitlines() if a.art_paths and a.art_paths.exists() else [],load(a.grouping_evidence) if a.grouping_evidence.exists() else {})
if __name__=="__main__":main()
