#!/bin/sh
# rdp-fleet.sh — manage the 1–20 agent Windows RDP fleet (no-VPN workflow).
# Repo: aminegold202-crypto/ios-mac-buildhost (workflow windows-rdp.yml)
#
# Usage:
#   rdp-fleet.sh status
#   rdp-fleet.sh ensure [count]        # default 10: dispatch any missing agent-1..N run (1..20)
#   rdp-fleet.sh dispatch <n>          # dispatch windows-rdp with input agent=<n>
#   rdp-fleet.sh cancel <n|runid>      # cancel active run for agent n or a specific run id
#   rdp-fleet.sh address <n|runid>     # print published addresses (IP:3389 / RDP@IP:22)
#   rdp-fleet.sh ssh <n> [command...]  # ssh into agent<n> Tailscale IP as RDP
#   rdp-fleet.sh sync [n]              # fetch workspace/reports from live agent(s) to phone
#   rdp-fleet.sh queue <n> <UNITS>     # set next-task queue on agent (e.g. G01,G02); refuses duplicates across live agents
#   rdp-fleet.sh refresh-stats         # rewrite /var/jb/var/mobile/stats.txt from live state
#   rdp-fleet.sh runs                  # recent windows-rdp runs (all states)
set -eu

REPO="${DG_REPO:-aminegold202-crypto/ios-mac-buildhost}"
WORKFLOW="windows-rdp.yml"
FLEET_DIR="/var/jb/tmp/opencode/fleet"
STATS_FILE="/var/jb/var/mobile/stats.txt"
KEY="/var/jb/var/mobile/.ssh/rdp_agent_ed25519"
GH="/var/jb/usr/bin/gh"
[ -x "$GH" ] || GH="$(command -v gh || true)"
PY="/var/jb/usr/bin/python3"
[ -x "$PY" ] || PY="python3"
SSH=/var/jb/usr/bin/ssh
SCP=/var/jb/usr/bin/scp
TAR=/var/jb/usr/bin/tar

if [ -z "$GH" ]; then echo "gh not found" >&2; exit 1; fi
PATH="$(dirname "$GH"):/var/jb/usr/bin:/var/jb/var/mobile/.local/bin:$PATH"
export PATH

runs_json() {
  "$GH" run list --repo "$REPO" --workflow "$WORKFLOW" --limit 50 \
    --json databaseId,status,conclusion,displayTitle,createdAt,url,headSha 2>/dev/null
}

active_runs_json() {
  runs_json | "$PY" -c '
import json,sys,re
data=json.load(sys.stdin)
out=[]
for r in data:
    st=r.get("status","")
    if st not in ("queued","in_progress","waiting","pending","requested"): continue
    m=re.search(r"agent-([0-9]+)\b", r.get("displayTitle",""))
    r["agent"]=int(m.group(1)) if m and 1 <= int(m.group(1)) <= 20 else None
    out.append(r)
print(json.dumps(out))
'
}

active_run_for_agent() {
  n="$1"
  active_runs_json | "$PY" -c '
import json,sys
n=int(sys.argv[1])
data=json.load(sys.stdin)
rs=[r for r in data if r.get("agent")==n]
rs.sort(key=lambda r:r.get("createdAt",""), reverse=True)
print(rs[0]["databaseId"] if rs else "")
' "$n"
}

addresses_for_run() {
  rid="$1"
  jobid=$("$GH" api "repos/$REPO/actions/runs/$rid/jobs" --jq '.jobs[0].id // empty' 2>/dev/null || true)
  [ -n "$jobid" ] || return 0
  "$GH" api "repos/$REPO/check-runs/$jobid" --jq '(.output.title // "") + "\n" + (.output.summary // "")' 2>/dev/null || true
}

ip_for_run() {
  rid="$1"
  addresses_for_run "$rid" | grep -oE '100\.[0-9]+\.[0-9]+\.[0-9]+' | head -1 || true
}

ssh_agent() {
  ip="$1"; shift
  "$SSH" -n -i "$KEY" -o IdentitiesOnly=yes -o StrictHostKeyChecking=no \
    -o UserKnownHostsFile=/dev/null -o ConnectTimeout=12 -o BatchMode=yes \
    -p 22 "RDP@$ip" "$@" </dev/null
}

scp_from_agent() {
  ip="$1"; remote="$2"; local="$3"
  "$SCP" -O -i "$KEY" -o IdentitiesOnly=yes -o StrictHostKeyChecking=no \
    -o UserKnownHostsFile=/dev/null -o ConnectTimeout=15 \
    -P 22 "RDP@$ip:$remote" "$local" </dev/null
}

cmd="${1:-status}"
[ $# -gt 0 ] && shift || true

case "$cmd" in
  runs)
    runs_json | "$PY" -c '
import json,sys
for r in json.load(sys.stdin):
    print(r["databaseId"], r.get("status"), r.get("conclusion"), r.get("displayTitle"), r.get("createdAt"), r.get("url"))
'
    ;;
  dispatch)
    n="${1:-}"
    case "$n" in ''|*[!0-9]*) echo "usage: rdp-fleet.sh dispatch <1-20>" >&2; exit 2;; esac
    if [ "$n" -lt 1 ] || [ "$n" -gt 20 ]; then echo "usage: rdp-fleet.sh dispatch <1-20>" >&2; exit 2; fi
    "$GH" workflow run "$WORKFLOW" --repo "$REPO" --ref main -f "agent=$n"
    echo "Dispatched $WORKFLOW agent=$n"
    ;;
  ensure)
    count="${1:-10}"
    case "$count" in ''|*[!0-9]*) echo "usage: rdp-fleet.sh ensure [1-20]" >&2; exit 2;; esac
    if [ "$count" -lt 1 ] || [ "$count" -gt 20 ]; then echo "usage: rdp-fleet.sh ensure [1-20]" >&2; exit 2; fi
    "$PY" - "$count" <<'PY'
import json,subprocess,sys,time
count=int(sys.argv[1])
repo="aminegold202-crypto/ios-mac-buildhost"
def gh(*a):
    return subprocess.run(["gh",*a],capture_output=True,text=True)
for n in range(1,count+1):
    r=gh("run","list","--repo",repo,"--workflow","windows-rdp.yml","--limit","50","--json","databaseId,status,displayTitle")
    active=[]
    try:
        for run in json.loads(r.stdout):
            if run.get("status") in ("queued","in_progress","waiting","pending","requested") and f"agent-{n}" in (run.get("displayTitle") or ""):
                active.append(run)
    except Exception:
        pass
    if active:
        print(f"agent-{n}: active run {active[0]['databaseId']} ({active[0]['status']})")
        continue
    d=gh("workflow","run","windows-rdp.yml","--repo",repo,"--ref","main","-f",f"agent={n}")
    print(f"agent-{n}: dispatched" + ("" if d.returncode==0 else f" ERROR {d.stderr.strip()}"))
    time.sleep(3)
PY
    sleep 4
    "$0" status
    ;;
  cancel)
    target="${1:-}"
    case "$target" in
      [1-9]|1[0-9]|20)
        rid="$(active_run_for_agent "$target")"
        if [ -z "$rid" ]; then echo "agent-$target: no active run"; exit 1; fi
        ;;
      *) rid="$target" ;;
    esac
    "$GH" run cancel "$rid" --repo "$REPO"
    echo "Cancelled run $rid"
    ;;
  address)
    target="${1:-}"
    case "$target" in
      [1-9]|1[0-9]|20)
        rid="$(active_run_for_agent "$target")"
        if [ -z "$rid" ]; then echo "agent-$target: no active run"; exit 1; fi
        ;;
      *) rid="$target" ;;
    esac
    addresses_for_run "$rid"
    ;;
  status)
    active_runs_json | "$PY" -c '
import json,subprocess,sys
repo="aminegold202-crypto/ios-mac-buildhost"
runs=json.load(sys.stdin)
byn={r["agent"]:r for r in runs if r.get("agent")}
target=max([10]+sorted(byn))
for n in range(1,min(target,20)+1):
    r=byn.get(n)
    if not r:
        print(f"agent-{n}: NO ACTIVE RUN")
        continue
    rid=r["databaseId"]
    addrs=""
    try:
        jid=subprocess.run(["gh","api",f"repos/{repo}/actions/runs/{rid}/jobs","--jq",".jobs[0].id // empty"],capture_output=True,text=True).stdout.strip()
        if jid:
            out=subprocess.run(["gh","api",f"repos/{repo}/check-runs/{jid}","--jq","(.output.title // \"\") + \" | \" + (.output.summary // \"\")"],capture_output=True,text=True).stdout.strip()
            addrs=" ".join(out.split())
    except Exception:
        pass
    st=r.get("status"); created=r.get("createdAt"); url=r.get("url")
    print(f"agent-{n}: run {rid} {st} created={created} addr=[{addrs}] {url}")
'
    ;;
  ssh)
    n="${1:-}"; shift || true
    case "$n" in [1-9]|1[0-9]|20) ;; *) echo "usage: rdp-fleet.sh ssh <1-20> [command...]" >&2; exit 2;; esac
    rid="$(active_run_for_agent "$n")"
    [ -n "$rid" ] || { echo "agent-$n: no active run" >&2; exit 1; }
    ip="$(ip_for_run "$rid")"
    [ -n "$ip" ] || { echo "agent-$n: no address published yet" >&2; exit 1; }
    if [ $# -eq 0 ]; then exec "$SSH" -i "$KEY" -o IdentitiesOnly=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -p 22 "RDP@$ip"; fi
    ssh_agent "$ip" "$@"
    ;;
  sync)
    only="${1:-}"
    mkdir -p "$FLEET_DIR"
    active_runs_json | "$PY" -c '
import json,sys
for r in json.load(sys.stdin):
    if r.get("agent"):
        print(r["agent"], r["databaseId"])
' > "$FLEET_DIR/.active.tmp"
    while read -r n rid; do
      [ -n "$n" ] || continue
      if [ -n "$only" ] && [ "$only" != "$n" ]; then continue; fi
      ip="$(ip_for_run "$rid")"
      if [ -z "$ip" ]; then echo "agent-$n: no address yet (run $rid)"; continue; fi
      dir="$FLEET_DIR/agent-$n"
      mkdir -p "$dir"
      echo "agent-$n ($ip): packing workspace..."
      remote_tar="C:/ProgramData/opencode/sync-agent-$n.tar"
      if ! ssh_agent "$ip" "tar.exe -cf $remote_tar -C C:/agent-kit . 2>&1"; then
        echo "agent-$n: remote tar failed (SSH not ready?)"; continue
      fi
      if scp_from_agent "$ip" "$remote_tar" "$dir/sync.tar" >/dev/null 2>&1; then
        mkdir -p "$dir/workspace"
        "$TAR" -xf "$dir/sync.tar" -C "$dir/workspace" 2>/dev/null || echo "agent-$n: local extract failed"
        rm -f "$dir/sync.tar"
        reports=$(ls "$dir/workspace"/*.md 2>/dev/null | xargs -n1 basename 2>/dev/null | tr '\n' ' ' || true)
        echo "agent-$n: synced workspace -> $dir/workspace (md: $reports)"
      else
        echo "agent-$n: scp failed (tar at $remote_tar)"
      fi
    done < "$FLEET_DIR/.active.tmp"
    rm -f "$FLEET_DIR/.active.tmp"
    ;;
  queue)
    n="${1:-}"; raw="${2:-}"
    case "$n" in [1-9]|1[0-9]|20) ;; *) echo "usage: rdp-fleet.sh queue <1-20> <UNIT,UNIT,...>" >&2; exit 2;; esac
    rid="$(active_run_for_agent "$n")"
    [ -n "$rid" ] || { echo "agent-$n: no active run" >&2; exit 1; }
    ip="$(ip_for_run "$rid")"
    [ -n "$ip" ] || { echo "agent-$n: no address yet" >&2; exit 1; }
    jsonq="$("$PY" -c 'import json,sys,re
units=[]
for u in (x.strip().upper() for x in sys.argv[1].split(",")):
    if not u: continue
    if not re.fullmatch(r"(?:UE|[UFGH])[0-9]{2}", u):
        print(f"invalid unit: {u}", file=sys.stderr); sys.exit(2)
    if u not in units: units.append(u)
print(json.dumps({"queue": units}))' "$raw")" || exit 2
    units_csv="$("$PY" -c 'import json,sys; print(",".join(json.loads(sys.argv[1])["queue"]))' "$jsonq")"
    if [ -n "$units_csv" ]; then
      # Duplicate-task guard (user rule): refuse any unit that is the current task (any
      # status, including completed) or queued on ANY live agent. Leave agents idle rather
      # than assigning duplicate/backup work.
      state_ps="\$ErrorActionPreference='SilentlyContinue'; \$c='C:\\agent-kit\\.agent\\current-task.json'; if(Test-Path \$c){ try { \$t=Get-Content -Raw \$c | ConvertFrom-Json; if(\$t){ Write-Output ('TASK|' + [string]\$t.unit + '|' + [string]\$t.status) } } catch {} }; \$q='C:\\agent-kit\\.agent\\queue.json'; if(Test-Path \$q){ try { \$j=Get-Content -Raw \$q | ConvertFrom-Json; foreach(\$u in \$j.queue){ Write-Output ('QUEUE|' + [string]\$u) } } catch {} }"
      state_enc="$(printf '%s' "$state_ps" | "$PY" -c 'import base64,sys; print(base64.b64encode(sys.stdin.buffer.read().decode().encode("utf-16le")).decode())')"
      for m in $(seq 1 20); do
        mrid="$(active_run_for_agent "$m")"
        [ -n "$mrid" ] || continue
        mip="$(ip_for_run "$mrid")"
        [ -n "$mip" ] || continue
        state="$(ssh_agent "$mip" "powershell -NoProfile -EncodedCommand $state_enc" 2>/dev/null || true)"
        [ -n "$state" ] || { echo "guard: could not read agent-$m state (unreachable; skipped)" >&2; continue; }
        if ! conflicts="$("$PY" - "$n" "$m" "$units_csv" "$state" <<'PY'
import sys
target, other, units_csv, state = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
units = [u.strip() for u in units_csv.split(",") if u.strip()]
conf = []
for ln in state.splitlines():
    ln = ln.strip()
    if ln.startswith("TASK|"):
        p = ln.split("|")
        u = p[1].strip().upper() if len(p) > 1 else ""
        st = p[2].strip() if len(p) > 2 else ""
        if u in units:
            conf.append(f"{u} is current task on agent-{other} (status={st or 'unknown'})")
    elif ln.startswith("QUEUE|"):
        u = ln.split("|", 1)[1].strip().upper()
        if u in units:
            conf.append(f"{u} is queued on agent-{other}")
if conf:
    print("; ".join(conf)); sys.exit(3)
PY
)"; then
          echo "REFUSED: duplicate task assignment: ${conflicts:-failed to evaluate agent-$m state}" >&2
          exit 1
        fi
      done
    fi
    if [ "${DG_QUEUE_DRY:-0}" = "1" ]; then
      echo "DRY-RUN ok agent-$n queue: $jsonq (no duplicate conflicts)"
      exit 0
    fi
    ps="New-Item -ItemType Directory -Force -Path 'C:\\agent-kit\\.agent','C:\\ProgramData\\opencode' | Out-Null; \$d='$jsonq'; [IO.File]::WriteAllText('C:\\agent-kit\\.agent\\queue.json',\$d); [IO.File]::WriteAllText('C:\\ProgramData\\opencode\\agent-queue.json',\$d); Write-Output 'QUEUE_SET'"
    enc="$(printf '%s' "$ps" | "$PY" -c 'import base64,sys; print(base64.b64encode(sys.stdin.buffer.read().decode().encode("utf-16le")).decode())')"
    ssh_agent "$ip" "powershell -NoProfile -EncodedCommand $enc"
    echo "agent-$n queue set: $jsonq"
    ;;
  visible)
    only="${1:-}"
    mkdir -p /var/jb/tmp/opencode/visible
    active_runs_json | "$PY" -c '
import json,sys,subprocess,time,os,base64,re
repo="aminegold202-crypto/ios-mac-buildhost"
only=sys.argv[1] if len(sys.argv)>1 else ""
data=json.load(sys.stdin)
byn={r["agent"]:r for r in data if r.get("agent")}
key="/var/jb/var/mobile/.ssh/rdp_agent_ed25519"
ssh=["/var/jb/usr/bin/ssh","-i",key,"-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=no","-o","UserKnownHostsFile=/dev/null","-o","ConnectTimeout=8","-o","BatchMode=yes","-p","22"]
scp=["/var/jb/usr/bin/scp","-O","-i",key,"-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=no","-o","UserKnownHostsFile=/dev/null","-o","ConnectTimeout=12","-P","22"]
def gh(*a):
    return subprocess.run(["/var/jb/usr/bin/gh",*a],capture_output=True,text=True,timeout=30).stdout.strip()
def ip_for(rid):
    jid=gh("api",f"repos/{repo}/actions/runs/{rid}/jobs","--jq",".jobs[0].id // empty")
    if not jid: return ""
    out=gh("api",f"repos/{repo}/check-runs/{jid}","--jq","(.output.title // \"\") + \" \" + (.output.summary // \"\")")
    m=re.search(r"100\.\d+\.\d+\.\d+",out)
    return m.group(0) if m else ""
ps="Start-ScheduledTask -TaskName OpenCodeVisibleShot"
enc=base64.b64encode(ps.encode("utf-16le")).decode()
targets=[int(only)] if (only.isdigit() and 1 <= int(only) <= 20) else sorted(byn)
for n in targets:
    r=byn.get(n)
    if not r:
        print(f"agent-{n}: no active run")
        continue
    ip=ip_for(r["databaseId"])
    if not ip:
        print(f"agent-{n}: no address yet")
        continue
    try:
        subprocess.run(ssh+[f"RDP@{ip}","powershell -NoProfile -EncodedCommand "+enc],capture_output=True,text=True,timeout=25)
    except Exception as e:
        print(f"agent-{n}: screenshot trigger failed: {e}"); continue
    time.sleep(5)
    dst=f"/var/jb/tmp/opencode/visible/agent-{n}.png"
    tmp=dst+".tmp"
    p=subprocess.run(scp+[f"RDP@{ip}:C:/ProgramData/opencode/visible/screen.png",tmp],capture_output=True,text=True,timeout=30)
    if p.returncode==0 and os.path.exists(tmp) and os.path.getsize(tmp)>1000:
        os.replace(tmp,dst)
        print(f"agent-{n}: {dst} ({os.path.getsize(dst)} bytes)")
    else:
        try: os.remove(tmp)
        except Exception: pass
        print(f"agent-{n}: screenshot fetch failed (rc={p.returncode})")
' "$only"
    ;;
  refresh-stats)
    "$PY" - "$REPO" "$FLEET_DIR" "$STATS_FILE" <<'PY'
import json,subprocess,sys,re,os,base64,time
from concurrent.futures import ThreadPoolExecutor
repo,fleet,stats_path=sys.argv[1],sys.argv[2],sys.argv[3]
GH="/var/jb/usr/bin/gh" if os.path.exists("/var/jb/usr/bin/gh") else "gh"
def run(cmd,timeout=40,retries=2):
    for _ in range(retries):
        try:
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout)
            if p.returncode==0: return p.stdout
        except Exception:
            pass
        time.sleep(1)
    return ""
def gh(*a):
    return run([GH,*a])
runlist=gh("run","list","--repo",repo,"--workflow","windows-rdp.yml","--limit","50","--json","databaseId,status,conclusion,displayTitle,createdAt,url")
try:
    runs=json.loads(runlist) if runlist.strip() else None
except Exception:
    runs=None
if runs is None:
    print("stats refresh aborted: gh run list failed (existing stats left untouched)",file=sys.stderr)
    sys.exit(1)
active={}
for r in runs:
    if r.get("status") not in ("queued","in_progress","waiting","pending","requested"): continue
    m=re.search(r"agent-([0-9]+)\b", r.get("displayTitle",""))
    if m and 1<=int(m.group(1))<=20: active[int(m.group(1))]=r
def ip_for(r):
    rid=r["databaseId"]
    jid=gh("api",f"repos/{repo}/actions/runs/{rid}/jobs","--jq",".jobs[0].id // empty").strip()
    if not jid: return ""
    out=gh("api",f"repos/{repo}/check-runs/{jid}","--jq","(.output.title // \"\") + \" \" + (.output.summary // \"\")")
    m=re.search(r"100\.\d+\.\d+\.\d+",out)
    return m.group(0) if m else ""
ips={}
if active:
    with ThreadPoolExecutor(max_workers=min(8,len(active))) as ex:
        futs={ex.submit(ip_for,r):n for n,r in active.items()}
        for f,n in futs.items():
            try: ips[n]=f.result()
            except Exception: ips[n]=""
ps=("$ErrorActionPreference='SilentlyContinue'; $o=@{}; "
    "$t='C:\\agent-kit\\.agent\\current-task.json'; if (Test-Path $t) { try { $o.task = Get-Content -Raw $t | ConvertFrom-Json } catch { $o.task = $null } }; "
    "$o.sessionId=''; $ss='C:\\agent-kit\\.agent\\session.json'; if (Test-Path $ss) { try { $o.sessionId=[string](Get-Content -Raw $ss | ConvertFrom-Json).sessionId } catch {} }; "
    "$o.reportExists=$false; $o.reportReady=$false; "
    "if ($o.task -and $o.task.report) { $rp=Join-Path 'C:\\agent-kit' ([string]$o.task.report); if (Test-Path -LiteralPath $rp) { $fi=Get-Item -LiteralPath $rp; $o.reportExists=($fi.Length -gt 0); $as=[string]$o.task.assignedAt; if ($as) { try { $ad=[DateTime]::Parse($as).ToUniversalTime(); if ($fi.LastWriteTimeUtc -ge $ad.AddSeconds(-5)) { $o.reportReady=$true } } catch { $o.reportReady=$o.reportExists } } else { $o.reportReady=$o.reportExists } } }; "
    "$o.limitCount=0; $o.limitLast=''; $o.limitCurrent=$false; $o.limitSince=''; if ($o.task -and $o.task.assignedAt) { $o.limitSince=[string]$o.task.assignedAt }; "
    "$ws='C:\\agent-kit\\.agent\\watchdog-state.json'; if (Test-Path $ws) { try { $w=Get-Content -Raw $ws | ConvertFrom-Json; if ($w.handledErrors) { foreach ($p in $w.handledErrors.PSObject.Properties) { $v=$p.Value; if ($v -and ($v.limitStatus -or $v.status -in @('detected','checkpointing','shutdown_requested'))) { $at=[string]$v.at; $recent=((-not $o.limitSince) -or ($at -ge $o.limitSince)); if ($recent) { $o.limitCount=[int]$o.limitCount+1; if ($at -and $at -gt [string]$o.limitLast) { $o.limitLast=$at } }; $open=($v.status -in @('detected','checkpointing')); if ($open -and $o.sessionId -and $p.Name.StartsWith([string]$o.sessionId + '|')) { $o.limitCurrent=$true } } } } } catch {} }; "
    "$o.hreports=@(); Get-ChildItem 'C:\\agent-kit' -Filter 'H*.md' -File | ForEach-Object { $o.hreports += ($_.Name + '|' + $_.Length + '|' + $_.LastWriteTimeUtc.ToString('o')) }; "
    "$o | ConvertTo-Json -Depth 6 -Compress")
enc=base64.b64encode(ps.encode("utf-16le")).decode()
def remote(n):
    ip=ips.get(n,"")
    if not ip: return n,{},"no address"
    cmd=["/var/jb/usr/bin/ssh","-n","-i","/var/jb/var/mobile/.ssh/rdp_agent_ed25519","-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=no","-o","UserKnownHostsFile=/dev/null","-o","ConnectTimeout=8","-o","BatchMode=yes","-p","22",f"RDP@{ip}","powershell -NoProfile -EncodedCommand "+enc]
    for _ in range(2):
        try:
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=22)
            for ln in (p.stdout or "").splitlines():
                ln=ln.strip()
                if ln.startswith("{") and ln.endswith("}"):
                    try: return n,json.loads(ln),""
                    except Exception: pass
        except Exception:
            pass
    return n,{},"ssh unreachable"
res={}
if active:
    with ThreadPoolExecutor(max_workers=min(8,len(active))) as ex:
        for n,info,err in ex.map(remote,sorted(active)):
            res[n]=(info,err)
unit_short={"U14":"game menu","U15":"version text","U16":"sim settings","U17":"sim match e2e","U18":"device build","U19":"ipa validation","U20":"final audit",
            "UE01":"UE core data/text","UE02":"UE bootstrap/settings","UE03":"UE audio/movie/input","UE04":"UE match rules","UE05":"UE WB layout/widgets","UE06":"UE WB view","UE07":"UE frontend","UE08":"UE flow","UE09":"UE settings/dialogs","UE10":"UE meta UI","UE11":"UE match cards/flow","UE12":"UE match world","UE13":"UE match UI core","UE14":"UE match UI flow","UE15":"UE script/event","UE16":"UE endings/credits","UE17":"UE search scene","UE18":"UE search render","UE19":"UE bar data/render","UE20":"UE bar view/walk",
            "UE21":"UE build/iOS config","UE22":"UE data staging","UE23":"UE debug selftest","UE24":"UE verify harness","UE25":"UE asset registry","UE26":"UE integration audit","UE27":"UE debug/selftest audit",
            "F01":"FamRule closure","F02":"bar/souls disclosures","F03":"MatchWorld VFX gating","F04":"match widget gaps","F05":"final audit refresh",
            "F06":"pickGlass cancel fix","F07":"docs sync A","F08":"docs sync B","F09":"gap register","F10":"text key audit",
            "F11":"match rules/effects audit","F12":"game menu wiring audit",
            "G01":"audio engine BGM/SE/voice","G02":"search 3D scene","G03":"search rules/UI+loop","G04":"event-script runtime","G05":"endings/credits","G06":"meta screens+save","G07":"match/asset fidelity","G08":"intro/bar 3D fidelity","G09":"Mac verification/delivery",
            "G10":"text/localization fidelity","G11":"menu/comics gallery","G12":"progression mechanics","G13":"match HUD fidelity","G14":"platform/input/lifecycle",
            "H01":"G04 script coverage","H02":"G01 audio volume","H03":"G07 match integration","H04":"G06 compile/save audit",
            "H05":"G02 search input","H06":"G10 text audit","H07":"G11 frontend wiring","H08":"G12 save audit",
            "H09":"G13 HUD audit","H10":"G14 touch bridge","H11":"G05 credits debug","H12":"G08 flow lifecycle"}
h_report_units={"H01_G04_SCRIPT_COVERAGE.md":"H01","H02_G01_AUDIO_VOLUME_AUDIT.md":"H02","H03_G07_MATCH_INTEGRATION.md":"H03","H04_G06_STATIC_COMPILE_AUDIT.md":"H04","H05_G02_SEARCH_INPUT.md":"H05","H06_G10_TEXT_AUDIT.md":"H06","H07_G11_FRONTEND_WIRING.md":"H07","H08_G12_PROGRESSION_SAVE_AUDIT.md":"H08","H09_G13_MATCH_HUD_AUDIT.md":"H09","H10_G14_TOUCH_BRIDGE.md":"H10","H11_G05_INTEGRATION_DEBUG.md":"H11","H12_G08_FLOW_LIFECYCLE.md":"H12"}
last_known_path=os.path.join(fleet,".stats-last-known.json")
try:
    last_known=json.load(open(last_known_path))
except Exception:
    last_known={}
lines=[]
try:
    _wst=json.load(open(os.path.join(fleet,"ue13-watch-state.json")))
except Exception:
    _wst=None
for n in sorted(active):
    info,err=res.get(n,({},"no data"))
    t=info.get("task") if isinstance(info.get("task"),dict) else None
    task_unit=str(t.get("unit") or "").upper() if t else ""
    status=str(t.get("status") or "").lower() if t else ""
    h_reports=[]
    for hr in (info.get("hreports") or []):
        name=hr.split("|")[0]
        if name in h_report_units:
            h_reports.append((hr,name,h_report_units[name]))
    unit=task_unit
    if not unit.startswith(("H","UE")) and h_reports:
        h_reports.sort(key=lambda x: x[0].split("|")[-1])
        unit=h_reports[-1][2]
    if not info:
        label=last_known.get(str(n),"unknown"); state=err or "no data"
    else:
        if unit in unit_short:
            label=unit+" "+unit_short[unit]
        elif t and t.get("title"):
            title=re.sub(r"\s*\(post-20 follow-up\)\s*$","",str(t.get("title")).strip())
            if len(title)>30: title=title[:27].rstrip()+"..."
            label=title
        else:
            label="starting up"
        if label!="starting up": last_known[str(n)]=label
        cnt=int(info.get("limitCount") or 0)
        lat=""
        try:
            import datetime as _dt
            s=str(info.get("limitLast") or "")
            if s:
                lat=_dt.datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").strftime("%H:%M UTC")
        except Exception:
            pass
        if status=="completed":
            state="done"
        elif unit.startswith("H") and info.get("reportReady") and any(h[2]==unit for h in h_reports):
            state="report done"
        elif info.get("limitCurrent"):
            state=f"limit (free_limit x{cnt}" + (f", latest {lat}" if lat else "") + ")"
        elif t is None:
            state="no task"
        elif status=="assigned":
            state="doing task"
        else:
            state=status or "doing task"
        if cnt>0 and not info.get("limitCurrent"):
            state += f" [had free_limit x{cnt}" + (f", latest {lat}" if lat else "") + "]"
    lines.append(f"agent-{n}: {label} - {state}")
if _wst:
    lines.insert(0, f"UE rewrite: {_wst.get('done_count',0)}/27 reports done - watcher {_wst.get('updated','?')}")
tmp=stats_path+".tmp"
open(tmp,"w").write("\n".join(lines)+"\n")
os.replace(tmp,stats_path)
try:
    open(last_known_path+".tmp","w").write(json.dumps(last_known))
    os.replace(last_known_path+".tmp",last_known_path)
except Exception:
    pass
print("stats refreshed:",stats_path)
PY
    ;;
  *)
    echo "usage: rdp-fleet.sh {status|ensure [n<=20]|dispatch <1-20>|cancel <n|runid>|address <n|runid>|ssh <n> [cmd]|queue <n> <UNITS>|sync [n]|refresh-stats|visible [n]|runs}" >&2
    exit 2
    ;;
esac
