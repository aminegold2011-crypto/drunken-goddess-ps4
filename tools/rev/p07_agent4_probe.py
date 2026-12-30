#!/usr/bin/env python3
"""Deterministic verifier for p07 agent-4 artifacts (Python stdlib only).

Verifies:
  * analysis/rev/p07_agent4_event_flow.json -- re-derived from the committed
    analysis/gameplay/extracted/event_scripts/*.json files (exact equality +
    canonical hash), plus concrete result-flow command assertions.
  * analysis/rev/p07_agent4_bp_flow.json -- canonical data hash, counts, raw
    dump source hashes (optional --raw-dump-dir), and decoded Kismet statement
    assertions for the result commands, game-over widgets and GA_MainGameState_
    BustPlayer RandomBool/LP flow.
  * analysis/rev/p07_agent4_native_anchors.json -- against the original shipping
    exe (unless --skip-exe): exe SHA-256/size/image metadata, PE exception
    directory (including chained UNWIND_INFO records of
    StatusCheckButton_HandleClicked 0x144e88f00..0x144e88fa7), function byte
    hashes, landmark bytes, direct rel32 call sites, UTF-16 name literals and
    vtable slots.

No third-party packages are required (PE parsing is implemented here with
struct). The original exe is never modified or copied into the repo.

Usage:
  python tools/rev/p07_agent4_probe.py
  python tools/rev/p07_agent4_probe.py --skip-exe
  python tools/rev/p07_agent4_probe.py --raw-dump-dir work/p07
  python tools/rev/p07_agent4_probe.py --out analysis/rev/p07_agent4_verify.json
  python tools/rev/p07_agent4_probe.py --self-test
"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ANALYSIS_DIR = REPO_ROOT / "analysis" / "rev"
EVENT_DIR = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "event_scripts"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

CANON = dict(sort_keys=True, separators=(",", ":"), ensure_ascii=True)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_BYTES = 151393064
EXE_IMAGE_BASE = 0x140000000
EXE_IMAGE_SIZE = 155049984

RAW_DUMP_SOURCES = [
    {"file": "bpdump_all.json", "bytes": 1894321,
     "sha256": "ff59c8ed173ae984b1d30e56810325f94d9946655b8e67cb089e2a9a5d9f7e50"},
    {"file": "dump_wbmaingame.json", "bytes": 12333,
     "sha256": "ee24efdb55f10eb27d4c206baffb95da4e287a36c88a7180d35227117bd8d5ae"},
]

EXPECTED_FUNCS = [
    ("ShowOverkillBonus", 0x144D8A290),
    ("HideOverkillBonus", 0x144D8A200),
    ("ShowGrowthScreen", 0x144D86F30),
    ("ShowLevelUp", 0x144D890B0),
    ("ShowGrowthScreenLeftOnly_vfunc", 0x144D872C0),
    ("GrowthScreenWidget_parent_slot_2e8", 0x144479830),
    ("GrowthScreenWidget_SetIsLevelUpOnly", 0x144E65F50),
    ("GrowthScreenWidget_SetRetryText", 0x144E65F60),
    ("ResolveRetryButtonText", 0x144E65EC0),
    ("IsLevelUpOnly_exec", 0x144D23AA0),
    ("SetupChallengeGameOver_exec", 0x144D29D10),
    ("CalcVictoryCoinReward", 0x144DED2B0),
    ("IsFamOverkill", 0x144DF26B0),
    ("AddCoin_thunk", 0x144D1B310),
    ("SetCoin_wrapper", 0x144E12810),
    ("AddCoinHelper", 0x144E12820),
    ("OverkillBonus_show_impl", 0x144E762C0),
    ("OverkillBonus_hide_impl", 0x144E76320),
    ("OverkillBonus_set_text_impl", 0x144E76380),
    ("StatusCheckButton_HandleClicked", 0x144E88F00),
    ("StatusCheckButton_OpenHandCheck", 0x144E8D6A0),
    ("StatusCheckButton_OpenStatusCheck", 0x144E8E1B0),
    ("StatusCheckButton_IsHandCheckAvailable", 0x144E8D380),
]

HANDLE_CLICKED_RANGES = [
    [0x144E88F00, 0x144E88F21],
    [0x144E88F21, 0x144E88F7C],
    [0x144E88F7C, 0x144E88FA1],
    [0x144E88FA1, 0x144E88FA7],
]
HANDLE_CLICKED_CHAIN_TARGET = [0x144E88F00, 0x144E88F21, 0x8175954]

EXPECTED_CALL_TARGETS = {
    "StatusCheckButton_HandleClicked": [
        (0x144E88F2F, 0x144DC3F20), (0x144E88F5F, 0x14141A2A0),
        (0x144E88F6C, 0x144E8D6A0), (0x144E88F8A, 0x14141A2A0),
        (0x144E88F97, 0x144E8E1B0),
    ],
    "StatusCheckButton_OpenHandCheck": [
        (0x144E8D6B8, 0x144E8A100), (0x144E8D6DD, 0x142F07690),
        (0x144E8D6F1, 0x142FAEC90), (0x144E8D70F, 0x144E8BAC0),
        (0x144E8D729, 0x144E8D0C0), (0x144E8D735, 0x144E8C8F0),
        (0x144E8D741, 0x144E8BAC0), (0x144E8D74E, 0x144E50CD0),
        (0x144E8D75A, 0x144E8BBE0), (0x144E8D77A, 0x14141A2A0),
        (0x144E8D78A, 0x144E8D7C0),
    ],
    "StatusCheckButton_OpenStatusCheck": [
        (0x144E8E1C8, 0x144E8A100), (0x144E8E1D7, 0x144E8B5C0),
        (0x144E8E1F9, 0x14141A2A0), (0x144E8E20A, 0x144E8D7C0),
    ],
    "StatusCheckButton_IsHandCheckAvailable": [
        (0x144E8D399, 0x142F07690), (0x144E8D3A9, 0x142FAEC90),
        (0x144E8D3BF, 0x144E8BAC0), (0x144E8D3D5, 0x144E8D0C0),
    ],
}

EXPECTED_VTABLES = {
    "BCS_GrowthScreenWidget": {
        "vtable_va": 0x14788A288,
        "slot_2e8": 0x144479830,  # GrowthScreenWidget_parent_slot_2e8
    },
    "BCS_ChobiCommand_ShowGrowthScreenLeftOnly": {
        "vtable_va": 0x14788A5C8,
        "slot_2e8": 0x144D872C0,  # ShowGrowthScreenLeftOnly_vfunc
    },
}
VTABLE_LOW_SLOTS = 93
VTABLE_LOW_SHA256 = "67a49139bd5fe1728f1b29cc8575e9e11267a9137ca0522ae8b22062bb014280"

BP_DETAIL_PACKAGES = {
    "BP_ChobiCommand_AddCoinBattleWin.uasset",
    "BP_ChobiCommand_HideCoinUI.uasset",
    "WB_MainGame.uasset",
    "GA_MainGameState_BustPlayer.uasset",
    "GA_MainGameState_GameOver.uasset",
    "WB_GameOver.uasset",
    "WB_Choise.uasset",
}
BP_SUMMARY_PACKAGES = {
    "GA_MainGameState_BustBartender.uasset",
    "GA_MainGameState_BustBoth.uasset",
    "WB_ChoiseHandItem_Right.uasset",
    "WB_ChoiseSimple.uasset",
    "WB_ChoiseSimpleButton.uasset",
    "WB_MainGame_HandCheckButton.uasset",
    "WB_OverkillBonus.uasset",
    "WB_GameOver_Gauge.uasset",
    "WB_GameOver_StatusUp.uasset",
}
BP_COUNTS = {"packages": 16, "detail_packages": 7, "summary_packages": 9, "statements": 875}


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canon_hash(obj) -> str:
    return sha256_hex(json.dumps(obj, **CANON).encode("utf-8"))


def decode_rel32_call(read_at, site: int) -> int:
    """Decode a direct x86-64 E8 rel32 call at VA `site` and return target VA."""
    op = read_at(site, 1)
    if op != b"\xe8":
        raise ValueError(f"expected E8 at {site:#x}, got {op.hex()}")
    rel = struct.unpack("<i", read_at(site + 1, 4))[0]
    return (site + 5 + rel) & 0xFFFFFFFFFFFFFFFF


class PEImage:
    """Minimal PE32+ image reader: sections, exception directory, VA reads."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.size = len(self.data)
        self.sha256 = sha256_hex(self.data)
        if self.data[:2] != b"MZ":
            raise ValueError("missing MZ header")
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff = e_lfanew + 4
        (self.machine, self.num_sections, _ts, _psym, _nsym,
         self.size_optional, self.characteristics) = struct.unpack_from("<HHIIIHH", self.data, coff)
        opt = coff + 20
        self.opt = opt
        if struct.unpack_from("<H", self.data, opt)[0] != 0x20B:
            raise ValueError("not PE32+")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt + 56)[0]
        self.size_of_headers = struct.unpack_from("<I", self.data, opt + 60)[0]
        self.num_rva_and_sizes = struct.unpack_from("<I", self.data, opt + 108)[0]
        self.data_dirs = []
        for i in range(self.num_rva_and_sizes):
            rva, sz = struct.unpack_from("<II", self.data, opt + 112 + i * 8)
            self.data_dirs.append((rva, sz))
        self.sections = []
        sec = opt + self.size_optional
        for i in range(self.num_sections):
            off = sec + i * 40
            name = self.data[off:off + 8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", self.data, off + 8)
            self.sections.append({
                "name": name, "vaddr": vaddr, "vsize": vsize,
                "rawptr": rawptr, "rawsize": rawsize,
                "vend": vaddr + max(vsize, rawsize),
            })
        self.exception_rva, self.exception_size = (
            self.data_dirs[3] if len(self.data_dirs) > 3 else (0, 0))
        self.pdata = {}
        self.exception_entries = 0
        self._load_pdata()

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        if rva < 0:
            raise ValueError(f"VA below image base: {va:#x}")
        for s in self.sections:
            if s["vaddr"] <= rva < s["vend"]:
                delta = rva - s["vaddr"]
                if delta >= s["rawsize"]:
                    raise ValueError(f"VA in virtual-only tail: {va:#x}")
                off = s["rawptr"] + delta
                if off < 0 or off >= self.size:
                    raise ValueError(f"VA maps beyond file: {va:#x}")
                return off
        if rva < self.size_of_headers:
            return rva
        raise ValueError(f"VA not mapped by any section: {va:#x}")

    def rva_to_off(self, rva: int) -> int:
        return self.va_to_off(self.image_base + rva)

    def read_va(self, va: int, n: int) -> bytes:
        off = self.va_to_off(va)
        if off + n > self.size:
            raise ValueError(f"read beyond EOF at {va:#x}+{n}")
        return self.data[off:off + n]

    def read_utf16z(self, va: int, max_chars: int = 200) -> str:
        chars = []
        for i in range(max_chars):
            ch = struct.unpack_from("<H", self.data, self.va_to_off(va + 2 * i))[0]
            if ch == 0:
                break
            chars.append(chr(ch))
        return "".join(chars)

    def _load_pdata(self) -> None:
        if not self.exception_rva or not self.exception_size:
            return
        if self.exception_size % 12 != 0:
            raise ValueError(f"exception directory size {self.exception_size} not multiple of 12")
        n = self.exception_size // 12
        self.exception_entries = n
        off = self.rva_to_off(self.exception_rva)
        for i in range(n):
            begin_rva, end_rva, unwind_rva = struct.unpack_from("<III", self.data, off + i * 12)
            if begin_rva == 0 and end_rva == 0:
                continue
            begin = self.image_base + begin_rva
            end = self.image_base + end_rva
            uoff = self.rva_to_off(unwind_rva)
            ubyte = self.data[uoff]
            self.pdata[begin] = {
                "begin": begin, "begin_rva": begin_rva,
                "end": end, "end_rva": end_rva,
                "unwind_rva": unwind_rva,
                "version": ubyte & 7,
                "flags": ubyte >> 3,
            }

    def chained_parent(self, unwind_rva: int):
        """Return (begin_va, end_va, unwind_rva) embedded in a CHAININFO unwind record."""
        uoff = self.rva_to_off(unwind_rva)
        code_count = self.data[uoff + 2]
        parent_off = uoff + 4 + (((code_count + 1) & ~1) * 2)
        cb, ce, cu = struct.unpack_from("<III", self.data, parent_off)
        return self.image_base + cb, self.image_base + ce, cu


class Recorder:
    def __init__(self):
        self.checks = []

    def add(self, name, failures, info, skipped=False):
        entry = {
            "name": name,
            "ok": not failures,
            "skipped": bool(skipped),
            "info": info,
            "failures": failures[:60],
        }
        self.checks.append(entry)
        return entry


# ---------------------------------------------------------------------------
# Event-flow independent re-derivation and assertions
# ---------------------------------------------------------------------------

def _compact_val(v):
    if isinstance(v, dict):
        if "Text" in v and isinstance(v["Text"], dict):
            return {"Text": v["Text"]}
        if "asset" in v and isinstance(v["asset"], str):
            return {"asset": v["asset"].split("/")[-1]}
        if "$ref" in v and len(v) <= 2:
            return {"ref": v["$ref"].split("/")[-1]}
        if "Value" in v and len(v) <= 3 and not isinstance(v["Value"], (dict, list)):
            return {"Value": v["Value"]}
        if set(v.keys()) <= {"X", "Y", "Z"}:
            return {k: round(float(x), 4) for k, x in v.items()}
        out = {}
        for k, x in v.items():
            if k == "$type":
                continue
            out[k] = _compact_val(x)
            if len(json.dumps(out, ensure_ascii=False)) > 180:
                break
        return out
    if isinstance(v, list):
        return [_compact_val(x) for x in v[:16]]
    return v


def _cmd_props(props):
    skip = ("Cases", "ThenCommands", "ElseCommands", "Commands", "Conditions",
            "ElseParams", "ThenParams")
    return {k: _compact_val(v) for k, v in props.items() if k not in skip}


class ScriptTree:
    """Independent EventScript command-tree builder (mirrors derive.py)."""

    def __init__(self, asset):
        self.a = asset
        self.objs = asset.get("objects", {})
        self.refs = []
        self.classes = {}

    def obj(self, idx):
        return self.objs.get(str(idx), {})

    def collect_assets(self, v):
        if isinstance(v, dict):
            if isinstance(v.get("asset"), str):
                p = v["asset"]
                name = p.split("/")[-1]
                if name.startswith("CS_") or "/EventScript/" in p:
                    self.refs.append(name)
            for x in v.values():
                self.collect_assets(x)
        elif isinstance(v, list):
            for x in v:
                self.collect_assets(x)

    def count_cls(self, cls):
        self.classes[cls] = self.classes.get(cls, 0) + 1

    def node(self, ref):
        if not (isinstance(ref, dict) and "$ref" in ref):
            return None
        return self.cmd(ref["$ref"].split("/")[-1])

    def cmd(self, idx):
        o = self.obj(idx)
        cls = o.get("className", "?")
        props = o.get("properties", {})
        self.count_cls(cls)
        self.collect_assets(props)
        out = {"i": idx, "cls": cls, "props": _cmd_props(props)}
        if cls == "CBS_Command_If":
            conds = []
            for c in props.get("Conditions", []):
                ci = c["$ref"].split("/")[-1]
                co = self.obj(ci)
                ccls = co.get("className", "?")
                self.count_cls(ccls)
                cprops = co.get("properties", {})
                self.collect_assets(cprops)
                conds.append({"i": ci, "cls": ccls,
                              "props": {k: _compact_val(v) for k, v in cprops.items()}})
            out["conditions"] = conds
            out["then"] = [x for x in (self.node(r) for r in props.get("ThenCommands", [])) if x]
            if props.get("ElseCommands"):
                out["else"] = [x for x in (self.node(r) for r in props.get("ElseCommands", [])) if x]
        elif cls == "CBS_Command_Switch":
            cases = []
            for c in props.get("Cases", []):
                ci = c["$ref"].split("/")[-1]
                co = self.obj(ci)
                ccls = co.get("className", "?")
                self.count_cls(ccls)
                cprops = co.get("properties", {})
                self.collect_assets(cprops)
                case = {"i": ci, "cls": ccls,
                        "props": {k: _compact_val(v) for k, v in cprops.items()
                                  if k not in ("ThenCommands", "Commands", "ElseCommands", "Conditions")}}
                sub = cprops.get("ThenCommands") or cprops.get("Commands") or []
                if sub:
                    case["then"] = [x for x in (self.node(r) for r in sub) if x]
                cases.append(case)
            out["cases"] = cases
        elif cls in ("CBS_Command_Repeat", "CBS_Command_While", "CBS_Command_Weight"):
            for key in ("Commands", "ThenCommands", "ElseCommands"):
                if props.get(key):
                    out[key.lower()] = [x for x in (self.node(r) for r in props[key]) if x]
        return out

    def run(self):
        cmds = [x for x in (self.node(r) for r in self.a["properties"].get("Commands", [])) if x]
        return {
            "name": self.a["name"],
            "exportIndex": self.a.get("exportIndex"),
            "top_commands": len(self.a["properties"].get("Commands", [])),
            "commands": cmds,
            "script_refs": sorted(set(self.refs)),
            "class_counts": dict(sorted(self.classes.items())),
        }


EVENT_RESULT_CLASSES = [
    "BP_ChobiCommand_AddCoinBattleWin_C", "BP_ChobiCommand_HideCoinUI_C",
    "BCS_ChobiCommand_ShowOverkillBonus", "BCS_ChobiCommand_HideOverkillBonus",
    "BCS_ChobiCommand_ShowGrowthScreen", "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
    "BCS_ChobiCommand_ShowLevelUp", "BCS_ChobiCommand_RetryFromSearchOnRetry",
    "BCS_ChobiCommand_RetryFromPreviousSearchOnRetry", "BCS_ChobiCommand_RetryFromLastBattleOnRetry",
    "BCS_ChobiCommand_RestartMainGame", "BCS_ChobiCommand_StartSearchMode",
    "BCS_ChobiCommand_ShowBlackBelt", "BCS_ChobiCommand_TiltBoard",
    "BCS_ChobiCommand_AchieveEnding", "BCS_ChobiCommand_ShowEnding",
    "BCS_ChobiCommand_HideEnding", "BCS_ChobiCommand_WaitNext",
    "BCS_ChobiCommand_ChangeComicImage", "BCS_ChobiCommand_PlayFamAnim",
    "BCS_ChobiCommand_SetDrunkEffectLevel", "BCS_ChobiCommand_StartComic",
    "BCS_ChobiCommand_StopBGM", "BCS_ChobiCommand_PlayBGM",
    "CBS_Command_RunScript", "CBS_Command_If", "CBS_Command_Switch",
    "CBS_Command_Jump", "CBS_Command_Wait",
]
EVENT_DETAIL_SCRIPTS = [
    "CS_Battle_Win", "CS_Battle_Draw", "CS_Battle_Lose", "CS_Battle_GameOver",
    "CS_EVENT_010_00", "CS_EVENT_020_00", "CS_EVENT_100_00", "CS_EVENT_110_00",
    "CS_EVENT_110_01", "CS_EVENT_110_03", "CS_EVENT_230_00", "CS_EVENT_GoddessFragment_00",
    "CS_EVENT_END02_00", "CS_EVENT_END03_00", "CS_EVENT_END05_00", "CS_EVENT_END06_00",
    "CS_EVENT_END07_01", "CS_EVENT_END08_00", "CS_EVENT_END09_00", "CS_EVENT_END10_00",
    "CS_EVENT_CHALLENGE_100_00", "CS_Search_StartFromLose", "CS_Search_GetKey_Gold",
    "CS_Search_GetKey_Silver",
]


def build_event_data(event_dir: Path):
    files = sorted(event_dir.glob("*.json"))
    src_info = []
    usages = {}
    ref_graph = {}
    detail = {}
    asset_index = {}
    for p in files:
        raw = p.read_bytes()
        src_info.append({"file": f"analysis/gameplay/extracted/event_scripts/{p.name}",
                         "bytes": len(raw), "sha256": sha256_hex(raw)})
        d = json.loads(raw.decode("utf-8"))
        for a in d["assets"]:
            name = a["name"]
            asset_index[name] = {
                "category": d["category"], "file": p.name,
                "exportIndex": a.get("exportIndex"),
                "objects": len(a.get("objects", {})),
                "top_commands": len(a["properties"].get("Commands", [])),
            }
            tree = ScriptTree(a).run()
            for cls, cnt in tree["class_counts"].items():
                usages.setdefault(cls, {"count": 0, "assets": []})
                usages[cls]["count"] += cnt
                usages[cls]["assets"].append(name)
            if tree["script_refs"]:
                ref_graph[name] = tree["script_refs"]
            if name in EVENT_DETAIL_SCRIPTS:
                detail[name] = tree
    cmd_usage = {c: {"count": usages.get(c, {}).get("count", 0),
                     "assets": sorted(usages.get(c, {}).get("assets", []))}
                 for c in EVENT_RESULT_CLASSES}
    return {
        "source_files": src_info,
        "asset_index": dict(sorted(asset_index.items())),
        "detail_scripts": detail,
        "command_usage": cmd_usage,
        "script_refs": dict(sorted(ref_graph.items())),
        "counts": {
            "source_files": len(src_info),
            "assets": len(asset_index),
            "detail_scripts": len(detail),
            "result_classes": len(EVENT_RESULT_CLASSES),
        },
    }


def _walk_cmds(cmds):
    for c in cmds:
        if not isinstance(c, dict):
            continue
        yield c
        for k in ("then", "else", "commands"):
            for x in _walk_cmds(c.get(k, []) or []):
                yield x
        for case in c.get("cases", []) or []:
            for x in _walk_cmds(case.get("then", []) or []):
                yield x


def _cmd_classes_at_top(tree, indexes):
    cmds = tree["commands"]
    return [(i, cmds[i]["cls"] if i < len(cmds) else None) for i in indexes]


def check_event_flow(rec: Recorder, event_dir: Path, analysis_dir: Path):
    fails = []
    info = {}

    def req(cond, msg):
        if not cond:
            fails.append(msg)

    art_path = analysis_dir / "p07_agent4_event_flow.json"
    if not art_path.is_file():
        rec.add("event_flow_rederive", [f"missing artifact {art_path.name}"], info)
        return
    art = json.loads(art_path.read_text(encoding="utf-8"))
    meta_keys = {"schema", "title", "source_dir", "derived_by", "event_data_sha256"}
    data = {k: v for k, v in art.items() if k not in meta_keys}

    req(art.get("schema") == "dgps4.p07_agent4_event_flow/1", "unexpected event schema")
    req(art.get("derived_by") == "tools/rev/p07_agent4_derive.py", "derived_by mismatch")
    req(art.get("source_dir") == "analysis/gameplay/extracted/event_scripts", "source_dir mismatch")
    recomputed_hash = canon_hash(data)
    req(art.get("event_data_sha256") == recomputed_hash,
        f"event_data_sha256 {art.get('event_data_sha256')} != data hash {recomputed_hash}")
    req(data["counts"] == {"source_files": 9, "assets": 127, "detail_scripts": 24,
                           "result_classes": 29}, f"unexpected event counts {data['counts']}")

    rebuilt = build_event_data(event_dir)
    if rebuilt != data:
        # find first differing top-level key for a helpful failure
        diff_keys = [k for k in sorted(set(rebuilt) | set(data)) if rebuilt.get(k) != data.get(k)]
        req(False, f"re-derived event data differs from artifact in keys {diff_keys}")
    req(art.get("source_files") == rebuilt["source_files"], "source_files metadata mismatch")
    for entry in rebuilt["source_files"]:
        fp = event_dir / Path(entry["file"]).name
        req(fp.is_file(), f"missing event source {fp.name}")
        if fp.is_file():
            raw = fp.read_bytes()
            req(len(raw) == entry["bytes"] and sha256_hex(raw) == entry["sha256"],
                f"source hash mismatch {fp.name}")
    req(len(list(event_dir.glob("*.json"))) == 9, "expected 9 event_scripts json files")

    detail = data["detail_scripts"]
    usage = data["command_usage"]

    def classes_of(name):
        return [c["cls"] for c in detail[name]["commands"]]

    def props_of(name, index):
        return detail[name]["commands"][index]["props"]

    req(len(classes_of("CS_Battle_Win")) == 103, "CS_Battle_Win top count")
    win_cls = classes_of("CS_Battle_Win")
    req(win_cls[26] == "BP_ChobiCommand_AddCoinBattleWin_C", "Win top[26] AddCoinBattleWin")
    req(win_cls[53] == "BP_ChobiCommand_HideCoinUI_C", "Win top[53] HideCoinUI")
    req(win_cls[54] == "BCS_ChobiCommand_HideOverkillBonus", "Win top[54] HideOverkillBonus")
    req(win_cls[60] == "BCS_ChobiCommand_ShowLevelUp", "Win top[60] ShowLevelUp")
    win_if = detail["CS_Battle_Win"]["commands"][25]
    req(win_if["cls"] == "CBS_Command_If" and
        any(c["cls"] == "BCS_ChobiCondition_FamOverkill" for c in win_if.get("conditions", [])),
        "Win top[25] FamOverkill condition")
    win_if_then = win_if.get("then", [])
    req([c["cls"] for c in win_if_then] ==
        ["BCS_ChobiCommand_TiltBoard", "BCS_ChobiCommand_ShowOverkillBonus"],
        "Win top[25].then sequence")
    req(win_if_then[1]["props"].get("Text", {}).get("key") == "SYS_05BTN_ING_070",
        "Win ShowOverkillBonus text key")

    draw_cls = classes_of("CS_Battle_Draw")
    req(draw_cls[26] == "BP_ChobiCommand_AddCoinBattleWin_C", "Draw top[26] AddCoinBattleWin")
    req(draw_cls[30] == "BP_ChobiCommand_HideCoinUI_C", "Draw top[30] HideCoinUI")
    req(usage["BCS_ChobiCommand_RestartMainGame"]["assets"] == ["CS_Battle_Draw"],
        "RestartMainGame only in CS_Battle_Draw")

    lose_result = [c for c in _walk_cmds(detail["CS_Battle_Lose"]["commands"])
                   if c["cls"] in EVENT_RESULT_CLASSES[:8]]
    req(not lose_result, "CS_Battle_Lose unexpectedly contains result commands")

    go_cls = classes_of("CS_Battle_GameOver")
    req(len(go_cls) == 19, "CS_Battle_GameOver top count")
    req(go_cls[7] == "BCS_ChobiCommand_ShowEnding", "GameOver top[7] ShowEnding")
    go_props = props_of("CS_Battle_GameOver", 7)
    req(go_props.get("Image", {}).get("Path", {}).get("asset") == "T_ENDING_000",
        "GameOver ShowEnding image T_ENDING_000")
    req(go_props.get("Heading", {}).get("key") == "END_HEADING_BAD",
        "GameOver ShowEnding heading END_HEADING_BAD")

    ev010 = classes_of("CS_EVENT_010_00")
    req(len(ev010) == 57, "CS_EVENT_010_00 top count")
    req(ev010[8] == "BP_ChobiCommand_AddCoinBattleWin_C", "EVENT_010 top[8] AddCoinBattleWin")
    req(ev010[20] == "BP_ChobiCommand_HideCoinUI_C", "EVENT_010 top[20] HideCoinUI")
    req(ev010[21] == "BCS_ChobiCommand_HideOverkillBonus", "EVENT_010 top[21] HideOverkillBonus")
    req(ev010[41] == "BP_ChobiCommand_HideCoinUI_C", "EVENT_010 top[41] HideCoinUI(2)")
    req(ev010[44] == "BCS_ChobiCommand_ShowLevelUp", "EVENT_010 top[44] ShowLevelUp")
    ev010_if = detail["CS_EVENT_010_00"]["commands"][7]
    req(ev010_if["cls"] == "CBS_Command_If", "EVENT_010 top[7] If")
    req(any(c["cls"] == "BCS_ChobiCommand_ShowOverkillBonus" and
            c["props"].get("Text", {}).get("key") == "SYS_05BTN_ING_070"
            for c in _walk_cmds(ev010_if.get("then", []))),
        "EVENT_010 top[7].then ShowOverkillBonus SYS_05BTN_ING_070")

    ev110 = classes_of("CS_EVENT_110_00")
    req(len(ev110) == 79, "CS_EVENT_110_00 top count")
    req(ev110[39] == "BCS_ChobiCommand_ShowOverkillBonus", "EVENT_110 top[39] ShowOverkillBonus")
    req(props_of("CS_EVENT_110_00", 39).get("Text", {}).get("key") == "SYS_05BTN_ING_070",
        "EVENT_110 ShowOverkillBonus text key")
    req(ev110[40] == "BP_ChobiCommand_AddCoinBattleWin_C", "EVENT_110 top[40] AddCoinBattleWin")

    ev100 = classes_of("CS_EVENT_100_00")
    req(ev100[40] == "BCS_ChobiCommand_ShowGrowthScreen", "EVENT_100 top[40] ShowGrowthScreen")
    req(props_of("CS_EVENT_100_00", 40).get("RetryText", {}).get("key") == "SYS_05BTN_END_020",
        "EVENT_100 ShowGrowthScreen retry text key")

    ch100 = classes_of("CS_EVENT_CHALLENGE_100_00")
    req(ch100[74] == "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
        "CHALLENGE_100 top[74] ShowGrowthScreenLeftOnly")
    end10 = classes_of("CS_EVENT_END10_00")
    req(end10[105] == "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
        "END10 top[105] ShowGrowthScreenLeftOnly")
    end02_growth = [c for c in _walk_cmds(detail["CS_EVENT_END02_00"]["commands"])
                    if c["cls"] == "BCS_ChobiCommand_ShowGrowthScreen"]
    req(len(end02_growth) == 1 and
        end02_growth[0]["props"].get("RetryText", {}).get("key") == "SYS_05BTN_END_020",
        "END02 ShowGrowthScreen SYS_05BTN_END_020")
    req("CS_EVENT_END03_00" in detail["CS_EVENT_END02_00"]["script_refs"],
        "END02 references END03")
    req("CS_EVENT_CHALLENGE_100_00" in detail["CS_Battle_Win"]["script_refs"],
        "Win references CHALLENGE_100")

    req(usage["BP_ChobiCommand_AddCoinBattleWin_C"] == {
        "count": 4, "assets": ["CS_Battle_Draw", "CS_Battle_Win", "CS_EVENT_010_00", "CS_EVENT_110_00"]},
        "AddCoinBattleWin usage mismatch")
    req(usage["BP_ChobiCommand_HideCoinUI_C"] == {
        "count": 6, "assets": ["CS_Battle_Draw", "CS_Battle_Win", "CS_EVENT_010_00",
                               "CS_Search_GetKey_Gold", "CS_Search_GetKey_Silver"]},
        "HideCoinUI usage mismatch")
    req(usage["BCS_ChobiCommand_ShowGrowthScreen"]["count"] == 8, "ShowGrowthScreen count")
    req(usage["BCS_ChobiCommand_ShowGrowthScreenLeftOnly"] == {
        "count": 2, "assets": ["CS_EVENT_CHALLENGE_100_00", "CS_EVENT_END10_00"]},
        "ShowGrowthScreenLeftOnly usage mismatch")
    req(usage["BCS_ChobiCommand_ShowLevelUp"] == {
        "count": 3, "assets": ["CS_Battle_Win", "CS_EVENT_010_00", "CS_Search_StartFromLose"]},
        "ShowLevelUp usage mismatch")

    info = {
        "source_files": len(rebuilt["source_files"]),
        "assets": len(rebuilt["asset_index"]),
        "detail_scripts": len(rebuilt["detail_scripts"]),
        "result_classes": len(rebuilt["command_usage"]),
        "event_data_sha256": recomputed_hash,
        "exact_rederivation": True,
    }
    rec.add("event_flow_rederive", fails, info)


# ---------------------------------------------------------------------------
# BP flow assertions
# ---------------------------------------------------------------------------

def _bp_statements(art, pkg, fn):
    return art["packages"][pkg]["functions"][fn]["statements"]


def _check_stmts(req, stmts, expectations, label):
    by_i = {s["i"]: s for s in stmts}
    for i, off, needle in expectations:
        s = by_i.get(i)
        if s is None:
            req(False, f"{label}: missing statement i={i}")
            continue
        req(s["off"] == off, f"{label}: stmt {i} offset {s['off']} != {off}")
        req(needle in s["op"], f"{label}: stmt {i}@{off} missing {needle!r}")


def check_bp_flow(rec: Recorder, analysis_dir: Path, repo_root: Path, raw_dump_dir=None):
    fails = []
    info = {}

    def req(cond, msg):
        if not cond:
            fails.append(msg)

    art_path = analysis_dir / "p07_agent4_bp_flow.json"
    if not art_path.is_file():
        rec.add("bp_flow_artifact", [f"missing artifact {art_path.name}"], info)
        return
    art = json.loads(art_path.read_text(encoding="utf-8"))
    req(art.get("schema") == "dgps4.p07_agent4_bp_flow/1", "unexpected bp schema")
    req(set(art.keys()) == {"schema", "title", "source", "bp_data_sha256", "packages", "counts"},
        f"unexpected bp top-level keys {sorted(art.keys())}")
    data = {"packages": art["packages"], "counts": art["counts"]}
    recomputed_hash = canon_hash(data)
    req(art.get("bp_data_sha256") == recomputed_hash,
        f"bp_data_sha256 {art.get('bp_data_sha256')} != data hash {recomputed_hash}")
    req(art["counts"] == BP_COUNTS, f"unexpected bp counts {art['counts']}")
    pkgs = art["packages"]
    req(set(pkgs) == BP_DETAIL_PACKAGES | BP_SUMMARY_PACKAGES, "package set mismatch")
    detail_found = {name for name, p in pkgs.items()
                    if any("statements" in f for f in p["functions"].values())}
    req(detail_found == BP_DETAIL_PACKAGES, f"detail packages mismatch {sorted(detail_found)}")
    computed_statements = sum(len(f.get("statements", []))
                              for p in pkgs.values() for f in p["functions"].values())
    req(computed_statements == 875, f"computed statements {computed_statements} != 875")
    req(sum(1 for p in pkgs.values() if p.get("exports") is not None) == 16, "exports missing")

    src = art.get("source", {})
    req(src.get("raw_dump_sources") == RAW_DUMP_SOURCES, "raw_dump_sources metadata mismatch")
    req(src.get("exe_sha256") == EXE_SHA256, "source exe_sha256 mismatch")
    req("tools/rev/p07_agent4_bpdump/" in src.get("method", ""), "source method missing bpdump tool ref")
    req("tools/rev/p07_agent4_derive.py" in src.get("method", ""), "source method missing derive ref")
    req(src.get("derived_by") == "tools/rev/p07_agent4_derive.py", "source derived_by mismatch")
    for rel in ("tools/rev/p07_agent4_bpdump/Program.cs",
                "tools/rev/p07_agent4_bpdump/BpDump.csproj",
                "tools/rev/p07_agent4_bpdump/README.md",
                "tools/rev/p07_agent4_derive.py"):
        req((repo_root / rel).is_file(), f"referenced tool file missing: {rel}")

    # ---- BP_ChobiCommand_AddCoinBattleWin ----
    pkg = "BP_ChobiCommand_AddCoinBattleWin.uasset"
    entries = pkgs[pkg]["entries"]["ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"]
    req(entries == [{"wrapper": "Execute", "entry": 182}], f"AddCoinBattleWin entries {entries}")
    req(len(pkgs[pkg]["functions"]) == 2, "AddCoinBattleWin function count")
    st = _bp_statements(art, pkg, "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin")
    req(len(st) == 18, "AddCoinBattleWin statement count")
    _check_stmts(req, st, [
        (0, 0, "PushFlow @401"),
        (1, 5, "ComputedJump(EntryPoint)"),
        (2, 15, "CALL CBS_Command.FinishExecute()"),
        (5, 56, "BCS_MainGameSubsystem.CalcVictoryCoinReward()"),
        (7, 136, "BCS_PlayerProgressSubsystem.AddCoin(CallFunc_CalcVictoryCoinReward_ReturnValue)"),
        (8, 177, "Jump @15"),
        (9, 182, "CALL CBS_Command.Execute()"),
        (11, 203, "WidgetBlueprintLibrary.GetAllWidgetsOfClass(Self, CallFunc_GetAllWidgetsOfClass_FoundWidgets, WB_MainGame_C, True)"),
        (12, 255, "KismetArrayLibrary.Array_Get(CallFunc_GetAllWidgetsOfClass_FoundWidgets, IntConst(0)"),
        (13, 310, "CALL Pop Coin UI()"),
        (14, 346, "CALL KismetSystemLibrary.Delay(Self, FloatConst(0.5)"),
        (14, 346, "SkipOffset=26"),
        (16, 401, "Return(Nothing)"),
        (17, 403, "END"),
    ], "AddCoinBattleWin")

    # ---- BP_ChobiCommand_HideCoinUI ----
    pkg = "BP_ChobiCommand_HideCoinUI.uasset"
    entries = pkgs[pkg]["entries"]["ExecuteUbergraph_BP_ChobiCommand_HideCoinUI"]
    req(entries == [{"wrapper": "Execute", "entry": 279}], f"HideCoinUI entries {entries}")
    st = _bp_statements(art, pkg, "ExecuteUbergraph_BP_ChobiCommand_HideCoinUI")
    req(len(st) == 17, "HideCoinUI statement count")
    _check_stmts(req, st, [
        (0, 0, "ComputedJump(EntryPoint)"),
        (1, 10, "CALL CBS_Command.FinishExecute()"),
        (4, 36, "WidgetBlueprintLibrary.GetAllWidgetsOfClass(Self, CallFunc_GetAllWidgetsOfClass_FoundWidgets, WB_MainGame_C, True)"),
        (8, 208, "CALL Out Coin UI()"),
        (10, 249, "CALL CBS_Command.FinishExecute()"),
        (12, 264, "CALL CBS_Command.Execute()"),
        (14, 279, "Jump @264"),
        (15, 284, "Return(Nothing)"),
        (16, 286, "END"),
    ], "HideCoinUI")

    # ---- WB_MainGame ----
    pkg = "WB_MainGame.uasset"
    ents = {(w["wrapper"], w["entry"]) for w in pkgs[pkg]["entries"]["ExecuteUbergraph_WB_MainGame"]}
    req(ents == {("Out Coin UI", 15), ("Construct", 52), ("PreConstruct", 54),
                 ("Initialize", 55), ("Pop Coin UI", 60)}, f"WB_MainGame entries {sorted(ents)}")
    req(len(pkgs[pkg]["functions"]) == 6, "WB_MainGame function count")
    req("6 functions" in pkgs[pkg].get("note", ""), "WB_MainGame note")
    st = _bp_statements(art, pkg, "ExecuteUbergraph_WB_MainGame")
    req(len(st) == 12, "WB_MainGame statement count")
    _check_stmts(req, st, [
        (0, 0, "PushFlow @97"),
        (1, 5, "ComputedJump(EntryPoint)"),
        (2, 15, "CTX[WB_Coin]: CALL End()"),
        (8, 60, "CTX[WB_Coin]: CALL Start()"),
        (10, 97, "Return(Nothing)"),
        (11, 99, "END"),
    ], "WB_MainGame")

    # ---- GA_MainGameState_BustPlayer ----
    pkg = "GA_MainGameState_BustPlayer.uasset"
    req(len(pkgs[pkg]["functions"]) == 17, "BustPlayer function count")
    req(pkgs[pkg]["structs"][0]["super"] == "BCS_MainGameStateAbility", "BustPlayer superclass")
    entries = {w["wrapper"]: w["entry"]
               for w in pkgs[pkg]["entries"]["ExecuteUbergraph_GA_MainGameState_BustPlayer"]}
    expected_entries = {
        "OnFailed_8DE477744C469914F1D5CBAECEB8B11F": 41,
        "OnAborted_8DE477744C469914F1D5CBAECEB8B11F": 61,
        "OnCompleted_8DE477744C469914F1D5CBAECEB8B11F": 305,
        "OnStarted_8DE477744C469914F1D5CBAECEB8B11F": 329,
        "OnFailed_6F6C47534C391EF16726079CE92C9E31": 349,
        "OnAborted_6F6C47534C391EF16726079CE92C9E31": 383,
        "OnCompleted_6F6C47534C391EF16726079CE92C9E31": 403,
        "OnStarted_6F6C47534C391EF16726079CE92C9E31": 427,
        "K2_ActivateAbility": 863,
        "OnPressed_Event": 2078,
        "Start CoinFlip": 3275,
        "Result": 3628,
        "Bust": 3704,
        "OnPressed_Event_0": 4112,
        "OnPressed_Event_1": 4113,
        "OnFinish_37D1A22146FBFCF2625FB7B1BE50022B": 4114,
    }
    req(entries == expected_entries, f"BustPlayer entries mismatch {entries}")
    for wrapper, entry in (("Bust", 3704), ("Result", 3628), ("Start CoinFlip", 3275)):
        wst = pkgs[pkg]["functions"][wrapper]["statements"]
        req(len(wst) == 3 and
            f"ExecuteUbergraph_GA_MainGameState_BustPlayer'(IntConst({entry}))" in wst[0]["op"],
            f"BustPlayer wrapper {wrapper} -> {entry}")
    st = _bp_statements(art, pkg, "ExecuteUbergraph_GA_MainGameState_BustPlayer")
    req(len(st) == 162, "BustPlayer statement count")
    req(st[160]["off"] == 4119 and st[161]["off"] == 4121, "BustPlayer tail offsets")
    _check_stmts(req, st, [
        (0, 0, "PushFlow @4119"),
        (1, 5, "ComputedJump(EntryPoint)"),
        (9, 100, "GiveAbilityAndActivateOnceWithEventData"),
        (9, 100, "GA_MainGameState_GameOver_C"),
        (48, 1089, "RunScriptAsync(Self, CBS_ScriptAsset'CS_EVENT_020_00'"),
        (63, 1542, "NameConst(RemainLife)"),
        (65, 1615, "RunScriptAsync(Self, CBS_ScriptAsset'CS_Battle_Lose'"),
        (78, 1988, "CALL K2_EndAbility()"),
        (110, 3070, "GA_MainGameState_ChoiseSkillItem_C"),
        (114, 3280, "PushFlow @3325"),
        (115, 3285, "CallFunc_RandomBool_ReturnValue = CALL KismetMathLibrary.RandomBool()"),
        (116, 3305, "CoinFlip Result = CallFunc_RandomBool_ReturnValue"),
        (118, 3325, "WidgetBlueprintLibrary.Create(Self, WB_CoinFlipResult_C, None)"),
        (119, 3378, "SetBoolPropertyByName(CallFunc_Create_ReturnValue_1, NameConst(IsFront), CoinFlip Result)"),
        (120, 3419, "UserWidget.AddToPlayerScreen(IntConst(0))"),
        (121, 3466, "AbilityTask_WaitDelay.WaitDelay(Self, FloatConst(2.0))"),
        (124, 3531, "EX_BindDelegate(FunctionName=OnFinish_37D1A22146FBFCF2625FB7B1BE50022B"),
        (126, 3595, "CALL GameplayTask.ReadyForActivation()"),
        (138, 3699, "Jump @3280"),
        (139, 3704, "BCS_PlayerProgressSubsystem"),
        (140, 3734, "GetLP()"),
        (141, 3784, "EqualEqual_IntInt(CallFunc_GetLP_ReturnValue_1, IntConst(0))"),
        (142, 3818, "JumpIfNot @3837"),
        (143, 3832, "Jump @567"),
        (144, 3837, "BCS_SearchModeSubsystem"),
        (145, 3867, "SearchModeSubsystem.Start(False, False)"),
        (146, 3901, "Jump @1988"),
        (147, 3906, "CALL Bust()"),
        (149, 3921, "JumpIfNot @3906 if !(CoinFlip Result)"),
        (150, 3935, "BCS_MainGameSubsystem"),
        (151, 3965, "CALL BCS_GlassPlacementHandler.Shuffle(False)"),
        (155, 4071, "RemoveFromParent()"),
        (156, 4107, "Jump @3921"),
        (159, 4114, "Jump @4071"),
        (160, 4119, "Return(Nothing)"),
        (161, 4121, "END"),
    ], "BustPlayer")

    # ---- GA_MainGameState_GameOver ----
    pkg = "GA_MainGameState_GameOver.uasset"
    req(len(pkgs[pkg]["functions"]) == 6, "GameOver ability function count")
    entries = {w["wrapper"]: w["entry"]
               for w in pkgs[pkg]["entries"]["ExecuteUbergraph_GA_MainGameState_GameOver"]}
    req(entries.get("K2_ActivateAbility") == 775, "GameOver entry K2_ActivateAbility=775")
    req(entries.get("OnFailed_8AC13DF9477DCD07D111A5ABE76AAB6B") == 489, "GameOver OnFailed=489")
    st = _bp_statements(art, pkg, "ExecuteUbergraph_GA_MainGameState_GameOver")
    req(len(st) == 32, "GameOver ability statement count")
    _check_stmts(req, st, [
        (0, 0, "ComputedJump(EntryPoint)"),
        (2, 108, "RunScriptAsync(Self, CBS_ScriptAsset'CS_Battle_GameOver'"),
        (16, 508, "WidgetBlueprintLibrary.Create(Self, WB_GameOver_C, None)"),
        (17, 561, "CALL BCS_GrowthScreenWidget.SetupChallengeGameOver()"),
        (18, 603, "bPlayFadeIn = False"),
        (19, 636, "UserWidget.AddToPlayerScreen(IntConst(0))"),
        (30, 780, "Return(Nothing)"),
        (31, 782, "END"),
    ], "GameOverAbility")

    # ---- WB_GameOver ----
    pkg = "WB_GameOver.uasset"
    req(pkgs[pkg]["structs"][0]["super"] == "BCS_GrowthScreenWidget", "WB_GameOver superclass")
    req(len(pkgs[pkg]["functions"]) == 15, "WB_GameOver function count")
    entries = {w["wrapper"]: w["entry"]
               for w in pkgs[pkg]["entries"]["ExecuteUbergraph_WB_GameOver"]}
    expected_entries = {
        "Finished_3688DF84445D0B92C70D4382005C1FFA": 1710,
        "Construct": 2338,
        "Finished_EB44AD7C4675731EB8EEC4BF1E679843": 2766,
        "Show Choise UI": 2771,
        "Add Status Up Item": 3323,
        "On Retry": 3956,
        "On Title": 4116,
        "Finished_831C0AB5426E5F91AFD42098EAB7C41C": 4276,
        "On Finish Update": 4367,
        "On LevelUp": 4455,
        "BndEvt__WB_GameOver_SkipButton_K2Node_ComponentBoundEvent_0_BCS_OnSkipRequested__DelegateSignature": 4460,
    }
    req(entries == expected_entries, f"WB_GameOver entries mismatch {entries}")
    st = _bp_statements(art, pkg, "ExecuteUbergraph_WB_GameOver")
    req(len(st) == 149, "WB_GameOver statement count")
    _check_stmts(req, st, [
        (0, 0, "PushFlow @4475"),
        (2, 15, "KismetSystemLibrary.Delay(Self, FloatConst(0.2)"),
        (2, 15, "SkipOffset=70"),
        (3, 69, "PopFlow"),
        (4, 70, "CALL Show Choise UI()"),
        (23, 710, "GetRunAlcoholConsumed()"),
        (24, 760, "AddBattleXP(CallFunc_GetRunAlcoholConsumed_ReturnValue)"),
        (25, 819, "Status Up Param = CallFunc_AddBattleXP_ReturnValue"),
        (26, 846, "CTX[WB_GameOver_Gauge]: CALL Start Update()"),
        (27, 882, "EX_BindDelegate(FunctionName=On Finish Update"),
        (29, 946, "EX_BindDelegate(FunctionName=On LevelUp"),
        (33, 1082, "BCS_SkipButton.ResetSkip()"),
        (34, 1114, "BCS_SkipButton.SetSkipAvailable(True)"),
        (46, 1466, "CALL BCS_GrowthScreenWidget.GetRetryOpenLevelOptions()"),
        (47, 1494, "OpenLevelBySoftObjectPtr"),
        (47, 1494, "LV_Sandbox_MainGame"),
        (49, 1594, "OpenLevelBySoftObjectPtr"),
        (49, 1594, "/Game/Bacchus/Maps/Boot.Boot"),
        (49, 1594, "StringConst(From=Menu?)"),
        (51, 1650, "CALL BCS_GrowthScreenWidget.IsLevelUpOnly()"),
        (52, 1670, "JumpIfNot @1695"),
        (53, 1684, "CALL BCS_GrowthScreenWidget.NotifyGrowthFinished()"),
        (55, 1695, "CALL Show Choise UI()"),
        (57, 1710, "CTX[WB Choise]: CALL Fade Out()"),
        (58, 1746, "KismetSystemLibrary.Delay(Self, FloatConst(0.6)"),
        (58, 1746, "SkipOffset=1594"),
        (96, 2771, "WidgetBlueprintLibrary.Create(Self, WB_Choise_C, None)"),
        (97, 2824, "Text(DA_LocalizeTextData_UI:SYS_05BTN_END_000)"),
        (98, 2895, "SetTextPropertyByName(CallFunc_Create_ReturnValue_1, NameConst(Text_Left)"),
        (99, 2936, "MakeLiteralText(Text(DA_LocalizeTextData_UI:SYS_05BTN_TTL_000))"),
        (100, 3017, "CALL BCS_GrowthScreenWidget.ResolveRetryButtonText("),
        (101, 3054, "SetTextPropertyByName(CallFunc_Create_ReturnValue_1, NameConst(Text_Right)"),
        (102, 3095, "SetBoolPropertyByName(CallFunc_Create_ReturnValue_1, NameConst(UseMoney), False)"),
        (103, 3128, "WB Choise = CallFunc_Create_ReturnValue_1"),
        (104, 3147, "EX_BindDelegate(FunctionName=On Title"),
        (105, 3170, "OnPressedLeftFast"),
        (106, 3211, "EX_BindDelegate(FunctionName=On Retry"),
        (107, 3234, "OnPressedRightFast"),
        (108, 3275, "UserWidget.AddToPlayerScreen(IntConst(0))"),
        (126, 3956, "WidgetAnimationPlayCallbackProxy.NewPlayAnimationProxyObject"),
        (126, 3956, "FadeOut"),
        (129, 4051, "EX_BindDelegate(FunctionName=Finished_831C0AB5426E5F91AFD42098EAB7C41C"),
        (132, 4116, "WidgetAnimationPlayCallbackProxy.NewPlayAnimationProxyObject"),
        (132, 4116, "FadeOut"),
        (135, 4211, "EX_BindDelegate(FunctionName=Finished_3688DF84445D0B92C70D4382005C1FFA"),
        (138, 4276, "CTX[WB Choise]: CALL Fade Out()"),
        (139, 4312, "KismetSystemLibrary.Delay(Self, FloatConst(0.6)"),
        (139, 4312, "SkipOffset=1222"),
        (141, 4367, "BCS_SkipButton.SetSkipAvailable(False)"),
        (142, 4400, "KismetSystemLibrary.Delay(Self, FloatConst(0.2)"),
        (142, 4400, "SkipOffset=1650"),
        (145, 4460, "CALL SkipGrowth()"),
        (147, 4475, "Return(Nothing)"),
        (148, 4477, "END"),
    ], "WB_GameOver")
    growth_name = pkgs[pkg]["functions"]["Get Display Growth Name"]["statements"]
    req(any("SYS_05BTN_MNU_020" in s["op"] for s in growth_name) and
        any("SYS_05BTN_MNU_022" in s["op"] for s in growth_name),
        "Get Display Growth Name keys SYS_05BTN_MNU_020/022")
    skip_growth = pkgs[pkg]["functions"]["SkipGrowth"]["statements"]
    req(any("CTX[WB_GameOver_Gauge]: CALL SkipToEnd()" in s["op"] for s in skip_growth),
        "SkipGrowth -> Gauge.SkipToEnd")

    # ---- WB_Choise ----
    pkg = "WB_Choise.uasset"
    req(pkgs[pkg]["structs"][0]["super"] == "BCS_HandChoiceWidget", "WB_Choise superclass")
    req(len(pkgs[pkg]["functions"]) == 34, "WB_Choise function count")
    entries = {w["wrapper"]: w["entry"]
               for w in pkgs[pkg]["entries"]["ExecuteUbergraph_WB_Choise"]}
    req(entries.get("ChobiChoiceLeft") == 5066, "WB_Choise ChobiChoiceLeft=5066")
    req(entries.get("ChobiChoiceRight") == 5091, "WB_Choise ChobiChoiceRight=5091")
    req(entries.get("Update Use Money Count") == 4264, "WB_Choise Update Use Money Count=4264")
    req(entries.get("ChobiSetChoices") == 4886, "WB_Choise ChobiSetChoices=4886")
    st = _bp_statements(art, pkg, "ExecuteUbergraph_WB_Choise")
    req(len(st) == 214, "WB_Choise statement count")
    _check_stmts(req, st, [
        (74, 2239, "PopFlowIfNot !(UseMoney)"),
        (76, 2279, "BCS_PlayerProgressSubsystem.GetCoin()"),
        (77, 2329, "Less_IntInt(CallFunc_GetCoin_ReturnValue_1, UseMoneyCount)"),
        (88, 2695, "PopFlowIfNot !(UseMoneyRight)"),
        (90, 2735, "BCS_PlayerProgressSubsystem.GetCoin()"),
        (91, 2785, "Less_IntInt(CallFunc_GetCoin_ReturnValue, UseMoneyCountRight)"),
        (149, 4264, "UseMoneyCount = K2Node_CustomEvent_UseMoneyCount"),
        (202, 5050, "UseMoney = False"),
        (204, 5066, "OnChoiceSelected__DelegateSignature"),
        (204, 5066, "IntConst(1)"),
        (206, 5091, "OnChoiceSelected__DelegateSignature"),
        (206, 5091, "IntConst(2)"),
    ], "WB_Choise")
    all_ops = [s["op"] for f in pkgs[pkg]["functions"].values() for s in f.get("statements", [])]
    for bad in ("AddCoin", "SubCoin", "SetCoin", "SpendCoin", "UseCoin("):
        req(not any(bad in op for op in all_ops),
            f"WB_Choise should not call coin mutation helper {bad!r}")

    # ---- summary packages / class stubs ----
    supers = {
        "WB_GameOver.uasset": "BCS_GrowthScreenWidget",
        "WB_Choise.uasset": "BCS_HandChoiceWidget",
        "WB_OverkillBonus.uasset": "BCS_OverkillBonusWidget",
        "WB_MainGame_HandCheckButton.uasset": "BCS_StatusCheckButton",
        "WB_ChoiseSimple.uasset": "BCS_ChoiceListWidget",
        "GA_MainGameState_BustPlayer.uasset": "BCS_MainGameStateAbility",
        "GA_MainGameState_GameOver.uasset": "BCS_MainGameStateAbility",
    }
    for name, sup in supers.items():
        req(pkgs[name]["structs"][0].get("super") == sup, f"{name} superclass != {sup}")
    for name in ("WB_OverkillBonus.uasset", "WB_MainGame_HandCheckButton.uasset",
                 "WB_ChoiseSimple.uasset"):
        req(pkgs[name]["functions"] == {}, f"{name} expected no BP functions (native super)")
        req(pkgs[name]["structs"][0].get("expr_count") == 0, f"{name} expr_count 0")
    gauge = pkgs["WB_GameOver_Gauge.uasset"]["functions"]["ExecuteUbergraph_WB_GameOver_Gauge"]
    req(gauge["expr_count"] == 134 and "statements" not in gauge,
        "WB_GameOver_Gauge summary count 134")
    status_up = pkgs["WB_GameOver_StatusUp.uasset"]["functions"]["ExecuteUbergraph_WB_GameOver_StatusUp"]
    req(status_up["expr_count"] == 30 and "statements" not in status_up,
        "WB_GameOver_StatusUp summary count 30")
    req(len(pkgs["GA_MainGameState_BustBoth.uasset"]["functions"]) == 6,
        "GA_MainGameState_BustBoth function count")
    req(len(pkgs["GA_MainGameState_BustBartender.uasset"]["functions"]) == 29,
        "GA_MainGameState_BustBartender function count")

    # ---- cross-links between BP flow and native anchors ----
    add_ops = "\n".join(s["op"] for s in _bp_statements(
        art, "BP_ChobiCommand_AddCoinBattleWin.uasset",
        "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"))
    req("CalcVictoryCoinReward" in add_ops, "BP AddCoin -> CalcVictoryCoinReward cross-link")
    wbgo_ops = "\n".join(s["op"] for s in _bp_statements(
        art, "WB_GameOver.uasset", "ExecuteUbergraph_WB_GameOver"))
    for ref in ("ResolveRetryButtonText", "IsLevelUpOnly", "NotifyGrowthFinished",
                "GetRetryOpenLevelOptions", "SetupChallengeGameOver"):
        req(ref in wbgo_ops or ref in "\n".join(
            s["op"] for s in _bp_statements(
                art, "GA_MainGameState_GameOver.uasset",
                "ExecuteUbergraph_GA_MainGameState_GameOver")),
            f"BP flow missing native cross-link {ref}")
    req(not any("statements" in f for f in pkgs["WB_GameOver_Gauge.uasset"]["functions"].values()),
        "summary package should not contain statements")

    info = {
        "packages": len(pkgs),
        "detail_packages": len(detail_found),
        "summary_packages": len(pkgs) - len(detail_found),
        "statements": computed_statements,
        "bp_data_sha256": recomputed_hash,
    }
    rec.add("bp_flow_artifact", fails, info)

    if raw_dump_dir is not None:
        rfails = []
        rinfo = {}
        rdir = Path(raw_dump_dir)
        for src in RAW_DUMP_SOURCES:
            fp = rdir / src["file"]
            if not fp.is_file():
                rfails.append(f"missing raw dump {fp}")
                continue
            raw = fp.read_bytes()
            if len(raw) != src["bytes"]:
                rfails.append(f"{src['file']} bytes {len(raw)} != {src['bytes']}")
            if sha256_hex(raw) != src["sha256"]:
                rfails.append(f"{src['file']} sha256 mismatch")
            rinfo[src["file"]] = {"bytes": len(raw), "sha256": sha256_hex(raw)}
        rec.add("bp_raw_dumps", rfails, rinfo)


# ---------------------------------------------------------------------------
# Native anchors against the original exe
# ---------------------------------------------------------------------------

def check_native_anchors(rec: Recorder, analysis_dir: Path, exe_path: Path):
    fails = []
    info = {}

    def req(cond, msg):
        if not cond:
            fails.append(msg)

    art_path = analysis_dir / "p07_agent4_native_anchors.json"
    if not art_path.is_file():
        rec.add("native_anchors", [f"missing artifact {art_path.name}"], info)
        return
    art = json.loads(art_path.read_text(encoding="utf-8"))
    req(art.get("schema") == "dgps4.p07_agent4_native_anchors/1", "unexpected native schema")
    exe_meta = art.get("exe", {})
    req(exe_meta == {"sha256": EXE_SHA256, "bytes": EXE_BYTES,
                     "image_base": EXE_IMAGE_BASE, "image_size": EXE_IMAGE_SIZE},
        f"artifact exe metadata mismatch {exe_meta}")
    if not exe_path.is_file():
        rec.add("native_anchors", [f"original exe not found: {exe_path}"], info)
        return
    try:
        pe = PEImage(exe_path)
    except Exception as exc:  # noqa: BLE001
        rec.add("native_anchors", [f"PE parse failed: {exc}"], info)
        return
    req(pe.sha256 == EXE_SHA256, f"exe sha256 {pe.sha256} != {EXE_SHA256}")
    req(pe.size == EXE_BYTES, f"exe size {pe.size} != {EXE_BYTES}")
    req(pe.image_base == EXE_IMAGE_BASE, f"image base {pe.image_base:#x}")
    req(pe.size_of_image == EXE_IMAGE_SIZE, f"image size {pe.size_of_image}")
    req(pe.machine == 0x8664, f"machine {pe.machine:#x} != 0x8664")
    req(pe.exception_entries > 100000, f"exception directory entries {pe.exception_entries}")
    if pe.sha256 != EXE_SHA256:
        rec.add("native_anchors", fails, info)
        return

    funcs = art.get("functions", [])
    req(len(funcs) == 23, f"function count {len(funcs)} != 23")
    req([(f["name"], f["va"]) for f in funcs] == EXPECTED_FUNCS,
        "function names/VAs differ from expected inventory")

    counts = {"pdata_functions": 0, "pdata_ranges": 0, "call_sites": 0,
              "landmarks": 0, "strings": 0}
    by_name = {}
    for f in funcs:
        name = f["name"]
        by_name[name] = f
        va, end, size = f["va"], f["end"], f["size"]
        req(va + size == end, f"{name}: va+size != end")
        try:
            code = pe.read_va(va, size)
        except Exception as exc:  # noqa: BLE001
            req(False, f"{name}: read code failed: {exc}")
            continue
        req(sha256_hex(code) == f["sha256"], f"{name}: code sha256 mismatch")
        ranges = f["pdata_ranges"]
        if f["pdata"]:
            counts["pdata_functions"] += 1
            counts["pdata_ranges"] += len(ranges)
            req(len(ranges) >= 1, f"{name}: pdata function with no ranges")
            req(ranges and ranges[0][0] == va, f"{name}: first range does not start at va")
            req(ranges and ranges[-1][1] == end, f"{name}: last range does not end at end")
            for i, (b, e) in enumerate(ranges):
                req(b < e, f"{name}: empty range {i}")
                if i > 0:
                    req(ranges[i - 1][1] == b, f"{name}: range {i} not contiguous")
                rec_pd = pe.pdata.get(b)
                req(rec_pd is not None, f"{name}: no pdata entry at {b:#x}")
                if rec_pd is None:
                    continue
                req(rec_pd["end"] == e,
                    f"{name}: pdata end {rec_pd['end']:#x} != {e:#x}")
                req(rec_pd["version"] == 1, f"{name}: unwind version {rec_pd['version']}")
                if i == 0:
                    req(rec_pd["flags"] & 4 == 0, f"{name}: primary pdata flagged CHAININFO")
                else:
                    req(rec_pd["flags"] == 4,
                        f"{name}: chained range {i} flags {rec_pd['flags']} != 4")
                if rec_pd["flags"] & 4:
                    try:
                        cb, ce, cu = pe.chained_parent(rec_pd["unwind_rva"])
                    except Exception as exc:  # noqa: BLE001
                        req(False, f"{name}: chained unwind parse failed: {exc}")
                    else:
                        primary = pe.pdata[ranges[0][0]]
                        req((cb, ce) == (ranges[0][0], ranges[0][1]),
                            f"{name}: chained parent {cb:#x}..{ce:#x} != primary range")
                        req(cu == primary["unwind_rva"],
                            f"{name}: chained parent unwind {cu:#x} != {primary['unwind_rva']:#x}")
            # every pdata entry beginning inside [va,end) must be a listed range start
            inside = {b for b in pe.pdata if va <= b < end}
            req(inside == {b for b, _ in ranges},
                f"{name}: pdata entries inside range differ {sorted(inside)}")
        else:
            req(ranges == [], f"{name}: non-pdata function has ranges")
            inside = [b for b in pe.pdata if va <= b < end]
            req(not inside, f"{name}: unexpected pdata entries inside non-pdata function")
            req(va not in pe.pdata, f"{name}: unexpected pdata entry at va")

        if name == "StatusCheckButton_HandleClicked":
            req(ranges == HANDLE_CLICKED_RANGES,
                f"HandleClicked ranges {ranges} != {HANDLE_CLICKED_RANGES}")
            req(size == 167, f"HandleClicked size {size} != 167")
            # pdata flags for the 4 chained ranges must be 0,4,4,4
            flags = [pe.pdata[b]["flags"] for b, _ in ranges if b in pe.pdata]
            req(flags == [0, 4, 4, 4], f"HandleClicked pdata flags {flags} != [0,4,4,4]")
            for b, _ in ranges[1:]:
                pd = pe.pdata.get(b)
                if pd and pd["flags"] & 4:
                    req(pe.chained_parent(pd["unwind_rva"]) ==
                        (HANDLE_CLICKED_CHAIN_TARGET[0], HANDLE_CLICKED_CHAIN_TARGET[1],
                         HANDLE_CLICKED_CHAIN_TARGET[2]),
                        f"HandleClicked chained unwind parent mismatch at {b:#x}")

        for lm in f["landmarks"]:
            lva, ln, lhex = lm["va"], lm["len"], lm["bytes_hex"]
            req(va <= lva < end and lva + ln <= end,
                f"{name}: landmark {lva:#x}+{ln} outside function")
            try:
                got = pe.read_va(lva, ln).hex()
            except Exception as exc:  # noqa: BLE001
                req(False, f"{name}: landmark read failed {lva:#x}: {exc}")
                continue
            req(got == lhex, f"{name}: landmark {lva:#x} bytes {got} != {lhex}")
            counts["landmarks"] += 1

        for s in f["strings"]:
            try:
                text = pe.read_utf16z(s["va"])
            except Exception as exc:  # noqa: BLE001
                req(False, f"{name}: string read failed {s['va']:#x}: {exc}")
                continue
            req(text == s["text"], f"{name}: string at {s['va']:#x} {text!r} != {s['text']!r}")
            counts["strings"] += 1

        prev_site = -1
        for cs in f["call_sites"]:
            site, target = cs["va"], cs["target"]
            counts["call_sites"] += 1
            req(site > prev_site, f"{name}: call sites not sorted at {site:#x}")
            prev_site = site
            req(va <= site < end - 4, f"{name}: call site {site:#x} outside function")
            try:
                got_target = decode_rel32_call(pe.read_va, site)
            except Exception as exc:  # noqa: BLE001
                req(False, f"{name}: call site decode failed {site:#x}: {exc}")
                continue
            req(got_target == target,
                f"{name}: call {site:#x} target {got_target:#x} != {target:#x}")
            req(pe.image_base <= target < pe.image_base + pe.size_of_image,
                f"{name}: call target {target:#x} outside image")

    for name, expected in EXPECTED_CALL_TARGETS.items():
        f = by_name.get(name)
        if not f:
            req(False, f"missing function {name} for call target check")
            continue
        got = [(cs["va"], cs["target"]) for cs in f["call_sites"]]
        req(got == expected, f"{name}: call target list mismatch {got} != {expected}")

    vt = art.get("vtables", [])
    req(len(vt) == 2, f"vtable count {len(vt)} != 2")
    vt_by_name = {v["name"]: v for v in vt}
    for name, exp in EXPECTED_VTABLES.items():
        v = vt_by_name.get(name)
        if not v:
            req(False, f"missing vtable {name}")
            continue
        req(v["vtable_va"] == exp["vtable_va"], f"{name}: vtable VA mismatch")
        req(v["slots_below_2e8"] == VTABLE_LOW_SLOTS, f"{name}: slot count mismatch")
        try:
            low = pe.read_va(v["vtable_va"], VTABLE_LOW_SLOTS * 8)
        except Exception as exc:  # noqa: BLE001
            req(False, f"{name}: vtable read failed: {exc}")
            continue
        req(sha256_hex(low) == v["slots_below_2e8_sha256"], f"{name}: slot hash mismatch")
        req(sha256_hex(low) == VTABLE_LOW_SHA256, f"{name}: slot hash != expected constant")
        for slot in (0x2D8, 0x2E0, 0x2E8, 0x2F0):
            key = f"slot_{slot:x}"
            try:
                val = struct.unpack("<Q", pe.read_va(v["vtable_va"] + slot, 8))[0]
            except Exception as exc:  # noqa: BLE001
                req(False, f"{name}: {key} read failed: {exc}")
                continue
            req(val == v[key], f"{name}: {key} {val:#x} != {v[key]:#x}")
        req(v["slot_2e8"] == exp["slot_2e8"], f"{name}: slot_2e8 mismatch")
        req(v["slot_2f0"] == 0, f"{name}: slot_2f0 expected 0")

    # Cross-links: the addresses called by BP flow land in verified native anchors
    expected_native = {name for name, _ in EXPECTED_FUNCS}
    for name in ("CalcVictoryCoinReward", "ResolveRetryButtonText", "IsLevelUpOnly_exec",
                 "SetupChallengeGameOver_exec", "ShowGrowthScreenLeftOnly_vfunc",
                 "StatusCheckButton_HandleClicked", "StatusCheckButton_OpenHandCheck",
                 "StatusCheckButton_OpenStatusCheck", "StatusCheckButton_IsHandCheckAvailable"):
        req(name in expected_native, f"cross-link anchor missing {name}")

    info = {
        "functions": len(funcs),
        "pdata_functions": counts["pdata_functions"],
        "pdata_ranges": counts["pdata_ranges"],
        "call_sites": counts["call_sites"],
        "landmarks": counts["landmarks"],
        "strings": counts["strings"],
        "vtables": len(vt),
        "exception_entries": pe.exception_entries,
        "exe_sha256": pe.sha256,
    }
    rec.add("native_anchors", fails, info)


# ---------------------------------------------------------------------------
# Self-test (no exe/repo needed)
# ---------------------------------------------------------------------------

def self_test() -> int:
    errs = []

    def check(cond, msg):
        if not cond:
            errs.append(msg)

    check(canon_hash({"b": 1, "a": 2}) == sha256_hex(b'{"a":2,"b":1}'), "canon_hash ordering")

    blob = b"\xe8\x05\x00\x00\x00\x90"

    def rd(va, n):
        off = va - 0x1000
        return blob[off:off + n]

    check(decode_rel32_call(rd, 0x1000) == 0x100A, "rel32 call decode")
    try:
        decode_rel32_call(rd, 0x1001)
        check(False, "decode_rel32_call should reject non-E8")
    except ValueError:
        pass

    asset = {
        "name": "CS_Foo",
        "exportIndex": 1,
        "properties": {"Commands": [{"$ref": "#/objects/0"}]},
        "objects": {
            "0": {"className": "CBS_Command_RunScript",
                  "properties": {"Script": {"asset": "/Game/Test/EventScript/CS_Bar"}}},
        },
    }
    tree = ScriptTree(asset).run()
    check(tree["top_commands"] == 1 and len(tree["commands"]) == 1, "synthetic tree commands")
    check(tree["commands"][0]["cls"] == "CBS_Command_RunScript", "synthetic tree class")
    check(tree["script_refs"] == ["CS_Bar"], "synthetic tree refs")
    check(tree["class_counts"] == {"CBS_Command_RunScript": 1}, "synthetic tree counts")

    check(_compact_val({"asset": "/Game/X/CS_Baz"}) == {"asset": "CS_Baz"},
          "compact_val asset basename")
    check(_compact_val({"X": 1, "Y": 2, "Z": 3}) == {"X": 1.0, "Y": 2.0, "Z": 3.0},
          "compact_val X/Y/Z rounding")

    if errs:
        for e in errs:
            print("SELF-TEST FAIL:", e)
        return 1
    print("SELF-TEST PASS (canonical hash, rel32 call decode, synthetic ScriptTree)")
    return 0


def run_probe(repo_root: Path, exe_path: Path, skip_exe=False, raw_dump_dir=None):
    rec = Recorder()
    analysis_dir = repo_root / "analysis" / "rev"
    event_dir = repo_root / "analysis" / "gameplay" / "extracted" / "event_scripts"
    check_event_flow(rec, event_dir, analysis_dir)
    check_bp_flow(rec, analysis_dir, repo_root, raw_dump_dir=raw_dump_dir)
    if skip_exe:
        rec.add("native_anchors", [], {"skipped_reason": "--skip-exe"}, skipped=True)
    else:
        check_native_anchors(rec, analysis_dir, exe_path)
    failed = sum(1 for c in rec.checks if not c["ok"])
    report = {
        "schema": "dgps4.p07_agent4_probe/1",
        "ok": failed == 0,
        "exe_checked": not skip_exe,
        "checks": rec.checks,
        "totals": {
            "checks": len(rec.checks),
            "failed": failed,
            "skipped": sum(1 for c in rec.checks if c["skipped"]),
        },
    }
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    ap.add_argument("--skip-exe", action="store_true", help="skip exe-dependent anchor checks")
    ap.add_argument("--raw-dump-dir", default=None,
                    help="optional dir with BpDump raw dumps to hash-check")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()

    report = run_probe(Path(args.repo_root), Path(args.exe),
                       skip_exe=args.skip_exe, raw_dump_dir=args.raw_dump_dir)
    for chk in report["checks"]:
        tag = "SKIP" if chk["skipped"] else ("PASS" if chk["ok"] else "FAIL")
        detail = " ".join(f"{k}={v}" for k, v in chk["info"].items())
        print(f"[{tag}] {chk['name']} {detail}".rstrip())
        for f in chk["failures"]:
            print(f"       - {f}")
    totals = report["totals"]
    print(f"[{'PASS' if report['ok'] else 'FAIL'}] checks={totals['checks']} "
          f"failed={totals['failed']} skipped={totals['skipped']} "
          f"exe_checked={'yes' if report['exe_checked'] else 'no'}")
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=1, sort_keys=False) + "\n",
                            encoding="utf-8", newline="\n")
        print(f"wrote {out_path}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
