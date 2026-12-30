#!/usr/bin/env python3
"""p06 (agent-45 helper): deterministic decoded EventScript search evidence.

Reads the committed decoded EventScript dump and search-mode data dump and
emits analysis/gameplay/p06_agent45_script_evidence.json plus
docs/gameplay/p06_agent45_decoded_script_evidence.md.  When the original
shipping executable is present (default cache path), fixed virtual-address byte
patterns are checked through a stdlib-only PE32+ mapper and the observed bytes,
file offsets and rel32 targets are recorded.  No original game file is copied.

Usage:
  python tools/gameplay/p06_agent45_scripts.py
  python tools/gameplay/p06_agent45_scripts.py --verify
  python tools/gameplay/p06_agent45_scripts.py --exe <path-to-shipping-exe>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DECODED_REL = "analysis/gameplay/event_scripts_decoded.json"
SEARCH_REL = "analysis/gameplay/search_mode.json"
OUT_JSON_REL = "analysis/gameplay/p06_agent45_script_evidence.json"
OUT_MD_REL = "docs/gameplay/p06_agent45_decoded_script_evidence.md"
GENERATOR = "tools/gameplay/p06_agent45_scripts.py"
SCHEMA = "dgps4.p06_agent45_script_evidence/1"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

# Exact shipping-exe byte checks (image base 0x140000000).  These are evidence
# patterns, not a substitute for the executable:
# (id, virtual_address, expected_hex, note, (rel32_opcode_offset, target) | None)
EXE_CHECKS: list[tuple] = [
    ("demo_build_stub", 0x144480680, "32c0c3cc", "xor al,al; ret; int3 (stub used by DemoBuild)", None),
    ("cond_DemoBuild_eval_jmp", 0x144d90f80, "e9fbf66eff", "JMP rel32 to stub => condition is constant false", (0, 5440538240)),
    ("cond_GameLevel_ctor", 0x144d91930, "40534883ec20488bd9e8c20976fc488bd0488bcbe8a705f5ff488d056877b002c6433800488903488bc3c7433c010000004883c4205bc3cc", "writes Op byte 0 at +0x38 and Value dword 1 at +0x3c", None),
    ("cond_GameLevel_eval_tail", 0x144d91a16, "448b473c8b909c0100000fb64f38488b7424384883c4205fe9cdb86fff", "loads Value edx=[rax+0x19c] level, ecx=Op, tail-jmp compare helper", (24, 5440590592)),
    ("cond_RemainLife_ctor", 0x144d92740, "40534883ec20488bd9e8b2fb75fc488bd0488bcbe897f7f4ff488d050090b002c6433800488903488bc3c7433c010000004883c4205bc3cc", "writes Op byte 0 at +0x38 and Value dword 1 at +0x3c", None),
    ("cond_RemainLife_eval_tail", 0x144d92826, "448b473c8b90440200000fb64f38488b7424384883c4205fe9bdaa6fff", "loads Value edx=[rax+0x244] remaining lives, ecx=Op, tail-jmp compare helper", (24, 5440590592)),
    ("cond_ChallengeBGMLevel_ctor", 0x144d90a20, "40534883ec20488bd9e8d21876fc488bd0488bcbe8b714f5ff488d05c844b002c6433800488903488bc3c7433c010000004883c4205bc3cc", "writes Op byte 0 at +0x38 and Value dword 1 at +0x3c", None),
    ("cond_ChallengeBGMLevel_eval_head", 0x144d90a60, "4889742410574883ec20488b01488bf1ff90700100004885c00f84a8000000488bb8280200004885ff0f849800000033", "challenge-BGM-level eval prologue", None),
    ("cond_ChallengeCanAdvance5", 0x144d90be0, "4883ec28e8975bfcff4885c07425488bc8e83a61fcff4885c07418ba05000000488bc8e86875070084c07407b0014883", "edx=5 passed to challenge can-advance helper", None),
    ("cond_ChallengeCanAdvance10", 0x144d90b70, "4883ec28e8075cfcff4885c07425488bc8e8aa61fcff4885c07418ba0a000000488bc8e8d875070084c07407b0014883", "edx=10 (0xa) passed to challenge can-advance helper", None),
    ("cmd_AdvanceChallengeRounds_ctor", 0x144d72540, "40534883ec20488bd9e8e23dfeff488d0533cdae02c7839800000005000000488903488bc34883c4205bc3cccccccccc", "writes Count dword 5 at +0x98", None),
    ("cmd_AdvanceChallengeRounds_eval", 0x144d72570, "40574883ec20488bf9e8c241feff4885c07441488bc848895c2430e8a047feff488bd84885c0741f8b9798000000488bc8e8ea8009008b9798000000448bc0488bcbe8d90f0a00488b5c243032c04883c4205f", "reads Count [rdi+0x98], calls cost lookup then advance helper", None),
    ("cmd_AddCoin_ctor", 0x144d724b0, "40534883ec20488bd9e8723efeff488d0553c4ae02c7839800000000000000488903488bc34883c4205bc3cccccccccc", "writes Amount dword 0 at +0x98", None),
    ("cmd_SetFamInRoom_ctor", 0x144d73c50, "40534883ec20488bd9e8d226feff488d052b8fb002c6839800000000488903488bc34883c4205bc3cccccccccccccccc", "writes byte bInRoom 0 at +0x98", None),
    ("cmd_SetFamInRoom_eval", 0x144d73c80, "40574883ec20488bf9e8b22afeff4885c07439488bc848895c2430e89030feff488bd84885c074170fb69798000000488bc8e8e9ed0900488bcbe841280900488b5c243032c04883c4205fc34883c4205fc3cccccccccccc", "reads byte [rdi+0x98] and calls setter", None),
    ("cmd_SetPlayerInFamRoom_ctor", 0x144d746f0, "40534883ec20488bd9e8321cfeff488d05b394b002c6839800000000488903488bc34883c4205bc3cccccccccccccccc", "writes byte bool 0 at +0x98", None),
    ("cmd_SetPlayerInFamRoom_eval", 0x144d74720, "40534883ec20488bd9e81220feff4885c0741c488bc8e88526feff4885c0740f0fb69398000000488bc8e881b90a0032c04883c4205bc3", "reads byte [rbx+0x98] and calls setter", None),
    ("cond_FamInRoom_getter", 0x144e0c520, "0fb6815c020000c3", "movzx eax,byte [rcx+0x25c]; ret", None),
    ("cmd_SetFamInRoom_setter", 0x144e12aa0, "4883ec2838915c020000742c80b91a0400000088915c020000751dc6811a04000001488d54243848", "writes [rcx+0x25c]=dl and side effects when state changes", None),
    ("cmd_SetPlayerInFamRoom_setter", 0x144e200d0, "889110020000c3cc", "mov byte [rcx+0x210],dl; ret", None),
    ("compare_helper_dispatch", 0x14448d300, "80f90577414c8d0df42cb7fb0fb6c1418b84814cd348044903c1ffe0413bd00f94c0c3413bd00f95c0c3413bd00f9cc0c3413bd00f9ec0c3413bd00f9fc0c3413bd00f9dc0c332c0c30f1f00", "dispatch Op 0..5 -> sete/setne/setl/setle/setg/setge (Equal,NotEqual,Less,LessOrEqual,Greater,GreaterOrEqual)", None),
    ("challenge_can_advance_helper", 0x144e08170, "48895c24084889742410574883ec204863da488bf9e8f68467ff84c07562488b87d00200004885c074568b882001000083f9017e4b8b979c0100003bd17541488bcfe8092d0000488bf04885c074318b979c010000488bcfe8f32c00004885c0741e488b5040486348484c8d04ca493bd0740d391a741b4883c208493bd075f332c0488b5c2430488b7424384883c4205fc38b4a0485c978e780be900000000074de8b8774020000ffc083f8017cd185db7ecd398f380200007cc5486396a800000085d27eba4863c84803cb483bca7faf488b5c2430b001488b7424384883c4205fc3", "gates: !DemoBuild, level count>1, level==count, cost>=0 flag, round index, coins>=cost, total rounds", None),
    ("advance_challenge_rounds_helper", 0x144e13590, "48895c240848896c24104889742418574883ec20418bf84863ea488bd9e8ced066ff84c00f85ed000000488b83d00200004885c00f84dd0000008b882001000083f9010f8ece0000008b939c0100003bd10f85c0000000488bcbe8d178ffff488bf04885c00f84ac00000080b890000000000f849f0000008bd5488bcbe87e70ffff3bc70f858d000000448b8b74020000448b833802000041ffc14183f9017c7685ed7e7285ff786e443bc77c69486396a800000085d27e5e4963c94803cd483bca7f53418bc02bc7418d3c29898338020000443bc07417488d4b404489442448488d5424488944244ce831f84efd8d57ff488bcbe8a6f3ffff488bcbc783dc01000000000000c683e001000000e8ed9bffffb001eb0232c0488b5c2430488b6c2438488b7424404883c4205fc3", "same gates, subtracts cost, sets round=old+1+Count, clears flags", None),
    ("advance_rounds_cost_lookup", 0x144e0a690, "40534883ec208bda8b919c010000e81d080000488bc84885c07422488b404048634948488d14c8483bc274110f1f4000391874144883c008483bc275f3b8ffffffff4883c4205bc38b40044883c4205bc3", "iterates 8-byte (count,cost) pairs at [levelDataObj+0x40]", None),
]

SCRIPT_NAMES = [
    "CS_Serach_ConfirmFinishSearch",
    "CS_Search_FamTalk_Normal",
    "CS_Search_BarDrinkTalk",
    "CS_Search_BarDrink",
    "CS_Search_DoorToBar",
    "CS_Search_FamRoomDoor",
    "CS_Search_FamRoomExit",
    "CS_Search_GetKey_Gold",
    "CS_Search_GetKey_Silver",
    "CS_Search_Tips",
    "CS_Search_Painting_Bar",
    "CS_Search_Painting_FamRoom",
    "CS_Search_Painting_Toilet",
    "CS_Search_KeyItem_Gold",
    "CS_Search_KeyItem_Silver",
    "CS_Search_KeyItem_GoddessFragment",
    "CS_Search_FamRoomDocuments",
    "CS_Search_FamRoomMemo",
    "CS_Search_DoorToToilet",
    "CS_Search_InteractSoul",
    "CS_Search_AcquireSoul",
    "CS_Search_Rabbit",
    "CS_Search_Continue",
    "CS_Search_StartFromWin",
    "CS_Search_StartFromLose",
    "CS_EVENT_060_01",
    "CS_EVENT_040_00",
    "CS_EVENT_070_00",
    "CS_EVENT_120_00",
]

AUDIT_CLASSES = [
    "BCS_ChobiCondition_GameLevel",
    "BCS_ChobiCondition_RemainLife",
    "BCS_ChobiCondition_ChallengeBGMLevel",
    "BCS_ChobiCondition_ChallengeCanAdvance5",
    "BCS_ChobiCondition_ChallengeCanAdvance10",
    "BCS_ChobiCondition_ChallengeMode",
    "BCS_ChobiCondition_DemoBuild",
    "BCS_ChobiCondition_FamInRoom",
    "BCS_ChobiCondition_BarDrinkUsed",
    "CBS_Condition_ResultIndex",
    "BCS_ChobiCommand_AdvanceChallengeRounds",
    "BCS_ChobiCommand_AddCoin",
    "BCS_ChobiCommand_SetFamInRoom",
    "BCS_ChobiCommand_SetPlayerInFamRoom",
    "BCS_ChobiCommand_SetChallengeBGMLevel",
    "BCS_ChobiCommand_SetFamRoomDocumentsRead",
    "BCS_ChobiCommand_ApproveLevelAdvance",
]

LOCALIZE_KEYS = [
    "SYS_BAR_FAMROOM_STOOL", "SYS_BAR_DISCOVERYUSAGI", "SYS_BAR_FAMROOM_DOOR",
    "SYS_BAR_FAMROOM_DOCUMENTS_READ", "SYS_BAR_FAMROOM_DOCUMENTS_CANCEL",
    "SYS_BAR_TOILET_DOOR", "SYS_DIALOGUE_99inHELL_CHOICE01",
    "SYS_DIALOGUE_99inHELL_CHOICE02", "SYS_DIALOGUE_99inHELL_CHOICE03",
    "SYS_05BTN_CHO_000", "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_020",
    "SYS_05BTN_CHO_99", "SYS_05BTN_CHO_99_LEVEL1", "SYS_05BTN_CHO_99_LEVEL2",
    "SYS_05BTN_CHO_99_LEVEL3", "SYS_05BTN_CHO_99_LEVEL4", "SYS_05BTN_CHO_99_LEVEL5",
    "SYS_00KEY_01_00", "SYS_00KEY_01_01", "SYS_00KEY_02_00", "SYS_00KEY_02_01",
    "SYS_00KEY_03_00", "SYS_00KEY_03_01", "SYS_05BTN_DRK_SOUL_000",
    "SYS_05BTN_DRK_SOUL_010", "SYS_MEMO_130_TITLE", "SYS_MEMO_130_TEXT",
    "SYS_DIALOGUE_FEMMEART_01_TITLE", "SYS_DIALOGUE_FEMMEART_02_TITLE",
    "SYS_DIALOGUE_FEMMEART_03_TITLE", "BAR_F_NEXTBATTLE_PHASE000_110",
    "BAR_F_NEXTBATTLE_PHASE000_115", "BAR_F_NEXTBATTLE_PHASE000_125",
    "BAR_F_NEXTBATTLE_PHASE000_135", "BAR_F_NEXTBATTLE_PHASE000_120",
    "BAR_F_NEXTBATTLE_PHASE000_130", "EVE_090_033", "EVE_090_036",
]

# Byte patterns inside the checked functions that prove the decoded default.
PATTERN_FACTS = [
    ("GameLevel_ctor.Op_zero", "cond_GameLevel_ctor", "c6433800",
     "mov byte [rbx+0x38],0 => serialized Op default 0 (Equal)"),
    ("GameLevel_ctor.Value_one", "cond_GameLevel_ctor", "c7433c01000000",
     "mov dword [rbx+0x3c],1 => serialized Value default 1"),
    ("GameLevel_eval.reads_level", "cond_GameLevel_eval_tail", "8b909c010000",
     "mov edx,[rax+0x19c] => compares serialized Value against current level id"),
    ("RemainLife_ctor.Op_zero", "cond_RemainLife_ctor", "c6433800",
     "Op default 0 (Equal)"),
    ("RemainLife_ctor.Value_one", "cond_RemainLife_ctor", "c7433c01000000",
     "Value default 1"),
    ("RemainLife_eval.reads_remaining_lives", "cond_RemainLife_eval_tail", "8b9044020000",
     "mov edx,[rax+0x244] => compares against remaining lives"),
    ("ChallengeBGMLevel_ctor.Op_zero", "cond_ChallengeBGMLevel_ctor", "c6433800",
     "Op default 0 (Equal)"),
    ("ChallengeBGMLevel_ctor.Value_one", "cond_ChallengeBGMLevel_ctor", "c7433c01000000",
     "Value default 1"),
    ("AdvanceChallengeRounds_ctor.Count_five", "cmd_AdvanceChallengeRounds_ctor",
     "c7839800000005000000", "mov dword [rbx+0x98],5 => Count default 5"),
    ("AddCoin_ctor.Amount_zero", "cmd_AddCoin_ctor", "c7839800000000000000",
     "mov dword [rbx+0x98],0 => Amount default 0"),
    ("SetFamInRoom_ctor.bInRoom_zero", "cmd_SetFamInRoom_ctor", "c6839800000000",
     "mov byte [rbx+0x98],0 => bInRoom default false"),
    ("SetFamInRoom_eval.reads_98", "cmd_SetFamInRoom_eval", "0fb69798000000",
     "movzx edx,byte [rdi+0x98] => passes serialized bool to setter"),
    ("SetFamInRoom_setter.writes_25c", "cmd_SetFamInRoom_setter", "88915c020000",
     "mov byte [rcx+0x25c],dl => fam_in_room state byte"),
    ("FamInRoom_getter.reads_25c", "cond_FamInRoom_getter", "0fb6815c020000",
     "movzx eax,byte [rcx+0x25c] => reads fam_in_room state byte"),
    ("SetPlayerInFamRoom_ctor.bool_zero", "cmd_SetPlayerInFamRoom_ctor", "c6839800000000",
     "mov byte [rbx+0x98],0 => bInFamRoom default false"),
    ("SetPlayerInFamRoom_eval.reads_98", "cmd_SetPlayerInFamRoom_eval", "0fb69398000000",
     "movzx edx,byte [rbx+0x98] => passes serialized bool to setter"),
    ("SetPlayerInFamRoom_setter.writes_210", "cmd_SetPlayerInFamRoom_setter",
     "889110020000", "mov byte [rcx+0x210],dl => player_in_fam_room state byte"),
    ("ChallengeCanAdvance5.arg_five", "cond_ChallengeCanAdvance5", "ba05000000",
     "mov edx,5 => rounds argument"),
    ("ChallengeCanAdvance10.arg_ten", "cond_ChallengeCanAdvance10", "ba0a000000",
     "mov edx,10 => rounds argument"),
    ("compare_helper.setle", "compare_helper_dispatch", "0f9ec0",
     "setle al => Op 3 (LessOrEqual) among sete/setne/setl/setle/setg/setge"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_pe(path: Path):
    data = path.read_bytes()
    if data[:2] != b"MZ":
        raise ValueError("not a PE file (missing MZ)")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise ValueError("not a PE file (missing PE signature)")
    nsec = struct.unpack_from("<H", data, pe_off + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
    opt = pe_off + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic != 0x20B:
        raise ValueError(f"unexpected PE optional-header magic {magic:#x}")
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    sec_off = opt + opt_size
    sections = []
    for i in range(nsec):
        o = sec_off + i * 40
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, o + 8)
        sections.append((vaddr, max(vsize, rsize), rptr, rsize))
    return data, image_base, sections


def rva_to_offset(rva: int, sections) -> int:
    for vaddr, span, rptr, rsize in sections:
        if vaddr <= rva < vaddr + span:
            delta = rva - vaddr
            if delta >= rsize:
                raise ValueError(f"rva {rva:#x} lies in uninitialized section tail")
            return rptr + delta
    raise ValueError(f"rva {rva:#x} not mapped by any section")


def check_exe(exe_path: Path) -> dict:
    rec = {
        "available": False,
        "path": str(exe_path),
        "image_base": "0x140000000",
        "all_match": None,
        "checks": [],
        "pattern_facts": [],
    }
    if not exe_path.exists():
        rec["absent_reason"] = "shipping executable not present at checked path"
        return rec
    data, image_base, sections = load_pe(exe_path)
    rec["available"] = True
    rec["size"] = len(data)
    rec["sha256"] = sha256_bytes(data)
    rec["image_base"] = hex(image_base)
    all_match = True
    by_id = {}
    for cid, va, expected_hex, note, rel in EXE_CHECKS:
        n = len(expected_hex) // 2
        try:
            off = rva_to_offset(va - image_base, sections)
            observed = data[off:off + n].hex()
        except ValueError as exc:
            observed, off = f"error: {exc}", None
        match = observed == expected_hex
        item = {
            "id": cid, "va": hex(va), "length": n,
            "file_offset": None if off is None else hex(off),
            "expected_hex": expected_hex, "observed_hex": observed,
            "match": match, "note": note,
        }
        if rel is not None and off is not None:
            rel_off, target = rel
            disp = struct.unpack_from("<i", data, off + rel_off + 1)[0]
            actual_target = va + rel_off + 5 + disp
            item["rel32_opcode_offset"] = rel_off
            item["rel32_target"] = hex(actual_target)
            item["rel32_expected"] = hex(target)
            match = match and actual_target == target
            item["match"] = match
        all_match = all_match and match
        rec["checks"].append(item)
        by_id[cid] = item
    for fid, cid, pattern, meaning in PATTERN_FACTS:
        item = by_id.get(cid)
        ok = bool(item and item["match"] and pattern in item["observed_hex"])
        pos = item["observed_hex"].find(pattern) // 2 if item and pattern in item["observed_hex"] else None
        rec["pattern_facts"].append({
            "id": fid, "check": cid, "pattern_hex": pattern,
            "byte_offset_in_check": pos, "verified": ok, "meaning": meaning,
        })
    rec["all_match"] = all_match and all(f["verified"] for f in rec["pattern_facts"])
    return rec


def clean_value(v):
    if isinstance(v, dict):
        ht = v.get("history_type")
        if ht == "StringTableEntry":
            return {"text_key": v.get("key"), "table": v.get("table_id")}
        if ht == "Base":
            return {"base_text": v.get("key"), "source": v.get("source_string")}
        if "instanced_struct" in v:
            props = v["instanced_struct"].get("properties", {})
            if list(props) == ["Path"]:
                return {"asset": props["Path"]}
            return {k: clean_value(x) for k, x in props.items()}
        if {"x", "y", "z"} <= set(v):
            return [round(float(v[k]), 4) for k in ("x", "y", "z")]
        if {"pitch", "yaw", "roll"} <= set(v):
            return [round(float(v[k]), 4) for k in ("pitch", "yaw", "roll")]
        return {k: clean_value(x) for k, x in v.items()}
    if isinstance(v, list):
        return [clean_value(x) for x in v]
    if isinstance(v, str):
        return v.split("::")[-1] if v.startswith("E") and "::" in v else v
    if isinstance(v, float):
        return round(v, 4)
    return v


def short_class(cls: str) -> str:
    for p in ("BCS_ChobiCondition_", "BCS_ChobiCommand_", "CBS_Condition_", "CBS_Command_"):
        if cls.startswith(p):
            return cls[len(p):]
    return cls


class Decoded:
    """Indexed view over event_scripts_decoded.json."""

    def __init__(self, doc: dict):
        self.doc = doc
        self.by_short = {}
        self.assets = {}
        for a in doc["assets"]:
            short = a["asset_path"].split("/")[-1]
            self.by_short[short] = a
            self.assets[a["asset_path"]] = a
        self._trees = {}

    def propdict(self, export: dict) -> dict:
        return {p["name"]: p.get("value") for p in export["properties"]}

    def export(self, short: str, idx: int) -> dict:
        a = self.by_short[short]
        ex = a["exports"]
        if ex[idx]["export_index"] != idx:
            raise AssertionError(f"{short}: export_index mismatch at {idx}")
        return ex[idx]

    def resolve(self, short: str, ref: dict) -> dict:
        return self.export(short, ref["package_index"] - 1)

    def tree(self, short: str) -> list:
        if short in self._trees:
            return self._trees[short]
        a = self.by_short[short]
        E = {e["export_index"]: e for e in a["exports"]}
        root = next(e for e in a["exports"] if e.get("is_root"))

        def cond(ref):
            ce = E[ref["package_index"] - 1]
            return {"i": ce["export_index"], "c": short_class(ce["class_name"]),
                    "props": {k: clean_value(v) for k, v in self.propdict(ce).items()}}

        def node(ref):
            idx = ref["package_index"] - 1
            e = E[idx]
            cls = e["class_name"]
            c = short_class(cls)
            p = self.propdict(e)
            out = {"i": idx, "c": c}
            if cls == "CBS_Command_If":
                out["conditions"] = [cond(r) for r in p.get("Conditions", [])]
                out["then"] = [node(r) for r in p.get("ThenCommands", [])
                               if E[r["package_index"] - 1]["class_name"] != "CBS_Command_Comment"]
                out["else"] = [node(r) for r in p.get("ElseCommands", [])
                               if E[r["package_index"] - 1]["class_name"] != "CBS_Command_Comment"]
            elif cls == "CBS_Command_Switch":
                cases = []
                for r in p.get("Cases", []):
                    ce = E[r["package_index"] - 1]
                    cp = self.propdict(ce)
                    cases.append({
                        "i": ce["export_index"], "c": "Case",
                        "conditions": [cond(x) for x in cp.get("Conditions", [])],
                        "commands": [node(x) for x in cp.get("Commands", [])
                                     if E[x["package_index"] - 1]["class_name"] != "CBS_Command_Comment"],
                    })
                out["cases"] = cases
            elif cls == "CBS_Command_Random":
                out["candidates"] = [node(r) for r in p.get("Candidates", [])]
            elif cls == "CBS_Command_Weight":
                out["commands"] = [node(r) for r in p.get("Commands", [])
                                   if E[r["package_index"] - 1]["class_name"] != "CBS_Command_Comment"]
                rest = {k: clean_value(v) for k, v in p.items() if k != "Commands"}
                if rest:
                    out["props"] = rest
            else:
                out["props"] = {k: clean_value(v) for k, v in p.items()}
            return out

        tree = [node(r) for r in self.propdict(root).get("Commands", [])
                if E[r["package_index"] - 1]["class_name"] != "CBS_Command_Comment"]
        self._trees[short] = tree
        return tree


def walk_nodes(nodes, fn):
    for n in nodes:
        fn(n)
        if n["c"] == "If":
            walk_nodes(n.get("then", []), fn)
            walk_nodes(n.get("else", []), fn)
        elif n["c"] == "Switch":
            for case in n.get("cases", []):
                walk_nodes(case.get("commands", []), fn)
        elif n["c"] == "Random":
            walk_nodes(n.get("candidates", []), fn)
        elif n["c"] == "Weight":
            walk_nodes(n.get("commands", []), fn)
        elif n["c"] == "Case":
            walk_nodes(n.get("commands", []), fn)


def find_nodes(nodes, cls: str):
    out = []
    walk_nodes(nodes, lambda n: out.append(n) if n["c"] == cls else None)
    return out


def count_nodes(nodes) -> int:
    total = 0
    def bump(_):
        nonlocal total
        total += 1
    walk_nodes(nodes, bump)
    return total


def fmt_clean(v) -> str:
    if isinstance(v, dict):
        if "text_key" in v:
            return str(v["text_key"])
        if "base_text" in v:
            return f'@base:{v["base_text"][:8]}("{v.get("source", "")}")'
        if "asset" in v:
            return str(v["asset"]).split("/")[-1].split(".")[-1]
        return "{" + ",".join(f"{k}={fmt_clean(x)}" for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "(" + ",".join(fmt_clean(x) for x in v) + ")"
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, float):
        return str(int(v)) if v == int(v) else f"{v:g}"
    return str(v)


def fmt_cond(c: dict) -> str:
    p = c["props"]
    if c["c"] == "ResultIndex" and not p:
        return "ResultIndex()"
    return f"{c['c']}({fmt_clean(p)})" if p else f"{c['c']}()"


def render_tree(tree: list) -> str:
    lines = []
    SPECIAL = ("If", "Switch", "Random", "Weight", "Case", "Label", "Jump", "RunScript", "Wait")
    def emit(n, ind):
        pre = "  " * ind
        c = n["c"]
        p = n.get("props", {})
        if c == "If":
            lines.append(f"{pre}IF {' AND '.join(fmt_cond(x) for x in n['conditions'])} [#{n['i']}]")
            if n.get("then"):
                lines.append(f"{pre}  THEN:")
                for ch in n["then"]:
                    emit(ch, ind + 2)
            if n.get("else"):
                lines.append(f"{pre}  ELSE:")
                for ch in n["else"]:
                    emit(ch, ind + 2)
            return
        if c == "Switch":
            lines.append(f"{pre}SWITCH [#{n['i']}]")
            for case in n["cases"]:
                ct = " AND ".join(fmt_cond(x) for x in case["conditions"]) or "<default>"
                lines.append(f"{pre}  CASE {ct} [#{case['i']}]")
                for ch in case["commands"]:
                    emit(ch, ind + 2)
            return
        if c == "Random":
            lines.append(f"{pre}RANDOM [#{n['i']}]")
            for ch in n["candidates"]:
                emit(ch, ind + 1)
            return
        if c == "Weight":
            lines.append(f"{pre}WEIGHT{(' ' + fmt_clean(p)) if p else ''} [#{n['i']}]")
            for ch in n["commands"]:
                emit(ch, ind + 1)
            return
        if c == "Case":
            ct = " AND ".join(fmt_cond(x) for x in n["conditions"]) or "<default>"
            lines.append(f"{pre}CASE {ct} [#{n['i']}]")
            for ch in n["commands"]:
                emit(ch, ind + 1)
            return
        if c == "Label":
            lines.append(f"{pre}LABEL {p.get('Name')} [#{n['i']}]")
            return
        if c == "Jump":
            tp = p.get("TargetPath")
            lines.append(f"{pre}JUMP label={p.get('Label')} target={fmt_clean(tp)} [#{n['i']}]")
            return
        if c == "RunScript":
            lines.append(f"{pre}RUN_SCRIPT {fmt_clean(p.get('Script'))} [#{n['i']}]")
            return
        if c == "Wait":
            lines.append(f"{pre}WAIT {fmt_clean(p.get('Seconds'))} [#{n['i']}]")
            return
        props = ",".join(f"{k}={fmt_clean(v)}" for k, v in p.items())
        lines.append(f"{pre}{c}({props}) [#{n['i']}]")
    for n in tree:
        emit(n, 0)
    return "\n".join(lines)


def script_key_audit(dec: Decoded) -> dict:
    keys = []
    inline_localized = 0
    base_texts = []
    for a in dec.doc["assets"]:
        for e in a["exports"]:
            def scan(v):
                if isinstance(v, dict):
                    if v.get("history_type") == "StringTableEntry":
                        keys.append(v.get("key"))
                        if v.get("localized_string"):
                            inline_localized += 1
                    elif v.get("history_type") == "Base":
                        base_texts.append({"asset": a["asset_path"].split("/")[-1],
                                           "export_index": e["export_index"], "class": e["class_name"],
                                           "key": v.get("key"), "source_string": v.get("source_string")})
                    else:
                        for x in v.values():
                            scan(x)
                elif isinstance(v, list):
                    for x in v:
                        scan(x)
            scan(e["properties"])
    return {
        "string_table_refs": len(keys),
        "unique_string_table_keys": len(set(keys)),
        "inline_localized_strings": inline_localized,
        "base_text_count": len(base_texts),
        "base_texts": base_texts,
    }


def run_script_audit(dec: Decoded) -> dict:
    occurrences = {}
    for a in dec.doc["assets"]:
        short = a["asset_path"].split("/")[-1]
        for e in a["exports"]:
            if e["class_name"] != "CBS_Command_RunScript":
                continue
            p = dec.propdict(e)
            path = p["Script"]["instanced_struct"]["properties"]["Path"]
            target = path.split(".")[-1].split("/")[-1]
            entry = occurrences.setdefault(target, {"target": target, "count": 0, "refs": []})
            entry["count"] += 1
            entry["refs"].append({"asset": short, "export_index": e["export_index"]})
    missing = []
    for target, entry in sorted(occurrences.items()):
        entry["present_in_decoded_dump"] = target in dec.by_short
        if target not in dec.by_short:
            missing.append(entry)
    return {"distinct_targets": len(occurrences), "total_references": sum(v["count"] for v in occurrences.values()),
            "missing_targets": missing, "targets": occurrences}


def propertyless_audit(dec: Decoded) -> dict:
    totals = Counter()
    empties = {}
    for a in dec.doc["assets"]:
        short = a["asset_path"].split("/")[-1]
        for e in a["exports"]:
            cls = e["class_name"]
            if cls not in AUDIT_CLASSES:
                continue
            totals[cls] += 1
            if not e["properties"]:
                empties.setdefault(cls, []).append({"asset": short, "export_index": e["export_index"]})
    rows = []
    for cls in AUDIT_CLASSES:
        rows.append({
            "class": cls,
            "decoded_short": short_class(cls),
            "total": totals[cls],
            "empty_property_count": len(empties.get(cls, [])),
            "empty_occurrences": empties.get(cls, []),
        })
    return {"rows": rows}


def cond_effective(c: dict) -> str:
    if c["c"] == "GameLevel":
        p = c["props"]
        return f"GameLevel=={p.get('Value', 1)} (Value {'explicit' if 'Value' in p else 'omitted->1'}, Op={p.get('Op', 'Equal')})"
    if c["c"] == "DemoBuild":
        return "DemoBuild==false (constant stub)"
    if not c["props"]:
        return f"{c['c']}()"
    return f"{c['c']}({fmt_clean(c['props'])})"


def action_record(n: dict) -> dict:
    p = n.get("props", {})
    r = {"class": n["c"], "export": n["i"]}
    if n["c"] == "Jump":
        r["label"] = p.get("Label")
        r["target_path"] = p.get("TargetPath")
    elif n["c"] == "RunScript":
        s = p.get("Script", {})
        r["script"] = str(s.get("asset", "")).split("/")[-1].split(".")[-1]
        r["props"] = p
    else:
        r["props"] = p
    return r


def choice_record(n: dict) -> dict:
    p = n.get("props", {})
    choices = [c.get("text_key") if isinstance(c, dict) else c for c in p.get("Choices", [])]
    rec = {"export": n["i"], "class": n["c"], "choices": choices,
           "widget": p.get("Widget")}
    help_ = p.get("Help")
    if help_:
        rec["help"] = help_
        rec["help_indices"] = [i for i, h in enumerate(help_) if h != "None"]
        rec["help_bar_drink_index"] = next((i for i, h in enumerate(help_) if h == "BarDrink"), None)
    return rec


def collect_classes(nodes, names) -> list:
    out = []
    def fn(n):
        if n["c"] in names:
            out.append(n)
    walk_nodes(nodes, fn)
    return out


def extract_confirm(dec: Decoded) -> dict:
    short = "CS_Serach_ConfirmFinishSearch"
    tree = dec.tree(short)
    assert len(tree) == 1 and tree[0]["c"] == "If", "ConfirmFinishSearch root shape changed"
    root = tree[0]
    stool = [n for n in root["then"] if n["c"] == "ShowBlackBelt"]
    assert len(stool) == 1
    switch = find_nodes(root["else"], "Switch")[0]
    cases = []
    for order, case in enumerate(switch["cases"]):
        conds = case["conditions"]
        actions = [action_record(n) for n in case["commands"]]
        run_scripts = [a["script"] for a in actions if a["class"] == "RunScript"]
        run = run_scripts[0] if run_scripts else None
        notes = []
        if any(c["c"] == "DemoBuild" for c in conds):
            notes.append("UNREACHABLE in shipping exe: DemoBuild is constant false "
                         "(eval 0x144d90f80 jmps to stub 0x144480680: xor al,al; ret)")
        omitted = [c for c in conds if c["c"] == "GameLevel" and "Value" not in c["props"]]
        if omitted:
            notes.append("GameLevel with omitted Value/Op: ctor 0x144d91930 writes Op=0 (Equal) "
                         "and Value=1 at 0x144d91950/0x144d9195a")
        if not conds:
            notes.append("default case: selected when all earlier cases fail (ordered first-match switch)")
        if run and run not in dec.by_short:
            notes.append("target script package is absent from the decoded dump / cooked assets")
        cases.append({
            "order": order,
            "case_export": case["i"],
            "conditions": conds,
            "condition_text": " AND ".join(fmt_cond(c) for c in case["conditions"]) or "<default>",
            "effective_condition_text": " AND ".join(cond_effective(c) for c in case["conditions"]) or "<default>",
            "actions": actions,
            "run_script": run,
            "target_missing": bool(run and run not in dec.by_short),
            "reachable": not any(c["c"] == "DemoBuild" for c in conds),
            "notes": notes,
        })
    return {
        "asset": short,
        "root_export": root["i"],
        "root_condition": [cond_effective(c) for c in root["conditions"]],
        "fam_in_room_then": [action_record(n) for n in root["then"]],
        "stool_black_belt_text_key": stool[0]["props"].get("Text", {}).get("text_key"),
        "else_non_switch_actions": [action_record(n) for n in root["else"] if n["c"] != "Switch"],
        "switch_export": switch["i"],
        "switch_evaluation": "cases evaluated in list order; all conditions in a case ANDed; first match wins; no-condition case is default",
        "cases": cases,
        "missing_targets": [c["run_script"] for c in cases if c["target_missing"]],
    }


def extract_fam_talk(dec: Decoded) -> dict:
    short = "CS_Search_FamTalk_Normal"
    tree = dec.tree(short)
    switches = collect_classes(tree, ("Switch",))
    main_sw = next(sw for sw in switches if any(
        collect_classes(c["commands"], ("WaitChoice", "WaitChoiceWithHelp")) for c in sw["cases"]))
    bgm_sw = next(sw for sw in switches if any(
        collect_classes(c["commands"], ("PlayBGM",)) for c in sw["cases"]))
    mood_sw = next(sw for sw in switches if any(
        collect_classes(c["commands"], ("SetChallengeBGMLevel",)) for c in sw["cases"]))
    randoms = collect_classes(tree, ("Random",))
    assert len(randoms) == 1
    rnd = randoms[0]
    weights = []
    random_keys = []
    for w in rnd.get("candidates", []):
        keys = []
        for d in collect_classes(w.get("commands", []), ("Dialogue",)):
            k = d.get("props", {}).get("Text", {})
            if isinstance(k, dict) and "text_key" in k:
                keys.append(k["text_key"])
        weights.append({"weight_export": w["i"], "dialogue_keys": keys})
        random_keys.extend(keys)

    def switch_cases(sw):
        out = []
        for case in sw["cases"]:
            out.append({
                "case_export": case["i"],
                "conditions": case["conditions"],
                "condition_text": " AND ".join(cond_effective(c) for c in case["conditions"]) or "<default>",
                "actions": [action_record(n) for n in case["commands"]],
            })
        return out

    branches = []
    for case in main_sw["cases"]:
        cmds = case["commands"]
        if_nodes = collect_classes(cmds, ("If",))
        choice_guard = None
        choices = []
        if if_nodes:
            gi = if_nodes[0]
            gtext = " AND ".join(cond_effective(c) for c in gi["conditions"]) or "<default>"
            choice_guard = {
                "export": gi["i"],
                "conditions": gi["conditions"],
                "condition_text": gtext,
                "then": [choice_record(n) for n in collect_classes(gi["then"], ("WaitChoice", "WaitChoiceWithHelp"))],
                "else": [choice_record(n) for n in collect_classes(gi["else"], ("WaitChoice", "WaitChoiceWithHelp"))],
            }
            choices = ([dict(x, guard_side="then", guard_condition_text=gtext) for x in choice_guard["then"]]
                       + [dict(x, guard_side="else", guard_condition_text=gtext) for x in choice_guard["else"]])
        else:
            for n in collect_classes(cmds, ("WaitChoice", "WaitChoiceWithHelp")):
                choices.append(choice_record(n))
        nested = collect_classes(cmds, ("Switch",))
        result_switch = None
        if nested:
            sw = nested[0]
            result_cases = []
            for rc in sw["cases"]:
                result_cases.append({
                    "case_export": rc["i"],
                    "conditions": rc["conditions"],
                    "condition_text": " AND ".join(cond_effective(c) for c in rc["conditions"]) or "<default>",
                    "actions": [action_record(n) for n in rc["commands"]],
                })
            result_switch = {"export": sw["i"], "cases": result_cases}
        jumps = [action_record(n) for n in collect_classes(cmds, ("Jump",))]
        branches.append({
            "case_export": case["i"],
            "conditions": case["conditions"],
            "condition_text": " AND ".join(cond_effective(c) for c in case["conditions"]) or "<default>",
            "top_level_classes": [n["c"] for n in cmds],
            "choice_guard_if": choice_guard,
            "choices": choices,
            "result_switch": result_switch,
            "jumps": jumps,
        })

    mood_choice = next(n for n in collect_classes(tree, ("WaitChoice",))
                       if any(str(c.get("text_key", "")).startswith("SYS_05BTN_CHO_99_LEVEL")
                              for c in n.get("props", {}).get("Choices", []) if isinstance(c, dict)))
    labels = [{"export": n["i"], "name": n.get("props", {}).get("Name")}
              for n in collect_classes(tree, ("Label",))]
    jumps = [action_record(n) for n in collect_classes(tree, ("Jump",))]
    advance = [action_record(n) for n in collect_classes(tree, ("AdvanceChallengeRounds",))]
    return {
        "asset": short,
        "bgm_switch": {"export": bgm_sw["i"], "cases": switch_cases(bgm_sw)},
        "random_line_pool": {
            "export": rnd["i"], "weight_count": len(weights), "dialogue_count": len(random_keys),
            "dialogue_keys": random_keys, "weights": weights,
        },
        "main_switch": {"export": main_sw["i"], "branches": branches},
        "advance_challenge_rounds": advance,
        "mood_flow": {
            "wait_choice": choice_record(mood_choice),
            "level_switch": {"export": mood_sw["i"], "cases": switch_cases(mood_sw)},
            "labels": labels,
            "jumps": jumps,
        },
    }


def extract_bar_drink_talk(dec: Decoded, search_doc: dict) -> dict:
    short = "CS_Search_BarDrinkTalk"
    tree = dec.tree(short)
    sw = next(s for s in collect_classes(tree, ("Switch",)) if len(s["cases"]) == 12)
    texts = search_doc.get("localization", {}).get("texts", {})
    by_key = {}
    for full, val in texts.items():
        by_key[full.split(":", 1)[1] if ":" in full else full] = val
    cases = []
    all_keys = []
    for ci, case in enumerate(sw["cases"]):
        keys = []
        for d in collect_classes(case["commands"], ("Dialogue",)):
            t = d.get("props", {}).get("Text", {})
            if isinstance(t, dict) and "text_key" in t:
                keys.append(t["text_key"])
        all_keys.extend(keys)
        omitted = [c["c"] for c in case["conditions"]
                   if c["c"] == "GameLevel" and "Value" not in c["props"]]
        extras = [action_record(n) for n in case["commands"] if n["c"] != "Random"]
        cases.append({
            "case_index": ci,
            "case_export": case["i"],
            "conditions": case["conditions"],
            "condition_text": " AND ".join(cond_effective(c) for c in case["conditions"]) or "<default>",
            "omitted_value_conditions": omitted,
            "random_exports": [r["i"] for r in collect_classes(case["commands"], ("Random",))],
            "dialogue_key_count": len(keys),
            "extra_commands": extras,
        })
    unique = sorted(set(all_keys))
    resolved = [k for k in unique if by_key.get(k) and (by_key[k].get("en") or by_key[k].get("ja"))]
    unresolved = [k for k in unique if k not in resolved]
    prefixes = Counter("_".join(k.split("_")[:4]) for k in all_keys)
    return {
        "asset": short,
        "switch_export": sw["i"],
        "case_count": len(cases),
        "cases": cases,
        "dialogue_ref_total": len(all_keys),
        "dialogue_key_unique": len(unique),
        "dialogue_unique_keys": unique,
        "dialogue_unique_localized": len(resolved),
        "dialogue_unique_unresolved": unresolved,
        "dialogue_prefix_counts": dict(sorted(prefixes.items())),
    }


def extract_localization(search_doc: dict) -> dict:
    texts = search_doc.get("localization", {}).get("texts", {})
    out = {}
    for key in LOCALIZE_KEYS:
        hits = [(full, val) for full, val in texts.items() if full.endswith(":" + key)]
        if not hits:
            out[key] = None
            continue
        full, val = hits[0]
        out[key] = {
            "table": full.split(":", 1)[0],
            "en": val.get("en"),
            "ja": val.get("ja"),
            "resolved": val.get("resolved"),
        }
    loc = search_doc.get("localization", {})
    return {
        "keys": out,
        "unresolved_token_count": len(loc.get("unresolved_tokens", []))
        if isinstance(loc.get("unresolved_tokens"), list) else loc.get("unresolved_tokens"),
        "languages": loc.get("languages"),
        "tables": loc.get("tables"),
    }


def build_u_matrix() -> list:
    return [
        {"id": "U01", "topic": "CanResumeSearch / SearchResumed state semantics",
         "decoded": ["CS_Search_Continue: IF CanResumeSearch() THEN ResumeSearchMode+ShowMainGameHud+IF FamInRoom HideSubLevel ELSE StartMainGame",
                     "CS_Search_StartFromLose: SearchResumed(bNegate=True) guards backup lights/fog restore and FadeIn"],
         "exe": [], "confidence": "script structure confirmed; predicate backing state not decompiled here",
         "residual": "CanResumeSearch/SearchResumed predicates owned by agent-13/owner; script call sites recorded in trees"},
        {"id": "U02", "topic": "Soul draw RNG and weight formula",
         "decoded": ["CS_Search_AcquireSoul: fixed presentation order (HideDialogueForSearch, Dialogue, PlaySE Soul_Confess, PlaySkillMovie T_PLAYER_PRAY_SOUL_A, HideSoul, PlayPlayerAnim, AcceptDialogue, ... ShowSoulResult)"],
         "exe": [], "confidence": "presentation confirmed; draw RNG not in EventScript",
         "residual": "search_mode.json soul weights / RNG owned by agent-13"},
        {"id": "U03", "topic": "Soul AppearOn omitted default / fixed spots",
         "decoded": ["Search scripts contain no soul-spawn ordering; BookPile CS_Search_Tips is a spot script only"],
         "exe": [], "confidence": "not resolved by scripts",
         "residual": "b10/owner data resolution"},
        {"id": "U04", "topic": "RequiredSoulIDs / special-drink condition semantics",
         "decoded": ["CS_Search_KeyItem_GoddessFragment shows SYS_00KEY_03_00/01; no script predicate reads RequiredSoulIDs"],
         "exe": [], "confidence": "not resolved by scripts",
         "residual": "search_mode.json data owned by agent-13/owner"},
        {"id": "U05", "topic": "Rabbit once-per-rabbit reward/memo gating",
         "decoded": ["CS_Search_Rabbit: AddCoin Amount=50 (export 1) unconditional on every execution; no 'already paid' flag in script",
                     "memo block gated by ChallengeMode(bNegate=True) AND RabbitHasMemo(): ShowBlackBelt SYS_BAR_DISCOVERYUSAGI, Wait 2.0, PlaySE Memo_Open, ShowRabbitMemo",
                     "RabbitHasMemo predicate body is not an EventScript"],
         "exe": [], "confidence": "script behavior confirmed",
         "residual": "RabbitHasMemo/once-per-rabbit lifetime owned by blueprint/data consumers (agent-2/owner)"},
        {"id": "U06", "topic": "SetFamInRoom / SetPlayerInFamRoom argumentless commands",
         "decoded": ["SetFamInRoom total 5: 3 propertyless (CS_Battle_Start 3, EVENT_090_01 17, CS_Search_FamRoomDoor 9), 2 bInRoom=true (EVENT_080_00 5, EVENT_110_01 19)",
                     "SetPlayerInFamRoom total 3: 2 propertyless (EVENT_END07_01 35, CS_Search_FamRoomExit 4), 1 bInRoom=true (EVENT_090_00 32)"],
         "exe": ["cmd_SetFamInRoom_ctor c6839800000000 -> byte [rbx+0x98]=0",
                 "cmd_SetFamInRoom_eval 0fb69798000000 -> setter 0x144e12aa0 writes [rcx+0x25c]=dl",
                 "cond_FamInRoom_getter 0fb6815c020000 reads [rcx+0x25c]",
                 "cmd_SetPlayerInFamRoom_ctor c6839800000000 -> byte [rbx+0x98]=0",
                 "cmd_SetPlayerInFamRoom_eval 0fb69398000000 -> setter 0x144e200d0 writes [rcx+0x210]=dl"],
         "confidence": "confirmed: propertyless means false",
         "residual": "none for property default; script effects captured in script trees"},
        {"id": "U07", "topic": "IMC input modifier parameters",
         "decoded": ["No IMC values embedded in search EventScripts"],
         "exe": [], "confidence": "not in EventScript", "residual": "search_mode.json input_imc_search (b10)"},
        {"id": "U08", "topic": "Targeting trace geometry / side / front",
         "decoded": ["No targeting geometry in EventScripts; spot scripts assume selection already happened"],
         "exe": [], "confidence": "not in EventScript", "residual": "search_mode interact_points / owner"},
        {"id": "U09", "topic": "Search availability counter semantics",
         "decoded": ["No reads/writes of availability counter in search EventScripts"],
         "exe": [], "confidence": "not in EventScript", "residual": "main_game_rule DA fields (agent-23/owner)"},
        {"id": "U10", "topic": "AdvanceChallengeRounds count and coin cost",
         "decoded": ["CS_Search_FamTalk_Normal: AdvanceChallengeRounds at exports 0 (no props), 1 (Count=10), 2 (no props), 3 (Count=10)",
                     "cases ChallengeCanAdvance5/10 govern whether the 5/10 options appear; localized choice labels state 5 rounds=400 coins, 10 rounds=800 coins"],
         "exe": ["cmd_AdvanceChallengeRounds_ctor c7839800000005000000 -> Count default 5",
                 "cond_ChallengeCanAdvance5 ba05000000 -> helper 0x144e08170 with edx=5",
                 "cond_ChallengeCanAdvance10 ba0a000000 -> helper with edx=10",
                 "challenge_can_advance_helper / advance_challenge_rounds_helper byte patterns captured",
                 "advance_rounds_cost_lookup 0x144e0a690 iterates (int32 count,int32 cost) pairs at [levelData+0x40]"],
         "confidence": "count default confirmed; coin prices 400/800 confirmed only by localized UI strings (cost table values not present in extracted level data)",
         "residual": "recover level-data challenge cost table pairs (Count->cost) from cooked assets if present; helper requires cost>=0 and state coins>=cost"},
        {"id": "U11", "topic": "SelfDestructTrick / EscapeSpecialSouls / CheckSkillItem",
         "decoded": ["Not referenced by search EventScripts"],
         "exe": [], "confidence": "not in EventScript", "residual": "DA_MainGameRule fields (g03/owner)"},
        {"id": "U12", "topic": "Blueprint Kismet bytecode",
         "decoded": ["Scripts call CallFunction names only (e.g. ShowCoinPanel, ShowDialogueForSearch, ShowChoiseWidget); bodies are BP"],
         "exe": [], "confidence": "call sites confirmed; BP handled by agent-2 (BP_InteractObjectReward)",
         "residual": "see reports/helpers/p06-agent-2.md branch"},
        {"id": "U13", "topic": "Data_PlayerSearch float payload",
         "decoded": ["No Data_PlayerSearch values in EventScripts"],
         "exe": [], "confidence": "not in EventScript",
         "residual": "raw payload 280.0f/1.5f and move/camera IDs handled by agent-23"},
        {"id": "U14", "topic": "Missing CS_EVENT_060_00 and T_SRS_G_NoGradient",
         "decoded": ["CS_Serach_ConfirmFinishSearch case export 44 (DemoBuild AND HasKey KEY_GOLD) is sole reference to CS_EVENT_060_00; package absent from 126 decoded assets",
                     "EVENT_070_00 export 43 runs CS_EVENT_060_01 (present, decoded in this evidence)",
                     "CS_Search_GetKey_Gold: DemoBuild branch selects T_PRERENDER_CRIME else T_PRERENDER_PUNISHMENT; shipped DemoBuild=false => PUNISHMENT"],
         "exe": ["DemoBuild eval jmp 0x144d90f80 -> stub 0x144480680 (32 c0 c3: xor al,al; ret) => always false; case 44 unreachable"],
         "confidence": "confirmed", "residual": "T_SRS_G_NoGradient missing material reference recorded by b10; not exe-resolved"},
        {"id": "U15", "topic": "Level 3 bRequireScriptApproval gate",
         "decoded": ["ApproveLevelAdvance appears exactly once: CS_EVENT_220_00 export 0, propertyless (no props)"],
         "exe": [], "confidence": "script trigger location confirmed",
         "residual": "DA level-table bRequireScriptApproval flag / owner"},
        {"id": "U16", "topic": "Unresolved Base FText placeholders",
         "decoded": ["Exactly one Base text across 126 decoded scripts: CS_Search_BarDrink export 31 SetGlassLabel key c4ca4238... source_string '1'"],
         "exe": [], "confidence": "confirmed count", "residual": "Base FText remains raw hash/source; not replaceable from localization tables"},
        {"id": "U17", "topic": "ResultIndex and propertyless condition defaults",
         "decoded": ["GameLevel propertyless occurrences: 2 total (CS_Serach_ConfirmFinishSearch 12, CS_Search_BarDrinkTalk 843)",
                     "RemainLife propertyless occurrences: 2 total (CS_Battle_Lose 25, CS_Search_DoorToBar 44)",
                     "ResultIndex: 70 occurrences, 19 propertyless; scripts use omitted ResultIndex in ordered switches followed by Value=2..N cases and in 1-based WaitChoice indexing"],
         "exe": ["GameLevel ctor writes Op=0 Equal at +0x38 and Value=1 at +0x3c",
                 "RemainLife ctor writes Op=0 Equal at +0x38 and Value=1 at +0x3c; eval reads [rax+0x244]",
                 "compare helper dispatch maps Op 0..5 -> sete/setne/setl/setle/setg/setge",
                 "ResultIndex ctor not yet disassembled (registration VA 0x144479600 from p41 slot table)"],
         "confidence": "GameLevel/RemainLife defaults confirmed by exe bytes; ResultIndex omitted=1 inferred from switch/menu structure",
         "residual": "disassemble CBS_Condition_ResultIndex at 0x144479600 to confirm Value default 1"},
        {"id": "U18", "topic": "No-DataAsset Reward actors / shared Rabbit behavior",
         "decoded": ["All rabbit/coin behavior is the shared CS_Search_Rabbit script; reward spots without scripts have no EventScript fallback"],
         "exe": [], "confidence": "script side confirmed",
         "residual": "BP_InteractObjectReward RewardEffects gate owned by agent-2"},
        {"id": "U19", "topic": "GrantOnFamDefeatedBy key-item hook",
         "decoded": ["No GrantOnFamDefeatedBy symbol in decoded EventScripts (data-table field)"],
         "exe": [], "confidence": "not in EventScript", "residual": "agent-47/owner"},
        {"id": "U20", "topic": "Level-start key loss / key return timing",
         "decoded": ["No explicit key-grant/remove script for level transition found in search scripts; key display/grant is ShowItemGet and CS_Search_GetKey_* scripts"],
         "exe": [], "confidence": "not resolved by scripts", "residual": "owner data/flow"},
        {"id": "U21", "topic": "Bar talk dialogue lines and localization breadth",
         "decoded": ["CS_Search_BarDrinkTalk: root 1248, single 12-case Switch 890; 11 dialogue pools (case 11 is fade-in fallback)",
                     "356 Dialogue key references, 200 unique keys; prefix pools PHASE000/010/020/030/CHALLENGE",
                     "all 200 unique keys resolve to en/ja text in analysis/gameplay/search_mode.json localization.texts (DA_LocalizeTextData_BarTalk); none unresolved"],
         "exe": [], "confidence": "dialogue key selection confirmed; localized text complete for all keys",
         "residual": "optional: export exact en/ja table blob ownership with owner; EventScript itself stores only keys"},
    ]


def extract_scripts(dec: Decoded) -> dict:
    out = {}
    for name in SCRIPT_NAMES:
        if name not in dec.by_short:
            out[name] = {"present": False}
            continue
        a = dec.by_short[name]
        tree = dec.tree(name)
        root = next(e for e in a["exports"] if e.get("is_root"))
        classes = Counter()
        walk_nodes(tree, lambda n: classes.update([n["c"]]))
        canon = json.dumps(tree, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        out[name] = {
            "present": True,
            "asset_path": a["asset_path"],
            "exports_total": len(a["exports"]),
            "root_export": root["export_index"],
            "top_level_noncomment": len(tree),
            "node_count": count_nodes(tree),
            "class_counts": dict(sorted(classes.items())),
            "tree_sha256": sha256_bytes(canon.encode("utf-8")),
            "tree_included": name != "CS_Search_BarDrinkTalk",
        }
        if name != "CS_Search_BarDrinkTalk":
            out[name]["tree"] = tree
        else:
            out[name]["tree_omitted_reason"] = "summarized in bar_drink_talk; canonical tree hash retained"
    return out


def extract_script_text_refs(dec: Decoded) -> dict:
    """All string-table keys referenced by the curated scripts, with localization resolution."""
    out = {}
    for name in SCRIPT_NAMES:
        if name not in dec.by_short:
            continue
        keys = []
        for n in collect_classes(dec.tree(name), ("Dialogue", "ShowBlackBelt", "WaitChoice",
                                                 "WaitChoiceWithHelp", "ChoiceDialogue", "ShowItemGet",
                                                 "ShowTutorial", "SetGlassLabel", "ShowTipsList", "WaitDialogue")):
            p = n.get("props", {})
            for k, v in p.items():
                if isinstance(v, dict) and "text_key" in v:
                    keys.append({"export": n["i"], "class": n["c"], "prop": k, "key": v["text_key"]})
                elif k == "Choices" and isinstance(v, list):
                    for c in v:
                        if isinstance(c, dict) and "text_key" in c:
                            keys.append({"export": n["i"], "class": n["c"], "prop": "Choices", "key": c["text_key"]})
        if keys:
            out[name] = keys
    return out


def ref_integrity(dec: Decoded) -> dict:
    bad_order = 0
    refs = 0
    bad_refs = 0
    for a in dec.doc["assets"]:
        ex = a["exports"]
        for i, e in enumerate(ex):
            if e["export_index"] != i:
                bad_order += 1
        for e in ex:
            for p in e["properties"]:
                def scan(v):
                    nonlocal refs, bad_refs
                    if isinstance(v, dict):
                        if "package_index" in v:
                            refs += 1
                            pi = v["package_index"]
                            if not (1 <= pi <= len(ex)) or ex[pi - 1]["name"] != v["name"]:
                                bad_refs += 1
                        else:
                            for x in v.values():
                                scan(x)
                    elif isinstance(v, list):
                        for x in v:
                            scan(x)
                scan(p.get("value"))
    return {"export_order_mismatches": bad_order, "refs_checked": refs, "ref_mismatches": bad_refs}


def build_evidence(decoded_path: Path, search_path: Path, exe_path: Path) -> dict:
    decoded_raw = decoded_path.read_bytes()
    search_raw = search_path.read_bytes()
    doc = json.loads(decoded_raw.decode("utf-8"))
    search_doc = json.loads(search_raw.decode("utf-8"))
    dec = Decoded(doc)
    integrity = ref_integrity(dec)
    assert integrity["export_order_mismatches"] == 0 and integrity["ref_mismatches"] == 0
    exe_rec = check_exe(exe_path)
    if exe_rec["available"] and not exe_rec["all_match"]:
        bad = [c["id"] for c in exe_rec["checks"] if not c["match"]]
        bad += [f["id"] for f in exe_rec["pattern_facts"] if not f["verified"]]
        raise AssertionError(f"shipping-exe byte checks failed: {bad}")
    prop = propertyless_audit(dec)
    run_audit = run_script_audit(dec)
    key_audit = script_key_audit(dec)
    confirm = extract_confirm(dec)
    famtalk = extract_fam_talk(dec)
    bardrink = extract_bar_drink_talk(dec, search_doc)
    loc = extract_localization(search_doc)
    scripts = extract_scripts(dec)
    u_matrix = build_u_matrix()

    # Global script fact checks used by tests and --verify.
    rabbit_tree = scripts["CS_Search_Rabbit"]["tree"]
    rabbit_addcoin = [n for n in collect_classes(rabbit_tree, ("AddCoin",))]
    rabbit_ifs = [n for n in collect_classes(rabbit_tree, ("If",))]
    soul_calls = [n["props"].get("FunctionName") for n in
                  scripts["CS_Search_InteractSoul"]["tree"] if n["c"] == "CallFunction"]
    soul_choice = [n for n in scripts["CS_Search_InteractSoul"]["tree"] if n["c"] == "ChoiceDialogue"]
    propertyless_rows = {r["class"]: r for r in prop["rows"]}
    checks = []

    def chk(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    chk("decoded_inventory", doc.get("counts", {}).get("assets") == 126
        and doc.get("verification", {}).get("mismatch_count") == 0
        and integrity["export_order_mismatches"] == 0 and integrity["ref_mismatches"] == 0,
        f"assets={doc.get('counts', {}).get('assets')}, exports={doc.get('counts', {}).get('exports_total')}, "
        f"decode_mismatches={doc.get('verification', {}).get('mismatch_count')}, refs={integrity['refs_checked']}")
    chk("confirm_case_count", len(confirm["cases"]) == 5, f"cases={len(confirm['cases'])}")
    chk("confirm_demo_unreachable", confirm["cases"][0]["reachable"] is False
        and confirm["cases"][0]["run_script"] == "CS_EVENT_060_00"
        and confirm["cases"][0]["target_missing"] is True,
        "case 0 = DemoBuild AND HasKey(KEY_GOLD) -> missing CS_EVENT_060_00, unreachable")
    chk("confirm_omitted_gamelevel", any(
        c["c"] == "GameLevel" and "Value" not in c["props"] for c in confirm["cases"][1]["conditions"]),
        "case 1 = HasKey(KEY_SILVER) AND GameLevel() omitted")
    chk("confirm_default_famtalk", confirm["cases"][-1]["run_script"] == "CS_Search_FamTalk_Normal"
        and confirm["cases"][-1]["conditions"] == [], "default -> CS_Search_FamTalk_Normal")
    chk("fam_talk_branches", len(famtalk["main_switch"]["branches"]) == 5
        and all(b["choice_guard_if"] and b["choice_guard_if"]["condition_text"] == "BarDrinkUsed()"
                and [c["class"] for c in b["choice_guard_if"]["then"]] == ["WaitChoice"]
                and [c["class"] for c in b["choice_guard_if"]["else"]] == ["WaitChoiceWithHelp"]
                for b in famtalk["main_switch"]["branches"]),
        "5 main branches; each IF BarDrinkUsed() THEN WaitChoice() ELSE WaitChoiceWithHelp()")
    chk("fam_talk_choice_lists",
        [[len(c["choices"]) for b in famtalk["main_switch"]["branches"] for c in b["choice_guard_if"][side]]
         for side in ("then", "else")] == [[5, 4, 4, 3, 2], [6, 5, 5, 4, 3]],
        "choice counts THEN=[5,4,4,3,2], ELSE=[6,5,5,4,3]")
    chk("fam_talk_result_case_counts", [len(b["result_switch"]["cases"]) for b in famtalk["main_switch"]["branches"]]
        == [7, 6, 6, 5, 3],
        "result switch case counts [7,6,6,5,3]")
    chk("fam_talk_bgm_and_random", len(famtalk["bgm_switch"]["cases"]) == 5
        and famtalk["random_line_pool"]["weight_count"] == 10
        and famtalk["random_line_pool"]["dialogue_count"] == 10,
        "5 BGM cases, 10 weighted dialogue lines")
    chk("fam_talk_advance_counts", [a["props"].get("Count") for a in famtalk["advance_challenge_rounds"]]
        == [None, 10, None, 10],
        "AdvanceChallengeRounds props Count: [omitted,10,omitted,10]")
    chk("bar_drink_talk_cases", bardrink["case_count"] == 12
        and bardrink["dialogue_ref_total"] == 356 and bardrink["dialogue_key_unique"] == 200,
        f"cases=12 refs={bardrink['dialogue_ref_total']} unique={bardrink['dialogue_key_unique']}")
    chk("bar_drink_talk_localized", bardrink["dialogue_unique_localized"] == 200
        and not bardrink["dialogue_unique_unresolved"],
        "all 200 unique BarDrinkTalk keys resolve to en/ja text in search_mode.json")
    chk("rabbit_addcoin", len(rabbit_addcoin) == 1 and rabbit_addcoin[0]["props"].get("Amount") == 50,
        f"AddCoin nodes={len(rabbit_addcoin)} Amount={rabbit_addcoin[0]['props'].get('Amount') if rabbit_addcoin else None}")
    chk("rabbit_memo_gate", len(rabbit_ifs) == 1
        and [c["c"] for c in rabbit_ifs[0]["conditions"]] == ["ChallengeMode", "RabbitHasMemo"]
        and any(n["c"] == "ShowRabbitMemo" for n in rabbit_ifs[0]["then"])
        and any(n["c"] == "ShowBlackBelt" for n in rabbit_ifs[0]["then"]),
        "IF ChallengeMode(bNegate=True) AND RabbitHasMemo -> ShowBlackBelt + ShowRabbitMemo")
    chk("interact_soul_calls", soul_calls == ["ShowDialogueForSearch", "ShowChoiseWidget"]
        and len(soul_choice) == 1 and soul_choice[0]["props"].get("Voice", {}).get("asset", "").endswith("TextType_SOUL"),
        f"calls={soul_calls}, ChoiceDialogue Voice={soul_choice[0]['props'].get('Voice') if soul_choice else None}")
    chk("base_text_count", key_audit["base_text_count"] == 1
        and key_audit["base_texts"][0]["asset"] == "CS_Search_BarDrink"
        and key_audit["base_texts"][0]["export_index"] == 31,
        "single Base FText: CS_Search_BarDrink export 31 SetGlassLabel")
    chk("set_fam_in_room_counts",
        propertyless_rows["BCS_ChobiCommand_SetFamInRoom"]["total"] == 5
        and propertyless_rows["BCS_ChobiCommand_SetFamInRoom"]["empty_property_count"] == 3
        and propertyless_rows["BCS_ChobiCommand_SetPlayerInFamRoom"]["total"] == 3
        and propertyless_rows["BCS_ChobiCommand_SetPlayerInFamRoom"]["empty_property_count"] == 2,
        "SetFamInRoom 5 (3 empty), SetPlayerInFamRoom 3 (2 empty)")
    chk("omitted_value_conditions",
        propertyless_rows["BCS_ChobiCondition_GameLevel"]["empty_property_count"] == 2
        and propertyless_rows["BCS_ChobiCondition_RemainLife"]["empty_property_count"] == 2
        and all(r["empty_property_count"] == 0 for r in prop["rows"]
                if r["class"] == "BCS_ChobiCondition_ChallengeBGMLevel"),
        "GameLevel empty=2, RemainLife empty=2, ChallengeBGMLevel empty=0")
    chk("run_script_missing", [m["target"] for m in run_audit["missing_targets"]] == ["CS_EVENT_060_00"],
        f"missing targets={[m['target'] for m in run_audit['missing_targets']]}; total_refs={run_audit['total_references']}")
    chk("localization_curated", all(loc["keys"].get(k) and (loc["keys"][k]["en"] or loc["keys"][k]["ja"])
                                    for k in LOCALIZE_KEYS),
        f"{len(LOCALIZE_KEYS)} curated UI/event/item keys resolved (en+ja)")
    chk("u_matrix_complete", len(u_matrix) == 21 and [u["id"] for u in u_matrix] == [f"U{i:02d}" for i in range(1, 22)],
        "U01..U21 cross-check entries present")
    if exe_rec["available"]:
        chk("exe_byte_checks", exe_rec["all_match"] is True,
            f"{len(exe_rec['checks'])} byte checks + {len(exe_rec['pattern_facts'])} pattern facts matched")
    failed = [c["id"] for c in checks if not c["ok"]]
    assert not failed, f"self checks failed: {failed}"

    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "inputs": {
            "decoded_scripts": {
                "path": DECODED_REL, "sha256": sha256_bytes(decoded_raw), "size": len(decoded_raw),
                "counts": doc.get("counts"), "verification": doc.get("verification"),
            },
            "search_mode": {
                "path": SEARCH_REL, "sha256": sha256_bytes(search_raw), "size": len(search_raw),
            },
        },
        "ref_integrity": integrity,
        "exe_byte_checks": exe_rec,
        "propertyless_audit": prop,
        "run_script_audit": {
            "distinct_targets": run_audit["distinct_targets"],
            "total_references": run_audit["total_references"],
            "missing_targets": run_audit["missing_targets"],
            "targets": {k: {"count": v["count"], "present_in_decoded_dump": v["present_in_decoded_dump"],
                            "refs": v["refs"]} for k, v in sorted(run_audit["targets"].items())},
        },
        "string_ref_audit": key_audit,
        "confirm_finish_search": confirm,
        "fam_talk_normal": famtalk,
        "bar_drink_talk": bardrink,
        "localization": loc,
        "search_mode_missing_packages": search_doc.get("asset_reference_check", {}).get("missing_packages"),
        "scripts": scripts,
        "u01_u21_crosscheck": u_matrix,
        "self_checks": checks,
        "limitations": [
            "EventScript exports provide string-table keys; localization strings come from analysis/gameplay/search_mode.json, not from the scripts themselves.",
            "CBS_Command_Comment exports carry no text in the decoded dump.",
            "exe_byte_checks are exact-byte evidence at fixed VAs for the shipping exe; they do not constitute full decompilation.",
            "CBS_Condition_ResultIndex ctor was not located/disassembled; omitted default 1 is inferred from ordered switch/menu usage and marked residual in U17.",
            "Challenge coin cost table values are not present in extracted level data; 400/800 coin prices come from localized choice labels and helper gate structure.",
        ],
    }


def md_escape(x) -> str:
    s = "" if x is None else str(x)
    return s.replace("|", "\\|").replace("\n", "<br>")


def render_markdown(ev: dict) -> str:
    L = []
    A = L.append
    A("# p06 agent-45 — decoded EventScript evidence for search rules")
    A("")
    A(f"- Schema: `{ev['schema']}`")
    A(f"- Generator: `{ev['generator']}` (deterministic; regenerate with `--verify`)")
    A(f"- Input decoded scripts: `{ev['inputs']['decoded_scripts']['path']}` "
      f"sha256 `{ev['inputs']['decoded_scripts']['sha256']}` "
      f"({ev['inputs']['decoded_scripts']['counts'].get('assets')} assets, "
      f"{ev['inputs']['decoded_scripts']['counts'].get('exports_total')} exports)")
    A(f"- Input search mode: `{ev['inputs']['search_mode']['path']}` sha256 `{ev['inputs']['search_mode']['sha256']}`")
    A("- This document is derived evidence; it does not replace the owner deliverables")
    A("  (`docs/gameplay/search_rules_recovered.md` / `analysis/gameplay/search_rules_recovered.json`).")
    A("")
    exe = ev["exe_byte_checks"]
    A("## Shipping-exe byte verification")
    A("")
    if exe["available"]:
        A(f"- Executable: `{exe['path']}` ({exe['size']} bytes, sha256 `{exe['sha256']}`, image base `{exe['image_base']}`)")
        A(f"- Checks passed: **{exe['all_match']}** ({len(exe['checks'])} byte checks, {len(exe['pattern_facts'])} pattern facts)")
        A("")
        A("| Check | VA | Len | File offset | Match | Note |")
        A("| --- | --- | ---: | --- | --- | --- |")
        for c in exe["checks"]:
            A(f"| `{c['id']}` | `{c['va']}` | {c['length']} | `{c['file_offset']}` | {'yes' if c['match'] else 'NO'} | {md_escape(c['note'])} |")
        A("")
        A("| Pattern fact | Check | Pattern | Offset in check | Verified | Meaning |")
        A("| --- | --- | --- | ---: | --- | --- |")
        for f in exe["pattern_facts"]:
            A(f"| `{f['id']}` | `{f['check']}` | `{f['pattern_hex']}` | {f['byte_offset_in_check']} | "
              f"{'yes' if f['verified'] else 'NO'} | {md_escape(f['meaning'])} |")
    else:
        A(f"- Shipping executable not available at `{exe['path']}`; exe byte section marked unavailable "
          f"({exe.get('absent_reason')}).")
    A("")
    A("## Derived condition/command defaults")
    A("")
    A("| Item | Default / rule | Evidence |")
    A("| --- | --- | --- |")
    A("| `GameLevel()` omitted props | `Op=0` (Equal), `Value=1`; compares `[state+0x19c]` current level | ctor `0x144d91930` writes `[+0x38]=0`, `[+0x3c]=1`; eval tail `0x144d91a16` |")
    A("| `RemainLife()` omitted props | `Op=0` (Equal), `Value=1`; compares `[state+0x244]` remaining lives | ctor `0x144d92740`; eval tail `0x144d92826` |")
    A("| `ChallengeBGMLevel()` omitted props | `Op=0` (Equal), `Value=1` | ctor `0x144d90a20` |")
    A("| `DemoBuild()` | constant false in shipping exe | eval `0x144d90f80` jmp -> stub `0x144480680` bytes `32 c0 c3 cc` (`xor al,al; ret`) |")
    A("| `SetFamInRoom` omitted prop | `bInRoom=false`; writes state byte `[+0x25c]`; `FamInRoom()` reads `[+0x25c]` | ctor `0x144d73c50`, eval `0x144d73c80`, setter `0x144e12aa0`, getter `0x144e0c520` |")
    A("| `SetPlayerInFamRoom` omitted prop | default byte false; writes state byte `[+0x210]` | ctor `0x144d746f0`, eval `0x144d74720`, setter `0x144e200d0` |")
    A("| `AdvanceChallengeRounds` omitted prop | `Count=5` | ctor `0x144d72540` writes dword 5 at `[rbx+0x98]` |")
    A("| `AddCoin` omitted prop | `Amount=0` | ctor `0x144d724b0` writes dword 0 at `[rbx+0x98]` |")
    A("| `ChallengeCanAdvance5/10` | pass `edx=5` / `edx=10` to helper `0x144e08170` | byte checks `ba05000000` / `ba0a000000` |")
    A("| Compare op dispatch | op 0..5 -> `sete/setne/setl/setle/setg/setge` (Equal, NotEqual, Less, LessOrEqual, Greater, GreaterOrEqual) | helper `0x14448d300` |")
    A("")
    A("### Propertyless / occurrence audit")
    A("")
    A("| Class | Total | Empty props | Empty occurrences |")
    A("| --- | ---: | ---: | --- |")
    for r in ev["propertyless_audit"]["rows"]:
        occ = ", ".join(f"{o['asset']}#{o['export_index']}" for o in r["empty_occurrences"]) or "—"
        A(f"| `{r['class']}` | {r['total']} | {r['empty_property_count']} | {md_escape(occ)} |")
    A("")
    c = ev["confirm_finish_search"]
    A("## `CS_Serach_ConfirmFinishSearch` (root export " + str(c["root_export"]) + ")")
    A("")
    A(f"- Root condition: {' AND '.join(c['root_condition'])}")
    A(f"- THEN: " + "; ".join(f"`{a['class']}`" for a in c["fam_in_room_then"])
      + f" (text key `{c['stool_black_belt_text_key']}`)")
    A(f"- ELSE: " + "; ".join(f"`{a['class']}`" for a in c["else_non_switch_actions"])
      + f", then SWITCH export {c['switch_export']}")
    A(f"- Switch evaluation: {c['switch_evaluation']}")
    A("")
    A("| Order | Case | Condition | Effective condition | Action | Reachable | Notes |")
    A("| ---: | ---: | --- | --- | --- | --- | --- |")
    for case in c["cases"]:
        act = ", ".join(a["class"] + (f"({a['script']})" if a["class"] == "RunScript" else "") for a in case["actions"])
        A(f"| {case['order']} | {case['case_export']} | `{md_escape(case['condition_text'])}` | "
          f"`{md_escape(case['effective_condition_text'])}` | {md_escape(act)} | "
          f"{'yes' if case['reachable'] else 'NO'} | {md_escape('; '.join(case['notes']))} |")
    A("")
    A(f"- Missing targets: `{c['missing_targets']}`")
    A("")
    f = ev["fam_talk_normal"]
    A("## `CS_Search_FamTalk_Normal` structure")
    A("")
    A("### BGM switch (export " + str(f["bgm_switch"]["export"]) + ")")
    A("")
    for case in f["bgm_switch"]["cases"]:
        acts = "; ".join(f"`{a['class']}` {md_escape(a['props'])}" for a in case["actions"])
        A(f"- case {case['case_export']}: `{md_escape(case['condition_text'])}` -> {acts}")
    A("")
    rp = f["random_line_pool"]
    A(f"### Random line pool (export {rp['export']})")
    A("")
    A(f"- {rp['weight_count']} weights, {rp['dialogue_count']} dialogue keys: "
      + ", ".join(f"`{k}`" for k in rp["dialogue_keys"]))
    A("")
    A("### Main switch (export " + str(f["main_switch"]["export"]) + ")")
    A("")
    for bi, b in enumerate(f["main_switch"]["branches"]):
        A(f"#### Branch {bi} (case {b['case_export']}): `{md_escape(b['condition_text'])}`")
        A("")
        guard = b.get("choice_guard_if")
        if guard:
            A(f"- Choice guard IF #{guard['export']} `{md_escape(guard['condition_text'])}`:")
        for ch in b["choices"]:
            extra = (f" help={ch['help']} bar_drink_index={ch.get('help_bar_drink_index')}"
                     if "help" in ch else "")
            side = f"[{ch.get('guard_side', '')}] " if guard else ""
            A(f"  - {side}{ch['class']} #{ch['export']}{extra}: choices = `{ch['choices']}`")
        if b["result_switch"]:
            A(f"- Result switch export {b['result_switch']['export']}:")
            A("")
            A("| Case | Condition | Actions |")
            A("| ---: | --- | --- |")
            for rc in b["result_switch"]["cases"]:
                acts = []
                for a in rc["actions"]:
                    if a["class"] == "Jump":
                        acts.append(f"JUMP[{a['label']} -> {a['target_path']}]")
                    elif a["class"] == "RunScript":
                        acts.append(f"RunScript({a['script']})")
                    else:
                        acts.append(a["class"] + (f" {a['props']}" if a["props"] else ""))
                A(f"| {rc['case_export']} | `{md_escape(rc['condition_text'])}` | {md_escape('; '.join(acts))} |")
            A("")
    A("### Mood flow")
    A("")
    mc = f["mood_flow"]["wait_choice"]
    A(f"- WaitChoice #{mc['export']}: `{mc['choices']}`")
    A("- Level switch export " + str(f["mood_flow"]["level_switch"]["export"]) + ":")
    for case in f["mood_flow"]["level_switch"]["cases"]:
        acts = "; ".join(f"`{a['class']}` {md_escape(a['props'])}" for a in case["actions"])
        A(f"  - case {case['case_export']}: `{md_escape(case['condition_text'])}` -> {acts}")
    A("- Labels: " + ", ".join(f"#{x['export']} `{x['name']}`" for x in f["mood_flow"]["labels"]))
    A("- Jumps: " + "; ".join(f"#{a['export']} label=`{a['label']}` target=`{a['target_path']}`"
                                 for a in f["mood_flow"]["jumps"]))
    A("")
    bd = ev["bar_drink_talk"]
    A("## `CS_Search_BarDrinkTalk` (switch export " + str(bd["switch_export"]) + ")")
    A("")
    A(f"- Cases: {bd['case_count']}; dialogue key references: {bd['dialogue_ref_total']}; "
      f"unique keys: {bd['dialogue_key_unique']}; unique keys localized in search_mode.json: {bd['dialogue_unique_localized']}; "
      f"unresolved: {bd['dialogue_unique_unresolved']}")
    A("")
    A("| # | Case | Condition | Dialogue keys | Extra commands |")
    A("| ---: | ---: | --- | ---: | --- |")
    for case in bd["cases"]:
        extras = "; ".join(f"{a['class']} {md_escape(a['props'])}" for a in case["extra_commands"]) or "—"
        omitted = f" (omitted GameLevel Value -> 1: {case['omitted_value_conditions']})" if case["omitted_value_conditions"] else ""
        A(f"| {case['case_index']} | {case['case_export']} | `{md_escape(case['condition_text'])}`{omitted} | "
          f"{case['dialogue_key_count']} | {extras} |")
    A("")
    A("Dialogue key prefixes: " + ", ".join(f"`{k}`={v}" for k, v in bd["dialogue_prefix_counts"].items()))
    A("")
    sr = ev["string_ref_audit"]
    A("## String reference audit")
    A("")
    A(f"- String-table references across 126 assets: {sr['string_table_refs']} "
      f"({sr['unique_string_table_keys']} unique keys); inline localized strings in dump: "
      f"{sr['inline_localized_strings']} (keys resolve through localization tables)")
    A(f"- Raw `Base` FText entries: {sr['base_text_count']}")
    for bt in sr["base_texts"]:
        A(f"  - `{bt['asset']}` export {bt['export_index']} `{bt['class']}` key `{bt['key']}` "
          f"source_string `{bt['source_string']}`")
    A("")
    ru = ev["run_script_audit"]
    A("## RunScript audit")
    A("")
    A(f"- Distinct targets: {ru['distinct_targets']}; total references: {ru['total_references']}")
    A("- Missing targets:")
    for m in ru["missing_targets"]:
        refs = ", ".join(f"{r['asset']}#{r['export_index']}" for r in m["refs"])
        A(f"  - `{m['target']}` referenced by {refs}")
    A("- All targets:")
    A("")
    A("| Target | Refs | Present |")
    A("| --- | ---: | --- |")
    for t, info in ru["targets"].items():
        A(f"| `{t}` | {info['count']} | {'yes' if info['present_in_decoded_dump'] else 'NO'} |")
    A("")
    A(f"- search_mode.json missing packages: `{ev['search_mode_missing_packages']}`")
    A("")
    A("## Curated localization keys")
    A("")
    A("| Key | Table | EN | JA |")
    A("| --- | --- | --- | --- |")
    for k, v in ev["localization"]["keys"].items():
        if v:
            A(f"| `{k}` | {v['table']} | {md_escape(v['en'])} | {md_escape(v['ja'])} |")
        else:
            A(f"| `{k}` | — | MISSING | MISSING |")
    A("")
    A("## U01–U21 cross-check matrix")
    A("")
    A("| ID | Topic | Decoded script evidence | Exe evidence | Confidence | Residual |")
    A("| --- | --- | --- | --- | --- | --- |")
    for u in ev["u01_u21_crosscheck"]:
        A(f"| {u['id']} | {md_escape(u['topic'])} | {md_escape('; '.join(u['decoded']))} | "
          f"{md_escape('; '.join(u['exe']) or '—')} | {md_escape(u['confidence'])} | {md_escape(u['residual'])} |")
    A("")
    A("## Curated normalized script trees")
    A("")
    for name in SCRIPT_NAMES:
        s = ev["scripts"].get(name, {})
        if not s.get("present"):
            A(f"### {name} (MISSING)")
            A("")
            continue
        A(f"### {name} (root {s['root_export']}, exports {s['exports_total']}, "
          f"top-level non-comment {s['top_level_noncomment']}, nodes {s['node_count']}, "
          f"tree sha256 `{s['tree_sha256']}`)")
        A("")
        if s.get("tree_included", True):
            A("```text")
            A(render_tree(s["tree"]))
            A("```")
        else:
            A(f"Tree omitted: {s.get('tree_omitted_reason', '')}")
        A("")
    A("## Self checks")
    A("")
    A("| Check | OK | Detail |")
    A("| --- | --- | --- |")
    for chk_ in ev["self_checks"]:
        A(f"| `{chk_['id']}` | {'yes' if chk_['ok'] else 'NO'} | {md_escape(chk_['detail'])} |")
    A("")
    A("## Limitations")
    A("")
    for lim in ev["limitations"]:
        A(f"- {lim}")
    A("")
    return "\n".join(L)


def serialize_json(ev: dict) -> str:
    return json.dumps(ev, ensure_ascii=False, indent=2) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--decoded", default=str(REPO_ROOT / DECODED_REL))
    ap.add_argument("--search-mode", default=str(REPO_ROOT / SEARCH_REL))
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--out-json", default=str(REPO_ROOT / OUT_JSON_REL))
    ap.add_argument("--out-md", default=str(REPO_ROOT / OUT_MD_REL))
    ap.add_argument("--verify", action="store_true",
                    help="regenerate in memory and require byte-identical existing outputs")
    args = ap.parse_args(argv)
    ev = build_evidence(Path(args.decoded), Path(args.search_mode), Path(args.exe))
    json_text = serialize_json(ev)
    md_text = render_markdown(ev)
    out_json = Path(args.out_json)
    out_md = Path(args.out_md)
    if args.verify:
        ok = True
        for path, text in ((out_json, json_text), (out_md, md_text)):
            if not path.exists():
                print(f"MISSING {path}")
                ok = False
                continue
            existing = path.read_bytes()
            if existing != text.encode("utf-8"):
                print(f"MISMATCH {path}")
                ok = False
            else:
                print(f"OK {path} {len(existing)} bytes sha256 {sha256_bytes(existing)}")
        return 0 if ok else 1
    out_json.write_bytes(json_text.encode("utf-8"))
    out_md.write_bytes(md_text.encode("utf-8"))
    print(f"wrote {out_json} ({len(json_text.encode('utf-8'))} bytes, "
          f"sha256 {sha256_bytes(json_text.encode('utf-8'))})")
    print(f"wrote {out_md} ({len(md_text.encode('utf-8'))} bytes, "
          f"sha256 {sha256_bytes(md_text.encode('utf-8'))})")
    print(f"self_checks: {len(ev['self_checks'])} passed; "
          f"exe_byte_checks available={ev['exe_byte_checks']['available']} all_match={ev['exe_byte_checks']['all_match']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
