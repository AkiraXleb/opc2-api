"""Comprueba una muestra reproducible de URLs; 404/410 son faltantes, 429/5xx no concluyentes."""
import argparse,collections,json,time,urllib.request,urllib.error
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        # Keep HEAD requests bodyless. Record redirect targets for separate review.
        return None

def check(url):
    result={"url":url,"checked_at":datetime.now(timezone.utc).isoformat()}
    parsed=urlsplit(url)
    if parsed.scheme!="https" or parsed.netloc!="raw.githubusercontent.com" or parsed.query or parsed.fragment:
        return dict(result,status="unsupported_url")
    request=urllib.request.Request(url,method="HEAD",headers={"User-Agent":"OPC2-Review/2.0"})
    try:
        with urllib.request.build_opener(NoRedirect).open(request,timeout=12) as response:
            mime=response.headers.get_content_type()
            return dict(result,http=response.status,mime=mime,
                        status="ok" if response.status==200 and mime.startswith("image/") else "unexpected_content_type")
    except urllib.error.HTTPError as err:
        info=dict(result,http=err.code)
        if err.headers.get("Retry-After"):info["retry_after"]=err.headers["Retry-After"]
        if 300<=err.code<400:
            return dict(info,status="redirect",location=err.headers.get("Location"))
        status="missing" if err.code in (404,410) else "rate_limited" if err.code==429 else "inconclusive"
        return dict(info,status=status)
    except (urllib.error.URLError,TimeoutError,OSError) as err:
        return dict(result,status="inconclusive",error=str(err))

def must_pause(result):
    return result.get("http") in (401,403,429) or bool(result.get("retry_after"))

def check_with_retry(url,interval=1.0):
    result=check(url)
    if result.get("http") in (500,502,503,504) and not must_pause(result):
        initial_http=result["http"]
        time.sleep(max(interval*2,2))
        result=check(url)
        result["attempts"]=2
        result["initial_http"]=initial_http
    return result

def main():
    from validate_v2_media import ROOT, permitted, run_http, select_sample, url_parts, save
    import hashlib
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--review",type=Path,default=Path("review"))
    p.add_argument("--per-repo",type=int,default=8)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cache",type=Path)
    p.add_argument("--interval",type=float,default=1)
    a=p.parse_args()
    if not 1<=a.per_repo<=100 or a.interval<1:p.error("Muestra entre 1 y 100 e intervalo mínimo de un segundo")
    urls={}
    manifest=json.loads((a.review/"index.json").read_bytes())
    for group in manifest["groups"].values():
        f=(a.review/group["path"]).resolve()
        if not f.is_relative_to(a.review.resolve()):raise ValueError("Grupo fuera del catálogo")
        data=f.read_bytes()
        if hashlib.sha256(data).hexdigest()!=group["sha256"]:raise ValueError("Hash de grupo inválido")
        games=json.loads(data)
        if len(games)!=group["count"]:raise ValueError("Cantidad de registros inválida")
        for game in games.values():
            for field,value in game["media"].items():
                for url in value if isinstance(value,list) else [value] if value else []:
                    if url_parts(url):urls.setdefault(url,set()).add(field)
    active,excluded=permitted(urls,json.loads((ROOT/"config/source-policy.json").read_bytes()),
                             json.loads((ROOT/"config/beta-sources.json").read_bytes()))
    chosen=select_sample(active,a.per_repo)
    results,stopped=run_http(chosen,a.cache,a.interval)
    report={"catalog_version":manifest["catalog_version"],"sample":len(chosen),"checked":len(results),
            "unique_urls":len(urls),"excluded_urls":excluded,"counts":dict(collections.Counter(r["status"] for r in results)),
            "results":results,"stopped":stopped}
    save(a.out,report);print(report["counts"])

if __name__=="__main__":main()
