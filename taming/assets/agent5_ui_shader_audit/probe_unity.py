import os, json, glob, datetime, urllib.request

def exists(p):
    return os.path.exists(p)

cands = [
    r"C:\Program Files\Unity Hub",
    r"C:\Program Files\Unity Hub\version",
    r"C:\Program Files\Unity",
    r"C:\Program Files\Unity 6000.0.85f1",
    r"C:\Unity6000",
    r"C:\Unity6000\Editor\Unity.exe",
    r"C:\Unity6000\Editor\Data",
    r"C:\taming\unity",
    r"C:\taming\unity\editor",
    r"C:\ProgramData\Unity",
]
res = {"probed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "paths": {}}
for p in cands:
    res["paths"][p] = {"exists": exists(p)}
    if os.path.isdir(p):
        try:
            res["paths"][p]["entries"] = sorted(os.listdir(p))[:12]
        except OSError as e:
            res["paths"][p]["error"] = str(e)
hubver = r"C:\Program Files\Unity Hub\version"
if os.path.isfile(hubver):
    res["hub_version"] = open(hubver, encoding="utf-8", errors="replace").read().strip()

# Unity Hub logs: selected lines only
hub_log_dir = r"C:\Users\RDP\AppData\Roaming\UnityHub\logs"
res["hub_log_dir"] = hub_log_dir
res["hub_logs"] = {}
if os.path.isdir(hub_log_dir):
    for f in sorted(os.listdir(hub_log_dir)):
        p = os.path.join(hub_log_dir, f)
        if f.endswith(".json") or f.endswith(".log"):
            try:
                txt = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
            keep = [ln for ln in lines if any(k in ln.lower() for k in ("license", "eula", "self-install", "print-target", "unity.exe", "firsttime", "editor", "not configured", "warn"))]
            res["hub_logs"][f] = {"bytes": len(txt), "line_count": len(lines), "selected_lines": keep[:12]}
fts = r"C:\Users\RDP\AppData\Roaming\UnityHub\firstTimeSettings.json"
if os.path.isfile(fts):
    try:
        res["first_time_settings"] = json.load(open(fts, encoding="utf-8"))
    except Exception as e:
        res["first_time_settings_error"] = str(e)
lic_dir = r"C:\Users\RDP\AppData\Local\Unity\licenses"
res["licenses_dir"] = {"path": lic_dir, "exists": os.path.isdir(lic_dir)}
if os.path.isdir(lic_dir):
    entries = []
    for r, ds, fs in os.walk(lic_dir):
        for f in fs:
            entries.append(os.path.relpath(os.path.join(r, f), lic_dir))
    res["licenses_dir"]["files"] = entries
lic_log = r"C:\Users\RDP\AppData\Local\Unity\Unity.Licensing.Client.log"
res["licensing_log"] = {"path": lic_log, "exists": os.path.isfile(lic_log)}
if os.path.isfile(lic_log):
    txt = open(lic_log, encoding="utf-8", errors="replace").read()
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    res["licensing_log"]["bytes"] = len(txt)
    res["licensing_log"]["line_count"] = len(lines)
    res["licensing_log"]["selected_lines"] = [ln for ln in lines if any(k in ln.lower() for k in ("warn", "error", "license server", "floating"))][:12]
# disk free
import shutil
du = shutil.disk_usage("C:\\")
res["c_free_bytes"] = du.free
res["c_total_bytes"] = du.total
# installer HEAD
url = "https://download.unity3d.com/download_unity/ee7790f1426a/Windows64EditorInstaller/UnitySetup64-6000.0.85f1.exe"
try:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "tam05-agent5-probe/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        res["installer_head"] = {"url": url, "status": resp.status, "content_length": resp.headers.get("Content-Length"), "last_modified": resp.headers.get("Last-Modified"), "final_url": resp.geturl()}
except Exception as e:
    res["installer_head"] = {"url": url, "error": type(e).__name__ + ": " + str(e)[:200]}

out = r"C:\taming\work-agent5\unity_probe.json"
json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
print(json.dumps(res, indent=1)[:6000])
