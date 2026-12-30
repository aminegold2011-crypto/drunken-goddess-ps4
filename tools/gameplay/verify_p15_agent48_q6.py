#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline drift check for the p15 helper Q6 WB_GameMenu flow slice.

Verifies that the constants in src/gameplay/game_menu_flow.h agree with:
  * analysis/gameplay/bar_state_machine_recovered.json Q6 native functions,
  * analysis/ui/layouts/widgets/Bacchus/Art/UI/GameMenu/WB_GameMenu.json,
  * analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json.

Optional --exe <shipping exe> re-hashes the 32-byte prefix at each Q6 native
anchor VA (pefile + hashlib) against the prefix32_sha256/first16_hex values
recorded by p05.  Without --exe the committed evidence JSON is checked only.

Run from the repository root:
  python tools/gameplay/verify_p15_agent48_q6.py
  python tools/gameplay/verify_p15_agent48_q6.py --exe <path>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
P05_PATH = REPO_ROOT / "analysis" / "gameplay" / "bar_state_machine_recovered.json"
LAYOUT_PATH = (
    REPO_ROOT
    / "analysis"
    / "ui"
    / "layouts"
    / "widgets"
    / "Bacchus"
    / "Art"
    / "UI"
    / "GameMenu"
    / "WB_GameMenu.json"
)
TEXT_PATH = (
    REPO_ROOT
    / "analysis"
    / "gameplay"
    / "extracted"
    / "text"
    / "DA_LocalizeTextData_UI.json"
)
HEADER_PATH = REPO_ROOT / "src" / "gameplay" / "game_menu_flow.h"

# Native menu anchors used by the module (all expected in p05 native_functions).
Q6_ANCHORS = {
    "0x144e5e450": "BCS_GameMenuWidget ctor",
    "0x144e60760": "OnWidgetInitialized bindings",
    "0x144e60d70": "OpenTrickList",
    "0x144e60ce0": "SettingButton",
    "0x144e617d0": "TitleButton",
    "0x144e617b0": "QuitButton",
    "0x144e60b70": "OpenConfirmDialog",
    "0x144e60190": "OnConfirmDialogResult",
    "0x144e5e7e0": "DeferredConfirmExecute",
    "0x144e60320": "HandleOutAnimationFinished",
    "0x144e5fc80": "BackButton",
}

# Localization keys and expected ja/en values from DA_LocalizeTextData_UI.json.
EXPECTED_LOCALIZED = {
    "SYS_05BTN_MNU_010": ("酩酊トリック", "Drunken Deception"),
    "SYS_05BTN_MNU_011": ("設定", "Settings"),
    "SYS_05BTN_MNU_012": ("タイトル", "Title Screen"),
    "SYS_05BTN_MNU_013": ("ゲーム終了", "Quit Game"),
    "SYS_05BTN_MNU_014": ("戻る", "Back"),
    "SYS_05BTN_MNU_040": (
        "タイトルに戻りますか？\n進行中のラウンドは保存されません",
        "Return to the title screen?\nThe current round will not be saved.",
    ),
    "SYS_05BTN_MNU_041": (
        "ゲームを終了しますか？\n進行中のラウンドは保存されません",
        "Quit the game?\nThe current round will not be saved.",
    ),
    "SYS_05BTN_END_000": ("タイトル", "Title Screen"),
}

EXPECTED_BUTTONS = {
    "TrickListButton": ("SYS_05BTN_MNU_010", "Root/PanelOverlay/Content/MenuButtons/TrickListButton"),
    "SettingButton": ("SYS_05BTN_MNU_011", "Root/PanelOverlay/Content/MenuButtons/SettingButton"),
    "TitleButton": ("SYS_05BTN_MNU_012", "Root/PanelOverlay/Content/MenuButtons/TitleButton"),
    "QuitButton": ("SYS_05BTN_MNU_013", "Root/PanelOverlay/Content/MenuButtons/QuitButton"),
    "BackButton": ("SYS_05BTN_MNU_014", "Root/PanelOverlay/Content/BackButton"),
}

HEADER_LITERALS = [
    "0x144e5e450ull",
    "0x147903f68ull",
    "0x144e60760ull",
    "0x144e60d70ull",
    "0x144e60ce0ull",
    "0x144e617d0ull",
    "0x144e617b0ull",
    "0x144e60b70ull",
    "0x144e60190ull",
    "0x144e5e7e0ull",
    "0x144e60320ull",
    "0x144e5fc80ull",
    "0x6c8",
    "0x6c9",
    "0x6ca",
    "SYS_05BTN_MNU_012",
    "SYS_05BTN_MNU_013",
    "SYS_05BTN_MNU_040",
    "SYS_05BTN_MNU_041",
    "SYS_05BTN_END_000",
    "WB_Setting_Confirm_C",
    "CS_Menu_Exit",
    '"From=Menu?"',
    '"quit"',
    '"+0x620"',
    '"+0x628"',
    '"+0x630"',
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


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_committed(c: Checker, exe: Path | None) -> dict:
    p05 = json.loads(P05_PATH.read_text(encoding="utf-8"))
    layout = json.loads(LAYOUT_PATH.read_text(encoding="utf-8"))
    text = json.loads(TEXT_PATH.read_text(encoding="utf-8"))
    header = HEADER_PATH.read_text(encoding="utf-8")

    q6 = p05["questions"]["Q6"]
    c.eq(q6["status"], "resolved", "p05 Q6 status")
    c.check("WB_GameMenu" in q6["answer"], "Q6 answer mentions WB_GameMenu")
    c.check("BCS_GameMenuWidget" in q6["answer"], "Q6 answer mentions BCS_GameMenuWidget")

    native_by_va = {
        str(fn.get("va", "")).lower(): fn for fn in p05.get("native_functions", [])
    }
    anchors = {}
    for va, label in Q6_ANCHORS.items():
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

    # Q6 native_refs must include the five core menu native entry points.
    refs = {str(r).lower() for r in q6.get("native_refs", [])}
    for va in ("0x144e5e450", "0x144e60760", "0x144e60b70",
               "0x144e60190", "0x144e5e7e0"):
        c.check(va in refs, f"Q6 native_refs includes {va}")
    # Engine helpers named in Q6 but outside native_functions in p05.
    for va in ("0x142892ed0", "0x142978a40"):
        c.check(va in refs, f"Q6 native_refs includes engine helper {va}")

    defaults = layout["widget_blueprint"]["defaults"]
    confirm_class = defaults["ConfirmDialogClass"]["name"]
    c.eq(confirm_class, "WB_Setting_Confirm_C", "layout ConfirmDialogClass")
    c.eq(defaults["ConfirmDialogClass"]["path"],
         "/Game/Bacchus/Art/UI/Setting/WB_Setting_Confirm.WB_Setting_Confirm_C",
         "layout ConfirmDialogClass path")
    c.eq(defaults["ConfirmTitleMessage"]["key"], "SYS_05BTN_MNU_040",
         "layout ConfirmTitleMessage key")
    c.eq(defaults["ConfirmQuitMessage"]["key"], "SYS_05BTN_MNU_041",
         "layout ConfirmQuitMessage key")
    c.eq(defaults["QuitScript"]["name"], "CS_Menu_Exit", "layout QuitScript name")
    c.eq(defaults["QuitScript"]["path"],
         "/Game/Bacchus/EventScript/Menu/CS_Menu_Exit.CS_Menu_Exit",
         "layout QuitScript path")

    widgets = {w.get("name"): w for w in layout.get("widgets", [])}
    for name, (key, path) in EXPECTED_BUTTONS.items():
        widget = widgets.get(name)
        c.check(widget is not None, f"layout widget {name} present")
        if widget is not None:
            c.eq(widget.get("path"), path, f"layout {name} path")
            c.eq(widget.get("properties", {}).get("ComponentText", {}).get("key"),
                 key, f"layout {name} ComponentText key")

    entries = {e["key"]: e["texts"] for e in text["entries"]}
    localized = {}
    for key, (ja, en) in EXPECTED_LOCALIZED.items():
        texts = entries.get(key)
        c.check(texts is not None, f"localized key {key} present")
        if texts is None:
            continue
        c.eq(texts.get("ja"), ja, f"{key} ja")
        c.eq(texts.get("en"), en, f"{key} en")
        localized[key] = {"ja": texts.get("ja"), "en": texts.get("en")}

    for literal in HEADER_LITERALS:
        c.check(literal in header, f"header contains {literal}")

    exe_checked = 0
    if exe is not None:
        import pefile  # type: ignore

        pe = pefile.PE(str(exe), fast_load=True)
        image_base = pe.OPTIONAL_HEADER.ImageBase
        for va, meta in anchors.items():
            rva = int(va, 16) - image_base
            data = pe.get_data(rva, 32)
            got_hex = data[:16].hex()
            got_sha = hashlib.sha256(data).hexdigest()
            c.eq(got_hex, str(meta["first16_hex"]).lower(),
                 f"{va} exe first16")
            c.eq(got_sha, str(meta["prefix32_sha256"]).lower(),
                 f"{va} exe prefix32 sha256")
            exe_checked += 1
        pe.close()

    return {
        "schema": "dgps4.p15_agent48_q6_check/1",
        "verifier": str(Path(__file__).resolve().relative_to(REPO_ROOT)).replace("\\", "/"),
        "inputs": {
            "p05_path": str(P05_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
            "p05_sha256": sha256_file(P05_PATH),
            "layout_path": str(LAYOUT_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
            "layout_sha256": sha256_file(LAYOUT_PATH),
            "layout_widgets": layout.get("counts", {}).get("widgets"),
            "layout_animations": [
                a.get("name") for a in layout.get("animations", [])
            ],
            "text_path": str(TEXT_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
            "text_sha256": sha256_file(TEXT_PATH),
            "header_path": str(HEADER_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
            "header_sha256": sha256_file(HEADER_PATH),
        },
        "anchors": anchors,
        "anchor_count": len(anchors),
        "localized_keys": localized,
        "exe": str(exe) if exe is not None else None,
        "exe_anchors_checked": exe_checked,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=None,
                        help="optional shipping exe for live prefix hash verification")
    parser.add_argument("--json", action="store_true", help="print JSON evidence")
    parser.add_argument("--out", type=Path, default=None, help="write JSON evidence")
    args = parser.parse_args()

    c = Checker()
    evidence = verify_committed(c, args.exe)
    evidence["checks"] = c.checks
    evidence["failures"] = c.failures
    evidence["status"] = "PASS" if not c.failures else "FAIL"

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")
    if args.json:
        print(json.dumps(evidence, indent=2, ensure_ascii=False))
    else:
        print(f"p15_agent48_q6_check: status={evidence['status']} "
              f"checks={c.checks} failures={len(c.failures)} "
              f"anchors={evidence['anchor_count']} "
              f"exe_anchors_checked={evidence['exe_anchors_checked']}")
        print(f"  p05 sha256={evidence['inputs']['p05_sha256']}")
        print(f"  layout sha256={evidence['inputs']['layout_sha256']} "
              f"widgets={evidence['inputs']['layout_widgets']} "
              f"animations={evidence['inputs']['layout_animations']}")
        print(f"  text sha256={evidence['inputs']['text_sha256']}")
        for failure in c.failures:
            print(f"  FAIL: {failure}")
    return 0 if not c.failures else 1


if __name__ == "__main__":
    sys.exit(main())
