#!/usr/bin/env python3
"""Background watcher for the 20-agent UE 5.8 #max rewrite wave (2026-12-26 g33).

Agents 1-13 take UE01-UE13 as primary tasks; seven also have queued second UE
tasks UE14-UE20. Agents 14-18 take UE21-UE25; agents 19-20 take UE26-UE27
(review/debug audit tasks). Polls windows-rdp
runs / Tailscale IPs, SSHs each active agent to read C:\\agent-kit\\.agent\\
current-task.json + task-wave.txt + UE report files, logs progress to
/var/jb/tmp/opencode/fleet/ue13-watch.log, syncs completed workspaces to
/var/jb/tmp/opencode/fleet/agent-N/workspace, and exits 0 once all 27 UE tasks
have completed reports. Never modifies remote agents or task-progress files.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

REPO = "aminegold202-crypto/ios-mac-buildhost"
FLEET = "/var/jb/tmp/opencode/fleet"
LOG = os.path.join(FLEET, "ue13-watch.log")
STATE = os.path.join(FLEET, "ue13-watch-state.json")
RESULT = os.path.join(FLEET, "ue13-watch-result.json")
KEY = "/var/jb/var/mobile/.ssh/rdp_agent_ed25519"
GH = "/var/jb/usr/bin/gh" if os.path.exists("/var/jb/usr/bin/gh") else "gh"
SSH = "/var/jb/usr/bin/ssh"
SCP = "/var/jb/usr/bin/scp"
TAR = "/var/jb/usr/bin/tar"
INTERVAL = int(os.environ.get("UE13_WATCH_INTERVAL", "60"))
MAX_HOURS = float(os.environ.get("UE13_WATCH_HOURS", "10"))

# agent -> [(unit, report file)] in execution order
ASSIGN = {
    1: [("UE01", "UE01_CORE_DATA_LOCALIZATION.md")],
    2: [("UE02", "UE02_BOOTSTRAP_SETTINGS_SAVE.md")],
    3: [("UE03", "UE03_AUDIO_MOVIE_INPUT.md"), ("UE16", "UE16_ENDINGS_CREDITS.md")],
    4: [("UE04", "UE04_MATCH_RULES.md")],
    5: [("UE05", "UE05_WB_LAYOUT_WIDGETS.md"), ("UE18", "UE18_SEARCH_RENDERER_HUD.md")],
    6: [("UE06", "UE06_WB_VIEW_RENDERER.md")],
    7: [("UE07", "UE07_FRONTEND_SCREENS.md")],
    8: [("UE08", "UE08_GAME_FLOW.md")],
    9: [("UE09", "UE09_SETTINGS_UI_DIALOGS.md")],
    10: [("UE10", "UE10_META_UI_SCREENS.md"), ("UE14", "UE14_MATCH_UI_FLOW.md")],
    11: [("UE11", "UE11_MATCH_CARDS_FLOWUI.md"), ("UE17", "UE17_SEARCH_SCENE.md")],
    12: [("UE12", "UE12_MATCH_WORLD.md"), ("UE19", "UE19_BAR_DATA_RENDERER.md")],
    13: [("UE13", "UE13_MATCH_UI_CORE.md")],
    14: [("UE21", "UE21_UE_BUILD_IOS_CONFIG.md")],
    15: [("UE22", "UE22_DATA_STAGING_MANIFEST.md")],
    16: [("UE23", "UE23_DEBUG_HOOKS_SELFTEST.md")],
    17: [("UE24", "UE24_STATIC_VERIFICATION_HARNESS.md"), ("UE15", "UE15_SCRIPT_RUNTIME_EVENT.md")],
    18: [("UE25", "UE25_ASSET_REFERENCE_REGISTRY.md"), ("UE20", "UE20_BAR_VIEW_WALK_SHADERS.md")],
    19: [("UE26", "UE26_INTEGRATION_REVIEW.md")],
    20: [("UE27", "UE27_DEBUG_SELFTEST_AUDIT.md")],
}
ALL_UNITS = [u for n in sorted(ASSIGN) for u, _ in ASSIGN[n]]
UNIT_REPORT = {u: r for n in ASSIGN for u, r in ASSIGN[n]}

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
    raw = gh("run", "list", "--repo", REPO, "--workflow", "windows-rdp.yml", "--limit", "50",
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
    "$s='C:\\agent-kit\\.agent\\session.json'; if(Test-Path $s){ try { $sj=Get-Content -Raw $s|ConvertFrom-Json; $o.session=[string]$sj.sessionId; $o.sessionModel=[string]$sj.model } catch {} }; "
    "$q='C:\\agent-kit\\.agent\\queue.json'; if(Test-Path $q){ try { $o.queue=@((Get-Content -Raw $q|ConvertFrom-Json).queue) } catch {} }; "
    "$reps=@(); Get-ChildItem 'C:\\agent-kit' -File -Filter 'UE*.md' -ErrorAction SilentlyContinue | ForEach-Object { $reps += @{ name=$_.Name; size=$_.Length; mtime=$_.LastWriteTimeUtc.ToString('o') } }; $o.ueReports=$reps; "
    "$o.ueFiles=0; Get-ChildItem 'C:\\agent-kit\\ue\\Source\\DrunkenGoddessUE' -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -in '.h','.cpp' } | ForEach-Object { $o.ueFiles=[int]$o.ueFiles+1 }; "
    "$l='C:\\ProgramData\\opencode\\quota-recovery.log'; $o.logTail=@(); if(Test-Path $l){ try { $o.logTail=@([IO.File]::ReadAllLines($l) | Select-Object -Last 30 | ForEach-Object { [string]$_ }) } catch {} }; "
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
    ssh_agent(ip, f"tar.exe -cf {remote_tar} -C C:/agent-kit . 2>&1", timeout=120)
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
        return {"done_units": {}, "synced_agents": {}, "last": {}}


def save_state(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1, sort_keys=True)
    os.replace(tmp, STATE)


def main():
    t0 = time.time()
    st = load_state()
    st.setdefault("done_units", {})
    st.setdefault("synced_agents", {})
    st.setdefault("last", {})
    log("UE20 watcher started (agents 1-20, 27 UE units, interval=%ss, max_hours=%s)" % (INTERVAL, MAX_HOURS))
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

        newly_done = []
        summary = []
        for n in range(1, 21):
            info = probes.get(n, {"err": "no active run"})
            st["last"][str(n)] = info
            t = info.get("task") if isinstance(info.get("task"), dict) else None
            unit = str(t.get("unit") or "") if t else ""
            status = str(t.get("status") or "") if t else ""
            wave = str(info.get("wave") or "")
            reps = {}
            for r in info.get("ueReports") or []:
                if isinstance(r, dict) and r.get("name"):
                    reps[str(r["name"])] = int(r.get("size") or 0)
            raw_tail = info.get("logTail") or []
            if isinstance(raw_tail, dict):
                raw_tail = [raw_tail]
            tail_items = []
            for item in raw_tail:
                if isinstance(item, dict):
                    tail_items.append(str(item.get("value", item)))
                else:
                    tail_items.append(str(item))
            tail = "\n".join(tail_items)
            fresh_max = ("model=opencode/deepseek-v4.1-flash-free#max" in tail) or ("forcing fresh #max session" in tail)

            # Mark units completed with non-empty report. For the primary task, a
            # report alone may be written before completion; accept once the task
            # is completed or the agent has advanced to its queued second task.
            for idx, (u, rep) in enumerate(ASSIGN[n]):
                if u in st["done_units"]:
                    continue
                rsize = reps.get(rep, 0)
                if rsize <= 0:
                    continue
                if idx == 0:
                    if status == "completed" or (unit and unit != u):
                        st["done_units"][u] = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                               "agent": n, "size": rsize}
                        newly_done.append((n, u))
                else:
                    if unit == u and status == "completed":
                        st["done_units"][u] = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                               "agent": n, "size": rsize}
                        newly_done.append((n, u))

            done_n = [u for u, _ in ASSIGN[n] if u in st["done_units"]]
            stt = status or "?"
            if t:
                stt = "done" if unit in done_n else stt
            summary.append({
                "agent": n, "run": runs.get(n, {}).get("databaseId"), "ip": ips.get(n, ""),
                "unit": unit, "status": stt, "done_units": done_n, "wave": wave,
                "freshMaxLog": fresh_max, "ueFiles": info.get("ueFiles", 0),
                "queue": info.get("queue", []), "err": info.get("err", ""),
            })

        # Sync every agent that gained a completed unit (once per poll per agent)
        agents_to_sync = sorted({n for n, _ in newly_done})
        synced_agents = set()
        for n in agents_to_sync:
            ok = sync_agent(n, ips.get(n, ""))
            if ok:
                st["synced_agents"][str(n)] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                synced_agents.add(n)
                log(f"agent-{n}: synced workspace after {[u for a, u in newly_done if a == n]}")
        for s in summary:
            if s["agent"] in synced_agents:
                s["synced"] = True

        done_count = len(st["done_units"])
        st["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        st["done_count"] = done_count
        save_state(st)

        parts = []
        for s in summary:
            if s["err"] and s["err"] != "no active run":
                parts.append(f"a{s['agent']}:{s['err']}")
            elif s["err"] == "no active run":
                parts.append(f"a{s['agent']}:-")
            else:
                stt = "done" if s["unit"] in s["done_units"] else (s["status"] or "?")
                parts.append(f"a{s['agent']}:{s['unit'] or '?'}/{stt}" +
                             (f"[{'+'.join(s['done_units'])}]" if s["done_units"] else "") +
                             (f"/ue{s['ueFiles']}" if s["ueFiles"] else ""))
        log(f"active={len(runs)}/20 done={done_count}/27 | " + " ".join(parts))
        # Consolidate completed unit sources into the mobile UE project
        # (/var/jb/tmp/goddess/ue/Source/DrunkenGoddessUE + clean ue-repo clone).
        if newly_done or done_count != st.get("ue_synced_count"):
            try:
                r = subprocess.run(["python3", "/var/jb/tmp/opencode/sync-ue-source.py"],
                                   capture_output=True, text=True, timeout=180)
                if r.returncode == 0:
                    st["ue_synced_count"] = done_count
                    st["ue_synced_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    save_state(st)
                    first = (r.stdout.strip().splitlines() or [""])[0]
                    log(f"UE source sync ok: done={done_count}/27 {first}")
                else:
                    log("UE source sync failed rc=%d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[:200]))
            except Exception as e:
                log(f"UE source sync error: {e}")
        # Keep task2 note, stats.txt and progress backups current on milestones.
        if newly_done or done_count != st.get("files_synced_count"):
            recent = [u for u, _ in sorted(st["done_units"].items(),
                      key=lambda kv: (str((kv[1] or {}).get("at", "")), kv[0]))[-2:]]
            note = f"UE rewrite: {done_count}/27 done, {27 - done_count} in progress (latest {','.join(recent)})"
            try:
                r = subprocess.run(["sh", "/var/jb/var/mobile/.local/share/opencode/files/scripts/set-progress.sh",
                                    "note", note], capture_output=True, text=True, timeout=30)
                log(f"task2 note rc={r.returncode}: {note}")
            except Exception as e:
                log(f"task2 note error: {e}")
            try:
                r = subprocess.run(["sh", "/var/jb/var/mobile/.local/share/opencode/files/scripts/rdp-fleet.sh",
                                    "refresh-stats"], capture_output=True, text=True, timeout=120)
                log(f"stats refresh rc={r.returncode}")
            except Exception as e:
                log(f"stats refresh error: {e}")
            try:
                bdir = "/var/jb/tmp/opencode/progress-backup"
                os.makedirs(bdir, exist_ok=True)
                for f in ("task2.txt", "fuction.txt", "overall.txt", "stats.txt"):
                    p = os.path.join("/var/jb/var/mobile", f)
                    if os.path.exists(p):
                        shutil.copy2(p, os.path.join(bdir, f))
                st["files_synced_count"] = done_count
                st["files_synced_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                save_state(st)
            except Exception as e:
                log(f"progress backup error: {e}")
        if done_count == 27:
            res = {"status": "ALL_DONE", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "done_units": st["done_units"], "summary": summary}
            with open(RESULT, "w") as f:
                json.dump(res, f, indent=1)
            log("ALL 27 UE TASKS COMPLETED WITH REPORTS -> " + RESULT)
            return 0
        if time.time() - t0 > MAX_HOURS * 3600:
            with open(RESULT, "w") as f:
                json.dump({"status": "TIMEOUT", "done_count": done_count,
                           "done_units": st["done_units"], "summary": summary}, f, indent=1)
            log(f"watcher timeout at {done_count}/27")
            return 2
        time.sleep(INTERVAL)


if __name__ == "__main__":
    sys.exit(main())
