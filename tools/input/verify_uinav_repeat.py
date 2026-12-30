#!/usr/bin/env python3
"""Independent stdlib-only verifier for the recovered UINav repeat fixtures.

Re-simulates UINavPCComponent::Tick (0x144cb3780) chain-navigation block in
IEEE-754 float32 using Python's struct module, and checks every field of
tests/input/fixtures/uinav_repeat_vectors.json:
  - thresholds (0x3f000000 = 0.5 s, 0x3e19999a = 0.15 s)
  - per-case dt_f32 bits, fire ticks, timer before/after hex, final state/timer
  - canonical fires JSON sha256 (same canonicalization as p46 verifier)
  - generated C++ header (via gen_uinav_repeat_fixtures.py --check)

Usage:
  python tools/input/verify_uinav_repeat.py [--fixture PATH] [--p46 PATH]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_FIXTURE = REPO_ROOT / "tests" / "input" / "fixtures" / "uinav_repeat_vectors.json"
WAIT_BITS = 0x3F000000
FREQ_BITS = 0x3E19999A


def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", value))[0]


def bits_to_f32(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def f32_hex(value: float) -> str:
    return "0x%08x" % struct.unpack("<I", struct.pack("<f", value))[0]


def simulate_repeat(
    dt_in: float,
    ticks: int,
    *,
    chain_navigation: bool = True,
    start_state: int = 1,
    wait_bits: int = WAIT_BITS,
    freq_bits: int = FREQ_BITS,
) -> dict:
    """Independent float32 model of the recovered tick block.

    start_state=1 mirrors the p46 fixtures (initial hold wait, timer 0).
    start_state=0 mirrors idle; chain_navigation=False mirrors the +0x37a gate.
    """
    wait = bits_to_f32(wait_bits)
    freq = bits_to_f32(freq_bits)
    dt = f32(dt_in)
    state = start_state
    timer = f32(0.0)
    fires: list[dict] = []
    for tick in range(ticks):
        if not chain_navigation:
            continue
        if state == 1:
            timer = f32(timer + dt)
            if timer >= wait:
                before = timer
                after = f32(timer - wait)
                fires.append({
                    "phase": 1,
                    "tick": tick,
                    "timer_before_hex": f32_hex(before),
                    "timer_after_hex": f32_hex(after),
                })
                timer = after
                state = 2
        elif state == 2:
            timer = f32(timer + dt)
            if timer >= freq:
                before = timer
                after = f32(timer - freq)
                fires.append({
                    "phase": 2,
                    "tick": tick,
                    "timer_before_hex": f32_hex(before),
                    "timer_after_hex": f32_hex(after),
                })
                timer = after
    canonical = [
        {
            "phase": f["phase"],
            "tick": f["tick"],
            "timer_after_hex": f["timer_after_hex"],
            "timer_before_hex": f["timer_before_hex"],
        }
        for f in fires
    ]
    fires_sha = hashlib.sha256(
        json.dumps(canonical, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).hexdigest()
    return {
        "dt": dt_in,
        "dt_f32": dt,
        "dt_f32_hex": f32_hex(dt),
        "ticks": ticks,
        "fires": fires,
        "fire_count": len(fires),
        "final_state": state,
        "final_timer_hex": f32_hex(timer),
        "fires_sha256": fires_sha,
    }


def verify_fixture(fixture: dict) -> dict:
    """Verify the fixture against the independent model. Raises on mismatch."""
    if fixture.get("schema") != "dg.uinav_repeat_vectors.v1":
        raise ValueError(f"unexpected schema {fixture.get('schema')!r}")
    expected_thresholds = {
        "InputHeldWaitTime": f32_hex(bits_to_f32(WAIT_BITS)),
        "NavigationChainFrequency": f32_hex(bits_to_f32(FREQ_BITS)),
    }
    if fixture.get("thresholds_hex") != expected_thresholds:
        raise ValueError(f"thresholds mismatch: {fixture.get('thresholds_hex')!r}")
    cases = fixture.get("cases", [])
    if len(cases) != 7:
        raise ValueError(f"expected 7 cases, found {len(cases)}")
    total_fires = 0
    for index, case in enumerate(cases):
        got = simulate_repeat(case["dt"], case["ticks"])
        for key in ("dt_f32", "dt_f32_hex", "ticks", "fires", "fire_count",
                    "final_state", "final_timer_hex", "fires_sha256"):
            if got[key] != case[key]:
                raise AssertionError(
                    f"case {index} dt={case['dt']}: {key} mismatch\n"
                    f"  fixture: {case[key]!r}\n  model:   {got[key]!r}"
                )
        total_fires += got["fire_count"]
    return {"cases": len(cases), "fires": total_fires}


def verify_header_current() -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "input" / "gen_uinav_repeat_fixtures.py"), "--check"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise AssertionError(f"generated header drift:\n{proc.stdout}\n{proc.stderr}")


def verify_against_p46(fixture: dict, p46_path: Path) -> None:
    raw = p46_path.read_bytes()
    prov = fixture["provenance"]
    digest = hashlib.sha256(raw).hexdigest()
    if digest != prov["source_artifact_sha256"]:
        raise AssertionError(
            f"p46 artifact sha256 {digest} != fixture provenance {prov['source_artifact_sha256']}"
        )
    if len(raw) != prov["source_artifact_size"]:
        raise AssertionError("p46 artifact size mismatch")
    p46 = json.loads(raw)
    if p46["repeat_fixtures"]["cases"] != fixture["cases"]:
        raise AssertionError("fixture cases differ from p46 repeat_fixtures")
    if p46["repeat_fixtures"]["thresholds_hex"] != fixture["thresholds_hex"]:
        raise AssertionError("fixture thresholds differ from p46 repeat_fixtures")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--p46", type=Path, default=None,
                        help="optional path to p46 input_vectors.json to cross-check provenance")
    args = parser.parse_args(argv)

    fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
    try:
        summary = verify_fixture(fixture)
        verify_header_current()
        if args.p46 is not None:
            verify_against_p46(fixture, args.p46)
    except (AssertionError, ValueError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(
        f"PASS: uinav repeat fixtures {summary['cases']} cases / {summary['fires']} fires "
        f"match independent float32 model; generated header current"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
