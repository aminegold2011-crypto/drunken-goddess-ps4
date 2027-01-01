#!/usr/bin/env python3
"""Fail-closed verifier for the PS4 runtime ELF / eboot shader directory.

Why this exists
---------------
`src/render/CMakeLists.txt` compiles `DG_PS4_SHADER_DIR` into the runtime ELF
as `DG_PS4_DEFAULT_SHADER_DIR` (default `/app0/assets/shaders`). On MSYS2 /
Git Bash (Windows fleet build hosts) passing

    -DDG_PS4_SHADER_DIR=/app0/assets/shaders

is rewritten by MSYS argument conversion into

    -DDG_PS4_SHADER_DIR=C:/Program Files/Git/app0/assets/shaders

which is then baked into the ELF. On the console that directory does not
exist, so `Ps4GnmBackend::initialize()` fails to load `clear.frag.sb` during
`prepareTitle()` and the title never starts. The bad string is only one of
several possible host-path leaks; this tool rejects all of them.

Checks (fail-closed, exit 1 on any violation)
---------------------------------------------
For an ELF (magic \\x7fELF, ELF64 x86-64):
  * must contain the exact NUL-delimited on-console token
    `/app0/assets/shaders` (a mere substring of a mangled host path is not
    accepted);
  * must contain the three runtime stage shader names appended by the device:
    `/clear.frag.sb`, `/dg_2d.vert.sb`, `/dg_2d.frag.sb`;
  * must not contain `C:/Program Files/Git` anywhere, and no NUL-delimited
    string token may start with a drive-letter path (`X:/...` or `X:\\...`);
  * must not match the known-bad ELF sha256 denylist (be81fbd2..., d6942f9a...);
  * with `--expect-sha256 HEX[,HEX...]`, the sha256 must be one of the
    expected values (pin the canonical final ELF in CI/release gates).

For an eboot SELF (magic 4f 15 3d 1d):
  * must not contain `C:/Program Files/Git` anywhere;
  * must contain the exact NUL-delimited `/app0/assets/shaders` token;
  * no NUL-delimited string token may look like a mangled app0 path
    (`.../app0/...`) or reference `Program Files`/`/Git/`;
  * other drive-letter string tokens (e.g. the create-fself `-in` source path
    embedded by the OpenOrbis tool) are reported as warnings and only fail
    with `--strict-self-paths`;
  * `--expect-sha256` applies to the SELF bytes as well.

The tool is pure-Python (stdlib only) and never reads any input from the
network or executes target content.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ELF_MAGIC = b"\x7fELF"
SELF_MAGIC = b"\x4f\x15\x3d\x1d"

# SHA-256 of ELFs we have independently confirmed embed the MSYS-mangled
# host shader directory. Never accept these even if a caller asks for them.
KNOWN_BAD_ELF_SHA256 = {
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8":
        "be81fbd2 (a30/a13/a14 final_a50/p93_a13_final ELF; embeds "
        "C:/Program Files/Git/app0/assets/shaders)",
    "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35":
        "d6942f9a (interim 6c411665 ELF; embeds mangled shader dir)",
}

REQUIRED_ELF_TOKEN = b"/app0/assets/shaders"
REQUIRED_STAGE_SHADERS = (
    b"/clear.frag.sb",
    b"/dg_2d.vert.sb",
    b"/dg_2d.frag.sb",
)
FORBIDDEN_SUBSTRING = b"C:/Program Files/Git"
DRIVE_PATH_TOKEN_RE = re.compile(rb"^[A-Za-z]:[/\\]")
PRINTABLE_TOKEN_RE = re.compile(rb"^[\x20-\x7e]{4,}$")


class TokenScan:
    """NUL-delimited token scan of a binary blob."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.tokens: List[bytes] = data.split(b"\x00")

    def count_exact(self, token: bytes) -> int:
        return sum(1 for t in self.tokens if t == token)

    def find_exact(self, token: bytes) -> List[int]:
        needle = b"\x00" + token + b"\x00"
        out: List[int] = []
        start = 0
        while True:
            idx = self.data.find(needle, start)
            if idx < 0:
                break
            out.append(idx + 1)
            start = idx + 1
        return out

    def drive_path_tokens(self) -> List[Tuple[int, bytes]]:
        hits: List[Tuple[int, bytes]] = []
        offset = 0
        for tok in self.tokens:
            if (
                len(tok) >= 5
                and DRIVE_PATH_TOKEN_RE.match(tok)
                and PRINTABLE_TOKEN_RE.match(tok)
            ):
                hits.append((offset, tok))
            offset += len(tok) + 1
        return hits

    def count_substring(self, needle: bytes) -> int:
        return self.data.count(needle)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_expected(values: Optional[Iterable[str]]) -> List[str]:
    out: List[str] = []
    if not values:
        return out
    for value in values:
        for part in value.split(","):
            part = part.strip().lower()
            if part:
                out.append(part)
    return out


def basic_elf_header_ok(data: bytes) -> Tuple[bool, str]:
    if len(data) < 0x40:
        return False, "too short for ELF64 header"
    if data[0:4] != ELF_MAGIC:
        return False, "missing ELF magic"
    if data[4] != 2:
        return False, f"not ELF64 (EI_CLASS={data[4]})"
    if data[5] != 1:
        return False, f"not little-endian (EI_DATA={data[5]})"
    e_machine = int.from_bytes(data[18:20], "little")
    if e_machine != 62:
        return False, f"not x86-64 (e_machine={e_machine})"
    return True, "ELF64 x86-64"


def verify_elf(
    path: Path,
    data: bytes,
    expected_sha: List[str],
    strict_self_paths: bool,
) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "path": str(path),
        "kind": "elf",
        "bytes": len(data),
        "sha256": sha256_hex(data),
        "checks": [],
        "failures": [],
        "warnings": [],
    }

    def check(name: str, ok: bool, detail: str) -> None:
        result["checks"].append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            result["failures"].append(f"{name}: {detail}")

    header_ok, header_detail = basic_elf_header_ok(data)
    check("elf_header", header_ok, header_detail)

    bad_reason = KNOWN_BAD_ELF_SHA256.get(result["sha256"])
    check(
        "denylist",
        bad_reason is None,
        "not in known-bad denylist" if bad_reason is None else bad_reason,
    )

    if expected_sha:
        ok = result["sha256"] in expected_sha
        check(
            "expected_sha256",
            ok,
            f"{result['sha256']} in expected set {expected_sha}"
            if ok
            else f"{result['sha256']} not in expected set {expected_sha}",
        )

    scan = TokenScan(data)
    token_count = scan.count_exact(REQUIRED_ELF_TOKEN)
    offsets = scan.find_exact(REQUIRED_ELF_TOKEN)
    check(
        "shader_dir_token",
        token_count >= 1,
        f"exact NUL-delimited {REQUIRED_ELF_TOKEN!r} count={token_count} "
        f"offsets={[hex(o) for o in offsets]}",
    )

    missing_shaders = [
        s.decode("ascii") for s in REQUIRED_STAGE_SHADERS if scan.count_exact(s) < 1
    ]
    check(
        "stage_shader_tokens",
        not missing_shaders,
        "all present: "
        + ", ".join(s.decode("ascii") for s in REQUIRED_STAGE_SHADERS)
        if not missing_shaders
        else f"missing exact tokens: {missing_shaders}",
    )

    forbidden_count = scan.count_substring(FORBIDDEN_SUBSTRING)
    check(
        "no_msys_program_files",
        forbidden_count == 0,
        f"{FORBIDDEN_SUBSTRING!r} occurrences={forbidden_count}",
    )

    drive_hits = scan.drive_path_tokens()
    check(
        "no_host_drive_paths",
        len(drive_hits) == 0,
        "zero drive-letter string tokens"
        if not drive_hits
        else "host drive tokens: "
        + ", ".join(
            f"{tok[:80].decode('ascii', 'replace')!r}@{hex(off)}"
            for off, tok in drive_hits[:8]
        ),
    )

    env_count = scan.count_exact(b"DG_PS4_SHADER_DIR")
    check(
        "shader_dir_env_name",
        env_count >= 1,
        f"DG_PS4_SHADER_DIR token count={env_count}",
    )

    result["shader_dir_offsets"] = [hex(o) for o in offsets]
    result["passed"] = not result["failures"]
    return result


def verify_self(
    path: Path,
    data: bytes,
    expected_sha: List[str],
    strict_self_paths: bool,
) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "path": str(path),
        "kind": "self",
        "bytes": len(data),
        "sha256": sha256_hex(data),
        "checks": [],
        "failures": [],
        "warnings": [],
    }

    def check(name: str, ok: bool, detail: str) -> None:
        result["checks"].append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            result["failures"].append(f"{name}: {detail}")

    header_ok = data[0:4] == SELF_MAGIC
    check(
        "self_magic",
        header_ok,
        f"magic={data[0:4].hex()}"
        + ("" if header_ok else f" expected {SELF_MAGIC.hex()}"),
    )

    if expected_sha:
        ok = result["sha256"] in expected_sha
        check(
            "expected_sha256",
            ok,
            f"{result['sha256']} in expected set {expected_sha}"
            if ok
            else f"{result['sha256']} not in expected set {expected_sha}",
        )

    scan = TokenScan(data)
    forbidden_count = scan.count_substring(FORBIDDEN_SUBSTRING)
    check(
        "no_msys_program_files",
        forbidden_count == 0,
        f"{FORBIDDEN_SUBSTRING!r} occurrences={forbidden_count}",
    )

    token_count = scan.count_exact(REQUIRED_ELF_TOKEN)
    offsets = scan.find_exact(REQUIRED_ELF_TOKEN)
    check(
        "shader_dir_token",
        token_count >= 1,
        f"exact NUL-delimited {REQUIRED_ELF_TOKEN!r} count={token_count} "
        f"offsets={[hex(o) for o in offsets]}",
    )

    drive_hits = scan.drive_path_tokens()
    mangled: List[Tuple[int, bytes]] = []
    benign: List[Tuple[int, bytes]] = []
    for off, tok in drive_hits:
        lowered = tok.lower()
        if (
            b"/app0/" in lowered
            or b"program files" in lowered
            or b"/git/" in lowered
            or b"\\git\\" in lowered
            or b"msys" in lowered
        ):
            mangled.append((off, tok))
        else:
            benign.append((off, tok))

    check(
        "no_mangled_app0_paths",
        len(mangled) == 0,
        "zero host-mangled app0/Git tokens"
        if not mangled
        else "mangled tokens: "
        + ", ".join(
            f"{tok[:96].decode('ascii', 'replace')!r}@{hex(off)}"
            for off, tok in mangled[:8]
        ),
    )

    if benign:
        detail = "drive-letter tokens (e.g. create-fself -in): " + ", ".join(
            f"{tok[:96].decode('ascii', 'replace')!r}@{hex(off)}"
            for off, tok in benign[:8]
        )
        if strict_self_paths:
            check("no_host_drive_paths", False, detail)
        else:
            result["warnings"].append("host drive tokens present: " + detail)
            result["checks"].append(
                {
                    "name": "no_host_drive_paths",
                    "ok": True,
                    "detail": "warning only (use --strict-self-paths to fail): " + detail,
                }
            )
    else:
        check("no_host_drive_paths", True, "zero drive-letter string tokens")

    result["shader_dir_offsets"] = [hex(o) for o in offsets]
    result["drive_path_tokens"] = [
        {"offset": hex(o), "text": t.decode("ascii", "replace")[:160]}
        for o, t in drive_hits
    ]
    result["passed"] = not result["failures"]
    return result


def verify_file(
    path: Path,
    expected_sha: List[str],
    strict_self_paths: bool,
) -> Dict[str, Any]:
    data = path.read_bytes()
    if data.startswith(ELF_MAGIC):
        return verify_elf(path, data, expected_sha, strict_self_paths)
    if data.startswith(SELF_MAGIC):
        return verify_self(path, data, expected_sha, strict_self_paths)
    return {
        "path": str(path),
        "kind": "unknown",
        "bytes": len(data),
        "sha256": sha256_hex(data),
        "checks": [],
        "failures": [
            f"unrecognized magic {data[:4].hex()}: expected ELF ({ELF_MAGIC.hex()}) "
            f"or PS4 SELF ({SELF_MAGIC.hex()})"
        ],
        "warnings": [],
        "passed": False,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fail-closed check that a PS4 runtime ELF / eboot SELF embeds the "
            "on-console /app0/assets/shaders directory and no host path."
        )
    )
    parser.add_argument("targets", nargs="+", help="ELF or eboot SELF file(s)")
    parser.add_argument(
        "--expect-sha256",
        action="append",
        default=None,
        metavar="HEX[,HEX...]",
        help="require the sha256 to match one of these values (repeatable)",
    )
    parser.add_argument(
        "--strict-self-paths",
        action="store_true",
        help="treat any drive-letter string token in a SELF as a failure "
        "(including the create-fself -in build path)",
    )
    parser.add_argument(
        "--json",
        dest="json_out",
        default=None,
        metavar="FILE",
        help="also write the full JSON report to FILE",
    )
    args = parser.parse_args(argv)

    expected = parse_expected(args.expect_sha256)
    results = []
    all_ok = True
    for target in args.targets:
        path = Path(target)
        if not path.is_file():
            results.append(
                {
                    "path": str(path),
                    "passed": False,
                    "failures": ["file not found"],
                    "warnings": [],
                    "checks": [],
                }
            )
            all_ok = False
            continue
        res = verify_file(path, expected, args.strict_self_paths)
        results.append(res)
        all_ok = all_ok and bool(res.get("passed"))

    for res in results:
        status = "PASS" if res.get("passed") else "FAIL"
        print(
            f"[{status}] {res.get('kind', '?')} {res.get('path')} "
            f"bytes={res.get('bytes', '?')} sha256={res.get('sha256', '?')}"
        )
        for chk in res.get("checks", []):
            mark = "ok" if chk["ok"] else "FAIL"
            print(f"  - {chk['name']}: {mark}: {chk['detail']}")
        for warning in res.get("warnings", []):
            print(f"  ! warning: {warning}")
        for failure in res.get("failures", []):
            print(f"  x failure: {failure}")

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(
                {
                    "schema": "p93_agent47_elf_shader_dir_v1",
                    "passed": all_ok,
                    "expected_sha256": expected,
                    "results": results,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    print(f"RESULT: {'PASS' if all_ok else 'FAIL'} ({len(results)} file(s))")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
