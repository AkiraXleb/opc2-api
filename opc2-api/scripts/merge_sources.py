"""Combina snapshots locales de PCSX2, CFG y árboles de imágenes; salida de revisión."""
import argparse, json, re, datetime as dt, zipfile
from collections import defaultdict, Counter
from pathlib import Path
from urllib.parse import quote
import yaml
from build import serial

CFG="https://github.com/Tom-Bruise/PS2-OPL-CFG-Database"
OPL="https://github.com/Luden02/psx-ps2-opl-art-database"
COVER="https://github.com/xlenore/ps2-covers"
def source(provider,url,fields,rights):
    return {"provider":provider,"url":url,"fields":fields,"rights":rights}
def tree(path):
    return json.loads(path.read_text(encoding="utf8"))
def normalized(s):
    try:return serial(s)
    except ValueError:return None
def cfg_data(zip_path):
    result={}
    conflicts=set()
    with zipfile.ZipFile(zip_path) as z:
        for n in z.namelist():
            if "/CFG_en/" not in n or not n.endswith(".cfg"):continue
            s=normalized(Path(n).stem)
            if not s:continue
            if s in conflicts:continue
            fields={}
            for line in z.read(n).decode("utf-8-sig",errors="replace").splitlines():
                if "=" in line:
                    key,value=line.split("=",1)
                    fields[key]=value.strip()
            if s in result and result[s]!=fields:
                conflicts.add(s)
                del result[s]
                continue
            result[s]=fields
    print("CFG duplicados conflictivos descartados:", sorted(conflicts))
    return result
def merge(gameindex,cfgzip,artjson,cover2,cover3):
    base=yaml.safe_load(gameindex.read_text(encoding="utf8"))
    keys={normalized(k) for k in base}-{None}
    cfg=cfg_data(cfgzip)
    art=tree(artjson)
    c2,c3=tree(cover2),tree(cover3)
    images=defaultdict(dict)
    for item in art["tree"]:
        if item["type"]!="blob":continue
        path=item["path"]
        parts=path.split("/")
        if len(parts)!=2:continue
        k=normalized(parts[0])
        if k not in keys:continue
        filename=parts[1]
        if not filename.startswith(parts[0]+"_"):continue
        kind=filename[len(parts[0])+1:].upper()
        url="https://raw.githubusercontent.com/Luden02/psx-ps2-opl-art-database/main/PS2/"+quote(path,safe="/")
        m=images[k]
        if kind=="COV.PNG":m.setdefault("cover_2d",url)
        elif kind=="LGO.PNG":m["logo"]=url
        elif kind.startswith("BG_") and kind.endswith(".PNG"):m.setdefault("background",url)
        elif kind.startswith("SCR_") and kind.endswith(".PNG"):m.setdefault("screenshots",[]).append(url)
    opl_media_keys=set(images)
    for dataset,folder,field in [(c2,"default","cover_2d"),(c3,"3d","cover_3d")]:
        for item in dataset["tree"]:
            if item["type"]!="blob":continue
            p=item["path"]
            k=normalized(Path(p).stem)
            if k in keys and Path(p).suffix.lower() in (".jpg",".jpeg",".png",".webp"):
                images[k][field]="https://raw.githubusercontent.com/xlenore/ps2-covers/main/covers/"+folder+"/"+quote(p,safe="/")
    result={}
    for k in sorted(keys):
        patch={}
        sources=[]
        f=cfg.get(k,{})
        if f:
            if f.get("Developer") and "\ufffd" not in f["Developer"]:patch["developers"]=[f["Developer"]]
            p=f.get("Players","")
            if re.fullmatch(r"players/[1-9]\d*",p):patch["players"]={"total_max":int(p.split("/")[-1])}
            rating=f.get("RatingText")
            if rating in {"1","2","3","4","5"}:
                patch["rating"]={"score":int(rating)*20,"source":"OPL CFG (estrellas 1–5; datos ScreenScraper y previos)","votes":None}
            # CFG usa una fecha general, no verificada por edición/región.
            try:
                date=dt.datetime.strptime(f.get("Release",""),"%m-%d-%Y").date()
                if 1999<=date.year<=2015:
                    patch["release_date"]=date.isoformat()
                    patch["release_date_scope"]="unspecified"
            except ValueError:pass
            if patch:sources.append(source("Tom-Bruise OPL CFG",CFG,list(patch),"GPL-3.0 declarada en repositorio; datos previos y de ScreenScraper, revisar derechos de publicación y calidad."))
        if k in images:
            m=images[k]
            if m.get("screenshots"):m["screenshots"]=sorted(set(m["screenshots"]))
            patch["media"]=m
            if k in opl_media_keys:
                sources.append(source("Luden02 OPL Art Database",OPL,["media"],"Referencia candidata a recurso público; permisos de uso no confirmados."))
            if any("xlenore" in str(v) for v in m.values()):
                sources.append(source("xlenore PS2 Covers",COVER,["media.cover_2d","media.cover_3d"],"Referencia candidata a recurso público; permisos de uso no confirmados."))
        if sources:
            patch["sources"]=sources
            result[k]=patch
    return result, {"base_raw":len(base),"matched_cfg":len(keys&cfg.keys()),"cfg_records":len(cfg),"cover_2d_tree_truncated":c2.get("truncated"),"cover_3d_tree_truncated":c3.get("truncated"),"opl_tree_truncated":art.get("truncated"),"enriched_editions":len(result)}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ["gameindex","cfg","art","cover2","cover3","out","report"]:p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    result,report=merge(a.gameindex,a.cfg,a.art,a.cover2,a.cover3)
    a.out.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")
    a.report.write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(report)
if __name__=="__main__":main()
