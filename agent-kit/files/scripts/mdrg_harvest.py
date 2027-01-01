#!/var/jb/usr/bin/python3
"""Harvest a fleet-2 agent's latest checkpoint from the `agent-state` release.

Usage: mdrg_harvest.py [--with-db] <agent-number> [<agent-number> ...]

Downloads the latest state-agent-<N>-<ts>.json manifest and every part tarball
it references into /var/jb/tmp/opencode/fleet2/agent-<N>/final, then
reconstructs /var/jb/tmp/opencode/fleet2/agent-<N>/workspace by extracting parts
in chronological order and verifies manifest hashes.
"""
import hashlib
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

REPO = "aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS"
TOKEN_FILE = Path("/var/jb/tmp/opencode/gh_tokens/aminegold1970-bot.token")
FLEET_DIR = Path("/var/jb/tmp/opencode/fleet2")
GH = "/var/jb/usr/bin/gh" if os.path.exists("/var/jb/usr/bin/gh") else "gh"


def gh_env():
    env = os.environ.copy()
    env["GH_TOKEN"] = TOKEN_FILE.read_text().strip()
    return env


def gh(*args, cwd=None, retries=4):
    last = ""
    for attempt in range(retries):
        p = subprocess.run([GH, *args], capture_output=True, text=True, env=gh_env(), cwd=cwd)
        if p.returncode == 0:
            return p.stdout
        last = p.stderr.strip()
        if "connection reset" not in last.lower() and "timeout" not in last.lower() and "eof" not in last.lower():
            break
    raise RuntimeError(f"gh {' '.join(args)} failed: {last}")


def list_assets():
    out = gh("release", "view", "agent-state", "--repo", REPO, "--json", "assets")
    return json.loads(out)["assets"]


def main():
    args = sys.argv[1:]
    with_db = False
    if "--with-db" in args:
        with_db = True
        args.remove("--with-db")
    agents = [int(a) for a in args]
    if not agents:
        print("usage: mdrg_harvest.py [--with-db] <agent-number> ...", file=sys.stderr)
        return 2
    assets = list_assets()
    by_name = {a["name"]: a for a in assets}
    for n in agents:
        agent = f"agent-{n}"
        manifests = sorted(a["name"] for a in assets if a["name"].startswith(f"state-{agent}-") and a["name"].endswith(".json"))
        if not manifests:
            print(f"{agent}: no checkpoint manifest")
            continue
        latest = manifests[-1]
        final_dir = FLEET_DIR / agent / "final"
        final_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = final_dir / latest
        if not manifest_path.exists():
            gh("release", "download", "agent-state", "--repo", REPO, "--pattern", latest, "--dir", str(final_dir), "--clobber")
        manifest = json.loads(manifest_path.read_text())
        parts = sorted(set(v["part"] for v in manifest.get("files", {}).values()))
        missing = [p for p in parts if p not in by_name]
        if missing:
            print(f"{agent}: manifest {latest} references missing part(s): {missing}")
            continue
        for p in parts:
            dst = final_dir / p
            if not dst.exists() or dst.stat().st_size != by_name[p]["size"]:
                gh("release", "download", "agent-state", "--repo", REPO, "--pattern", p, "--dir", str(final_dir), "--clobber")
        ws = FLEET_DIR / agent / "workspace"
        ws.mkdir(parents=True, exist_ok=True)
        for p in parts:
            with tarfile.open(final_dir / p, "r:gz") as t:
                members = t.getmembers()
                for m in members:
                    if not with_db and m.name.startswith("state/"):
                        continue
                    t.extract(m, ws)
        # verify all manifest file hashes
        bad = []
        for rel, meta in manifest.get("files", {}).items():
            if not with_db and rel.startswith("state/"):
                continue
            fp = ws / rel
            if not fp.exists():
                bad.append((rel, "missing"))
                continue
            h = hashlib.sha256(fp.read_bytes()).hexdigest()
            if h != meta.get("sha256"):
                bad.append((rel, "sha256"))
        report = None
        taskp = ws / "workspace/.agent/current-task.json"
        if taskp.exists():
            try:
                task = json.loads(taskp.read_text(encoding="utf-8-sig"))
                report = task.get("report")
            except Exception:
                pass
        print(f"{agent}: latest={latest} parts={len(parts)} files={len(manifest.get('files', {}))} bad={bad if bad else 'none'} report={report} workspace={ws}")


if __name__ == "__main__":
    raise SystemExit(main())
