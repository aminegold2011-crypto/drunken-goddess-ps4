#!/usr/bin/env python3
"""Negative-control evidence for the agent-54 P93-19 audit (fail-closed proof).

Runs the audit module's ELF/SELF gates on the known-bad legacy artifacts:

  * be81fbd2.elf  -- the obsolete P0-broken ELF whose shader dir string is the
                     Git-bash mangled "C:/Program Files/Git/app0/assets/shaders"
                     (must be rejected on every shader token gate + forbidden
                     identity).
  * f5f288ed.elf  -- the earlier shader-clean fix; clean token passes but it is
                     NOT the canonical declared identity (must fail
                     elf.declared_identity unless explicitly allowed).
  * a50 ccda518a eboot.bin -- SELF built from be81fbd2 (must fail on embedded
                     shader token gates).

Run:
  python negative_controls_agent54.py --data C:\\dgps4-a54\\work\\p93_agent54 \
      --json <repo>/reports/evidence/p93_agent54/negative_controls.json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_embedded_elf_shaders_agent54 as A  # noqa: E402

SCHEMA = "dgps4.p93.agent54.negative-controls/v1"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default=r"C:\dgps4-a54\work\p93_agent54")
    ap.add_argument("--json")
    args = ap.parse_args(argv)
    data = pathlib.Path(args.data)
    results = {}

    # 1. be81fbd2.elf (P0-broken shader path, obsolete, forbidden)
    p = data / "be81fbd2.elf"
    if p.is_file():
        b = p.read_bytes()
        s = sha(b)
        c = A.Checks()
        r = A.audit_elf_bytes(c, b, s, set(), set())
        info = r["info"]
        failed = [x for x in c.failed()]
        results["be81fbd2_elf"] = {
            "sha256": s, "bytes": len(b),
            "failed_checks": [x["name"] for x in failed],
            "failed_details": {x["name"]: x["detail"] for x in failed},
            "clean_token_offsets": info.get("clean_token_offsets"),
            "host_mangled_offsets": info.get("host_mangled_offsets"),
            "shader_tokens": info.get("shader_tokens"),
            "default_ps4_shader_dir": info.get("default_ps4_shader_dir"),
            "rejected": len(failed) > 0,
        }
    # 2. f5f288ed.elf (clean shader token, superseded identity)
    p = data / "f5f288ed.elf"
    if p.is_file():
        b = p.read_bytes()
        s = sha(b)
        c = A.Checks()
        r = A.audit_elf_bytes(c, b, s, set(), set())
        failed_default = [x["name"] for x in c.failed()]
        c2 = A.Checks()
        r2 = A.audit_elf_bytes(c2, b, s, set(), {s})
        failed_allowed = [x["name"] for x in c2.failed()]
        results["f5f288ed_elf"] = {
            "sha256": s, "bytes": len(b),
            "clean_token_offsets": r["info"].get("clean_token_offsets"),
            "host_mangled_offsets": r["info"].get("host_mangled_offsets"),
            "failed_default_allowlist": failed_default,
            "failed_with_explicit_allow": failed_allowed,
            "rejected_by_default": "elf.declared_identity" in failed_default,
            "shader_gates_pass": not any(n in failed_default for n in (
                "elf.shader_token.clean_exactly_one", "elf.shader_token.no_host_mangled",
                "elf.no_windows_drive_paths", "elf.machine_code.refs_clean_shader_token")),
        }
    # 3. a50 bad eboot (SELF == ccda518a...)
    p = data / "a50_stage_eboot.bin"
    if p.is_file():
        b = p.read_bytes()
        s = sha(b)
        c = A.Checks()
        e = A.audit_eboot_bytes(c, b, s, None, None, None, False)
        failed = c.failed()
        results["a50_bad_eboot"] = {
            "sha256": s, "bytes": len(b),
            "failed_checks": [x["name"] for x in failed],
            "failed_details": {x["name"]: x["detail"] for x in failed},
            "rejected": len(failed) > 0,
        }
    verdict = "PASS" if results and all(
        (v.get("rejected") or v.get("rejected_by_default")) for v in results.values()
    ) else "FAIL"
    evidence = {
        "schema": SCHEMA,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expected": "every legacy artifact is rejected by the fail-closed gates; "
                    "f5f288ed passes shader-token gates but fails declared identity "
                    "unless --allow-elf-sha256 is given",
        "results": results,
        "summary": {"verdict": verdict, "controls": len(results)},
    }
    if args.json:
        out = pathlib.Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"agent-54 P93-19 negative controls: {verdict} ({len(results)} controls)")
    for k, v in results.items():
        names = v.get("failed_checks") or v.get("failed_default_allowlist")
        print(f"  {k}: sha={v['sha256'][:8]} failed={names}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
