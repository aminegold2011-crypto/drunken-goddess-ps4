#!/usr/bin/env python3
"""Watch the 13 dedicated Windows RDP agents for their G-package completion.

Exits (so the OpenCode background shell notifies the session) when:
  - all 13 expected G packages are completed with non-empty reports
  - all 13 reports are present but watchdog completion remains pending
  - an agent is assigned the wrong unit
  - an expected agent has no active run / unreachable runner for too long
  - global timeout expires

Usage: watch-goddess-fleet.py [--once] [--interval N] [--timeout-hours H]
"""
import argparse
import base64
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

REPO = "aminegold202-crypto/ios-mac-buildhost"
WORKFLOW = "windows-rdp.yml"
KEY = "/var/jb/var/mobile/.ssh/rdp_agent_ed25519"
RESULT_PATH = "/var/jb/tmp/opencode/goddess-fleet-watch-result.json"
STATUS_PATH = "/var/jb/tmp/opencode/goddess-fleet-watch-state.json"
GH = shutil.which("gh") or "/var/jb/usr/bin/gh"
SSH = shutil.which("ssh") or "/var/jb/usr/bin/ssh"

EXPECTED = {
    1: ("G04", "G04_EVENT_SCRIPT_RUNTIME.md"),
    2: ("G01", "G01_AUDIO_FIDELITY.md"),
    3: ("G07", "G07_MATCH_ASSET_FIDELITY.md"),
    4: ("G06", "G06_META_SCREENS_SAVE.md"),
    5: ("G02", "G02_SEARCH_SCENE.md"),
    6: ("G10", "G10_TEXT_LOCALIZATION_FIDELITY.md"),
    7: ("G11", "G11_MENU_COMICS_GALLERY.md"),
    8: ("G12", "G12_PROGRESSION_MECHANICS.md"),
    9: ("G13", "G13_MATCH_HUD_FIDELITY.md"),
    10: ("G14", "G14_PLATFORM_INPUT_LIFECYCLE.md"),
    11: ("G05", "G05_ENDINGS_CREDITS.md"),
    12: ("G08", "G08_INTRO_3D_FIDELITY.md"),
    13: ("G03", "G03_SEARCH_RULES_UI.md"),
}

PS_CHECK = r'''$ErrorActionPreference="SilentlyContinue"
$c = Get-Content 'C:\agent-kit\.agent\current-task.json' -Raw | ConvertFrom-Json
$rp = Join-Path 'C:\agent-kit' ([string]$c.report)
$len = 0; $mtime = ""
if (Test-Path -LiteralPath $rp) {
  $fi = Get-Item -LiteralPath $rp
  $len = [int64]$fi.Length
  $mtime = $fi.LastWriteTimeUtc.ToString("o")
}
$q = @()
try { $q = @((Get-Content 'C:\agent-kit\.agent\queue.json' -Raw | ConvertFrom-Json).queue) } catch {}
$o = [ordered]@{
  unit = [string]$c.unit
  status = [string]$c.status
  report = [string]$c.report
  assignedAt = [string]$c.assignedAt
  completedAt = [string]$c.completedAt
  bytes = $len
  mtime = $mtime
  queue = ($q -join ",")
}
Write-Output ("STATE_JSON:" + ($o | ConvertTo-Json -Compress))
'''


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def run_cmd(args, timeout=30):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def list_active_runs():
    r = run_cmd([GH, "run", "list", "--repo", REPO, "--workflow", WORKFLOW,
                 "--limit", "50", "--json", "databaseId,status,displayTitle"], timeout=30)
    if r.returncode != 0:
        raise RuntimeError("gh run list failed: " + (r.stderr or r.stdout).strip()[:200])
    active = {}
    for x in json.loads(r.stdout or "[]"):
        if x.get("status") not in ("in_progress", "queued", "waiting", "pending", "requested"):
            continue
        m = re.search(r"agent-(\d+)\b", x.get("displayTitle", ""))
        if not m:
            continue
        n = int(m.group(1))
        if 1 <= n <= 13:
            rid = int(x["databaseId"])
            # keep newest/highest run id for an agent
            if n not in active or rid > active[n]:
                active[n] = rid
    return active


def ip_for_run(rid, cache):
    if rid in cache and cache[rid]:
        return cache[rid]
    r = run_cmd([GH, "api", f"repos/{REPO}/actions/runs/{rid}/jobs",
                 "--jq", ".jobs[0].id // empty"], timeout=25)
    jid = (r.stdout or "").strip()
    if not jid or not jid.isdigit():
        return ""
    r = run_cmd([GH, "api", f"repos/{REPO}/check-runs/{jid}",
                 "--jq", '(.output.title // "")'], timeout=25)
    m = re.search(r"100\.\d+\.\d+\.\d+", r.stdout or "")
    if m:
        cache[rid] = m.group(0)
        return cache[rid]
    return ""


def ssh_check(agent, ip):
    enc = base64.b64encode(PS_CHECK.encode("utf-16le")).decode()
    r = subprocess.run([
        SSH, "-n", "-i", KEY,
        "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=8",
        "-o", "BatchMode=yes", "-p", "22", f"RDP@{ip}",
        "powershell -NoProfile -EncodedCommand " + enc,
    ], capture_output=True, timeout=25)
    out = (r.stdout + b"\n" + r.stderr).decode("utf-8", "replace")
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("STATE_JSON:"):
            try:
                d = json.loads(line[len("STATE_JSON:"):])
                d["agent"] = agent
                d["ip"] = ip
                d["ok"] = True
                return d
            except Exception as e:
                return {"agent": agent, "ip": ip, "ok": False, "error": "json:" + str(e)[:120]}
    err = " | ".join(l.strip() for l in out.splitlines()
                     if l.strip() and not l.strip().startswith("<Objs")
                     and "Warning: Permanently" not in l and "CLIXML" not in l)
    return {"agent": agent, "ip": ip, "ok": False, "error": err[:160]}


def write_result(reason, states, extra=None):
    payload = {
        "reason": reason,
        "at": now_utc(),
        "states": states,
        "extra": extra or {},
    }
    os.makedirs(os.path.dirname(RESULT_PATH), exist_ok=True)
    with open(RESULT_PATH, "w") as f:
        json.dump(payload, f, indent=2)
    print("WATCH_RESULT " + json.dumps({"reason": reason, "extra": extra or {}}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--interval", type=int, default=40)
    ap.add_argument("--timeout-hours", type=float, default=10.0)
    ap.add_argument("--only", default="", help="comma-separated agent numbers to watch")
    args = ap.parse_args()
    global EXPECTED
    if args.only:
        keep = set(int(x) for x in args.only.split(",") if x.strip().isdigit())
        EXPECTED = {k: v for k, v in EXPECTED.items() if k in keep}

    started = time.time()
    deadline = started + args.timeout_hours * 3600
    ip_cache = {}
    no_active = {n: 0 for n in EXPECTED}
    no_ip_ready = {n: 0 for n in EXPECTED}
    ssh_fail = {n: 0 for n in EXPECTED}
    mismatch = {n: 0 for n in EXPECTED}
    done_since = {}
    all_reports_since = None

    while True:
        ts = now_utc()
        try:
            active = list_active_runs()
            gh_err = ""
        except Exception as e:
            active = {}
            gh_err = str(e)[:200]
        states = {}
        # Resolve IPs for active runs
        ips = {}
        for n, rid in active.items():
            if n not in EXPECTED:
                continue
            try:
                ip = ip_for_run(rid, ip_cache)
            except Exception as e:
                ip = ""
                gh_err = (gh_err + " ip:" + str(e)[:80]).strip()
            if ip:
                ips[n] = ip
        # Parallel SSH checks
        results = {}
        if ips:
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(ips)) as ex:
                futs = {ex.submit(ssh_check, n, ip): n for n, ip in ips.items()}
                for fut in concurrent.futures.as_completed(futs):
                    try:
                        res = fut.result()
                    except Exception as e:
                        res = {"agent": futs[fut], "ok": False, "error": "exc:" + str(e)[:140]}
                    results[res["agent"]] = res

        done_count = 0
        reports_present = 0
        for n, (exp_unit, exp_report) in EXPECTED.items():
            rid = active.get(n)
            st = {
                "agent": n,
                "expected_unit": exp_unit,
                "expected_report": exp_report,
                "active_run": rid,
                "ip": ips.get(n, ""),
                "ok": False,
                "unit": "",
                "status": "no_active_run" if not rid else "pending_ip",
                "bytes": 0,
                "done": False,
            }
            if rid and n in results:
                r = results[n]
                st.update({k: r.get(k) for k in ("ok", "unit", "status", "report", "assignedAt",
                                                  "completedAt", "bytes", "mtime", "queue", "ip") if k in r})
                if not r.get("ok"):
                    st["error"] = r.get("error", "")
            # Update counters
            if rid is None:
                if n not in done_since:
                    no_active[n] += 1
            else:
                no_active[n] = 0
                if n not in ips:
                    no_ip_ready[n] += 1
                else:
                    no_ip_ready[n] = 0
                    if not st["ok"]:
                        ssh_fail[n] += 1
                    else:
                        ssh_fail[n] = 0

            if st["ok"]:
                unit = (st.get("unit") or "").strip()
                status = (st.get("status") or "").strip().lower()
                b = int(st.get("bytes") or 0)
                if unit and unit != exp_unit:
                    mismatch[n] += 1
                else:
                    mismatch[n] = 0
                if unit == exp_unit and status == "completed" and b > 0:
                    if n not in done_since:
                        done_since[n] = time.time()
                    st["done"] = True
                    done_count += 1
                else:
                    done_since.pop(n, None)
                if unit == exp_unit and b > 0:
                    reports_present += 1
            states[n] = st

        snapshot = {
            "at": ts,
            "done": done_count,
            "reports_present": reports_present,
            "gh_error": gh_err,
            "active_runs": active,
            "states": states,
            "no_active": no_active,
            "no_ip_ready": no_ip_ready,
            "ssh_fail": ssh_fail,
            "mismatch": mismatch,
        }
        os.makedirs(os.path.dirname(STATUS_PATH), exist_ok=True)
        with open(STATUS_PATH + ".tmp", "w") as f:
            json.dump(snapshot, f, indent=2)
        os.replace(STATUS_PATH + ".tmp", STATUS_PATH)

        summary = []
        for n in sorted(EXPECTED):
            st = states.get(n, {})
            summary.append("%d:%s/%s/%s/%dB" % (n, st.get("unit", "?"), st.get("status", "?"),
                                               "done" if st.get("done") else "wait", st.get("bytes", 0)))
        print(f"[{ts}] done={done_count}/13 reports={reports_present}/13 | " + " ".join(summary), flush=True)

        if args.once:
            return 0

        # Exit conditions
        if done_count == len(EXPECTED):
            write_result("ALL_DONE", states)
            return 0

        if reports_present == len(EXPECTED):
            if all_reports_since is None:
                all_reports_since = time.time()
            elif time.time() - all_reports_since >= 240:
                write_result("ALL_REPORTS_PRESENT_STATUS_PENDING", states)
                return 0
        else:
            all_reports_since = None

        bad_mismatch = [n for n, v in mismatch.items() if v >= 2]
        if bad_mismatch:
            write_result("UNIT_MISMATCH", states, {"agents": bad_mismatch})
            return 0

        missing = [n for n in EXPECTED if n not in done_since and no_active[n] >= 3 and not gh_err]
        if missing:
            write_result("NO_ACTIVE_RUN", states, {"agents": missing})
            return 0

        unready = [n for n in EXPECTED if n not in done_since and no_ip_ready[n] >= 20 and not gh_err]
        if unready:
            write_result("NO_IP_PUBLISHED", states, {"agents": unready})
            return 0

        unreachable = [n for n in EXPECTED if n not in done_since and ssh_fail[n] >= 15 and not gh_err]
        if unreachable:
            write_result("SSH_UNREACHABLE", states, {"agents": unreachable})
            return 0

        if time.time() >= deadline:
            write_result("WATCH_TIMEOUT", states)
            return 0

        time.sleep(args.interval)


if __name__ == "__main__":
    sys.exit(main())
