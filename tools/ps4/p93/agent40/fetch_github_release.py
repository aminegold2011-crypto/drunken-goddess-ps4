#!/usr/bin/env python3
"""agent-40 p93 helper: independent download of a GitHub release's assets.

Downloads every asset of a release tag through the GitHub API (asset API URL
with ``Accept: application/octet-stream``), verifies the API-reported size and
``sha256:`` digest, writes release metadata + a download log next to (outside)
the output directory.  The token is read from an environment variable and never
printed or persisted.

Exit codes: 0 = all assets downloaded and verified; 3 = release/tag not found;
2 = verification/download failure; 1 = usage/IO error.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com"


def request_json(url: str, token: str | None) -> dict:
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "agent40-p93-audit/1",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    })
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_one(asset: dict, out_dir: Path, token: str | None, attempts: int = 4) -> dict:
    name = asset["name"]
    dest = out_dir / name
    want_size = asset.get("size")
    digest_field = asset.get("digest") or ""
    want_sha = digest_field.split(":", 1)[1].lower() if digest_field.lower().startswith("sha256:") else None
    last_err = ""
    for attempt in range(1, attempts + 1):
        try:
            tmp = dest.with_suffix(dest.suffix + ".part")
            h = hashlib.sha256()
            total = 0
            req = urllib.request.Request(asset["url"], headers={
                "Accept": "application/octet-stream",
                "User-Agent": "agent40-p93-audit/1",
                **({"Authorization": f"Bearer {token}"} if token else {}),
            })
            with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as fh:
                while True:
                    b = resp.read(1 << 20)
                    if not b:
                        break
                    fh.write(b)
                    h.update(b)
                    total += len(b)
            got = h.hexdigest()
            if want_size is not None and total != want_size:
                raise ValueError(f"size {total} != api {want_size}")
            if want_sha is not None and got != want_sha:
                raise ValueError(f"sha256 {got} != api {want_sha}")
            os.replace(tmp, dest)
            return {"name": name, "bytes": total, "sha256": got, "api_digest": digest_field,
                    "ok": True, "attempts": attempt}
        except Exception as exc:  # noqa: BLE001
            last_err = repr(exc)
            time.sleep(2 * attempt)
    return {"name": name, "ok": False, "error": last_err}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default="aminegold2011-crypto/drunken-goddess-ps4")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--log", required=True, help="JSON log/metadata path (must be outside out-dir)")
    ap.add_argument("--token-env", default="PROJECT_TOKEN")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--allow-empty", action="store_true")
    args = ap.parse_args(argv)
    token = os.environ.get(args.token_env)
    out_dir = Path(args.out_dir).resolve()
    log_path = Path(args.log).resolve()
    if log_path == out_dir or out_dir in log_path.parents:
        print("ERROR: --log must be outside --out-dir", file=sys.stderr)
        return 1
    try:
        rel = request_json(f"{API}/repos/{args.repo}/releases/tags/{args.tag}", token)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            print(f"NO_RELEASE tag={args.tag} repo={args.repo} http=404")
            return 3
        print(f"ERROR: GitHub API HTTP {exc.code}: {exc.reason}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: GitHub API call failed: {exc!r}", file=sys.stderr)
        return 2
    assets = rel.get("assets", [])
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "tag": args.tag, "repo": args.repo, "release_id": rel.get("id"),
        "target_commitish": rel.get("target_commitish"), "created_at": rel.get("created_at"),
        "published_at": rel.get("published_at"), "html_url": rel.get("html_url"),
        "asset_count": len(assets),
        "assets": [{"id": a.get("id"), "name": a.get("name"), "size": a.get("size"),
                    "digest": a.get("digest"), "browser_download_url": a.get("browser_download_url")}
                   for a in assets],
    }
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(download_one, a, out_dir, token) for a in assets]
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())
    results.sort(key=lambda r: r["name"])
    ok = [r for r in results if r["ok"]]
    fail = [r for r in results if not r["ok"]]
    total = sum(r["bytes"] for r in ok)
    log = {"generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "release": meta,
           "downloads": results, "ok": len(ok), "fail": len(fail), "total_bytes": total,
           "out_dir": str(out_dir)}
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(log, indent=1), encoding="utf-8")
    if fail or (not assets and not args.allow_empty):
        print(f"FAIL ok={len(ok)} fail={len(fail)} assets={len(assets)} -> {log_path}")
        for r in fail:
            print(f"  FAIL {r['name']}: {r.get('error')}")
        return 2
    print(f"DONE tag={args.tag} release_id={rel.get('id')} ok={len(ok)} fail={len(fail)} "
          f"assets={len(assets)} total_bytes={total} log={log_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
