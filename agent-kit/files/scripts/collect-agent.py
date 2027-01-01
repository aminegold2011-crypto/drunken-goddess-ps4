#!/usr/bin/env python3
"""Collect changed-output snapshot from wave agents into local staging.

Usage: collect-agent.py <agent-number> [<agent-number> ...] [--all]

Resolves the newest active (or most recent) windows-rdp run with a published IP for each
agent, zips Sources/tools/native tools/context/reports/root build files on the host, scps
the zip to /var/jb/tmp/opencode/wave2/raw/agent-<n>.zip and extracts it to
/var/jb/tmp/opencode/wave2/agents/agent-<n>/.
"""
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

KEY = "/var/jb/var/mobile/.ssh/rdp_agent_ed25519"
SSH = "/var/jb/usr/bin/ssh"
SCP = "/var/jb/usr/bin/scp"
REPO = "aminegold202-crypto/ios-mac-buildhost"
OUT_ROOT = Path("/var/jb/tmp/opencode/wave2")


def run(cmd, timeout=90):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def agent_ip(n):
    r = run(["gh", "run", "list", "--repo", REPO, "--workflow", "windows-rdp.yml",
             "--limit", "80", "--json", "databaseId,status,displayTitle,createdAt"])
    runs = [x for x in json.loads(r.stdout or "[]")
            if re.search(r"agent-%d\b" % n, x.get("displayTitle", ""))]
    runs.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    for x in runs:
        rid = x["databaseId"]
        j = run(["gh", "api", f"repos/{REPO}/actions/runs/{rid}/jobs", "--jq", ".jobs[0].id // empty"]).stdout.strip()
        if not j:
            continue
        out = run(["gh", "api", f"repos/{REPO}/check-runs/{j}", "--jq",
                   '(.output.title // "") + " " + (.output.summary // "")']).stdout
        m = re.search(r"100\.\d+\.\d+\.\d+", out)
        if m:
            return n, rid, x.get("status"), m.group(0)
    return n, None, None, None


def ps(ip, script, timeout=120):
    import base64
    full = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $OutputEncoding = [System.Text.Encoding]::UTF8; " + script
    enc = base64.b64encode(full.encode("utf-16le")).decode("ascii")
    return run([SSH, "-n", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=no",
                "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=10", "-o", "BatchMode=yes",
                "-p", "22", f"RDP@{ip}", "powershell", "-NoProfile", "-EncodedCommand", enc], timeout=timeout)


def collect(n):
    n, rid, status, ip = agent_ip(n)
    if not ip:
        return n, "NO IP/runs", None
    remote = f"C:/ProgramData/opencode/collect-{n}.zip"
    rps = (
        f"$ErrorActionPreference='SilentlyContinue'; Set-Location 'C:\\dg-w31-a{n}'; "
        "$items=@('Sources','context','native\\tools','native\\Info.plist','native\\build.sh','native\\package.sh','native\\build_layout.py','native\\Resources\\icon','X*.md','W*.md','T01*.md','Info.plist','build.sh','package.sh','build_layout.py','SESSION_CONTEXT.md'); "
        "$sel=@(); foreach($i in $items){ $g=Get-Item -Path $i -ErrorAction SilentlyContinue; if($g){ $sel+=$g } }; "
        "if($sel.Count -eq 0){ Write-Output 'NOTHING'; exit 2 }; "
        f"Remove-Item -LiteralPath 'C:\\ProgramData\\opencode\\collect-{n}.zip' -Force -ErrorAction SilentlyContinue; "
        f"Compress-Archive -Path $sel.FullName -DestinationPath 'C:\\ProgramData\\opencode\\collect-{n}.zip' -Force -ErrorAction Stop; "
        f"$f=Get-Item 'C:\\ProgramData\\opencode\\collect-{n}.zip'; Write-Output ('ZIP|'+$f.Length)"
    )
    try:
        r = ps(ip, rps, timeout=150)
        out = r.stdout.strip()
        if "ZIP|" not in out:
            return n, f"ps failed rc={r.returncode}: {out[-160:]} {r.stderr[-120:]}", None
        raw = OUT_ROOT / "raw"
        raw.mkdir(parents=True, exist_ok=True)
        local = raw / f"agent-{n}.zip"
        scp = run([SCP, "-O", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=no",
                   "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=15", "-P", "22",
                   f"RDP@{ip}:{remote}", str(local)], timeout=180)
        if scp.returncode != 0 or not local.exists():
            return n, f"scp failed rc={scp.returncode}: {scp.stderr[-160:]}", None
        dest = OUT_ROOT / "agents" / f"agent-{n}"
        if dest.exists():
            import shutil
            shutil.rmtree(dest)
        dest.mkdir(parents=True, exist_ok=True)
        names = []
        with zipfile.ZipFile(local) as z:
            for info in z.infolist():
                nm = info.filename.replace("\\", "/").lstrip("/")
                if not nm or nm.startswith("../") or "/../" in nm:
                    continue
                if info.is_dir():
                    (dest / nm).mkdir(parents=True, exist_ok=True)
                    continue
                (dest / nm).parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src_f, open(dest / nm, "wb") as out_f:
                    out_f.write(src_f.read())
                names.append(nm)
        return n, f"run {rid} ({status}) ip {ip} zip {local.stat().st_size} B, {len(names)} entries", dest
    except Exception as e:
        return n, f"EXC {type(e).__name__}: {e}", None


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    if args[0] == "--all":
        nums = list(range(1, 21))
    else:
        nums = [int(x) for x in args]
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for n, msg, dest in sorted(ex.map(collect, nums)):
            print(f"agent-{n}: {msg}" + (f" -> {dest}" if dest else ""))


if __name__ == "__main__":
    main()
