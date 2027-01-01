#!/usr/bin/env python3
"""Run a PowerShell snippet on an agent RDP host over SSH.

Usage: fleet-ps.py <ip> <powershell script>            (prints stdout)
       fleet-ps.py --agent <n> <powershell script>     (resolves n to newest active run IP via gh)
"""
import base64
import json
import re
import subprocess
import sys

KEY = "/var/jb/var/mobile/.ssh/rdp_agent_ed25519"
SSH = "/var/jb/usr/bin/ssh"
REPO = "aminegold202-crypto/ios-mac-buildhost"


def active_ip(n):
    r = subprocess.run([
        "gh", "run", "list", "--repo", REPO, "--workflow", "windows-rdp.yml",
        "--limit", "60", "--json", "databaseId,status,displayTitle,createdAt"
    ], capture_output=True, text=True)
    runs = [x for x in json.loads(r.stdout or "[]")
            if x.get("status") in ("queued", "in_progress", "waiting", "pending", "requested")
            and re.search(r"agent-%d\b" % n, x.get("displayTitle", ""))]
    runs.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    for run in runs:
        rid = run["databaseId"]
        j = subprocess.run(["gh", "api", f"repos/{REPO}/actions/runs/{rid}/jobs",
                            "--jq", ".jobs[0].id // empty"], capture_output=True, text=True).stdout.strip()
        if not j:
            continue
        out = subprocess.run(["gh", "api", f"repos/{REPO}/check-runs/{j}",
                              "--jq", "(.output.title // \"\") + \" \" + (.output.summary // \"\")"],
                             capture_output=True, text=True).stdout
        m = re.search(r"100\.\d+\.\d+\.\d+", out)
        if m:
            return m.group(0)
    return None


def run_ps(ip, ps, timeout=40):
    ps = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $OutputEncoding = [System.Text.Encoding]::UTF8; " + ps
    enc = base64.b64encode((ps).encode("utf-16le")).decode("ascii")
    cmd = [SSH, "-n", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=no",
           "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=10", "-o", "BatchMode=yes",
           "-p", "22", f"RDP@{ip}", "powershell", "-NoProfile", "-EncodedCommand", enc]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return (p.returncode, p.stdout.decode("utf-8", "replace"),
                p.stderr.decode("utf-8", "replace"))
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    if args[0] == "--agent":
        ip = active_ip(int(args[1]))
        if not ip:
            print("no active address for agent", file=sys.stderr)
            sys.exit(1)
        ps = args[2]
    else:
        ip, ps = args[0], args[1]
    rc, out, err = run_ps(ip, ps)
    sys.stdout.write(out)
    if err.strip():
        sys.stderr.write(err)
    sys.exit(0 if rc == 0 else (rc if rc < 256 else 1))


if __name__ == "__main__":
    main()
