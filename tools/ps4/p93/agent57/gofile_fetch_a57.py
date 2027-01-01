#!/usr/bin/env python3
"""agent-57: resolve a gofile share link and stream-download it with hash.

Independent minimal delivery fetch:
  POST https://api.gofile.io/accounts -> guest token
  GET  https://gofile.io/js/wt.obf.js -> compute X-Website-Token via node bridge
  GET  https://api.gofile.io/contents/<code> -> file entry + link
  GET  <link> with Cookie accountToken=<token> -> stream to disk, sha256+md5
No account token / download URL query is printed or written to JSON.
"""
import argparse, hashlib, json, subprocess, sys, time, urllib.request, urllib.error, urllib.parse
from pathlib import Path

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def req_json(method, url, headers=None, body=None, timeout=40.0):
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, data=body, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(); status = r.status
    except urllib.error.HTTPError as e:
        raw = e.read(); status = e.code
    try:
        return status, json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return status, {"_raw": raw[:300].decode("utf-8", "replace")}


def resolve(url, work_dir, node_exe="node"):
    m = __import__("re").match(r"^https?://(?:www\.)?gofile\.io/d/([A-Za-z0-9_-]+)/?$", url.strip())
    if not m:
        raise SystemExit(f"not a gofile share link: {url}")
    code = m.group(1)
    work_dir = Path(work_dir); work_dir.mkdir(parents=True, exist_ok=True)
    st, acc = req_json("POST", "https://api.gofile.io/accounts", {"Content-Type": "application/json"}, b"{}")
    token = (acc.get("data") or {}).get("token") if isinstance(acc, dict) else None
    if st != 200 or not token:
        raise SystemExit(f"account creation failed http={st}")
    wt_req = urllib.request.Request("https://gofile.io/js/wt.obf.js", headers={"User-Agent": UA})
    with urllib.request.urlopen(wt_req, timeout=40) as r:
        wt_bytes = r.read()
    wt_sha = hashlib.sha256(wt_bytes).hexdigest()
    wt_path = work_dir / f"wt.obf.{wt_sha[:12]}.js"
    wt_path.write_bytes(wt_bytes)
    bridge = Path(__file__).with_name("wt_bridge.js")
    proc = subprocess.run([node_exe, str(bridge), str(wt_path), token, UA, "en-US"],
                          capture_output=True, text=True, timeout=40)
    if proc.returncode != 0:
        raise SystemExit(f"wt bridge failed rc={proc.returncode}: {proc.stderr.strip()[:200]}")
    wt_token = proc.stdout.strip().splitlines()[-1]
    q = urllib.parse.urlencode({"page": "1", "pageSize": "100", "sortField": "name", "sortDirection": "1"})
    st, payload = req_json("GET", f"https://api.gofile.io/contents/{urllib.parse.quote(code)}?{q}",
                           {"Authorization": f"Bearer {token}", "X-Website-Token": wt_token, "X-BL": "en-US"})
    if st != 200 or not isinstance(payload, dict) or payload.get("status") != "ok":
        raise SystemExit(f"contents API failed http={st} status={payload.get('status') if isinstance(payload, dict) else None}")
    data = payload.get("data") or {}
    meta = {"page_url": url, "content_code": code, "api_data_type": data.get("type"),
            "can_access": data.get("canAccess"), "wt_script_sha256": wt_sha,
            "account_http_status": st, "contents_http_status": st}
    entry = None
    if data.get("type") == "file" and data.get("link"):
        entry = data
    elif data.get("type") == "folder":
        kids = [c for c in (data.get("children") or {}).values() if isinstance(c, dict) and c.get("type") == "file"]
        meta["folder_file_count"] = len(kids)
        meta["folder_children"] = [{"name": c.get("name"), "size": c.get("size"), "md5": c.get("md5"), "id": c.get("id")} for c in kids]
        if len(kids) == 1:
            entry = kids[0]
    if not entry:
        raise SystemExit(f"share does not resolve to exactly one file: {json.dumps(meta)[:400]}")
    meta["file"] = {"id": entry.get("id"), "name": entry.get("name"), "size": entry.get("size"),
                    "md5": entry.get("md5"), "servers": entry.get("servers"),
                    "download_link_host": urllib.parse.urlsplit(entry.get("link") or "").netloc}
    return token, entry, meta


def download(link, token, dest, declared_size=None, timeout=120.0):
    dest = Path(dest); part = dest.with_name(dest.name + ".part")
    headers = {"User-Agent": UA, "Accept": "*/*", "Cookie": f"accountToken={token}"}
    offset = part.stat().st_size if part.exists() else 0
    if offset:
        headers["Range"] = f"bytes={offset}-"
    req = urllib.request.Request(link, headers=headers, method="GET")
    t0 = time.time(); sha = hashlib.sha256(); md5 = hashlib.md5(); total = 0
    with urllib.request.urlopen(req, timeout=timeout) as r:
        status = r.status
        cd = r.headers.get("Content-Disposition"); final_host = urllib.parse.urlsplit(r.geturl()).netloc
        mode = "ab" if (offset and status == 206) else "wb"
        if mode == "wb":
            offset = 0
        with open(part, mode) as f:
            while True:
                b = r.read(8 * 1024 * 1024)
                if not b:
                    break
                f.write(b); sha.update(b); md5.update(b); total += len(b)
    # hash the complete part file (covers resumed prefix too)
    h2 = hashlib.sha256(); m2 = hashlib.md5(); n = 0
    with open(part, "rb") as f:
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b:
                break
            h2.update(b); m2.update(b); n += len(b)
    if dest.exists():
        dest.unlink()
    part.rename(dest)
    return {"http_status": status, "final_host": final_host, "content_disposition": cd,
            "bytes": n, "sha256": h2.hexdigest(), "md5": m2.hexdigest(),
            "elapsed_seconds": round(time.time() - t0, 2), "dest": str(dest)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--dest", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--node", default="node")
    ap.add_argument("--resolve-only", action="store_true")
    a = ap.parse_args()
    token, entry, meta = resolve(a.url, a.work_dir, a.node)
    print(json.dumps(meta, indent=1))
    if a.resolve_only:
        Path(a.json_out).write_text(json.dumps(meta, indent=1), encoding="utf-8")
        return
    dl = download(entry["link"], token, a.dest, entry.get("size"))
    out = {"resolve": meta, "download": dl}
    Path(a.json_out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(dl, indent=1))
    if dl["bytes"] != entry.get("size"):
        print(f"SIZE MISMATCH {dl['bytes']} != {entry.get('size')}", file=sys.stderr); sys.exit(1)
    if dl["md5"] != entry.get("md5"):
        print(f"MD5 MISMATCH {dl['md5']} != {entry.get('md5')}", file=sys.stderr); sys.exit(1)


if __name__ == "__main__":
    main()
