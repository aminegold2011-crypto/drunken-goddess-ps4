#!/usr/bin/env python3
"""Fail-closed byte audit of the PS4 GNM shader-dir default in an ELF or fSELF.

Agent-9, p93 P93-12 (host integration + save-load/trace debug + independent review).

Why this check exists
---------------------
The interim TEST package (6c411665...) and the first wave of "final" rebuilds
(be81fbd2..., d6942f9a...) were built through Git Bash without
MSYS_NO_PATHCONV=1.  The CMake define

    -DDG_PS4_SHADER_DIR=/app0/assets/shaders

was path-mangled by MSYS into

    C:/Program Files/Git/app0/assets/shaders

and baked into the ELF as the compile-time default returned by
dg::render::default_ps4_shader_dir() when DG_PS4_SHADER_DIR is unset.
Ps4GnmBackend::initialize() stores that string in device_config.shader_dir and
ps4_gnm_device_ps4.cpp load_stage() then opens
"<shader_dir>/clear.frag.sb" -> fails on console -> prepareTitle fails ->
RuntimeFacade::start fails -> main() returns 1 (app error/crash before title).

Note that the mangled string *contains* the substring "/app0/assets/shaders"
(preceded by 't', not NUL), so a naive substring search gives a false pass.
This tool requires the clean token to be NUL-delimited and forbids any host
path token.

Usage:
  python audit_elf_shader_tokens.py ELF [ELF ...] [--json-out FILE]
       [--expect-sha256 HEX] [--expect-bytes N] [--allow-self-meta]
  python audit_elf_shader_tokens.py --selftest

Exit code 0 only if every input is verdict PASS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

CLEAN_TOKEN = b"\x00/app0/assets/shaders\x00"
CLEAN_TEXT = b"/app0/assets/shaders"
HOST_MANGLED = b"C:/Program Files/Git/app0/assets/shaders"
# Host-path fragments that must never appear in a shippable PS4 ELF.
# For fSELF (eboot.bin) the create-fself `-in=` build path metadata is expected
# and benign; pass --allow-self-meta to permit exactly that one C:/ string.
FORBIDDEN_ELF = [
    b"C:/", b"C:\\", b"D:/", b"D:\\", b"/c/", b"/cygdrive/",
    b"Program Files", b"/Git/", b"\\Users\\", b"/Users/",
    b"AppData", b"OneDrive", b"dgps4-a", b"dgps4-cache",
]


def find_all(data: bytes, needle: bytes) -> list[int]:
    out = []
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            return out
        out.append(i)
        start = i + 1


def audit_bytes(data: bytes, *, allow_self_meta: bool = False) -> dict:
    """Pure byte audit; unit-testable without files."""
    clean_offsets = find_all(data, CLEAN_TOKEN)
    clean_substr_offsets = find_all(data, CLEAN_TEXT)

    # For fSELF only: the single C:/ string created by create-fself is the
    # `-in=<host path>` metadata (path-dependent, benign). Detect it as a
    # printable C:/... .elf string, then mask that exact span before scanning
    # for forbidden host-path tokens so the allowed metadata cannot itself
    # trip the generic scan. Any other C:/ string is a failure.
    self_in_paths = []
    masked = data
    if allow_self_meta:
        buf = bytearray(data)
        for off in find_all(data, b"C:/"):
            end = data.find(b"\x00", off)
            if end < 0:
                continue
            s = data[off:end]
            if s.endswith(b".elf") and 8 <= len(s) <= 260 and all(32 <= c < 127 for c in s):
                self_in_paths.append({"offset": off, "path": s.decode("latin1")})
                buf[off:end + 1] = b"\x00" * (end + 1 - off)
        masked = bytes(buf)

    counts = {}
    for tok in FORBIDDEN_ELF:
        counts[tok.decode("latin1")] = masked.count(tok)
    host_mangled_offsets = find_all(masked, HOST_MANGLED)

    failures = []
    if data[:4] != b"\x7fELF" and data[:4] != b"O\x15=\x1d":
        failures.append("not an ELF or fSELF (magic=%s)" % data[:4].hex())
    if host_mangled_offsets:
        failures.append("host-mangled shader dir present (%d)" % len(host_mangled_offsets))
    if allow_self_meta and len(self_in_paths) > 1:
        failures.append("more than one create-fself -in metadata path (%d)" % len(self_in_paths))
    bad = {k: v for k, v in counts.items() if v}
    if bad:
        failures.append("forbidden host-path tokens: %s" % json.dumps(bad, sort_keys=True))
    if len(clean_offsets) != 1:
        failures.append(
            "expected exactly 1 NUL-delimited /app0/assets/shaders token, found %d"
            % len(clean_offsets)
        )
    if len(clean_substr_offsets) < 1:
        failures.append("clean shader dir substring absent")

    # Which occurrences of the substring are standalone (NUL before and after)?
    standalone = [
        o for o in clean_substr_offsets
        if o > 0 and data[o - 1] == 0 and data[o + len(CLEAN_TEXT):o + len(CLEAN_TEXT) + 1] == b"\x00"
    ]

    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "magic_hex": data[:4].hex(),
        "count_clean_nul_wrapped": len(clean_offsets),
        "offset_clean_nul_wrapped": clean_offsets,
        "count_clean_substring": len(clean_substr_offsets),
        "offset_clean_substring": clean_substr_offsets,
        "count_clean_standalone_nul_bounded": len(standalone),
        "count_host_mangled_shader_dir": len(host_mangled_offsets),
        "offset_host_mangled": host_mangled_offsets,
        "forbidden_token_counts": counts,
        "self_create_fself_in_paths": self_in_paths,
        "failures": failures,
        "verdict": "PASS" if not failures else "FAIL",
    }


def audit_file(path: Path, *, expect_sha256: str | None = None,
               expect_bytes: int | None = None, allow_self_meta: bool = False) -> dict:
    data = path.read_bytes()
    res = audit_bytes(data, allow_self_meta=allow_self_meta)
    res["path"] = str(path)
    if expect_sha256 and res["sha256"] != expect_sha256.lower():
        res["failures"].append("sha256 %s != expected %s" % (res["sha256"], expect_sha256.lower()))
    if expect_bytes is not None and len(data) != expect_bytes:
        res["failures"].append("bytes %d != expected %d" % (len(data), expect_bytes))
    res["verdict"] = "PASS" if not res["failures"] else "FAIL"
    return res


def selftest() -> int:
    """Negative/positive controls on synthetic byte blobs."""
    cases = []
    # 1. clean ELF-like blob with NUL-delimited clean token -> PASS
    good = b"\x7fELF" + b"\x00" * 16 + b"BC7\x00/app0/assets/shaders\x00rest" + b"\x00" * 8
    r = audit_bytes(good)
    cases.append(("good_clean", r["verdict"] == "PASS", r))
    # 2. host-mangled bad blob (also contains substring) -> FAIL
    bad = b"\x7fELF" + b"\x00" * 16 + b"C:/Program Files/Git/app0/assets/shaders\x00rest"
    r = audit_bytes(bad)
    cases.append(("bad_host_mangled", r["verdict"] == "FAIL" and r["count_clean_nul_wrapped"] == 0, r))
    # 3. substring present but not NUL-delimited -> FAIL
    sub = b"\x7fELF" + b"x/app0/assets/shaders\x00"
    r = audit_bytes(sub)
    cases.append(("substring_only", r["verdict"] == "FAIL", r))
    # 4. clean token + unrelated host path -> FAIL
    leak = b"\x7fELF\x00/app0/assets/shaders\x00D:/build/foo.json\x00"
    r = audit_bytes(leak)
    cases.append(("clean_plus_host_leak", r["verdict"] == "FAIL", r))
    # 5. fSELF with one create-fself -in path + clean token -> PASS with allow_self_meta
    selfb = (b"O\x15=\x1d\x00\x00" + b"\x00/app0/assets/shaders\x00" +
             b"C:/dgps4-a30/work/out/drunken_goddess.elf\x00tail")
    r = audit_bytes(selfb, allow_self_meta=True)
    cases.append(("self_meta_allowed", r["verdict"] == "PASS" and len(r["self_create_fself_in_paths"]) == 1, r))
    # 6. same fSELF without allow_self_meta -> FAIL
    r = audit_bytes(selfb)
    cases.append(("self_meta_strict_fail", r["verdict"] == "FAIL", r))
    # 7. fSELF with extra C:/ host path beyond -in .elf -> FAIL
    selfbad = selfb + b"C:/Program Files/Git/app0/assets/shaders\x00"
    r = audit_bytes(selfbad, allow_self_meta=True)
    cases.append(("self_meta_plus_bad", r["verdict"] == "FAIL", r))

    ok = True
    for name, passed, r in cases:
        print("%-26s %s  failures=%s" % (name, "PASS" if passed else "FAIL", r["failures"]))
        ok = ok and passed
    print("selftest:", "PASS" if ok else "FAIL", "(%d cases)" % len(cases))
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("elfs", nargs="*", help="ELF / fSELF files to audit")
    ap.add_argument("--json-out", help="write full JSON results here")
    ap.add_argument("--expect-sha256", help="(single input) expected sha256")
    ap.add_argument("--expect-bytes", type=int, help="(single input) expected size")
    ap.add_argument("--allow-self-meta", action="store_true",
                    help="fSELF mode: permit one benign create-fself C:/...x.elf -in metadata string")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.elfs:
        ap.print_usage()
        return 2
    if (args.expect_sha256 or args.expect_bytes is not None) and len(args.elfs) != 1:
        print("--expect-* requires exactly one input", file=sys.stderr)
        return 2
    results = []
    for e in args.elfs:
        r = audit_file(Path(e), expect_sha256=args.expect_sha256,
                       expect_bytes=args.expect_bytes, allow_self_meta=args.allow_self_meta)
        results.append(r)
    payload = {"tool": "audit_elf_shader_tokens.py", "results": results,
               "verdict": "PASS" if all(r["verdict"] == "PASS" for r in results) else "FAIL"}
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0 if payload["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
