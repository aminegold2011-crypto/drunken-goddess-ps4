#!/usr/bin/env python3
"""P02-D independent verifier: PKG extraction + embedded ELF/shader pin chain.

Row P02-D (par02, docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md):
  "Shader/ELF embedding consistency: extract the candidate PKG and verify
   embedded ELF + 7 shader blobs (8cfd506e / current) match declared source
   pins; negative control must reject stale ELF/shaders."

This tool is self-contained (Python stdlib + external OpenOrbis tools) and
fail-closed.  It performs:

  1. Pinned-input checks (canonical PKG bytes/hash, ELF hash/bytes, committed
     shader manifest hash + declared CRLF-normalised pin, p93 package-report
     ELF/eboot/7-shader-extras pins).
  2. Fresh OpenOrbis PkgTool.Core validate / listentries / extract into a
     caller-supplied work directory (never trusts a pre-existing extraction).
  3. Extracted-payload checks:
       - eboot.bin hash/bytes/fSELF magic;
       - 7 shader blobs: exact name set, per-file size + sha256 vs the manifest
         and vs p93 package-report `staging.extras` (kind=shader), plus the
         repository's scripts/ps4/opengnm/validate_sb.py structural/CRC checks;
       - regenerated manifest byte equality (Windows CRLF bytes hash to the
         declared 8cfd506e pin; LF-normalised bytes hash to the committed blob
         456d857f);
       - every extracted file that is pinned in package-report `staging.files`
         is re-hashed (421/421 expected; the 2 metadata files live in PKG
         header entries; sce_sys/keystone is the only extracted extra).
  4. Embedded-ELF chain:
       - host-token scan of the pinned ELF (0 x "C:/Program Files/Git",
         1 x NUL-terminated "/app0/assets/shaders");
       - deterministic OpenOrbis create-fself run from the pinned ELF staged
         at the recorded build path (create-fself embeds its -in argument in
         the output PT_SCE_COMMENT) reproducing the pinned OELF 8314eaea... and
         eboot 38ff5b9e... byte-for-byte, equal to the extracted PKG eboot;
       - fSELF parser: ex_info digest at 0x380 == sha256(OELF), embedded ELF
         header at 0x120 == OELF header+phdrs, and all four data entries equal
         the OELF segment ranges (first two also equal the candidate ELF).
  5. Negative controls (--negative-controls):
       - stale ELF candidates (e.g. rejected be81fbd2 / d6942f9a / f5f288ed)
         must fail the ELF pin and their create-fself eboot must differ from
         38ff5b9e;
       - tampered clear.frag.sb byte (CRC + sha reject);
       - valid-but-wrong shader swap (format validator passes, manifest pin
         rejects);
       - missing dg_scene3d.frag.sb (validate_sb alone misses it because its
         REQUIRED_SHADERS only lists 5; manifest 7-name coverage rejects);
       - missing clear.frag.sb (both reject);
       - tampered manifest entry (manifest pin + per-blob check reject).

Exit code 0 only when every positive check passes and every enabled negative
control is rejected.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Pinned expectations (canonical v2.1 single-file candidate)
# ---------------------------------------------------------------------------
PKG_SHA256 = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKG_BYTES = 2784952320

ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
ELF_BYTES = 8561560

OELF_SHA256 = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
OELF_BYTES = 8797320

EBOOT_SHA256 = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_BYTES = 6904240
EBOOT_MAGIC = bytes.fromhex("4f153d1d")

# Declared shader-manifest pin (p93 final_delivery.json / p95_owner README /
# p92 build-info).  It is the SHA-256 of the 3059-byte CRLF manifest generated
# on Windows by validate_sb.py; the committed git blob is LF (2954 bytes).
MANIFEST_PIN_CRLF = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
MANIFEST_SHA256_LF = "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073"

DEFAULT_ELF_STAGE_PATH = "C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf"
EXPECTED_SHADER_COUNT = 7
EXPECTED_EXTRACT_FILES = 422
EXPECTED_STAGING_FILES = 423
EXPECTED_STAGING_MATCHES = 421
PKG_METADATA_ONLY_PATHS = {"sce_sys/param.sfo", "sce_sys/icon0.png"}
EXTRACT_ONLY_EXTRA_PATHS = {"sce_sys/keystone"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def add(checks: list[dict[str, Any]], name: str, ok: bool, detail: Any) -> bool:
    checks.append({"name": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def pkgtool_env() -> dict[str, str]:
    env = dict(os.environ)
    for key in ("OO_PS4_TOOLCHAIN",):
        if not env.get(key):
            env.pop(key, None)
    if not env.get("DOTNET_ROLL_FORWARD"):
        env["DOTNET_ROLL_FORWARD"] = "Major"
    if not env.get("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"):
        env["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1"
    return env


def run_cmd(cmd: list[str], timeout: float = 900.0, env: dict[str, str] | None = None) -> dict[str, Any]:
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            env=env,
        )
        rc = proc.returncode
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
    except subprocess.TimeoutExpired as exc:
        rc = -9
        stdout = (exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = (exc.stderr or b"").decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        stderr += f"\n[timeout after {timeout}s]"
    return {
        "cmd": cmd,
        "rc": rc,
        "stdout": stdout,
        "stderr": stderr,
        "elapsed_s": round(time.monotonic() - t0, 3),
    }


def tail_lines(text: str, n: int = 6) -> list[str]:
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    return lines[-n:]


def copy_stage(elf_src: Path, stage_path: Path) -> None:
    stage_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(elf_src, stage_path)


def run_create_fself(
    create_fself: Path,
    stage_path: Path,
    stage_arg: str,
    elf_src: Path,
    out_dir: Path,
    tag: str,
    env: dict[str, str],
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    copy_stage(elf_src, stage_path)
    oelf = out_dir / f"{tag}.oelf"
    eboot = out_dir / f"{tag}.eboot.bin"
    for p in (oelf, eboot):
        if p.exists():
            p.unlink()
    res = run_cmd(
        [
            str(create_fself),
            "-in",
            # create-fself embeds the -in argument verbatim in the output
            # PT_SCE_COMMENT; keep the exact forward-slash build path string.
            stage_arg,
            "-out",
            str(oelf),
            "-eboot",
            str(eboot),
        ],
        timeout=180.0,
        env=env,
    )
    info: dict[str, Any] = {
        "tag": tag,
        "input_elf": str(elf_src),
        "input_sha256": sha256_file(elf_src),
        "staged_input_arg": stage_arg,
        "rc": res["rc"],
        "stdout_tail": tail_lines(res["stdout"], 4),
        "stderr_tail": tail_lines(res["stderr"], 4),
    }
    if oelf.is_file():
        info["oelf_sha256"] = sha256_file(oelf)
        info["oelf_bytes"] = oelf.stat().st_size
    else:
        info["oelf_sha256"] = None
        info["oelf_bytes"] = None
    if eboot.is_file():
        info["eboot_sha256"] = sha256_file(eboot)
        info["eboot_bytes"] = eboot.stat().st_size
    else:
        info["eboot_sha256"] = None
        info["eboot_bytes"] = None
    info["_oelf_path"] = str(oelf)
    info["_eboot_path"] = str(eboot)
    return info


def scan_elf_tokens(data: bytes) -> dict[str, Any]:
    mangled = data.count(b"C:/Program Files/Git")
    lit = data.count(b"/app0/assets/shaders")
    nul = data.count(b"/app0/assets/shaders\x00")
    off = data.find(b"/app0/assets/shaders")
    ctx = ""
    if off >= 0:
        start = max(0, off - 24)
        ctx = data[start : off + 40].split(b"\x00")[-3:]
        ctx = " | ".join(part.decode("ascii", "replace") for part in ctx)
    return {
        "mangled_host_path_count": mangled,
        "shader_literal_count": lit,
        "shader_literal_nul_terminated_count": nul,
        "shader_literal_offset": off if off >= 0 else None,
        "shader_literal_context": ctx,
    }


def parse_fself(eb: bytes) -> dict[str, Any]:
    if len(eb) < 0x400:
        raise ValueError("eboot too small")
    magic, ver, mode, endian, attribs = struct.unpack_from("<4s4B", eb, 0)
    key_type, hdr_size, meta_size, file_size, num_entries, flags = struct.unpack_from(
        "<I2HQ2H4x", eb, 8
    )
    entries = []
    for i in range(num_entries):
        props, off, filesz, memsz = struct.unpack_from("<4Q", eb, 0x20 + i * 32)
        entries.append(
            {
                "index": i,
                "props": f"0x{props:x}",
                "offset": off,
                "filesz": filesz,
                "memsz": memsz,
                "_raw": [props, off, filesz, memsz],
            }
        )
    elf_off = 8 + 24 + num_entries * 32
    elf_off = (elf_off + 15) & ~15
    exinfo_off = elf_off + ((0x40 + 9 * 56 + 15) & ~15)
    return {
        "magic_hex": magic.hex(),
        "version": ver,
        "mode": mode,
        "endian": endian,
        "attribs": attribs,
        "key_type": key_type,
        "header_size": hdr_size,
        "meta_size": meta_size,
        "file_size": file_size,
        "num_entries": num_entries,
        "flags": flags,
        "entries": entries,
        "embedded_elf_offset": elf_off,
        "exinfo_offset": exinfo_off,
    }


def parse_elf_phdrs(data: bytes) -> list[dict[str, Any]]:
    e_phoff = struct.unpack_from("<Q", data, 0x20)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", data, 0x36)
    phdrs = []
    for i in range(e_phnum):
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = (
            struct.unpack_from("<IIQQQQQQ", data, e_phoff + i * e_phentsize)
        )
        phdrs.append(
            {
                "index": i,
                "type": f"0x{p_type:x}",
                "flags": p_flags,
                "offset": p_offset,
                "filesz": p_filesz,
                "memsz": p_memsz,
            }
        )
    return phdrs


def validate_shader_dir(
    validate_sb: Path, sb_dir: Path, manifest_out: Path | None = None
) -> dict[str, Any]:
    cmd = [sys.executable, str(validate_sb), "--sb-dir", str(sb_dir)]
    if manifest_out is not None:
        cmd += ["--manifest", str(manifest_out)]
    res = run_cmd(cmd, timeout=120.0)
    stdout = res["stdout"]
    combined = stdout + "\n" + res["stderr"]
    res["ok_lines"] = [ln for ln in stdout.splitlines() if ln.startswith("OK ")]
    res["fail_lines"] = [ln.strip() for ln in combined.splitlines() if "FAIL " in ln]
    res["summary"] = tail_lines(stdout + "\n" + res["stderr"], 4)
    return res


def eval_manifest_pin(manifest_bytes: bytes) -> dict[str, Any]:
    crlf = manifest_bytes.replace(b"\n", b"\r\n") if b"\r\n" not in manifest_bytes else manifest_bytes
    lf = manifest_bytes.replace(b"\r\n", b"\n")
    return {
        "raw_bytes": len(manifest_bytes),
        "raw_sha256": sha256_bytes(manifest_bytes),
        "lf_bytes": len(lf),
        "lf_sha256": sha256_bytes(lf),
        "crlf_bytes": len(crlf),
        "crlf_sha256": sha256_bytes(crlf),
        "matches_declared_crlf_pin": sha256_bytes(crlf) == MANIFEST_PIN_CRLF,
        "matches_committed_lf_pin": sha256_bytes(lf) == MANIFEST_SHA256_LF,
    }


def eval_shader_pin_set(sb_dir: Path, manifest_obj: dict[str, Any]) -> dict[str, Any]:
    entries = manifest_obj.get("shaders") or []
    expected = {e["file"]: e for e in entries}
    present = sorted(p.name for p in sb_dir.glob("*.sb")) if sb_dir.is_dir() else []
    missing = sorted(set(expected) - set(present))
    extra = sorted(set(present) - set(expected))
    mismatches = []
    matched = []
    for name in sorted(set(expected) & set(present)):
        e = expected[name]
        p = sb_dir / name
        data = p.read_bytes()
        size = len(data)
        digest = sha256_bytes(data)
        if size != e.get("size") or digest != e.get("sha256"):
            mismatches.append(
                {
                    "file": name,
                    "expected_size": e.get("size"),
                    "actual_size": size,
                    "expected_sha256": e.get("sha256"),
                    "actual_sha256": digest,
                }
            )
        else:
            matched.append(name)
    return {
        "expected_count": len(expected),
        "present_count": len(present),
        "matched": matched,
        "missing": missing,
        "extra": extra,
        "mismatches": mismatches,
        "pin_ok": len(expected) == EXPECTED_SHADER_COUNT
        and not missing
        and not extra
        and not mismatches,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--elf", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--package-report", required=True)
    ap.add_argument("--pkgtool", required=True)
    ap.add_argument("--create-fself", required=True)
    ap.add_argument("--validate-sb", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--elf-stage-path", default=DEFAULT_ELF_STAGE_PATH)
    ap.add_argument("--stale-elf", action="append", default=[])
    ap.add_argument("--negative-controls", action="store_true")
    ap.add_argument("--skip-extract", action="store_true", help="reuse work-dir/extract (debug only)")
    ap.add_argument("--candidate-pkg-sha256", default=PKG_SHA256)
    ap.add_argument("--source-commit", default="5ad3c14af19980e608cbaf7f840f82773c52d967")
    ap.add_argument("--p95-commit", default="2c594d427ecd8ce812937b0572227aa940326d69")
    ap.add_argument("--p93-commit", default="d8d0a25f634d0058f6997891dc3a73ffde1f6945")
    ap.add_argument("--main-commit", default="eb38eb2d671d5b76367386ca4295f88bed61cb78")
    args = ap.parse_args(argv)

    pkg = Path(args.pkg)
    elf = Path(args.elf)
    manifest_path = Path(args.manifest)
    report_path = Path(args.package_report)
    pkgtool = Path(args.pkgtool)
    create_fself = Path(args.create_fself)
    validate_sb = Path(args.validate_sb)
    work_dir = Path(args.work_dir)
    json_out = Path(args.json_out)
    stage_path = Path(args.elf_stage_path)
    work_dir.mkdir(parents=True, exist_ok=True)
    extract_dir = work_dir / "extract"

    checks: list[dict[str, Any]] = []
    env = pkgtool_env()
    if not env.get("OO_PS4_TOOLCHAIN"):
        # <toolchain>/bin/windows/create-fself.exe -> <toolchain>
        env["OO_PS4_TOOLCHAIN"] = str(create_fself.resolve().parent.parent.parent)

    result: dict[str, Any] = {
        "schema": "dgps4.par02.p02d.embed-verify/1",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "row": "P02-D",
        "agent": 59,
        "pins": {
            "candidate_pkg_sha256": PKG_SHA256,
            "candidate_pkg_bytes": PKG_BYTES,
            "elf_sha256": ELF_SHA256,
            "elf_bytes": ELF_BYTES,
            "oelf_sha256": OELF_SHA256,
            "oelf_bytes": OELF_BYTES,
            "eboot_sha256": EBOOT_SHA256,
            "eboot_bytes": EBOOT_BYTES,
            "shader_manifest_pin_crlf": MANIFEST_PIN_CRLF,
            "shader_manifest_sha256_lf": MANIFEST_SHA256_LF,
            "source_commit": args.source_commit,
            "p95_tip": args.p95_commit,
            "p93_tip": args.p93_commit,
            "main_base": args.main_commit,
        },
        "inputs": {
            "pkg": str(pkg),
            "elf": str(elf),
            "manifest": str(manifest_path),
            "package_report": str(report_path),
            "pkgtool": str(pkgtool),
            "create_fself": str(create_fself),
            "validate_sb": str(validate_sb),
        },
        "checks": checks,
    }

    # ------------------------------------------------------------------
    # 1. Input pins
    # ------------------------------------------------------------------
    pkg_sha = sha256_file(pkg)
    pkg_bytes = pkg.stat().st_size
    add(checks, "input.pkg.pin", pkg_sha == PKG_SHA256 and pkg_bytes == PKG_BYTES,
        {"sha256": pkg_sha, "bytes": pkg_bytes})

    elf_sha = sha256_file(elf)
    elf_bytes = elf.stat().st_size
    add(checks, "input.elf.pin", elf_sha == ELF_SHA256 and elf_bytes == ELF_BYTES,
        {"sha256": elf_sha, "bytes": elf_bytes})

    manifest_bytes = manifest_path.read_bytes()
    manifest_obj = json.loads(manifest_bytes.decode("utf-8"))
    manifest_pin = eval_manifest_pin(manifest_bytes)
    result["manifest_pin"] = manifest_pin
    add(checks, "input.manifest.lf_blob_pin", manifest_pin["matches_committed_lf_pin"], {
        "raw_sha256": manifest_pin["raw_sha256"],
        "lf_sha256": manifest_pin["lf_sha256"],
        "bytes": manifest_pin["raw_bytes"],
    })
    add(checks, "input.manifest.declared_crlf_pin", manifest_pin["matches_declared_crlf_pin"], {
        "raw_sha256": manifest_pin["raw_sha256"],
        "crlf_sha256": manifest_pin["crlf_sha256"],
        "crlf_bytes": manifest_pin["crlf_bytes"],
        "note": "declared 8cfd506e pin equals CRLF-normalised bytes; committed git blob is LF 456d857f",
    })

    report = json.loads(report_path.read_text(encoding="utf-8"))
    result["package_report_sha256"] = sha256_bytes(report_path.read_bytes())
    app = report.get("app") or {}
    rep_elf = app.get("elf") or {}
    rep_eb = app.get("eboot") or {}
    rep_extras = (report.get("staging") or {}).get("extras") or []
    rep_shader_extras = {e["path"]: e for e in rep_extras if e.get("kind") == "shader"}
    rep_elf_ok = rep_elf.get("sha256") == ELF_SHA256 and rep_elf.get("bytes") == ELF_BYTES
    rep_eb_ok = rep_eb.get("sha256") == EBOOT_SHA256 and rep_eb.get("bytes") == EBOOT_BYTES
    rep_extra_ok = len(rep_shader_extras) == EXPECTED_SHADER_COUNT and all(
        rep_shader_extras.get(f"assets/shaders/{s['file']}", {}).get("sha256") == s["sha256"]
        and rep_shader_extras.get(f"assets/shaders/{s['file']}", {}).get("bytes") == s["size"]
        for s in manifest_obj.get("shaders", [])
    )
    add(checks, "input.package_report.project_pins",
        rep_elf_ok and rep_eb_ok and rep_extra_ok and app.get("fself") == "created-from-elf",
        {
            "sha256": result["package_report_sha256"],
            "elf_pin_ok": rep_elf_ok,
            "eboot_pin_ok": rep_eb_ok,
            "fself": app.get("fself"),
            "shader_extras_count": len(rep_shader_extras),
            "shader_extras_pin_ok": rep_extra_ok,
        })

    # ------------------------------------------------------------------
    # 2. PkgTool.Core validate / listentries / extract
    # ------------------------------------------------------------------
    ver = run_cmd([str(pkgtool), "version"], timeout=60.0, env=env)
    result["pkgtool_version"] = {
        "rc": ver["rc"],
        "lines": ver["stdout"].strip().splitlines()[:3],
    }
    add(checks, "pkgtool.version", ver["rc"] == 0 and "PkgTool" in ver["stdout"],
        result["pkgtool_version"])

    val = run_cmd([str(pkgtool), "pkg_validate", str(pkg)], timeout=900.0, env=env)
    val_out = val["stdout"] + "\n" + val["stderr"]
    ok_lines = sum(1 for ln in val_out.splitlines() if ln.startswith("[OK]"))
    fail_lines = sum(1 for ln in val_out.splitlines() if "[FAIL]" in ln or ln.startswith("[ERR"))
    result["pkg_validate"] = {
        "rc": val["rc"],
        "ok_lines": ok_lines,
        "fail_lines": fail_lines,
        "tail": tail_lines(val_out, 4),
        "elapsed_s": val["elapsed_s"],
    }
    add(checks, "pkgtool.validate", val["rc"] == 0 and ok_lines == 28 and fail_lines == 0,
        result["pkg_validate"])

    lst = run_cmd([str(pkgtool), "pkg_listentries", str(pkg)], timeout=300.0, env=env)
    lst_out = lst["stdout"]
    entry_lines = [ln for ln in lst_out.splitlines() if ln.startswith("0x")]
    has_sfo = "PARAM_SFO" in lst_out
    has_icon = "ICON0_PNG" in lst_out
    result["pkg_listentries"] = {
        "rc": lst["rc"],
        "entry_count": len(entry_lines),
        "has_param_sfo": has_sfo,
        "has_icon0_png": has_icon,
        "entries": entry_lines,
    }
    add(checks, "pkgtool.listentries",
        lst["rc"] == 0 and len(entry_lines) == 14 and has_sfo and has_icon,
        {k: v for k, v in result["pkg_listentries"].items() if k != "entries"})

    ext = None
    if not args.skip_extract:
        if extract_dir.exists():
            shutil.rmtree(extract_dir)
        extract_dir.mkdir(parents=True, exist_ok=True)
        ext = run_cmd([str(pkgtool), "pkg_extract", str(pkg), str(extract_dir)],
                      timeout=900.0, env=env)
        result["pkg_extract"] = {
            "rc": ext["rc"],
            "elapsed_s": ext["elapsed_s"],
            "tail": tail_lines(ext["stdout"] + "\n" + ext["stderr"], 4),
        }
    uroot = extract_dir / "uroot"
    extracted_files = sorted(p for p in uroot.rglob("*") if p.is_file()) if uroot.is_dir() else []
    if ext is not None:
        result["pkg_extract"]["file_count"] = len(extracted_files)
        add(checks, "pkgtool.extract",
            ext["rc"] == 0 and len(extracted_files) == EXPECTED_EXTRACT_FILES,
            result["pkg_extract"])
    else:
        add(checks, "extract.tree_present",
            len(extracted_files) == EXPECTED_EXTRACT_FILES,
            {"file_count": len(extracted_files), "note": "reused extraction (--skip-extract)"})

    # ------------------------------------------------------------------
    # 3. Extracted payload: eboot + 7 shaders + manifest + staging pins
    # ------------------------------------------------------------------
    eboot_path = uroot / "eboot.bin"
    eboot_bytes_data = b""
    if eboot_path.is_file():
        eboot_bytes_data = eboot_path.read_bytes()
        extracted_eb_sha = sha256_bytes(eboot_bytes_data)
        extracted_eb_size = len(eboot_bytes_data)
        extracted_eb_magic = eboot_bytes_data[:4].hex()
    else:
        extracted_eb_sha = None
        extracted_eb_size = 0
        extracted_eb_magic = None
    result["extracted_eboot"] = {
        "sha256": extracted_eb_sha,
        "bytes": extracted_eb_size,
        "magic": extracted_eb_magic,
    }
    add(checks, "extract.eboot.pin",
        extracted_eb_sha == EBOOT_SHA256
        and extracted_eb_size == EBOOT_BYTES
        and extracted_eb_magic == EBOOT_MAGIC.hex(),
        result["extracted_eboot"])

    shader_dir = uroot / "assets" / "shaders"
    shader_pin = eval_shader_pin_set(shader_dir, manifest_obj)
    result["shader_blob_pins"] = shader_pin
    add(checks, "extract.shaders.manifest_pins_7_of_7", shader_pin["pin_ok"],
        {k: v for k, v in shader_pin.items() if k != "matched"} | {"matched_count": len(shader_pin["matched"])})

    # package-report extras vs actual extracted blobs
    extras_actual = {}
    for entry in manifest_obj.get("shaders", []):
        name = entry["file"]
        p = shader_dir / name
        if p.is_file():
            extras_actual[f"assets/shaders/{name}"] = {
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            }
    extras_match = len(rep_shader_extras) == EXPECTED_SHADER_COUNT and all(
        extras_actual.get(path, {}).get("sha256") == e.get("sha256")
        and extras_actual.get(path, {}).get("bytes") == e.get("bytes")
        for path, e in rep_shader_extras.items()
    )
    add(checks, "extract.shaders.package_report_extras_7_of_7", extras_match,
        {"package_report_shader_extras": len(rep_shader_extras), "extracted_shader_files": len(extras_actual)})

    regen_manifest = work_dir / "regen_shader_manifest.json"
    if regen_manifest.exists():
        regen_manifest.unlink()
    sres = validate_shader_dir(validate_sb, shader_dir, regen_manifest)
    regen_ok = False
    regen_pin = None
    if regen_manifest.is_file():
        regen_pin = eval_manifest_pin(regen_manifest.read_bytes())
        regen_ok = (
            regen_pin["crlf_sha256"] == MANIFEST_PIN_CRLF
            and regen_pin["lf_sha256"] == MANIFEST_SHA256_LF
            and regen_manifest.read_bytes().replace(b"\r\n", b"\n")
            == manifest_bytes.replace(b"\r\n", b"\n")
        )
    result["validate_sb"] = {
        "rc": sres["rc"],
        "ok_count": len(sres["ok_lines"]),
        "fail_lines": sres["fail_lines"],
        "summary": sres["summary"],
        "elapsed_s": sres["elapsed_s"],
        "regen_manifest": regen_pin,
    }
    add(checks, "extract.shaders.validate_sb_structural",
        sres["rc"] == 0 and len(sres["ok_lines"]) == EXPECTED_SHADER_COUNT and not sres["fail_lines"],
        {k: v for k, v in result["validate_sb"].items() if k != "regen_manifest"})
    add(checks, "extract.shaders.regen_manifest_pin",
        regen_ok, regen_pin)

    # Every staging.files entry present in the extraction is re-hashed.
    staging_files = {
        f["path"]: f
        for f in ((report.get("staging") or {}).get("files") or [])
        if isinstance(f, dict) and "path" in f
    }
    actual_rel = {p.relative_to(uroot).as_posix(): p for p in extracted_files}
    missing_from_extract = sorted(set(staging_files) - set(actual_rel))
    extra_in_extract = sorted(set(actual_rel) - set(staging_files))
    matched_files = []
    mismatched_files = []
    for rel in sorted(set(staging_files) & set(actual_rel)):
        pinned = staging_files[rel]
        p = actual_rel[rel]
        size = p.stat().st_size
        digest = sha256_file(p)
        if size == pinned.get("bytes") and digest == pinned.get("sha256"):
            matched_files.append(rel)
        else:
            mismatched_files.append(
                {
                    "path": rel,
                    "expected_bytes": pinned.get("bytes"),
                    "actual_bytes": size,
                    "expected_sha256": pinned.get("sha256"),
                    "actual_sha256": digest,
                }
            )
    staging_ok = (
        len(staging_files) == EXPECTED_STAGING_FILES
        and len(matched_files) == EXPECTED_STAGING_MATCHES
        and not mismatched_files
        and set(missing_from_extract) == PKG_METADATA_ONLY_PATHS
        and set(extra_in_extract) == EXTRACT_ONLY_EXTRA_PATHS
    )
    result["staging_pin_audit"] = {
        "declared_staging_files": len(staging_files),
        "extracted_files": len(actual_rel),
        "matched": len(matched_files),
        "mismatched": mismatched_files,
        "staging_missing_from_extract": missing_from_extract,
        "extracted_not_staged": extra_in_extract,
        "note": "param.sfo/icon0.png are PKG header entries (PARAM_SFO/ICON0_PNG), not extracted as files; sce_sys/keystone is extracted-only",
    }
    add(checks, "extract.staging_files_rehash",
        staging_ok,
        {k: v for k, v in result["staging_pin_audit"].items() if k != "note"})

    # ------------------------------------------------------------------
    # 4. Embedded ELF <-> OELF <-> eboot chain
    # ------------------------------------------------------------------
    with elf.open("rb") as f:
        elf_data = f.read()
    token_scan = scan_elf_tokens(elf_data)
    result["elf_token_scan"] = token_scan
    add(checks, "elf.token_scan",
        token_scan["mangled_host_path_count"] == 0
        and token_scan["shader_literal_count"] == 1
        and token_scan["shader_literal_nul_terminated_count"] == 1,
        token_scan)

    # Preserve any pre-existing file at the canonical staging path.
    backup_path: Path | None = None
    existed = stage_path.exists()
    if existed:
        backup_path = work_dir / "canonical_stage_backup.bin"
        shutil.copyfile(stage_path, backup_path)
    try:
        fself = run_create_fself(
            create_fself, stage_path, args.elf_stage_path, elf,
            work_dir / "fself_exact", "exact", env
        )
        result["fself_reproduction"] = {
            k: v for k, v in fself.items() if not k.startswith("_")
        }
        add(checks, "fself.reproduce.oelf_pin",
            fself["rc"] == 0
            and fself["oelf_sha256"] == OELF_SHA256
            and fself["oelf_bytes"] == OELF_BYTES,
            {"sha256": fself["oelf_sha256"], "bytes": fself["oelf_bytes"], "rc": fself["rc"]})
        add(checks, "fself.reproduce.eboot_pin",
            fself["rc"] == 0
            and fself["eboot_sha256"] == EBOOT_SHA256
            and fself["eboot_bytes"] == EBOOT_BYTES
            and Path(fself["_eboot_path"]).read_bytes() == eboot_bytes_data,
            {
                "sha256": fself["eboot_sha256"],
                "bytes": fself["eboot_bytes"],
                "byte_identical_to_extracted_eboot": Path(fself["_eboot_path"]).read_bytes()
                == eboot_bytes_data if fself["eboot_sha256"] else False,
            })

        rep_eboot = Path(fself["_eboot_path"]).read_bytes() if fself["eboot_sha256"] else b""
        rep_oelf = Path(fself["_oelf_path"]).read_bytes() if fself["oelf_sha256"] else b""
        fsinfo = parse_fself(rep_eboot) if rep_eboot else None
        chain_detail: dict[str, Any] = {}
        if fsinfo and rep_oelf:
            elf_off = fsinfo["embedded_elf_offset"]
            ex_off = fsinfo["exinfo_offset"]
            embedded_hdr = rep_eboot[elf_off : elf_off + 0x240]
            exinfo_digest = rep_eboot[ex_off + 0x20 : ex_off + 0x40]
            elf_entry = struct.unpack_from("<Q", elf_data, 0x18)[0]
            elf_phoff = struct.unpack_from("<Q", elf_data, 0x20)[0]
            elf_shoff = struct.unpack_from("<Q", elf_data, 0x28)[0]
            elf_phnum, elf_shentsize, elf_shnum = struct.unpack_from("<HHH", elf_data, 0x38)
            emb_entry = struct.unpack_from("<Q", embedded_hdr, 0x18)[0]
            emb_phoff = struct.unpack_from("<Q", embedded_hdr, 0x20)[0]
            emb_shoff = struct.unpack_from("<Q", embedded_hdr, 0x28)[0]
            emb_phnum, _, emb_shnum = struct.unpack_from("<HHH", embedded_hdr, 0x38)
            chain_detail["fself"] = {
                "magic_hex": fsinfo["magic_hex"],
                "num_entries": fsinfo["num_entries"],
                "file_size": fsinfo["file_size"],
                "embedded_elf_offset": elf_off,
                "exinfo_offset": ex_off,
            }
            chain_detail["exinfo_digest_equals_oelf_sha256"] = (
                exinfo_digest.hex() == OELF_SHA256
            )
            chain_detail["embedded_elf_header_equals_oelf_header_phdrs"] = (
                embedded_hdr == rep_oelf[:0x240]
            )
            chain_detail["embedded_header_fields"] = {
                "e_entry": emb_entry,
                "e_phoff": emb_phoff,
                "e_shoff": emb_shoff,
                "e_phnum": emb_phnum,
                "e_shnum": emb_shnum,
                "candidate_elf_e_entry": elf_entry,
                "candidate_elf_e_phoff": elf_phoff,
                "candidate_elf_e_shoff": elf_shoff,
                "candidate_elf_e_phnum": elf_phnum,
                "candidate_elf_e_shnum": elf_shnum,
            }
            fields_ok = (
                emb_entry == elf_entry
                and emb_phoff == elf_phoff
                and emb_shoff == elf_shoff
                and emb_phnum == elf_phnum
                and emb_shnum == elf_shnum
            )
            oelf_phdrs = parse_elf_phdrs(rep_oelf)
            data_entries = [fsinfo["entries"][i] for i in (1, 3, 5, 7)]
            seg_detail = []
            seg_ok = True
            expected_ph_idx = [0, 1, 2, 8]
            for ent, phi in zip(data_entries, expected_ph_idx):
                ph = oelf_phdrs[phi]
                off, size = ent["offset"], ent["filesz"]
                seg_bytes = rep_eboot[off : off + size]
                oelf_seg = rep_oelf[ph["offset"] : ph["offset"] + ph["filesz"]]
                eq_oelf = seg_bytes == oelf_seg
                in_elf_range = ph["offset"] + ph["filesz"] <= len(elf_data)
                eq_elf = (
                    ph["offset"] + ph["filesz"] <= len(elf_data)
                    and seg_bytes == elf_data[ph["offset"] : ph["offset"] + ph["filesz"]]
                )
                # OELF ph0/ph1 preserve the candidate ELF data ranges unchanged;
                # ph2 has a 4-byte create-fself rewrite; ph8 is the appended
                # segment beyond the input ELF length.
                if phi in (0, 1) and not eq_elf:
                    seg_ok = False
                if not eq_oelf:
                    seg_ok = False
                seg_detail.append(
                    {
                        "fself_entry": ent["index"],
                        "fself_offset": off,
                        "fself_filesz": size,
                        "oelf_phdr_index": phi,
                        "oelf_segment_offset": ph["offset"],
                        "oelf_segment_filesz": ph["filesz"],
                        "fself_entry_equals_oelf_segment": eq_oelf,
                        "equals_candidate_elf_range": eq_elf,
                        "candidate_elf_in_range": in_elf_range,
                    }
                )
            chain_detail["segments"] = seg_detail
            chain_detail["segments_ok"] = seg_ok
            chain_detail["fields_ok"] = fields_ok
        result["fself_chain"] = chain_detail
        add(checks, "fself.chain.exinfo_and_embedded_elf",
            bool(fsinfo)
            and chain_detail.get("exinfo_digest_equals_oelf_sha256")
            and chain_detail.get("embedded_elf_header_equals_oelf_header_phdrs")
            and chain_detail.get("fields_ok"),
            {
                "exinfo_digest_equals_oelf_sha256": chain_detail.get(
                    "exinfo_digest_equals_oelf_sha256"
                ),
                "embedded_elf_header_equals_oelf_header_phdrs": chain_detail.get(
                    "embedded_elf_header_equals_oelf_header_phdrs"
                ),
                "fields_ok": chain_detail.get("fields_ok"),
            })
        add(checks, "fself.chain.segments",
            bool(chain_detail.get("segments_ok")),
            chain_detail.get("segments"))

        # ------------------------------------------------------------------
        # 5. Negative controls
        # ------------------------------------------------------------------
        neg: dict[str, Any] = {"enabled": bool(args.negative_controls), "controls": []}
        if args.negative_controls:
            # 5a. stale ELF controls
            for stale_arg in args.stale_elf:
                stale_path = Path(stale_arg)
                stale_sha = sha256_file(stale_path)
                stale_size = stale_path.stat().st_size
                stale_scan = scan_elf_tokens(stale_path.read_bytes())
                stale_run = run_create_fself(
                    create_fself,
                    stage_path,
                    args.elf_stage_path,
                    stale_path,
                    work_dir / "neg_elf",
                    f"stale_{stale_sha[:8]}",
                    env,
                )
                pin_reject = stale_sha != ELF_SHA256 or stale_size != ELF_BYTES
                derived_reject = (
                    stale_run["rc"] != 0
                    or stale_run["eboot_sha256"] != EBOOT_SHA256
                    or Path(stale_run["_eboot_path"]).read_bytes() != eboot_bytes_data
                )
                rejected = pin_reject and derived_reject
                neg["controls"].append(
                    {
                        "name": f"stale_elf_{stale_sha[:8]}",
                        "kind": "stale_elf",
                        "input": str(stale_path),
                        "expected": "reject",
                        "rejected": rejected,
                        "pin_sha256": stale_sha,
                        "pin_bytes": stale_size,
                        "pin_rejected": pin_reject,
                        "token_scan": stale_scan,
                        "derived_oelf_sha256": stale_run["oelf_sha256"],
                        "derived_eboot_sha256": stale_run["eboot_sha256"],
                        "derived_eboot_equals_canonical": stale_run["eboot_sha256"]
                        == EBOOT_SHA256,
                        "derived_create_fself_rc": stale_run["rc"],
                        "derived_rejected": derived_reject,
                    }
                )

            # 5b. stale / tampered shader controls
            neg_sh_root = work_dir / "neg_shaders"
            if neg_sh_root.exists():
                shutil.rmtree(neg_sh_root)
            neg_sh_root.mkdir(parents=True, exist_ok=True)

            def make_shader_case(name: str) -> Path:
                dst = neg_sh_root / name
                if dst.exists():
                    shutil.rmtree(dst)
                shutil.copytree(shader_dir, dst)
                return dst

            # (i) tampered clear.frag.sb byte in GCN code region
            d = make_shader_case("tamper_clear_byte")
            f = d / "clear.frag.sb"
            b = bytearray(f.read_bytes())
            orig_b = b[120]
            b[120] ^= 0xFF
            f.write_bytes(bytes(b))
            v = validate_shader_dir(validate_sb, d)
            pin = eval_shader_pin_set(d, manifest_obj)
            rejected = (not pin["pin_ok"]) and v["rc"] != 0
            neg["controls"].append(
                {
                    "name": "shader_tamper_clear_byte",
                    "kind": "tampered_shader",
                    "expected": "reject",
                    "rejected": rejected,
                    "mutation": f"clear.frag.sb byte[120] 0x{orig_b:02x} -> 0x{b[120]:02x}",
                    "manifest_pin_ok": pin["pin_ok"],
                    "manifest_mismatches": pin["mismatches"],
                    "validate_sb_rc": v["rc"],
                    "validate_sb_fail_lines": v["fail_lines"],
                    "validate_sb_summary": v["summary"],
                }
            )

            # (ii) valid-but-wrong shader swap: dg_scene3d.frag.sb <- tri_static.frag.sb
            d = make_shader_case("swap_dg_scene3d_frag")
            shutil.copyfile(d / "tri_static.frag.sb", d / "dg_scene3d.frag.sb")
            v = validate_shader_dir(validate_sb, d)
            pin = eval_shader_pin_set(d, manifest_obj)
            rejected = not pin["pin_ok"]
            neg["controls"].append(
                {
                    "name": "shader_swap_valid_dg_scene3d_frag",
                    "kind": "valid_but_wrong_shader",
                    "expected": "reject",
                    "rejected": rejected,
                    "mutation": "dg_scene3d.frag.sb replaced with tri_static.frag.sb bytes",
                    "manifest_pin_ok": pin["pin_ok"],
                    "manifest_mismatches": pin["mismatches"],
                    "validate_sb_rc": v["rc"],
                    "validate_sb_fail_lines": v["fail_lines"],
                    "note": "validate_sb.py alone returns rc0 (format/CRC valid); manifest per-file pins reject",
                }
            )

            # (iii) missing dg_scene3d.frag.sb (validator gap check)
            d = make_shader_case("missing_dg_scene3d_frag")
            (d / "dg_scene3d.frag.sb").unlink()
            v = validate_shader_dir(validate_sb, d)
            pin = eval_shader_pin_set(d, manifest_obj)
            rejected = not pin["pin_ok"]
            neg["controls"].append(
                {
                    "name": "shader_missing_dg_scene3d_frag",
                    "kind": "missing_optional_to_validator",
                    "expected": "reject",
                    "rejected": rejected,
                    "mutation": "dg_scene3d.frag.sb removed",
                    "manifest_pin_ok": pin["pin_ok"],
                    "manifest_missing": pin["missing"],
                    "validate_sb_rc": v["rc"],
                    "validate_sb_ok_count": len(v["ok_lines"]),
                    "note": "validate_sb.py alone returns rc0 (REQUIRED_SHADERS lists 5); manifest 7-name coverage rejects",
                }
            )

            # (iv) missing clear.frag.sb
            d = make_shader_case("missing_clear_frag")
            (d / "clear.frag.sb").unlink()
            v = validate_shader_dir(validate_sb, d)
            pin = eval_shader_pin_set(d, manifest_obj)
            rejected = (not pin["pin_ok"]) and v["rc"] != 0
            neg["controls"].append(
                {
                    "name": "shader_missing_clear_frag",
                    "kind": "missing_required_shader",
                    "expected": "reject",
                    "rejected": rejected,
                    "mutation": "clear.frag.sb removed",
                    "manifest_pin_ok": pin["pin_ok"],
                    "manifest_missing": pin["missing"],
                    "validate_sb_rc": v["rc"],
                    "validate_sb_summary": v["summary"],
                }
            )

            # (v) tampered manifest entry (stale pin semantics)
            tampered_manifest = json.loads(manifest_bytes.decode("utf-8"))
            first = tampered_manifest["shaders"][0]
            orig_sha = first["sha256"]
            first["sha256"] = ("0" if orig_sha[0] != "0" else "1") + orig_sha[1:]
            tampered_path = neg_sh_root / "tampered_manifest.json"
            tampered_path.write_text(
                json.dumps(tampered_manifest, indent=2) + "\n", encoding="utf-8"
            )
            tbytes = tampered_path.read_bytes()
            tpin = eval_manifest_pin(tbytes)
            tset = eval_shader_pin_set(shader_dir, tampered_manifest)
            rejected = (
                not tpin["matches_declared_crlf_pin"]
                and not tpin["matches_committed_lf_pin"]
                and not tset["pin_ok"]
            )
            neg["controls"].append(
                {
                    "name": "manifest_tampered_clear_entry",
                    "kind": "tampered_manifest",
                    "expected": "reject",
                    "rejected": rejected,
                    "mutation": f"clear.frag.sb manifest sha256 {orig_sha[:8]}... -> {first['sha256'][:8]}...",
                    "manifest_pin": tpin,
                    "shader_set_pin_ok": tset["pin_ok"],
                    "shader_set_mismatches": tset["mismatches"],
                }
            )

        result["negative_controls"] = neg
        neg_ok = (not neg["enabled"]) or all(c["rejected"] for c in neg["controls"])
        if neg["enabled"]:
            add(checks, "negative_controls.all_rejected", neg_ok,
                {"controls": [{ "name": c["name"], "rejected": c["rejected"]} for c in neg["controls"]]})
    finally:
        # restore canonical staging path state
        try:
            if backup_path is not None and backup_path.exists():
                shutil.copyfile(backup_path, stage_path)
            elif stage_path.exists():
                stage_path.unlink()
        except OSError:
            pass

    failed = [c for c in checks if not c["ok"]]
    result["summary"] = {
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": len(failed),
        "failed_checks": [c["name"] for c in failed],
    }
    result["verdict"] = "PASS" if not failed else "FAIL"
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        f"P02D_VERIFY {result['verdict']} checks={result['summary']['checks_passed']}/"
        f"{result['summary']['checks_total']} failed={len(failed)}"
    )
    if failed:
        for c in failed:
            print(f"  FAIL {c['name']}: {json.dumps(c['detail'])[:400]}")
    env_neg = result.get("negative_controls")
    if env_neg and env_neg.get("enabled"):
        for c in env_neg["controls"]:
            print(f"  NEG {c['name']}: rejected={c['rejected']}")
    print(f"  json_out={json_out}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
