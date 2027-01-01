#!/usr/bin/env python3
"""Delete offline Tailscale RDP nodes (hostname starts agent- or rdp-).
Reads API token from /var/jb/tmp/opencode/ts_api.key by default or --key-file.
Never deletes connected devices or non-RDP hostnames.
"""
import argparse, base64, json, os, time, urllib.error, urllib.request

p = argparse.ArgumentParser()
p.add_argument("--key-file", default="/var/jb/tmp/opencode/ts_api.key")
p.add_argument("--apply", action="store_true", help="actually delete (default dry-run)")
p.add_argument("--delay", type=float, default=0.12)
a = p.parse_args()

tok = open(a.key_file).read().strip()
headers = {"Authorization": "Basic " + base64.b64encode((tok + ":").encode()).decode()}

def api(path, method="GET"):
    req = urllib.request.Request("https://api.tailscale.com/api/v2" + path, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode()
        return json.loads(body) if body.strip() else {}

devs = api("/tailnet/-/devices").get("devices", [])
targets = [d for d in devs if not d.get("connectedToControl") and
           ((d.get("hostname") or "").startswith(("agent-", "rdp-")))]
print(f"total={len(devs)} online={sum(1 for d in devs if d.get('connectedToControl'))} offline_targets={len(targets)} apply={a.apply}")
if not a.apply:
    for d in targets[:20]:
        print("WOULD_DELETE", d.get("id"), d.get("name"))
    raise SystemExit(0)

ok = fail = 0
for i, d in enumerate(targets, 1):
    try:
        api(f"/device/{d['id']}", "DELETE")
        ok += 1
    except urllib.error.HTTPError as e:
        if e.code == 404:
            ok += 1
        else:
            fail += 1
            print(f"FAIL {d.get('name')} HTTP {e.code}")
    time.sleep(a.delay)
    if i % 25 == 0:
        print(f"progress {i}/{len(targets)} ok={ok} fail={fail}", flush=True)
left = api("/tailnet/-/devices").get("devices", [])
print(json.dumps({"removed": ok, "failed": fail, "remaining_total": len(left),
                  "remaining_online": sum(1 for d in left if d.get("connectedToControl"))}, indent=1))
