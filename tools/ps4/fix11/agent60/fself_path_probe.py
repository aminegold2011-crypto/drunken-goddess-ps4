#!/usr/bin/env python3
"""fix11 helper agent-60 (H3): independent create-fself build-host-path probe.

Runs the pinned OpenOrbis create-fself (v0.5.4 toolchain at --toolchain) on the
canonical ELF (sha256 a1b86d9f...) three ways and records eboot/oelf hashes and
any host-path string embedded in the SELF metadata:

  A. -in=<foreign absolute host path>  (reproduces the published v2.1 eboot)
  B. -in=drunken_goddess.elf  (relative, cwd = ELF dir)  -> path-free eboot
  C. -in=<local absolute host path>  (proves any absolute path is embedded)

Exit 0 when A reproduces the published eboot 38ff5b9e... and B produces a
path-free eboot with no drive-letter host path.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

CANON_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
PUBLISHED_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
CLEAN_EBOOT_SHA = "438d8177371f31b20999a993441f80e4d8367d48a06a05ad7ca3b5f91a5c508b"
CLEAN_OELF_SHA = "a4e1caf39470541f4ad2afd1c8fc53fd78064fff7f26b0a27ed0d9890de69ad6"
HOST_RX = re.compile(rb"[A-Za-z]:(?:/|\\\\)[ -~]{2,160}")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def host_paths(p):
    b = open(p, "rb").read()
    out = []
    for m in HOST_RX.finditer(b):
        s = m.group(0).decode("latin-1")
        if s not in [x["text"] for x in out]:
            out.append({"offset": "0x%x" % m.start(), "text": s})
    return out


def run_fself(exe, env, cwd, in_arg, out_arg, eboot_arg, log):
    p = subprocess.run([exe, f"-in={in_arg}", f"-out={out_arg}", f"-eboot={eboot_arg}",
                        "--paid", "0x3800000000000011"],
                       cwd=cwd, env=env, capture_output=True, text=True)
    open(log, "w", encoding="utf-8").write(p.stdout + p.stderr)
    return p.returncode, (p.stdout + p.stderr).strip()[:400]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--toolchain", required=True,
                    help="OpenOrbis PS4Toolchain root containing bin/windows/create-fself.exe")
    ap.add_argument("--elf", required=True, help="canonical ELF (a1b86d9f...)")
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    tc = os.path.abspath(args.toolchain)
    exe = os.path.join(tc, "bin", "windows", "create-fself.exe")
    env = dict(os.environ)
    env["OO_PS4_TOOLCHAIN"] = tc
    wd = os.path.abspath(args.workdir)
    os.makedirs(wd, exist_ok=True)
    elf = os.path.abspath(args.elf)
    cannon_elf_sha = sha256_file(elf)
    res = {"schema": "dgps4.fix11.agent60.fself_probe.v1",
           "toolchain": tc, "create_fself_bytes": os.path.getsize(exe),
           "create_fself_sha256": sha256_file(exe),
           "elf_sha256": cannon_elf_sha, "elf_bytes": os.path.getsize(elf),
           "variants": {}}
    ok = cannon_elf_sha == CANON_ELF_SHA

    # A: foreign absolute host path (what the v2.1 build passed). create-fself
    # reads the file at that literal path, so place a copy of the canonical ELF
    # there when it is absent (probe fixture only, outside the repo).
    da = os.path.join(wd, "abs_foreign")
    os.makedirs(da, exist_ok=True)
    in_a = "C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf"
    foreign_fixture_created = False
    if not os.path.isfile(in_a):
        os.makedirs(os.path.dirname(in_a), exist_ok=True)
        shutil.copyfile(elf, in_a)
        foreign_fixture_created = True
    rc, msg = run_fself(exe, env, da, in_a, os.path.join(da, "drunk.oelf"),
                        os.path.join(da, "eboot.bin"), os.path.join(da, "log.txt"))
    eb = os.path.join(da, "eboot.bin")
    oe = os.path.join(da, "drunk.oelf")
    res["variants"]["A_foreign_abs"] = {
        "in": in_a, "foreign_fixture_created": foreign_fixture_created,
        "rc": rc, "msg": msg,
        "eboot_sha256": sha256_file(eb) if os.path.isfile(eb) else None,
        "eboot_bytes": os.path.getsize(eb) if os.path.isfile(eb) else None,
        "eboot_host_paths": host_paths(eb) if os.path.isfile(eb) else [],
        "oelf_sha256": sha256_file(oe) if os.path.isfile(oe) else None,
    }
    ok = ok and res["variants"]["A_foreign_abs"]["eboot_sha256"] == PUBLISHED_EBOOT_SHA

    # B: relative path in ELF dir
    db = os.path.join(wd, "rel")
    os.makedirs(db, exist_ok=True)
    shutil.copyfile(elf, os.path.join(db, "drunken_goddess.elf"))
    rc, msg = run_fself(exe, env, db, "drunken_goddess.elf", "drunken_goddess.oelf",
                        "drunken_goddess.eboot.bin", os.path.join(db, "log.txt"))
    eb = os.path.join(db, "drunken_goddess.eboot.bin")
    oe = os.path.join(db, "drunken_goddess.oelf")
    res["variants"]["B_relative"] = {
        "in": "drunken_goddess.elf", "cwd": db, "rc": rc, "msg": msg,
        "eboot_sha256": sha256_file(eb) if os.path.isfile(eb) else None,
        "eboot_bytes": os.path.getsize(eb) if os.path.isfile(eb) else None,
        "eboot_host_paths": host_paths(eb) if os.path.isfile(eb) else [],
        "oelf_sha256": sha256_file(oe) if os.path.isfile(oe) else None,
        "oelf_bytes": os.path.getsize(oe) if os.path.isfile(oe) else None,
    }
    b = res["variants"]["B_relative"]
    ok = ok and b["eboot_sha256"] == CLEAN_EBOOT_SHA and \
        b["oelf_sha256"] == CLEAN_OELF_SHA and not b["eboot_host_paths"]

    # C: absolute local host path (any absolute path is embedded)
    dc = os.path.join(wd, "abs_local")
    os.makedirs(dc, exist_ok=True)
    in_c = os.path.join(dc, "drunken_goddess.elf").replace("\\", "/")
    shutil.copyfile(elf, os.path.join(dc, "drunken_goddess.elf"))
    rc, msg = run_fself(exe, env, dc, in_c, "drunk.oelf", "eboot.bin",
                        os.path.join(dc, "log.txt"))
    eb = os.path.join(dc, "eboot.bin")
    oe = os.path.join(dc, "drunk.oelf")
    res["variants"]["C_local_abs"] = {
        "in": in_c, "rc": rc, "msg": msg,
        "eboot_sha256": sha256_file(eb) if os.path.isfile(eb) else None,
        "eboot_bytes": os.path.getsize(eb) if os.path.isfile(eb) else None,
        "eboot_host_paths": host_paths(eb) if os.path.isfile(eb) else [],
        "oelf_sha256": sha256_file(oe) if os.path.isfile(oe) else None,
    }
    c = res["variants"]["C_local_abs"]
    ok = ok and bool(c["eboot_host_paths"]) and c["eboot_sha256"] != CLEAN_EBOOT_SHA
    res["ok"] = ok
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=2, sort_keys=True)
    for k, v in res["variants"].items():
        print(k, "rc", v["rc"], "eboot", (v["eboot_sha256"] or "-")[:16],
              v["eboot_bytes"], "host_paths", len(v["eboot_host_paths"]),
              (v["eboot_host_paths"][0]["text"] if v["eboot_host_paths"] else ""))
    print("OVERALL", "PASS" if ok else "FAIL", "->", args.out)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
