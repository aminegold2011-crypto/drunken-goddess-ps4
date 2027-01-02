import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verify_delivery_download as v

WORK = Path(r"D:\fix02_v4\v21\download")
WORK.mkdir(parents=True, exist_ok=True)
DEST = WORK / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
NODE = r"C:\Program Files\nodejs\node.exe"
BRIDGE = Path(__file__).resolve().parent / "gofile_wt_bridge.js"
EXPECTED_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
EXPECTED_BYTES = 2784952320
EXPECTED_MD5 = "2ff15c6578807a96f54cb398f18ca41a"

urls = [
    "https://gofile.io/d/mIkbc6ge",
    "https://gofile.io/d/shdjU7So",
    "https://gofile.io/d/bIQhZEZ8",
]

result = {"urls": urls, "dest": str(DEST), "attempts": []}
for url in urls:
    attempt = {"url": url}
    try:
        resolved = v.resolve_gofile(url, WORK, NODE, BRIDGE, timeout=60)
    except Exception as exc:
        attempt.update({"ok": False, "error": f"resolve exception: {type(exc).__name__}: {exc}"})
        result["attempts"].append(attempt)
        print(json.dumps(attempt), flush=True)
        continue
    safe = {k: val for k, val in resolved.items() if not k.startswith("_")}
    attempt["resolve"] = safe
    print(json.dumps({"resolve": safe}, ensure_ascii=False), flush=True)
    if not resolved.get("ok"):
        attempt["error"] = resolved.get("error")
        result["attempts"].append(attempt)
        continue
    dl = v.download_stream(
        resolved["_link"],
        DEST,
        resolved["_account_token"],
        chunk_size=8 * 1024 * 1024,
        timeout=120.0,
        resume=True,
    )
    attempt["download"] = dl
    print(json.dumps({"download": dl}, ensure_ascii=False), flush=True)
    if not dl.get("ok"):
        attempt["error"] = dl.get("error")
        result["attempts"].append(attempt)
        continue
    size = DEST.stat().st_size
    check = v.stream_hash_file(DEST)
    attempt["local"] = check
    ok = (size == EXPECTED_BYTES and check["sha256"] == EXPECTED_SHA and check["md5"] == EXPECTED_MD5)
    attempt["ok"] = ok
    result["attempts"].append(attempt)
    result["ok"] = ok
    if ok:
        result["file"] = str(DEST)
        break
    attempt["error"] = "local hash/size mismatch"
    try:
        DEST.unlink()
    except Exception:
        pass

result["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
out = WORK / "dl_result.json"
tmp = WORK / "dl_result.json.tmp"
tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
tmp.replace(out)
print(json.dumps({"done": True, "ok": result.get("ok"), "file": result.get("file")}), flush=True)
sys.exit(0 if result.get("ok") else 1)
