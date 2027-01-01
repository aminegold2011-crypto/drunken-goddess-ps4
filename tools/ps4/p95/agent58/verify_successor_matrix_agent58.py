#!/usr/bin/env python3
"""P95 helper agent-58: independent positive + negative-control matrix for a
single-file PKG v2.1 candidate (canonical c1d9a22a or agent-30 successor
284a21a2).

Extends the P93-22 agent-58 fail-closed verifier workflow to another candidate:
  1. positive: full fail-closed verifier run on the single-file PKG
     (metadata + PKG sha256 + PkgTool validate/extract + create-fself proof +
     321-extra runtime staging + 3 boot pins + uniform720 manifest + 7 shaders);
  2. negative control: split-schema metadata/parts in full-file mode -> FAIL;
  3. negative control: missing boot pin title.json in metadata -> FAIL;
  4. negative control: stale/forbidden ELF pin -> OLD_RUNTIME exit 3;
  5. negative control: tree-level missing boot pin on a hardlink clone ->
     runtime.boot.* failures; untouched positive tree stays 0 failures;
  6. ELF/eboot host-token + shader-literal scans; optional boot-slice CLI on
     the positive uroot vs the missing-boot clone.

Stdlib only. Run on a host that holds the PKG, metadata, ELF and toolchain.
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
from pathlib import Path

TITLE_PIN = "analysis/gameplay/extracted/event_scripts/title.json"
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
STALE_V20_ELF = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
STALE_V20_ELF_BYTES = 4212768
# Stale non-v2.0 pin (interim p92-baseline ELF): accepted by CLI pin loader, then
# ends in OLD_RUNTIME exit 3 via the final-group failures (same as P93-22).
STALE_INTERIM_ELF = "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35"
STALE_INTERIM_ELF_BYTES = 7950664
BOOT_PINS = (
    "analysis/gameplay/blueprint_probe.json",
    TITLE_PIN,
    "analysis/video/video_inventory.json",
)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def rewrite_sums(dst: Path) -> None:
    manifest = json.loads((dst / "release-manifest.json").read_text(encoding="utf-8"))
    pkg = manifest["package"]
    lines = [
        f"# full_package={pkg['name']} bytes={pkg['bytes']} sha256={pkg['sha256']}",
        "# single-file release: ONE full .pkg, no split parts",
        f"{pkg['sha256']}  {pkg['name']}",
    ]
    for name in ("package-report.json", "build-info.txt", "reproduce.sh"):
        lines.append(f"{sha256_file(dst / name)}  {name}")
    lines.append(f"{sha256_file(dst / 'release-manifest.json')}  release-manifest.json")
    (dst / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def copy_meta(stage: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for name in ("package-report.json", "build-info.txt", "reproduce.sh",
                 "release-manifest.json", "SHA256SUMS.txt"):
        shutil.copy2(stage / name, dst / name)


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def run_verifier(args, verifier: Path, stage: Path, elf_path: Path, work: Path,
                 out_json: Path, exp_elf: str, exp_elf_bytes: int,
                 skip_pkgtool: bool, elf_pin_override: tuple[str, int] | None = None) -> dict:
    cmd = [
        sys.executable, str(verifier),
        "--full-pkg", str(args.pkg),
        "--local-release-dir", str(stage),
        "--elf-path", str(elf_path),
        "--toolchain", str(args.toolchain),
        "--reference-dir", str(args.reference_dir),
        "--shader-manifest", str(args.shader_manifest),
        "--expected-elf-sha256", (elf_pin_override or (exp_elf, exp_elf_bytes))[0],
        "--expected-elf-bytes", str((elf_pin_override or (exp_elf, exp_elf_bytes))[1]),
        "--expected-pkg-sha256", args.expected_pkg_sha256,
        "--expected-pkg-bytes", str(args.expected_pkg_bytes),
        "--expected-runtime-manifest-sha256", args.expected_runtime_manifest_sha256,
        "--expected-runtime-manifest-bytes", str(args.expected_runtime_manifest_bytes),
        "--work-dir", str(work),
        "--json-out", str(out_json),
        "--quiet",
    ]
    if skip_pkgtool:
        cmd.append("--skip-pkgtool")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    data = {}
    if out_json.is_file():
        data = json.loads(out_json.read_text(encoding="utf-8"))
    return {
        "rc": proc.returncode,
        "verdict": data.get("verdict"),
        "exit_code_field": data.get("exit_code"),
        "total": (data.get("summary") or {}).get("total"),
        "passed": (data.get("summary") or {}).get("passed"),
        "failed": (data.get("summary") or {}).get("failed"),
        "failure_ids": sorted({f.get("id") for f in (data.get("failures") or [])}),
        "stdout_tail": (proc.stdout or "").strip().splitlines()[-3:],
        "stderr_tail": (proc.stderr or "").strip().splitlines()[-3:],
        "json": str(out_json),
        "data": data,
    }


def brief(r: dict) -> dict:
    return {k: v for k, v in r.items() if k != "data"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-script", required=True)
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--elf", required=True)
    ap.add_argument("--shader-manifest", required=True)
    ap.add_argument("--reference-dir", required=True)
    ap.add_argument("--toolchain", required=True)
    ap.add_argument("--work-root", required=True)
    ap.add_argument("--expected-elf-sha256", required=True)
    ap.add_argument("--expected-elf-bytes", type=int, required=True)
    ap.add_argument("--expected-pkg-sha256", required=True)
    ap.add_argument("--expected-pkg-bytes", type=int, required=True)
    ap.add_argument("--expected-runtime-manifest-sha256", required=True)
    ap.add_argument("--expected-runtime-manifest-bytes", type=int, required=True)
    ap.add_argument("--boot-slice-cli", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    verifier = Path(args.verify_script).resolve()
    pkg = Path(args.pkg)
    stage = Path(args.stage)
    elf = Path(args.elf)
    work_root = Path(args.work_root)
    work_root.mkdir(parents=True, exist_ok=True)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    ev = work_root / "evidence"
    ev.mkdir(parents=True, exist_ok=True)

    result: dict = {
        "schema": "dgps4.p95.agent58.successor-matrix/1",
        "inputs": {
            "pkg": {"path": str(pkg), "sha256": sha256_file(pkg), "bytes": pkg.stat().st_size},
            "elf": {"path": str(elf), "sha256": sha256_file(elf), "bytes": elf.stat().st_size},
            "stage": str(stage),
            "shader_manifest_sha256": sha256_file(Path(args.shader_manifest)),
            "verifier_sha256": sha256_file(verifier),
        },
        "expected": {
            "elf": args.expected_elf_sha256, "elf_bytes": args.expected_elf_bytes,
            "pkg": args.expected_pkg_sha256, "pkg_bytes": args.expected_pkg_bytes,
            "runtime_manifest": args.expected_runtime_manifest_sha256,
            "runtime_manifest_bytes": args.expected_runtime_manifest_bytes,
        },
    }

    # 1) positive full run
    pos = run_verifier(args, verifier, stage, elf, work_root / "positive_work",
                       ev / "positive.json", args.expected_elf_sha256,
                       args.expected_elf_bytes, skip_pkgtool=False)
    result["positive"] = brief(pos)
    result["positive"]["summary_groups"] = (pos["data"].get("summary") or {}).get("groups")
    result["positive"]["extract"] = pos["data"].get("extract")
    result["positive"]["pkgtool"] = pos["data"].get("pkgtool")
    result["positive"]["elf_proof"] = pos["data"].get("elf_proof")
    result["positive"]["delivery"] = pos["data"].get("delivery")
    result["positive"]["runtime"] = (pos["data"].get("runtime") or {}).get("movies")
    result["positive"]["staging_mode"] = pos["data"].get("staging_mode")
    result["positive"]["final_elf_embedded"] = pos["data"].get("final_elf_embedded")
    pos_ok = pos["rc"] == 0 and pos["verdict"] == "PASS"

    # 2) split metadata negative control
    split_dir = work_root / "negctl_split"
    copy_meta(stage, split_dir)
    pkg_meta = json.loads((split_dir / "release-manifest.json").read_text(encoding="utf-8"))
    pkg_info = pkg_meta["package"]
    part_aa = 1992294400
    part_ab = pkg_info["bytes"] - part_aa
    files_meta = []
    for name in ("package-report.json", "build-info.txt", "reproduce.sh"):
        p = split_dir / name
        files_meta.append({"name": name, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    split_manifest = {
        "schema": "dg.ps4-release-split/1",
        "generated_utc": "2027-01-01T02:00:00Z",
        "package": pkg_info,
        "split": {"chunk_bytes": part_aa, "part_size_limit_bytes": 2147483648, "part_count": 2},
        "parts": [
            {"name": PKG_NAME + ".part-aa", "bytes": part_aa, "sha256": "aa" * 32},
            {"name": PKG_NAME + ".part-ab", "bytes": part_ab, "sha256": "bb" * 32},
        ],
        "files": files_meta,
    }
    (split_dir / "release-manifest.json").write_text(
        json.dumps(split_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    (split_dir / (PKG_NAME + ".part-aa")).write_bytes(b"\x7fCNT" + bytes(256))
    (split_dir / (PKG_NAME + ".part-ab")).write_bytes(b"\x7fCNT" + bytes(256))
    rewrite_sums(split_dir)
    split = run_verifier(args, verifier, split_dir, elf, work_root / "split_work",
                         ev / "negctl_split.json", args.expected_elf_sha256,
                         args.expected_elf_bytes, skip_pkgtool=True)
    result["negctl_split"] = brief(split)

    # 3) missing boot metadata negative control
    boot_dir = work_root / "negctl_missing_boot"
    copy_meta(stage, boot_dir)
    rep = json.loads((boot_dir / "package-report.json").read_text(encoding="utf-8"))
    extras = rep["staging"]["extras"]
    before = len(extras)
    rep["staging"]["extras"] = [e for e in extras if not (isinstance(e, dict) and e.get("path") == TITLE_PIN)]
    removed = before - len(rep["staging"]["extras"])
    rep["extra_asset_file_count"] = len(rep["staging"]["extras"])
    pr = boot_dir / "package-report.json"
    pr.write_text(json.dumps(rep, ensure_ascii=False, separators=(",", ":")) + "\n",
                  encoding="utf-8", newline="\n")
    man = json.loads((boot_dir / "release-manifest.json").read_text(encoding="utf-8"))
    for item in man["files"]:
        if item["name"] == "package-report.json":
            item["bytes"] = pr.stat().st_size
            item["sha256"] = sha256_file(pr)
    (boot_dir / "release-manifest.json").write_text(
        json.dumps(man, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    rewrite_sums(boot_dir)
    mb = run_verifier(args, verifier, boot_dir, elf, work_root / "missing_boot_work",
                      ev / "negctl_missing_boot.json", args.expected_elf_sha256,
                      args.expected_elf_bytes, skip_pkgtool=True)
    result["negctl_missing_boot"] = brief(mb)
    result["negctl_missing_boot"]["removed_extra"] = TITLE_PIN
    result["negctl_missing_boot"]["removed_count"] = removed
    result["negctl_missing_boot"]["extras_after"] = len(rep["staging"]["extras"])

    # 4) stale-ELF pin negative control (expected pin = old interim p92-baseline ELF)
    stale = run_verifier(args, verifier, stage, elf, work_root / "stale_work",
                         ev / "negctl_stale_elf_pin.json", args.expected_elf_sha256,
                         args.expected_elf_bytes, skip_pkgtool=True,
                         elf_pin_override=(STALE_INTERIM_ELF, STALE_INTERIM_ELF_BYTES))
    result["negctl_stale_elf_pin"] = brief(stale)
    # 4b) forbidden v2.0 ELF pin must be refused at the CLI before verification
    v20 = run_verifier(args, verifier, stage, elf, work_root / "v20_work",
                       ev / "negctl_v20_elf_pin_refusal.json", args.expected_elf_sha256,
                       args.expected_elf_bytes, skip_pkgtool=True,
                       elf_pin_override=(STALE_V20_ELF, STALE_V20_ELF_BYTES))
    result["negctl_v20_elf_pin_refusal"] = brief(v20)

    # 5) tree-level missing boot negative control + positive tree control
    v = load_module(verifier, "verify_v21_release_agent58")
    report = json.loads((stage / "package-report.json").read_text(encoding="utf-8"))
    shader_hashes = v.parse_shader_manifest(
        json.loads(Path(args.shader_manifest).read_text(encoding="utf-8")))
    extract_info = pos["data"].get("extract") or {}
    uroot_candidates = []
    if extract_info.get("uroot"):
        uroot_candidates.append(Path(extract_info["uroot"]))
    uroot_candidates.append(work_root / "positive_work" / "extract" / "uroot")
    uroot = next((p for p in uroot_candidates if p.is_dir()), None)
    if uroot is None:
        for p in (work_root / "positive_work").rglob("uroot"):
            if p.is_dir():
                uroot = p
                break
    result["tree_uroot"] = str(uroot) if uroot is not None else None
    tree_res = {}
    clone_title = work_root / "negctl_tree_missing_boot"
    clone_minus3 = work_root / "negctl_tree_minus_3_boot_pins"
    if uroot is not None:
      try:
        ref_dir = Path(args.reference_dir)

        def run_tree(root: Path) -> dict:
            checks = v.Checks()
            extracted = v.verify_extracted_tree(
                checks, root, report, ref_dir, shader_hashes,
                ((report.get("app") or {}).get("eboot") or {}),
                runtime_staging=True,
                expected_manifest_sha256=args.expected_runtime_manifest_sha256,
                expected_manifest_bytes=args.expected_runtime_manifest_bytes)
            s = checks.summary()
            return {"total": s["total"], "passed": s["passed"], "failed": s["failed"],
                    "failure_ids": sorted({f["id"] for f in checks.failures()}),
                    "failure_groups": sorted({f["group"] for f in checks.failures()}),
                    "failures": checks.failures(),
                    "boot": (extracted.get("runtime") or {}).get("boot")}

        positive_tree = run_tree(uroot)

        def make_clone(clone: Path) -> int:
            if clone.exists():
                shutil.rmtree(clone)
            n = 0
            for p in sorted(uroot.rglob("*")):
                rel = p.relative_to(uroot)
                q = clone / rel
                if p.is_dir():
                    q.mkdir(parents=True, exist_ok=True)
                elif p.is_file():
                    q.parent.mkdir(parents=True, exist_ok=True)
                    os.link(p, q)
                    n += 1
            return n

        linked = make_clone(clone_title)
        (clone_title / TITLE_PIN).unlink()
        negative_tree = run_tree(clone_title)
        linked3 = make_clone(clone_minus3)
        for pin in BOOT_PINS:
            (clone_minus3 / pin).unlink()
        negative_tree3 = run_tree(clone_minus3)
        tree_res = {
            "uroot": str(uroot),
            "positive_tree": {k: positive_tree[k] for k in
                              ("total", "passed", "failed", "failure_ids", "boot")},
            "negative_tree_missing_title_json": {
                "clone_hardlinked_files": linked, "removed": TITLE_PIN,
                "uroot_still_present": (uroot / TITLE_PIN).is_file(),
                **{k: negative_tree[k] for k in
                   ("total", "passed", "failed", "failure_ids", "failure_groups", "boot")},
                "failures": negative_tree["failures"],
            },
            "negative_tree_minus_3_boot_pins": {
                "clone_hardlinked_files": linked3, "removed": list(BOOT_PINS),
                "uroot_still_present": all((uroot / pin).is_file() for pin in BOOT_PINS),
                **{k: negative_tree3[k] for k in
                   ("total", "passed", "failed", "failure_ids", "failure_groups", "boot")},
                "failures": negative_tree3["failures"],
            },
        }
        # scans
        scans = {}
        for label, path in (
            ("elf", elf),
            ("eboot", uroot / "eboot.bin"),
        ):
            if path.is_file():
                data = path.read_bytes()
                s = v.scan_elf_tokens(data)
                s["path"] = str(path)
                s["sha256"] = v.sha256_bytes(data)
                scans[label] = s
        tree_res["elf_scans"] = scans
      except Exception as exc:  # fail closed: record and continue to assertions
        tree_res = {"error": f"{type(exc).__name__}: {exc}", "uroot": str(uroot)}
    result["tree_controls"] = tree_res

    # 6) boot-slice CLI on positive uroot vs missing-boot clone
    boot_cli = Path(args.boot_slice_cli) if args.boot_slice_cli else None
    if boot_cli and boot_cli.is_file() and uroot is not None:
        def run_boot(root: Path) -> dict:
            proc = subprocess.run(
                [str(boot_cli), "--repo-root", str(root), "--no-write-outputs",
                 "--max-ticks", "12000"],
                capture_output=True, text=True, timeout=600)
            txt = (proc.stdout or "").strip()
            rec = {"rc": proc.returncode, "stdout_tail": txt.splitlines()[-8:],
                   "stderr_tail": (proc.stderr or "").strip().splitlines()[-3:]}
            kv: dict[str, str] = {}
            for line in txt.splitlines():
                s = line.strip()
                if "=" in s and not s.startswith("{"):
                    k, _, val = s.partition("=")
                    if k and " " not in k:
                        kv[k] = val
            if kv:
                rec["kv"] = kv
            for line in reversed(txt.splitlines()):
                line = line.strip()
                if line.startswith("{") and line.endswith("}"):
                    try:
                        rec["json"] = json.loads(line)
                        break
                    except ValueError:
                        pass
            return rec

        def boot_summary(rec: dict) -> dict:
            src = rec.get("json") or rec.get("kv") or {}
            keys = ("ok", "reached_title", "final_phase", "ticks", "trace_hash",
                    "assets_loaded", "error_code", "error")
            return {k: src.get(k) for k in keys if k in src}

        result["boot_slice"] = {
            "exe": str(boot_cli), "exe_sha256": sha256_file(boot_cli),
            "positive": run_boot(uroot),
            "negative_missing_title_json": run_boot(clone_title),
            "negative_minus_3_boot_pins": run_boot(clone_minus3),
        }

    # assertions (fail closed)
    problems = []
    if not pos_ok:
        problems.append(f"positive run not PASS rc={pos['rc']} verdict={pos['verdict']}")
    if split["rc"] != 1 or "delivery.no_split_part_files" not in split["failure_ids"]:
        problems.append(f"split negctl unexpected rc={split['rc']} ids={split['failure_ids'][:6]}")
    if mb["rc"] != 1 or not mb["failure_ids"]:
        problems.append(f"missing-boot negctl unexpected rc={mb['rc']} ids={mb['failure_ids'][:6]}")
    if (stale["rc"] != 3 or stale["verdict"] != "OLD_RUNTIME"
            or "elf.expected_not_forbidden" not in stale["failure_ids"]):
        problems.append(f"stale-elf negctl unexpected rc={stale['rc']} verdict={stale['verdict']} ids={stale['failure_ids'][:6]}")
    if v20["rc"] != 1 or not any("refusing to verify a v2.0 release as v2.1" in s
                                  for s in (v20.get("stderr_tail") or [])):
        problems.append(f"v2.0-pin CLI refusal unexpected rc={v20['rc']} stderr={v20.get('stderr_tail')}")
    if tree_res:
        if tree_res["positive_tree"]["failed"] != 0:
            problems.append(f"positive tree failures={tree_res['positive_tree']['failure_ids'][:5]}")
        nt = tree_res["negative_tree_missing_title_json"]
        if f"runtime.boot.extract.{TITLE_PIN}" not in nt["failure_ids"]:
            problems.append(f"negative tree missing expected boot failure ids={nt['failure_ids'][:6]}")
        n3 = tree_res["negative_tree_minus_3_boot_pins"]
        for pin in BOOT_PINS:
            if f"runtime.boot.extract.{pin}" not in n3["failure_ids"]:
                problems.append(f"minus-3-boot tree missing runtime.boot.extract.{pin}")
    if "boot_slice" in result:
        pj = (result["boot_slice"]["positive"].get("json") or result["boot_slice"]["positive"].get("kv") or {})
        nj = (result["boot_slice"]["negative_missing_title_json"].get("json") or result["boot_slice"]["negative_missing_title_json"].get("kv") or {})
        n3j = (result["boot_slice"]["negative_minus_3_boot_pins"].get("json") or result["boot_slice"]["negative_minus_3_boot_pins"].get("kv") or {})
        if str(pj.get("reached_title")).lower() != "true":
            problems.append(f"boot slice positive did not reach title: {pj.get('final_phase')}")
        if nj.get("error_code") != "AssetMissing":
            problems.append(f"boot slice negative missing-title unexpected error_code={nj.get('error_code')}")
        if n3j.get("error_code") != "AssetMissing":
            problems.append(f"boot slice negative minus-3 unexpected error_code={n3j.get('error_code')}")
    result["problems"] = problems
    result["verdict"] = "PASS" if not problems else "FAIL"
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "verdict": result["verdict"], "problems": problems,
        "positive": {k: result["positive"].get(k) for k in
                     ("rc", "verdict", "total", "passed", "failed", "staging_mode",
                      "final_elf_embedded")},
        "negctl_split": {k: split[k] for k in ("rc", "verdict", "failure_ids")},
        "negctl_missing_boot": {k: mb[k] for k in ("rc", "verdict", "failure_ids")},
        "negctl_stale_elf_pin": {k: stale[k] for k in ("rc", "verdict", "failure_ids")},
        "negctl_v20_elf_pin_refusal": {k: v20[k] for k in ("rc", "verdict", "stderr_tail")},
        "tree": {k: {kk: vv for kk, vv in v.items() if kk != "failures"} if isinstance(v, dict) else v
                 for k, v in tree_res.items() if k in ("positive_tree", "negative_tree_missing_title_json",
                                                        "negative_tree_minus_3_boot_pins", "elf_scans")},
        "boot_slice": {k: (boot_summary(v) if isinstance(v, dict) and "rc" in v else v)
                       for k, v in (result.get("boot_slice") or {}).items()},
        "out": str(out),
    }, indent=2))
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
