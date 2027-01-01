#!/usr/bin/env python3
"""p95 helper (agent-33): byte-level shader-path hygiene audit for PS4 ELFs.

The p93 interim/final crash investigation found that PS4 ELFs built through
MSYS/Git-Bash can bake the host-mangled default shader directory
`C:/Program Files/Git/app0/assets/shaders` into `.rodata` (CMake cache entry
`DG_PS4_SHADER_DIR` mangled by path conversion).  On console, the runtime then
loads `C:/Program Files/Git/app0/assets/shaders/clear.frag.sb`, GNM init fails
and the app exits before the engine starts.

A plain substring search for `/app0/assets/shaders` is NOT sufficient: the
mangled string still contains that substring as its tail.  A clean ELF has:

  * ELF magic ``\\x7fELF``
  * at least one NUL-bounded ``\\x00/app0/assets/shaders\\x00`` token
  * zero occurrences of host path markers (``C:/``, ``C:\\``, `Program Files`,
    ``\\Users\\``, ``/Users/``, ``Program Files/Git``)

Usage:
  python tools/ps4/p95/agent33/audit_elf_shader_path.py <elf> [<elf> ...]
      [--json-out <out.json>] [--expect-sha256 <hex>]

If ``--expect-sha256`` is supplied it must match every audited ELF (single
artifact audits).  Exit codes: 0 all files pass, 1 any file fails, 2 usage/IO.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.p95.elf-shader-path-audit.v1"
ELF_MAGIC = b"\x7fELF"
CLEAN_TOKEN = b"\x00/app0/assets/shaders\x00"
APP0_SUBSTRING = b"/app0/assets/shaders"
BANNED_TOKENS = {
    "c_forward_slash": b"C:/",
    "c_backslash": b"C:\\",
    "program_files": b"Program Files",
    "program_files_git": b"Program Files/Git",
    "users_backslash": b"\\Users\\",
    "users_forward_slash": b"/Users/",
}
REQUIRED_CLEAN_TOKENS = 1


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def audit_bytes(data: bytes) -> dict:
    """Audit raw ELF bytes and return counts/verdict (no filesystem access)."""
    banned = {name: data.count(tok) for name, tok in BANNED_TOKENS.items()}
    first_offsets = {name: data.find(tok) for name, tok in BANNED_TOKENS.items()}
    clean = data.count(CLEAN_TOKEN)
    substring = data.count(APP0_SUBSTRING)
    magic = data[:4] == ELF_MAGIC
    banned_total = sum(banned.values())
    token_ok = clean >= REQUIRED_CLEAN_TOKENS
    checks = [
        {"id": "elf_magic", "ok": magic, "detail": data[:4].hex()},
        {"id": "zero_host_path_tokens", "ok": banned_total == 0,
         "detail": json.dumps(banned, sort_keys=True)},
        {"id": "clean_nul_bounded_app0_shader_dir",
         "ok": token_ok,
         "detail": f"count={clean} substring={substring} (require NUL-bounded "
                   f"\\x00/app0/assets/shaders\\x00)"},
    ]
    return {
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "size": len(data),
        "elf_magic": magic,
        "banned_token_counts": banned,
        "banned_token_first_offsets": first_offsets,
        "banned_token_total": banned_total,
        "clean_app0_shader_dir_count": clean,
        "clean_app0_shader_dir_first_offset": data.find(CLEAN_TOKEN),
        "app0_substring_count": substring,
        "app0_substring_first_offset": data.find(APP0_SUBSTRING),
        "checks": checks,
        "ok": all(c["ok"] for c in checks),
    }


def audit_file(path: Path) -> dict:
    data = path.read_bytes()
    res = audit_bytes(data)
    res["path"] = str(path)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("elf", nargs="+")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--expect-sha256", default="")
    args = ap.parse_args(argv)

    files = []
    all_ok = True
    expect = args.expect_sha256.lower().strip()
    for raw in args.elf:
        path = Path(raw)
        if not path.is_file():
            print(f"ERROR: ELF not found: {path}", file=sys.stderr)
            return 2
        try:
            res = audit_file(path)
        except OSError as exc:
            print(f"ERROR: cannot read {path}: {exc}", file=sys.stderr)
            return 2
        if expect:
            res["expected_sha256"] = expect
            res["matches_expected_sha256"] = (res["sha256"] == expect)
            if not res["matches_expected_sha256"]:
                res["ok"] = False
        files.append(res)
        all_ok = all_ok and res["ok"]

    report = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "tool": "tools/ps4/p95/agent33/audit_elf_shader_path.py",
        "required_clean_token": CLEAN_TOKEN.decode("ascii").replace("\x00", "\\x00"),
        "banned_tokens": {k: v.decode("ascii") for k, v in BANNED_TOKENS.items()},
        "files": files,
        "ok": all_ok,
    }
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8", newline="\n")

    for res in files:
        verdict = "PASS" if res["ok"] else "FAIL"
        print(f"[{verdict}] {res['path']} bytes={res['bytes']} sha256={res['sha256']}")
        print(f"       clean_nul_app0={res['clean_app0_shader_dir_count']} "
              f"app0_substring={res['app0_substring_count']} "
              f"host_token_total={res['banned_token_total']} "
              f"host_tokens={json.dumps(res['banned_token_counts'], sort_keys=True)}")
        for c in res["checks"]:
            if not c["ok"]:
                print(f"       FAIL {c['id']}: {c['detail']}")
        if res.get("expected_sha256") and not res.get("matches_expected_sha256"):
            print(f"       FAIL expected_sha256: got {res['sha256']} expected {expect}")
    print(f"elf shader-path audit: {'PASS' if all_ok else 'FAIL'} "
          f"files={len(files)} ok={sum(1 for f in files if f['ok'])}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
