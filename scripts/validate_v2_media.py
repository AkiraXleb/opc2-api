"""Inventory and validate multimedia references without downloading game media."""
import argparse
import collections
import hashlib
import json
import random
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from catalog_v2 import Catalog, atomic
from check_media_http import check_with_retry, must_pause, NoRedirect
ROOT = Path(__file__).resolve().parents[1]

PROVIDERS = {
    ("xlenore", "ps2-covers"): "xlenore",
    ("Luden02", "psx-ps2-opl-art-database"): "luden",
    ("libretro-thumbnails", "Sony_-_PlayStation_2"): "libretro-art",
}


def save(path, value):
    atomic(path, (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf8"))


def url_parts(url):
    if not isinstance(url, str):
        return None
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    parts = parsed.path.strip("/").split("/")
    if (parsed.scheme != "https" or parsed.netloc != "raw.githubusercontent.com"
            or parsed.query or parsed.fragment or len(parts) < 4):
        return None
    repo = tuple(parts[:2])
    if repo not in PROVIDERS:
        return None
    try:
        path = unquote("/".join(parts[3:]), errors="strict")
    except UnicodeDecodeError:
        return None
    ref = parts[2]
    # Only branch and repository paths already present in the registered provider.
    if ref not in ("main", "master") or any(p in ("", ".", "..") for p in path.split("/")):
        return None
    return repo, ref, path


def inventory(catalog):
    client = Catalog(catalog, inspect_beta=True)
    manifest = client.load()
    urls = {}
    unknown = set()

    def add(field, value):
        for url in value if isinstance(value, list) else [value] if value else []:
            if url_parts(url) is not None:
                urls.setdefault(url, set()).add(field)
            elif isinstance(url, str):
                unknown.add(url)

    for key in manifest["files"]:
        if key.startswith("editions/"):
            for edition in client.object(key).values():
                for field, value in edition["values"]["media"].items():
                    add(field, value)
                for field, value in edition.get("media_alternatives", {}).items():
                    add(field, value)
        elif key.startswith("titles/"):
            for title in client.object(key).values():
                for field, choices in title["media_fallbacks"].items():
                    for choice in choices:
                        add(field, choice["value"])
    return manifest, urls, unknown


def permitted(urls, policy, cfg):
    rules = {rule["id"]: rule for rule in policy["rules"]}
    active = {}
    excluded = []
    for url, fields in urls.items():
        provider = PROVIDERS[url_parts(url)[0]]
        expected = "https://github.com/" + "/".join(url_parts(url)[0])
        rule = rules.get(provider, {})
        settings = cfg.get(provider, {})
        if (settings.get("enabled") is True and rule.get("status") in ("pending", "approved")
                and rule.get("url") == expected and settings.get("url") == expected):
            active[url] = fields
        else:
            excluded.append(url)
    return active, excluded


def select_sample(urls, amount):
    strata = collections.defaultdict(lambda: collections.defaultdict(list))
    for url, fields in sorted(urls.items()):
        repo = url_parts(url)[0]
        for field in sorted(fields):
            strata[repo][field].append(url)
    rng = random.Random(20261219)
    selected = []
    for repo, by_field in sorted(strata.items()):
        for group in by_field.values():
            rng.shuffle(group)
        found = set()
        while len(found) < amount and any(by_field.values()):
            for field, group in sorted(by_field.items()):
                while group and group[-1] in found:
                    group.pop()
                if group and len(found) < amount:
                    url = group.pop()
                    found.add(url)
                    selected.append(url)
    return selected


def read_cache(path):
    return json.loads(path.read_bytes()) if path and path.exists() else {}


def run_http(chosen, cache_path, interval, fresh=False, workers=1):
    cache = read_cache(cache_path)
    results = []
    stopped = None
    def fetch(url):
        if not fresh and url in cache and cache[url]["status"] in ("ok", "missing", "redirect", "unexpected_content_type"):
            return dict(cache[url], cached=True)
        return check_with_retry(url, interval)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for start in range(0,len(chosen),workers):
            wave = list(pool.map(fetch,chosen[start:start+workers]))
            results.extend(wave)
            for result in wave:
                if not result.get("cached"):
                    cache[result["url"]] = result
                if must_pause(result):stopped = "provider_limit_or_access"
                elif result.get("error"):stopped = "network_error"
                elif result.get("http",0)>=500:stopped = "server_error_after_retry"
            if cache_path:save(cache_path,cache)
            if stopped:break
            if any(not r.get("cached") for r in wave):time.sleep(interval)
    return results, stopped


def request_tree(repo, ref, recursive):
    endpoint = "https://api.github.com/repos/" + "/".join(repo) + "/git/trees/" + quote(ref, safe="")
    if recursive:
        endpoint += "?recursive=1"
    request = urllib.request.Request(endpoint, headers={"User-Agent": "OPC2-Review/2.0", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=45) as response:
            # The JSON representation includes a URL and hash per entry, so it
            # may exceed the provider's internal tree-size limit in wire bytes.
            limit = 48 * 1024 * 1024
            payload = response.read(limit + 1)
            if len(payload) > limit:
                return None, {"error": "tree response exceeds size limit"}
            data = json.loads(payload)
            return data, {"http": response.status, "rate_remaining": response.headers.get("X-RateLimit-Remaining"),
                          "rate_reset": response.headers.get("X-RateLimit-Reset")}
    except urllib.error.HTTPError as err:
        return None, {"http": err.code, "retry_after": err.headers.get("Retry-After"), "rate_remaining": err.headers.get("X-RateLimit-Remaining"),
                      "rate_reset": err.headers.get("X-RateLimit-Reset")}
    except (OSError, ValueError) as err:
        return None, {"error": str(err)}


def tree_index(repo, ref, directory, interval, fresh=False):
    target = directory / ("--".join((*repo, ref)) + ".json")
    if target.exists() and not fresh:
        return dict(json.loads(target.read_bytes()), cached=True)
    checked_at = datetime.now(timezone.utc).isoformat()
    prefix = "PS2/" if PROVIDERS[repo] == "luden" else ""
    root_sha = None
    requests = []
    if PROVIDERS[repo] == "xlenore":
        root, response = request_tree(repo, ref, False)
        requests.append(response)
        if root is None or response.get("rate_remaining") == "0":
            return {"complete": False, "paths": [], "requests": requests}
        covers = next((entry["sha"] for entry in root["tree"] if entry["type"] == "tree" and entry["path"] == "covers"), None)
        if covers is None:
            return {"complete": False, "paths": [], "requests": requests}
        time.sleep(interval)
        children, response = request_tree(repo, covers, False)
        requests.append(response)
        if children is None or response.get("rate_remaining") == "0":
            return {"complete": False, "paths": [], "requests": requests}
        paths = []
        complete_prefixes = []
        for name in ("default", "3d"):
            subtree = next((entry["sha"] for entry in children["tree"] if entry["type"] == "tree" and entry["path"] == name), None)
            if subtree is None:
                if children.get("truncated") is False:complete_prefixes.append("covers/"+name+"/")
                continue
            time.sleep(interval)
            data, response = request_tree(repo, subtree, False)
            requests.append(response)
            if data is not None:
                paths.extend("covers/"+name+"/"+entry["path"] for entry in data["tree"] if entry["type"] == "blob")
                if data.get("truncated") is False:complete_prefixes.append("covers/"+name+"/")
            if response.get("http") in (401,403,429) or response.get("retry_after") or response.get("rate_remaining") == "0":break
        result = {"repo": "/".join(repo), "ref": ref, "checked_at": checked_at,
                  "root_sha": root["sha"], "tree_sha": covers, "prefix": "covers/", "complete": False,
                  "complete_prefixes": complete_prefixes, "paths": sorted(paths), "requests": requests}
        if complete_prefixes:save(target, result)
        return result
    if prefix:
        root, response = request_tree(repo, ref, False)
        requests.append(response)
        if root is None:
            return {"complete": False, "paths": [], "requests": requests}
        root_sha = root["sha"]
        subtree = next((entry["sha"] for entry in root["tree"] if entry["type"] == "tree" and entry["path"] == prefix.rstrip("/")), None)
        if subtree is None or response.get("rate_remaining") == "0":
            return {"complete": False, "paths": [], "requests": requests}
        time.sleep(interval)
        ref_to_fetch = subtree
    else:
        ref_to_fetch = ref
    data, response = request_tree(repo, ref_to_fetch, True)
    requests.append(response)
    if data is None:
        return {"complete": False, "paths": [], "requests": requests}
    paths = sorted(prefix + entry["path"] for entry in data["tree"] if entry["type"] == "blob")
    result = {"repo": "/".join(repo), "ref": ref, "checked_at": checked_at,
              "root_sha": root_sha or data["sha"], "tree_sha": data["sha"], "prefix": prefix,
              "complete": data.get("truncated") is False, "paths": paths, "requests": requests}
    save(target, result)
    return result


def extend_luden(index, repo, ref, links, directory, interval, max_subtrees):
    if not max_subtrees or index["complete"] or not index.get("tree_sha"):
        return index
    target = directory / ("--".join((*repo, ref)) + ".json")
    paths = set(index["paths"])
    complete = set(index.get("complete_prefixes", []))
    folders = collections.Counter()
    for _,path in links:
        prefix = "/".join(path.split("/")[:2]) + "/"
        if path not in paths and prefix not in complete:
            folders[prefix] += 1
    if not folders:
        return index
    # Pin subtrees to the already observed branch tree instead of mixing revisions.
    dirs_cache = directory / ("luden-directories-" + index["tree_sha"] + ".json")
    if dirs_cache.exists():
        dirs = json.loads(dirs_cache.read_bytes())
    else:
        data,response = request_tree(repo,index["tree_sha"],False)
        index["requests"].append(response)
        index["cached"] = False
        if data is None or response.get("rate_remaining") == "0":
            return index
        dirs = {"complete": data.get("truncated") is False,
                "folders": {"PS2/"+entry["path"]+"/": entry["sha"] for entry in data["tree"] if entry["type"] == "tree"}}
        save(dirs_cache,dirs)
    requested = 0
    for prefix in sorted(folders, key=lambda p:(-folders[p],p)):
        if prefix not in dirs["folders"]:
            if dirs["complete"]:complete.add(prefix)
            continue
        if requested >= max_subtrees:
            break
        time.sleep(interval)
        data,response = request_tree(repo,dirs["folders"][prefix],False)
        requested += 1
        index["requests"].append(response)
        index["cached"] = False
        if data is not None:
            paths.update(prefix+entry["path"] for entry in data["tree"] if entry["type"] == "blob")
            if data.get("truncated") is False:complete.add(prefix)
        index.update(paths=sorted(paths),complete_prefixes=sorted(complete))
        save(target,{k:v for k,v in index.items() if k!="cached"})
        remaining = response.get("rate_remaining")
        if data is None or response.get("retry_after") or (remaining is not None and int(remaining)<=10):
            break
    index.update(paths=sorted(paths),complete_prefixes=sorted(complete))
    save(target,{k:v for k,v in index.items() if k!="cached"})
    return index


def run_trees(urls, directory, interval, fresh=False, max_subtrees=0):
    groups = collections.defaultdict(list)
    for url in urls:
        repo, ref, path = url_parts(url)
        groups[(repo, ref)].append((url, path))
    results = []
    for (repo, ref), links in sorted(groups.items(),key=lambda item:(PROVIDERS[item[0][0]]!="xlenore",item[0])):
        index = tree_index(repo, ref, directory, interval, fresh)
        if PROVIDERS[repo]=="luden":
            index = extend_luden(index,repo,ref,links,directory,interval,max_subtrees)
        paths = set(index["paths"])
        missing, unresolved = [], []
        for url, path in links:
            if path not in paths:
                if (index["complete"] and path.startswith(index.get("prefix", ""))) or any(path.startswith(p) for p in index.get("complete_prefixes", [])):
                    missing.append(url)
                else:
                    unresolved.append(url)
        results.append({"repo": "/".join(repo), "ref": ref, "checked_at": index.get("checked_at"),
                        "tree_sha": index.get("tree_sha"), "complete": index["complete"], "requests": index["requests"],
                        "total": len(links), "path_present": len(links)-len(missing)-len(unresolved),
                        "path_missing": sorted(missing), "unresolved": sorted(unresolved)})
        if not index.get("cached") and any(r.get("http") in (401, 403, 429) or r.get("retry_after") or r.get("rate_remaining") == "0" or r.get("error")
               for r in index["requests"]):
            break
        time.sleep(interval)
    return results


def summarize(manifest, urls, tree_report, head, beta_site=None):
    if tree_report["catalog_version"] != manifest["catalog_version"]:
        raise ValueError("El informe de árboles corresponde a otro catálogo")
    groups = collections.defaultdict(set)
    for url in urls:
        repo,ref,_ = url_parts(url)
        groups[("/".join(repo),ref)].add(url)
    present,missing = set(),set()
    for tree in tree_report["trees"]:
        seen = groups[(tree["repo"],tree["ref"])]
        tree_missing = set(tree["path_missing"])
        tree_present = seen-tree_missing-set(tree["unresolved"])
        if len(tree_present)!=tree["path_present"]:raise ValueError("Recuento de rutas incompatible")
        present.update(tree_present);missing.update(tree_missing)
    ok={url for url in urls if head.get(url,{}).get("status")=="ok"}
    anomalies={url for url in urls if head.get(url,{}).get("status") in ("missing","redirect","unexpected_content_type")}
    # A tree entry is useful evidence, but a conflicting direct response needs review.
    verified=(present|ok)-anomalies
    pending=set(urls)-verified
    providers={}
    for repo in PROVIDERS:
        subset=set().union(*(v for (name,_),v in groups.items() if name=="/".join(repo)))
        providers["/".join(repo)]={"unique":len(subset),"path_present":len(subset&present),
                                   "head_ok":len(subset&ok),"verified_union":len(subset&verified),"pending":len(subset&pending)}
    report={"checked_at":datetime.now(timezone.utc).isoformat(),"review_catalog_version":manifest["catalog_version"],
            "unique_urls":len(urls),"tree_paths_present":len(present),"head_ok":len(ok),
            "head_only_verified":len(ok-present),"verified_union":len(verified),"pending":len(pending),
            "tree_path_missing":len(missing),"head_counts":dict(collections.Counter(head[u]["status"] for u in urls if u in head)),
            "providers":providers,"unresolved_urls":sorted(pending),"head_anomalies":sorted(anomalies),
            "policy":"Disponibilidad técnica; no acredita exactitud visual ni derechos de redistribución."}
    if beta_site:
        beta, direct,_=inventory(beta_site/"v2")
        navigation=set();references=0
        for prefix,meta in beta.get("navigation",{}).items():
            payload=(beta_site/"references"/(prefix+".json")).read_bytes()
            if hashlib.sha256(payload).hexdigest()!=meta["sha256"]:raise ValueError("Hash de referencias inválido")
            entries=json.loads(payload)
            if len(entries)!=meta["count"]:raise ValueError("Recuento de referencias inválido")
            for links in entries.values():
                for link in links:
                    parsed=urlsplit(link["url"]);parts=parsed.path.strip("/").split("/")
                    if parsed.scheme!="https" or parsed.netloc!="github.com" or len(parts)<5 or parts[2]!="blob":
                        raise ValueError("Referencia de navegación inválida")
                    raw="https://raw.githubusercontent.com/"+"/".join(parts[:2]+parts[3:])
                    navigation.add(raw);references+=1
        report.update(beta_catalog_version=beta["catalog_version"],beta={"direct_unique":len(direct),
                      "direct_verified":len(set(direct)&verified),"navigation_references":references,
                      "navigation_unique":len(navigation),"navigation_verified":len(navigation&verified),
                      "navigation_pending":len(navigation-verified)},pending_beta_navigation_urls=sorted(navigation-verified))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path("review/v2"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--per-repo", type=int, default=8)
    parser.add_argument("--all", action="store_true", help="HEAD a todas las URLs que falten del caché")
    parser.add_argument("--batch-size", type=int, help="Límite de URLs nuevas por lote HEAD")
    parser.add_argument("--unresolved-from", type=Path, help="Priorizar rutas ausentes o pendientes de un informe de árboles")
    parser.add_argument("--summary-from", type=Path, help="Resumir offline un informe de árboles y el caché HEAD")
    parser.add_argument("--beta-site", type=Path, help="Incluir cobertura técnica de la beta vigente en el resumen")
    parser.add_argument("--cache", type=Path, help="Caché privada acumulativa de HEAD")
    parser.add_argument("--tree-dir", type=Path, help="Comprobar por lotes los paths con árboles Git, sin descargar medios")
    parser.add_argument("--max-subtrees", type=int, default=0, help="Número máximo de carpetas Luden pendientes por lote")
    parser.add_argument("--interval", type=float, default=1)
    parser.add_argument("--workers", type=int, default=1, help="Consultas HEAD simultáneas, máximo 3; pausa entre rondas")
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.per_repo <= 100 or args.interval < 1 or (args.batch_size is not None and args.batch_size < 1) or not 0<=args.max_subtrees<=40 or not 1<=args.workers<=3:
        parser.error("Muestra entre 1 y 100, lote positivo e intervalo mínimo de un segundo")
    m, inventory_urls, unknown = inventory(args.catalog)
    urls, excluded = permitted(inventory_urls, json.loads((ROOT / "config/source-policy.json").read_bytes()),
                               json.loads((ROOT / "config/beta-sources.json").read_bytes()))
    report = {"catalog_version": m["catalog_version"], "mode": m["mode"], "unique_urls": len(inventory_urls),
              "eligible_urls": len(urls), "unknown_urls": sorted(unknown), "excluded_urls": sorted(excluded),
              "note": "Disponibilidad técnica; sin autorización ni verificación visual de edición."}
    if args.summary_from:
        summary=summarize(m,urls,json.loads(args.summary_from.read_bytes()),read_cache(args.cache),args.beta_site)
        save(args.out,summary)
        print({k:summary[k] for k in ("unique_urls","verified_union","pending","head_counts")})
        return
    if args.tree_dir:
        results = run_trees(urls, args.tree_dir, args.interval, args.fresh, args.max_subtrees)
        report["trees"] = results
        report["counts"] = {"path_present": sum(r["path_present"] for r in results),
                            "path_missing": sum(len(r["path_missing"]) for r in results),
                            "unresolved": sum(len(r["unresolved"]) for r in results) + len(urls)-sum(r["total"] for r in results)}
    else:
        if args.all or args.batch_size is not None:
            cache = read_cache(args.cache)
            candidates = sorted(urls)
            if args.unresolved_from:
                tree_report = json.loads(args.unresolved_from.read_bytes())
                if tree_report["catalog_version"] != m["catalog_version"]:
                    raise ValueError("El informe de árboles corresponde a otro catálogo")
                missing, unresolved = [], collections.defaultdict(list)
                for tree in tree_report["trees"]:
                    missing.extend(tree["path_missing"])
                    for url in tree["unresolved"]:
                        if url in urls:unresolved[url.rsplit("/",1)[0]].append(url)
                candidates = sorted(set(missing)&urls.keys())
                # Alternate folders before checking another file of the same edition.
                while unresolved:
                    for folder in sorted(unresolved):
                        candidates.append(unresolved[folder].pop(0))
                        if not unresolved[folder]:del unresolved[folder]
            chosen = [u for u in candidates if args.fresh or cache.get(u, {}).get("status") not in ("ok", "missing", "redirect", "unexpected_content_type")]
            if args.batch_size is not None:
                chosen = chosen[:args.batch_size]
        else:
            chosen = select_sample(urls, args.per_repo)
        results, stopped = run_http(chosen, args.cache, args.interval, args.fresh,args.workers)
        report.update(requested=len(chosen), checked=len(results), stopped=stopped,
                      results=results, counts=dict(collections.Counter(r["status"] for r in results)))
    save(args.out, report)
    print(report["counts"])


if __name__ == "__main__":
    main()
