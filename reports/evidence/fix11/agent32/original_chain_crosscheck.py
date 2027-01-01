import hashlib
import json
import subprocess
from pathlib import Path

owner = Path(r"C:\dgps4-a32\work\fix11-32\owner")
lock = json.load(open(owner / "analysis/packaging/release_inputs.lock.json", encoding="utf-8"))
pm = json.load(open(owner / "analysis/video/prepared_movies_manifest.json", encoding="utf-8"))
em = json.load(open(owner / "analysis/video/extracted_manifest.json", encoding="utf-8"))

def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()

extracted_git = subprocess.run(
    ["git", "-C", r"C:\dgps4-a32\repo", "show", "ec68a10c:analysis/video/extracted_manifest.json"],
    capture_output=True, check=True,
).stdout
prepared_git = subprocess.run(
    ["git", "-C", r"C:\dgps4-a32\repo", "show", "ec68a10c:analysis/video/prepared_movies_manifest.json"],
    capture_output=True, check=True,
).stdout

videos = pm["videos"] if isinstance(pm.get("videos"), list) else []
# gather output sha/bytes by path from prepared manifest outputs
out_entries = {}
if isinstance(pm.get("videos"), list):
    for rec in pm["videos"]:
        if not isinstance(rec, dict):
            continue
        outs = []
        if isinstance(rec.get("output"), dict):
            outs.append(rec["output"])
        if isinstance(rec.get("outputs"), list):
            outs.extend(rec["outputs"])
        for o in outs:
            if isinstance(o, dict):
                out_entries[o.get("path") or o.get("name")] = (o.get("bytes"), o.get("sha256"))
# fall back: collect everywhere output sha matches lock bundle records
bundle = [e for e in lock["extras"] if e["origin"] == "bundle"]
pm_json_text = json.dumps(pm)
matched = 0
for e in bundle:
    if e["sha256"] in pm_json_text and str(e["bytes"]) in pm_json_text:
        matched += 1

result = {
    "local_original_cache_present": Path(r"C:\dgps4-cache\original").exists(),
    "remote_agent5_original_cache": {
        "exe_path": r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        "exe_bytes": 151393064,
        "exe_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        "pak_path": r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
        "pak_bytes": 592471391,
        "pak_sha256": "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb",
        "hash_command": "ssh agent-5 certutil -hashfile <path> SHA256",
    },
    "extracted_manifest": {
        "committed_blob_sha256": sha_bytes(extracted_git),
        "owner_file_sha256": sha_bytes((owner / "analysis/video/extracted_manifest.json").read_bytes()),
        "source_pak_sha256": em["source"]["pak"]["sha256"],
        "source_pak_bytes": em["source"]["pak"]["bytes"],
        "summary_file_count": em["summary"]["file_count"],
        "summary_total_bytes": em["summary"]["total_bytes"],
        "source_pak_matches_original": (
            em["source"]["pak"]["sha256"]
            == "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
            and em["source"]["pak"]["bytes"] == 592471391
        ),
    },
    "prepared_manifest": {
        "committed_blob_sha256": sha_bytes(prepared_git),
        "source_manifest_sha256": pm["source_manifest"]["sha256"],
        "source_manifest_matches_extracted_git": pm["source_manifest"]["sha256"] == sha_bytes(extracted_git),
        "lock_prepared_manifest_sha256": lock["prepared_movies_manifest"]["sha256"],
        "committed_matches_lock": sha_bytes(prepared_git) == lock["prepared_movies_manifest"]["sha256"],
    },
    "bundle_lock_vs_prepared_manifest": {
        "bundle_records": len(bundle),
        "bundle_total_bytes": sum(e["bytes"] for e in bundle),
        "records_with_sha_and_bytes_in_prepared_manifest": matched,
        "lock_count_matches_prepared_manifest": len(bundle) == 85,
    },
    "lock_origin_counts": lock["counts"],
}
out = Path(r"C:\dgps4-a32\work\fix11-32\original_chain_crosscheck_agent32.json")
out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2, sort_keys=True))
