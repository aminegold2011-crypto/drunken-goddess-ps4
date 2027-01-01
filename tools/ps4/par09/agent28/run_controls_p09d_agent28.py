#!/usr/bin/env python3
"""par09 P09-D (agent-28): negative/positive controls for the staged movie
freshness verifier (verify_p09d_agent28.py).

Each control builds a throw-away hardlink clone of the extracted canonical
uroot, applies exactly one defect to the clone (unlinking hardlinks before
writing so the real extraction is never modified), runs the verifier
in-process and asserts that the expected check ids fail. The unmodified clone
must PASS (positive control) and the real extraction is canary-checked
(sha256 of manifests + payload samples + file count) before and after.

Usage:
  python tools/ps4/par09/agent28/run_controls_p09d_agent28.py \
      --uroot <extracted/uroot> --stale-manifest <repo/analysis/video/prepared_movies_manifest.json> \
      --original-video-dir <fresh originals> --original-manifest-fresh <fresh e4 manifest> \
      --committed-extracted-manifest <repo/analysis/video/extracted_manifest.json> \
      --clone-root <work dir> --json-out <controls.json>
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent


def load_verifier():
    spec = importlib.util.spec_from_file_location("verify_p09d_agent28", HERE / "verify_p09d_agent28.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_file(path: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def clone_tree_hardlink(src: Path, dst: Path) -> None:
    """Clone a directory tree using hardlinks (fast, no payload duplication)."""
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for root, dirs, files in os.walk(src):
        rel = Path(root).relative_to(src)
        (dst / rel).mkdir(parents=True, exist_ok=True)
        for d in dirs:
            (dst / rel / d).mkdir(exist_ok=True)
        for fn in files:
            sp = Path(root) / fn
            dp = dst / rel / fn
            os.link(sp, dp)


def replace_bytes(path: Path, data: bytes) -> None:
    """Replace a file in the clone: unlink first so a hardlink never writes
    through to the source extraction."""
    if path.exists():
        path.unlink()
    path.write_bytes(data)


def replace_from(path: Path, src: Path) -> None:
    data = src.read_bytes()
    replace_bytes(path, data)


def flip_byte(path: Path, offset: int = 4096) -> None:
    raw = bytearray(path.read_bytes())
    off = min(offset, len(raw) - 1)
    raw[off] ^= 0x01
    replace_bytes(path, bytes(raw))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--stale-manifest", required=True)
    ap.add_argument("--original-video-dir", required=True)
    ap.add_argument("--original-manifest-fresh", required=True)
    ap.add_argument("--committed-extracted-manifest", required=True)
    ap.add_argument("--clone-root", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--keep-clones", action="store_true")
    args = ap.parse_args(argv)

    mod = load_verifier()
    uroot = Path(args.uroot).resolve()
    stale = Path(args.stale_manifest).resolve()
    ovd = Path(args.original_video_dir).resolve()
    omf = Path(args.original_manifest_fresh).resolve()
    cem = Path(args.committed_extracted_manifest).resolve()
    clone_root = Path(args.clone_root).resolve()
    clone_root.mkdir(parents=True, exist_ok=True)

    canary_files = [
        "movies/prepared_movies_manifest.json",
        "assets/prepared_movies_manifest.json",
        "analysis/video/prepared_movies_manifest.json",
        "assets/manifest.json",
        "movies/movie_00.mp4",
        "movies/movie_42.mp4",
        "assets/video/movie_42.mp4",
        "analysis/video/video_inventory.json",
        "eboot.bin",
    ]

    def canary() -> dict[str, Any]:
        return {
            "file_count": sum(1 for _ in uroot.rglob("*") if _.is_file()),
            "hashes": {rel: sha256_file(uroot / rel) for rel in canary_files},
        }

    canary_before = canary()
    stale_sha = sha256_file(stale)
    stale_bytes = stale.stat().st_size

    def run(root: Path) -> dict[str, Any]:
        return mod.run_verification(
            root,
            original_video_dir=ovd,
            original_manifest_fresh=omf,
            committed_extracted_manifest=cem,
            stale_manifest=stale,
            skip_eboot=False,
        )

    clone = clone_root / "tree"
    controls: list[dict[str, Any]] = []

    def rec(name: str, expected: str, res: dict[str, Any], expect_fail_ids: list[str] | None = None, setup: str = "") -> None:
        failed = res["summary"]["failed_ids"]
        if expect_fail_ids is None:
            ok = res["verdict"] == "PASS"
            expect_desc = "PASS"
        else:
            ok = res["verdict"] == "FAIL" and all(fid in failed for fid in expect_fail_ids)
            expect_desc = "FAIL:" + ",".join(expect_fail_ids)
        controls.append(
            {
                "name": name,
                "setup": setup,
                "expected": expect_desc,
                "verdict": res["verdict"],
                "failed_ids": failed,
                "detected_ok": ok,
                "errors_sample": {
                    c["id"]: (c["detail"].get("errors") or [])[:4] for c in res["checks"] if not c["ok"]
                },
            }
        )
        print(f"[{'OK' if ok else 'BAD'}] {name}: verdict={res['verdict']} failed={failed} expected={expect_desc}")

    def reset() -> None:
        shutil.rmtree(clone, ignore_errors=True)
        clone_tree_hardlink(uroot, clone)

    copies = mod.MANIFEST_COPIES

    # POS: untouched hardlink clone
    reset()
    rec("POS_clone_unmodified", "pass", run(clone))

    # NC-01 stale tracked action-policy manifest in all three copies
    reset()
    for rel in copies:
        replace_from(clone / rel, stale)
    rec("NC-01_stale_manifest_all_three", "fail", run(clone), ["manifest_copies", "manifest_semantics", "payload_staging"],
        f"all 3 copies := stale {stale_sha[:16]} ({stale_bytes} B)")

    # NC-02..04 stale manifest in a single copy
    for i, rel in enumerate(copies):
        reset()
        replace_from(clone / rel, stale)
        rec(f"NC-0{2+i}_stale_manifest_only_{rel.split('/')[0]}", "fail", run(clone), ["manifest_copies"],
            f"{rel} := stale {stale_sha[:16]}")

    # NC-05..07 missing manifest copy
    for i, rel in enumerate(copies):
        reset()
        (clone / rel).unlink()
        rec(f"NC-0{5+i}_missing_manifest_{rel.split('/')[0]}", "fail", run(clone), ["manifest_copies"],
            f"{rel} deleted")

    # NC-08..09 tamper payload bytes in movies/ and assets/video/
    reset()
    flip_byte(clone / "movies" / "movie_42.mp4")
    rec("NC-08_tamper_movies_payload", "fail", run(clone), ["payload_staging"], "flip 1 bit movies/movie_42.mp4")

    reset()
    flip_byte(clone / "assets" / "video" / "movie_42.mp4")
    rec("NC-09_tamper_assets_video_payload", "fail", run(clone), ["payload_staging", "bundle_manifest_movies"],
        "flip 1 bit assets/video/movie_42.mp4")

    # NC-10 swap movies payload with the original (non-uniform720) source movie
    reset()
    om = json.loads(omf.read_text(encoding="utf-8"))
    v10 = sorted(om["videos"], key=lambda e: e["index"])[10]
    replace_from(clone / "movies" / "movie_10.mp4", ovd / v10["pak_path"])
    rec("NC-10_movies_payload_replaced_with_original_source", "fail", run(clone), ["payload_staging"],
        f"movies/movie_10.mp4 := original source ({v10['sha256'][:16]})")

    # NC-11 swap two uniform720 payloads (renamed)
    reset()
    replace_from(clone / "movies" / "movie_11.mp4", clone / "movies" / "movie_12.mp4")
    rec("NC-11_movies_payload_swapped_between_movies", "fail", run(clone), ["payload_staging"],
        "movies/movie_11.mp4 := copy of movie_12.mp4")

    # NC-12 consistent digest tamper in all three manifests (change one output sha)
    reset()
    mtext = (clone / copies[0]).read_text(encoding="utf-8")
    man = json.loads(mtext)
    orig_sha = man["videos"][5]["output"]["sha256"]
    man["videos"][5]["output"]["sha256"] = ("0" if orig_sha[0] != "0" else "1") + orig_sha[1:]
    bad = json.dumps(man, indent=2).encode("utf-8")
    for rel in copies:
        replace_bytes(clone / rel, bad)
    rec("NC-12_manifest_output_sha_tamper_all_copies", "fail", run(clone),
        ["manifest_copies", "manifest_semantics", "payload_staging"], "videos[5].output.sha256 flipped in all 3 copies")

    # NC-13 summary output_bytes tamper in all three manifests
    reset()
    man = json.loads((clone / copies[0]).read_text(encoding="utf-8"))
    man["summary"]["output_bytes"] = 1
    bad = json.dumps(man, indent=2).encode("utf-8")
    for rel in copies:
        replace_bytes(clone / rel, bad)
    rec("NC-13_manifest_summary_bytes_tamper_all_copies", "fail", run(clone), ["manifest_copies", "manifest_semantics"],
        "summary.output_bytes := 1 in all 3 copies")

    # NC-14 policy label changed to action in all three manifests
    reset()
    man = json.loads((clone / copies[0]).read_text(encoding="utf-8"))
    man["policy"] = "action"
    bad = json.dumps(man, indent=2).encode("utf-8")
    for rel in copies:
        replace_bytes(clone / rel, bad)
    rec("NC-14_manifest_policy_label_action", "fail", run(clone), ["manifest_copies", "manifest_semantics"],
        "policy := 'action' in all 3 copies")

    # NC-15 drop one video record (84 entries) in all three manifests
    reset()
    man = json.loads((clone / copies[0]).read_text(encoding="utf-8"))
    man["videos"] = man["videos"][:84]
    bad = json.dumps(man, indent=2).encode("utf-8")
    for rel in copies:
        replace_bytes(clone / rel, bad)
    rec("NC-15_manifest_84_videos", "fail", run(clone), ["manifest_semantics"], "videos truncated to 84 in all 3 copies")

    # NC-16 non-transcode action for one record with matching digest recompute attempt
    reset()
    man = json.loads((clone / copies[0]).read_text(encoding="utf-8"))
    man["videos"][3]["action"] = "copy"
    bad = json.dumps(man, indent=2).encode("utf-8")
    for rel in copies:
        replace_bytes(clone / rel, bad)
    rec("NC-16_manifest_non_transcode_action", "fail", run(clone), ["manifest_copies", "manifest_semantics", "payload_staging"],
        "videos[3].action := 'copy' in all 3 copies")

    # NC-17 extra stray mp4 file in movies/
    reset()
    shutil.copyfile(clone / "movies" / "movie_00.mp4", clone / "movies" / "movie_99.mp4")
    rec("NC-17_extra_stray_movie_file", "fail", run(clone), ["payload_staging"], "added movies/movie_99.mp4")

    # NC-18 bundle manifest movie sha tamper
    reset()
    bm = json.loads((clone / "assets" / "manifest.json").read_text(encoding="utf-8"))
    for e in bm["entries"]:
        if e.get("path") == "video/movie_20.mp4":
            e["sha256"] = "0" * 64
            break
    replace_bytes(clone / "assets" / "manifest.json", json.dumps(bm).encode("utf-8"))
    rec("NC-18_bundle_manifest_movie_sha_tamper", "fail", run(clone), ["bundle_manifest_movies"],
        "assets/manifest.json video/movie_20.mp4 sha256 := 0*64")

    # NC-19 bundle manifest movie entry removed
    reset()
    bm = json.loads((clone / "assets" / "manifest.json").read_text(encoding="utf-8"))
    bm["entries"] = [e for e in bm["entries"] if e.get("path") != "video/movie_84.mp4"]
    replace_bytes(clone / "assets" / "manifest.json", json.dumps(bm).encode("utf-8"))
    rec("NC-19_bundle_manifest_movie_entry_removed", "fail", run(clone), ["bundle_manifest_movies"],
        "assets/manifest.json entry video/movie_84.mp4 removed")

    # NC-20 staged original video_inventory.json tampered
    reset()
    flip_byte(clone / "analysis" / "video" / "video_inventory.json", 100)
    rec("NC-20_staged_video_inventory_tamper", "fail", run(clone), ["staged_original_artifacts"],
        "flip 1 bit analysis/video/video_inventory.json")

    # NC-21 assets/video payload set missing one file
    reset()
    (clone / "assets" / "video" / "movie_84.mp4").unlink()
    rec("NC-21_assets_video_missing_payload", "fail", run(clone), ["payload_staging", "bundle_manifest_movies"],
        "deleted assets/video/movie_84.mp4")

    if not args.keep_clones:
        shutil.rmtree(clone, ignore_errors=True)

    canary_after = canary()
    canary_ok = canary_before == canary_after
    detected = sum(1 for c in controls if c["detected_ok"])
    result = {
        "schema": "dgps4.par09.agent28.p09d-controls/1",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tool": "tools/ps4/par09/agent28/run_controls_p09d_agent28.py",
        "inputs": {
            "uroot": str(uroot),
            "stale_manifest": str(stale),
            "stale_manifest_sha256": stale_sha,
            "stale_manifest_bytes": stale_bytes,
            "original_video_dir": str(ovd),
            "original_manifest_fresh": str(omf),
            "committed_extracted_manifest": str(cem),
        },
        "controls_total": len(controls),
        "controls_detected_ok": detected,
        "verdict": "PASS" if detected == len(controls) and canary_ok else "FAIL",
        "source_tree_canary_ok": canary_ok,
        "source_tree_canary": {"before": {"file_count": canary_before["file_count"]}, "after": {"file_count": canary_after["file_count"]}},
        "controls": controls,
    }
    Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"CONTROLS verdict={result['verdict']} detected={detected}/{len(controls)} canary_ok={canary_ok}")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
