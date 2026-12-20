"""Comprueba una muestra reproducible de URLs; 404/410 son faltantes, 429/5xx no concluyentes."""
import argparse,collections,concurrent.futures,json,random,time,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlsplit
def check(url):
    try:
        req=urllib.request.Request(url,method="HEAD",headers={"User-Agent":"OPC2-Review/1.0"})
        with urllib.request.urlopen(req,timeout=12) as r:
            mime=r.headers.get("Content-Type","")
            return {"url":url,"http":r.status,"mime":mime,"status":"ok" if mime.startswith("image/") else "unexpected_content_type"}
    except urllib.error.HTTPError as e:
        return {"url":url,"http":e.code,"status":"missing" if e.code in (404,410) else "inconclusive"}
    except Exception as e:return {"url":url,"status":"inconclusive","error":str(e)}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--review",type=Path,default=Path("review"));p.add_argument("--per-repo",type=int,default=8);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    if not 1<=a.per_repo<=100: p.error("Muestra por repositorio entre 1 y 100")
    urls=collections.defaultdict(set)
    for f in sorted((a.review/"games").glob("*.json")):
        for g in json.loads(f.read_text(encoding="utf8")).values():
            for v in g["media"].values():
                for u in v if isinstance(v,list) else [v] if v else []:
                    s=urlsplit(u)
                    if s.scheme=="https" and s.netloc=="raw.githubusercontent.com":urls["/".join(s.path.split("/")[1:3])].add(u)
    rng=random.Random(20261219);chosen=[]
    for k,v in sorted(urls.items()):chosen.extend(rng.sample(sorted(v),min(len(v),a.per_repo)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as e:res=list(e.map(check,chosen))
    report={"sample":len(chosen),"unique_urls":sum(map(len,urls.values())),"counts":dict(collections.Counter(r["status"] for r in res)),"results":res}
    a.out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf8");print(report["counts"])
if __name__=="__main__":main()
