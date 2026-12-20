"""Inventario y validación HTTP de medios v2; muestra por defecto, completa bajo petición."""
import argparse,collections,json,random,time
from pathlib import Path
from urllib.parse import urlsplit
from catalog_v2 import Catalog
from check_media_http import check
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--catalog",type=Path,default=Path("review/v2"));p.add_argument("--out",type=Path,required=True);p.add_argument("--per-repo",type=int,default=8);p.add_argument("--all",action="store_true");p.add_argument("--interval",type=float,default=1.0);a=p.parse_args()
    if a.per_repo<1 or a.interval<1: p.error("Muestra positiva e intervalo mínimo de 1 segundo")
    c=Catalog(a.catalog);m=c.load();urls=collections.defaultdict(set)
    def add(v):
        for u in v if isinstance(v,list) else [v] if v else []:
            if not isinstance(u,str):continue
            s=urlsplit(u)
            if s.scheme=="https" and s.netloc=="raw.githubusercontent.com":urls["/".join(s.path.split("/")[1:3])].add(u)
    for k in m["files"]:
        if k.startswith("editions/"):
            for e in c.object(k).values():
                for v in e["values"]["media"].values():add(v)
                for v in e.get("media_alternatives",{}).values():add(v)
        elif k.startswith("titles/"):
            for t in c.object(k).values():
                for choices in t["media_fallbacks"].values():
                    for x in choices:add(x["value"])
    rng=random.Random(20261219);chosen=[]
    for repo,v in sorted(urls.items()):
        chosen.extend(sorted(v) if a.all else rng.sample(sorted(v),min(len(v),a.per_repo)))
    results=[];stopped=False
    for u in chosen:
        r=check(u);results.append(r)
        if r.get("http")==429:
            stopped=True;break
        time.sleep(a.interval)
    report=dict(catalog_version=m["catalog_version"],unique_urls=sum(map(len,urls.values())),requested=len(chosen),checked=len(results),stopped_rate_limit=stopped,counts=dict(collections.Counter(r["status"] for r in results)),results=results)
    a.out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf8");print(report["counts"])
if __name__=="__main__":main()
