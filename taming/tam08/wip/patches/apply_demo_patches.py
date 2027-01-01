#!/usr/bin/env python3
"""Reproduce the tam08 DemoShowcase WIP from the tam02 wip_partial base."""
import hashlib, os, pathlib, runpy, shutil, sys
BASE_SHA = "3022949768f85b1254a34f128c7e95bc1161a4c99f053120e380a65ee31d871a"
EXPECTED_SHA = "b6ffca3e8fb63fde6f80d3c389901f225fe59d1df0953b6b417919a65a962aea"
def main():
    base = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2])
    bsha = hashlib.sha256(base.read_bytes()).hexdigest()
    print("base sha256:", bsha)
    if bsha != BASE_SHA:
        print("WARNING: base sha differs from recorded tam02 wip_partial base", file=sys.stderr)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(base, out)
    os.environ["TAM08_DEMO_FILE"] = str(out)
    here = pathlib.Path(__file__).resolve().parent
    for n in ["patch1.py", "patch2_tail.py", "patch3_safe.py", "patch4.py", "patch5.py"]:
        print("running", n)
        runpy.run_path(str(here / n), run_name="__main__")
    osha = hashlib.sha256(out.read_bytes()).hexdigest()
    print("out sha256:", osha)
    print("expected:  ", EXPECTED_SHA, "MATCH" if osha == EXPECTED_SHA else "DIFF")
    return 0 if osha == EXPECTED_SHA else 1
if __name__ == "__main__":
    sys.exit(main())
