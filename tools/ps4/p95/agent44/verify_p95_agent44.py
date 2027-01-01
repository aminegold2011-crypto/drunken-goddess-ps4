#!/usr/bin/env python3
"""agent-44 p95 independent verification (release bundle, PKG payload, crash boot slice).

Subcommands:
  bundle  - verify the committed 2c594d42 refresh bundle against its manifest,
            compare components.json with the gate-generated verdict, and record
            whether the committed analysis/release_gate/final_verdict.json is stale.
  payload - independently audit extracted canonical c1d9a22a / interim 6c411665
            uroot trees against the original UE5 game cache (C:\\dgps4-cache\\original).
  boot    - run dg_boot_slice_cli on the canonical extracted payload, the interim
            payload, and negative controls (boot pins renamed/restored).

No original game binaries are copied into the repository; only hashes/counts are
written to the JSON report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "analysis/video/video_inventory.json": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}
UNIFORM720_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
UNIFORM720_MANIFEST_BYTES = 292017
STALE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
ORIG_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIG_PAK_SHA = "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
ORIG_PAK_BYTES = 592471391
CANON_ELBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
INTERIM_EBOOT_SHA = "7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f"


def sha256_file(path: Path, block: int = 8 * 1024 * 1024) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as fh:
        while True:
            b = fh.read(block)
            if not b:
                break
            h.update(b)
            n += len(b)
    return h.hexdigest(), n


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def walk_files(root: Path) -> dict[str, Path]:
    out = {}
    for base, _dirs, files in os.walk(root):
        for name in files:
            p = Path(base) / name
            out[p.relative_to(root).as_posix()] = p
    return out


def tree_inventory(root: Path) -> dict:
    files = walk_files(root)
    total = 0
    for p in files.values():
        total += p.stat().st_size
    return {"root": str(root), "file_count": len(files), "total_bytes": total}


# --------------------------------------------------------------------------- bundle
def cmd_bundle(args) -> int:
    wt = Path(args.worktree).resolve()
    ev = wt / "analysis/release_gate/final"
    manifest = load_json(ev / "evidence_manifest.json")
    listed = {f["path"]: f for f in manifest["files"]}
    missing, bad = [], []
    for rel, meta in listed.items():
        p = ev / rel
        if not p.is_file():
            missing.append(rel)
            continue
        h, n = sha256_file(p)
        if n != meta["bytes"] or h != meta["sha256"]:
            bad.append({"path": rel, "expected_bytes": meta["bytes"], "bytes": n,
                        "expected_sha256": meta["sha256"], "sha256": h})
    actual = set(walk_files(ev).keys())
    extra = sorted(actual - set(listed.keys()))
    comp_path = ev / "components.json"
    comp = load_json(comp_path)
    comp_sha, comp_bytes = sha256_file(comp_path)
    status_counts, blocker_total = {}, 0
    comp_blockers = []
    for c in comp["components"]:
        status_counts[c["status"]] = status_counts.get(c["status"], 0) + 1
        for b in (c.get("blockers") or []):
            comp_blockers.append((c["id"], b if isinstance(b, str) else str(b)))
            blocker_total += 1
    # Gate-generated verdict (from running release_gate.py on this same bundle)
    gate_path = Path(args.gate_verdict) if args.gate_verdict else None
    gate = load_json(gate_path) if gate_path and gate_path.is_file() else None
    gate_blockers = []
    gate_match = None
    if gate:
        for c in gate.get("components", []):
            for b in (c.get("blockers") or []):
                gate_blockers.append((c["id"], b if isinstance(b, str) else str(b)))
        gate_match = {
            "blockers_equal": gate_blockers == comp_blockers,
            "committed_blocker_count": len(comp_blockers),
            "gate_run_blocker_count": len(gate_blockers),
            "verdict": gate.get("verdict", {}).get("status"),
            "exit_code": gate.get("verdict", {}).get("exit_code"),
            "release_ready": gate.get("verdict", {}).get("release_ready"),
            "host_checks_passed": gate.get("verdict", {}).get("host_checks_passed"),
        }
    # Committed final_verdict.json at analysis/release_gate/final_verdict.json
    stale_path = wt / "analysis/release_gate/final_verdict.json"
    stale = load_json(stale_path)
    stale_sha, stale_bytes = sha256_file(stale_path)
    stale_v = stale.get("verdict", {})
    refresh = load_json(ev / "refresh_run_agent4.json")
    tool_rel = refresh.get("tool")
    tool_sha, tool_bytes = sha256_file(wt / tool_rel) if (wt / tool_rel).is_file() else ("", 0)
    report_path = wt / "reports/tasks/p95.md"
    report_text = report_path.read_text(encoding="utf-8", errors="replace") if report_path.is_file() else ""
    report_claims = {
        "mentions_final_verdict_path": "analysis/release_gate/final_verdict.json" in report_text,
        "mentions_refreshed_bundle": "refreshed evidence" in report_text.lower()
        or "refreshed 29-step" in report_text.lower(),
    }
    # Git lineage facts
    def git(*a):
        cp = subprocess.run(["git", "-C", str(wt), *a], capture_output=True, text=True)
        return cp.returncode, cp.stdout.strip()
    head_rc, head = git("rev-parse", "HEAD")
    _, tags = git("tag", "--list", "ps4-fake-pkg-v2.1")
    tag_commit = None
    if tags:
        rc, out = git("rev-parse", "ps4-fake-pkg-v2.1^{commit}")
        tag_commit = out if rc == 0 else None
    out = {
        "schema": "dgps4.p95.agent44.bundle-audit.v1",
        "worktree": str(wt),
        "head": head,
        "evidence_manifest": {
            "schema": manifest.get("schema"),
            "generated_at": manifest.get("generated_at"),
            "file_count_declared": manifest.get("file_count"),
            "files_listed": len(listed),
            "missing": missing,
            "hash_or_size_mismatches": bad,
            "verified_ok": len(listed) - len(missing) - len(bad),
            "extra_files_not_in_manifest": extra,
        },
        "components": {
            "path": "analysis/release_gate/final/components.json",
            "bytes": comp_bytes,
            "sha256": comp_sha,
            "schema": comp.get("schema"),
            "generated_utc": comp.get("generated_utc"),
            "candidate_tree": comp.get("candidate_tree"),
            "component_count": len(comp.get("components", [])),
            "status_counts": status_counts,
            "blocker_count": blocker_total,
            "gate_run_comparison": gate_match,
        },
        "stale_committed_final_verdict": {
            "path": "analysis/release_gate/final_verdict.json",
            "bytes": stale_bytes,
            "sha256": stale_sha,
            "schema": stale.get("schema"),
            "generated_utc": stale.get("generated_utc"),
            "verdict_status": stale_v.get("status"),
            "exit_code": stale_v.get("exit_code"),
            "release_ready": stale_v.get("release_ready"),
            "blocker_count": len(stale_v.get("blockers", [])),
            "tree": stale.get("tree") or stale.get("candidate_tree"),
            "p85_baseline_sha256": "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304",
            "is_stale_p85_snapshot": stale_sha == "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304",
        },
        "refresh_run": {
            "generated_utc": refresh.get("generated_utc"),
            "tool": tool_rel,
            "tool_sha256_recorded": refresh.get("tool_sha256"),
            "tool_sha256_current": tool_sha,
            "tool_sha_matches": tool_sha == refresh.get("tool_sha256"),
            "tree": refresh.get("tree"),
            "argv": refresh.get("argv"),
        },
        "owner_report_claims": report_claims,
        "git": {
            "head": head,
            "tag_ps4_fake_pkg_v2_1": tag_commit,
            "tip_is_ancestor_of_main": _is_ancestor(wt, head, "origin/main"),
            "p30_75e5882_is_ancestor_of_tip": _is_ancestor(wt, "75e5882", head),
            "p16_7fbce423_is_ancestor_of_tip": _is_ancestor(wt, "7fbce423", head),
            "tag_contains_declared_source_5ad3c14a": _is_ancestor(wt, "5ad3c14a", tag_commit or "HEAD"),
            "tag_merge_base_with_5ad3c14a": git("merge-base", "5ad3c14a", tag_commit or "HEAD")[1],
            "tag_tree_file_count": len(git("ls-tree", "-r", "--name-only", tag_commit or "HEAD")[1].splitlines()),
            "tip_tree_file_count": len(git("ls-tree", "-r", "--name-only", head)[1].splitlines()),
        },
    }
    Path(args.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("head", "evidence_manifest", "components", "stale_committed_final_verdict", "refresh_run", "owner_report_claims", "git")}, indent=2)[:4000])
    return 0


def _is_ancestor(repo: Path, a: str, b: str) -> bool | None:
    cp = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", a, b], capture_output=True)
    if cp.returncode not in (0, 1):
        return None
    return cp.returncode == 0


# --------------------------------------------------------------------------- payload
def cmd_payload(args) -> int:
    canon = Path(args.canon_root).resolve()
    interim = Path(args.interim_root).resolve() if args.interim_root else None
    original = Path(args.original_root).resolve() if args.original_root else None
    tracked_manifest = Path(args.tracked_manifest).resolve() if args.tracked_manifest else None
    cfiles = walk_files(canon)
    out = {
        "schema": "dgps4.p95.agent44.payload-audit.v1",
        "canonical_root": tree_inventory(canon),
        "interim_root": tree_inventory(interim) if interim else None,
        "boot_pins_canonical": {},
        "boot_pins_interim": {},
    }
    for rel, want in BOOT_PINS.items():
        p = canon / rel
        if p.is_file():
            h, n = sha256_file(p)
            out["boot_pins_canonical"][rel] = {"present": True, "bytes": n, "sha256": h, "matches_expected": h == want}
        else:
            out["boot_pins_canonical"][rel] = {"present": False}
    # uniform720 manifest copies in canonical uroot
    manif = []
    for rel, p in sorted(cfiles.items()):
        if p.name == "prepared_movies_manifest.json":
            h, n = sha256_file(p)
            manif.append({"path": rel, "bytes": n, "sha256": h,
                          "is_uniform720_370f53cf": h == UNIFORM720_MANIFEST_SHA and n == UNIFORM720_MANIFEST_BYTES})
    out["canonical_prepared_manifests"] = manif
    out["tracked_repo_prepared_manifest"] = None
    if tracked_manifest and tracked_manifest.is_file():
        h, n = sha256_file(tracked_manifest)
        out["tracked_repo_prepared_manifest"] = {
            "path": str(tracked_manifest), "bytes": n, "sha256": h,
            "is_stale_1df0c144": h == STALE_MANIFEST_SHA,
            "is_uniform720_370f53cf": h == UNIFORM720_MANIFEST_SHA,
        }
    # shaders
    shader_dir = canon / "assets/shaders"
    shaders = []
    if shader_dir.is_dir():
        for p in sorted(shader_dir.iterdir()):
            if p.is_file():
                b = p.read_bytes()
                shaders.append({"name": p.name, "bytes": len(b), "sha256": sha256_bytes(b),
                                "contains_nul": b"\x00" in b,
                                "contains_program_files_git": b"Program Files/Git" in b})
    out["canonical_shaders"] = shaders
    # eboot scans
    def eboot_scan(root: Path):
        p = root / "eboot.bin"
        if not p.is_file():
            return {"present": False}
        b = p.read_bytes()
        i = b.find(b"/app0/assets/shaders")
        return {
            "present": True, "bytes": len(b), "sha256": sha256_bytes(b),
            "magic_hex": b[:4].hex(),
            "count_program_files": b.count(b"Program Files"),
            "count_program_files_git": b.count(b"Program Files/Git"),
            "count_app0_assets_shaders": b.count(b"/app0/assets/shaders"),
            "app0_assets_shaders_offset_hex": hex(i) if i >= 0 else None,
            "app0_assets_shaders_nul_terminated": bool(i >= 0 and b[i + len(b"/app0/assets/shaders"):i + len(b"/app0/assets/shaders") + 1] == b"\x00"),
            "count_OPENH264": b.count(b"OPENH264"),
            "count_WelsCreateDecoder": b.count(b"WelsCreateDecoder"),
            "contains_OPENH264_OFF_msg": b"DG_VIDEO_ENABLE_OPENH264=OFF" in b,
            "count_ps4_gnm_device": b.count(b"ps4 gnm device:"),
            "count_gnm_scene3d": b.count(b"gnm scene3d:"),
        }
    out["canonical_eboot"] = eboot_scan(canon)
    if interim:
        for rel, want in BOOT_PINS.items():
            p = interim / rel
            out["boot_pins_interim"][rel] = {"present": p.is_file()}
        out["interim_eboot"] = eboot_scan(interim)
        im = []
        for rel, p in sorted(walk_files(interim).items()):
            if p.name == "prepared_movies_manifest.json":
                h, n = sha256_file(p)
                im.append({"path": rel, "bytes": n, "sha256": h, "is_stale_1df0c144": h == STALE_MANIFEST_SHA})
        out["interim_prepared_manifests"] = im
    # Movie manifest verification
    man_path = canon / "analysis/video/prepared_movies_manifest.json"
    manifest = load_json(man_path)
    videos = manifest.get("videos", [])
    summary = manifest.get("summary", {})
    inv = load_json(canon / "analysis/video/video_inventory.json")
    inv_movies = inv.get("movies", [])
    out["movie_manifest"] = {
        "schema": manifest.get("schema"),
        "policy": manifest.get("policy"),
        "generated_utc": manifest.get("generated_utc"),
        "source_manifest": manifest.get("source_manifest"),
        "summary": summary,
        "video_count": len(videos),
    }
    inv_by_name = {m["name"]: m for m in inv_movies}
    missing_outputs, bad_outputs, input_mismatch = [], [], []
    total_out = 0
    digest_lines = []
    res_ok = 0
    for v in sorted(videos, key=lambda x: x["index"]):
        rel = v["output_relpath"]
        p = canon / rel
        o = v.get("output", {})
        if not p.is_file():
            missing_outputs.append(rel)
            continue
        h, n = sha256_file(p)
        total_out += n
        if n != o.get("bytes") or h != o.get("sha256"):
            bad_outputs.append({"rel": rel, "expected_bytes": o.get("bytes"), "bytes": n,
                                "expected_sha256": o.get("sha256"), "sha256": h})
        if o.get("width") == 1280 and o.get("height") == 720 and o.get("profile") == "High" and o.get("level") == 40:
            res_ok += 1
        stem = v["filename"]
        if stem.lower().endswith(".mp4"):
            stem = stem[:-4]
        iv = inv_by_name.get(stem)
        i = v.get("input", {})
        if not iv or iv.get("sha256") != i.get("sha256") or iv.get("data_size") != i.get("bytes"):
            input_mismatch.append(v["filename"])
        digest_lines.append(f"{v['index']}\t{v['action']}\t{i.get('sha256')}\t{o.get('sha256')}\t{o.get('bytes')}\n")
    digest = sha256_bytes("".join(digest_lines).encode("ascii"))
    out["movie_manifest"]["outputs"] = {
        "checked": len(videos) - len(missing_outputs),
        "missing": missing_outputs,
        "mismatches": bad_outputs,
        "total_output_bytes": total_out,
        "summary_output_bytes": summary.get("output_bytes"),
        "layout_1280x720_High_L4_0_count": res_ok,
        "pack_digest_recomputed": digest,
        "pack_digest_expected": PACK_DIGEST,
        "pack_digest_matches": digest == PACK_DIGEST,
        "input_mismatches_vs_video_inventory": input_mismatch,
        "input_bytes_sum": sum(v.get("input", {}).get("bytes", 0) for v in videos),
    }
    # Original game comparison
    if original:
        orig_out = {"root": str(original)}
        exe = original / "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
        if exe.is_file():
            h, n = sha256_file(exe)
            orig_out["exe"] = {"path_exists": True, "bytes": n, "sha256": h, "matches_pin": h == ORIG_EXE_SHA}
        else:
            orig_out["exe"] = {"path_exists": False}
        pak_info = inv.get("source", {}).get("pak", {})
        pak = Path(pak_info.get("path", ""))
        if not pak.is_file():
            pak = original / "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
        if pak.is_file():
            h, n = sha256_file(pak)
            orig_out["pak"] = {"bytes": n, "sha256": h, "matches_inventory": h == pak_info.get("sha256") and n == pak_info.get("size_bytes"),
                               "matches_5ce71aed": h == ORIG_PAK_SHA and n == ORIG_PAK_BYTES}
            ok, badm, total = 0, [], 0
            with pak.open("rb") as fh:
                for m in inv_movies:
                    fh.seek(m["data_offset"])
                    b = fh.read(m["data_size"])
                    total += len(b)
                    if sha256_bytes(b) == m["sha256"] and len(b) == m["data_size"]:
                        ok += 1
                    else:
                        badm.append(m["name"])
            orig_out["movie_payloads"] = {"checked": len(inv_movies), "sha256_matched": ok, "mismatches": badm,
                                           "total_bytes": total, "inventory_total_bytes": inv.get("summary", {}).get("total_bytes")}
        else:
            orig_out["pak"] = {"path_exists": False}
        bp = load_json(canon / "analysis/gameplay/blueprint_probe.json")
        tt = load_json(canon / "analysis/gameplay/extracted/event_scripts/title.json")
        orig_out["boot_pin_provenance"] = {
            "blueprint_probe": {"schema": bp.get("schema"), "paks_dir": bp.get("paks_dir"),
                                "packages_scanned": bp.get("packages_scanned"), "packages_ok": bp.get("packages_ok"),
                                "packages_failed": bp.get("packages_failed"),
                                "blueprint_classes": bp.get("blueprint_classes"), "widget_classes": bp.get("widget_classes"),
                                "entries_len": len(bp.get("entries", [])),
                                "entry_package_prefix_/Game/ count": sum(1 for e in bp.get("entries", []) if str(e.get("package", "")).startswith("/Game/"))},
            "title_event_script": {"assetCount": tt.get("assetCount"), "assets": [a.get("name") for a in tt.get("assets", [])],
                                   "classes": sorted(set(a.get("className") for a in tt.get("assets", [])))},
            "video_inventory": {"schema": inv.get("schema"), "movie_count": len(inv_movies),
                                "pak_sha256": pak_info.get("sha256"), "pak_size_bytes": pak_info.get("size_bytes")},
        }
        out["original_game"] = orig_out
    Path(args.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2)[:5000])
    return 0


# --------------------------------------------------------------------------- boot
def run_boot(cli: Path, root: Path, out_dir: Path, timeout: int = 180) -> dict:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    cp = subprocess.run([str(cli), "--repo-root", str(root), "--output-dir", str(out_dir),
                         "--fresh", "--memory-save"], capture_output=True, text=True, timeout=timeout)
    rec = {"rc": cp.returncode, "stdout": cp.stdout}
    sp = out_dir / "summary.json"
    if sp.is_file():
        s = load_json(sp)
        rec["summary"] = {k: s.get(k) for k in ("ok", "reached_title", "error_code", "error_detail", "error",
                                                "ticks", "final_phase", "entered_states", "trace", "logo")}
        rec["assets_loaded"] = sum(1 for a in s.get("assets", []) if a.get("loaded"))
        rec["assets_total"] = len(s.get("assets", []))
    return rec


def cmd_boot(args) -> int:
    cli = Path(args.cli).resolve()
    canon = Path(args.canon_root).resolve()
    out = {"schema": "dgps4.p95.agent44.boot-slice-differential.v1", "cli": str(cli),
           "cli_sha256": sha256_file(cli)[0], "cases": {}}
    scratch = Path(args.scratch).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    out["cases"]["canonical_full"] = run_boot(cli, canon, scratch / "canon_full")
    negatives = [
        ("canonical_minus_all_3_boot_pins", ["all"]),
        ("canonical_minus_blueprint_probe", ["analysis/gameplay/blueprint_probe.json"]),
        ("canonical_minus_title_event_script", ["analysis/gameplay/extracted/event_scripts/title.json"]),
        ("canonical_minus_video_inventory", ["analysis/video/video_inventory.json"]),
    ]
    for name, keys in negatives:
        moved = []
        try:
            for key in keys:
                rels = list(BOOT_PINS) if key == "all" else [key]
                for rel in rels:
                    src = canon / rel
                    dst = canon / (rel + ".a44_moved")
                    os.replace(src, dst)
                    moved.append((src, dst))
            out["cases"][name] = run_boot(cli, canon, scratch / name)
        finally:
            for src, dst in moved:
                if dst.exists():
                    os.replace(dst, src)
    if args.interim_root:
        interim = Path(args.interim_root).resolve()
        out["cases"]["interim_6c411665_full"] = run_boot(cli, interim, scratch / "interim_full")
    # compact stdout lines for readability
    for case in out["cases"].values():
        if isinstance(case.get("stdout"), str):
            case["stdout_tail"] = "\n".join(case["stdout"].splitlines()[:20])
            case.pop("stdout", None)
    Path(args.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    for name, case in out["cases"].items():
        sm = case.get("summary", {})
        print(f"{name}: rc={case['rc']} ok={sm.get('ok')} reached_title={sm.get('reached_title')} "
              f"ticks={sm.get('ticks')} trace={sm.get('trace', {}).get('hash')} "
              f"error={sm.get('error_code')} assets={case.get('assets_loaded')}/{case.get('assets_total')}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bundle")
    b.add_argument("--worktree", required=True)
    b.add_argument("--gate-verdict", default="")
    b.add_argument("--out", required=True)
    b.set_defaults(func=cmd_bundle)
    p = sub.add_parser("payload")
    p.add_argument("--canon-root", required=True)
    p.add_argument("--interim-root", default="")
    p.add_argument("--original-root", default="")
    p.add_argument("--tracked-manifest", default="")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_payload)
    q = sub.add_parser("boot")
    q.add_argument("--cli", required=True)
    q.add_argument("--canon-root", required=True)
    q.add_argument("--interim-root", default="")
    q.add_argument("--scratch", required=True)
    q.add_argument("--out", required=True)
    q.set_defaults(func=cmd_boot)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
