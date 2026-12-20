"""Importa metadatos IGDB con un mapa revisado serial -> ID; nunca publica credenciales."""
import argparse
import datetime as dt
import json
import os
import time
import urllib.request
import urllib.error
from pathlib import Path
from build import serial

def post(path, query, client, token):
    request = urllib.request.Request(
        "https://api.igdb.com/v4/" + path, data=query.encode(),
        headers={"Client-ID":client,"Authorization":"Bearer "+token,"Accept":"application/json","Content-Type":"text/plain"},
        method="POST")
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request,timeout=30) as response:
                result=json.load(response)
            time.sleep(.35)
            return result
        except urllib.error.HTTPError as exc:
            if exc.code not in (429,500,502,503,504) or attempt == 4:
                raise
            time.sleep(2**attempt)

def enrich(record, release_region, rights):
    rating=record.get("total_rating")
    modes=[m for m in record.get("multiplayer_modes",[]) if m.get("platform")==8]
    def maximum(key,minimum):
        nums=[m[key] for m in modes if isinstance(m.get(key),int) and m[key]>=minimum]
        return max(nums) if nums else None
    dates=[d["date"] for d in record.get("release_dates",[]) if d.get("platform")==8 and d.get("region")==release_region and isinstance(d.get("date"),int)]
    companies=sorted({c["company"]["name"] for c in record.get("involved_companies",[]) if c.get("developer") and isinstance(c.get("company"),dict) and c["company"].get("name")})
    return {
        "rating":{"score":round(rating,2) if isinstance(rating,(int,float)) else None,"source":"IGDB" if rating is not None else None,"votes":record.get("total_rating_count")},
        "players":{"local_max":maximum("offlinemax",1),"online_max":maximum("onlinemax",0)},
        "developers":companies,
        "release_date":dt.datetime.fromtimestamp(min(dates),dt.timezone.utc).date().isoformat() if dates else None,
        "sources":[{"provider":"IGDB","url":record.get("url") or "https://www.igdb.com/","fields":["rating","players","developers","release_date"],"rights":rights}]
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--map",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--rights",required=True,help="Condiciones comprobadas para el proyecto")
    a=p.parse_args()
    client=os.environ.get("IGDB_CLIENT_ID")
    token=os.environ.get("IGDB_ACCESS_TOKEN")
    if not client or not token:
        p.error("Define IGDB_CLIENT_ID e IGDB_ACCESS_TOKEN en el entorno del generador.")
    mapping={}
    for key,val in json.loads(a.map.read_text(encoding="utf-8")).items():
        k=serial(key)
        if k in mapping:
            p.error("Serial duplicado: "+k)
        if not isinstance(val.get("igdb_id"),int) or val["igdb_id"]<=0:
            p.error("ID IGDB inválido: "+k)
        mapping[k]=val
    ids=sorted({item["igdb_id"] for item in mapping.values()})
    records={}
    for i in range(0,len(ids),50):
        group=",".join(map(str,ids[i:i+50]))
        results=post("games",f"fields id,url,platforms,total_rating,total_rating_count,multiplayer_modes.platform,multiplayer_modes.offlinemax,multiplayer_modes.onlinemax,release_dates.platform,release_dates.region,release_dates.date,involved_companies.developer,involved_companies.company.name; where id = ({group}); limit 50;",client,token)
        records.update({r["id"]:r for r in results if 8 in r.get("platforms",[])})
    output={}
    for k,v in mapping.items():
        record=records.get(v["igdb_id"])
        if not record:
            print("No encontrado en PS2: "+k)
            continue
        # Sin región confirmada no elegimos una fecha de otra edición.
        output[k]=enrich(record,v.get("release_region"),a.rights)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"{len(output)} ediciones enriquecidas, {len(mapping)-len(output)} sin coincidencia.")
if __name__=="__main__":
    main()
