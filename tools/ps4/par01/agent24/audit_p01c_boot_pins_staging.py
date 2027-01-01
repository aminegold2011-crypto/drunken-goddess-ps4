#!/usr/bin/env python3
"""P01-C original-vs-port parity audit (par01, agent-24).

Covers row P01-C of docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:
  "Boot-file pins and negative control: verify the 3 boot-file pins
   (blueprint_probe f65d1295, title f393fbe3, video_inventory a706f8b9 -- or the
   current p93 pins) and 321-extra staging against real hashes and original
   prerequisites; run a negative control (remove one boot file / stale manifest)
   and confirm failure is detected."

What this tool does (stdlib only, fail-closed):
  1. Re-runs the independent p93 staging/payload auditor (agent-24) against the
     extracted /app0 tree (321 extras, 3 boot pins, uniform720 manifests, 85
     movies, 7 shaders, 10 packs, assets manifest, core app files).
  2. Verifies the 3 boot-file pins against the ORIGINAL game cache by comparing
     the pinned bytes with artifacts regenerated from
     C:\\dgps4-cache\\original via the committed extraction tools:
       - blueprint_probe.json  (tools/ue5/blueprint_probe, CUE4Parse 1.2.2)
       - extracted/event_scripts/title.json (tools/gameplay/GameplayExtractor)
       - video_inventory.json  (tools/video/extract_video.py against original pak)
     and checks boot-required records inside each pinned file.
  3. Verifies 321-extra staging against original prerequisites:
       - exact path set / bytes / sha256 / prefix counts;
       - uniform720 manifest inputs vs original pak movie payload hashes;
       - manifest pack digest, source_manifest pin, 3 identical copies;
       - boot_config.json logo media metadata vs original logo payloads and
         video_inventory, plus the 5 boot widget layouts;
       - regenerated GameplayExtractor output vs pinned extras.
  4. Runs the real boot-slice binary (dg_boot_slice_cli) on the canonical tree
     (positive control) and on hardlink-cloned negative-control trees:
       missing boot pin (each of the 3), stale manifest 1df0c144, tampered
       blueprint_probe, tampered video_inventory logo hash, missing boot_config,
       missing widget layout, missing non-boot extras.
     Every negative control is checked for detection by both the boot runtime
     (where applicable) and the payload/staging detector.

Stdlib only.  Exit codes: 0 all checks PASS, 1 any check FAIL, 2 input error.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SCHEMA = "dgps4.par01.agent24.p01c-audit/1"
HERE = Path(__file__).resolve().parent
P93_TOOL = HERE.parents[1] / "p93" / "agent24" / "audit_staging_payload_agent24.py"
DEFAULT_CONTRACT = HERE.parents[1] / "p93" / "agent24" / "contract_default.json"

ORIGINAL_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIGINAL_EXE_BYTES = 151393064
ORIGINAL_PAK_SHA = "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
ORIGINAL_PAK_BYTES = 592471391
ORIGINAL_MOVIES_TOTAL = 484012981
BOOT_SLICE_EXPECT = {
    "ok": "true",
    "reached_title": "true",
    "final_phase": "title",
    "trace_hash": "f476557f2ade1144",
    "ticks": "2482",
    "assets_loaded": "12/12",
}
BOOT_REQUIRED_EXTRAS = [
    "data/config/boot_config.json",
    "analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json",
    "analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_LanguageSelect.json",
    "analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json",
    "analysis/ui/layouts/widgets/Bacchus/Art/UI/Logo/WB_Title_Logo.json",
    "analysis/ui/layouts/widgets/Bacchus/Art/UI/Setting/WB_Setting.json",
]
BOOT_TITLE_SCRIPTS = [
    "CS_Title_NewGame",
    "CS_Title_Continue",
    "CS_Title_Settings",
    "CS_Title_Exit",
]
BOOT_PROBE_ASSETS = ["Boot.umap", "BP_GameMode_Boot", "BP_PlayerController_Boot"]
VIDEO_FIELDS = [
    "name",
    "category",
    "relative_path",
    "pak_path_relative_to_mount",
    "encoded_entry_offset_in_index",
    "encoded_entry_offset_in_file",
    "encoded_entry_bits",
    "entry_header_offset",
    "data_offset",
    "data_size",
    "compression",
    "encrypted",
    "sha256",
    "ftyp_box",
    "local_header_verified",
]


def utcnow() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hash_file(path: Path) -> tuple[int, str]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as fh:
        while True:
            b = fh.read(4 * 1024 * 1024)
            if not b:
                break
            h.update(b)
            n += len(b)
    return n, h.hexdigest()


def load_p93_module():
    if not P93_TOOL.is_file():
        raise FileNotFoundError(f"p93 auditor missing: {P93_TOOL}")
    spec = importlib.util.spec_from_file_location("p93_agent24_audit", str(P93_TOOL))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def find_probe_record(entries, asset_id: str):
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        asset = entry.get("asset", "")
        if asset_id == "Boot.umap":
            if asset == "Bacchus/Maps/Boot.umap":
                return entry
        else:
            suffix = asset_id + ".uasset"
            if asset.endswith(suffix) and (
                len(asset) == len(suffix) or asset[-len(suffix) - 1] == "/"
            ):
                return entry
    return None


def probe_record_valid(entry) -> bool:
    if not isinstance(entry, dict):
        return False
    for key in ("generated_class", "kind", "parent"):
        v = entry.get(key)
        if not isinstance(v, str) or not v.strip():
            return False
    ec = entry.get("export_count")
    return isinstance(ec, int) and not isinstance(ec, bool) and ec > 0


def parse_kv_stdout(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def run_boot_slice(exe: Path, tree: Path, out_dir: Path, timeout: int = 180) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    argv = [
        str(exe),
        "--repo-root",
        str(tree),
        "--output-dir",
        str(out_dir),
        "--memory-save",
        "--no-write-outputs",
    ]
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout, errors="replace"
        )
        rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        rc, stdout, stderr = -9, (exc.stdout or "") if isinstance(exc.stdout, str) else "", "timeout"
    elapsed = round(time.monotonic() - t0, 3)
    kv = parse_kv_stdout(stdout)
    return {
        "argv": argv,
        "exit_code": rc,
        "elapsed_seconds": elapsed,
        "stdout": stdout,
        "stderr": stderr,
        "keys": kv,
    }


def lightweight_detector(
    root: Path, contract: dict, stale_manifest_bytes: bytes | None
) -> dict:
    """Fast fail-closed detector over the 321 extras + 3 boot pins + manifest copies.

    Hashes ~191 MB of extras (not the 2.5 GB asset packs) so negative controls
    can run quickly while still exercising the staging/payload detector.
    """
    findings = []
    extras_meta = contract["extras"]["files"]
    missing = []
    mismatched = []
    checked = 0
    for f in extras_meta:
        rel = f["path"]
        p = root / rel
        if not p.is_file():
            missing.append(rel)
            continue
        size, sha = hash_file(p)
        checked += 1
        if f.get("bytes") is not None and size != f["bytes"]:
            mismatched.append({"path": rel, "why": "bytes", "actual": size, "expected": f["bytes"]})
        if f.get("sha256") is not None and sha != f["sha256"]:
            mismatched.append({"path": rel, "why": "sha256", "actual": sha, "expected": f["sha256"]})
    if missing:
        findings.append(f"missing_extras:{len(missing)}")
    if mismatched:
        findings.append(f"mismatched_extras:{len(mismatched)}")
    # Manifest copies: all 3 must exist, be identical, not stale, and match policy.
    manifest_paths = contract["movie_manifest"]["copies"]
    stale_sha = contract["movie_manifest"]["stale_action"]["sha256"]
    manifest_shas = {}
    for rel in manifest_paths:
        p = root / rel
        if not p.is_file():
            manifest_shas[rel] = None
            continue
        manifest_shas[rel] = sha256_bytes(p.read_bytes())
    live = [v for v in manifest_shas.values() if v]
    if len(live) != len(manifest_paths):
        findings.append("manifest_missing")
    elif len(set(live)) != 1:
        findings.append("manifest_copies_differ")
    elif live[0] == stale_sha:
        findings.append("stale_manifest_1df0c144")
    elif contract["movie_manifest"].get("expected_manifest_sha") and live[0] != contract["movie_manifest"]["expected_manifest_sha"]:
        findings.append("manifest_unexpected_sha")
    if stale_manifest_bytes is not None and live and live[0] == sha256_bytes(stale_manifest_bytes):
        if "stale_manifest_1df0c144" not in findings:
            findings.append("stale_manifest_bytes")
    return {
        "detected": bool(findings),
        "findings": findings,
        "extras_checked": checked,
        "missing": missing[:20],
        "mismatched": mismatched[:20],
        "manifest_shas": manifest_shas,
    }


def clone_tree_hardlink(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    count = 0
    for dp, _dns, fns in os.walk(src):
        rel_dir = os.path.relpath(dp, src)
        target_dir = dst if rel_dir == "." else dst / rel_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        for fn in fns:
            s = Path(dp) / fn
            t = target_dir / fn
            try:
                os.link(s, t)
            except OSError as exc:
                raise RuntimeError(f"hardlink failed for {s} -> {t}: {exc}") from exc
            count += 1
    if count == 0:
        raise RuntimeError(f"no files cloned from {src}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tree", required=True, help="Extracted canonical /app0 uroot tree")
    ap.add_argument("--contract", default=str(DEFAULT_CONTRACT))
    ap.add_argument("--validate-sb", required=True, help="Path to scripts/ps4/opengnm/validate_sb.py")
    ap.add_argument("--original-root", required=True, help="C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK")
    ap.add_argument("--regen-bp", help="blueprint_probe.json regenerated from original Paks")
    ap.add_argument("--regen-extracted", help="GameplayExtractor output dir regenerated from original")
    ap.add_argument("--regen-video-json", help="extract_video.py --json-out output")
    ap.add_argument("--regen-video-dir", help="extract_video.py --out directory")
    ap.add_argument("--stale-manifest", help="Stale action-policy manifest (1df0c144) file")
    ap.add_argument("--boot-slice", help="dg_boot_slice_cli executable")
    ap.add_argument("--work-dir", help="Scratch dir for hardlink negative-control trees")
    ap.add_argument("--skip-p93", action="store_true", help="Skip full p93 tree audit")
    ap.add_argument("--out", help="Write JSON report")
    args = ap.parse_args(argv)

    tree = Path(args.tree).resolve()
    contract_path = Path(args.contract).resolve()
    validate_sb = Path(args.validate_sb).resolve()
    original_root = Path(args.original_root).resolve()
    if not tree.is_dir():
        print(f"INPUT_ERROR: tree not a directory: {tree}", file=sys.stderr)
        return 2
    if not contract_path.is_file() or not validate_sb.is_file():
        print("INPUT_ERROR: contract or validate_sb missing", file=sys.stderr)
        return 2
    if not (original_root / "Content" / "Paks").is_dir():
        print(f"INPUT_ERROR: original root invalid: {original_root}", file=sys.stderr)
        return 2

    p93 = load_p93_module()
    contract = p93.load_contract(contract_path)

    checks: list[dict] = []
    diffs: dict[str, object] = {}
    evidence: dict[str, object] = {}

    def add(cid: str, ok: bool, detail: str, diff=None) -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        if diff is not None:
            diffs[cid] = diff
        return bool(ok)

    # ------------------------------------------------------------------
    # 1. Full p93 staging/payload audit on the real extracted tree
    # ------------------------------------------------------------------
    if not args.skip_p93:
        base = p93.audit_tree(tree, "extract", contract, validate_sb)
        failed = [c for c in base["checks"] if not c["ok"]]
        add(
            "C0_P93_STAGING_PAYLOAD_AUDIT",
            base["pass"],
            f"checks={base['summary']['checks_passed']}/{base['summary']['checks_total']} "
            f"failed={len(failed)} files={base['summary'].get('files_total')}",
            diff=[{"id": c["id"], "detail": c["detail"]} for c in failed],
        )
        evidence["p93_audit_summary"] = base["summary"]
        evidence["p93_audit_failed_checks"] = [
            {"id": c["id"], "detail": c["detail"]} for c in failed
        ]

    # ------------------------------------------------------------------
    # 2. Boot-file pins: hashes in tree + original prerequisites
    # ------------------------------------------------------------------
    boot_files = contract["boot_files"]
    pin_info = []
    all_pins_ok = True
    for bf in boot_files:
        p = tree / bf["path"]
        if not p.is_file():
            all_pins_ok = False
            pin_info.append({"path": bf["path"], "present": False})
            continue
        size, sha = hash_file(p)
        ok = size == bf["bytes"] and sha == bf["sha256"]
        all_pins_ok = all_pins_ok and ok
        pin_info.append(
            {
                "path": bf["path"],
                "present": True,
                "bytes": size,
                "sha256": sha,
                "expected_bytes": bf["bytes"],
                "expected_sha256": bf["sha256"],
                "ok": ok,
            }
        )
    add(
        "C1_BOOT_PINS_HASHES",
        all_pins_ok and len(pin_info) == 3,
        "; ".join(
            f"{Path(x['path']).name}={'OK' if x.get('ok') else 'FAIL'}"
            f"({x.get('bytes')}B/{str(x.get('sha256'))[:8]})"
            for x in pin_info
        ),
        diff=pin_info if not all_pins_ok else None,
    )
    evidence["boot_pins"] = pin_info

    # 2a. blueprint_probe.json regenerated from original Paks
    if args.regen_bp:
        bp_path = tree / "analysis/gameplay/blueprint_probe.json"
        regen_bp = Path(args.regen_bp)
        if not bp_path.is_file() or not regen_bp.is_file():
            add("C2_ORIG_BLUEPRINT_PROBE_REGEN", False, "pinned or regenerated blueprint_probe missing")
        else:
            pinned_bytes = bp_path.read_bytes()
            regen_bytes = regen_bp.read_bytes()
            pinned_sha = sha256_bytes(pinned_bytes)
            regen_sha = sha256_bytes(regen_bytes)
            pinned = json.loads(pinned_bytes.decode("utf-8"))
            regen = json.loads(regen_bytes.decode("utf-8"))
            byte_equal = pinned_sha == regen_sha
            semantic_equal = pinned == regen
            entries = pinned.get("entries", [])
            records = {}
            rec_ok = True
            for asset_id in BOOT_PROBE_ASSETS:
                rec = find_probe_record(entries, asset_id)
                valid = probe_record_valid(rec)
                rec_ok = rec_ok and valid
                records[asset_id] = {
                    "found": rec is not None,
                    "valid": valid,
                    "record": rec,
                }
            add(
                "C2_ORIG_BLUEPRINT_PROBE_REGEN",
                byte_equal and semantic_equal,
                f"regen_from_original_sha={regen_sha[:16]} bytes={len(regen_bytes)} "
                f"pinned_sha={pinned_sha[:16]} bytes={len(pinned_bytes)} "
                f"byte_equal={byte_equal} semantic_equal={semantic_equal} "
                f"packages={pinned.get('packages_scanned')}/{pinned.get('packages_ok')} "
                f"entries={len(entries)}",
                diff=None
                if byte_equal
                else {
                    "pinned_sha": pinned_sha,
                    "regen_sha": regen_sha,
                    "semantic_equal": semantic_equal,
                },
            )
            add(
                "C3_BOOT_PROBE_REQUIRED_RECORDS",
                rec_ok,
                "; ".join(
                    f"{k}={'ok' if v['valid'] else 'MISSING/INVALID'}"
                    + (
                        f"({v['record'].get('generated_class')}->{v['record'].get('parent')},"
                        f"exports={v['record'].get('export_count')})"
                        if v.get("record")
                        else ""
                    )
                    for k, v in records.items()
                ),
                diff=None if rec_ok else records,
            )
            evidence["blueprint_probe_regen"] = {
                "regen_path": str(regen_bp),
                "regen_sha256": regen_sha,
                "regen_bytes": len(regen_bytes),
                "pinned_sha256": pinned_sha,
                "pinned_bytes": len(pinned_bytes),
                "byte_equal": byte_equal,
                "semantic_equal": semantic_equal,
                "packages_scanned": pinned.get("packages_scanned"),
                "packages_ok": pinned.get("packages_ok"),
                "entries": len(entries),
                "boot_records": records,
            }

    # 2b. title.json regenerated from original cache
    if args.regen_extracted:
        regen_title = Path(args.regen_extracted) / "event_scripts" / "title.json"
        pin_title = tree / "analysis/gameplay/extracted/event_scripts/title.json"
        if not regen_title.is_file() or not pin_title.is_file():
            add("C4_ORIG_TITLE_SCRIPTS_REGEN", False, "pinned or regenerated title.json missing")
        else:
            pinned_bytes = pin_title.read_bytes()
            regen_bytes = regen_title.read_bytes()
            pinned_sha = sha256_bytes(pinned_bytes)
            regen_sha = sha256_bytes(regen_bytes)
            pinned = json.loads(pinned_bytes.decode("utf-8"))
            regen = json.loads(regen_bytes.decode("utf-8"))
            byte_equal = pinned_sha == regen_sha
            semantic_equal = pinned == regen
            names = [a.get("name") for a in pinned.get("assets", []) if isinstance(a, dict)]
            names_ok = sorted(names) == sorted(BOOT_TITLE_SCRIPTS) and pinned.get("assetCount") == 4
            add(
                "C4_ORIG_TITLE_SCRIPTS_REGEN",
                byte_equal and semantic_equal,
                f"regen_from_original_sha={regen_sha[:16]} bytes={len(regen_bytes)} "
                f"pinned_sha={pinned_sha[:16]} bytes={len(pinned_bytes)} "
                f"byte_equal={byte_equal} semantic_equal={semantic_equal}",
                diff=None
                if byte_equal
                else {"pinned_sha": pinned_sha, "regen_sha": regen_sha},
            )
            add(
                "C5_BOOT_TITLE_SCRIPT_NAMES",
                names_ok,
                f"assetCount={pinned.get('assetCount')} names={sorted(names)}",
                diff=None if names_ok else names,
            )
            evidence["title_scripts_regen"] = {
                "regen_path": str(regen_title),
                "regen_sha256": regen_sha,
                "regen_bytes": len(regen_bytes),
                "pinned_sha256": pinned_sha,
                "pinned_bytes": len(pinned_bytes),
                "byte_equal": byte_equal,
                "semantic_equal": semantic_equal,
                "asset_count": pinned.get("assetCount"),
                "names": names,
            }

    # 2c. Original source hashes + video_inventory vs original pak extraction
    exe_path = original_root / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    pak_path = original_root / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    src_ok = exe_path.is_file() and pak_path.is_file()
    exe_size = exe_sha = pak_size = pak_sha = None
    if src_ok:
        exe_size, exe_sha = hash_file(exe_path)
        pak_size, pak_sha = hash_file(pak_path)
        src_ok = (
            exe_sha == ORIGINAL_EXE_SHA
            and exe_size == ORIGINAL_EXE_BYTES
            and pak_sha == ORIGINAL_PAK_SHA
            and pak_size == ORIGINAL_PAK_BYTES
        )
    add(
        "C6_ORIGINAL_SOURCE_HASHES",
        src_ok,
        f"exe {exe_size}B sha={str(exe_sha)[:16]} (expect {ORIGINAL_EXE_BYTES}B/{ORIGINAL_EXE_SHA[:8]}); "
        f"pak {pak_size}B sha={str(pak_sha)[:16]} (expect {ORIGINAL_PAK_BYTES}B/{ORIGINAL_PAK_SHA[:8]})",
    )
    evidence["original_sources"] = {
        "exe": {"path": str(exe_path), "bytes": exe_size, "sha256": exe_sha},
        "pak": {"path": str(pak_path), "bytes": pak_size, "sha256": pak_sha},
    }

    orig_payloads: dict[str, dict] = {}
    inventory = None
    inv_path = tree / "analysis/video/video_inventory.json"
    if inv_path.is_file():
        inventory = json.loads(inv_path.read_text(encoding="utf-8"))
    if args.regen_video_json and args.regen_video_dir:
        rv_json = Path(args.regen_video_json)
        rv_dir = Path(args.regen_video_dir)
        regen = json.loads(rv_json.read_text(encoding="utf-8"))
        regen_movies = {m["name"]: m for m in regen.get("movies", [])}
        for m in regen_movies.values():
            orig_payloads[m["sha256"]] = {
                "name": m["name"],
                "bytes": m["data_size"],
                "relative_path": m["relative_path"],
            }
        inv_ok = inventory is not None
        diffs_v = []
        disk_bad = []
        if inv_ok:
            inv_movies = {m["name"]: m for m in inventory.get("movies", [])}
            if set(inv_movies) != set(regen_movies):
                diffs_v.append(
                    {
                        "why": "name_set",
                        "only_inventory": sorted(set(inv_movies) - set(regen_movies))[:10],
                        "only_regen": sorted(set(regen_movies) - set(inv_movies))[:10],
                    }
                )
            for name in sorted(set(inv_movies) & set(regen_movies)):
                a, b = inv_movies[name], regen_movies[name]
                for f in VIDEO_FIELDS:
                    if a.get(f) != b.get(f):
                        diffs_v.append(
                            {"name": name, "field": f, "inventory": a.get(f), "regen": b.get(f)}
                        )
            total = sum(m["data_size"] for m in regen_movies.values())
            pak_src = inventory.get("source", {}).get("pak", {})
            if total != ORIGINAL_MOVIES_TOTAL:
                diffs_v.append({"why": "total_bytes", "regen_total": total})
            if pak_src.get("sha256") != regen.get("pak", {}).get("sha256") or pak_src.get("sha256") != pak_sha:
                diffs_v.append({"why": "pak_sha", "inventory": pak_src.get("sha256"), "regen": regen.get("pak")})
            if pak_src.get("size_bytes") != ORIGINAL_PAK_BYTES:
                diffs_v.append({"why": "pak_size", "inventory": pak_src.get("size_bytes")})
            # extracted payload files on disk vs inventory hashes
            for name, m in regen_movies.items():
                fp = rv_dir / m["relative_path"]
                if not fp.is_file():
                    disk_bad.append({"name": name, "why": "missing_extracted"})
                    continue
                sz, sh = hash_file(fp)
                if sz != m["data_size"] or sh != m["sha256"]:
                    disk_bad.append({"name": name, "why": "sha/size", "size": sz, "sha": sh})
            inv_ok = (
                not diffs_v
                and not disk_bad
                and len(regen_movies) == 85
                and pak_src.get("sha256") == ORIGINAL_PAK_SHA
            )
        add(
            "C7_ORIG_VIDEO_INVENTORY_REGEN",
            inv_ok,
            f"movies={len(regen_movies)} total_bytes={sum(m['data_size'] for m in regen_movies.values())} "
            f"field_diffs={len(diffs_v)} disk_mismatches={len(disk_bad)} "
            f"pak_sha={str(regen.get('pak', {}).get('sha256'))[:16]}",
            diff=None if inv_ok else {"field_diffs": diffs_v[:40], "disk_bad": disk_bad[:20]},
        )
        # boot_config logo metadata vs original logo payloads + video_inventory
        cfg_path = tree / "data/config/boot_config.json"
        cfg_ok = False
        cfg_detail = "boot_config missing"
        cfg_diff = None
        if cfg_path.is_file() and inventory is not None:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            inv_by_name = {m["name"]: m for m in inventory.get("movies", [])}
            logo_media = cfg.get("logo_media", {})
            problems = []
            for variant, name in (("EN", "T_PRERENDER_OP_EN"), ("JP", "T_PRERENDER_OP_JP"), ("SC", "T_PRERENDER_OP_SC")):
                inv_m = inv_by_name.get(name)
                regen_m = regen_movies.get(name)
                med = (logo_media.get("movies") or {}).get(variant)
                uri = (cfg.get("logo_movies") or {}).get(variant)
                if inv_m is None or regen_m is None or not isinstance(med, dict):
                    problems.append(f"{variant}: missing record")
                    continue
                exp_rel = inv_m["relative_path"]
                if uri != "Movie/" + exp_rel:
                    problems.append(f"{variant}: logo_movies uri {uri!r} != Movie/{exp_rel}")
                if med.get("relative_path") != exp_rel:
                    problems.append(f"{variant}: relative_path {med.get('relative_path')!r}")
                if med.get("bytes") != inv_m["data_size"] or med.get("bytes") != regen_m["data_size"]:
                    problems.append(f"{variant}: bytes {med.get('bytes')} vs inv {inv_m['data_size']}/orig {regen_m['data_size']}")
                if med.get("sha256") != inv_m["sha256"] or med.get("sha256") != regen_m["sha256"]:
                    problems.append(f"{variant}: sha256 mismatch")
                dur = inv_m.get("container", {}).get("duration_seconds")
                if abs(float(logo_media.get("movie_duration_seconds", -1)) - float(dur)) > 1e-6:
                    problems.append(f"{variant}: duration {logo_media.get('movie_duration_seconds')} vs {dur}")
            cfg_ok = not problems
            cfg_detail = (
                "EN/JP/SC logo bytes/sha/duration/uri match original pak payloads + video_inventory"
                if cfg_ok
                else "; ".join(problems)
            )
            cfg_diff = problems if not cfg_ok else None
        add("C8_BOOT_CONFIG_LOGO_VS_ORIGINAL", cfg_ok, cfg_detail, diff=cfg_diff)
        evidence["video_inventory_regen"] = {
            "regen_json": str(rv_json),
            "regen_dir": str(rv_dir),
            "movies": len(regen_movies),
            "total_bytes": sum(m["data_size"] for m in regen_movies.values()),
            "field_diffs": diffs_v[:40],
            "disk_mismatches": disk_bad[:20],
        }

    # ------------------------------------------------------------------
    # 3. 321-extra staging vs original prerequisites
    # ------------------------------------------------------------------
    extras_meta = contract["extras"]["files"]
    present = 0
    missing = []
    total_bytes = 0
    prefix_counts = {}
    prefix_bytes = {}
    mismatches = []
    for f in extras_meta:
        rel = f["path"]
        p = tree / rel
        prefix = rel.split("/", 1)[0]
        if not p.is_file():
            missing.append(rel)
            continue
        size, sha = hash_file(p)
        present += 1
        total_bytes += size
        prefix_counts[prefix] = prefix_counts.get(prefix, 0) + 1
        prefix_bytes[prefix] = prefix_bytes.get(prefix, 0) + size
        if f.get("bytes") is not None and size != f["bytes"]:
            mismatches.append({"path": rel, "why": "bytes", "actual": size, "expected": f["bytes"]})
        if f.get("sha256") is not None and sha != f["sha256"]:
            mismatches.append({"path": rel, "why": "sha256", "actual": sha, "expected": f["sha256"]})
    extras_ok = (
        not missing
        and not mismatches
        and present == contract["extras"]["count"] == 321
        and total_bytes == contract["extras"]["total_bytes"] == 191388946
        and prefix_counts == contract["extras"]["prefix_counts"]
    )
    add(
        "C9_EXTRAS_321_STAGING_HASHES",
        extras_ok,
        f"present={present}/{contract['extras']['count']} total_bytes={total_bytes} "
        f"(expect {contract['extras']['total_bytes']}) prefix_counts={prefix_counts} "
        f"missing={len(missing)} mismatches={len(mismatches)}",
        diff=None if extras_ok else {"missing": missing[:20], "mismatches": mismatches[:20]},
    )
    evidence["extras_staging"] = {
        "present": present,
        "missing": missing[:20],
        "total_bytes": total_bytes,
        "prefix_counts": prefix_counts,
        "prefix_bytes": prefix_bytes,
        "mismatches": mismatches[:20],
    }

    # 3a. uniform720 manifest vs original inputs + pack digest
    manifest_path = tree / "analysis/video/prepared_movies_manifest.json"
    man_ok = False
    man_detail = "manifest missing"
    man_diff = None
    if manifest_path.is_file():
        mbytes = manifest_path.read_bytes()
        msha = sha256_bytes(mbytes)
        man = json.loads(mbytes.decode("utf-8"))
        problems = []
        videos = man.get("videos", [])
        if man.get("policy") != "uniform720":
            problems.append(f"policy={man.get('policy')}")
        if len(videos) != 85:
            problems.append(f"videos={len(videos)}")
        copies = contract["movie_manifest"]["copies"]
        copy_shas = {}
        for rel in copies:
            cp = tree / rel
            copy_shas[rel] = sha256_bytes(cp.read_bytes()) if cp.is_file() else None
        if len(set(copy_shas.values())) != 1 or None in copy_shas.values():
            problems.append(f"copies_differ:{copy_shas}")
        if msha == contract["movie_manifest"]["stale_action"]["sha256"]:
            problems.append("stale_action_manifest")
        # pack digest recipe
        lines = []
        in_match = 0
        out_bytes = 0
        for i, v in enumerate(videos):
            if v.get("index") != i:
                problems.append(f"index_order:{i}!={v.get('index')}")
            inp = v.get("input") or {}
            outp = v.get("output") or {}
            isha = inp.get("sha256")
            if orig_payloads:
                pay = orig_payloads.get(isha)
                if pay is None or pay["bytes"] != inp.get("bytes"):
                    problems.append(f"input_not_original:{i}:{v.get('filename')}")
                else:
                    in_match += 1
            out_bytes += outp.get("bytes", 0)
            lines.append(
                f"{v.get('index')}\t{v.get('action')}\t{isha}\t{outp.get('sha256')}\t{outp.get('bytes')}\n"
            )
        digest = sha256_bytes("".join(lines).encode("ascii"))
        exp_digest = contract["movie_manifest"]["pack_digest_sha256"]
        if digest != exp_digest:
            problems.append(f"pack_digest {digest[:12]} != {exp_digest[:12]}")
        if out_bytes != contract["movie_manifest"]["output_bytes"]:
            problems.append(f"output_bytes={out_bytes}")
        src = man.get("source_manifest") or {}
        if src.get("sha256") != contract["movie_manifest"]["source_manifest"]["sha256"] or src.get("videos") != 85:
            problems.append(f"source_manifest={src}")
        if orig_payloads and in_match != 85:
            problems.append(f"inputs_matched_original={in_match}/85")
        man_ok = not problems
        man_detail = (
            f"sha={msha[:16]} bytes={len(mbytes)} copies_identical={len(set(copy_shas.values())) == 1} "
            f"inputs_match_original={in_match}/85 pack_digest={digest[:16]} "
            f"({digest == exp_digest}) output_bytes={out_bytes} problems={len(problems)}"
        )
        man_diff = None if man_ok else problems[:30]
        evidence["manifest"] = {
            "sha256": msha,
            "bytes": len(mbytes),
            "copies": copy_shas,
            "inputs_match_original": in_match,
            "pack_digest_sha256": digest,
            "output_bytes": out_bytes,
            "problems": problems[:30],
        }
    add("C10_MANIFEST_UNIFORM720_VS_ORIGINAL_INPUTS", man_ok, man_detail, diff=man_diff)

    # 3b. boot-required extra files (boot_config + 5 widget layouts)
    extra_pins = {f["path"]: f for f in extras_meta}
    boot_extra_problems = []
    boot_extra_info = []
    for rel in BOOT_REQUIRED_EXTRAS:
        p = tree / rel
        pin = extra_pins.get(rel)
        if not p.is_file() or pin is None:
            boot_extra_problems.append(f"{rel}: missing/pin absent")
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            boot_extra_problems.append(f"{rel}: invalid JSON: {exc}")
            continue
        if not isinstance(doc, dict):
            boot_extra_problems.append(f"{rel}: JSON root not object")
            continue
        sz, sh = hash_file(p)
        if pin.get("sha256") is not None and (sz != pin.get("bytes") or sh != pin.get("sha256")):
            boot_extra_problems.append(f"{rel}: hash mismatch vs contract")
            continue
        boot_extra_info.append({"path": rel, "bytes": sz, "sha256": sh, "schema": doc.get("schema")})
    add(
        "C11_BOOT_REQUIRED_EXTRAS",
        not boot_extra_problems and len(boot_extra_info) == len(BOOT_REQUIRED_EXTRAS),
        f"{len(boot_extra_info)}/{len(BOOT_REQUIRED_EXTRAS)} boot-required extras present+hash-ok "
        f"({', '.join(Path(x['path']).name for x in boot_extra_info)})",
        diff=None if not boot_extra_problems else boot_extra_problems,
    )
    evidence["boot_required_extras"] = boot_extra_info

    # 3c. GameplayExtractor regenerated output vs pinned extras
    if args.regen_extracted:
        regen_root = Path(args.regen_extracted)
        pre = "analysis/gameplay/extracted/"
        matches, mism, checked_reg = [], [], 0
        if regen_root.is_dir():
            for dp, _dn, fns in os.walk(regen_root):
                for fn in fns:
                    fp = Path(dp) / fn
                    rel = fp.relative_to(regen_root).as_posix()
                    extra_rel = pre + rel
                    if extra_rel not in extra_pins:
                        continue
                    checked_reg += 1
                    tp = tree / extra_rel
                    if not tp.is_file():
                        mism.append({"rel": extra_rel, "why": "not_in_tree"})
                        continue
                    if sha256_bytes(fp.read_bytes()) == sha256_bytes(tp.read_bytes()):
                        matches.append(extra_rel)
                    else:
                        mism.append({"rel": extra_rel, "why": "bytes_differ"})
        reg_ok = checked_reg > 0 and not mism
        add(
            "C12_ORIG_GAMEPLAY_EXTRACT_REGEN_VS_EXTRAS",
            reg_ok,
            f"regenerated extracted files overlapping 321 extras={checked_reg} "
            f"byte_identical={len(matches)} mismatches={len(mism)}",
            diff=None if reg_ok else mism[:20],
        )
        evidence["gameplay_extract_regen"] = {
            "regen_root": str(regen_root),
            "checked": checked_reg,
            "byte_identical": len(matches),
            "matched_files": matches,
            "mismatches": mism[:20],
        }

    # ------------------------------------------------------------------
    # 4. Boot slice positive control + negative controls
    # ------------------------------------------------------------------
    stale_manifest_bytes = (
        Path(args.stale_manifest).read_bytes() if args.stale_manifest else None
    )
    if args.stale_manifest:
        evidence["stale_manifest_sha256"] = sha256_bytes(stale_manifest_bytes)
    if args.boot_slice:
        exe = Path(args.boot_slice).resolve()
        if not exe.is_file():
            add("C13_BOOTSLICE_POSITIVE", False, f"boot slice binary missing: {exe}")
        else:
            work = Path(args.work_dir).resolve() if args.work_dir else Path(os.environ.get("TEMP", ".")) / "p01c_negctl"
            work.mkdir(parents=True, exist_ok=True)
            pos = run_boot_slice(exe, tree, work / "pos_out")
            kv = pos["keys"]
            pos_ok = pos["exit_code"] == 0 and all(kv.get(k) == v for k, v in BOOT_SLICE_EXPECT.items())
            add(
                "C13_BOOTSLICE_POSITIVE",
                pos_ok,
                f"rc={pos['exit_code']} ok={kv.get('ok')} reached_title={kv.get('reached_title')} "
                f"phase={kv.get('final_phase')} ticks={kv.get('ticks')} trace={kv.get('trace_hash')} "
                f"assets={kv.get('assets_loaded')}",
                diff=None if pos_ok else {"keys": kv, "stderr": pos["stderr"][:500]},
            )
            evidence["boot_slice_positive"] = {
                "argv": pos["argv"],
                "exit_code": pos["exit_code"],
                "keys": kv,
                "stdout": pos["stdout"],
                "stderr": pos["stderr"],
            }

            if args.work_dir:
                scenarios = [
                    ("nc_missing_blueprint_probe", "remove", "analysis/gameplay/blueprint_probe.json", True),
                    ("nc_missing_title_scripts", "remove", "analysis/gameplay/extracted/event_scripts/title.json", True),
                    ("nc_missing_video_inventory", "remove", "analysis/video/video_inventory.json", True),
                    ("nc_stale_manifest", "stale_manifest", None, None),
                    ("nc_missing_boot_config", "remove", "data/config/boot_config.json", True),
                    ("nc_missing_wb_boot_layout", "remove", "analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json", True),
                    ("nc_missing_nonboot_extra", "remove", "analysis/ui/widget_inventory.json", False),
                    ("nc_missing_movie_extra", "remove", "movies/movie_00.mp4", False),
                    ("nc_tamper_blueprint_probe_parent", "tamper_bp_parent", None, True),
                    ("nc_tamper_video_inventory_logo_sha", "tamper_inv_logo_sha", None, True),
                ]
                results = []
                for sid, op, rel, boot_should_fail in scenarios:
                    clone = work / sid / "uroot"
                    clone_tree_hardlink(tree, clone)
                    detail = ""
                    try:
                        if op == "remove":
                            target = clone / rel
                            if not target.is_file():
                                raise RuntimeError(f"scenario target missing: {rel}")
                            target.unlink()
                            detail = f"removed {rel}"
                        elif op == "stale_manifest":
                            if stale_manifest_bytes is None:
                                raise RuntimeError("--stale-manifest not supplied")
                            for mrel in contract["movie_manifest"]["copies"]:
                                target = clone / mrel
                                if target.exists():
                                    target.unlink()  # break hardlink, never mutate canonical
                                target.write_bytes(stale_manifest_bytes)
                            detail = "replaced 3 manifest copies with stale 1df0c144 bytes"
                        elif op == "tamper_bp_parent":
                            bp_rel = "analysis/gameplay/blueprint_probe.json"
                            target = clone / bp_rel
                            doc = json.loads(target.read_text(encoding="utf-8"))
                            rec = find_probe_record(doc.get("entries", []), "BP_GameMode_Boot")
                            if rec is None:
                                raise RuntimeError("BP_GameMode_Boot not found for tamper")
                            old_parent = rec.get("parent")
                            rec["parent"] = ""
                            target.unlink()
                            target.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                            detail = f"BP_GameMode_Boot.parent {old_parent!r} -> ''"
                        elif op == "tamper_inv_logo_sha":
                            inv_rel = "analysis/video/video_inventory.json"
                            target = clone / inv_rel
                            doc = json.loads(target.read_text(encoding="utf-8"))
                            rec = next(m for m in doc["movies"] if m["name"] == "T_PRERENDER_OP_EN")
                            old_sha = rec["sha256"]
                            rec["sha256"] = "0" * 64
                            target.unlink()
                            target.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                            detail = f"T_PRERENDER_OP_EN.sha256 {old_sha[:12]}.. -> 0000.."
                        detect = lightweight_detector(clone, contract, stale_manifest_bytes)
                        bs = run_boot_slice(exe, clone, work / sid / "out")
                        bkv = bs["keys"]
                        boot_failed = bs["exit_code"] != 0 or bkv.get("ok") != "true"
                        detected = detect["detected"]
                        if boot_should_fail is True:
                            scen_ok = boot_failed and detected
                        elif boot_should_fail is False:
                            scen_ok = detected  # detection by payload/staging audit layer
                        else:  # stale manifest: payload layer must catch; boot slice behavior recorded
                            scen_ok = detected
                        results.append(
                            {
                                "id": sid,
                                "mutation": detail,
                                "exit_code": bs["exit_code"],
                                "ok": bkv.get("ok"),
                                "reached_title": bkv.get("reached_title"),
                                "final_phase": bkv.get("final_phase"),
                                "ticks": bkv.get("ticks"),
                                "trace_hash": bkv.get("trace_hash"),
                                "error_code": bkv.get("error_code"),
                                "error": bkv.get("error"),
                                "boot_slice_failed": boot_failed,
                                "boot_failure_expected": boot_should_fail,
                                "detector": detect,
                                "scenario_pass": scen_ok,
                                "stdout": bs["stdout"],
                            }
                        )
                        add(
                            "NEG_" + sid.upper(),
                            scen_ok,
                            f"{detail}; boot rc={bs['exit_code']} ok={bkv.get('ok')} "
                            f"err={bkv.get('error_code')}:{bkv.get('error')} "
                            f"trace={bkv.get('trace_hash')} detector={'DETECTED ' + ','.join(detect['findings']) if detected else 'MISSED'}",
                            diff=None if scen_ok else {"detector": detect, "boot": bkv},
                        )
                    finally:
                        # remove the hardlink clone (never touches canonical tree)
                        shutil.rmtree(work / sid, ignore_errors=True)
                evidence["boot_slice_negative_controls"] = results

    failed = [c for c in checks if not c["ok"]]
    report = {
        "schema": SCHEMA,
        "generated_utc": utcnow(),
        "tree": str(tree),
        "contract": str(contract_path),
        "original_root": str(original_root),
        "pass": not failed,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": len(checks) - len(failed),
            "checks_failed": len(failed),
        },
        "checks": checks,
        "diffs": diffs,
        "evidence": evidence,
    }
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    for c in checks:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}: {c['detail']}")
    print(
        f"{'PASS' if report['pass'] else 'FAIL'}: P01-C audit "
        f"{report['summary']['checks_passed']}/{report['summary']['checks_total']} checks"
    )
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
