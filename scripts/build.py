"""Construye una API estática por prefijo de serial; nunca inventa datos."""
import argparse
import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path
import yaml
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schema/game.schema.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())

def serial(value):
    value = str(value).strip().upper()
    value = re.sub(r"^([A-Z0-9]{4})[-_ ]?(\d{3})[.]?(\d{2})([A-Z0-9-]*)$", r"\1-\2\3\4", value)
    if not re.fullmatch(SCHEMA["properties"]["serial"]["pattern"], value):
        raise ValueError(f"Serial no reconocido: {value}")
    return value

def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    content = (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    path.write_bytes(content)
    return hashlib.sha256(content).hexdigest()

def build(args):
    raw = yaml.safe_load(args.input.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("El YAML debe ser un mapa serial -> juego.")
    extra_raw = json.loads(args.enrichment.read_text(encoding="utf-8")) if args.enrichment else {}
    extra = {}
    for key, val in extra_raw.items():
        k = serial(key)
        if k in extra:
            raise ValueError("Enriquecimiento duplicado: " + k)
        extra[k] = val
    groups, seen, skipped = {}, set(), []
    allowed = {"players","rating","developers","release_date","release_date_scope","media","sources"}
    for key, val in raw.items():
        try:
            k = serial(key)
        except ValueError:
            skipped.append(str(key))
            continue
        if k in seen:
            raise ValueError("Serial duplicado: " + k)
        seen.add(k)
        if not isinstance(val, dict) or not isinstance(val.get("name"), str):
            skipped.append(k)
            continue
        game = {
            "serial": k, "name": val["name"], "region": val.get("region"),
            "players": {"local_max":None,"online_max":None,"total_max":None},
            "rating":{"score":None,"source":None,"votes":None},
            "developers":[], "release_date":None, "release_date_scope":None,
            "media":{"cover_2d":None,"cover_3d":None,"screenshots":[],"background":None,"logo":None,"video_url":None},
            "sources":[{"provider":args.provider,"url":args.source_url,"fields":["serial","name","region"],"rights":args.rights}]
        }
        patch = extra.get(k, {})
        if not isinstance(patch, dict) or set(patch)-allowed:
            raise ValueError("Campos de enriquecimiento no permitidos: "+k)
        if set(patch)-{"sources"} and not patch.get("sources"):
            raise ValueError("Faltan fuentes de enriquecimiento: "+k)
        if patch.get("media") and not args.allow_media:
            raise ValueError("Referencias multimedia requieren --allow-media y revisión de permisos: "+k)
        for field, value in patch.items():
            if field == "sources":
                game[field].extend(value)
            elif field in {"players","rating","media"}:
                game[field].update(value)
            else:
                game[field] = value
        VALIDATOR.validate(game)
        groups.setdefault(k.split("-")[0], {})[k] = game
    unknown = sorted(set(extra)-seen)
    if unknown:
        raise ValueError("Enriquecimiento sin serial base: "+", ".join(unknown))
    if not groups:
        raise ValueError("No hay juegos válidos.")
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    # Solo permite reemplazar un directorio generado anteriormente.
    if out.exists() and not (out/".opc2-generated").is_file():
        raise ValueError("El destino existe y no fue generado por OPC2: "+str(out))
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)/"site"
        stage.mkdir()
        (stage/".opc2-generated").touch()
        manifest = {}
        entries = sum(len(g) for g in groups.values())
        for prefix, games in sorted(groups.items()):
            filename = f"games/{prefix}.json"
            digest = write(stage/filename, games)
            manifest[prefix] = {"path":filename,"count":len(games),"sha256":digest}
            if (stage/filename).stat().st_size > 25*1024*1024:
                raise ValueError("Grupo excede 25 MiB: "+prefix)
        version = hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:16]
        write(stage/"index.json",{"schema_version":"1.0","catalog_version":version,"mode":args.mode,"count":entries,"groups":manifest})
        write(stage/"version.json",{"schema_version":"1.0","catalog_version":version})
        (stage/"_headers").write_text("/*\n  Access-Control-Allow-Origin: *\n  X-Content-Type-Options: nosniff\n  Cache-Control: public, max-age=300\n",encoding="utf-8")
        if out.exists():
            shutil.rmtree(out)
        shutil.move(str(stage),str(out))
    print(f"{entries} ediciones, {len(groups)} grupos. Omitidas: {len(skipped)}. Versión {version}")
    if skipped:
        print("Primeras omitidas:", ", ".join(skipped[:10]))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--enrichment",type=Path)
    p.add_argument("--out",type=Path,default=ROOT/"public")
    p.add_argument("--provider",required=True)
    p.add_argument("--source-url",required=True)
    p.add_argument("--rights",required=True,help="Licencia o permiso comprobado para publicar el conjunto")
    p.add_argument("--mode",choices=["demo","review","production"],default="demo")
    p.add_argument("--allow-media",action="store_true",help="Confirma que las URLs y su uso han sido revisados")
    build(p.parse_args())

if __name__=="__main__":
    main()
