#!/usr/bin/env python3
"""Background watcher for the 20-agent UE 5.8 #max rewrite wave (2026-12-26).

Polls windows-rdp runs / Tailscale IPs, SSHs each active agent to read
C:\\agent-kit\\.agent\\current-task.json + task-wave.txt + report presence,
logs progress to /var/jb/tmp/opencode/fleet/ue20-watch.log, syncs completed
workspaces (C:\\agent-kit -> /var/jb/tmp/opencode/fleet/agent-N/workspace),
and exits 0 once all 20 UE tasks are completed with non-empty reports.
Never modifies remote agents or task-progress files.
"""
import base64
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

REPO = "aminegold202-crypto/ios-mac-buildhost"
FLEET = "/var/jb/tmp/opencode/fleet"
LOG = os.path.join(FLEET, "ue20-watch.log")
STATE = os.path.join(FLEET, "ue20-watch-state.json")
RESULT = os.path.join(FLEET, "ue20-watch-result.json")
KEY = "/var/jb/var/mobile/.ssh/rdp_agent_ed25519"
GH = "/var/jb/usr/bin/gh" if os.path.exists("/var/jb/usr/bin/gh") else "gh"
SSH = "/var/jb/usr/bin/ssh"
SCP = "/var/jb/usr/bin/scp"
TAR = "/var/jb/usr/bin/tar"
INTERVAL = int(os.environ.get("UE20_WATCH_INTERVAL", "60"))
MAX_HOURS = float(os.environ.get("UE20_WATCH_HOURS", "10"))

os.makedirs(FLEET, exist_ok=True)


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a") as f:
            f.write(line + "\n")
    except Exception:
        pass


def run(cmd, timeout=40, tries=2):
    for _ in range(tries):
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            if p.returncode == 0:
                return p.stdout
        except Exception:
            pass
        time.sleep(1)
    return ""


def gh(*args, timeout=40):
    return run([GH, *args], timeout=timeout)


def active_runs():
    raw = gh("run", "list", "--repo", REPO, "--workflow", "windows-rdp.yml", "--limit", "60",
             "--json", "databaseId,status,conclusion,displayTitle,createdAt,updatedAt,url")
    try:
        runs = json.loads(raw) if raw.strip() else []
    except Exception:
        return None
    out = {}
    for r in runs:
        if r.get("status") not in ("queued", "in_progress", "waiting", "pending", "requested"):
            continue
        m = re.search(r"agent-([0-9]+)\b", r.get("displayTitle", ""))
        if m and 1 <= int(m.group(1)) <= 20:
            n = int(m.group(1))
            if n not in out or r.get("createdAt", "") > out[n].get("createdAt", ""):
                out[n] = r
    return out


def ip_for(rid):
    jid = gh("api", f"repos/{REPO}/actions/runs/{rid}/jobs", "--jq", ".jobs[0].id // empty").strip()
    if not jid:
        return ""
    out = gh("api", f"repos/{REPO}/check-runs/{jid}", "--jq",
             "(.output.title // \"\") + \" \" + (.output.summary // \"\")")
    m = re.search(r"100\.\d+\.\d+\.\d+", out)
    return m.group(0) if m else ""


PS = (
    "$ErrorActionPreference='SilentlyContinue'; $o=@{}; "
    "$t='C:\\agent-kit\\.agent\\current-task.json'; if(Test-Path $t){ try { $o.task=Get-Content -Raw $t|ConvertFrom-Json } catch {} }; "
    "$w='C:\\agent-kit\\.agent\\task-wave.txt'; if(Test-Path $w){ try { $o.wave=(Get-Content -Raw $w).Trim() } catch {} }; "
    "$s='C:\\agent-kit\\.agent\\session.json'; if(Test-Path $s){ try { $o.session=[string](Get-Content -Raw $s|ConvertFrom-Json).sessionId } catch {} }; "
    "$o.reportExists=$false; $o.reportSize=0; $o.reportMtime=''; "
    "if($o.task -and $o.task.report){ $rp=Join-Path 'C:\\agent-kit' ([string]$o.task.report); if(Test-Path -LiteralPath $rp){ $fi=Get-Item -LiteralPath $rp; $o.reportExists=($fi.Length -gt 0); $o.reportSize=$fi.Length; $o.reportMtime=$fi.LastWriteTimeUtc.ToString('o') } }; "
    "$o.ueFiles=0; $o.ueLines=0; Get-ChildItem 'C:\\agent-kit\\ue\\Source\\DrunkenGoddessUE' -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -in '.h','.cpp' } | ForEach-Object { $o.ueFiles=[int]$o.ueFiles+1 }; "
    "$l='C:\\ProgramData\\opencode\\quota-recovery.log'; $o.logTail=@(); if(Test-Path $l){ try { $o.logTail=@(Get-Content $l -Tail 40) } catch {} }; "
    "$o | ConvertTo-Json -Depth 6 -Compress"
)
PS_ENC = base64.b64encode(PS.encode("utf-16le")).decode()


def ssh_agent(ip, remote_cmd, timeout=25):
    cmd = [SSH, "-n", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=no",
           "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=8", "-o", "BatchMode=yes",
           "-p", "22", f"RDP@{ip}", remote_cmd]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.stdout
    except Exception:
        return ""


def probe(n, ip):
    if not ip:
        return n, {"err": "no address"}
    for _ in range(2):
        out = ssh_agent(ip, "powershell -NoProfile -EncodedCommand " + PS_ENC)
        for ln in (out or "").splitlines():
            ln = ln.strip()
            if ln.startswith("{") and ln.endswith("}"):
                try:
                    return n, json.loads(ln)
                except Exception:
                    pass
        time.sleep(2)
    return n, {"err": "ssh unreachable"}


def sync_agent(n, ip):
    if not ip:
        return False
    remote_tar = f"C:/ProgramData/opencode/sync-agent-{n}.tar"
    out = ssh_agent(ip, f"tar.exe -cf {remote_tar} -C C:/agent-kit . 2>&1", timeout=120)
    if "tar.exe" not in out and out is not None:
        # tar.exe generally prints nothing on success
        pass
    d = os.path.join(FLEET, f"agent-{n}")
    os.makedirs(d, exist_ok=True)
    local_tar = os.path.join(d, "sync.tar")
    try:
        p = subprocess.run([SCP, "-O", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=no",
                            "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=15", "-P", "22",
                            f"RDP@{ip}:{remote_tar}", local_tar], capture_output=True, text=True, timeout=180)
        if p.returncode != 0 or not os.path.exists(local_tar) or os.path.getsize(local_tar) < 100:
            log(f"agent-{n}: sync scp failed rc={p.returncode}: {(p.stderr or '').strip()[:120]}")
            return False
        ws = os.path.join(d, "workspace")
        os.makedirs(ws, exist_ok=True)
        subprocess.run([TAR, "-xf", local_tar, "-C", ws], capture_output=True, text=True, timeout=180)
        os.remove(local_tar)
        return True
    except Exception as e:
        log(f"agent-{n}: sync error {e}")
        return False


def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {"done": {}, "synced": {}, "first_seen": {}, "last": {}}


def save_state(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1, sort_keys=True)
    os.replace(tmp, STATE)


def main():
    t0 = time.time()
    st = load_state()
    log("UE20 watcher started (interval=%ss, max_hours=%s)" % (INTERVAL, MAX_HOURS))
    while True:
        runs = active_runs()
        if runs is None:
            log("gh run list failed; retrying")
            time.sleep(INTERVAL)
            continue
        ips = {}
        if runs:
            with ThreadPoolExecutor(max_workers=min(10, len(runs))) as ex:
                futs = {ex.submit(ip_for, r["databaseId"]): n for n, r in runs.items()}
                for f, n in futs.items():
                    try:
                        ips[n] = f.result()
                    except Exception:
                        ips[n] = ""
        probes = {}
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = [ex.submit(probe, n, ips.get(n, "")) for n in sorted(runs)]
            for f in futs:
                try:
                    n, info = f.result()
                    probes[n] = info
                except Exception:
                    pass
        summary = []
        done_count = 0
        for n in range(1, 21):
            info = probes.get(n, {"err": "no active run"})
            st["last"][str(n)] = info
            if "first_seen" not in st:
                st["first_seen"] = {}
            if n in runs and str(n) not in st["first_seen"]:
                st["first_seen"][str(n)] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            t = info.get("task") if isinstance(info.get("task"), dict) else None
            unit = str(t.get("unit") or "") if t else ""
            status = str(t.get("status") or "") if t else ""
            wave = str(info.get("wave") or "")
            rep = bool(info.get("reportExists"))
            tail = "\n".join(info.get("logTail") or [])
            fresh_max = ("model=opencode/deepseek-v4.1-flash-free#max" in tail) or ("forcing fresh #max session" in tail)
            synced = False
            if t and status == "completed" and rep and unit.startswith("UE"):
                done_count += 1
                if not st["synced"].get(str(n)):
                    synced = sync_agent(n, ips.get(n, ""))
                    if synced:
                        st["synced"][str(n)] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                        log(f"agent-{n}: synced completed workspace ({unit})")
            elif t and status == "completed" and rep and unit and not unit.startswith("UE"):
                done_count += 0  # wrong unit (old wave) -> alert
            summary.append({
                "agent": n, "run": runs.get(n, {}).get("databaseId"), "ip": ips.get(n, ""),
                "unit": unit, "status": status, "report": rep, "reportSize": info.get("reportSize", 0),
                "wave": wave, "freshMaxLog": fresh_max, "ueFiles": info.get("ueFiles", 0),
                "err": info.get("err", ""), "synced": bool(st["synced"].get(str(n))) or synced,
            })
        st["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        st["done_count"] = done_count
        save_state(st)
        # compact log line
        parts = []
        for s in summary:
            if s["err"]:
                parts.append(f"a{s['agent']}:{s['err']}")
            else:
                stt = "done" if (s["status"] == "completed" and s["report"] and s["unit"].startswith("UE")) else (s["status"] or "?")
                parts.append(f"a{s['agent']}:{s['unit'] or '?'}/{stt}" + (f"/rep{s['reportSize']}B" if s["report"] else ""))
        log(f"active={len(runs)}/20 done={done_count}/20 | " + " ".join(parts))
        if done_count == 20:
            res = {"status": "ALL_DONE", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "summary": summary}
            with open(RESULT, "w") as f:
                json.dump(res, f, indent=1)
            log("ALL 20 UE TASKS COMPLETED WITH REPORTS -> " + RESULT)
            return 0
        if time.time() - t0 > MAX_HOURS * 3600:
            with open(RESULT, "w") as f:
                json.dump({"status": "TIMEOUT", "done_count": done_count, "summary": summary}, f, indent=1)
            log(f"watcher timeout at {done_count}/20")
            return 2
        time.sleep(INTERVAL)


if __name__ == "__main__":
    sys.exit(main())
