#!/usr/bin/env python3
"""agent-49 p95 helper: artifact truth + executed crash-fix differential proof.

Runs on the host holding the built PKG / extracted uroot (read-only on the
canonical artifact; mutates only an isolated hardlink clone for negative
controls).  Produces a JSON evidence file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
MANIFEST_PIN = ("370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f", 292017)
BAD_SHADER_TOKEN = b"C:/Program Files/Git/app0/assets/shaders"
CLEAN_SHADER_TOKEN = b"/app0/assets/shaders"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_elf(path: Path) -> dict:
    data = path.read_bytes()
    out = {
        "path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        "count_C_colon_slash": data.count(b"C:/"),
        "count_Program_Files": data.count(b"Program Files"),
        "count_bad_git_shader_token": data.count(BAD_SHADER_TOKEN),
        "count_shader_token": data.count(CLEAN_SHADER_TOKEN),
        "count_nul_delimited_clean_shader_token": data.count(b"\x00" + CLEAN_SHADER_TOKEN + b"\x00"),
        "first_bad_offset": data.find(BAD_SHADER_TOKEN),
        "first_clean_shader_offsets": [],
    }
    start = 0
    while True:
        i = data.find(CLEAN_SHADER_TOKEN, start)
        if i < 0:
            break
        out["first_clean_shader_offsets"].append(i)
        start = i + 1
    return out


def walk_stats(root: Path) -> dict:
    files = 0
    total = 0
    for dirpath, _dirs, names in os.walk(root):
        for n in names:
            files += 1
            try:
                total += os.path.getsize(os.path.join(dirpath, n))
            except OSError:
                pass
    return {"files": files, "bytes": total}


def hardlink_clone(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for dirpath, dirs, names in os.walk(src):
        rel = Path(dirpath).relative_to(src)
        target_dir = dst / rel
        target_dir.mkdir(parents=True, exist_ok=True)
        for n in names:
            s = Path(dirpath) / n
            t = target_dir / n
            try:
                os.link(s, t)
            except OSError:
                shutil.copy2(s, t)


def run_bootslice(bootcli: Path, repo_root: Path, out_dir: Path) -> dict:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    cmd = [str(bootcli), "--repo-root", str(repo_root), "--output-dir", str(out_dir),
           "--fresh", "--memory-save", "--max-ticks", "12000"]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    dur = round(time.time() - t0, 3)
    summary = {}
    summary_path = out_dir / "summary.json"
    if summary_path.exists():
        try:
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            summary = {"parse_error": str(exc)}
    trace_path = out_dir / "trace.txt"
    trace_bytes = trace_path.stat().st_size if trace_path.exists() else None
    trace_sha = sha256_file(trace_path) if trace_path.exists() else None
    return {
        "cmd": cmd, "returncode": proc.returncode, "duration_s": dur,
        "stdout_tail": proc.stdout[-1200:], "stderr_tail": proc.stderr[-800:],
        "ok": summary.get("ok"), "reached_title": summary.get("reached_title"),
        "final_phase": summary.get("final_phase"), "ticks": summary.get("ticks"),
        "error_code": summary.get("error_code"), "error": summary.get("error"),
        "trace_hash": (summary.get("trace") or {}).get("hash"),
        "trace_lines": (summary.get("trace") or {}).get("lines"),
        "assets": [
            {"asset_id": a.get("asset_id"), "present": a.get("present"), "loaded": a.get("loaded")}
            for a in summary.get("assets", [])
        ],
        "trace_file_bytes": trace_bytes, "trace_file_sha256": trace_sha,
        "summary_json_present": bool(summary),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--pkg-bad")
    ap.add_argument("--elf-clean", required=True)
    ap.add_argument("--elf-bad")
    ap.add_argument("--bootcli", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--clone-dir", required=True)
    ap.add_argument("--skip-boot", action="store_true")
    args = ap.parse_args()

    uroot = Path(args.uroot)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    evidence: dict = {"schema": "dgps4.p95.agent49.final-artifact-audit.v1",
                      "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    # 1. PKG hashes
    pkgs = {"canonical_pkg": Path(args.pkg)}
    if args.pkg_bad:
        pkgs["rejected_upload_pkg"] = Path(args.pkg_bad)
    evidence["pkgs"] = {}
    for k, p in pkgs.items():
        if p.exists():
            evidence["pkgs"][k] = {"path": str(p), "bytes": p.stat().st_size,
                                   "sha256": sha256_file(p)}
        else:
            evidence["pkgs"][k] = {"path": str(p), "missing": True}

    # 2. ELF byte scans
    evidence["elfs"] = {"clean_expected_a1b86d9f": scan_elf(Path(args.elf_clean))}
    if args.elf_bad:
        evidence["elfs"]["bad_expected_be81fbd2"] = scan_elf(Path(args.elf_bad))

    # 3. uroot payload pins
    uroot_info = {"path": str(uroot), "stats": walk_stats(uroot), "boot_pins": {},
                  "manifests": [], "shaders": {}}
    for rel, (want_sha, want_bytes) in BOOT_PINS.items():
        p = uroot / rel
        item = {"path": rel, "exists": p.exists()}
        if p.exists():
            item["bytes"] = p.stat().st_size
            item["sha256"] = sha256_file(p)
        item["expected_sha256"] = want_sha
        item["expected_bytes"] = want_bytes
        item["match"] = (item.get("sha256") == want_sha and item.get("bytes") == want_bytes)
        uroot_info["boot_pins"][rel] = item
    for dirpath, _dirs, names in os.walk(uroot):
        for n in names:
            if n == "prepared_movies_manifest.json":
                p = Path(dirpath) / n
                uroot_info["manifests"].append({
                    "path": str(p.relative_to(uroot)).replace("\\", "/"),
                    "bytes": p.stat().st_size, "sha256": sha256_file(p),
                    "expected_sha256": MANIFEST_PIN[0], "expected_bytes": MANIFEST_PIN[1],
                    "match": (p.stat().st_size == MANIFEST_PIN[1] and sha256_file(p) == MANIFEST_PIN[0]),
                })
    shaders_dir = uroot / "assets" / "shaders"
    if shaders_dir.exists():
        for p in sorted(shaders_dir.iterdir()):
            if p.is_file():
                uroot_info["shaders"][p.name] = {"bytes": p.stat().st_size,
                                                 "sha256": sha256_file(p)}
    evidence["uroot"] = uroot_info

    # 4. Boot-slice positive + negative controls on isolated hardlink clone
    if not args.skip_boot:
        clone = Path(args.clone_dir)
        bootcli = Path(args.bootcli)
        scenarios = {}
        t_clone = time.time()
        hardlink_clone(uroot, clone)
        scenarios["clone_seconds"] = round(time.time() - t_clone, 2)
        # S0: full clone (should equal canonical payload)
        scenarios["S0_full"] = run_bootslice(bootcli, clone, outdir / "boot_S0_full")
        removed = []
        for rel in BOOT_PINS:
            p = clone / rel
            if p.exists():
                p.unlink()
                removed.append(rel)
        scenarios["S1_minus_3_boot_pins"] = run_bootslice(bootcli, clone, outdir / "boot_S1_minus3")
        scenarios["removed"] = removed
        bp_rel = "analysis/gameplay/blueprint_probe.json"
        shutil.copy2(uroot / bp_rel, clone / bp_rel)
        scenarios["S2_plus_blueprint_probe"] = run_bootslice(bootcli, clone, outdir / "boot_S2_plus_blueprint")
        title_rel = "analysis/gameplay/extracted/event_scripts/title.json"
        shutil.copy2(uroot / title_rel, clone / title_rel)
        scenarios["S3_plus_title"] = run_bootslice(bootcli, clone, outdir / "boot_S3_plus_title")
        vid_rel = "analysis/video/video_inventory.json"
        shutil.copy2(uroot / vid_rel, clone / vid_rel)
        scenarios["S4_restored_all_3"] = run_bootslice(bootcli, clone, outdir / "boot_S4_restored")
        evidence["boot_slice"] = scenarios

    (outdir / "artifact_audit.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    # concise stdout
    print("PKGS:", json.dumps(evidence["pkgs"], indent=1))
    for k, v in evidence["elfs"].items():
        print("ELF", k, "sha", v["sha256"], "bytes", v["bytes"],
              "bad_tok", v["count_bad_git_shader_token"], "shader_tok", v["count_shader_token"],
              "nul_clean", v["count_nul_delimited_clean_shader_token"],
              "C:/", v["count_C_colon_slash"])
    print("UROOT stats", uroot_info["stats"])
    for rel, v in uroot_info["boot_pins"].items():
        print("BOOTPIN", rel, v.get("bytes"), v.get("sha256", "")[:16], "match", v["match"])
    for m in uroot_info["manifests"]:
        print("MANIFEST", m["path"], m["bytes"], m["sha256"], "match", m["match"])
    print("SHADERS", len(uroot_info["shaders"]), sorted(uroot_info["shaders"].keys()))
    if "boot_slice" in evidence:
        for k, v in evidence["boot_slice"].items():
            if isinstance(v, dict):
                print("BOOT", k, "rc", v["returncode"], "ok", v["ok"], "title", v["reached_title"],
                      "phase", v["final_phase"], "ticks", v["ticks"], "err", v.get("error_code"),
                      v.get("error"), "trace", v.get("trace_hash"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
