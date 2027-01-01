#!/usr/bin/env python3
"""fix12 helper agent-57: session_events EventType allocation audit.

Why this exists
---------------
`src/gameplay/main_game_session.h` allocates integer `dg::core::EventType`
values for session-local events (1000..1023+).  Two independent helper slices
on task `fix12` both allocated 1022:

  * agent-13 `68e0ff0e` (F3/F4 BustPlayer): `kCoinFlipPressed = 1022`
  * agent-18 `8898db4e` (F5 GameOver):      `kGameOverSkipGrowth = 1022`

The two constants live in different context lines of the same header, so a
git merge of both branches applies cleanly and silently aliases the events:
a 1022 event in `BustPlayer` enters `BustPlayerState::on_coin_pressed()`, and
a 1022 event in `GameOver` is read as `SkipGrowth`
(`event.type == session_events::kGameOverSkipGrowth`).  Agent-57 renumbered
`kCoinFlipPressed` to 1023 (free across every fetched `agent-*/help-fix12`
branch: only kReroll=1021, kGameOverSkipGrowth=1022 and kCoinFlipPressed=1023
are allocated above 1020).

This deterministic, stdlib-only audit parses the real header + switch and
fails closed when:

  1. two `inline constexpr dg::core::EventType k... = <int>;` constants share
     a numeric value (duplicate allocation),
  2. a numeric session event constant has no `case session_events::<name>:`
     in `event_type_name()` (unnamed -> trace would print "Unknown"),
  3. a `case session_events::<name>:` references a constant not declared in
     the header, or
  4. two `event_type_name()` cases return the same string (trace tag alias).

The expected allocation for this tree is also pinned (`--expect`), so a later
merge that reintroduces the 1022 collision fails this audit even if the
Schedule/merge resolution looks clean.

Usage (from any cwd):
  python tools/parity/fix12_agent57_event_id_audit.py
  python tools/parity/fix12_agent57_event_id_audit.py --json
  python tools/parity/fix12_agent57_event_id_audit.py --header PATH --cpp PATH
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HEADER = REPO_ROOT / "src" / "gameplay" / "main_game_session.h"
DEFAULT_CPP = REPO_ROOT / "src" / "gameplay" / "main_game_session.cpp"

HEADER_CONST_RE = re.compile(
    r"^\s*inline\s+constexpr\s+dg::core::EventType\s+(k\w+)\s*=\s*(\d+)\s*;",
    re.MULTILINE,
)
SWITCH_CASE_RE = re.compile(
    r'^\s*case\s+(?:session_events::|dg::core::event_type::)(\w+)\s*:\s*'
    r'return\s+"([^"]*)"\s*;',
    re.MULTILINE,
)
SESSION_CASE_RE = re.compile(r"^\s*case\s+session_events::(\w+)\s*:", re.MULTILINE)

# Allocation that the current a57 tree must keep.  kReroll/kCoinFlipPressed are
# the only IDs above 1020 on this branch; kGameOverSkipGrowth (1022) belongs to
# F5 (agent-18) and is allowed to appear once, but must never alias the coin
# flip press.
PINNED_IDS = {
    "kShuffleStart": 1000,
    "kShuffleEnd": 1001,
    "kReroll": 1021,
    "kCoinFlipPressed": 1023,
}
RESERVED_F5_ID = {"kGameOverSkipGrowth": 1022}
COIN_ID = "kCoinFlipPressed"
RESERVED_NOT_USED_BY_COIN = 1022


def parse_header(text: str) -> list[dict]:
    out = []
    for m in HEADER_CONST_RE.finditer(text):
        out.append({"name": m.group(1), "value": int(m.group(2)),
                    "line": text.count("\n", 0, m.start()) + 1})
    return out


def parse_switch(cpp_text: str) -> list[dict]:
    start = cpp_text.find("std::string_view event_type_name(")
    if start < 0:
        raise SystemExit("event_type_name() not found in cpp")
    end = cpp_text.find("\n}", start)
    body = cpp_text[start:end]
    out = []
    for m in SWITCH_CASE_RE.finditer(body):
        out.append({"name": m.group(1), "tag": m.group(2),
                    "line": cpp_text.count("\n", 0, start + m.start()) + 1})
    return out


def audit(header_text: str, cpp_text: str) -> dict:
    constants = parse_header(header_text)
    cases = parse_switch(cpp_text)
    by_name = {c["name"]: c for c in constants}
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # 1. duplicate numeric allocation
    by_value: dict[int, list[str]] = {}
    for c in constants:
        by_value.setdefault(c["value"], []).append(c["name"])
    dups = {v: names for v, names in by_value.items() if len(names) > 1}
    check(
        "event_ids_unique",
        not dups,
        "all %d numeric session event IDs distinct" % len(constants)
        if not dups
        else "duplicate EventType values: "
        + "; ".join("%d=%s" % (v, ",".join(n)) for v, n in sorted(dups.items())),
    )

    # 2. every numeric constant has a named case in event_type_name()
    case_names = {c["name"] for c in cases}
    missing = sorted(n for n in by_name if n not in case_names)
    check(
        "every_constant_named",
        not missing,
        "all %d constants have event_type_name() cases" % len(by_name)
        if not missing
        else "constants missing event_type_name() case: " + ", ".join(missing),
    )

    # 3. every session_events:: case references a declared constant
    unknown = sorted(
        {m.group(1) for m in SESSION_CASE_RE.finditer(cpp_text)} - set(by_name)
    )
    check(
        "every_case_declared",
        not unknown,
        "every session_events:: case is declared in the header"
        if not unknown
        else "undeclared session_events:: case(s): " + ", ".join(unknown),
    )

    # 4. trace tags unique
    tags: dict[str, list[str]] = {}
    for c in cases:
        tags.setdefault(c["tag"], []).append(c["name"])
    dup_tags = {t: n for t, n in tags.items() if len(n) > 1}
    check(
        "trace_tags_unique",
        not dup_tags,
        "all %d event_type_name() tags distinct" % len(cases)
        if not dup_tags
        else "duplicate trace tags: "
        + "; ".join("%s=%s" % (t, ",".join(n)) for t, n in sorted(dup_tags.items())),
    )

    # 5. pinned allocation (a57 tree)
    pin_bad = []
    for name, want in PINNED_IDS.items():
        got = by_name.get(name, {}).get("value")
        if got != want:
            pin_bad.append("%s=%s expected %d" % (name, got, want))
    check(
        "pinned_ids",
        not pin_bad,
        "pinned IDs hold: " + ", ".join("%s=%d" % kv for kv in PINNED_IDS.items())
        if not pin_bad
        else "; ".join(pin_bad),
    )

    # 6. explicit anti-regression for the 1022 collision found by agent-57
    coin = by_name.get(COIN_ID, {}).get("value")
    check(
        "coin_flip_not_aliasing_1022",
        coin is not None and coin != RESERVED_NOT_USED_BY_COIN,
        "%s=%s (1022 reserved for F5 %s)" % (
            COIN_ID, coin, ",".join(RESERVED_F5_ID)),
    )
    for name, reserved in RESERVED_F5_ID.items():
        if name in by_name:
            check(
                "f5_%s_distinct" % name,
                by_name[name]["value"] == reserved and by_name[name]["value"] != coin,
                "%s=%d distinct from %s=%s" % (name, by_name[name]["value"], COIN_ID, coin),
            )

    passed = sum(1 for c in checks if c["ok"])
    return {
        "schema": "fix12_agent57_event_id_audit/v1",
        "constants": constants,
        "cases": cases,
        "checks": checks,
        "summary": {"checks": len(checks), "passed": passed,
                    "failed": len(checks) - passed},
        "verdict": "PASS" if passed == len(checks) else "FAIL",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--header", type=Path, default=DEFAULT_HEADER)
    ap.add_argument("--cpp", type=Path, default=DEFAULT_CPP)
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--out", type=Path, default=None, help="write JSON here")
    args = ap.parse_args(argv)

    result = audit(args.header.read_text(encoding="utf-8"),
                   args.cpp.read_text(encoding="utf-8"))
    result["header"] = str(args.header)
    result["cpp"] = str(args.cpp)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for c in result["checks"]:
            print("%s %s | %s" % ("PASS" if c["ok"] else "FAIL", c["name"], c["detail"]))
        s = result["summary"]
        print("checks=%d passed=%d failed=%d verdict=%s"
              % (s["checks"], s["passed"], s["failed"], result["verdict"]))
        for c in result["constants"]:
            print("  id %4d %-24s line %d" % (c["value"], c["name"], c["line"]))
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
