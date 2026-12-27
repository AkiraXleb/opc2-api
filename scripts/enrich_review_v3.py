"""Enriquecimiento reproducible local: no publica ni incorpora imágenes binarias."""
import argparse,collections,csv,datetime as dt,hashlib,json,re,unicodedata,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote,unquote,urlsplit
from build import serial
def load(p): return json.loads(p.read_text(encoding="utf8"))
def dump(p,o): p.write_text(json.dumps(o,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
def norm(s):return "".join(c for c in unicodedata.normalize("NFKC",s or "").casefold() if c.isalnum())
def date(s,fmt):
    try:
        d=dt.datetime.strptime(s,fmt).date()
        return d.isoformat() if 1999<=d.year<=2015 else None
    except (TypeError,ValueError):return None
def german_date(s):
    if not isinstance(s,str):return None
    for a,b in {"Januar":"January","Februar":"February","März":"March","Mai":"May","Juni":"June","Juli":"July","Oktober":"October","Dezember":"December"}.items():
        s=s.replace(a,b)
    return date(s,"%d %B %Y")
def dev(s):
    return [s.strip()] if isinstance(s,str) and s.strip().casefold() not in {"","unknown","n/a","none","?","-","not available","unbekannt"} else []
def player(s):
    m=re.fullmatch(r"(?:players/)?([1-8])",s or "")
    return int(m[1]) if m else None
def rating(n,source,votes=None,scope="unspecified"):
    return dict(score=round(n*20,6),raw_score=n,scale=5,kind="stars",scope=scope,source=source,votes=votes)
def index(items,key):
    result=collections.defaultdict(list)
    for x in items: result[key(x)].append(x)
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("base","enrichment","sources-dir","output","report","missing"): p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args(); root=a.sources_dir; games={}
    for f in sorted((a.base/"games").glob("*.json")): games.update(load(f))
    extra=load(a.enrichment)
    db=load(root/"gamedb.json")
    gdx=index(ET.parse(root/"gdx.xml").getroot().findall("game"),lambda g:g.get("serial"))
    tom={}
    with zipfile.ZipFile(root/"tom.zip") as z:
        for path in z.namelist():
            if "/CFG_en/" not in path or not path.endswith(".cfg"):continue
            try:k=serial(Path(path).stem)
            except ValueError:continue
            vals=dict(line.split("=",1) for line in z.read(path).decode("utf-8-sig",errors="replace").splitlines() if "=" in line)
            if k in tom and tom[k]!=vals:tom[k]=None
            else:tom[k]=vals
    launch=index(load(root/"launch-ps2.json"),lambda r:norm(r.get("Name")))
    wd=collections.defaultdict(dict)
    for line in load(root/"wikidata.json")["results"]["bindings"]:
        v={k:x["value"] for k,x in line.items()}; name=norm(v["gameLabel"]); id=v["game"]
        if not name or not id or re.fullmatch("q[0-9]+",name):continue
        tmp=wd[name].setdefault(id,{"developers":set(),"dates":set(),"players":set(),"regions":set()})
        if v.get("developerLabel") and not re.fullmatch("Q[0-9]+",v["developerLabel"]):tmp["developers"].add(v["developerLabel"])
        if v.get("date") and v.get("precision")=="11":
            d=date(v["date"][:10],"%Y-%m-%d")
            if d:tmp["dates"].add(d);tmp["regions"].add(v.get("dateRegionLabel",""))
        if player(v.get("players")):tmp["players"].add(player(v.get("players")))
    artpaths=set((root/"art-paths.txt").read_text(encoding="utf8").splitlines()); art=collections.defaultdict(dict)
    for path in sorted(artpaths):
        parts=path.split("/")
        if len(parts)!=3 or parts[0]!="PS2":continue
        try:s=serial(parts[1])
        except ValueError:continue
        if s not in games or not parts[2].startswith(parts[1]+"_"):continue
        kind=parts[2][len(parts[1])+1:].upper(); url="https://raw.githubusercontent.com/Luden02/psx-ps2-opl-art-database/main/"+quote(path,safe="/")
        m=art[s]
        if kind=="COV.PNG":m.setdefault("cover_2d",url)
        elif kind=="LGO.PNG":m["logo"]=url
        elif re.fullmatch(r"BG_\d+\.PNG",kind):m.setdefault("background",url)
        elif re.fullmatch(r"SCR_\d+\.PNG",kind):m.setdefault("screenshots",[]).append(url)
    trees={}
    for repo,file in [("xlenore/ps2-covers","xlenore.json"),("libretro-thumbnails/Sony_-_PlayStation_2","libretro.json")]:
        tree=load(root/file)
        if tree.get("truncated"):raise ValueError("Árbol incompleto: "+file)
        trees[repo]={r["path"] for r in tree["tree"] if r["type"]=="blob"}
    trees["Luden02/psx-ps2-opl-art-database"]=artpaths
    before=collections.Counter(); after=collections.Counter(); additions=collections.defaultdict(collections.Counter); conflicts=collections.Counter(); mismatch=collections.Counter(); links=collections.Counter(); missinglinks=[]
    def coverage(g,c):
        c["total"]+=1
        for k in ("developers","release_date"):
            if g.get(k):c[k]+=1
        if g["players"].get("total_max"):c["players_total"]+=1
        if g["rating"].get("score") is not None:c["rating"]+=1;c["rating_"+g["rating"].get("kind","unknown")]+=1
        for k,v in g["media"].items():
            if v:c[k]+=1
    def apply(g,patch,source,href,rights,vals):
        fields=[]
        for k,v in vals.items():
            if v is None or v==[]:continue
            prev = g["players"].get("total_max") if k=="players" else g["rating"].get("score") if k=="rating" else g.get(k)
            if prev:
                comparable=v.get("score") if k=="rating" else v
                if k=="developers":
                    if {norm(x) for x in prev}!={norm(x) for x in comparable}:conflicts[source+":"+k]+=1
                elif k!="rating" and prev!=comparable:conflicts[source+":"+k]+=1
                continue
            if k=="players":patch.setdefault("players",{})["total_max"]=v;g["players"]["total_max"]=v
            else:patch[k]=g[k]=v
            fields.append(k);additions[source][k]+=1
            if k=="release_date":patch["release_date_scope"]=g["release_date_scope"]="unspecified";fields.append("release_date_scope")
        if fields:patch.setdefault("sources",[]).append(dict(provider=source,url=href,fields=fields,rights=rights))
    for s,g in sorted(games.items()):
        coverage(g,before); patch=extra.get(s,{})
        title=norm(g["name"]); dbtitle=norm(db.get(s,{}).get("title")); names={title,dbtitle}-{""}
        records=gdx.get(s,[]); game_type=None
        if len(records)==1:
            r=records[0]; game_type=r.findtext("type"); locs=r.findall("Localizations/Localization")
            rnames={norm(l.findtext("Title")) for l in locs}-{""}
            if rnames&names and game_type=="Games":
                en=next((l for l in locs if l.get("lang")=="en"),None); de=next((l for l in locs if l.get("lang")=="de"),None)
                d1=date(en.findtext("Release"),"%d %B %Y") if en is not None else None; d2=german_date(de.findtext("Release")) if de is not None else None
                # Los idiomas a veces devuelven fechas de mercados diferentes. No escoger una arbitrariamente.
                d=d1 if d1 and d1==d2 else None
                ddb=date(db.get(s,{}).get("release_date"),"%Y-%m-%d")
                if not d and ddb and ddb in {d1,d2} and dbtitle in rnames:
                    d=ddb
                    if not g.get("release_date"):patch.setdefault("sources",[]).append(dict(provider="GameDB-PS2 (corroboración de fecha)",url="https://github.com/niemasd/GameDB-PS2",fields=["release_date"],rights="Coincidencia con GDX por serial y título; fecha de región no certificada, derechos pendientes."))
                if d1 and d2 and d1!=d2:conflicts["GDX:fechas_por_idioma"]+=1
                n=r.findtext("Rating")
                apply(g,patch,"GDX OPL Games Infos","https://github.com/GDX-X/OPL-Games-Infos-Database-Project","Autor permite uso en proyectos PS2 y pide crédito; fuentes Redump, PSXDatacenter y ScreenScraper. Derechos subyacentes sin confirmar. Datos de revisión. Fecha: acuerdo entre idiomas o con GameDB-PS2 del mismo serial.",dict(developers=dev(r.findtext("Developer")),players=player(r.findtext("Players")),release_date=d,rating=rating(int(n),"GDX OPL (valor comunitario 1–5; escala inferida)") if n in {"1","2","3","4","5"} else None))
            elif not rnames&names:mismatch["GDX_title"]+=1
        elif len(records)>1:mismatch["GDX_duplicate_serial"]+=1
        f=tom.get(s) or {}
        if norm(f.get("Title")) in names and game_type in ("Games",None):
            n=f.get("RatingText")
            apply(g,patch,"Tom-Bruise OPL CFG v1.1-tb","https://github.com/Tom-Bruise/PS2-OPL-CFG-Database/releases/tag/v1.1-tb","Relleno por serial y título; GPL declarada en repositorio; derechos de datos previos pendientes.",dict(developers=dev(f.get("Developer")),players=player(f.get("Players")),release_date=date(f.get("Release"),"%m-%d-%Y"),rating=rating(int(n),"OPL CFG (estrellas 1–5)") if n in {"1","2","3","4","5"} else None))
        # Fuentes por título: únicamente juegos comerciales no ambiguos, nunca demos/compilaciones.
        regular=game_type in ("Games",None) and not re.search(r"\b(demo|trial|taikenban|preview|prototype|beta|kiosk|sampler|compilation|sample|bonus disc|coverdisc|trade demo|bundle)\b",g["name"]+" "+str(db.get(s,{}).get("title","")),re.I)
        if regular:
            w=wd.get(title,{})
            if len(w)==1:
                id,v=next(iter(w.items()))
                # Desarrollador de título puede referirse a otra plataforma; se deja como candidato.
                apply(g,patch,"Wikidata (CC0)",id.replace("http:","https:",1),"Datos estructurados CC0; título exacto, plataforma PS2. No confirma región o desarrollador de un port.",dict(developers=sorted(v["developers"]) if len(v["developers"])==1 else [],players=next(iter(v["players"])) if len(v["players"])==1 else None,release_date=next(iter(v["dates"])) if len(v["dates"])==1 and len(v["regions"])<=1 else None))
            l=launch.get(title,[])
            if len(l)==1 and l[0].get("ReleaseType")=="Released":
                v=l[0]; n=None; votes=None
                try:
                    n=float(v.get("CommunityRating")); votes=int(v.get("CommunityRatingCount"))
                    if not (0<n<=5 and votes>=1):n=None
                except(ValueError,TypeError):n=None
                apply(g,patch,"LaunchBox Games Database","https://gamesdb.launchbox-app.com/","Exportación pública de metadatos; licencia de redistribución no localizada. Coincidencia de título PS2, no de edición. Revisión local.",dict(developers=dev(v.get("Developer")),players=player(v.get("MaxPlayers")),release_date=date(v.get("ReleaseDate"),"%Y-%m-%d"),rating=rating(round(n,3),"LaunchBox (estrellas comunitarias)",votes,"platform_title") if n is not None else None))
        fields=[]
        for k,v in art.get(s,{}).items():
            if not g["media"].get(k):
                g["media"][k]=v;patch.setdefault("media",{})[k]=v;fields.append("media."+k);additions["OPL Art árbol completo"][k]+=1
        if fields:patch.setdefault("sources",[]).append(dict(provider="Luden02 OPL Art Database (árbol completo)",url="https://github.com/Luden02/psx-ps2-opl-art-database",fields=fields,rights="Ruta presente en árbol Git del proyecto. No se descargan imágenes; permiso público no confirmado."))
        if patch:extra[s]=patch
        for k,v in g["media"].items():
            for url in v if isinstance(v,list) else [v] if v else []:
                u=urlsplit(url); parts=unquote(u.path).lstrip("/").split("/",3)
                if u.netloc=="raw.githubusercontent.com" and len(parts)==4:
                    repo="/".join(parts[:2]);path=parts[3]
                    status="present_in_tree" if path in trees.get(repo,set()) else "missing_from_tree" if repo in trees else "unverified"
                else:status="unverified"
                links[status]+=1
                if status!="present_in_tree":missinglinks.append(dict(serial=s,field=k,url=url,status=status))
        coverage(g,after)
    dump(a.output,extra)
    dump(a.report,dict(before=before,after=after,additions=additions,conflicts=conflicts,skipped=mismatch,link_paths=links,unverified_links=missinglinks,source_sha256={f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in ("gdx.xml","tom.zip","gamedb.json","launch-ps2.json","wikidata.json","art-paths.txt","xlenore.json","libretro.json")}))
    with a.missing.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(["serial","nombre","region","campos_faltantes"])
        for s,g in sorted(games.items()):
            miss=[k for k in ("developers","release_date") if not g[k]]
            if not g["rating"]["score"]:miss.append("rating")
            if not g["players"].get("total_max"):miss.append("players")
            miss.extend(k for k in ("cover_2d","cover_3d","screenshots","background","logo") if not g["media"][k])
            if miss:w.writerow([s,g["name"],g["region"],";".join(miss)])
    print(json.dumps(dict(before=before,after=after,additions=additions,links=links),indent=2))
if __name__=="__main__":main()
