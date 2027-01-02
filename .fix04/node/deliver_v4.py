import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verify_delivery_download as v

WORK = Path(r"D:\fix02_v4\delivery_verify")
WORK.mkdir(parents=True, exist_ok=True)
DEST = WORK / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
NODE = r"C:\Program Files\nodejs\node.exe"
BRIDGE = Path(__file__).resolve().parent / "gofile_wt_bridge.js"
URL = "https://gofile.io/d/TL2y6sQI"
EXPECTED_SHA = "9b3519e05a300ece5d09489581e6590b21b192fd2f27e22648d8b54a058c5234"
EXPECTED_BYTES = 2785017856
EXPECTED_MD5 = "864fe6d9e46d15f72b600230db2f2e02"

result = {"url": URL, "dest": str(DEST)}
for old in (DEST, WORK / "dl_result.json"):
    try:
        old.unlink()
    except FileNotFoundError:
        pass

resolved = v.resolve_gofile(URL, WORK, NODE, BRIDGE, timeout=60)
safe = {k: val for k, val in resolved.items() if not k.startswith("_")}
result["resolve"] = safe
print(json.dumps({"resolve": safe}, ensure_ascii=False), flush=True)
if not resolved.get("ok"):
    result["ok"] = False
    result["error"] = resolved.get("error")
else:
    dl = v.download_stream(
        resolved["_link"],
        DEST,
        resolved["_account_token"],
        chunk_size=8 * 1024 * 1024,
        timeout=120.0,
        resume=True,
    )
    result["download"] = dl
    print(json.dumps({"download": dl}, ensure_ascii=False), flush=True)
    if not dl.get("ok"):
        result["ok"] = False
        result["error"] = dl.get("error")
    else:
        check = v.stream_hash_file(DEST)
        result["local"] = check
        result["ok"] = (
            DEST.stat().st_size == EXPECTED_BYTES
            and check["sha256"] == EXPECTED_SHA
            and check["md5"] == EXPECTED_MD5
        )
        if not result["ok"]:
            result["error"] = "fresh download hash/size mismatch"

result["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
out = WORK / "delivery_verify_result.json"
tmp = Path(str(out) + ".tmp")
tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
tmp.replace(out)
print(json.dumps({"done": True, "ok": result.get("ok"), "local": result.get("local")}), flush=True)
sys.exit(0 if result.get("ok") else 1)
