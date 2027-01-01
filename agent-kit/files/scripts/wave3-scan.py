#!/usr/bin/env python3
"""Scan latest agent-state checkpoints for wave-3 workspaces and diff vs canonical repo.

Usage:
  wave3-scan.py                 # summary table per agent (changed files, report size)
  wave3-scan.py --fetch N       # download+extract latest checkpoint for agent N
  wave3-scan.py --json          # machine-readable
"""
import base64
import concurrent.futures
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

REPO = "aminegold202-crypto/ios-mac-buildhost"
WAVE = Path("/var/jb/tmp/opencode/wave3")
MANI = WAVE / "manifests"
AGENTS = WAVE / "agents"
CANON = Path("/var/jb/tmp/opencode/live-buildhost/agent-kit")


def gh_token():
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()


def list_latest_assets():
    out = subprocess.run(
        ["gh", "api", f"repos/{REPO}/releases/tags/agent-state", "--paginate",
         "--jq", ".assets[] | {id,name,updated_at,size}"],
        capture_output=True, text=True).stdout
    assets = [json.loads(l) for l in out.splitlines() if l.strip()]
    latest = {}
    for a in assets:
        m = re.match(r"state-agent-(\d+)-(\d+)\.json$", a["name"])
        if not m:
            continue
        n = int(m.group(1))
        ts = int(m.group(2))
        if n not in latest or ts > latest[n][0]:
            latest[n] = (ts, a["name"], a["id"], a["updated_at"], a["size"])
    return latest


def fetch_manifest(item, tok):
    n, (ts, name, aid, upd, size) = item
    MANI.mkdir(parents=True, exist_ok=True)
    p = MANI / name
    if not p.exists():
        try:
            req = urllib.request.Request(
                f"https://api.github.com/repos/{REPO}/releases/assets/{aid}",
                headers={"Authorization": "Bearer " + tok, "Accept": "application/octet-stream"})
            p.write_bytes(urllib.request.urlopen(req, timeout=30).read())
        except Exception as e:
            print(f"warn: manifest fetch failed agent-{n}: {e}", file=sys.stderr)
            olds = sorted(MANI.glob(f"state-agent-{n}-*.json"), key=lambda x: int(x.stem.split("-")[-1]))
            if olds:
                return n, olds[-1], upd
            return n, None, upd
    return n, p, upd


def sha_file(p):
    try:
        return hashlib.sha256(open(p, "rb").read()).hexdigest()
    except Exception:
        return None


def canon_index():
    idx = {}
    if not CANON.exists():
        return idx
    for root, dirs, files in os.walk(CANON / "native"):
        dirs[:] = [d for d in dirs if d not in ("Resources", "reports", ".git")]
        for f in files:
            p = Path(root) / f
            rel = os.path.relpath(p, CANON / "native")
            idx["native/" + rel.replace(os.sep, "/")] = p
    for f in ("SESSION_CONTEXT.md",):
        p = CANON / f
        if p.exists():
            idx[f] = p
    return idx


def fetch_checkpoint(n, ts, tok, manifest_path):
    """Download all checkpoint parts referenced by the manifest and extract workspace files."""
    AGENTS.mkdir(parents=True, exist_ok=True)
    parts_dir = AGENTS / f"agent-{n}" / "parts"
    parts_dir.mkdir(parents=True, exist_ok=True)
    out_dir = AGENTS / f"agent-{n}"
    j = json.load(open(manifest_path, encoding="utf-8-sig"))
    files = j.get("files", {})
    need_parts = {}
    for k, v in files.items():
        if not k.startswith("workspace/"):
            continue
        need_parts.setdefault(v.get("part"), []).append(k)
    out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
    tok = out.stdout.strip() or tok
    rel_list = subprocess.run(
        ["gh", "api", f"repos/{REPO}/releases/tags/agent-state", "--paginate",
         "--jq", ".assets[] | {name,id}"], capture_output=True, text=True).stdout
    ids = {}
    for line in rel_list.splitlines():
        if line.strip():
            a = json.loads(line)
            ids[a["name"]] = a["id"]
    def part_ts(name):
        m = re.search(r"-(\d+)-p\d+\.tgz$", name or "")
        return int(m.group(1)) if m else 0
    for part in sorted(need_parts, key=part_ts):
        members = need_parts[part]
        pp = parts_dir / part
        if not pp.exists():
            aid = ids.get(part)
            if not aid:
                print("missing asset", part, file=sys.stderr)
                continue
            req = urllib.request.Request(
                f"https://api.github.com/repos/{REPO}/releases/assets/{aid}",
                headers={"Authorization": "Bearer " + tok, "Accept": "application/octet-stream"})
            pp.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        with tarfile.open(pp, "r:gz") as t:
            names = set(t.getnames())
            wanted = [m for m in members if m in names]
            if wanted:
                t.extractall(out_dir, members=[t.getmember(m) for m in wanted])
    return out_dir


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--fetch":
        n = int(sys.argv[2])
        tok = gh_token()
        latest = list_latest_assets()
        if n not in latest:
            print("no asset for agent", n)
            return 1
        ts = latest[n][0]
        mpath = MANI / latest[n][1]
        if not mpath.exists():
            n2, mpath, _ = fetch_manifest((n, latest[n]), tok)
        d = fetch_checkpoint(n, ts, tok, mpath)
        print("fetched", n, ts, "->", d)
        return 0

    tok = gh_token()
    latest = list_latest_assets()
    idx = canon_index()
    canon_sha = {k: sha_file(v) for k, v in idx.items()}

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        fetched = list(ex.map(lambda it: fetch_manifest(it, tok), sorted(latest.items())))

    rows = []
    for n, p, upd in fetched:
        if p is None:
            continue
        j = json.load(open(p, encoding="utf-8-sig"))
        files = j.get("files", {})
        changed = []
        reports = []
        for k, v in files.items():
            if not k.startswith("workspace/"):
                continue
            rel = k[len("workspace/"):]
            if rel.startswith(".agent/") or rel.startswith("opencode"):
                continue
            if rel.count("/") == 0 and rel.startswith("X") and rel.endswith(".md"):
                reports.append((rel, v.get("size", 0)))
                continue
            key = rel if rel.startswith(("native/",)) else "native/" + rel
            if rel == "SESSION_CONTEXT.md":
                key = rel
            cs = canon_sha.get(key)
            if cs is None:
                # new file not in canonical
                if rel.startswith(("Sources/", "tools/", "native/")) or rel in ("Info.plist", "build.sh", "package.sh", "build_layout.py"):
                    changed.append((rel, v.get("size", 0), "new"))
            elif v.get("sha256") != cs:
                changed.append((rel, v.get("size", 0), "mod"))
        rows.append({
            "agent": n, "updated": upd, "ts": latest[n][0],
            "unit": j.get("unit"), "reports": reports, "changed": changed,
        })
    if "--json" in sys.argv:
        print(json.dumps(rows, indent=1))
        return 0
    print(f"wave-3 scan {len(rows)} agents @ latest checkpoints")
    for r in rows:
        rep = ", ".join(f"{k}:{s}" for k, s in r["reports"]) or "-"
        ch = ", ".join(f"{k}({t})" for k, _, t in r["changed"][:8])
        if len(r["changed"]) > 8:
            ch += f" +{len(r['changed'])-8}"
        print(f"agent-{r['agent']:>2} {r['unit'] or '?':<4} {r['updated']}: rep[{rep}] chg[{ch or '-'}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
