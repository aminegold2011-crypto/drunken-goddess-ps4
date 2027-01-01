#!/usr/bin/env python3
"""Independent provenance/integrity audit of the tam12 merged Taming candidate.

Checks (no git commands needed; reads local worktrees of the source branches):
  1. every candidate file sha256/bytes against manifest.json and the deterministic
     bundle hash over sorted (relpath, NUL, raw sha256 digest) entries;
  2. every manifest payload entry against the claimed source branch worktree
     (tam02/tam04/tam05/tam05-scene/tam09/tam10/tam11/tam12-markers + a52 shader
     replacements), and candidate files against the freshly generated raw388
     marker overrides;
  3. no extra/untracked payload files; deletions.json matches manifest deletions;
  4. no hard markers in any candidate C# file, active marker counts for the four
     marker files, no wip_partial promotion, no tam08 DemoShowcase file;
  5. source collisions and their resolution (latest clean wins).

Usage:
  python audit_candidate_provenance.py --candidate <tam12/candidate> \
      --work C:\\dgps4-a26\\work --markers C:\\taming\\a26\\markers_raw388 \
      --raw388 C:\\taming\\s527707-raw\\Assets\\Scripts\\Assembly-CSharp \
      --json-out <out.json>
"""
import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HARD = re.compile(r"/\*Error\b|Error near IL_|Stack underflow|^\s*void\s+\w+\s*=", re.MULTILINE)
ACTIVE = ("//IL_", "NoteDecompilerIssue", "Method not found @")

# manifest source -> relative directory under --work (worktree root) and payload subdir
SRC_MAP = {
    "tam02": ("wt_a26_tam02", "taming/overrides"),
    "tam04": ("wt_a26_tam04", "taming/project"),
    # tam05 overlay is applied to export run 52770793666 by apply_tam05, which
    # normalizes project GUIDs; the normalized result is the tam07 base candidate.
    "tam05": ("wt_a26_tam07", "taming/tam07/candidate/taming-overrides"),
    "tam05-scene": ("wt_a26_tam07", "taming/tam07/candidate/taming-overrides"),
    "tam09": ("wt_a26_tam09", "taming/overrides"),
    "tam10": ("wt_a26_tam10", "taming/overrides"),
    "tam11": ("wt_a26_tam11", "taming/overrides"),
}
REPLACEMENTS = {
    "Assets/Shader/UI_HeartSaturation.shader": ("wt_a26_a52", "taming/tam12/agent-52/candidate_fix/taming-overrides"),
    "Assets/Shader/UI_Multiply.shader": ("wt_a26_a52", "taming/tam12/agent-52/candidate_fix/taming-overrides"),
}


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True, help="tam12/candidate directory")
    ap.add_argument("--work", required=True, help="directory containing wt_a26_* worktrees")
    ap.add_argument("--markers", required=True, help="freshly generated raw388 marker override root")
    ap.add_argument("--raw388", required=True, help="pristine raw388 Assembly-CSharp dir")
    ap.add_argument("--json-out", required=True)
    args = ap.parse_args()

    cand = Path(args.candidate).resolve()
    work = Path(args.work).resolve()
    markers = Path(args.markers).resolve()
    raw = Path(args.raw388).resolve()

    manifest = json.loads((cand / "taming-overrides" / "manifest.json").read_text(encoding="utf-8"))
    deletions = json.loads((cand / "taming-overrides" / "deletions.json").read_text(encoding="utf-8"))
    bundle_doc = json.loads((cand.parent / "evidence" / "candidate_bundle_manifest.json").read_text(encoding="utf-8"))

    # 1. candidate bundle files, bytes, deterministic bundle hash
    files = sorted(p for p in cand.rglob("*") if p.is_file())
    total_bytes = sum(p.stat().st_size for p in files)
    bh = hashlib.sha256()
    actual_entries = {}
    for p in files:
        rel = p.relative_to(cand).as_posix()
        digest = hashlib.sha256(p.read_bytes()).digest()
        bh.update(rel.encode("utf-8") + b"\0" + digest)
        actual_entries[rel] = {"bytes": p.stat().st_size, "sha256": digest.hex()}
    bundle_sha = bh.hexdigest()

    # 2. manifest payload entries
    payload_dir = cand / "taming-overrides"
    expected_payload_files = set()
    prov_mismatch = []
    prov_ok = Counter()
    for rec in manifest["files"]:
        path = rec["path"]
        expected_payload_files.add(path)
        fp = payload_dir / path
        if not fp.is_file():
            prov_mismatch.append({"path": path, "reason": "missing payload file", "source": rec["source"]})
            continue
        data = fp.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        if len(data) != rec["bytes"] or sha != rec["sha256"]:
            prov_mismatch.append({"path": path, "reason": "manifest sha/bytes mismatch", "source": rec["source"],
                                  "actual_bytes": len(data), "actual_sha": sha})
            continue
        src = rec["source"]
        if src == "tam12-markers":
            src_file = markers / path
        elif path in REPLACEMENTS:
            wr, sub = REPLACEMENTS[path]
            src_file = work / wr / sub / path
        else:
            wr, sub = SRC_MAP[src]
            src_file = work / wr / sub / path
        if not src_file.is_file():
            prov_mismatch.append({"path": path, "reason": "source file missing", "source": src,
                                  "expected_source_path": str(src_file)})
            continue
        src_sha = sha_file(src_file)
        if sha != src_sha:
            prov_mismatch.append({"path": path, "reason": "payload differs from claimed source branch",
                                  "source": src, "manifest_sha": rec["sha256"], "source_sha": src_sha,
                                  "expected_source_path": str(src_file)})
        else:
            prov_ok[src] += 1

    # extra files under payload dir beyond manifest + 3 metadata files
    extra_payload = sorted(
        p.relative_to(payload_dir).as_posix()
        for p in payload_dir.rglob("*") if p.is_file()
        and p.relative_to(payload_dir).as_posix() not in expected_payload_files
        and p.relative_to(payload_dir).as_posix() not in ("manifest.json", "deletions.json", "README.md")
    )

    # deletions consistency (manifest uses "deletions", deletions.json uses "delete")
    del_from_manifest = sorted(manifest.get("deletions", []))
    if isinstance(deletions, list):
        del_doc = deletions
    else:
        del_doc = deletions.get("delete", deletions.get("deletions", []))
    del_doc_sorted = sorted(x if isinstance(x, str) else x.get("path") for x in del_doc)

    # informational: raw tam05 branch overlay differs on GUID-normalized files
    raw_tam05 = work / "wt_a26_tam05" / "taming/assets/overlay"
    tam05_raw_diff = []
    for rec in manifest["files"]:
        if rec["source"] != "tam05" or rec["path"] in REPLACEMENTS:
            continue
        rp = raw_tam05 / rec["path"]
        if rp.is_file() and sha_file(rp) != rec["sha256"]:
            tam05_raw_diff.append(rec["path"])

    # bundle manifest consistency
    bm_entries = {e["path"]: (e["bytes"], e["sha256"]) for e in bundle_doc.get("entries", [])}
    bundle_manifest_mismatch = [
        rel for rel, v in actual_entries.items()
        if bm_entries.get(rel) != (v["bytes"], v["sha256"])
    ]
    bundle_manifest_extra = sorted(set(bm_entries) - set(actual_entries))

    # 3. hard markers / active markers in candidate .cs files
    hard_files = {}
    marker_counts = {}
    for p in cand.rglob("*.cs"):
        rel = p.relative_to(payload_dir).as_posix() if payload_dir in p.parents else p.relative_to(cand).as_posix()
        txt = p.read_text(encoding="utf-8", errors="replace")
        hm = len(HARD.findall(txt))
        mk = sum(txt.count(m) for m in ACTIVE)
        if hm:
            hard_files[rel] = hm
        if mk:
            marker_counts[rel] = mk

    # 4. wip_partial non-promotion + tam08 exclusion + collision resolution
    wip_hashes = defaultdict(list)
    wip_dirs = [
        ("tam02", work / "wt_a26_tam02" / "taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp"),
        ("tam09", work / "wt_a26_tam09" / "taming/tam09/wip_partial/Assets/Scripts/Assembly-CSharp"),
        ("tam10", work / "wt_a26_tam10" / "taming/tam10/wip_partial/Assets/Scripts/Assembly-CSharp"),
        ("tam11", work / "wt_a26_tam11" / "taming/tam11/wip_partial"),
    ]
    wip_promoted = []
    for label, root in wip_dirs:
        if not root.is_dir():
            continue
        for p in root.rglob("*.cs"):
            data = p.read_bytes()
            wip_hashes[hashlib.sha256(data).hexdigest()].append("%s:%s" % (label, p.relative_to(root).as_posix()))
    for rec in manifest["files"]:
        fp = payload_dir / rec["path"]
        if not fp.is_file():
            continue
        sha = sha_file(fp)
        if sha in wip_hashes:
            # exclude legitimate clean overrides whose content coincides with raw388
            raw_rel = rec["path"].replace("Assets/Scripts/Assembly-CSharp/", "", 1)
            same_as_raw = (raw / raw_rel).is_file() and sha_file(raw / raw_rel) == sha
            wip_promoted.append({"path": rec["path"], "sha256": sha, "matches_wip": wip_hashes[sha],
                                 "same_as_raw388": same_as_raw})

    demo_files = sorted(rec["path"] for rec in manifest["files"] if "DemoShowcase" in rec["path"])

    # source collisions
    by_path = defaultdict(list)
    for rec in manifest["files"]:
        by_path[rec["path"]].append(rec["source"])
    collisions = {k: v for k, v in by_path.items() if len(v) > 1}
    # LockerHotspot explicitly expected from tam02 and tam11, candidate must equal tam11
    locker = payload_dir / "Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerHotspot.cs"
    locker_record = next((r for r in manifest["files"] if r["path"] == "Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerHotspot.cs"), None)
    locker_src = work / "wt_a26_tam11" / "taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerHotspot.cs"
    locker_ok = bool(locker_record and locker_record["source"] == "tam11" and locker.is_file()
                     and locker_src.is_file() and sha_file(locker) == sha_file(locker_src))

    report = {
        "schema": "tam12-agent26-candidate-provenance/1",
        "candidate": str(cand),
        "bundle": {
            "files": len(files),
            "bytes": total_bytes,
            "bundle_sha256": bundle_sha,
            "matches_owner_bundle_manifest": (
                len(files) == bundle_doc.get("files")
                and total_bytes == bundle_doc.get("bytes")
                and bundle_sha == bundle_doc.get("bundle_sha256")
            ),
            "bundle_manifest_mismatch": bundle_manifest_mismatch,
            "bundle_manifest_extra": bundle_manifest_extra,
        },
        "manifest": {
            "payload_files": len(manifest["files"]),
            "payload_bytes": sum(r["bytes"] for r in manifest["files"]),
            "by_source": dict(Counter(r["source"] for r in manifest["files"])),
            "by_action": dict(Counter(r["action"] for r in manifest["files"])),
            "all_payload_sha_and_provenance_ok": not prov_mismatch,
            "provenance_ok_by_source": dict(prov_ok),
            "provenance_mismatches": prov_mismatch,
            "extra_payload_files": extra_payload,
            "deletions": del_from_manifest,
            "deletions_json_matches": del_from_manifest == del_doc_sorted,
            "labels": sorted(manifest.get("labels", {}).keys()),
            "replacements": manifest.get("replacements", []),
            "tam05_raw_branch_guid_normalized_files": sorted(tam05_raw_diff),
        },
        "markers": {
            "candidate_cs_files": sum(1 for _ in cand.rglob("*.cs")),
            "hard_marker_files": hard_files,
            "active_markers_by_file_nonzero": marker_counts,
            "active_markers_total": sum(marker_counts.values()),
        },
        "guards": {
            "wip_partial_hash_matches_in_candidate": wip_promoted,
            "tam08_demoshowcase_files_in_candidate": demo_files,
            "source_collisions": collisions,
            "lockerhotspot_from_tam11_ok": locker_ok,
            "lockerhotspot_manifest_source": locker_record["source"] if locker_record else None,
        },
    }
    Path(args.json_out).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({
        "bundle": report["bundle"],
        "manifest": {k: report["manifest"][k] for k in (
            "payload_files", "payload_bytes", "by_source", "by_action",
            "all_payload_sha_and_provenance_ok", "extra_payload_files",
            "deletions_json_matches", "labels")},
        "markers": {"candidate_cs_files": report["markers"]["candidate_cs_files"],
                    "hard_marker_files": hard_files,
                    "active_markers_by_file_nonzero": marker_counts,
                    "active_markers_total": report["markers"]["active_markers_total"]},
        "guards": report["guards"],
    }, indent=1)[:4000])


if __name__ == "__main__":
    main()
