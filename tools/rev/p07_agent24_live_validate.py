#!/usr/bin/env python3
"""p07 helper (agent-24): deterministic validator for live WARP capture evidence.

Checks the committed text-only evidence produced by the agent-24 slice:

* ``analysis/rev/p07_agent24_saves_parsed.json`` - parsed GVAS saves written by
  the shipping build during the live run (parsed by
  ``tools/rev/p07_agent24_gvas_inspect.py``).
* ``analysis/rev/p07_agent24_live_evidence.json`` - screenshot index (hashes and
  timestamps of the 133 live shots, raw PNGs never committed), observed UI
  values (Difficulty, Challenge Bonus panels, coin timeline, LEVEL screen,
  pause menu), save timeline alignment, live-vs-owner cross checks, and
  first-24-byte anchors for the owner-cited shipping-exe VAs.

No raw game binary, screenshot or save file is required for the deterministic
checks.  Optional local verification:

* ``--exe PATH`` (or the canonical cache path, if present): re-hash the exe and
  compare the first 24 bytes at every cited VA against the .text section.
* ``--sav-dir DIR`` (default ``../work/p07rt/evidence`` if present): re-parse the
  raw .sav files with the GVAS reader and require exact equality with the
  committed parsed JSON.
* ``--shots-dir DIR`` (default ``../work/p07rt/out/shots`` if present): re-hash
  all 133 raw PNGs and the raw trace/env/run_config JSON against the committed
  hashes.

Exit code 0 on OVERALL PASS, 1 on any failed check.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))
import p07_agent24_gvas_inspect as gvas  # noqa: E402

EVIDENCE_REL = Path("analysis/rev/p07_agent24_live_evidence.json")
PARSED_REL = Path("analysis/rev/p07_agent24_saves_parsed.json")
DEFAULT_EVIDENCE = REPO_ROOT / EVIDENCE_REL
DEFAULT_PARSED = REPO_ROOT / PARSED_REL
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_SAV_DIR = REPO_ROOT.parent / "work" / "p07rt" / "evidence"
DEFAULT_SHOTS_DIR = REPO_ROOT.parent / "work" / "p07rt" / "out" / "shots"

# Owner-recovered Normal cumulative XP table (GetCumulativeXPTable 0x144e0a7b0,
# origin/agent-25/p07 docs/gameplay/scoring_recovered.md H1). Live capture only
# exercises the first boundary (30) plus TotalXP=26.
NORMAL_XP_TABLE = [
    0, 30, 63, 100, 141, 186, 236, 290, 349, 413,
    482, 557, 637, 723, 815, 913, 1018, 1129, 1247, 1372,
]
HARD_XP_FIRST_BOUNDARIES = [0, 33, 71]

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
EXPECTED_SHOT_PANELS = {25: "P1", 31: "P2", 61: "P3", 76: "P4", 84: "P5"}
EXPECTED_COIN_SHOTS = [3, 25, 32, 44, 45, 61, 75, 76, 80, 82, 84, 94, 95, 96, 97, 121]
EXPECTED_COIN_VALUES = [100, 100, 110, 120, 120, 130, 228, 228, 244, 244, 264, 304, 304, 304, 304, 304]

EXPECTED_SAVE_0740 = {
    "SaveDataVersion": 19,
    "UnlockedDrinkIDs": [10, 20],
    "SeenSkillRanks": {"1": 0, "2": 0, "3": 0},
    "AlcoholMax": 15,
    "Coins": 100,
    "LastSavedTime": {"ticks": 639342132115460000, "utc": "2026-12-30T07:40:11.546000Z"},
}
EXPECTED_SAVE_AFTER_LEVEL = {
    "SaveDataVersion": 19,
    "UnlockedDrinkIDs": [10, 20],
    "CurrentSkillItemIDs": [2, 1],
    "SeenSkillRanks": {"1": 0, "2": 0, "3": 0},
    "bHasSeenFamRuleSuggest": True,
    "bHasSeenFirstPlayHelp": True,
    "bHasWonAgainstFam": True,
    "AlcoholMax": 15,
    "Coins": 304,
    "TotalXP": 26,
    "LastSavedTime": {"ticks": 639342165810650000, "utc": "2026-12-30T08:36:21.065000Z"},
}
EXPECTED_SAVE_CURRENT = {
    "SaveDataVersion": 19,
    "ClearRoundIndex": 1,
    "LevelWinCount": 1,
    "EachRoundWinCounts": {"1": 1},
    "UnlockedDrinkIDs": [10, 20],
    "CurrentSkillItemIDs": [2, 1],
    "SeenSkillRanks": {"1": 0, "2": 0, "3": 0},
    "bHasSeenFamRuleSuggest": True,
    "bHasSeenFirstPlayHelp": True,
    "bHasSeenLevelHelp": True,
    "bHasWonAgainstFam": True,
    "AlcoholMax": 15,
    "Coins": 304,
    "TotalXP": 26,
    "LastSavedTime": {"ticks": 639342167161860000, "utc": "2026-12-30T08:38:36.186000Z"},
    "SearchState": {
        "bInProgress": True,
        "PlayerAlcohol": 6,
        "RemainingSearchCount": 2,
        "MaxSearchCount": 2,
        "SoulAssignments": [
            {"SpotName": "PaintingLeft", "SoulID": "SOULS_COMMON_DRUNKARD01"},
            {"SpotName": "Gramophone", "SoulID": "SOULS_UNIQUE_WRATH01"},
            {"SpotName": "Armor", "SoulID": "SOULS_UNIQUE_CHARITY01"},
        ],
        "RabbitSpotName": "RabbitArmorStool",
        "RabbitAssignments": [
            {"SpotName": "RabbitArmorStool", "MemoID": "Memo000", "bFound": False},
            {"SpotName": "RabbitFamRoomChair", "MemoID": "Memo140", "bFound": False},
        ],
    },
}
EXPECTED_SAVE_SYSTEM = {
    "SaveDataVersion": 1,
    "CultureName": "en",
}
EXPECTED_SAVE_ORDERS = {
    "GameData_0740.sav": ["SaveDataVersion", "UnlockedDrinkIDs", "SeenSkillRanks", "AlcoholMax", "Coins", "LastSavedTime"],
    "GameData_after_level.sav": [
        "SaveDataVersion", "UnlockedDrinkIDs", "CurrentSkillItemIDs", "SeenSkillRanks",
        "bHasSeenFamRuleSuggest", "bHasSeenFirstPlayHelp", "bHasWonAgainstFam",
        "AlcoholMax", "Coins", "TotalXP", "LastSavedTime",
    ],
    "GameData_current.sav": [
        "SaveDataVersion", "ClearRoundIndex", "LevelWinCount", "EachRoundWinCounts",
        "UnlockedDrinkIDs", "CurrentSkillItemIDs", "SeenSkillRanks",
        "bHasSeenFamRuleSuggest", "bHasSeenFirstPlayHelp", "bHasSeenLevelHelp",
        "bHasWonAgainstFam", "AlcoholMax", "Coins", "TotalXP", "LastSavedTime",
        "SearchState",
    ],
    "SystemData_0738.sav": ["SaveDataVersion", "CultureName"],
}
EXPECTED_SAVE_TIMESTAMPS = {
    "GameData_0740.sav": 639342132115460000,
    "GameData_after_level.sav": 639342165810650000,
    "GameData_current.sav": 639342167161860000,
}
FORBIDDEN_SAVE_KEYS = ("Difficulty", "PlayerLevel", "LP", "RunAlcoholConsumed", "Level")
EXPECTED_ANCHOR_NAMES = [
    "MakeSignedNumberText", "CalcDrinkDeckBonus", "CalcVictoryCoinReward",
    "ApplyCoinGainedMultiplier", "AddBattleXP", "GetEffectiveTotalXP_impl",
    "CalcLevelForXP", "GetCumulativeXPTable", "GetMaxPlayerLevel",
    "AddCoinHelper", "MainGameRule_ctor", "IsFamOverkill",
]
EXPECTED_PANEL_HANDS = {25: [5, 1, 1], 31: [5, 1, 1], 61: [9, 9, 5], 76: [5, 5, 1], 84: [5, 5, 1]}


class Results:
    def __init__(self) -> None:
        self.checks: list[dict] = []
        self.skipped: list[dict] = []

    def check(self, group: str, name: str, cond: bool, detail: str = "") -> bool:
        self.checks.append({"group": group, "name": name, "passed": bool(cond), "detail": detail})
        return bool(cond)

    def skip(self, group: str, name: str, detail: str) -> None:
        self.skipped.append({"group": group, "name": name, "detail": detail})

    def summary(self) -> dict:
        groups: dict[str, dict] = {}
        for c in self.checks:
            g = groups.setdefault(c["group"], {"passed": 0, "failed": 0})
            g["passed" if c["passed"] else "failed"] += 1
        failed = [c for c in self.checks if not c["passed"]]
        return {
            "total": len(self.checks),
            "passed": len(self.checks) - len(failed),
            "failed": len(failed),
            "skipped": len(self.skipped),
            "groups": groups,
            "failed_checks": failed,
            "skips": self.skipped,
            "ok": not failed,
        }


def canonical(obj) -> str:
    """JSON text that distinguishes true from 1 and preserves map key spelling."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def parse_iso_z(text: str) -> _dt.datetime:
    if not isinstance(text, str) or not text.endswith("Z"):
        raise ValueError("timestamp %r does not end with Z" % (text,))
    return _dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=_dt.timezone.utc)


def ticks_to_utc(ticks: int) -> str | None:
    if ticks % 10:
        return None
    dt = _dt.datetime(1, 1, 1, tzinfo=_dt.timezone.utc) + _dt.timedelta(microseconds=ticks // 10)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def max_multiplicity(hand) -> int:
    counts: dict[int, int] = {}
    for x in hand:
        counts[x] = counts.get(x, 0) + 1
    return max(counts.values()) if counts else 0


def recompute_deck_bonus(hand, special_count: int = 0, mult_a: float = 1.0, mult_b: float = 1.0) -> dict:
    """Owner H8/U09 CalcDrinkDeckBonus (0x144decde0) formula, re-implemented for checks."""
    total = sum(hand)
    same = max_multiplicity(hand)
    base = total + 5 * special_count
    if same == 2:
        base2 = int(base * 1.5)  # C cvttsd2si truncates toward zero
    elif same == 3:
        base2 = int(base * 2)
    else:
        base2 = base
    bonus = max(0, base2)
    if bonus > 0:
        bonus = max(0, min(2147483647, int(bonus * mult_a * mult_b)))
    return {
        "sum_alcohol": total,
        "special_count": special_count,
        "max_multiplicity": same,
        "base": base,
        "formula_bonus": bonus,
        "round_half_up_bonus": int(base * 1.5 + 0.5) if same == 2 else base2,
    }


def level_for_xp(xp: int, table=NORMAL_XP_TABLE) -> int:
    reached = sum(1 for b in table if xp >= b)
    return max(1, min(len(table), reached))


def level_bar_text(xp: int, table=NORMAL_XP_TABLE) -> str:
    lvl = level_for_xp(xp, table)
    if lvl >= len(table):
        return "MAX"
    cur = xp - table[lvl - 1]
    span = table[lvl] - table[lvl - 1]
    return "%d/%d" % (cur, span)


def walk_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from walk_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from walk_keys(item)


def _shots_map(ev: dict) -> dict[int, dict]:
    return {s["n"]: s for s in ev.get("shot_index", []) if isinstance(s, dict) and isinstance(s.get("n"), int)}


# --------------------------------------------------------------------------- #
# group: structure
# --------------------------------------------------------------------------- #
def check_structure(ev: dict, res: Results) -> None:
    res.check("structure", "evidence schema", ev.get("schema") == "dgps4.p07_agent24.live_evidence/1")
    res.check("structure", "task/agent", ev.get("task") == "p07" and ev.get("agent") == 24 and ev.get("role") == "helper")
    shots = ev.get("shot_index", [])
    res.check("structure", "133 shots", len(shots) == 133, str(len(shots)))
    res.check("structure", "shot numbers 1..133 contiguous", [s.get("n") for s in shots] == list(range(1, 134)))
    bad_sha = [s.get("n") for s in shots if not SHA256_RE.match(str(s.get("sha256", "")))]
    res.check("structure", "all shot sha256 are 64 lowercase hex", not bad_sha, str(bad_sha[:5]))
    bad_bytes = [s.get("n") for s in shots if not isinstance(s.get("bytes"), int) or s.get("bytes", 0) <= 0]
    res.check("structure", "all shot byte sizes positive", not bad_bytes, str(bad_bytes[:5]))
    prev_ts = None
    mono = True
    for s in shots:
        try:
            ts = parse_iso_z(s.get("ts_utc", ""))
        except Exception:
            mono = False
            break
        if prev_ts is not None and ts < prev_ts:
            mono = False
            break
        prev_ts = ts
    res.check("structure", "shot timestamps parse and are non-decreasing", mono)
    files = [s.get("file") for s in shots]
    res.check("structure", "shot filenames unique and PNG", len(set(files)) == 133 and all(str(f).endswith(".png") for f in files))
    by_sha: dict[str, list[int]] = {}
    for s in shots:
        by_sha.setdefault(s["sha256"], []).append(s["n"])
    dups = sorted(sorted(v) for v in by_sha.values() if len(v) > 1)
    res.check("structure", "only duplicate shot pair is 109==110", dups == [[109, 110]], str(dups))
    cap = ev.get("capture", {})
    res.check("structure", "capture shot_count/trace_records", cap.get("shot_count") == 133 and cap.get("trace_records") == 1199)
    res.check("structure", "capture exe identity", cap.get("exe_sha256") == "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082" and cap.get("exe_bytes") == 151393064)
    res.check("structure", "capture new_game flag", cap.get("new_game") is True)
    title = cap.get("title_screen", {})
    res.check("structure", "title screen: New Game, Continue disabled", title.get("new_game_highlighted") is True and title.get("continue_disabled") is True and title.get("version_text") == "Ver.1.0.2")
    hashes = cap.get("capture_file_hashes", {})
    cb = hashes.get("evidence/challenge_bonus_live.png", {})
    shot31 = _shots_map(ev).get(31, {})
    res.check("structure", "challenge_bonus_live.png identical to shot 031", cb.get("sha256") == shot31.get("sha256") and cb.get("bytes") == shot31.get("bytes"))
    res.check("structure", "trace hash recorded (64 hex, 1199 lines)", bool(SHA256_RE.match(str(hashes.get("trace.jsonl", {}).get("sha256", "")))) and hashes.get("trace.jsonl", {}).get("lines") == 1199)
    res.check("structure", "run_summary states result screen not reached", "no final W/L result/rank screen" in str(cap.get("run_summary", "")))
    res.check("structure", "artifacts stay outside git (raw PNG/sav/trace not committed)", "outside git" in str(cap.get("artifacts_not_committed", "")) and "only hashes" in str(cap.get("artifacts_not_committed", "")))


# --------------------------------------------------------------------------- #
# group: saves
# --------------------------------------------------------------------------- #
def check_saves(ev: dict, parsed: dict, res: Results) -> None:
    res.check("saves", "parsed schema", parsed.get("schema") == "dgps4.p07_agent24.gvas_parsed/1")
    pfiles = parsed.get("files", {})
    expected_files = ["GameData_0740.sav", "GameData_after_level.sav", "GameData_current.sav", "SystemData_0738.sav"]
    res.check("saves", "four parsed files", sorted(pfiles.keys()) == sorted(expected_files), str(sorted(pfiles.keys())))
    ev_saves = {s.get("file"): s for s in ev.get("saves", [])}
    res.check("saves", "evidence saves match parsed file set", sorted(ev_saves.keys()) == sorted(expected_files))

    header_shas = set()
    for fn in expected_files:
        p = pfiles.get(fn)
        if not isinstance(p, dict):
            res.check("saves", "%s present" % fn, False)
            continue
        res.check("saves", "%s sha256 format" % fn, bool(SHA256_RE.match(str(p.get("sha256", "")))))
        res.check("saves", "%s bytes positive" % fn, isinstance(p.get("bytes"), int) and p.get("bytes", 0) > 0)
        res.check("saves", "%s GVAS version 3, post-class byte 0, footer 00000000" % fn, p.get("gvas_file_version") == 3 and p.get("post_class_byte") == 0 and p.get("footer_hex") == "00000000")
        res.check("saves", "%s header 1716 bytes" % fn, p.get("header_bytes") == 1716 and p.get("class_offset") == 1716)
        if SHA256_RE.match(str(p.get("header_sha256", ""))):
            header_shas.add(p["header_sha256"])
        cls = p.get("save_class")
        want_cls = "/Script/Bacchus.BCS_SystemSaveGame" if fn.startswith("SystemData") else "/Script/Bacchus.BCS_SaveGame"
        res.check("saves", "%s class %s" % (fn, want_cls), cls == want_cls, str(cls))
        order = p.get("property_order", [])
        res.check("saves", "%s property order exact" % fn, order == EXPECTED_SAVE_ORDERS[fn], str(order))
        res.check("saves", "%s property_order matches properties keys" % fn, order == list(p.get("properties", {}).keys()))
        e = ev_saves.get(fn, {})
        for key in ("sha256", "bytes", "save_class", "gvas_file_version", "header_bytes", "header_sha256", "property_order", "properties"):
            res.check("saves", "%s evidence=%s parsed" % (fn, key), canonical(e.get(key)) == canonical(p.get(key)))
    res.check("saves", "all four GVAS headers byte-identical", len(header_shas) == 1, str(sorted(header_shas)))

    exp = {
        "GameData_0740.sav": EXPECTED_SAVE_0740,
        "GameData_after_level.sav": EXPECTED_SAVE_AFTER_LEVEL,
        "GameData_current.sav": EXPECTED_SAVE_CURRENT,
        "SystemData_0738.sav": EXPECTED_SAVE_SYSTEM,
    }
    for fn, want in exp.items():
        p = pfiles.get(fn, {})
        got = p.get("properties", {})
        res.check("saves", "%s properties exact (typed)" % fn, canonical(got) == canonical(want))
        # DateTime ticks -> UTC round-trip when present
        if "LastSavedTime" in got:
            lst = got["LastSavedTime"]
            res.check("saves", "%s LastSavedTime ticks->UTC" % fn, ticks_to_utc(lst.get("ticks", -1)) == lst.get("utc"))
            res.check("saves", "%s LastSavedTime ticks expected" % fn, lst.get("ticks") == EXPECTED_SAVE_TIMESTAMPS[fn])
        lvl_keys = [k for k in walk_keys(got) if k in FORBIDDEN_SAVE_KEYS]
        res.check("saves", "%s has no Difficulty/PlayerLevel/LP/RunAlcoholConsumed/Level property" % fn, not lvl_keys, str(lvl_keys))
    res.check("saves", "0740 is the initial New Game snapshot (Coins=100, AlcoholMax=15)", pfiles["GameData_0740.sav"]["properties"]["Coins"] == 100 and pfiles["GameData_0740.sav"]["properties"]["AlcoholMax"] == 15)
    res.check("saves", "after_level/current carry TotalXP=26 and Coins=304", pfiles["GameData_after_level.sav"]["properties"]["TotalXP"] == 26 and pfiles["GameData_current.sav"]["properties"]["TotalXP"] == 26 and pfiles["GameData_after_level.sav"]["properties"]["Coins"] == 304 and pfiles["GameData_current.sav"]["properties"]["Coins"] == 304)
    ss = pfiles["GameData_current.sav"]["properties"].get("SearchState", {})
    res.check("saves", "SearchState.PlayerAlcohol=6 matches final board YOU 6", ss.get("PlayerAlcohol") == 6 and _shots_map(ev)[94].get("n") == 94)
    res.check("saves", "SearchState 3 soul assignments + 2 rabbit assignments", len(ss.get("SoulAssignments", [])) == 3 and len(ss.get("RabbitAssignments", [])) == 2)


# --------------------------------------------------------------------------- #
# group: timeline
# --------------------------------------------------------------------------- #
def check_timeline(ev: dict, parsed: dict, res: Results) -> None:
    shots = _shots_map(ev)
    t = lambda n: parse_iso_z(shots[n]["ts_utc"])
    p = parsed["files"]
    save_t = {
        fn: parse_iso_z(p[fn]["properties"]["LastSavedTime"]["utc"])
        for fn in EXPECTED_SAVE_TIMESTAMPS
    }
    s0740, s_after, s_cur = save_t["GameData_0740.sav"], save_t["GameData_after_level.sav"], save_t["GameData_current.sav"]
    res.check("timeline", "save order 0740 < after_level < current", s0740 < s_after < s_cur)
    res.check("timeline", "0740 written between shot 003 and shot 004", t(3) < s0740 < t(4))
    res.check("timeline", "0740 written <1 s after Difficulty shot 003", 0 < (s0740 - t(3)).total_seconds() < 1.0, "%.3fs" % (s0740 - t(3)).total_seconds())
    confirm = parse_iso_z(ev["observations"]["difficulty_screen"]["confirm_click"]["ts_utc"])
    res.check("timeline", "0740 written 0.18 s after Difficulty Confirm click", confirm < s0740 and 0 < (s0740 - confirm).total_seconds() < 0.5, "%.3fs" % (s0740 - confirm).total_seconds())
    res.check("timeline", "after_level written between shot 106 and shot 107", t(106) < s_after < t(107))
    res.check("timeline", "after_level written 3.5 s before shot 107", 0 < (t(107) - s_after).total_seconds() < 5.0, "%.3fs" % (t(107) - s_after).total_seconds())
    res.check("timeline", "current written between shot 110 and shot 111", t(110) < s_cur < t(111))
    ok_click = parse_iso_z(ev["observations"]["level_screen"]["after_ok"]["click"]["ts_utc"])
    res.check("timeline", "current written 1.19 s after LEVEL OK click", ok_click < s_cur and 0 < (s_cur - ok_click).total_seconds() < 2.0, "%.3fs" % (s_cur - ok_click).total_seconds())
    res.check("timeline", "title shot 002 before difficulty shot 003", t(2) < t(3))
    res.check("timeline", "coins aligned: save0740=100=shot003, saves after=304=pause shot121", p["GameData_0740.sav"]["properties"]["Coins"] == 100 and ev["observations"]["difficulty_screen"]["coins"] == 100 and p["GameData_after_level.sav"]["properties"]["Coins"] == 304 and p["GameData_current.sav"]["properties"]["Coins"] == 304 and ev["observations"]["pause_menu"]["coins"] == 304 and shots[121]["sha256"] == ev["observations"]["pause_menu"]["sha256"])


# --------------------------------------------------------------------------- #
# group: bonus
# --------------------------------------------------------------------------- #
def check_challenge_bonus(ev: dict, res: Results) -> None:
    shots = _shots_map(ev)
    obs = ev["observations"]
    panels = obs.get("challenge_bonus_panels", [])
    res.check("bonus", "5 live Challenge Bonus panels", len(panels) == 5, str(len(panels)))
    res.check("bonus", "panel ids/shots exact", [(p.get("id"), p.get("shot")) for p in panels] == [(v, k) for k, v in EXPECTED_SHOT_PANELS.items()])
    distinct: dict[tuple, int] = {}
    for p in panels:
        sid = p["id"]
        n = p["shot"]
        sh = shots[n]
        res.check("bonus", "%s shot %d hash/ts match shot_index" % (sid, n), p.get("sha256") == sh["sha256"] and p.get("ts_utc") == sh["ts_utc"])
        hand = p.get("hand")
        res.check("bonus", "%s hand" % sid, hand == EXPECTED_PANEL_HANDS[n], str(hand))
        base = sum(hand)
        same = max_multiplicity(hand)
        half_up = int(base * 1.5 + 0.5)
        res.check("bonus", "%s base_score = sum(hand)" % sid, p.get("base_score") == base, "%r vs %r" % (p.get("base_score"), base))
        res.check("bonus", "%s house_special == 0" % sid, p.get("house_special") == 0)
        res.check("bonus", "%s same==2 -> type_bonus 1.5" % sid, same == 2 and p.get("type_bonus") == 1.5 and p.get("type_bonus_label") == "x1.5")
        expected = int(base * 1.5)
        res.check("bonus", "%s trunc(base*1.5) == displayed bonus" % sid, p.get("displayed_bonus") == expected, "%r vs %r" % (p.get("displayed_bonus"), expected))
        res.check("bonus", "%s displayed_text == +%d" % (sid, expected), p.get("displayed_text") == "+%d" % expected, str(p.get("displayed_text")))
        res.check("bonus", "%s is not round-half-up (%d)" % (sid, half_up), p.get("displayed_bonus") != half_up and expected != half_up)
        res.check("bonus", "%s is not the CDO placeholder +28" % sid, p.get("displayed_bonus") != 28)
        if isinstance(hand, list):
            distinct[(tuple(hand), p.get("displayed_bonus"))] = expected
    res.check("bonus", "3 distinct live hands 7->10, 23->34, 11->16", set(distinct.keys()) == {((5, 1, 1), 10), ((9, 9, 5), 34), ((5, 5, 1), 16)}, str(sorted(distinct.keys())))

    vectors = obs.get("challenge_bonus_live_vectors", [])
    res.check("bonus", "5 vector rows", len(vectors) == 5)
    for v in vectors:
        p = next((x for x in panels if x.get("id") == v.get("panel_id")), None)
        if p is None:
            res.check("bonus", "vector panel exists %r" % v.get("panel_id"), False)
            continue
        comp = recompute_deck_bonus(p["hand"], 0)
        res.check("bonus", "vector %s recompute (owner H8/U09)" % v["panel_id"],
                  v.get("formula_bonus") == comp["formula_bonus"] == v.get("observed_displayed_bonus") == p.get("displayed_bonus"))
        res.check("bonus", "vector %s components" % v["panel_id"], v.get("sum_alcohol") == comp["sum_alcohol"] and v.get("max_multiplicity") == comp["max_multiplicity"] == 2 and v.get("special_count") == 0)
        res.check("bonus", "vector %s half-truncation flagged" % v["panel_id"], v.get("truncated_fractional_half") is True and comp["round_half_up_bonus"] != comp["formula_bonus"])
        res.check("bonus", "vector %s placeholder overwritten" % v["panel_id"], v.get("cdo_placeholder_28_overwritten") is True)

    matched = obs.get("matched_coin_deltas", [])
    want_matched = [
        {"panel_shot": 25, "panel_id": "P1", "panel_bonus": 10, "before": (25, 100), "after": (32, 110), "delta": 10},
        {"panel_shot": 76, "panel_id": "P4", "panel_bonus": 16, "before": (76, 228), "after": (80, 244), "delta": 16},
    ]
    res.check("bonus", "2 matched coin deltas", len(matched) == 2, str(len(matched)))
    for m, w in zip(matched, want_matched):
        res.check("bonus", "matched delta %s exact" % w["panel_id"],
                  m.get("panel_shot") == w["panel_shot"] and m.get("panel_id") == w["panel_id"]
                  and m.get("panel_bonus") == w["panel_bonus"] and m.get("delta") == w["delta"]
                  and m.get("matches") is True
                  and m.get("coin_before") == {"shot": w["before"][0], "value": w["before"][1]}
                  and m.get("coin_after") == {"shot": w["after"][0], "value": w["after"][1]})


# --------------------------------------------------------------------------- #
# group: coins
# --------------------------------------------------------------------------- #
def check_coins(ev: dict, res: Results) -> None:
    shots = _shots_map(ev)
    tl = ev["observations"].get("coin_timeline", [])
    res.check("coins", "16 coin observations", len(tl) == 16, str(len(tl)))
    res.check("coins", "coin shots exact", [e.get("shot") for e in tl] == EXPECTED_COIN_SHOTS)
    res.check("coins", "coin values exact", [e.get("coins") for e in tl] == EXPECTED_COIN_VALUES)
    res.check("coins", "coin values non-decreasing", all(b >= a for a, b in zip(EXPECTED_COIN_VALUES, EXPECTED_COIN_VALUES[1:])))
    for e in tl:
        sh = shots[e["shot"]]
        res.check("coins", "shot %d hash/ts match shot_index" % e["shot"], e.get("sha256") == sh["sha256"] and e.get("ts_utc") == sh["ts_utc"])
        if "note" not in e or not e.get("note"):
            res.check("coins", "shot %d has note" % e["shot"], False)
    for i, e in enumerate(tl[:-1]):
        nxt = tl[i + 1]
        res.check("coins", "delta %d->%d arithmetic" % (e["shot"], nxt["shot"]), e.get("next_shot") == nxt["shot"] and e.get("delta_to_next") == nxt["coins"] - e["coins"])
        cls = e.get("delta_class")
        d = e.get("delta_to_next")
        if d == 0:
            res.check("coins", "delta %d->%d is zero-class" % (e["shot"], nxt["shot"]), cls == "zero")
        elif e["shot"] == 25:
            res.check("coins", "100->110 (+10) matches panel", d == 10 and cls == "matches_panel")
        elif e["shot"] == 76:
            res.check("coins", "228->244 (+16) matches panel", d == 16 and cls == "matches_panel")
        elif e["shot"] in (32, 44, 45):
            res.check("coins", "step +10 at %d consistent with panel" % e["shot"], d == 10 and cls == "consistent_with_panel")
        else:
            res.check("coins", "delta %d->%d unresolved with note" % (e["shot"], nxt["shot"]), cls == "unresolved" and bool(e.get("delta_note")))
    unresolved = [(e["shot"], e["next_shot"], e["delta_to_next"]) for e in tl if e.get("delta_class") == "unresolved"]
    res.check("coins", "unresolved deltas are exactly +98,+20,+40", unresolved == [(61, 75, 98), (82, 84, 20), (84, 94, 40)], str(unresolved))
    inc = sum(e.get("delta_to_next", 0) for e in tl)
    res.check("coins", "deltas sum 100 -> 304 (+204)", tl[0]["coins"] + inc == tl[-1]["coins"] == 304, str(inc))
    res.check("coins", "pause menu coin 304 == timeline last", ev["observations"]["pause_menu"]["coins"] == 304 == tl[-1]["coins"])
    res.check("coins", "difficulty screen coin 100 == timeline first", ev["observations"]["difficulty_screen"]["coins"] == 100 == tl[0]["coins"])


# --------------------------------------------------------------------------- #
# group: level
# --------------------------------------------------------------------------- #
def check_level(ev: dict, parsed: dict, res: Results) -> None:
    shots = _shots_map(ev)
    obs = ev["observations"]
    ls = obs["level_screen"]
    mid, tut, settled, after = ls["mid_animation"], ls["tutorial_overlay"], ls["settled"], ls["after_ok"]
    for name, d, n in [("mid", mid, 107), ("tutorial", tut, 108), ("settled", settled, 109), ("after_ok", after, 111)]:
        res.check("level", "%s shot %d hash/ts match" % (name, n), d.get("shot") == n and d.get("sha256") == shots[n]["sha256"] and d.get("ts_utc") == shots[n]["ts_utc"])
    res.check("level", "109 and 110 byte-identical", settled.get("sha256") == shots[110]["sha256"] and settled.get("identical_sha256") == shots[110]["sha256"] and settled.get("identical_shots") == [110])
    expected_stats = {"Max Intoxication": 15, "Starting Hand Size": 0, "Max Hand Size": 2, "Lives (number of candles)": 0}
    res.check("level", "shot 107 LEVEL 1/20, 15/30, stats, Skip, Autosave Complete",
              mid.get("level") == 1 and mid.get("max_level") == 20 and mid.get("level_text") == "LEVEL 1 /20"
              and mid.get("bar_text") == "15/30" and mid.get("bar_current") == 15 and mid.get("bar_next") == 30
              and canonical(mid.get("stats")) == canonical(expected_stats)
              and mid.get("button") == "Skip" and mid.get("toast") == "Autosave Complete")
    res.check("level", "shot 108 tutorial overlay mentions Intoxication/experience/LEVEL and OK",
              "Intoxication" in tut.get("text", "") and "experience" in tut.get("text", "") and "LEVEL" in tut.get("text", "") and tut.get("button") == "OK")
    res.check("level", "shot 109/110 LEVEL 1/20, 26/30, stats, OK",
              settled.get("level") == 1 and settled.get("max_level") == 20 and settled.get("level_text") == "LEVEL 1 /20"
              and settled.get("bar_text") == "26/30" and settled.get("bar_current") == 26 and settled.get("bar_next") == 30
              and canonical(settled.get("stats")) == canonical(expected_stats)
              and "OK" in settled.get("buttons", []))
    res.check("level", "shot 111 hub Autosave Complete after OK click", after.get("toast") == "Autosave Complete" and after.get("click", {}).get("client") == [480, 368])
    t = lambda n: parse_iso_z(shots[n]["ts_utc"])
    res.check("level", "level-screen ordering 106<107<108<109<110<OK-click<111",
              t(106) < t(107) < t(108) < t(109) < t(110) < parse_iso_z(after["click"]["ts_utc"]) < t(111))
    xp = parsed["files"]["GameData_after_level.sav"]["properties"]["TotalXP"]
    res.check("level", "TotalXP=26 saved at after_level", xp == 26 == ls["derived"].get("saved_total_xp"))
    res.check("level", "owner Normal table first boundaries 0/30/63/100", NORMAL_XP_TABLE[:4] == [0, 30, 63, 100] == ls["derived"].get("normal_cumulative_xp_reference", [])[:4])
    res.check("level", "level_for_xp(26) == 1", level_for_xp(xp) == 1 == ls["derived"].get("level_from_reference_table"))
    res.check("level", "progress 26/30 matches bar texts", level_bar_text(xp) == "26/30" and settled["bar_text"] == "26/30" and obs["pause_menu"]["bar_text"] == "26/30" and ls["derived"].get("progress_text_from_save") == "26/30")
    res.check("level", "26 does not reach next boundary (Normal 30, not Hard 33)", level_for_xp(30) == 2 and level_for_xp(29) == 1 and 26 < NORMAL_XP_TABLE[1] == 30 < HARD_XP_FIRST_BOUNDARIES[1] == 33)
    res.check("level", "107 bar value 15 is an intermediate 0<15<26", isinstance(ls["derived"].get("mid_animation_value"), int) and 0 < ls["derived"]["mid_animation_value"] < xp)
    res.check("level", "derived note disclaims per-battle XP inference", "pre-battle TotalXP is not directly observable" in str(ls["derived"].get("note", "")))

    # pause menu
    pm = obs["pause_menu"]
    res.check("level", "pause menu shot 121 hash/ts", pm.get("sha256") == shots[121]["sha256"] and pm.get("ts_utc") == shots[121]["ts_utc"])
    res.check("level", "pause menu title/coins/header/level/bar", pm.get("title") == "MENU" and pm.get("coins") == 304 and pm.get("header") == "Level 1 Round 2" and pm.get("level") == 1 and pm.get("max_level") == 20 and pm.get("level_text") == "LEVEL 1 /20" and pm.get("bar_text") == "26/30")
    res.check("level", "pause menu stats", canonical(pm.get("stats")) == canonical({"Max Intoxication": 15, "Lives (number of candles)": 0, "Starting Hand Size": 0, "Max Hand Size": 2}))
    res.check("level", "pause menu buttons", pm.get("buttons") == ["Drunken Deception", "Settings", "Title Screen", "Quit Game", "Back"])
    res.check("level", "ClearRoundIndex=1 corresponds to Round 2 hypothesis recorded", parsed["files"]["GameData_current.sav"]["properties"]["ClearRoundIndex"] == 1 and "hypothesis" in str(pm.get("note", "")).lower())

    # difficulty screen
    ds = obs["difficulty_screen"]
    res.check("level", "difficulty shot 003 hash/ts", ds.get("sha256") == shots[3]["sha256"] and ds.get("ts_utc") == shots[3]["ts_utc"])
    res.check("level", "difficulty [Straight] checked / [Strong] unchecked", [(o["label"], o["checked"]) for o in ds.get("options", [])] == [("[Straight]", True), ("[Strong]", False)])
    res.check("level", "difficulty level 1/20, 0/30, coins 100", ds.get("level") == 1 and ds.get("max_level") == 20 and ds.get("coins") == 100 and ds.get("xp_progress") == {"current": 0, "next_threshold": 30, "text": "0 /30"})
    res.check("level", "difficulty stats 15/0/0/2", canonical(ds.get("stats")) == canonical({"Max Intoxication": 15, "Lives (number of candles)": 0, "Starting Hand Size": 0, "Max Hand Size": 2}))
    res.check("level", "difficulty confirm click recorded", ds.get("confirm_click") == {"ts_utc": "2026-12-30T07:40:11.368Z", "client": [461, 425]})

    # battle meters
    bm = {m["shot"]: m for m in obs.get("battle_meters", [])}
    res.check("level", "board caps FEME 6 / YOU 15 on sampled boards", all(bm[n]["femme"]["max"] == 6 and bm[n]["you"]["max"] == 15 for n in (25, 32, 44, 61, 70, 71, 76, 84, 94, 106)))
    res.check("level", "board meters monotonic within first round: 0/0 -> 1/1 -> 2/6 -> 3/7 -> 3/11 -> 6/14", [(bm[n]["femme"]["current"], bm[n]["you"]["current"]) for n in (25, 32, 44, 61, 70, 71)] == [(0, 0), (1, 1), (2, 6), (3, 7), (3, 11), (6, 14)])
    res.check("level", "final board 94/106 FEMME 3->4 / YOU 6", (bm[94]["femme"]["current"], bm[94]["you"]["current"]) == (3, 6) and bm[106]["femme"]["current"] == 4 and bm[106]["you"]["current"] == 6)
    res.check("level", "Save SearchState.PlayerAlcohol=6 matches board YOU 6", parsed["files"]["GameData_current.sav"]["properties"]["SearchState"]["PlayerAlcohol"] == 6)


# --------------------------------------------------------------------------- #
# group: owner
# --------------------------------------------------------------------------- #
def check_owner(ev: dict, parsed: dict, res: Results) -> None:
    oc = ev.get("owner_cross_check", {})
    res.check("owner", "owner branch cited", "agent-25/p07" in str(oc.get("cited_owner_branch", "")) and "ec3fbeb" in str(oc.get("cited_owner_branch", "")))
    confirmed = oc.get("confirmed_by_live", [])
    res.check("owner", "confirmed_by_live non-empty and cites H8/U09 + H2/H1", len(confirmed) >= 4 and any("H8/U09" in str(c) for c in confirmed) and any("H2/H1" in str(c) for c in confirmed))
    discs = oc.get("discrepancies", [])
    res.check("owner", "2 live-vs-owner discrepancies", len(discs) == 2, str(len(discs)))
    by_field = {d.get("field"): d for d in discs}
    c = by_field.get("InitialCoins / starting Coins", {})
    a = by_field.get("InitialAlcoholMax / Max Intoxication", {})
    p0 = parsed["files"]["GameData_0740.sav"]["properties"]
    res.check("owner", "InitialCoins discrepancy: owner 300 vs live 100 (UI + save)", "300" in str(c.get("owner_claim", "")) and "100" in str(c.get("live_observation", "")) and p0["Coins"] == 100 and ev["observations"]["difficulty_screen"]["coins"] == 100)
    res.check("owner", "InitialAlcoholMax discrepancy: owner 14 vs live 15 (UI + save)", "14" in str(a.get("owner_claim", "")) and "15" in str(a.get("live_observation", "")) and p0["AlcoholMax"] == 15 and ev["observations"]["difficulty_screen"]["stats"]["Max Intoxication"] == 15)
    for d in discs:
        res.check("owner", "discrepancy %r has evidence list" % d.get("field"), bool(d.get("evidence")) and isinstance(d.get("evidence"), list))
    open_text = " ".join(str(x) for x in oc.get("not_covered_or_still_open", []))
    for token in ("B_RUNTIME_CAPTURE", "B_DIFFICULTY_SAVE", "B_SIGNED_ASNUMBER", "B_OVERKILL_RUNTIME", "B_COIN_END_SEMANTIC", "LP"):
        res.check("owner", "open list mentions %s" % token, token in open_text)
    res.check("owner", "open_questions non-empty", bool(ev.get("open_questions")))


# --------------------------------------------------------------------------- #
# group: anchors (+ exe)
# --------------------------------------------------------------------------- #
def check_anchor_records(ev: dict, res: Results) -> None:
    anchors = ev.get("exe_anchors", {})
    res.check("anchors", "exe identity recorded", anchors.get("exe_sha256") == "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082" and anchors.get("exe_bytes") == 151393064 and anchors.get("image_base") == "0x140000000")
    rows = anchors.get("anchors", [])
    res.check("anchors", "12 cited anchors", len(rows) == 12, str(len(rows)))
    res.check("anchors", "anchor names exact", [r.get("name") for r in rows] == EXPECTED_ANCHOR_NAMES)
    vas = [r.get("va") for r in rows]
    res.check("anchors", "anchor VAs unique and hex", len(set(vas)) == 12 and all(isinstance(v, str) and v.startswith("0x") for v in vas))
    res.check("anchors", "each anchor has 24 entry bytes", all(isinstance(r.get("entry24_hex"), str) and re.fullmatch(r"[0-9a-f]{48}", r["entry24_hex"]) for r in rows))
    res.check("anchors", "all anchors mapped in .text", all(r.get("section") == ".text" for r in rows))
    by_name = {r["name"]: r["va"] for r in rows}
    res.check("anchors", "key VAs match owner citations", by_name.get("CalcDrinkDeckBonus") == "0x144decde0" and by_name.get("MakeSignedNumberText") == "0x144e57270" and by_name.get("CalcLevelForXP") == "0x144e07fb0" and by_name.get("AddBattleXP") == "0x144e05570" and by_name.get("MainGameRule_ctor") == "0x144de7ff0")


def _pe_sections(data: bytes):
    if len(data) < 0x1000 or data[:2] != b"MZ":
        raise ValueError("not a PE file")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe : pe + 4] != b"PE\x00\x00":
        raise ValueError("missing PE signature")
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic != 0x20B:
        raise ValueError("not PE32+")
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    secs = []
    sec_off = opt + optsz
    for i in range(nsec):
        name = data[sec_off + i * 40 : sec_off + i * 40 + 8].rstrip(b"\x00").decode("latin1")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, sec_off + i * 40 + 8)
        secs.append((name, vaddr, vsize, rawptr, rawsize))
    return image_base, secs


def check_exe(ev: dict, exe_path: Path | None, res: Results) -> None:
    if exe_path is None or not Path(exe_path).is_file():
        res.skip("anchors", "exe byte verification", "shipping exe not present; anchor records checked only")
        return
    data = Path(exe_path).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    want = ev["exe_anchors"]
    res.check("anchors", "exe sha256/size", sha == want["exe_sha256"] and len(data) == want["exe_bytes"], "%s %d" % (sha[:16], len(data)))
    try:
        image_base, secs = _pe_sections(data)
    except Exception as exc:  # pragma: no cover - malformed local file
        res.check("anchors", "exe PE32+ header", False, str(exc))
        return
    res.check("anchors", "exe image base", "0x%x" % image_base == want["image_base"])
    matched = 0
    for row in want["anchors"]:
        va = int(row["va"], 16)
        rva = va - image_base
        sec_name = None
        raw = None
        for name, vaddr, vsize, rawptr, rawsize in secs:
            if vaddr <= rva < vaddr + vsize:
                sec_name = name
                off = rawptr + (rva - vaddr)
                raw = data[off : off + 24]
                break
        ok = raw is not None and raw.hex() == row["entry24_hex"] and sec_name == row["section"]
        res.check("anchors", "exe bytes %s @ %s" % (row["name"], row["va"]), ok, "%s %s" % (sec_name, raw.hex()[:24] if raw else "unmapped"))
        matched += int(ok)
    res.check("anchors", "12/12 exe anchors verified", matched == 12, str(matched))


# --------------------------------------------------------------------------- #
# group: raw (optional local artifacts)
# --------------------------------------------------------------------------- #
def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_raw(ev: dict, parsed: dict, sav_dir: Path | None, shots_dir: Path | None, res: Results) -> None:
    if sav_dir is not None and Path(sav_dir).is_dir():
        try:
            fresh = gvas.inspect_sav_dir(Path(sav_dir))
        except Exception as exc:
            res.check("raw", "re-parse raw .sav dir", False, str(exc))
            fresh = None
        if fresh is not None:
            res.check("raw", "raw .sav parse equals committed parsed JSON", canonical(fresh) == canonical(parsed))
            for fn, p in parsed["files"].items():
                raw = Path(sav_dir) / fn
                res.check("raw", "raw %s sha256/size" % fn, raw.is_file() and _sha256(raw) == p["sha256"] and raw.stat().st_size == p["bytes"])
        cb = Path(sav_dir) / "challenge_bonus_live.png"
        shots = _shots_map(ev)
        if cb.is_file():
            res.check("raw", "challenge_bonus_live.png equals shot 031 hash", _sha256(cb) == shots[31]["sha256"] and cb.stat().st_size == shots[31]["bytes"])
        else:
            res.skip("raw", "challenge_bonus_live.png", "not present next to raw saves")
    else:
        res.skip("raw", "raw .sav verification", "raw sav dir not present")

    if shots_dir is not None and Path(shots_dir).is_dir():
        bad = []
        for s in ev["shot_index"]:
            p = Path(shots_dir) / s["file"]
            if not (p.is_file() and _sha256(p) == s["sha256"] and p.stat().st_size == s["bytes"]):
                bad.append(s["n"])
        res.check("raw", "133 raw PNGs match shot_index sha256/size", not bad, str(bad[:5]))
        out_dir = Path(shots_dir).parent
        h = ev["capture"]["capture_file_hashes"]
        for name, rel in (("trace.jsonl", "trace.jsonl"), ("env.json", "env.json"), ("run_config.json", "run_config.json")):
            p = out_dir / rel
            if p.is_file():
                want = h[name]
                n_lines = len(p.read_text(encoding="utf-8-sig").splitlines()) if name == "trace.jsonl" else None
                res.check("raw", "raw %s sha256/bytes%s" % (name, "/lines" if n_lines is not None else ""),
                          _sha256(p) == want["sha256"] and p.stat().st_size == want["bytes"] and (n_lines is None or n_lines == want["lines"]))
            else:
                res.skip("raw", "raw %s" % name, "not present")
        raw_sav = out_dir.parent / "evidence"
        if raw_sav.is_dir() and sav_dir is None:
            res.skip("raw", "raw sav dir sibling", "present at %s but --sav-dir not set" % raw_sav)
    else:
        res.skip("raw", "raw shots verification", "raw shots dir not present")


def check_asset_policy(repo_root: Path | None, res: Results) -> None:
    if repo_root is None or not Path(repo_root).is_dir():
        res.skip("policy", "helper files text-only", "repo root unavailable")
        return
    allowed = {".py", ".json", ".md", ".txt"}
    found = []
    for sub in ("analysis/rev", "tools/rev", "tests/rev", "reports/helpers"):
        d = Path(repo_root) / sub
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if p.is_file() and ("p07_agent24" in p.name or "p07-agent-24" in p.name):
                found.append(p)
    res.check("policy", "helper files identified", len(found) >= 4, str([p.name for p in found]))
    bad_ext = [p.name for p in found if p.suffix.lower() not in allowed]
    res.check("policy", "helper files are text/json/py/md only (no png/sav/exe)", not bad_ext, str(bad_ext))
    big = [p.name for p in found if p.stat().st_size > 5 * 1024 * 1024]
    res.check("policy", "helper files < 5 MiB", not big, str(big))
    res.check("policy", "no raw sav/png committed under helper names", not any(p.suffix.lower() in (".sav", ".png", ".jpg", ".exe") for p in found))


# --------------------------------------------------------------------------- #
# entry points
# --------------------------------------------------------------------------- #
def run_validation(
    evidence: dict,
    parsed: dict,
    *,
    exe_path: Path | None = None,
    sav_dir: Path | None = None,
    shots_dir: Path | None = None,
    repo_root: Path | None = None,
) -> dict:
    res = Results()
    try:
        check_structure(evidence, res)
        check_saves(evidence, parsed, res)
        check_timeline(evidence, parsed, res)
        check_challenge_bonus(evidence, res)
        check_coins(evidence, res)
        check_level(evidence, parsed, res)
        check_owner(evidence, parsed, res)
        check_anchor_records(evidence, res)
        check_exe(evidence, exe_path, res)
        check_raw(evidence, parsed, sav_dir, shots_dir, res)
        check_asset_policy(repo_root, res)
    except Exception as exc:  # keep failures visible as a check instead of a traceback
        import traceback

        res.check("harness", "validator completed without exception", False, "%s: %s" % (type(exc).__name__, exc))
        res.check("harness", "traceback", False, traceback.format_exc()[-500:])
    return res.summary()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    ap.add_argument("--parsed", type=Path, default=DEFAULT_PARSED)
    ap.add_argument("--exe", type=Path, default=None, help="shipping exe path")
    ap.add_argument("--no-exe", action="store_true", help="skip exe byte verification")
    ap.add_argument("--sav-dir", type=Path, default=None, help="raw .sav dir (default if present)")
    ap.add_argument("--shots-dir", type=Path, default=None, help="raw shots dir (default if present)")
    ap.add_argument("--no-raw", action="store_true", help="skip raw artifact verification")
    ap.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    parsed = json.loads(args.parsed.read_text(encoding="utf-8"))

    if args.no_exe:
        exe_path = None
    elif args.exe is not None:
        exe_path = args.exe
    elif DEFAULT_EXE.is_file():
        exe_path = DEFAULT_EXE
    else:
        exe_path = None
    if args.no_raw:
        sav_dir = shots_dir = None
    else:
        sav_dir = args.sav_dir if args.sav_dir is not None else (DEFAULT_SAV_DIR if DEFAULT_SAV_DIR.is_dir() else None)
        shots_dir = args.shots_dir if args.shots_dir is not None else (DEFAULT_SHOTS_DIR if DEFAULT_SHOTS_DIR.is_dir() else None)

    summary = run_validation(
        evidence, parsed, exe_path=exe_path, sav_dir=sav_dir, shots_dir=shots_dir, repo_root=args.repo_root
    )
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=True))
    else:
        for group, counts in sorted(summary["groups"].items()):
            total = counts["passed"] + counts["failed"]
            print("[%-9s] %d/%d %s" % (group, counts["passed"], total, "PASS" if counts["failed"] == 0 else "FAIL"))
        for s in summary["skips"]:
            print("[skip     ] %s: %s (%s)" % (s["group"], s["name"], s["detail"]))
        for c in summary["failed_checks"]:
            print("[FAIL     ] %s/%s: %s" % (c["group"], c["name"], c["detail"] if c["detail"] else "failed"))
        print("OVERALL %s (%d checks, %d skipped)" % ("PASS" if summary["ok"] else "FAIL", summary["total"], summary["skipped"]))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
