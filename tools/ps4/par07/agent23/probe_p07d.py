#!/usr/bin/env python3
"""par07 P07-D (agent-23) deterministic probe: corrupt / missing / legacy saves.

Compares the candidate port's save/load handling with the original shipping
loader's statically disassembled semantics (``0x142890130`` loader core,
``0x1461b0cf0`` legacy scan/migration, ``0x1461b1090`` slot path builder) and
with the port's own documented policies.

Outputs a machine-readable JSON evidence file (``--out``).  Nothing here
writes into the candidate worktree; all derived fixtures and runtime dirs live
under ``--work`` (default: temp dir).

Prerequisites:
  * ``--candidate`` points at the candidate worktree/commit to test.
  * That worktree has been built with tests (default build dir
    ``<candidate>/build-par07``); ``probe_cpp.exe`` is compiled on demand from
    ``probe_cpp.cpp`` next to this script using the candidate's include paths
    and static libraries, and ``dg_runtime.exe`` is taken from the build dir.
  * Python codec vectors live in ``<candidate>/tests/gameplay/save_vectors``.

Example:
  python tools/ps4/par07/agent23/probe_p07d.py \
      --candidate C:\\dgps4-a23\\work\\par07_a23\\cand \
      --out reports/evidence/par07/agent23/p07d_probe_results.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

DEFAULT_ORIGINAL_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_WORK = Path(
    r"C:\Users\RDP\AppData\Local\Temp\opencode\par07_a23\run"
)
BOOT_SCRIPT = "idle 52\n" + ("press confirm\n" * 22)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 180) -> dict:
    env = dict(os.environ)
    if "mingw64" in os.environ.get("PATH", "").lower() or True:
        # Make g++/DLLs discoverable on this RDP image without requiring a
        # shell-level PATH change.
        mingw = r"C:\mingw64\bin"
        if os.path.isdir(mingw) and mingw.lower() not in env.get("PATH", "").lower():
            env["PATH"] = mingw + os.pathsep + env.get("PATH", "")
    try:
        cp = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
        return {
            "cmd": cmd,
            "exit": cp.returncode,
            "stdout": cp.stdout,
            "stderr": cp.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "cmd": cmd,
            "exit": None,
            "stdout": (exc.stdout or "") if isinstance(exc.stdout, str) else "",
            "stderr": "TIMEOUT after %ss" % timeout,
        }


# ---------------------------------------------------------------------------
# Variant construction (pure functions over committed vectors)
# ---------------------------------------------------------------------------

def fstring_wire(text: str) -> bytes:
    raw = text.encode("ascii") + b"\x00"
    return struct.pack("<i", len(raw)) + raw


def find_class_offset(data: bytes, class_text: str) -> int:
    wire = fstring_wire(class_text)
    pos = data.find(wire)
    if pos < 0:
        raise SystemExit("class FString wire not found in fixture")
    if data.find(wire, pos + 1) >= 0:
        raise SystemExit("class FString wire not unique in fixture")
    return pos


def patch_i32(data: bytes, offset: int, value: int) -> bytes:
    return data[:offset] + struct.pack("<i", value) + data[offset + 4:]


def build_variants(vectors: dict[str, bytes]) -> tuple[list[dict], dict[str, dict]]:
    """Returns (metadata list, variant bytes by id)."""
    savegame = vectors["bcs_savegame_default.sav"]
    system = vectors["bcs_system_default.sav"]
    system_culture = vectors["bcs_system_culture.sav"]
    future = vectors["bcs_savegame_future_data_version.sav"]
    fv4 = vectors["bcs_savegame_file_version4.sav"]
    p12_fv2 = vectors["p12_file_version2.sav"]

    class_off = find_class_offset(savegame, "/Script/Bacchus.BCS_SaveGame")
    class_wire = fstring_wire("/Script/Bacchus.BCS_SaveGame")

    variants: dict[str, bytes] = {}
    meta: list[dict] = []

    def add(vid: str, data: bytes, base: str, transform: str,
            modes: list[str], expected_original: str, basis: str,
            evidence: str, confidence: str = "high") -> None:
        variants[vid] = data
        meta.append({
            "id": vid,
            "base": base,
            "transform": transform,
            "size": len(data),
            "sha256": sha256_bytes(data),
            "cpp_modes": modes,
            "expected_original": expected_original,
            "basis": basis,
            "evidence": evidence,
            "confidence": confidence,
        })

    # Committed fixtures (unchanged) --------------------------------------
    add("fx_savegame_default", savegame, "bcs_savegame_default.sav", "none",
        ["generic", "savegame", "system"],
        "parses generic GVAS and instantiates /Script/Bacchus.BCS_SaveGame",
        "static-disasm+owner-probe31",
        "0x142890130 loader core; probe31/32 baseline accepted", "high")
    add("fx_system_default", system, "bcs_system_default.sav", "none",
        ["generic", "system", "savegame"],
        "parses generic GVAS and instantiates /Script/Bacchus.BCS_SystemSaveGame",
        "static-disasm+owner-probe31",
        "0x142890130; probe31 accepted SystemData", "high")
    add("fx_file_version4", fv4, "bcs_savegame_file_version4.sav", "none",
        ["generic", "savegame"],
        "FileVersion=4 takes the same >=3 branch (no upper bound) -> accepted",
        "static-disasm+owner-probe31",
        "cmp [rsp+0x54],3; jl legacy at 0x1428902f1 (no >3 check); probe31 c_ver4 accepted",
        "high")
    add("fx_future_data_version", future, "bcs_savegame_future_data_version.sav", "none",
        ["generic", "savegame", "system"],
        "loader accepts generic GVAS; SaveDataVersion=4 is a property value; "
        "game-level version gate (if any) is outside 0x142890130 and unprobed",
        "static-disasm", "0x142890130 only parses properties", "medium")
    add("fx_p12_file_version2", p12_fv2, "p12_file_version2.sav", "none",
        ["generic", "savegame"],
        "FileVersion=2 enters the legacy branch at 0x142890308 (single i32 package "
        "version, fmt-2 container); this 44-byte all-zero body then fails in the "
        "legacy parser / empty class resolution (indirect reject)",
        "static-disasm",
        "cmp [rsp+0x54],3; jl 0x142890308; branch reads 1 i32 then 0x1412a1690; "
        "no explicit version reject", "medium")
    add("fx_system_culture", system_culture, "bcs_system_culture.sav", "none",
        ["generic", "system"],
        "accepted; SaveDataVersion=3, CultureName=en-US", "static-disasm",
        "0x142890130", "high")

    # FileVersion variants --------------------------------------------------
    add("dv_fv4_patched", patch_i32(savegame, 4, 4), "bcs_savegame_default.sav",
        "FileVersion@0x04 -> 4 (v3 body unchanged)", ["generic", "savegame"],
        "accepted (same >=3 path; no upper bound)", "static-disasm+owner-probe31",
        "0x1428902f1 cmp 3 / jl only; probe31 c_ver4 accepted", "high")
    add("dv_fv5_patched", patch_i32(savegame, 4, 5), "bcs_savegame_default.sav",
        "FileVersion@0x04 -> 5 (v3 body unchanged)", ["generic", "savegame"],
        "accepted (same >=3 path; no upper bound)", "static-disasm",
        "0x1428902f1 only compares against 3; no >3 path differs", "high")
    add("dv_fv2_v3layout", patch_i32(savegame, 4, 2), "bcs_savegame_default.sav",
        "FileVersion@0x04 -> 2 (v3 body unchanged)", ["generic", "savegame"],
        "no explicit reject: legacy branch reads ONE i32 package version instead of "
        "two, so the v3 body is misaligned by 4 bytes and later parsing fails "
        "(indirect); a true fv2 layout does not take this path",
        "static-disasm",
        "0x1428902f1 jl 0x142890308 -> 0x142890319 single i32 vs 0x1412a15c0 pair",
        "high")
    add("dv_fv2_legacy_crafted", (
        b"GVAS" + struct.pack("<i", 2) + struct.pack("<i", 522)
        + struct.pack("<HHHI", 4, 27, 0, 0)
        + fstring_wire("++UE4+Release-4.27")
        + struct.pack("<i", 2) + struct.pack("<i", 0)
        + class_wire + b"\x00" + fstring_wire("None") + b"\x00\x00\x00\x00"
    ), "synthetic legacy fv2 header",
        "magic+FileVersion=2+single i32 package version+engine version+cvf=2+count=0"
        "+class BCS_SaveGame+None+trailer", ["generic", "savegame"],
        "no version rejection at 0x1428902f1; legacy branch executes. Whether the "
        "fmt-2 custom-version container body (0x1412fb29c) matches count=0 is NOT "
        "decoded, so final accept is unproven (port refuses before reading body)",
        "static-disasm (partial; fmt-2 body layout undecoded)",
        "0x142890308..0x142890379; 0x1428903ad jl only skips fv<2; 0x1412fb250 dispatch",
        "low")
    add("dv_fv4_low_ue", (
        patch_i32(patch_i32(savegame, 4, 4), 8, 400)[:12]
        + struct.pack("<i", 900)
        + savegame[16:]
    ), "bcs_savegame_default.sav",
        "FileVersion->4, UE4Version->400, UE5Version->900", ["generic", "savegame"],
        "accepted (package versions are passed to archive via 0x1412a15c0 and "
        "vtable +0x100/+0x110; no floor check in loader)",
        "static-disasm+owner-probe31",
        "0x142890301 0x1412a15c0 -> [rsp+0x58] -> vtable +0x100; probe31 accepted "
        "523/1019", "medium")

    # CustomVersionFormat variants -----------------------------------------
    # Offset 0x30 from docs/gameplay/save_format_recovered.md section 1.1; verify.
    cvf_off = 0x30
    if savegame[cvf_off:cvf_off + 4] != struct.pack("<i", 3):
        raise SystemExit("unexpected CustomVersionFormat offset in default fixture")
    for vid, val in (
        ("dv_cvf_lowbyte3_0x103", 0x103),
        ("dv_cvf_highbit_low3", -2147483645),  # 0x80000003 low byte 3
        ("dv_cvf_1", 1),
        ("dv_cvf_2", 2),
        ("dv_cvf_0", 0),
    ):
        if val == 0x103:
            exp = ("accepted by the v3 parser: loader passes only the LOW BYTE "
                   "(movzx r8d, byte [rbp-0x80]) to 0x1412fb1f0; low byte 3 selects "
                   "the same v3 custom-version container -> body parses normally")
        elif val < 0:
            exp = ("accepted: low byte 3 selects the v3 custom-version container"
                   " (same as 0x103)")
        elif val == 1:
            exp = ("no reject: low byte 1 selects the fmt-1 container parser "
                   "(0x1412fb3d8); final result depends on fmt-1 body layout "
                   "(not decoded)")
        elif val == 2:
            exp = ("no reject: low byte 2 selects the fmt-2 container parser "
                   "(0x1412fb29c); final result depends on fmt-2 body layout "
                   "(not decoded)")
        else:
            exp = ("no reject: low byte 0 takes the 'other' branch to the fmt-2 "
                   "parser (cmp edx,1; jne 0x1412fb29c); final result depends on "
                   "fmt-2 body layout (not decoded)")
        add(vid, patch_i32(savegame, cvf_off, val), "bcs_savegame_default.sav",
            "CustomVersionFormat@0x30 -> %d (0x%08x)" % (val, val & 0xffffffff),
            ["generic", "savegame"], exp, "static-disasm",
            "0x142890405 movzx r8d, byte [rbp-0x80]; 0x142890412 call 0x1412fb1f0; "
            "dispatch 0x1412fb250", "high" if val in (0x103, -2147483645) else "medium")

    # Magic / class / trailing / truncation --------------------------------
    add("dv_badmagic", b"XXXX" + savegame[4:], "bcs_savegame_default.sav",
        "magic 'GVAS' -> 'XXXX' (header/body valid)", ["generic", "savegame"],
        "no immediate reject at 0x142890283: sets error flag and jumps to class "
        "FString read at 0x142890426 (stream at offset 4 = FileVersion 03 00 00 00 "
        "read as FString length 3 -> garbage class name -> resolve fails -> null); "
        "reject is INDIRECT via class resolution",
        "static-disasm",
        "0x14289028d..0x142890299 jmp 0x142890426; 0x14289042e FString; 0x1413f7c00",
        "high")
    add("dv_badmagic_class_at4", b"XXXX" + savegame[class_off:],
        "bcs_savegame_default.sav",
        "magic 'XXXX' + class FString moved to offset 4 + leading byte + None + "
        "trailer (header skipped by the bad-magic jump)", ["generic", "savegame"],
        "statically predicted ACCEPT: bad-magic path jumps to 0x142890426 with the "
        "stream at offset 4, reads the class FString placed there, resolves "
        "BCS_SaveGame, allocates and deserializes the empty property list",
        "static-disasm (prediction; not live-validated)",
        "0x142890299 jmp 0x142890426; class/NewObject path 0x142890426..0x142890546",
        "medium")
    add("dv_trailing_4", savegame + b"\xde\xad\xbe\xef", "bcs_savegame_default.sav",
        "4 trailing bytes after the 4-byte trailer", ["generic", "savegame"],
        "statically predicted ACCEPT: loader has no end-of-stream check after the "
        "object serializer vtable+0xc8 call at 0x142890546; trailing bytes are "
        "never inspected", "static-disasm (prediction; not live-validated)",
        "0x142890546 call [rax+0xc8]; no remaining-length compare before return",
        "medium")
    add("dv_trailing_1", savegame + b"\x00", "bcs_savegame_default.sav",
        "1 trailing zero byte", ["generic", "savegame"],
        "same as dv_trailing_4: predicted accepted", "static-disasm",
        "no remaining-length check after 0x142890546", "medium")
    add("dv_truncated_100", savegame[:100], "bcs_savegame_default.sav",
        "truncate to 100 bytes", ["generic", "savegame"],
        "reject (stream read past end while parsing custom-version table)",
        "static-disasm", "loader reads header fields sequentially; EOF fails read",
        "high")
    add("dv_empty", b"", "empty", "0 bytes", ["generic", "savegame"],
        "reject (empty reader guard at loader entry)", "static-disasm",
        "0x142890130 entry guard [rcx+8]==0", "high")
    add("dv_class_empty", (
        savegame[:class_off] + struct.pack("<i", 0)
        + savegame[class_off + len(class_wire):]
    ), "bcs_savegame_default.sav",
        "SaveGameClassName FString -> empty", ["generic", "savegame"],
        "reject: ReadFString returns empty class name; 0x1413f7c00 resolve fails "
        "-> null (log path 0x142890475..)", "static-disasm",
        "0x142890426..0x142890473", "high")

    # Cross-class and invalid SaveDataVersion ---------------------------------
    add("dv_system_via_savegame_loader", system, "bcs_system_default.sav",
        "file declares /Script/Bacchus.BCS_SystemSaveGame, passed to savegame loader",
        ["generic", "savegame"],
        "loader instantiates the class named in the file (BCS_SystemSaveGame); a "
        "caller-side cast/expectation is outside 0x142890130 (not inspected)",
        "static-disasm", "0x142890433..0x1428904f2 class resolve + NewObject",
        "medium")
    add("dv_savegame_via_system_loader", savegame, "bcs_savegame_default.sav",
        "file declares BCS_SaveGame, passed to system loader",
        ["generic", "system"],
        "same: loader instantiates BCS_SaveGame; caller-side cast not inspected",
        "static-disasm", "class resolve 0x1413f7c00", "medium")
    add("dv_future_via_system_loader", future, "bcs_savegame_future_data_version.sav",
        "BCS_SaveGame file with SaveDataVersion=4 passed to system loader",
        ["generic", "savegame", "system"],
        "loader accepts the GVAS body (class BCS_SaveGame); caller-side class and "
        "SaveDataVersion checks are outside the loader", "static-disasm",
        "0x142890130 parses properties only", "medium")

    return meta, variants


# ---------------------------------------------------------------------------
# Probe execution
# ---------------------------------------------------------------------------

def compile_cpp_probe(candidate: Path, build_dir: Path, script_dir: Path,
                      out_exe: Path) -> dict:
    src = script_dir / "probe_cpp.cpp"
    libs = [
        build_dir / "lib" / "libdg_save.a",
        build_dir / "lib" / "libdg_persistence.a",
        build_dir / "lib" / "libdg_platform.a",
        build_dir / "lib" / "libdg_core.a",
    ]
    missing = [str(p) for p in libs if not p.is_file()]
    if missing:
        raise SystemExit("missing candidate libs (build first): " + ", ".join(missing))
    cmd = [
        "g++", "-std=c++20", "-O2",
        "-I", str(candidate / "src" / "save" / "include"),
        "-I", str(candidate / "src" / "core" / "include"),
        "-I", str(candidate / "src" / "persistence" / "include"),
        str(src), *[str(p) for p in libs], "-o", str(out_exe),
    ]
    res = run(cmd)
    if res["exit"] != 0:
        raise SystemExit("probe_cpp build failed:\n" + res["stderr"])
    return res


def cpp_json(cpp_exe: Path, args: list[str]) -> dict:
    res = run([str(cpp_exe), *args], timeout=30)
    if res["exit"] != 0:
        return {"_error": res}
    line = res["stdout"].strip().splitlines()[-1]
    return json.loads(line)


def python_probe(codec, data: bytes, policy) -> dict:
    out: dict = {}
    try:
        doc = codec.parse_gvas(data, policy)
        out["generic"] = {
            "ok": True,
            "class": doc.header.class_name.text,
            "file_version": doc.header.file_version,
            "custom_version_format": doc.header.custom_version_format,
            "property_count": len(doc.properties),
            "roundtrip": codec.serialize_gvas(doc) == data,
        }
    except codec.CodecError as exc:
        out["generic"] = {"ok": False, "code": exc.code, "message": exc.message}
    try:
        tf = codec.load_typed(data, policy)
        out["typed"] = {
            "ok": True,
            "schema": tf.schema_name,
            "class": tf.class_name,
            "values": {
                k: v for k, v in tf.values.items()
                if k in ("SaveDataVersion", "CultureName")
            },
        }
    except codec.CodecError as exc:
        out["typed"] = {"ok": False, "code": exc.code, "message": exc.message}
    return out


def parse_kv(line: str) -> dict:
    return {m.group(1): m.group(2) for m in re.finditer(r"(\w+)=([^\s]+)", line)}


def summarize_trace(trace: str) -> dict:
    out: dict = {"boot_load_lines": [], "summary": {}, "summary_save": {},
                 "summary_audio": {}}
    for line in trace.splitlines():
        if line.startswith("boot ") and "load_system_data" in line:
            out["boot_load_lines"].append(line)
        if line.startswith("summary "):
            out["summary"] = parse_kv(line)
            out["summary_line"] = line
        elif line.startswith("summary_save "):
            out["summary_save"] = parse_kv(line)
            out["summary_save_line"] = line
        elif line.startswith("summary_audio "):
            out["summary_audio"] = parse_kv(line)
    return out


def tree_listing(root: Path) -> dict:
    if not root.exists():
        return {"exists": False, "files": []}
    files = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            files.append({
                "rel": p.relative_to(root).as_posix(),
                "size": p.stat().st_size,
                "sha256": sha256_file(p),
            })
    return {"exists": True, "files": files}


def runtime_run(runtime_exe: Path, work: Path, case: str, args: list[str],
                trace_path: Path) -> dict:
    cmd = [str(runtime_exe), *args, "--script", str(work / "boot.script"),
           "--ticks", "100", "--width", "64", "--height", "36",
           "--no-telemetry", "--log-level", "off", "--trace", str(trace_path)]
    res = run(cmd, timeout=120)
    trace = trace_path.read_text(encoding="utf-8", errors="replace") if trace_path.exists() else ""
    summary = summarize_trace(trace)
    result = {
        "case": case,
        "cmd": cmd,
        "exit": res["exit"],
        "stdout": res["stdout"].strip().splitlines()[-2:],
        "stderr": res["stderr"].strip()[-500:],
        "trace_present": trace_path.exists(),
        "trace_sha256": sha256_bytes(trace.encode("utf-8")),
        "summary": summary["summary"],
        "summary_save": summary["summary_save"],
        "boot_load_lines": summary["boot_load_lines"],
    }
    if not trace_path.exists():
        result["stdout_full"] = res["stdout"][-1000:]
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--candidate", default=".", help="candidate worktree")
    ap.add_argument("--build-dir", default="", help="candidate build dir")
    ap.add_argument("--cpp-probe", default="", help="prebuilt probe_cpp.exe")
    ap.add_argument("--runtime-exe", default="", help="prebuilt dg_runtime.exe")
    ap.add_argument("--out", required=True, help="JSON evidence output path")
    ap.add_argument("--work", default=str(DEFAULT_WORK), help="scratch dir")
    ap.add_argument("--original-exe", default=str(DEFAULT_ORIGINAL_EXE))
    args = ap.parse_args(argv)

    script_dir = Path(__file__).resolve().parent
    candidate = Path(args.candidate).resolve()
    build_dir = Path(args.build_dir).resolve() if args.build_dir else candidate / "build-par07"
    work = Path(args.work).resolve()
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    (work / "variants").mkdir()
    (work / "bin").mkdir()
    (work / "boot.script").write_text(BOOT_SCRIPT, encoding="ascii")

    # Candidate + original identification ---------------------------------
    head = run(["git", "-C", str(candidate), "rev-parse", "HEAD"])
    subject = run(["git", "-C", str(candidate), "log", "-1", "--format=%s"])
    orig_exe = Path(args.original_exe)
    original_info = {
        "path": str(orig_exe),
        "exists": orig_exe.is_file(),
        "size": orig_exe.stat().st_size if orig_exe.is_file() else None,
        "sha256": sha256_file(orig_exe) if orig_exe.is_file() else None,
    }

    # Codec import from candidate -----------------------------------------
    sys.path.insert(0, str(candidate))
    from tools.gameplay import bcs_save_codec as codec  # type: ignore

    vec_dir = candidate / "tests" / "gameplay" / "save_vectors"
    vectors = {
        p.name: p.read_bytes()
        for p in sorted(vec_dir.glob("*.sav"))
    }
    vectors.update({
        p.name: p.read_bytes()
        for p in sorted(vec_dir.glob("*.ini"))
    })

    # C++ harness ----------------------------------------------------------
    cpp_exe = Path(args.cpp_probe) if args.cpp_probe else work / "bin" / "probe_cpp.exe"
    cpp_build = None
    if not args.cpp_probe:
        cpp_build = compile_cpp_probe(candidate, build_dir, script_dir, cpp_exe)
    runtime_exe = Path(args.runtime_exe) if args.runtime_exe else build_dir / "bin" / "dg_runtime.exe"
    if not runtime_exe.is_file():
        raise SystemExit("dg_runtime.exe not found: %s" % runtime_exe)

    # Variants + probes ----------------------------------------------------
    meta, variants = build_variants(vectors)
    var_dir = work / "variants"
    for vid, data in variants.items():
        (var_dir / (vid + ".sav")).write_bytes(data)

    # Crafted system fixtures for runtime probes --------------------------
    # system_ja.sav: bcs_system_culture.sav with CultureName -> "ja"
    doc_ja = codec.parse_gvas(vectors["bcs_system_culture.sav"])
    for prop in doc_ja.properties:
        if prop.name.text == "CultureName":
            new_payload = codec.encode_fstring("ja")
            prop.payload = new_payload
            prop.size = len(new_payload)
    system_ja = codec.serialize_gvas(doc_ja)
    (var_dir / "crafted_system_ja.sav").write_bytes(system_ja)

    # system_sdv4.sav: SystemSaveGame with SaveDataVersion=4
    doc_sdv4 = codec.parse_gvas(vectors["bcs_system_culture.sav"])
    for prop in doc_sdv4.properties:
        if prop.name.text == "SaveDataVersion":
            prop.payload = struct.pack("<i", 4)
            prop.size = 4
    system_sdv4 = codec.serialize_gvas(doc_sdv4)
    (var_dir / "crafted_system_sdv4.sav").write_bytes(system_sdv4)

    # system_fv4.sav: bcs_system_culture.sav with FileVersion=4 (v3 layout)
    system_fv4 = patch_i32(vectors["bcs_system_culture.sav"], 4, 4)
    (var_dir / "crafted_system_fv4.sav").write_bytes(system_fv4)

    variant_results = []
    for m in meta:
        vid = m["id"]
        data = variants[vid]
        path = var_dir / (vid + ".sav")
        cpp = {}
        for mode in m["cpp_modes"]:
            cpp[mode] = cpp_json(cpp_exe, ["probe", mode, str(path)])
        py = {}
        for pname, policy in (
            ("strict", codec.DEFAULT_POLICY),
            ("tolerant", codec.ORIGINAL_TOLERANT_POLICY),
        ):
            py[pname] = python_probe(codec, data, policy)
        variant_results.append({**m, "cpp": cpp, "python": py})

    # Also probe the crafted System fixtures through both ports -----------
    crafted = []
    for vid, data in (
        ("crafted_system_ja", system_ja),
        ("crafted_system_sdv4", system_sdv4),
        ("crafted_system_fv4", system_fv4),
    ):
        path = var_dir / (vid + ".sav")
        crafted.append({
            "id": vid,
            "size": len(data),
            "sha256": sha256_bytes(data),
            "cpp": {
                "generic": cpp_json(cpp_exe, ["probe", "generic", str(path)]),
                "system": cpp_json(cpp_exe, ["probe", "system", str(path)]),
            },
            "python": {
                "strict": python_probe(codec, data, codec.DEFAULT_POLICY),
                "tolerant": python_probe(codec, data, codec.ORIGINAL_TOLERANT_POLICY),
            },
        })

    # Path probes ----------------------------------------------------------
    paths_probe = cpp_json(cpp_exe, ["paths", "C:/Users/x/AppData/Local"])

    # Runtime probes -------------------------------------------------------
    runtime_cases = {}

    def do_case(case: str, setup, build_args) -> dict:
        cdir = work / case
        cdir.mkdir(parents=True, exist_ok=True)
        setup(cdir)
        trace_path = work / (case + ".trace")
        res = runtime_run(runtime_exe, work, case, build_args(cdir), trace_path)
        res["files_after"] = tree_listing(cdir)
        return res

    # --- missing ---------------------------------------------------------
    missing_before = {}

    def setup_missing_case(cdir: Path):
        (cdir / "saves").mkdir(exist_ok=True)
        (cdir / "cfg").mkdir(exist_ok=True)
        missing_before["tree"] = tree_listing(cdir)

    def args_dirs(cdir: Path) -> list[str]:
        return ["--save-dir", str(cdir / "saves"), "--config-dir", str(cdir / "cfg")]

    r = do_case("rt_missing", setup_missing_case, args_dirs)
    r["before"] = missing_before["tree"]
    r["dirs"] = {"saves": str(work / "rt_missing" / "saves"),
                 "cfg": str(work / "rt_missing" / "cfg")}
    runtime_cases["rt_missing"] = r

    # --- legacy migration case (local-app-data) --------------------------
    legacy_state = {}

    def setup_legacy(cdir: Path):
        fake_local = cdir / "AppData" / "Local"
        legacy_dir = cdir / "AppData" / "LocalLow" / "AllianceArts" / "DrunkenGoddessReflux"
        active_dir = cdir / "AppData" / "LocalLow" / "AllianceArts" / "PUKEY_GODDESS_SHOT_TRICK"
        fake_local.mkdir(parents=True)
        legacy_dir.mkdir(parents=True)
        (legacy_dir / "SystemData.sav").write_bytes(system_ja)
        (legacy_dir / "GameData.sav").write_bytes(vectors["bcs_savegame_scalars.sav"])
        legacy_state["fake_local"] = str(fake_local)
        legacy_state["legacy_dir"] = str(legacy_dir)
        legacy_state["active_dir"] = str(active_dir)
        legacy_state["before"] = {
            "legacy": tree_listing(legacy_dir),
            "active": tree_listing(active_dir),
        }

    def args_legacy(cdir: Path) -> list[str]:
        return ["--local-app-data", str(cdir / "AppData" / "Local")]

    r = do_case("rt_legacy", setup_legacy, args_legacy)
    r["paths"] = {k: v for k, v in legacy_state.items() if k != "before"}
    r["before"] = legacy_state["before"]
    runtime_cases["rt_legacy"] = r

    # --- control: SystemData placed in active dir directly ----------------
    control_state = {}

    def setup_control(cdir: Path):
        fake_local = cdir / "AppData" / "Local"
        active_dir = cdir / "AppData" / "LocalLow" / "AllianceArts" / "PUKEY_GODDESS_SHOT_TRICK"
        fake_local.mkdir(parents=True)
        active_dir.mkdir(parents=True)
        (active_dir / "SystemData.sav").write_bytes(system_ja)
        control_state["fake_local"] = str(fake_local)
        control_state["active_dir"] = str(active_dir)
        control_state["before"] = {
            "active": tree_listing(active_dir),
            "system_sha256": sha256_bytes(system_ja),
        }

    r = do_case("rt_control_active", setup_control, args_legacy)
    r["paths"] = {k: v for k, v in control_state.items() if k != "before"}
    r["before"] = control_state["before"]
    runtime_cases["rt_control_active"] = r

    # --- corrupt SystemData (truncated valid header) ---------------------
    corrupt_state = {}

    def setup_corrupt(cdir: Path):
        (cdir / "saves").mkdir()
        (cdir / "cfg").mkdir()
        (cdir / "saves" / "SystemData.sav").write_bytes(vectors["bcs_system_default.sav"][:100])
        corrupt_state["before"] = tree_listing(cdir / "saves")

    r = do_case("rt_corrupt", setup_corrupt, args_dirs)
    r["before"] = corrupt_state["before"]
    runtime_cases["rt_corrupt"] = r

    # --- corrupt SystemData (bad magic) ----------------------------------
    corrupt2_state = {}

    def setup_corrupt2(cdir: Path):
        (cdir / "saves").mkdir()
        (cdir / "cfg").mkdir()
        (cdir / "saves" / "SystemData.sav").write_bytes(b"XXXX" + b"\x00" * 64)
        corrupt2_state["before"] = tree_listing(cdir / "saves")

    r = do_case("rt_corrupt_badmagic", setup_corrupt2, args_dirs)
    r["before"] = corrupt2_state["before"]
    runtime_cases["rt_corrupt_badmagic"] = r

    # --- newer SaveDataVersion=4 SystemData ------------------------------
    newer_state = {}

    def setup_newer(cdir: Path):
        (cdir / "saves").mkdir()
        (cdir / "cfg").mkdir()
        (cdir / "saves" / "SystemData.sav").write_bytes(system_sdv4)
        newer_state["before"] = tree_listing(cdir / "saves")

    r = do_case("rt_newer_system", setup_newer, args_dirs)
    r["before"] = newer_state["before"]
    runtime_cases["rt_newer_system"] = r

    # --- FileVersion=4 SystemData (original accepts; port C++ rejects) ----
    fv4_state = {}

    def setup_fv4(cdir: Path):
        (cdir / "saves").mkdir()
        (cdir / "cfg").mkdir()
        (cdir / "saves" / "SystemData.sav").write_bytes(system_fv4)
        fv4_state["before"] = tree_listing(cdir / "saves")

    r = do_case("rt_fv4_system", setup_fv4, args_dirs)
    r["before"] = fv4_state["before"]
    runtime_cases["rt_fv4_system"] = r

    # --- malformed INI ----------------------------------------------------
    ini_state = {}

    def setup_malformed_ini(cdir: Path):
        (cdir / "saves").mkdir()
        (cdir / "cfg").mkdir()
        malformed = vectors["p12_settings_malformed.ini"]
        (cdir / "cfg" / "GameUserSettings.ini").write_bytes(malformed)
        ini_state["before"] = tree_listing(cdir / "cfg")

    r = do_case("rt_malformed_ini", setup_malformed_ini, args_dirs)
    r["before"] = ini_state["before"]
    runtime_cases["rt_malformed_ini"] = r

    # Python INI parse on the malformed fixture ----------------------------
    ini_probe = {}
    try:
        codec.IniDocument.parse(vectors["p12_settings_malformed.ini"])
        ini_probe["malformed_parse"] = {"ok": True}
    except codec.CodecError as exc:
        ini_probe["malformed_parse"] = {"ok": False, "code": exc.code, "message": exc.message}
    except Exception as exc:  # noqa: BLE001 - recorded for evidence
        ini_probe["malformed_parse"] = {"ok": False, "error": repr(exc)}

    # Baseline unit test run (candidate) ------------------------------------
    unittest = run(
        [sys.executable, "-m", "unittest", "tests.gameplay.test_bcs_save_codec"],
        cwd=candidate, timeout=180,
    )

    evidence = {
        "probe": "par07 P07-D corrupt/missing/legacy save handling",
        "agent": "agent-23",
        "task": "par07",
        "candidate": {
            "path": str(candidate),
            "commit": head["stdout"].strip(),
            "subject": subject["stdout"].strip(),
        },
        "original_exe": original_info,
        "cpp_probe_build": None if cpp_build is None else {
            "exit": cpp_build["exit"],
            "cmd": cpp_build["cmd"],
        },
        "runtime_exe": str(runtime_exe),
        "vectors_dir": str(vec_dir),
        "variants": variant_results,
        "crafted_system": crafted,
        "paths": paths_probe,
        "runtime_cases": runtime_cases,
        "ini_probe": ini_probe,
        "python_unittest": {
            "exit": unittest["exit"],
            "tail": (unittest["stdout"] + unittest["stderr"]).strip().splitlines()[-4:],
        },
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")

    # Concise stdout digest ------------------------------------------------
    print("candidate commit:", evidence["candidate"]["commit"])
    print("original exe:", original_info["sha256"])
    print()
    print("%-32s %-28s %-28s %-28s" % ("variant", "cpp generic", "python strict", "python tolerant"))
    for v in variant_results:
        def fmt_generic(r):
            if r.get("ok"):
                return "OK(%s,fv=%s)" % (r.get("class", "?").split(".")[-1], r.get("file_version"))
            return "ERR:%s" % r.get("code")
        def fmt_py(p):
            g = p["generic"]
            return "OK" if g.get("ok") else "ERR:%s" % g.get("code")
        print("%-32s %-28s %-28s %-28s" % (
            v["id"], fmt_generic(v["cpp"]["generic"]),
            fmt_py(v["python"]["strict"]), fmt_py(v["python"]["tolerant"])))
    print()
    for case, r in runtime_cases.items():
        print("runtime %-22s exit=%s save=%s" % (
            case, r["exit"], json.dumps(r.get("summary_save", {}), sort_keys=True)))
        print("   boot:", " | ".join(r.get("boot_load_lines", []))[:220])
    print()
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
