#!/bin/sh
# mdrg-fleet2.sh — manage MDRG fleet-2 Windows RDP agents 21–40 (no-VPN workflow).
# Repo: aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS (workflow windows-rdp.yml)
#
# Usage:
#   mdrg-fleet2.sh status
#   mdrg-fleet2.sh ensure [count|21..40]   # dispatch missing agent runs (all 20 by default)
#   mdrg-fleet2.sh dispatch <21-40>
#   mdrg-fleet2.sh cancel <agent|runid>
#   mdrg-fleet2.sh address <agent|runid>
#   mdrg-fleet2.sh ssh <agent> [command...]
#   mdrg-fleet2.sh sync [agent]
#   mdrg-fleet2.sh queue <agent> <M01,M02,...>
#   mdrg-fleet2.sh visible [agent]
#   mdrg-fleet2.sh runs
#   mdrg-fleet2.sh refresh-stats
set -eu

REPO="${MDRG_FLEET2_REPO:-aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS}"
WORKFLOW="windows-rdp.yml"
TOKEN_FILE="/var/jb/tmp/opencode/gh_tokens/aminegold1970-bot.token"
FLEET_DIR="/var/jb/tmp/opencode/fleet2"
STATS_FILE="/var/jb/var/mobile/stats-fleet2.txt"
KEY="/var/jb/tmp/opencode/fleet2_ssh/id_ed25519"
GH="/var/jb/usr/bin/gh"
[ -x "$GH" ] || GH="$(command -v gh || true)"
PY="/var/jb/usr/bin/python3"
[ -x "$PY" ] || PY="python3"
SSH=/var/jb/usr/bin/ssh
SCP=/var/jb/usr/bin/scp
TAR=/var/jb/usr/bin/tar

if [ -z "$GH" ]; then echo "gh not found" >&2; exit 1; fi
if [ -r "$TOKEN_FILE" ]; then
  GH_TOKEN="$(cat "$TOKEN_FILE")"
  export GH_TOKEN
fi
PATH="$(dirname "$GH"):/var/jb/usr/bin:/var/jb/var/mobile/.local/bin:$PATH"
export PATH

active_runs_json() {
  "$GH" run list --repo "$REPO" --workflow "$WORKFLOW" --limit 60 \
    --json databaseId,status,conclusion,displayTitle,createdAt,url,headSha 2>/dev/null | "$PY" -c '
import json,sys,re
data=json.load(sys.stdin)
out=[]
for r in data:
    st=r.get("status","")
    if st not in ("queued","in_progress","waiting","pending","requested"): continue
    m=re.search(r"agent-([0-9]+)\b", r.get("displayTitle",""))
    n=int(m.group(1)) if m else 0
    r["agent"]=n if 21 <= n <= 40 else None
    out.append(r)
print(json.dumps(out))
'
}

active_run_for_agent() {
  active_runs_json | "$PY" -c '
import json,sys
n=int(sys.argv[1])
rs=[r for r in json.load(sys.stdin) if r.get("agent")==n]
rs.sort(key=lambda r:r.get("createdAt",""), reverse=True)
print(rs[0]["databaseId"] if rs else "")
' "$1"
}

addresses_for_run() {
  rid="$1"
  jobid=$("$GH" api "repos/$REPO/actions/runs/$rid/jobs" --jq '.jobs[0].id // empty' 2>/dev/null || true)
  [ -n "$jobid" ] || return 0
  "$GH" api "repos/$REPO/check-runs/$jobid" --jq '(.output.title // "") + "\n" + (.output.summary // "")' 2>/dev/null || true
}

ip_for_run() {
  addresses_for_run "$1" | grep -oE '100\.[0-9]+\.[0-9]+\.[0-9]+' | head -1 || true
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

check_agent_arg() {
  case "$1" in
    ''|*[!0-9]*) echo "invalid agent number: $1 (21-40)" >&2; exit 2;;
  esac
  if [ "$1" -lt 21 ] || [ "$1" -gt 40 ]; then echo "invalid agent number: $1 (21-40)" >&2; exit 2; fi
}

cmd="${1:-status}"
[ $# -gt 0 ] && shift || true

case "$cmd" in
  runs)
    "$GH" run list --repo "$REPO" --workflow "$WORKFLOW" --limit 60 \
      --json databaseId,status,conclusion,displayTitle,createdAt,url,headSha | "$PY" -c '
import json,sys
for r in json.load(sys.stdin):
    print(r["databaseId"], r.get("status"), r.get("conclusion"), r.get("displayTitle"), r.get("createdAt"), r.get("headSha","")[:8], r.get("url"))
'
    ;;
  dispatch)
    n="${1:-}"
    check_agent_arg "$n"
    "$GH" workflow run "$WORKFLOW" --repo "$REPO" --ref main -f "agent=$n"
    echo "Dispatched $WORKFLOW agent=$n"
    ;;
  ensure)
    first=21; last=40
    arg="${1:-}"
    case "$arg" in
      '') ;;
      *[!0-9]*) echo "usage: mdrg-fleet2.sh ensure [21..40]" >&2; exit 2;;
      *) if [ "$arg" -ge 21 ] && [ "$arg" -le 40 ]; then first=21; last="$arg"; else echo "usage: ensure [21..40]" >&2; exit 2; fi;;
    esac
    "$PY" - "$REPO" "$first" "$last" <<'PY'
import json,subprocess,sys,time,os
repo,first,last=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
def gh(*a):
    return subprocess.run(["gh",*a],capture_output=True,text=True)
for n in range(first,last+1):
    r=gh("run","list","--repo",repo,"--workflow","windows-rdp.yml","--limit","60","--json","databaseId,status,displayTitle")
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
    time.sleep(2)
PY
    sleep 4
    "$0" status
    ;;
  cancel)
    target="${1:-}"
    if [ "$target" -ge 21 ] 2>/dev/null && [ "$target" -le 40 ] 2>/dev/null; then
      rid="$(active_run_for_agent "$target")"
      if [ -z "$rid" ]; then echo "agent-$target: no active run"; exit 1; fi
    else
      rid="$target"
    fi
    "$GH" run cancel "$rid" --repo "$REPO"
    echo "Cancelled run $rid"
    ;;
  address)
    target="${1:-}"
    if [ "$target" -ge 21 ] 2>/dev/null && [ "$target" -le 40 ] 2>/dev/null; then
      rid="$(active_run_for_agent "$target")"
      if [ -z "$rid" ]; then echo "agent-$target: no active run"; exit 1; fi
    else
      rid="$target"
    fi
    addresses_for_run "$rid"
    ;;
  status)
    active_runs_json | "$PY" -c '
import json,subprocess,sys
repo="aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS"
runs=json.load(sys.stdin)
byn={r["agent"]:r for r in runs if r.get("agent")}
for n in range(21,41):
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
    check_agent_arg "$n"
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
      if ! ssh_agent "$ip" "tar.exe -cf $remote_tar -C C:/mdrg-w1-a$n . 2>&1"; then
        echo "agent-$n: remote tar failed (SSH not ready?)"; continue
      fi
      if scp_from_agent "$ip" "$remote_tar" "$dir/sync.tar" >/dev/null 2>&1; then
        mkdir -p "$dir/workspace"
        "$TAR" -xf "$dir/sync.tar" -C "$dir/workspace" 2>/dev/null || echo "agent-$n: local extract failed"
        rm -f "$dir/sync.tar"
        reports=$(ls "$dir/workspace"/M*.md 2>/dev/null | xargs -n1 basename 2>/dev/null | tr '\n' ' ' || true)
        echo "agent-$n: synced workspace -> $dir/workspace (reports: $reports)"
      else
        echo "agent-$n: scp failed (tar at $remote_tar)"
      fi
    done < "$FLEET_DIR/.active.tmp"
    rm -f "$FLEET_DIR/.active.tmp"
    ;;
  queue)
    n="${1:-}"; raw="${2:-}"
    check_agent_arg "$n"
    rid="$(active_run_for_agent "$n")"
    [ -n "$rid" ] || { echo "agent-$n: no active run" >&2; exit 1; }
    ip="$(ip_for_run "$rid")"
    [ -n "$ip" ] || { echo "agent-$n: no address yet" >&2; exit 1; }
    jsonq="$("$PY" -c 'import json,sys,re
units=[]
for u in (x.strip().upper() for x in sys.argv[1].split(",")):
    if not u: continue
    if not re.fullmatch(r"M(?:0[1-9]|1[0-9]|20)", u):
        print(f"invalid unit: {u}", file=sys.stderr); sys.exit(2)
    if u not in units: units.append(u)
print(json.dumps({"queue": units}))' "$raw")" || exit 2
    ps="New-Item -ItemType Directory -Force -Path 'C:\\mdrg-w1-a$n\\.agent','C:\\ProgramData\\opencode' | Out-Null; \$d='$jsonq'; [IO.File]::WriteAllText('C:\\mdrg-w1-a$n\\.agent\\queue.json',\$d); [IO.File]::WriteAllText('C:\\ProgramData\\opencode\\agent-queue.json',\$d); Write-Output 'QUEUE_SET'"
    enc="$(printf '%s' "$ps" | "$PY" -c 'import base64,sys; print(base64.b64encode(sys.stdin.buffer.read().decode().encode("utf-16le")).decode())')"
    ssh_agent "$ip" "powershell -NoProfile -EncodedCommand $enc"
    echo "agent-$n queue set: $jsonq"
    ;;
  visible)
    only="${1:-}"
    mkdir -p /var/jb/tmp/opencode/visible2
    active_runs_json | "$PY" -c '
import json,sys,subprocess,time,os,base64,re
repo="aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS"
only=sys.argv[1] if len(sys.argv)>1 else ""
data=json.load(sys.stdin)
byn={r["agent"]:r for r in data if r.get("agent")}
key="/var/jb/tmp/opencode/fleet2_ssh/id_ed25519"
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
targets=[int(only)] if (only.isdigit() and 21 <= int(only) <= 40) else sorted(byn)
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
    dst=f"/var/jb/tmp/opencode/visible2/agent-{n}.png"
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
runlist=gh("run","list","--repo",repo,"--workflow","windows-rdp.yml","--limit","60","--json","databaseId,status,conclusion,displayTitle,createdAt,url")
try:
    runs=json.loads(runlist) if runlist.strip() else None
except Exception:
    runs=None
if runs is None:
    print("stats refresh aborted: gh run list failed",file=sys.stderr)
    sys.exit(1)
active={}
for r in runs:
    if r.get("status") not in ("queued","in_progress","waiting","pending","requested"): continue
    m=re.search(r"agent-([0-9]+)\b", r.get("displayTitle",""))
    if m and 21<=int(m.group(1))<=40: active[int(m.group(1))]=r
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
def remote(n):
    ip=ips.get(n,"")
    if not ip: return n,{},"no address"
    ps=("$ErrorActionPreference='SilentlyContinue'; $o=@{}; "
        "$t='C:\\mdrg-w1-a%d\\.agent\\current-task.json'; if (Test-Path $t) { try { $o.task = Get-Content -Raw $t | ConvertFrom-Json } catch { $o.task = $null } }; "
        "$o.sessionId=''; $ss='C:\\mdrg-w1-a%d\\.agent\\session.json'; if (Test-Path $ss) { try { $o.sessionId=[string](Get-Content -Raw $ss | ConvertFrom-Json).sessionId } catch {} }; "
        "$o.reportExists=$false; $o.reportReady=$false; "
        "if ($o.task -and $o.task.report) { $rp=Join-Path 'C:\\mdrg-w1-a%d' ([string]$o.task.report); if (Test-Path -LiteralPath $rp) { $fi=Get-Item -LiteralPath $rp; $o.reportExists=($fi.Length -gt 0); $as=[string]$o.task.assignedAt; if ($as) { try { $ad=[DateTime]::Parse($as).ToUniversalTime(); if ($fi.LastWriteTimeUtc -ge $ad.AddSeconds(-5)) { $o.reportReady=$true } } catch { $o.reportReady=$o.reportExists } } else { $o.reportReady=$o.reportExists } }; if ($o.reportReady) { try { $tx=Get-Content -Raw -LiteralPath $rp -ErrorAction Stop; if ($tx.Length -lt 3000 -or ($tx -match '(?m)^\s*-\s*\[ \]')) { $o.reportReady=$false } } catch { $o.reportReady=$false } } }; "
        "$o.limitCount=0; $o.limitLast=''; $o.limitCurrent=$false; $o.limitSince=''; if ($o.task -and $o.task.assignedAt) { $o.limitSince=[string]$o.task.assignedAt }; "
        "$ws='C:\\mdrg-w1-a%d\\.agent\\watchdog-state.json'; if (Test-Path $ws) { try { $w=Get-Content -Raw $ws | ConvertFrom-Json; if ($w.handledErrors) { foreach ($p in $w.handledErrors.PSObject.Properties) { $v=$p.Value; if ($v -and ($v.limitStatus -or $v.status -in @('detected','checkpointing','shutdown_requested'))) { $at=[string]$v.at; $recent=((-not $o.limitSince) -or ($at -ge $o.limitSince)); if ($recent) { $o.limitCount=[int]$o.limitCount+1; if ($at -and $at -gt [string]$o.limitLast) { $o.limitLast=$at } }; $open=($v.status -in @('detected','checkpointing')); if ($open -and $o.sessionId -and $p.Name.StartsWith([string]$o.sessionId + '|')) { $o.limitCurrent=$true } } } } } catch {} }; "
        "$o | ConvertTo-Json -Depth 6 -Compress") % (n,n,n,n)
    enc=base64.b64encode(ps.encode("utf-16le")).decode()
    cmd=["/var/jb/usr/bin/ssh","-n","-i","/var/jb/tmp/opencode/fleet2_ssh/id_ed25519","-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=no","-o","UserKnownHostsFile=/dev/null","-o","ConnectTimeout=8","-o","BatchMode=yes","-p","22",f"RDP@{ip}","powershell -NoProfile -EncodedCommand "+enc]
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
units={"M01":"asset parity","M02":"localization runtime","M03":"audio","M04":"shaders/materials","M05":"Live2D Cubism","M06":"scenes/prefabs","M07":"decompiled scripts","M08":"Addressables/_R","M09":"textures/sprites","M10":"fonts/TMP","M11":"iOS config","M12":"runtime bootstrap","M13":"save/prefs","M14":"input/UI scaling","M15":"video/media","M16":"cross-platform originals","M17":"icon/splash/packaging","M18":"platform branches","M19":"verification tooling","M20":"gap register"}
last_known_path=os.path.join(fleet,".stats-last-known.json")
try: last_known=json.load(open(last_known_path))
except Exception: last_known={}
lines=[]
for n in range(21,41):
    if n not in active:
        lines.append(f"agent-{n}: no active run")
        continue
    info,err=res.get(n,({},"no data"))
    t=info.get("task") if isinstance(info.get("task"),dict) else None
    u=str(t.get("unit") or "").upper() if t else ""
    status=str(t.get("status") or "").lower() if t else ""
    if not info:
        label=last_known.get(str(n),"unknown"); state=err or "no data"
    else:
        label=f"{u} {units.get(u,'')}".strip() or "starting up"
        if label!="starting up": last_known[str(n)]=label
        cnt=int(info.get("limitCount") or 0)
        if status=="completed": state="done"
        elif info.get("limitCurrent"): state=f"limit (free_limit x{cnt})"
        elif t is None: state="no task"
        elif info.get("reportReady"): state=f"report ready ({status or 'assigned'})"
        else: state="doing task"
        if cnt>0 and not info.get("limitCurrent"): state += f" [had free_limit x{cnt}]"
    lines.append(f"agent-{n}: {label} - {state}")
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
    echo "usage: mdrg-fleet2.sh {status|ensure [21..40]|dispatch <21-40>|cancel <agent|runid>|address <agent|runid>|ssh <agent> [cmd]|sync [agent]|queue <agent> <M01,...>|visible [agent]|runs|refresh-stats}" >&2
    exit 2
    ;;
esac
