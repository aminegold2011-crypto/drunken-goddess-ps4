#!/usr/bin/env python3
"""Prove which ELF is embedded in a PS4 fake-PKG fSELF eboot (p93, agent-14).

For the OpenOrbis v0.5.4 ``create-fself`` tool the fSELF output is a pure
function of the input ELF bytes plus the embedded ELF path string (and the
``--paid`` value).  Given the claimed input ELF, the toolchain path and the
exact source path used at build time, this script:

  1. validates the ELF container (magic, 64-bit LE, e_machine x86-64),
  2. runs ``create-fself`` twice into separate scratch directories,
  3. requires both runs to be byte-identical (determinism),
  4. requires the reproduced eboot/oelf SHA-256 to equal the supplied
     ``--eboot`` (e.g. extracted from the published PKG) and ``--oelf``,
  5. requires the embedded path string and soname to appear in the eboot.

A PASS is a cryptographic provenance link: the supplied eboot is byte-for-byte
the output of ``create-fself`` on the supplied ELF at the supplied path.
Exit codes: 0 PASS, 2 FAIL/usage error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.embedded-elf-provenance/1"


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_elf(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    info: dict[str, Any] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    info["magic"] = data[:4].hex() if len(data) >= 4 else ""
    ok = len(data) >= 64 and data[:4] == b"\x7fELF"
    if ok:
        ei_class, ei_data = data[4], data[5]
        e_type, e_machine = struct.unpack_from("<HH", data, 0x10)
        info.update({"ei_class": ei_class, "ei_data": ei_data, "e_type": e_type, "e_machine": e_machine})
        ok = ei_class == 2 and ei_data == 1 and e_machine == 62
    info["ok"] = ok
    return info


def run_create_fself(create_fself: Path, toolchain_root: Path, elf_path: str, out_dir: Path, paid: str) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    oelf = out_dir / "out.oelf"
    eboot = out_dir / "eboot.bin"
    env = dict(os.environ)
    env["OO_PS4_TOOLCHAIN"] = str(toolchain_root)
    cmd = [
        str(create_fself),
        f"-in={elf_path}",
        f"-out={oelf}",
        f"-eboot={eboot}",
        "--paid",
        paid,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=300)
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout[-2000:],
        "stderr": proc.stderr[-2000:],
        "eboot": eboot,
        "oelf": oelf,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--elf", required=True, help="claimed input ELF")
    ap.add_argument("--eboot", required=True, help="eboot.bin to prove (e.g. extracted from PKG)")
    ap.add_argument("--oelf", help="optional expected oelf (from release build dir)")
    ap.add_argument("--create-fself", required=True, help="path to OpenOrbis create-fself executable")
    ap.add_argument("--toolchain-root", required=True, help="OpenOrbis toolchain root (OO_PS4_TOOLCHAIN)")
    ap.add_argument("--create-path", required=True, help="exact -in path string used at build time")
    ap.add_argument("--paid", default="0x3800000000000011")
    ap.add_argument("--work-dir", help="scratch directory (default: temp dir next to --out-json or cwd)")
    ap.add_argument("--out-json", help="write full evidence JSON here")
    args = ap.parse_args()

    elf = Path(args.elf).resolve()
    eboot = Path(args.eboot).resolve()
    create_fself = Path(args.create_fself).resolve()
    toolchain_root = Path(args.toolchain_root).resolve()
    oelf_expected = Path(args.oelf).resolve() if args.oelf else None
    work = Path(args.work_dir).resolve() if args.work_dir else (eboot.parent / "agent14_embedded_elf_work")
    if work.exists():
        for child in work.iterdir():
            if child.is_dir():
                for f in child.iterdir():
                    f.unlink()
                child.rmdir()
    work.mkdir(parents=True, exist_ok=True)

    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    ev: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "elf": None,
        "eboot": None,
        "oelf": None,
        "create_path": args.create_path,
        "paid": args.paid,
        "runs": [],
    }

    # Keep the raw string: create-fself embeds the exact -in argument text into
    # the fSELF, so Path() normalization (C:/ -> C:\) would change the hash.
    create_path = str(args.create_path)
    build_path = Path(create_path)
    if not elf.is_file() or not eboot.is_file() or not create_fself.is_file() or not toolchain_root.is_dir() or not build_path.is_file():
        add("inputs.exist", False,
            f"elf={elf.is_file()} eboot={eboot.is_file()} create_fself={create_fself.is_file()} "
            f"toolchain={toolchain_root.is_dir()} create_path_file={build_path.is_file()}")
    else:
        add("inputs.exist", True, "all inputs present")
        elf_info = parse_elf(elf)
        ev["elf"] = {"path": str(elf), **elf_info}
        add("elf.container", elf_info["ok"],
            f"magic={elf_info['magic']} bytes={elf_info['bytes']} e_machine={elf_info.get('e_machine')} sha256={elf_info['sha256']}")
        build_info = parse_elf(build_path)
        add("elf.build_path_identity", build_info["sha256"] == elf_info["sha256"],
            f"{build_path} sha256={build_info['sha256']} vs --elf sha256={elf_info['sha256']}")

        eboot_bytes = eboot.stat().st_size
        eboot_sha = sha256_file(eboot)
        ev["eboot"] = {"path": str(eboot), "bytes": eboot_bytes, "sha256": eboot_sha}

        first = None
        for idx in (1, 2):
            run = run_create_fself(create_fself, toolchain_root, create_path, work / f"run{idx}", args.paid)
            entry: dict[str, Any] = {"run": idx, "returncode": run["returncode"]}
            if run["returncode"] == 0 and run["eboot"].is_file() and run["oelf"].is_file():
                entry["eboot_bytes"] = run["eboot"].stat().st_size
                entry["eboot_sha256"] = sha256_file(run["eboot"])
                entry["oelf_bytes"] = run["oelf"].stat().st_size
                entry["oelf_sha256"] = sha256_file(run["oelf"])
            else:
                entry["stderr"] = run["stderr"]
            ev["runs"].append(entry)
            add(f"create_fself.run{idx}", run["returncode"] == 0 and run["eboot"].is_file(),
                f"rc={run['returncode']} stderr={run['stderr'].strip()[:200]}")
            if idx == 1:
                first = entry

        if len(ev["runs"]) == 2 and "eboot_sha256" in ev["runs"][0] and "eboot_sha256" in ev["runs"][1]:
            r1, r2 = ev["runs"]
            add("create_fself.deterministic",
                r1["eboot_sha256"] == r2["eboot_sha256"] and r1["oelf_sha256"] == r2["oelf_sha256"],
                f"eboot {r1['eboot_sha256'][:12]} vs {r2['eboot_sha256'][:12]}; oelf {r1['oelf_sha256'][:12]} vs {r2['oelf_sha256'][:12]}")
            add("eboot.match", r1["eboot_sha256"] == eboot_sha and r1["eboot_bytes"] == eboot_bytes,
                f"reproduced {r1['eboot_sha256']} ({r1['eboot_bytes']} B) vs supplied {eboot_sha} ({eboot_bytes} B)")
            ev["oelf"] = {"bytes": r1["oelf_bytes"], "sha256": r1["oelf_sha256"]}
            if oelf_expected is not None and oelf_expected.is_file():
                want = sha256_file(oelf_expected)
                add("oelf.match", want == r1["oelf_sha256"], f"expected {want} vs reproduced {r1['oelf_sha256']}")
                ev["oelf"]["expected_path"] = str(oelf_expected)
                ev["oelf"]["expected_sha256"] = want
            data = eboot.read_bytes()
            path_b = args.create_path.encode("utf-8")
            add("eboot.embedded_path", path_b in data, f"contains {args.create_path!r}: {path_b in data}")
            stem_b = Path(args.create_path).stem.encode("utf-8")
            add("eboot.soname", stem_b in data, f"contains soname {Path(args.create_path).stem!r}: {stem_b in data}")

    failed = [c for c in checks if not c["ok"]]
    ev["checks"] = checks
    ev["summary"] = {"total": len(checks), "passed": len(checks) - len(failed), "failed": len(failed)}
    ev["provenance"] = bool(not failed and ev.get("eboot") and any(c["name"] == "eboot.match" for c in checks))
    ev["verdict"] = "PASS" if ev["provenance"] else "FAIL"
    if args.out_json:
        out = Path(args.out_json).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(ev, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"[a14-elf-provenance] checks={len(checks)} passed={len(checks) - len(failed)} failed={len(failed)}")
    for c in failed:
        print(f"  FAIL {c['name']}: {c['detail']}")
    if ev["provenance"]:
        print(f"[a14-elf-provenance] PASS elf={ev['elf']['sha256']} eboot={ev['eboot']['sha256']} path={args.create_path}")
    else:
        print("[a14-elf-provenance] FAIL: embedded ELF provenance NOT established")
    return 0 if ev["provenance"] else 2


if __name__ == "__main__":
    sys.exit(main())
