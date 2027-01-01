#!/usr/bin/env python3
"""p93 helper agent-29: fail-closed PS4 ELF shader-dir + video-decoder audit.

Two independent P0/gap checks on a PS4 ``drunken_goddess`` ELF (or a SELF):

1. Shader default hygiene (P0, root cause of the shipped crash):
   * FAIL if any Windows host path token is present (``C:/``,
     ``C:/Program Files/Git``, ``Program Files``, ``Users/``, ``/c/``,
     ``dgps4-a``, ``AppData``).
   * FAIL unless there is exactly one NUL-wrapped ``/app0/assets/shaders``
     token.  A plain substring search is NOT sufficient: the broken ELF
     contains ``C:/Program Files/Git/app0/assets/shaders`` which still
     contains ``/app0/assets/shaders`` as a substring.

2. Optional video-decoder presence check (``--require-decoder``):
   * PASS only when the OpenH264 software decode hook symbols/strings are
     compiled in (``WelsCreateDecoder`` + ``ps4-openh264-software-decode``).
     Without them ``createPs4VideoDecodeHook()`` returns nullptr and no
     prepared movie can be decoded on PS4.

Exit code 0 = PASS, 1 = FAIL, 2 = usage error.  Output is JSON with ``--json``.
Stdlib only; bytes are streamed in one read (ELFs are ~8-9 MB).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HOST_TOKENS = (
    b"C:/Program Files/Git",
    b"C:/",
    b"Program Files",
    b"Users/",
    b"/c/",
    b"dgps4-a",
    b"AppData",
)
CLEAN_DIR = b"/app0/assets/shaders"
CLEAN_TOKEN = b"\x00" + CLEAN_DIR + b"\x00"
DECODER_MARKERS = (
    b"WelsCreateDecoder",
    b"ps4-openh264-software-decode",
    b"OpenH264 v2.6.0 software decode hook",
)


def _offsets(data: bytes, needle: bytes, limit: int = 8) -> list[int]:
    out: list[int] = []
    start = 0
    while len(out) < limit:
        pos = data.find(needle, start)
        if pos < 0:
            break
        out.append(pos)
        start = pos + 1
    return out


def audit_bytes(data: bytes, require_decoder: bool = False) -> dict:
    host_counts = {t.decode(): data.count(t) for t in HOST_TOKENS}
    clean_token_count = data.count(CLEAN_TOKEN)
    clean_substr_count = data.count(CLEAN_DIR)
    clean_token_offsets = _offsets(data, CLEAN_TOKEN)
    host_token_offsets = {
        t.decode(): [hex(o) for o in _offsets(data, t)]
        for t in HOST_TOKENS
        if data.count(t)
    }
    # A standalone clean default is exactly one NUL-wrapped token; any extra
    # raw substring occurrence outside that token is suspicious.
    standalone_ok = (
        clean_token_count == 1 and clean_substr_count == 1
    )
    host_leak = any(v > 0 for v in host_counts.values())
    decoder_markers = {m.decode(): data.count(m) for m in DECODER_MARKERS}
    decoder_present = all(decoder_markers[m.decode()] > 0 for m in DECODER_MARKERS)

    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    add(
        "no_host_path_tokens",
        not host_leak,
        "zero forbidden Windows host tokens"
        if not host_leak
        else "host tokens present: "
        + ", ".join(f"{k}={v}" for k, v in host_counts.items() if v),
    )
    add(
        "clean_shader_default_token",
        standalone_ok,
        f"NUL-wrapped /app0/assets/shaders count={clean_token_count}, "
        f"raw substring count={clean_substr_count}, offsets="
        f"{[hex(o) for o in clean_token_offsets]}",
    )
    if require_decoder:
        add(
            "openh264_decoder_compiled_in",
            decoder_present,
            ", ".join(f"{k}={v}" for k, v in decoder_markers.items()),
        )
    passed = all(c["ok"] for c in checks)
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "passed": passed,
        "host_token_counts": host_counts,
        "host_token_offsets_head": host_token_offsets,
        "clean_token_count": clean_token_count,
        "clean_substring_count": clean_substr_count,
        "clean_token_offsets": [hex(o) for o in clean_token_offsets],
        "decoder_markers": decoder_markers,
        "decoder_present": decoder_present,
        "require_decoder": require_decoder,
        "checks": checks,
    }


def audit_file(path: Path, require_decoder: bool = False) -> dict:
    data = path.read_bytes()
    result = audit_bytes(data, require_decoder=require_decoder)
    result["path"] = str(path)
    return result


def _self_test() -> int:
    good = b"\x00" + b"xx" + b"\x00/app0/assets/shaders\x00" + b"WelsCreateDecoder" + b"ps4-openh264-software-decode" + b"OpenH264 v2.6.0 software decode hook"
    bad = b"\x00C:/Program Files/Git/app0/assets/shaders\x00WelsCreateDecoder"
    no_dec = b"\x00/app0/assets/shaders\x00"
    cases = [
        ("good_with_decoder", good, True, True),
        ("good_without_decoder_ok_when_not_required", no_dec, False, True),
        ("good_without_decoder_fails_when_required", no_dec, True, False),
        ("mangled_host_path_fails", bad, False, False),
    ]
    ok = True
    for name, blob, req, expect in cases:
        res = audit_bytes(blob, require_decoder=req)
        good_case = res["passed"] == expect
        ok = ok and good_case
        print(f"selftest {name}: passed={res['passed']} expected={expect} {'OK' if good_case else 'FAIL'}")
    # Empty file must fail closed.
    empty = audit_bytes(b"", require_decoder=False)
    good_case = empty["passed"] is False
    ok = ok and good_case
    print(f"selftest empty_fails_closed: passed={empty['passed']} {'OK' if good_case else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("elf", nargs="*", help="ELF/SELF files to audit")
    ap.add_argument("--require-decoder", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return _self_test()
    if not args.elf:
        ap.error("no ELF paths given (or use --self-test)")
    results = [audit_file(Path(p), require_decoder=args.require_decoder) for p in args.elf]
    payload = {"tool": "audit_elf_shader_video_agent29", "results": results}
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        for r in results:
            verdict = "PASS" if r["passed"] else "FAIL"
            print(f"{verdict} {r['path']} bytes={r['bytes']} sha256={r['sha256']} "
                  f"clean_token={r['clean_token_count']} decoder_present={r['decoder_present']}")
            for c in r["checks"]:
                print(f"  [{'ok' if c['ok'] else 'FAIL'}] {c['name']}: {c['detail']}")
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
