#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline drift check for the p15 helper Q8 native script-effects slice.

Independent of tools/gameplay/gen_native_script_effects.py: this verifier
re-derives the Q8 command inventory directly from
analysis/gameplay/event_scripts_decoded.json, cross-checks p05 evidence
(bar_state_machine_recovered.json), and checks the committed generated table
src/gameplay/native_script_effects_data.inc plus header constants.

Optional --exe <shipping exe> re-hashes the 32-byte prefix at each Q8 native
anchor VA (pefile + hashlib) against the prefix32_sha256/first16_hex values
recorded by p05.  Without --exe the committed evidence JSON is checked only.

Run from the repository root:
  python tools/gameplay/verify_p15_agent48_q8.py
  python tools/gameplay/verify_p15_agent48_q8.py --exe <path>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
P05_PATH = REPO_ROOT / "analysis" / "gameplay" / "bar_state_machine_recovered.json"
EVENTS_PATH = REPO_ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json"
DATA_INC_PATH = REPO_ROOT / "src" / "gameplay" / "native_script_effects_data.inc"
HEADER_PATH = REPO_ROOT / "src" / "gameplay" / "native_script_effects.h"

EXPECTED_P05_SHA256 = "1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649"
EXPECTED_EVENTS_SHA256 = "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c"
EXPECTED_DATA_INC_SHA256 = "9e2775791c0b50919ce830100204ba9d9b617e821c0d2e787de1c17f230a40b3"

CLASS_TO_KIND = {
    "BCS_ChobiCommand_StartMainGame": "StartMainGame",
    "BCS_ChobiCommand_RestartMainGame": "RestartMainGame",
    "BCS_ChobiCommand_StartSearchMode": "StartSearchMode",
    "BCS_ChobiCommand_AchieveEnding": "AchieveEnding",
    "BCS_ChobiCommand_ShowEnding": "ShowEnding",
    "BCS_ChobiCommand_HideEnding": "HideEnding",
}

Q8_ANCHORS = {
    "0x144df81f0": "StartMainGame",
    "0x144d74a90": "CmdStartMainGame UFunction exec impl",
    "0x144df2400": "event-scene hook registration",
    "0x144df8000": "event-scene world setup helper",
    "0x144df5ed0": "RestartMainGame",
    "0x144d735c0": "CmdRestartMainGame UFunction exec impl",
    "0x144e200f0": "BCS_SearchModeSubsystem::Start",
    "0x144e051a0": "AchieveEnding",
    "0x144d86610": "ShowEnding",
    "0x144d7f010": "HideEnding",
    "0x144dd6b90": "base StartGamePhase",
    "0x144df8240": "MainGame StartGamePhase override",
}

ENDING_CASES = {
    "CS_Battle_GameOver": (1, "T_ENDING_000.T_ENDING_000", "END_HEADING_BAD", True),
    "CS_EVENT_100_00": (2, "T_ENDING_010.T_ENDING_010", "END_HEADING_BAD", True),
    "CS_EVENT_END02_00": (3, "T_ENDING_020.T_ENDING_020", "END_HEADING_TRUE_Q", False),
    "CS_EVENT_END03_00": (4, "T_ENDING_030.T_ENDING_030", "END_HEADING_BAD", True),
    "CS_EVENT_END05_00": (5, "T_ENDING_040.T_ENDING_040", "END_HEADING_BAD", True),
    "CS_EVENT_END06_00": (6, "T_ENDING_050.T_ENDING_050", "END_HEADING_BAD", True),
    "CS_EVENT_END07_01": (7, "T_ENDING_060.T_ENDING_060", "END_HEADING_BAD", True),
    "CS_EVENT_END08_00": (8, "T_ENDING_070.T_ENDING_070", "END_HEADING_BAD", True),
    "CS_EVENT_END09_00": (9, "T_ENDING_080.T_ENDING_080", "END_HEADING_TRUE", True),
    "CS_EVENT_END10_00": (10, "T_ENDING_090.T_ENDING_090", "END_HEADING_HAPPY", True),
    "CS_EVENT_CHALLENGE_100_00": (11, "T_ENDING_100.T_ENDING_100", "END_HEADING_HAPPY", True),
}

# Header literal/constants expected in native_script_effects.h.
HEADER_LITERALS = [
    "0x144d74a90ull",
    "0x144df81f0ull",
    "0x144df8240ull",
    "0x144dd6b90ull",
    "0x144df2400ull",
    "0x144df8000ull",
    "0x144d735c0ull",
    "0x144df5ed0ull",
    "0x144dab010ull",
    "0x144e200f0ull",
    "0x144e1a2a0ull",
    "0x144e051a0ull",
    "0x144e09c70ull",
    "0x14211c740ull",
    "0x144d86610ull",
    "0x144d86940ull",
    "0x144d7f010ull",
    "0x144d61f60ull",
    "0x143dbe0a0ull",
    "0x144cee190ull",
    "0x144b64f60ull",
    "0x144484390ull",
    "OnCoinChangedForTrickCondition",
    "OnUpdateAlcohol",
    "DA_LocalizeTextData_EndingCall",
    "B-UFS-STARTSEARCHMODE-COMMAND",
    "B-HELPER-SYMBOLS",
    "0x1f1",
    "0x1f0",
    "0x41a",
    "0x168",
]


class Checker:
    def __init__(self) -> None:
        self.checks = 0
        self.failures: list[str] = []

    def check(self, condition: bool, label: str) -> None:
        self.checks += 1
        if not condition:
            self.failures.append(label)

    def eq(self, actual, expected, label: str) -> None:
        self.check(actual == expected, f"{label}: got {actual!r}, expected {expected!r}")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def text_key(props: dict, name: str) -> str | None:
    value = props.get(name)
    if isinstance(value, dict) and isinstance(value.get("key"), str):
        return value["key"]
    return None


def image_path(props: dict) -> str | None:
    value = props.get("Image")
    if not isinstance(value, dict):
        return None
    inst = value.get("instanced_struct")
    if isinstance(inst, dict):
        inner = inst.get("properties")
        if isinstance(inner, dict) and isinstance(inner.get("Path"), str):
            return inner["Path"]
    return None


def verify(c: Checker, exe: Path | None) -> dict:
    p05_bytes = P05_PATH.read_bytes()
    events_bytes = EVENTS_PATH.read_bytes()
    inc_bytes = DATA_INC_PATH.read_bytes()
    p05_sha = sha256_bytes(p05_bytes)
    events_sha = sha256_bytes(events_bytes)
    inc_sha = sha256_bytes(inc_bytes)
    c.eq(p05_sha, EXPECTED_P05_SHA256, "p05 sha256")
    c.eq(events_sha, EXPECTED_EVENTS_SHA256, "event_scripts_decoded sha256")
    c.eq(inc_sha, EXPECTED_DATA_INC_SHA256, "native_script_effects_data.inc sha256")

    p05 = json.loads(p05_bytes.decode("utf-8"))
    events = json.loads(events_bytes.decode("utf-8"))
    header = HEADER_PATH.read_text(encoding="utf-8")
    inc = inc_bytes.decode("utf-8")

    # --- p05 evidence / blockers -------------------------------------------
    q8 = p05["questions"]["Q8"]
    c.check(str(q8.get("status", "")).startswith("resolved"), "p05 Q8 status resolved")
    answer = q8.get("answer", "")
    for needle in ("StartMainGame", "StartSearchMode", "RestartMainGame",
                   "AchieveEnding", "ShowEnding", "HideEnding",
                   "0x144df81f0", "0x144e200f0", "0x144e051a0"):
        c.check(needle in answer, f"Q8 answer mentions {needle}")
    blocker_ids = {b.get("id") for b in p05.get("blockers", [])}
    for blocker in ("B-UFS-STARTSEARCHMODE-COMMAND", "B-HELPER-SYMBOLS"):
        c.check(blocker in blocker_ids, f"p05 blockers includes {blocker}")

    native_by_va = {
        str(fn.get("va", "")).lower(): fn for fn in p05.get("native_functions", [])
    }
    anchors = {}
    for va, label in Q8_ANCHORS.items():
        fn = native_by_va.get(va)
        c.check(fn is not None, f"native_functions has {va} ({label})")
        if fn is None:
            continue
        c.check(bool(fn.get("prefix32_sha256")), f"{va} has prefix32_sha256")
        c.check(bool(fn.get("first16_hex")), f"{va} has first16_hex")
        anchors[va] = {
            "symbol": fn.get("symbol"),
            "prefix32_sha256": fn.get("prefix32_sha256"),
            "first16_hex": fn.get("first16_hex"),
        }

    # --- independent inventory from decoded event scripts ------------------
    assets = events["assets"]
    c.eq(len(assets), 126, "decoded asset count")
    c.eq(sum(len(a["exports"]) for a in assets), 6547, "decoded export count")

    inventory: dict[str, list[dict]] = {}
    per_kind = {kind: 0 for kind in CLASS_TO_KIND.values()}
    total = 0
    in_order = 0
    outside = 0
    for asset in assets:
        exec_indices = asset.get("execution_order_export_indices", [])
        exec_pos = {idx: pos for pos, idx in enumerate(exec_indices)}
        script_id = asset["event_script_relative_path"].split("/")[-1]
        for export in asset["exports"]:
            cls = export.get("class_name", "")
            if cls not in CLASS_TO_KIND:
                continue
            kind = CLASS_TO_KIND[cls]
            props = {p["name"]: p.get("value") for p in export.get("properties", [])}
            idx = export["export_index"]
            pos = exec_pos.get(idx, -1)
            inventory.setdefault(script_id, []).append({
                "kind": kind,
                "export_index": idx,
                "exec_order": pos,
                "props": props,
            })
            per_kind[kind] += 1
            total += 1
            if pos >= 0:
                in_order += 1
            else:
                outside += 1

    c.eq(total, 58, "Q8 command count")
    c.eq(len(inventory), 24, "Q8 script count")
    c.eq(per_kind, {
        "StartMainGame": 18,
        "RestartMainGame": 1,
        "StartSearchMode": 6,
        "AchieveEnding": 11,
        "ShowEnding": 11,
        "HideEnding": 11,
    }, "Q8 per-kind counts")
    c.eq(in_order, 41, "Q8 in-execution-order count")
    c.eq(outside, 17, "Q8 outside-execution-order count")

    # Generated .inc rows must match the independent inventory count and
    # contain one row per script/command.
    for script_id in inventory:
        c.check(f'"{script_id}"' in inc, f"generated inc includes script {script_id}")
    c.eq(inc.count("NativeScriptKind::"), total, "generated inc command rows")
    c.check("std::array<NativeEffectScript, 24>" in inc, "generated inc script array size 24")
    c.check("std::array<ScriptEffectCommand, 58>" in inc, "generated inc command array size 58")
    for kind in CLASS_TO_KIND.values():
        c.eq(inc.count(f"NativeScriptKind::{kind},"), per_kind[kind],
             f"generated inc rows for {kind}")

    # Header constants declared.
    for literal in HEADER_LITERALS:
        c.check(literal in header, f"header contains literal {literal}")
    c.check("std::array<NativeEffectScript, 24>" in header, "header script table size 24")
    c.check("std::array<ScriptEffectCommand, 58>" in header, "header command table size 58")
    c.check("UnresolvedSearchModeMapping" in header, "header has unresolved mapping outcome")
    c.check("B-UFS-STARTSEARCHMODE-COMMAND" in header,
            "header documents StartSearchMode blocker")

    # --- Q8 start/restart/search sites -------------------------------------
    def one(script_id: str, export_index: int) -> dict | None:
        for entry in inventory.get(script_id, []):
            if entry["export_index"] == export_index:
                return entry
        return None

    draw = one("CS_Battle_Draw", 18)
    c.check(draw is not None and draw["kind"] == "RestartMainGame", "CS_Battle_Draw 18 restart")
    if draw is not None:
        c.check(draw["exec_order"] >= 0, "CS_Battle_Draw 18 in execution order")
        c.eq(draw["props"], {}, "CS_Battle_Draw 18 has no properties")

    lose = one("CS_Battle_Lose", 24)
    c.check(lose is not None and lose["kind"] == "StartSearchMode", "CS_Battle_Lose 24 search")
    if lose is not None:
        c.check(lose["exec_order"] >= 0, "CS_Battle_Lose 24 in execution order")
        c.eq(lose["props"], {"Win": False}, "CS_Battle_Lose 24 props")

    for export_index in (70, 71, 72):
        win = one("CS_Battle_Win", export_index)
        c.check(win is not None and win["kind"] == "StartSearchMode",
                f"CS_Battle_Win {export_index} search")
        if win is not None:
            c.check(win["exec_order"] >= 0, f"CS_Battle_Win {export_index} in order")
            c.eq(win["props"], {}, f"CS_Battle_Win {export_index} no props")

    for script_id, export_index, expected_props, expected_pos in (
        ("CS_EVENT_000_00", 29, {"EventScene": True}, True),
        ("CS_EVENT_010_00", 28, {}, True),
    ):
        entry = one(script_id, export_index)
        c.check(entry is not None and entry["kind"] == "StartSearchMode",
                f"{script_id} {export_index} search")
        if entry is not None:
            c.eq(entry["props"], expected_props, f"{script_id} {export_index} props")
            c.eq(entry["exec_order"] >= 0, expected_pos,
                 f"{script_id} {export_index} execution order flag")

    for script_id, export_index, expected_props, expected_pos in (
        ("CS_EVENT_000_01", 69, {"EventScene": True}, True),
        ("CS_EVENT_000_01", 70, {}, True),
        ("CS_EVENT_000_00", 28, {}, False),
        ("CS_EVENT_040_00", 19, {}, False),
        ("CS_EVENT_070_00", 19, {}, False),
        ("CS_EVENT_220_00", 37, {}, False),
        ("CS_Search_Continue", 6, {}, False),
        ("CS_Search_DoorToBar", 39, {}, True),
        ("CS_EVENT_120_00", 43, {}, True),
    ):
        entry = one(script_id, export_index)
        c.check(entry is not None and entry["kind"] == "StartMainGame",
                f"{script_id} {export_index} start main game")
        if entry is not None:
            c.eq(entry["props"], expected_props, f"{script_id} {export_index} props")
            c.eq(entry["exec_order"] >= 0, expected_pos,
                 f"{script_id} {export_index} execution order flag")

    # --- AchieveEnding / ShowEnding / HideEnding sites ----------------------
    achieved_ids = sorted(
        int(entry["props"].get("EndingID", 0))
        for entries in inventory.values()
        for entry in entries
        if entry["kind"] == "AchieveEnding"
    )
    c.eq(achieved_ids, list(range(1, 12)), "AchieveEnding IDs 1..11 exactly once")

    for script_id, (ending_id, image_suffix, heading_key, exec_order) in ENDING_CASES.items():
        entries = inventory.get(script_id, [])
        c.eq(len(entries), 3, f"{script_id} has 3 Q8 commands")
        by_kind = {entry["kind"]: entry for entry in entries}
        c.eq(sorted(by_kind), ["AchieveEnding", "HideEnding", "ShowEnding"],
             f"{script_id} kinds")
        achieve = by_kind.get("AchieveEnding")
        show = by_kind.get("ShowEnding")
        hide = by_kind.get("HideEnding")
        if achieve is not None:
            c.eq(achieve["props"].get("EndingID"), ending_id, f"{script_id} ending id")
            c.eq(achieve["exec_order"] >= 0, exec_order, f"{script_id} achieve order flag")
        if show is not None:
            c.check(str(image_path(show["props"])).endswith(image_suffix),
                    f"{script_id} ShowEnding image {image_suffix}")
            c.eq(text_key(show["props"], "Heading"), heading_key,
                 f"{script_id} ShowEnding heading key")
            c.check(text_key(show["props"], "Voice") is not None,
                    f"{script_id} ShowEnding voice key present")
            c.check(text_key(show["props"], "Name") is not None,
                    f"{script_id} ShowEnding name key present")
            c.eq(show["exec_order"] >= 0, exec_order, f"{script_id} show order flag")
        if hide is not None:
            c.check(abs(float(hide["props"].get("FadeSeconds", -1.0)) - 0.3) < 1e-6,
                    f"{script_id} HideEnding FadeSeconds ~0.3")
            c.check(float(hide["props"].get("KeepBackSeconds", 0.0)) > 0.0,
                    f"{script_id} HideEnding KeepBackSeconds > 0")
            c.eq(hide["exec_order"] >= 0, exec_order, f"{script_id} hide order flag")

    # Q2 caveat: END02 exports 0/34/61 are not in its decoded execution chain.
    end02 = {e["export_index"]: e for e in inventory.get("CS_EVENT_END02_00", [])}
    c.eq(sorted(end02), [0, 34, 61], "END02 Q8 export indices")
    for idx in (0, 34, 61):
        c.eq(end02[idx]["exec_order"], -1, f"END02 export {idx} outside execution order")

    # ShowEnding END10 zoom/layout and CHALLENGE_100 zero-fade/layout details.
    end10 = {e["export_index"]: e for e in inventory.get("CS_EVENT_END10_00", [])}
    end10_show = end10.get(45)
    c.check(end10_show is not None, "END10 ShowEnding export 45")
    if end10_show is not None:
        props = end10_show["props"]
        c.eq(props.get("Layout"), "EBCS_EndingLayout::Full", "END10 ShowEnding layout")
        c.check("Zoom" in props and "FocusX" in props and "FocusY" in props,
                "END10 ShowEnding zoom/focus present")
    challenge = {e["export_index"]: e
                 for e in inventory.get("CS_EVENT_CHALLENGE_100_00", [])}
    challenge_show = challenge.get(34)
    challenge_hide = challenge.get(18)
    c.check(challenge_show is not None and challenge_hide is not None,
            "CHALLENGE_100 ShowEnding 34 / HideEnding 18")
    if challenge_show is not None and challenge_hide is not None:
        c.eq(challenge_show["props"].get("FadeSeconds"), 0.0, "CHALLENGE_100 show fade 0.0")
        c.eq(challenge_show["props"].get("Layout"), "EBCS_EndingLayout::Full",
             "CHALLENGE_100 layout Full")
        c.eq(challenge_hide["props"].get("KeepBackSeconds"), 1.0,
             "CHALLENGE_100 hide keep-back 1.0")

    # --- optional live exe anchor verification -----------------------------
    exe_checked = 0
    if exe is not None:
        import pefile  # type: ignore

        pe = pefile.PE(str(exe), fast_load=True)
        image_base = pe.OPTIONAL_HEADER.ImageBase
        for va, meta in anchors.items():
            rva = int(va, 16) - image_base
            data = pe.get_data(rva, 32)
            got_hex = data[:16].hex()
            got_sha = sha256_bytes(data)
            c.eq(got_hex, str(meta["first16_hex"]).lower(), f"{va} exe first16")
            c.eq(got_sha, str(meta["prefix32_sha256"]).lower(),
                 f"{va} exe prefix32 sha256")
            exe_checked += 1
        pe.close()

    return {
        "schema": "dgps4.p15_agent48_q8_check/1",
        "verifier": str(Path(__file__).resolve().relative_to(REPO_ROOT)).replace("\\", "/"),
        "inputs": {
            "p05_sha256": p05_sha,
            "event_scripts_decoded_sha256": events_sha,
            "data_inc_sha256": inc_sha,
            "header_sha256": sha256_file(HEADER_PATH),
        },
        "source": {
            "assets": len(assets),
            "exports": sum(len(a["exports"]) for a in assets),
            "q8_scripts": len(inventory),
            "q8_commands": total,
            "in_execution_order": in_order,
            "outside_execution_order": outside,
            "per_kind": per_kind,
        },
        "anchors": anchors,
        "anchor_count": len(anchors),
        "exe": str(exe) if exe is not None else None,
        "exe_anchors_checked": exe_checked,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=None,
                        help="optional shipping exe for live prefix hash verification")
    parser.add_argument("--json", action="store_true", help="print JSON evidence")
    args = parser.parse_args()

    c = Checker()
    evidence = verify(c, args.exe)
    evidence["checks"] = c.checks
    evidence["failures"] = c.failures
    evidence["status"] = "PASS" if not c.failures else "FAIL"
    if args.json:
        print(json.dumps(evidence, indent=2, ensure_ascii=False))
    else:
        print(f"p15_agent48_q8_check: status={evidence['status']} "
              f"checks={c.checks} failures={len(c.failures)} "
              f"anchors={evidence['anchor_count']} "
              f"exe_anchors_checked={evidence['exe_anchors_checked']}")
        print(f"  p05 sha256={evidence['inputs']['p05_sha256']}")
        print(f"  events sha256={evidence['inputs']['event_scripts_decoded_sha256']}")
        print(f"  data.inc sha256={evidence['inputs']['data_inc_sha256']}")
        print(f"  q8 scripts={evidence['source']['q8_scripts']} "
              f"commands={evidence['source']['q8_commands']} "
              f"in_order={evidence['source']['in_execution_order']} "
              f"outside={evidence['source']['outside_execution_order']}")
        print(f"  per_kind={json.dumps(evidence['source']['per_kind'], ensure_ascii=False)}")
        for failure in c.failures:
            print(f"  FAIL: {failure}")
    return 0 if not c.failures else 1


if __name__ == "__main__":
    sys.exit(main())
