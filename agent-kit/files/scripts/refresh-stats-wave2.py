#!/usr/bin/env python3
"""Refresh /var/jb/var/mobile/stats.txt (short format: agent-N: task 1-5 words — state).

Usage: refresh-stats-wave2.py [--print-only]
Header at top, blank lines, RUNNING agents first, then all other agents at bottom.
Reads .agent/current-task.json over SSH + active runs/IPs from GitHub + merged W*.md reports.
"""
import base64
import concurrent.futures
import glob
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

REPO = "aminegold202-crypto/ios-mac-buildhost"
KEY = "/var/jb/var/mobile/.ssh/rdp_agent_ed25519"
SSH = "/var/jb/usr/bin/ssh"
STATS = "/var/jb/var/mobile/stats.txt"
CACHE = "/var/jb/var/mobile/.agent-units-cache.json"
REPO_DIR = "/var/jb/tmp/opencode/live-buildhost"

SHORT = {
    "W01": "Search G03 loop", "W02": "Sim E2E harness", "W03": "Audio extraction", "W04": "Asset extraction",
    "W05": "Fonts FontBook", "W06": "AudioEngine", "W07": "Static checker", "W08": "Bar renderer",
    "W09": "Localization WBView", "W10": "Settings tuning", "W11": "Search G02 files", "W12": "Event runtime",
    "W13": "Match cards", "W14": "MatchUI fixes", "W15": "Endings credits", "W16": "Rules save UI",
    "W17": "Flow fixes", "W18": "Platform hardening", "W19": "Pipeline validators", "W20": "Docs ledger",
    "Z01": "staged G03 files", "Z02": "SearchMode host", "Z03": "SearchUI overlays", "Z04": "Flow search wiring",
    "Z05": "MatchUI loop fixes", "Z06": "full W01 race", "Z07": "full W02 race", "Z08": "W02 docs",
    "Z09": "EventScene hosts audio", "Z10": "EventScene rules suspend", "Z11": "ScriptRuntime parser fixes",
    "Z12": "full W12 race", "Z13": "W12 gap audit", "Z14": "W01 loop audit", "Z15": "sim_e2e offline tests",
    "Z16": "W12 verify matrix", "Z17": "search script coverage",
    "X01": "Event runtime gaps", "X02": "Search loop residuals", "X03": "MatchUI stand-ins",
    "X04": "Match modules", "X05": "Audio engine", "X06": "Bar renderer", "X07": "Save format",
    "X08": "Flow FrontEnd", "X09": "Search 3D", "X10": "Endings credits",
    "X11": "Localization WBView", "X12": "Settings display", "X13": "Platform input walk",
    "X14": "Progression meta UI", "X15": "Asset gap recovery", "X16": "Sim E2E expansion",
    "X17": "Bundle pipeline icon", "X18": "Evidence docs refresh", "X19": "Shared runtime UI",
    "X20": "Static tooling sweep",
    "Y01": "EventScene media closure", "Y02": "Script coverage audit", "Y03": "Search loop closure",
    "Y04": "Renderer FX display", "Y05": "Flow FrontEnd Walk", "Y06": "Match VFX fidelity",
    "Y07": "Audio cue audit", "Y08": "Text key audit", "Y09": "Save codec tests",
    "Y10": "WBView widgets", "Y11": "Mac CI pipeline", "Y12": "Docs ledger refresh",
    "Y13": "Endings progression", "Y14": "Asset pipeline tooling", "Y15": "Static tooling v2",
    "Y16": "Sim evidence verifier", "Y17": "Shared UI fidelity", "Y18": "Reference parity backlog",
    "V01": "MatchUI retry Bar", "V02": "Flow search walk", "V03": "Search host ops",
    "V04": "EventScene MovieView chroma", "V05": "Renderer display calibration", "V06": "Gamepad navigation",
    "V07": "Localization loader diag", "V08": "Credits Ending residual", "V09": "Audio residuals",
    "V10": "WBView Widgets residual", "V11": "Shared UI help", "V12": "Save slots Py3.9 tests",
    "V13": "Sim E2E wave5", "V14": "Asset format GIF audit", "V15": "Asset completeness audit",
    "V16": "Bundle icon pipeline", "V17": "Static compile risk", "V18": "Docs evidence wave5",
    "V19": "Post-wave4 parity audit", "V20": "Mac acceptance gate",
    "V21": "Match cards FlowUI", "V22": "Flow walk pass2", "V23": "Search loop pass2",
    "V24": "EventScene MovieView pass2", "V25": "Script runtime parser", "V26": "Gamepad pass2",
    "V27": "Search rules types", "V28": "SettingsUI main", "V29": "AudioEngine pass2",
    "V30": "WBView Widgets pass2", "V31": "Shared UI pass2", "V32": "Save tests pass2",
    "V33": "Sim E2E pass2", "V34": "Decode fonts pipeline", "V35": "Recovery targets",
    "V36": "Bundle pass2", "V37": "Static pass2", "V38": "Docs pass2",
    "V39": "Progression residual", "V40": "DisplayTuning residual",
    "V41": "MatchWorld views closure", "V42": "Flow final integration", "V43": "Search final integration",
    "V44": "EventScene final integration", "V45": "Script runtime final + runner", "V46": "Swift compile audit",
    "V47": "Data localization pass3", "V48": "Settings main final", "V49": "Audio extraction tools",
    "V50": "WB validator tool", "V51": "Shared UI a11y focus", "V52": "Save codec fuzz",
    "V53": "Sim E2E final", "V54": "Extract assets tools", "V55": "Manifest recovery final",
    "V56": "CI Mac hardening", "V57": "Static checker pass3", "V58": "Acceptance matrix",
    "V59": "Retry growth integration", "V60": "Display final",
    "V61": "Swift SDK API audit", "V62": "Audio QC tool", "V63": "Text quality auditor",
    "V64": "Resource integrity auditor", "V65": "Release manifest tool", "V66": "UI a11y checker",
    "V67": "Container inventory audit", "V68": "Data references auditor", "V69": "Swift resource refs",
    "V70": "Bar data auditor",
    "V71": "Gap ledger engine", "V72": "Audio usage audit", "V73": "Frontend assets audit",
    "V74": "Flow event assets", "V75": "Bar assets audit", "V76": "Search assets audit",
    "V77": "Search rules refs", "V78": "Match assets audit", "V79": "C++ asset refs",
    "V80": "Data resource refs", "V81": "Images usage audit", "V82": "WB assets audit",
    "V83": "Text fonts assets", "V84": "Meta UI assets", "V85": "Movie anim assets",
    "V86": "Core platform refs", "V87": "Original candidates", "V88": "Visible gaps audit",
    "V89": "Bundle path assets",
    "V90": "Match cut-in VFX wiring", "V91": "Frontend residual closure", "V92": "Search rules residuals",
    "V93": "Text font residuals", "V94": "Meta UI runtime actions", "V95": "Core data loaders",
    "V96": "Bundle pipeline coverage", "V97": "Gap ledger v2", "V98": "Audio wiring closure",
    "V99": "EventScene host closure", "V100": "Bar residual closure", "V101": "Search 3D residuals",
    "V102": "C++ behavior parity", "V103": "Data refs closure", "V104": "Images wiring closure",
    "V105": "WB wiring closure", "V106": "Movie anim closure", "V107": "Original recovery ledger",
    "V108": "Visible gap regression",
    "V109": "Meta UI flow model", "V110": "Text runtime coverage", "V111": "Core font save model",
    "V112": "Search protocol model", "V113": "WB runtime layout model", "V114": "Bundle release contract",
    "V115": "Visible gap baseline refresh",
}
# Wave 7 active roster fallback (agents 1-12,14-20 -> V71-V89; agent-13 remains retired)
AGENT_HELPER = {1: "V71", 2: "V72", 3: "V73", 4: "V74", 5: "V75", 6: "V76", 7: "V77", 8: "V78",
                9: "V79", 10: "V80", 11: "V81", 12: "V82", 13: "V13", 14: "V83", 15: "V84",
                16: "V85", 17: "V86", 18: "V87", 19: "V88", 20: "V89"}


def run(cmd, timeout=40):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def gh_run_list():
    out = run(["gh", "run", "list", "--repo", REPO, "--workflow", "windows-rdp.yml",
               "--limit", "80", "--json", "databaseId,status,displayTitle,createdAt"])
    try:
        return json.loads(out or "[]")
    except Exception:
        return []


def run_ip(run_id):
    jid = run(["gh", "api", f"repos/{REPO}/actions/runs/{run_id}/jobs",
               "--jq", ".jobs[0].id // empty"]).strip()
    if not jid:
        return ""
    out = run(["gh", "api", f"repos/{REPO}/check-runs/{jid}",
               "--jq", '(.output.title // "") + " " + (.output.summary // "")'])
    m = re.search(r"100\.\d+\.\d+\.\d+", out)
    return m.group(0) if m else ""


PS = (
    "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
    "$n=__N__; $w='C:\\dg-w31-a'+$n; if(-not (Test-Path $w)){ $w='C:\\agent-kit' }; "
    "$o=@{agent=$n;task=$null;limitCount=0;limitLast='';limitCurrent=$false;ip=''}; "
    "$t=Join-Path $w '.agent\\current-task.json'; if(Test-Path $t){ try{$o.task=Get-Content -Raw $t|ConvertFrom-Json}catch{} }; "
    "$ws=Join-Path $w '.agent\\watchdog-state.json'; "
    "if(Test-Path $ws){ try{ $wsj=Get-Content -Raw $ws|ConvertFrom-Json; $sid=''; $ss=Join-Path $w '.agent\\session.json'; if(Test-Path $ss){ try{$sid=[string](Get-Content -Raw $ss|ConvertFrom-Json).sessionId}catch{} }; "
    "if($wsj.handledErrors){ $a=[string]$o.task.assignedAt; if($o.task.updatedAt){$a=[string]$o.task.updatedAt}; foreach($p in $wsj.handledErrors.PSObject.Properties){ $v=$p.Value; if($v -and ($v.limitStatus -or $v.status -in @('detected','checkpointing','shutdown_requested'))){ $at=[string]$v.at; if($a -and $at -and $at -lt $a){ continue }; $o.limitCount=[int]$o.limitCount+1; if($at -gt [string]$o.limitLast){$o.limitLast=$at}; if($v.status -in @('detected','checkpointing')){ if($sid -and $p.Name.StartsWith($sid+'|')){ $o.limitCurrent=$true } } } } } }catch{} }; "
    "$o | ConvertTo-Json -Depth 6 -Compress"
)


def query_agent(item):
    n, ip, rid, queued = item
    if not ip:
        return n, {"error": "queued" if queued else "no-ip"}
    enc = base64.b64encode(PS.replace("__N__", str(n)).encode("utf-16le")).decode()
    for _ in range(2):
        try:
            p = subprocess.run([SSH, "-n", "-i", KEY, "-o", "IdentitiesOnly=yes",
                                "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                                "-o", "ConnectTimeout=8", "-o", "BatchMode=yes", "-p", "22",
                                f"RDP@{ip}", "powershell", "-NoProfile", "-EncodedCommand", enc],
                               capture_output=True, timeout=25)
            for line in p.stdout.decode("utf-8", "replace").splitlines():
                line = line.strip()
                if line.startswith("{") and line.endswith("}"):
                    try:
                        d = json.loads(line)
                        d["ip"] = ip
                        return n, d
                    except Exception:
                        pass
        except Exception:
            pass
        time.sleep(1)
    return n, {"error": "setup" if queued else "unreachable"}


def merged_units():
    merged = set()
    for f in glob.glob(os.path.join(REPO_DIR, "agent-kit/native/reports/*.md")):
        m = re.search(r"/(W\d\d|H\d\d|X\d\d|Y\d\d)_", f)
        if m:
            merged.add(m.group(1))
        m5 = re.search(r"/(W5_(\d\d))_", f)
        if m5:
            merged.add("V" + m5.group(2))
        m5b = re.search(r"/(W5B_(\d\d))_", f)
        if m5b:
            merged.add("V%02d" % (20 + int(m5b.group(2))))
        m7 = re.search(r"/(W7_(\d\d))_", f)
        if m7:
            merged.add("V%02d" % (70 + int(m7.group(2))))
        m8 = re.search(r"/(W8_(\d\d))_", f)
        if m8:
            merged.add("V%02d" % (89 + int(m8.group(2))))
    return merged


def main():
    runs = gh_run_list()
    active = {}
    for r in runs:
        if r.get("status") not in ("in_progress", "queued", "waiting", "pending", "requested"):
            continue
        m = re.search(r"agent-(\d+)\b", r.get("displayTitle", ""))
        if not m:
            continue
        n = int(m.group(1))
        if 1 <= n <= 20 and n not in active:
            active[n] = r
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        ip_list = list(ex.map(lambda kv: (kv[0], run_ip(kv[1]["databaseId"])), sorted(active.items())))
    ips = dict(ip_list)
    items = []
    for n, r in sorted(active.items()):
        queued = r.get("status") != "in_progress"
        items.append((n, ips.get(n, ""), r["databaseId"], queued))
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        results = dict(ex.map(query_agent, items))

    cache = {}
    try:
        with open(CACHE, encoding="utf-8") as fh:
            cache = json.load(fh)
    except Exception:
        cache = {}
    for n, d in results.items():
        t = d.get("task") if isinstance(d, dict) else None
        u = str(t.get("unit") or "").upper() if isinstance(t, dict) else ""
        if u:
            cache[str(n)] = u
    try:
        with open(CACHE + ".tmp", "w", encoding="utf-8", newline="\n") as fh:
            json.dump(cache, fh, indent=1, sort_keys=True)
        os.replace(CACHE + ".tmp", CACHE)
    except Exception:
        pass

    merged = merged_units()
    rows = []
    for n in range(1, 21):
        d = results.get(n)
        hz = AGENT_HELPER.get(n)
        unit = cache.get(str(n)) or hz or f"W{n:02d}"
        if hz and hz.startswith("Z"):
            munit = "H" + hz[1:]
        else:
            munit = unit
        task = SHORT.get(unit, unit)
        state = "idle"
        if d:
            t = d.get("task") if isinstance(d.get("task"), dict) else None
            u = str(t.get("unit") or "").upper() if t else ""
            if u:
                unit = u
                task = SHORT.get(unit) or " ".join(str(t.get("title") or unit).split()[:4])
            st = str(t.get("status") or "").lower() if t else ""
            err = d.get("error")
            if munit in merged:
                state = "merged"
            elif err in ("queued", "no-ip"):
                state = "queued"
            elif err:
                state = err
            elif st == "completed":
                state = "done"
            elif d.get("limitCurrent") or str(d.get("limitLast") or "") > str((t or {}).get("updatedAt") or (t or {}).get("assignedAt") or ""):
                state = "limit"
            elif t is None:
                state = "setup"
            else:
                state = "running"
        elif munit in merged:
            state = "merged"
        rows.append((n, task, state))

    running = [r for r in rows if r[2] == "running"]
    others = [r for r in rows if r[2] != "running"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_merged = len(merged & {f"V{i:02d}" for i in range(71, 90)})
    counts = {}
    for _, _, st in rows:
        counts[st] = counts.get(st, 0) + 1
    cstr = " · ".join(f"{k} {counts[k]}" for k in sorted(counts))
    lines = [f"Native Swift wave-7 — {n_merged}/19 reports merged — {cstr} — {now}", "", ""]
    lines += [f"agent-{n}: {task} — {st}" for n, task, st in running]
    lines += ["", ""]
    lines += [f"agent-{n}: {task} — {st}" for n, task, st in others]
    text = "\n".join(lines) + "\n"
    if "--print-only" in sys.argv:
        print(text)
        return
    tmp = STATS + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp, STATS)
    print(text)


if __name__ == "__main__":
    main()
