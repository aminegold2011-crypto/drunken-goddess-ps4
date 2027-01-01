#!/usr/bin/env python3
"""P93-21 positive + negative controls for audit_staging_agent28.py.

Builds hardlink mirrors of the extracted &roof final tree (zero byte
duplication), applies one targeted tamper per control, runs the auditor as a
subprocess and asserts that the expected check id turns FAIL (and the overall
verdict is FAIL).  The untampered real artifact must PASS every check.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
AUDITOR = HERE / "audit_staging_agent28.py"


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        while True:
            b = fh.read(4 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def clone_tree(src: pathlib.Path, dst: pathlib.Path) -> None:
    for dirpath, dirnames, filenames in os.walk(src):
        rel = pathlib.Path(dirpath).relative_to(src)
        (dst / rel).mkdir(parents=True, exist_ok=True)
        for fn in filenames:
            os.link(pathlib.Path(dirpath) / fn, dst / rel / fn)


def replace_in_clone(root: pathlib.Path, rel: str, data: bytes) -> None:
    p = root / rel
    if p.exists():
        p.unlink()  # break hardlink first -- never mutate the source tree
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


def delete_in_clone(root: pathlib.Path, rel: str) -> None:
    p = root / rel
    if p.exists():
        p.unlink()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--candidate-dir", required=True)
    ap.add_argument("--controls-dir", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--extras-source", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--temp", required=True)
    args = ap.parse_args(argv)

    uroot = pathlib.Path(args.uroot)
    cand = pathlib.Path(args.candidate_dir)
    ctrl_dir = pathlib.Path(args.controls_dir)
    spec_path = pathlib.Path(args.spec)
    extras_path = pathlib.Path(args.extras_source)
    temp = pathlib.Path(args.temp)
    if temp.exists():
        shutil.rmtree(temp)
    temp.mkdir(parents=True)

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    extras_doc = json.loads(extras_path.read_text(encoding="utf-8"))
    pkg = cand / spec["candidate"]["pkg_name"]
    elf = cand / "drunken_goddess.elf"
    stale_manifest = pathlib.Path(os.environ.get(
        "AGENT28_STALE_MANIFEST", str(ctrl_dir.parent / "final" / "stale_manifest_origin_main.json")))
    if not stale_manifest.is_file():
        stale_manifest = ctrl_dir / "stale_manifest_origin_main.json"

    base_args = [
        "--uroot", str(uroot),
        "--pkg", str(pkg),
        "--elf", str(elf),
        "--spec", str(spec_path),
        "--extras-source", str(extras_path),
        "--build-info", str(cand / "build-info.txt"),
        "--package-report", str(cand / "package-report.json"),
        "--reproduce", str(cand / "reproduce.sh"),
        "--sha256sums", str(cand / "SHA256SUMS.txt"),
        "--artifact-dir", str(cand),
        "--param-sfo", str(cand / "param.sfo.agent28.bin"),
        "--icon0", str(cand / "icon0.png.agent28.png"),
        "--pkg-validate-log", str(cand / "pkg-validate.agent28.log"),
        "--pkg-listentries-log", str(cand / "pkg-listentries.agent28.txt"),
    ]

    def run_audit(audit_args, out_name):
        out_json = temp / out_name
        cmd = [sys.executable, str(AUDITOR)] + audit_args + ["--out", str(out_json)]
        t0 = time.time()
        proc = subprocess.run(cmd, capture_output=True, text=True)
        elapsed = round(time.time() - t0, 2)
        doc = json.loads(out_json.read_text(encoding="utf-8")) if out_json.is_file() else None
        return proc, elapsed, doc

    # canary: verify the real tree was never modified
    root_snapshot = {rel: (p.stat().st_size, p.stat().st_mtime_ns)
                     for rel, p in ((p.relative_to(uroot).as_posix(), p) for p in uroot.rglob("*") if p.is_file())}

    results = []
    failed_controls = []

    def record(name, proc, elapsed, doc, expected_failed, expect_verdict):
        verdict = doc["verdict"] if doc else "NO_JSON"
        failed_ids = doc["summary"]["failed_ids"] if doc else []
        if expect_verdict == "PASS":
            matched = (proc.returncode == 0 and verdict == "PASS" and not failed_ids)
        else:
            matched = (proc.returncode == 1 and verdict == "FAIL"
                       and all(e in failed_ids for e in expected_failed))
        entry = {
            "name": name, "expect_verdict": expect_verdict,
            "expected_failed_ids": expected_failed,
            "actual_verdict": verdict, "actual_failed_ids": failed_ids,
            "checks_passed": doc["summary"]["checks_passed"] if doc else None,
            "checks_total": doc["summary"]["checks_total"] if doc else None,
            "returncode": proc.returncode, "elapsed_s": elapsed,
            "control_ok": bool(matched),
        }
        results.append(entry)
        if not matched:
            failed_controls.append(name)
            print(f"CONTROL_MISMATCH {name}: expect={expect_verdict}/{expected_failed} "
                  f"got={verdict}/{failed_ids} rc={proc.returncode}")
        else:
            print(f"CONTROL_OK {name}: {verdict} failed={failed_ids[:6]}"
                  f"{'...' if len(failed_ids) > 6 else ''} t={elapsed}s")
        return matched

    # ---------------- positive control ----------------
    proc, elapsed, doc = run_audit(base_args, "positive_final.json")
    record("P0_positive_real_final_c1d9a22a", proc, elapsed, doc, [], "PASS")

    def make_ctrl(name, tampers, arg_overrides=None, expected_failed=None,
                  validate_log=True, listentries_log=True):
        root = temp / ("root_" + name)
        root.mkdir(parents=True)
        clone_tree(uroot, root)
        for t in tampers:
            kind = t[0]
            if kind == "replace":
                replace_in_clone(root, t[1], t[2])
            elif kind == "delete":
                delete_in_clone(root, t[1])
            elif kind == "add":
                replace_in_clone(root, t[1], t[2])
            else:
                raise ValueError(kind)
        a = list(base_args)
        # replace --uroot value
        a[a.index("--uroot") + 1] = str(root)
        for k, v in (arg_overrides or {}).items():
            if k in a:
                if v is None:
                    idx = a.index(k)
                    del a[idx:idx + 2]
                else:
                    a[a.index(k) + 1] = str(v)
            else:
                a += [k, str(v)]
        if not validate_log and "--pkg-validate-log" in a:
            idx = a.index("--pkg-validate-log")
            del a[idx:idx + 2]
        if not listentries_log and "--pkg-listentries-log" in a:
            idx = a.index("--pkg-listentries-log")
            del a[idx:idx + 2]
        proc, elapsed, doc = run_audit(a, name + ".json")
        record(name, proc, elapsed, doc, expected_failed or [], "FAIL")
        shutil.rmtree(root, ignore_errors=True)

    # load real small files
    title_rel = "analysis/gameplay/extracted/event_scripts/title.json"
    blueprint_rel = "analysis/gameplay/blueprint_probe.json"
    tips_rel = "data/gameplay/tips.json"
    manifest_rel = "movies/prepared_movies_manifest.json"
    canonical_manifest_bytes = (uroot / manifest_rel).read_bytes()
    stale_bytes = stale_manifest.read_bytes()
    assert hashlib.sha256(stale_bytes).hexdigest() in spec["uniform720_manifest"]["stale_rejected_sha256"]

    # ---------------- tree controls: boot pins / manifest / extras ----------------
    make_ctrl("N01_boot_pin_missing_title_json", [("delete", title_rel)],
              expected_failed=["boot_pins", "extras_set", "layout_counts"])
    bp = (uroot / blueprint_rel).read_bytes()
    make_ctrl("N02_boot_pin_tampered_blueprint_probe",
              [("replace", blueprint_rel, bp[:100] + bytes([bp[100] ^ 0xFF]) + bp[101:])],
              expected_failed=["boot_pins", "extras_hashes"])
    make_ctrl("N03_stale_manifest_1df0c144_in_movies",
              [("replace", manifest_rel, stale_bytes)],
              expected_failed=["uniform720_manifest_copies", "extras_hashes"])

    # semantic tamper (width 1200 in record 0) on all 3 copies + spec overlay so
    # only the semantic rule catches it (pin updated to tampered bytes).
    mdoc = json.loads(canonical_manifest_bytes.decode("utf-8"))
    mdoc["videos"][0]["output"]["width"] = 1200
    tampered_manifest = (json.dumps(mdoc, indent=2) + "\n").encode("utf-8")
    t_sha = hashlib.sha256(tampered_manifest).hexdigest()
    spec_sem = copy.deepcopy(spec)
    spec_sem["uniform720_manifest"]["canonical_sha256"] = t_sha
    spec_sem["uniform720_manifest"]["bytes"] = len(tampered_manifest)
    spec_sem_path = temp / "spec_manifest_semantic_overlay.json"
    spec_sem_path.write_text(json.dumps(spec_sem, indent=2) + "\n", encoding="utf-8")
    make_ctrl("N04_manifest_semantic_width1200_with_pin_overlay",
              [("replace", "movies/prepared_movies_manifest.json", tampered_manifest),
               ("replace", "assets/prepared_movies_manifest.json", tampered_manifest),
               ("replace", "analysis/video/prepared_movies_manifest.json", tampered_manifest)],
              arg_overrides={"--spec": spec_sem_path},
              expected_failed=["uniform720_manifest_semantics", "extras_hashes"])
    # restore spec overlay? not needed; temp

    m0 = (uroot / "movies" / "movie_00.mp4").read_bytes()
    make_ctrl("N05_movie_payload_tampered_movies_copy",
              [("replace", "movies/movie_00.mp4", m0[:-10] + bytes([m0[-10] ^ 0xFF]) + m0[-9:])],
              expected_failed=["uniform720_movie_payloads", "extras_hashes"])
    m1v = (uroot / "assets" / "video" / "movie_01.mp4").read_bytes()
    make_ctrl("N06_movie_payload_tampered_assets_video_copy",
              [("replace", "assets/video/movie_01.mp4", m1v[:-10] + bytes([m1v[-10] ^ 0xFF]) + m1v[-9:])],
              expected_failed=["uniform720_movie_payloads", "bundle_loose_movies"])
    make_ctrl("N07_movie_missing_movies_copy",
              [("delete", "movies/movie_84.mp4")],
              expected_failed=["uniform720_movie_payloads", "extras_set", "layout_counts"])
    make_ctrl("N08_extra_missing_tips_json",
              [("delete", tips_rel)],
              expected_failed=["extras_set", "extras_hashes", "layout_counts"])
    make_ctrl("N09_extra_unexpected_added",
              [("add", "data/gameplay/agent28_unexpected.json", b"{}\n")],
              expected_failed=["extras_set", "layout_counts"])
    tips = (uroot / tips_rel).read_bytes()
    make_ctrl("N10_extra_tampered_tips_json",
              [("replace", tips_rel, tips + b" ")],
              expected_failed=["extras_hashes", "layout_counts"])
    make_ctrl("N11_shader_tampered_clear_frag",
              [("replace", "assets/shaders/clear.frag.sb",
                bytes([(uroot / "assets/shaders/clear.frag.sb").read_bytes()[0] ^ 0xFF])
                + (uroot / "assets/shaders/clear.frag.sb").read_bytes()[1:])],
              expected_failed=["shaders", "extras_hashes"])

    # ---------------- bundle controls ----------------
    core = (uroot / "assets" / "packs" / "core.dgpack").read_bytes()
    make_ctrl("N12_pack_core_dgpack_tampered",
              [("replace", "assets/packs/core.dgpack",
                core[:100] + bytes([core[100] ^ 0xFF]) + core[101:])],
              expected_failed=["bundle_packs", "metadata_package_report"])
    bm = (uroot / "assets" / "manifest.json").read_bytes()
    make_ctrl("N13_bundle_manifest_tampered",
              [("replace", "assets/manifest.json", bm + b" ")],
              expected_failed=["bundle_manifest", "metadata_package_report"])

    # ---------------- ELF / eboot controls ----------------
    bad_elf = ctrl_dir / "bad_be81fbd2_elf.bin"
    stale_elf = ctrl_dir / "stale_f5f288ed_elf.bin"
    bad_eboot = ctrl_dir / "bad_be81fbd2_eboot.bin"
    stale_eboot = ctrl_dir / "stale_f5f288ed_eboot.bin"
    make_ctrl("N14_eboot_bad_be81fbd2_host_shader_path",
              [("replace", "eboot.bin", bad_eboot.read_bytes())],
              expected_failed=["eboot_identity", "eboot_shader_path", "eboot_no_host_tokens",
                               "elf_eboot_binding"])
    make_ctrl("N15_eboot_stale_clean_f5f288ed",
              [("replace", "eboot.bin", stale_eboot.read_bytes())],
              expected_failed=["eboot_identity", "elf_eboot_binding"])
    make_ctrl("N16_elf_bad_be81fbd2_host_shader_path", [],
              arg_overrides={"--elf": bad_elf},
              expected_failed=["elf_identity", "elf_shader_path", "elf_no_host_tokens",
                               "elf_eboot_binding"])
    make_ctrl("N17_elf_stale_clean_f5f288ed", [],
              arg_overrides={"--elf": stale_elf},
              expected_failed=["elf_identity", "elf_eboot_binding"])
    synthetic_elf = temp / "synthetic_host_token_elf.bin"
    synthetic_elf.write_bytes((cand / "drunken_goddess.elf").read_bytes()
                              + b"C:/Program Files/Git/app0/assets/shaders\x00")
    make_ctrl("N18_elf_synthetic_host_token_appended", [],
              arg_overrides={"--elf": synthetic_elf},
              expected_failed=["elf_identity", "elf_shader_path", "elf_no_host_tokens"])

    # ---------------- PKG controls ----------------
    pkg_test_dir = temp / "pkg_test_label"
    pkg_test_dir.mkdir()
    test_label_pkg = pkg_test_dir / "TEST-INCOMPLETE-NOT-RELEASE-interim-c1d9a22a.pkg"
    os.link(pkg, test_label_pkg)
    make_ctrl("N19_pkg_test_incomplete_label", [],
              arg_overrides={"--pkg": test_label_pkg},
              expected_failed=["package_label"])
    pkg_split_dir = temp / "pkg_split"
    pkg_split_dir.mkdir()
    os.link(pkg, pkg_split_dir / spec["candidate"]["pkg_name"])
    (pkg_split_dir / (spec["candidate"]["pkg_name"] + ".0")).write_bytes(b"")
    make_ctrl("N20_pkg_split_sibling_chunk", [],
              arg_overrides={"--pkg": pkg_split_dir / spec["candidate"]["pkg_name"]},
              expected_failed=["package_not_split"])
    pkg_fake_dir = temp / "pkg_truncated"
    pkg_fake_dir.mkdir()
    fake_pkg = pkg_fake_dir / spec["candidate"]["pkg_name"]
    fake_pkg.write_bytes(bytes.fromhex("7f434e54") + b"\x00" * 1020)
    make_ctrl("N21_pkg_truncated_fake", [],
              arg_overrides={"--pkg": fake_pkg},
              validate_log=False, listentries_log=False,
              expected_failed=["package_identity"])

    # ---------------- metadata / entry controls ----------------
    bi = (cand / "build-info.txt").read_bytes()
    # build-info and package-report tampered copies live outside the tree clone
    bi_split = temp / "build-info-split.txt"
    bi_split.write_bytes(bi.replace(b"split_release=0", b"split_release=1"))
    make_ctrl("N22_build_info_split_release_1", [],
              arg_overrides={"--build-info": bi_split},
              expected_failed=["metadata_build_info"])
    bi_cnt = temp / "build-info-count.txt"
    bi_cnt.write_bytes(bi.replace(b"extra_file_count=321", b"extra_file_count=320"))
    make_ctrl("N23_build_info_extra_count_320", [],
              arg_overrides={"--build-info": bi_cnt},
              expected_failed=["metadata_build_info"])
    pr_raw = (cand / "package-report.json").read_bytes()
    pr_bad = temp / "package-report-bad.json"
    pr_bad.write_bytes(pr_raw.replace(b'"extra_asset_file_count": 321', b'"extra_asset_file_count": 0', 1))
    make_ctrl("N24_package_report_extra_count_0", [],
              arg_overrides={"--package-report": pr_bad},
              expected_failed=["metadata_package_report"])
    fake_sfo = temp / "param-sfo-fake.bin"
    fake_sfo.write_bytes(b"not an sfo")
    make_ctrl("N25_param_sfo_tampered", [],
              arg_overrides={"--param-sfo": fake_sfo},
              expected_failed=["sfo_entry"])
    ic = (cand / "icon0.png.agent28.png").read_bytes()
    bad_icon = temp / "icon0-bad.png"
    bad_icon.write_bytes(ic[:-1] + bytes([ic[-1] ^ 0xFF]))
    make_ctrl("N26_icon0_tampered", [],
              arg_overrides={"--icon0": bad_icon},
              expected_failed=["icon0_entry"])

    # extras source overlay with one wrong hash
    ex_bad = copy.deepcopy(extras_doc)
    ex_bad["files"][0]["sha256"] = "0" * 64
    ex_bad_path = temp / "expected_extras_bad.json"
    ex_bad_path.write_text(json.dumps(ex_bad, indent=2) + "\n", encoding="utf-8")
    make_ctrl("N27_extras_source_expected_hash_wrong", [],
              arg_overrides={"--extras-source": ex_bad_path},
              expected_failed=["extras_hashes"])

    # original inventory coverage control: drop one movie record
    inv_rel = "analysis/video/video_inventory.json"
    inv_doc = json.loads((uroot / inv_rel).read_text(encoding="utf-8"))
    inv_doc["movies"] = inv_doc["movies"][1:]
    make_ctrl("N28_original_inventory_missing_one_movie",
              [("replace", inv_rel, (json.dumps(inv_doc, indent=2) + "\n").encode("utf-8"))],
              expected_failed=["uniform720_original_inventory", "boot_pins"])

    # canary: real tree unchanged
    after_snapshot = {rel: (p.stat().st_size, p.stat().st_mtime_ns)
                      for rel, p in ((p.relative_to(uroot).as_posix(), p) for p in uroot.rglob("*") if p.is_file())}
    canary_ok = root_snapshot == after_snapshot

    summary = {
        "schema": "dgps4.p93.agent28.controls/1",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool": "tools/ps4/p93/agent28/run_controls_agent28.py",
        "auditor": "tools/ps4/p93/agent28/audit_staging_agent28.py",
        "positive_control": results[0],
        "controls_total": len(results),
        "controls_ok": sum(1 for r in results if r["control_ok"]),
        "negative_controls": len(results) - 1,
        "negative_controls_ok": sum(1 for r in results[1:] if r["control_ok"]),
        "mismatched_controls": failed_controls,
        "real_tree_unmodified_canary": canary_ok,
        "results": results,
    }
    outp = pathlib.Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"CONTROLS {summary['controls_ok']}/{summary['controls_total']} ok; "
          f"negative {summary['negative_controls_ok']}/{summary['negative_controls']}; "
          f"canary={canary_ok}")
    ok = (not failed_controls) and canary_ok and results[0]["control_ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
