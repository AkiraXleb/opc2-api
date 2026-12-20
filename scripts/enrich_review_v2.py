"""Cruza fuentes candidatas para revisión local; no publica ni descarga imágenes."""
import argparse, collections, csv, datetime, hashlib, json, re, unicodedata
from pathlib import Path
from urllib.parse import quote

def load(p): return json.loads(p.read_text(encoding="utf-8"))
def dump(p,obj): p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def norm(s): return "".join(c for c in unicodedata.normalize("NFKC",s).casefold() if c.isalnum())
def source(provider,url,fields,rights): return dict(provider=provider,url=url,fields=fields,rights=rights)
def parse_date(d):
    try: return datetime.date.fromisoformat(d).isoformat()
    except (ValueError,TypeError): return None
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,required=True,help="Directorio review anterior")
    p.add_argument("--enrichment",type=Path,required=True)
    p.add_argument("--sources-dir",type=Path,required=True,help="gamedb.json, sales.csv, redump.dat, thumbs.json")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args(); root=a.sources_dir
    db=load(root/"gamedb.json"); extra=load(a.enrichment)
    rows=collections.defaultdict(list)
    with (root/"sales.csv").open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            if r["Platform"]=="PS2": rows[norm(r["Name"])].append(r)
    ratings={}
    for title, rs in rows.items():
        if len(rs)!=1: continue
        r=rs[0]
        if not r["Critic_Score"].isdigit() or not r["Critic_Count"].isdigit(): continue
        score,votes=int(r["Critic_Score"]),int(r["Critic_Count"])
        if 0<=score<=100 and votes>0: ratings[title]=(score,votes)
    tree=load(root/"thumbs.json")
    if tree.get("truncated"): raise ValueError("Árbol de imágenes incompleto")
    paths={v["path"] for v in tree["tree"] if v["type"]=="blob"}
    pics=collections.defaultdict(lambda:collections.defaultdict(set))
    for b in re.split(r"(?m)^game \(",(root/"redump.dat").read_text(encoding="utf-8"))[1:]:
        n=re.search(r'(?m)^\s*name "([^"]+)"',b)
        s=re.search(r'(?m)^\s*serial "([^"]+)"',b)
        if not (n and s): continue
        name=n[1]; safe=re.sub(r'[&*/:`<>?\\|"]',"_",name)
        for serial in re.split(r'[,;]\s*',s[1]):
            serial=serial.strip()
            for folder in ("Named_Boxarts","Named_Snaps"):
                for filename in {name,safe}:
                    path=f"{folder}/{filename}.png"
                    if path in paths: pics[serial][folder].add(path)
    stats=collections.Counter(); example_conflicts=[]; before=collections.Counter(); after=collections.Counter()
    def coverage(g,c):
        c["total"]+=1
        for k in ("developers","release_date"):
            if g.get(k): c[k]+=1
        if g["rating"]["score"] is not None: c["rating"]+=1
        if g["rating"].get("kind"): c[g["rating"]["kind"]]+=1
        for k,v in g["media"].items():
            if v: c[k]+=1
        if g["players"].get("total_max"): c["players_total"]+=1
    games={}
    for file in sorted((a.base/"games").glob("*.json")): games.update(load(file))
    for serial,g in games.items():
        coverage(g,before)
        patch=extra.get(serial,{})
        sources=patch.setdefault("sources",[])
        fields=[]; rec=db.get(serial,{})
        db_title=rec.get("title") or ""
        # Solo autocompletar metadatos de GameDB con serial y título coincidentes.
        if rec.get("serial")==serial and norm(db_title)==norm(g["name"]):
            dev=rec.get("developer")
            dev=dev if isinstance(dev,list) else [dev] if isinstance(dev,str) else []
            dev=list(dict.fromkeys(x.strip() for x in dev if isinstance(x,str) and x.strip() and x.strip().casefold() not in {"unknown","n/a","?"}))
            date=parse_date(rec.get("release_date"))
            if not g["developers"] and dev:
                g["developers"]=patch["developers"]=dev;fields.append("developers")
            elif dev and {norm(x) for x in dev}!={norm(x) for x in g["developers"]}:
                stats["developer_conflicts_preserved"]+=1
            if not g["release_date"] and date:
                g["release_date"]=patch["release_date"]=date
                g["release_date_scope"]=patch["release_date_scope"]="unspecified"; fields.extend(["release_date","release_date_scope"])
            elif date and date!=g["release_date"]: 
                stats["date_conflicts_preserved"]+=1
                if len(example_conflicts)<10: example_conflicts.append({"serial":serial,"existing":g["release_date"],"candidate":date})
        if fields: sources.append(source("GameDB-PS2","https://github.com/niemasd/GameDB-PS2",fields,"Datos candidatos por serial y título; revisar precisión, procedencia y derechos. Fecha regional no confirmada."))
        r=g["rating"]
        if r["score"] is not None and "estrellas" in (r["source"] or ""):
            r.update(raw_score=r["score"]/20,scale=5,kind="stars",scope="unspecified")
            patch["rating"]=r; stats["original_stars_preserved"]+=1
        name=g["name"]
        excluded=re.search(r"\b(demo|trial|taikenban|preview|prototype|beta|kiosk|sampler|compilation|sample|bonus disc)\b",name+" "+db_title,re.I)
        match=ratings.get(norm(name)) if not excluded else None
        if match and db_title and norm(db_title) in ratings and ratings[norm(db_title)]!=match: match=None
        if match and (r["score"] is None or r.get("kind")=="stars"):
            score,votes=match
            new=dict(score=score,raw_score=score,scale=100,kind="critic",scope="platform_title",source="Metacritic (dataset histórico 2016; PS2, por título)",votes=votes)
            if r["score"] is not None: new["alternatives"]=[r]
            patch["rating"]=g["rating"]=new
            sources.append(source("Metacritic / dataset histórico de ventas 2016","https://github.com/ChristopherSJames/Video-Game-Releases-DEC-2016",["rating"],"Coincidencia exacta de título normalizado y plataforma PS2; no es una nota específica de esta región. Datos candidatos, derechos de redistribución no confirmados."))
        mediafields=[]
        for folder,key in (("Named_Boxarts","cover_2d"),("Named_Snaps","screenshots")):
            candidates=pics[serial][folder]
            if not g["media"][key] and len(candidates)==1:
                url="https://raw.githubusercontent.com/libretro-thumbnails/Sony_-_PlayStation_2/master/"+quote(next(iter(candidates)),safe="/")
                value=[url] if key=="screenshots" else url
                g["media"][key]=value;patch.setdefault("media",{})[key]=value;mediafields.append("media."+key)
            elif len(candidates)>1: stats["ambiguous_image_matches_skipped"]+=1
        if mediafields:
            sources.extend([source("Libretro Redump DAT","https://github.com/libretro/libretro-database",mediafields,"Correspondencia exacta por serial del DAT; no se copian ROMs."),source("Libretro PS2 thumbnails","https://github.com/libretro-thumbnails/Sony_-_PlayStation_2",mediafields,"URL candidata encontrada en árbol público. Permisos de uso y disponibilidad no confirmados.")])
        if sources: extra[serial]=patch
        coverage(g,after)
    dump(a.output,extra)
    dump(a.report,dict(before=before,after=after,stats=stats,example_date_conflicts=example_conflicts,source_sha256={f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in ("gamedb.json","sales.csv","redump.dat","thumbs.json")},thumbnail_tree=tree["sha"]))
    print(json.dumps(dict(before=before,after=after,stats=stats),indent=2))
if __name__=="__main__": main()
