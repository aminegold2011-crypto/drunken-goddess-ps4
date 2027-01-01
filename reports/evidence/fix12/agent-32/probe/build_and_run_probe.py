#!/usr/bin/env python3
"""Compile and run the agent-32 BustBoth/BustBartender probe against an
existing CMake/Ninja build dir using the exact compile/link commands captured
from ninja (no test-tree modification)."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--probe-src", default=str(HERE / "a32_bustboth_overkill_probe.cpp"))
    ap.add_argument("--probe-obj", default=str(HERE / "a32_bustboth_overkill_probe.obj"))
    ap.add_argument("--probe-exe", default=str(HERE / "a32_bustboth_overkill_probe.exe"))
    args = ap.parse_args()

    bd = Path(args.build_dir)
    compile_cmd = (HERE / "compile_cmd_results.txt").read_text(encoding="utf-8").strip()
    link_cmd = (HERE / "link_cmd_session_tests.txt").read_text(encoding="utf-8").strip()

    # Normalize compile command: drop cmd /C wrapper artifacts, replace source
    # and object paths.
    compile_cmd = compile_cmd.replace(
        "C:/dgps4-a32/repo/tests/gameplay/test_main_game_session_results.cpp",
        args.probe_src.replace("\\", "/"),
    )
    compile_cmd = compile_cmd.replace(
        "tests/gameplay/CMakeFiles/dg_gameplay_session_tests.dir/test_main_game_session_results.cpp.obj",
        args.probe_obj.replace("\\", "/"),
    )
    compile_cmd = compile_cmd.replace(
        "tests\\gameplay\\CMakeFiles\\dg_gameplay_session_tests.dir\\test_main_game_session_results.cpp.obj.d",
        (args.probe_obj + ".d").replace("\\", "/"),
    )
    # The repo checkout path baked into the include/define flags must point to
    # the tree under test only if the caller passes --repo; keep as-is by
    # default (caller checks out the tree at C:/dgps4-a32/repo).
    if not compile_cmd.startswith("C:\\mingw64\\bin\\g++.exe"):
        m = re.search(r"(C:\\mingw64\\bin\\g\+\+\.exe)", compile_cmd)
        if m:
            compile_cmd = compile_cmd[m.start():]
    compile_cmd = compile_cmd.replace(" -MF ", " -MF ")

    print("== compile ==")
    r = subprocess.run(compile_cmd, shell=True, cwd=str(bd))
    if r.returncode != 0:
        print("compile failed rc=", r.returncode)
        return r.returncode

    # Link command: keep flags + libraries, drop every test object (they each
    # define mains), insert the probe object, and retarget the executable.
    tokens = link_cmd.split()
    kept = []
    inserted = False
    for tok in tokens:
        if "dg_gameplay_session_tests.dir/" in tok and tok.endswith(".obj"):
            if not inserted:
                kept.append(args.probe_obj.replace("\\", "/"))
                inserted = True
            continue
        kept.append(tok)
    link_cmd = " ".join(kept)
    link_cmd = link_cmd.replace("-o bin\\dg_gameplay_session_tests.exe", f"-o {args.probe_exe}")
    link_cmd = link_cmd.replace("-o bin/dg_gameplay_session_tests.exe", f"-o {args.probe_exe}")
    print("== link ==")
    r = subprocess.run(link_cmd, shell=True, cwd=str(bd))
    if r.returncode != 0:
        print("link failed rc=", r.returncode)
        return r.returncode

    print("== run ==")
    r = subprocess.run([args.probe_exe], cwd=str(bd), capture_output=True, text=True)
    out = r.stdout + r.stderr
    Path(args.out).write_text(out, encoding="utf-8")
    print(out)
    print("probe rc=", r.returncode)
    return 0


if __name__ == "__main__":
    sys.exit(main())
