#!/usr/bin/env python3
"""par04 (agent-27) original-exe probe for Fam/skill level defaults and the
random-pair FamSkill combo cost path.

Reads the original shipping executable from the original-game cache
(C:\\dgps4-cache\\original\\...or --exe) and extracts, with address/byte
evidence:

  1. BCS_GameLevelDataAsset CDO constructor defaults (LevelIndex +0x28,
     RerollCostBase +0x50, FamSkillComboBaseChance +0x148,
     RandomFamSkillPairCostPercent +0x14c == 70 / 0x46).
  2. FProperty Offset_Internal values for RandomFamSkillPairCostPercent (0x14c),
     FamSkillComboBaseChance (0x148), RerollCostBase (0x50), LevelIndex (0x28).
  3. SelectFamSkillCombo (0x144df35a0) random-pair flow: 32-attempt loop calling
     0x144df3e30 (WeightedPick) twice + 0x144ded3f0 (compatibility predicate),
     and pair cost block 0x144df3bea:
         cost = trunc(min((max(costA,0) + max(costB,0)) * max(pct,0) * 0.01,
                          2147483647.0))
     where costA/costB come from GetSingleChangeCost 0x144df0840 and pct is
     [level + 0x14c] (RandomFamSkillPairCostPercent).
  4. RandomPairCompatibilityPredicate 0x144ded3f0: null/equal -> false, then two
     calls to 0x144dcdc30 (set builder) and a TSet intersection.
  5. GetSingleChangeCost 0x144df0840: iterates FamSkillItems (+0x138 ptr,
     +0x140 count, stride 0x38) and returns +0x30 (ChangeCost); it does not
     touch FamSkillCombos (+0x150/+0x158/stride 0x68/+0x60).
  6. Candidate port fidelity: the candidate's dossier/port hard-code the
     default pair percent as 100 and the selector sets combo_cost = -1 for
     random pairs without the 32-attempt/predicate/cost logic.

Exit code 0 when the original-exe probe matches all expected fingerprints and
the candidate findings are recorded; 1 on any probe mismatch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

try:
    import pefile
    import capstone
except Exception as exc:  # pragma: no cover
    print("missing dependency (pip install pefile capstone):", exc)
    sys.exit(2)

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_REL = "analysis/parity/par04_agent27_original_level_selector_probe.json"

CDO_CTOR_VA = 0x144DE6880
SELECTOR_VA = 0x144DF35A0
SELECTOR_RANDOM_LOOP_VA = 0x144DF3AD0
SELECTOR_PAIR_COST_VA = 0x144DF3BEA
WEIGHTED_PICK_VA = 0x144DF3E30
PREDICATE_VA = 0x144DED3F0
PREDICATE_SET_BUILDER_VA = 0x144DCDC30
SINGLE_CHANGE_COST_VA = 0x144DF0840
SCALE_0_01_VA = 0x146952D78
INT32_MAX_DOUBLE_VA = 0x14695A190


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Image:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True

    def va2off(self, va: int | None) -> int | None:
        if va is None:
            return None
        rva = va - self.base
        for s in self.pe.sections:
            if s.VirtualAddress <= rva < s.VirtualAddress + s.SizeOfRawData:
                return s.PointerToRawData + (rva - s.VirtualAddress)
        return None

    def off2va(self, off: int) -> int | None:
        for s in self.pe.sections:
            if s.PointerToRawData <= off < s.PointerToRawData + s.SizeOfRawData:
                return self.base + s.VirtualAddress + (off - s.PointerToRawData)
        return None

    def read_u32(self, va: int) -> int:
        off = self.va2off(va)
        return struct.unpack_from("<I", self.data, off)[0]

    def read_u64(self, va: int) -> int:
        off = self.va2off(va)
        return struct.unpack_from("<Q", self.data, off)[0]

    def read_double(self, va: int) -> float:
        return struct.unpack("<d", struct.pack("<Q", self.read_u64(va)))[0]

    def disasm(self, va: int, max_bytes: int):
        off = self.va2off(va)
        return list(self.md.disasm(self.data[off:off + max_bytes], va))

    @staticmethod
    def ins_text(ins) -> str:
        return f"{ins.mnemonic} {ins.op_str}".strip()

    def find_ascii(self, text: str) -> list[int]:
        raw = text.encode("ascii")
        out = []
        start = 0
        while True:
            i = self.data.find(raw, start)
            if i < 0:
                break
            out.append(i)
            start = i + 1
        return out


def probe_cdo_ctor(img: Image) -> dict:
    insns = img.disasm(CDO_CTOR_VA, 0x220)
    writes = []
    for ins in insns:
        m = re.match(r"dword ptr \[rbx \+ (0x[0-9a-f]+)\], (0x[0-9a-f]+|[0-9]+|[a-z]{2,3})$",
                     ins.op_str)
        if ins.mnemonic == "mov" and m:
            off = int(m.group(1), 16)
            val_txt = m.group(2)
            if val_txt.startswith("0x"):
                val = int(val_txt, 16)
                src = "imm"
            elif val_txt.isdigit():
                val = int(val_txt, 10)
                src = "imm"
            else:
                val = 0  # ebp is zeroed in the prologue (xor ebp, ebp)
                src = "zero_reg:" + val_txt
            writes.append({"va": hex(ins.address), "offset": hex(off),
                           "value": val, "source": src,
                           "text": img.ins_text(ins)})
    key_offsets = {0x28: "LevelIndex", 0x50: "RerollCostBase",
                   0x148: "FamSkillComboBaseChance",
                   0x14C: "RandomFamSkillPairCostPercent"}
    defaults = {}
    for w in writes:
        off = int(w["offset"], 16)
        if off in key_offsets:
            defaults[key_offsets[off]] = {
                "offset": w["offset"], "value": w["value"], "va": w["va"],
                "text": w["text"]}
    # Confirm the zero-register (ebp) used for +0x148 is zeroed before the write.
    zero_ebp_va = None
    for ins in insns:
        if ins.mnemonic == "xor" and ins.op_str in ("ebp, ebp",):
            zero_ebp_va = hex(ins.address)
            break
    ok = (defaults.get("RandomFamSkillPairCostPercent", {}).get("value") == 70
          and defaults.get("RerollCostBase", {}).get("value") == 10
          and defaults.get("LevelIndex", {}).get("value") == 1
          and defaults.get("FamSkillComboBaseChance", {}).get("value") == 0)
    return {
        "va": hex(CDO_CTOR_VA),
        "zero_ebp_va": zero_ebp_va,
        "writes": writes,
        "defaults": defaults,
        "ok": ok,
        "interpretation": (
            "BCS_GameLevelDataAsset CDO defaults: LevelIndex(+0x28)=1, "
            "RerollCostBase(+0x50)=10, FamSkillComboBaseChance(+0x148)=0.0f, "
            "RandomFamSkillPairCostPercent(+0x14c)=70 (0x46)"),
    }


def probe_property_offsets(img: Image) -> dict:
    expected = {
        "RandomFamSkillPairCostPercent": 0x14C,
        "FamSkillComboBaseChance": 0x148,
        "RerollCostBase": 0x50,
        "LevelIndex": 0x28,
    }
    rows = {}
    all_ok = True
    for name, exp in expected.items():
        # Exact null-delimited ASCII name occurrences.
        raw = name.encode("ascii")
        offsets = []
        start = 0
        while True:
            i = img.data.find(raw, start)
            if i < 0:
                break
            before_ok = i == 0 or img.data[i - 1] != 0x5F  # not a longer ident
            after_ok = img.data[i + len(raw)] == 0
            if before_ok and after_ok:
                offsets.append(i)
            start = i + 1
        hits = []
        for off in offsets[:8]:
            va = img.off2va(off)
            if va is None:
                continue
            ptr = struct.pack("<Q", va)
            p = 0
            while True:
                j = img.data.find(ptr, p)
                if j < 0:
                    break
                jva = img.off2va(j)
                if jva is not None:
                    off_field = jva + 0x32
                    cand = img.read_u32(off_field)
                    hits.append({
                        "string_va": hex(va), "name_ptr_va": hex(jva),
                        "offset_field_va": hex(off_field),
                        "offset_internal": cand})
                p = j + 1
        match = [h for h in hits if h["offset_internal"] == exp]
        rows[name] = {
            "expected_offset": exp,
            "string_occurrences": len(offsets),
            "property_name_pointer_hits": hits[:6],
            "matched_hit": match[0] if match else None,
            "ok": bool(match),
        }
        all_ok = all_ok and bool(match)
    return {"fields": rows, "ok": all_ok,
            "note": ("FProperty record: pointer to the name string at "
                     "record+0 (as located by the VA reference); "
                     "Offset_Internal dword read at name_ptr_va+0x32")}


def probe_selector(img: Image) -> dict:
    insns = img.disasm(SELECTOR_VA, 0x8C0)
    calls = []
    for ins in insns:
        if ins.mnemonic == "call":
            calls.append({"va": hex(ins.address), "target": ins.op_str})
    call_targets = [c["target"] for c in calls]

    # 32-attempt loop block 0x144df3acc..0x144df3b0e
    loop_ins = [img.ins_text(i) for i in insns
                if SELECTOR_RANDOM_LOOP_VA <= i.address <= 0x144DF3B0E]
    loop_calls = [i.op_str for i in insns
                  if i.mnemonic == "call"
                  and SELECTOR_RANDOM_LOOP_VA <= i.address <= 0x144DF3B0C]
    bound_ins = next((img.ins_text(i) for i in insns
                      if i.address == 0x144DF3B09), None)
    jump_ins = next((img.ins_text(i) for i in insns
                     if i.address == 0x144DF3B0C), None)
    jne_to_cost = next((img.ins_text(i) for i in insns
                        if i.address == 0x144DF3B01), None)

    # r13d zeroed before the random-pair block
    r13_zero = next((hex(i.address) for i in insns
                     if i.mnemonic == "xor" and i.op_str == "r13d, r13d"), None)

    # pair cost block 0x144df3bea..0x144df3c77
    cost_ins = img.disasm(SELECTOR_PAIR_COST_VA, 0x90)
    cost_block = []
    for i in cost_ins:
        cost_block.append({"va": hex(i.address), "text": img.ins_text(i)})
        if i.mnemonic == "jmp":
            break
    cost_text = [c["text"] for c in cost_block]
    percent_read = next((c for c in cost_block
                         if "0x14c" in c["text"]), None)
    single_calls = [c["va"] for c in cost_block
                    if "0x144df0840" in c["text"]]
    scale_bits = img.read_u64(SCALE_0_01_VA)
    scale_double = img.read_double(SCALE_0_01_VA)
    max_bits = img.read_u64(INT32_MAX_DOUBLE_VA)
    max_double = img.read_double(INT32_MAX_DOUBLE_VA)
    has_neg_clamp = any("cmovs" in t for t in cost_text)
    has_trunc = any("cvttsd2si" in t for t in cost_text)
    has_min = any("minsd" in t for t in cost_text)

    ok = (
        loop_calls.count(hex(WEIGHTED_PICK_VA)) == 2
        and hex(PREDICATE_VA) in loop_calls
        and bound_ins == "cmp ebx, 0x20"
        and jump_ins == "jl 0x144df3ad0"
        and jne_to_cost == "jne 0x144df3bea"
        and r13_zero is not None
        and percent_read is not None
        and single_calls == ["0x144df3bfb", "0x144df3c08"]
        and has_neg_clamp and has_trunc and has_min
        and abs(scale_double - 0.01) < 1e-15
        and abs(max_double - 2147483647.0) < 1e-6
    )
    return {
        "function_va": hex(SELECTOR_VA),
        "instruction_count_scanned": len(insns),
        "calls": calls,
        "random_pair_loop": {
            "start_va": hex(SELECTOR_RANDOM_LOOP_VA),
            "attempt_bound": bound_ins,
            "loop_jump": jump_ins,
            "jne_to_pair_cost": jne_to_cost,
            "calls_per_attempt": loop_calls,
            "weighted_pick_va": hex(WEIGHTED_PICK_VA),
            "predicate_va": hex(PREDICATE_VA),
            "instructions": loop_ins,
        },
        "zero_reg_r13_va": r13_zero,
        "random_pair_cost": {
            "start_va": hex(SELECTOR_PAIR_COST_VA),
            "percent_read": percent_read,
            "percent_offset": "0x14c",
            "single_change_cost_calls": single_calls,
            "single_change_cost_va": hex(SINGLE_CHANGE_COST_VA),
            "negative_cost_clamp_zero": has_neg_clamp,
            "truncating_convert": has_trunc,
            "min_with_int32_max": has_min,
            "scale_0_01": {"va": hex(SCALE_0_01_VA),
                           "bits": hex(scale_bits), "double": scale_double},
            "int32_max_double": {"va": hex(INT32_MAX_DOUBLE_VA),
                                 "bits": hex(max_bits), "double": max_double},
            "instructions": cost_block,
            "formula": ("costA=GetSingleChangeCost(level,pickA); "
                        "costB=GetSingleChangeCost(level,pickB); "
                        "clamp negative costA/costB/pct to 0; "
                        "cost=trunc(min((double(costA)+double(costB))*"
                        "double(pct)*0.01, 2147483647.0)) with pct="
                        "dword[level+0x14c]"),
        },
        "ok": ok,
    }


def probe_predicate(img: Image) -> dict:
    insns = img.disasm(PREDICATE_VA, 0x260)
    calls = [{"va": hex(i.address), "target": i.op_str}
             for i in insns if i.mnemonic == "call"]
    head = [img.ins_text(i) for i in insns[:24]]
    builder_calls = [c["va"] for c in calls
                     if c["target"] == hex(PREDICATE_SET_BUILDER_VA)]
    early_false = [img.ins_text(i) for i in insns[:16]
                   if i.mnemonic in ("test", "cmp", "je")]
    ok = (len(builder_calls) == 2
          and any("je" in t for t in early_false[:4]))
    return {
        "va": hex(PREDICATE_VA),
        "builder_calls": builder_calls,
        "builder_va": hex(PREDICATE_SET_BUILDER_VA),
        "calls": calls[:16],
        "head": head,
        "null_or_equal_rejected": any(
            "test rcx, rcx" == t or "test rdx, rdx" == t for t in head),
        "ok": ok,
        "interpretation": (
            "RandomPairCompatibilityPredicate(itemA,itemB): false if either "
            "is null or itemA==itemB; builds two sets via 0x144dcdc30 and "
            "returns true iff the two sets intersect (non-empty overlap)"),
    }


def probe_single_change_cost(img: Image) -> dict:
    insns = img.disasm(SINGLE_CHANGE_COST_VA, 0x100)
    text = [img.ins_text(i) for i in insns]
    joined = " | ".join(text)
    item_ptr = any("0x138]" in t for t in text)
    item_count = any("0x140]" in t for t in text)
    stride = any(re.search(r"\* 0x38\b|0x38\b", t) and "imul" in t
                 for t in text)
    # Level pointer is rcx -> rdi in this function; only flag level-relative
    # accesses to the FamSkillCombos fields (+0x150 ptr, +0x158 count, stride
    # 0x68, ChangeCost +0x60), not unrelated stack/other-register offsets.
    combo_offsets = any(x in joined for x in (
        "[rdi + 0x150]", "[rdi + 0x158]", "[rdi + 0x68", "[rdi + 0x60]"))
    tail = [img.ins_text(i) for i in insns
            if 0x144DF0921 <= i.address <= 0x144DF0940]
    ok = item_ptr and item_count and stride and (not combo_offsets)
    return {
        "va": hex(SINGLE_CHANGE_COST_VA),
        "reads_fam_skill_items_ptr_0x138": item_ptr,
        "reads_fam_skill_items_count_0x140": item_count,
        "stride_0x38_imul": stride,
        "mentions_combo_offsets_0x150_0x158_0x68_0x60": combo_offsets,
        "match_path_tail": tail,
        "instructions": [{"va": hex(i.address), "text": img.ins_text(i)}
                         for i in insns[:56]],
        "ok": ok,
        "interpretation": (
            "GetSingleChangeCost(level,item) iterates level.FamSkillItems "
            "(ptr +0x138, count +0x140, stride 0x38), matches the soft-object "
            "reference to item and returns item.ChangeCost (+0x30); -1 when "
            "level/item is null or no match. It does not read FamSkillCombos."),
    }


def read_candidate(cand: Path, rel: str) -> str:
    p = cand / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def line_hits(text: str, needle: str) -> list[int]:
    return [i + 1 for i, line in enumerate(text.splitlines()) if needle in line]


def probe_candidate(cand: Path) -> dict:
    files = {
        "runtime_h": "src/gameplay/fam_skill_runtime.h",
        "runtime_cpp": "src/gameplay/fam_skill_runtime.cpp",
        "runtime_data_inc": "src/gameplay/fam_skill_runtime_data.inc",
        "deck_levels_inc": "src/gameplay/p16_agent12_fam_levels_data.inc",
        "dossier": "analysis/gameplay/fam_runtime_recovered.json",
        "model_py": "tools/gameplay/fam_runtime_model.py",
        "gen_levels_py": "tools/gameplay/gen_p16_agent12_fam_levels.py",
        "a1_verify_py": "tools/gameplay/p87_agent1_state_contract_verify.py",
        "a59_vectors": "analysis/gameplay/p16_agent59_fam_edge_vectors.json",
        "session_h": "src/gameplay/p16_agent12_fam_session.h",
    }
    hashes = {}
    texts = {}
    for k, rel in files.items():
        p = cand / rel
        if p.exists():
            hashes[k] = {"path": rel, "sha256": sha256_file(p),
                         "bytes": p.stat().st_size}
            texts[k] = read_candidate(cand, rel)
        else:
            hashes[k] = {"path": rel, "sha256": None, "bytes": 0}
            texts[k] = ""

    findings = []
    # 1. selector random-pair branch
    cpp = texts["runtime_cpp"]
    m = re.search(
        r"if \(singles\.size\(\) < 2\) \{\s*return std::nullopt;\s*\}\s*"
        r"std::size_t picked_items\[2\].*?result\.combo_cost = -1;\s*"
        r"return result;",
        cpp, re.S)
    branch_txt = m.group(0) if m else ""
    branch_line = cpp[:m.start()].count("\n") + 1 if m else None
    findings.append({
        "id": "C1_selector_random_pair_branch",
        "file": files["runtime_cpp"],
        "line_start": branch_line,
        "line_end": cpp[:m.end()].count("\n") + 1 if m else None,
        "excerpt": branch_txt[:900],
        "has_32_attempt_loop": bool(re.search(r"<\s*32\b|0x20\b", branch_txt)),
        "has_compatibility_predicate_call": "compat" in branch_txt.lower(),
        "returns_nullopt_when_picks_equal": (
            "picked_items[0] == picked_items[1]" in branch_txt
            and "return std::nullopt" in branch_txt),
        "sets_combo_cost_minus1": "result.combo_cost = -1;" in branch_txt,
        "expected_from_original": (
            "up to 32 attempts of (WeightedPick x2 then predicate 0x144ded3f0); "
            "on success cost=trunc(min((costA+costB)*pct*0.01, INT32_MAX)) "
            "with pct=[level+0x14c]; port instead draws 2 singles once, fails "
            "on equal picks, sets combo_cost=-1, and never consults "
            "random_fam_skill_pair_cost_percent"),
        "mismatch": True,
    })
    # 2. hard-coded default 100 in runtime header/inc/dossier
    h_lines = line_hits(texts["runtime_h"], "random_fam_skill_pair_cost_percent = 100")
    inc_count = texts["runtime_data_inc"].count("random_fam_skill_pair_cost_percent=*/100")
    deck_count = texts["deck_levels_inc"].count("random_fam_skill_pair_cost_percent=*/100")
    dossier = {}
    try:
        dossier = json.loads(texts["dossier"]) if texts["dossier"] else {}
    except Exception:
        dossier = {}
    dossier_pct_100 = texts["dossier"].count('"random_fam_skill_pair_cost_percent": 100')
    sel_note = ""
    try:
        sel_note = dossier.get("runtime_model", {}).get("selector", {}).get("random_pair", "")
    except Exception:
        pass
    findings.append({
        "id": "C2_pair_percent_default_100",
        "runtime_h_lines": h_lines,
        "runtime_data_inc_entries_100": inc_count,
        "p16_agent12_levels_inc_entries_100": deck_count,
        "dossier_entries_100": dossier_pct_100,
        "dossier_selector_random_pair_note": sel_note,
        "expected_from_original": (
            "RandomFamSkillPairCostPercent is absent from raw serialized data "
            "for all 5 levels (raw cooked JSON) and the original CDO default is "
            "70 (ctor 0x144de6880 writes [rbx+0x14c]=0x46); port data, header "
            "default, dossier and generators assume 100"),
        "mismatch": bool(h_lines or inc_count or deck_count or dossier_pct_100),
    })
    # 3. generator/model/a1 default 100
    gen_text = texts["gen_levels_py"]
    gen_hits = [i + 1 for i, l in enumerate(gen_text.splitlines())
                if "RandomFamSkillPairCostPercent" in l or "100))" in l]
    model_hits = line_hits(texts["model_py"], "RandomFamSkillPairCostPercent")
    a1_hits = line_hits(texts["a1_verify_py"], '"RandomFamSkillPairCostPercent": 100')
    findings.append({
        "id": "C3_generator_model_a1_default_100",
        "gen_levels_py_lines": gen_hits[:8],
        "model_py_lines": model_hits[:8],
        "a1_verify_lines": a1_hits[:8],
        "expected_from_original": "default must be 70 to match CDO [level+0x14c]=0x46",
        "mismatch": bool(gen_hits or model_hits or a1_hits),
    })
    # 4. p16_agent59 vectors encode combo_cost=-1 as expected/PASS_NATIVE
    a59 = {}
    try:
        a59 = json.loads(texts["a59_vectors"]) if texts["a59_vectors"] else {}
    except Exception:
        a59 = {}
    rp_vectors = []
    for v in a59.get("vectors", []):
        vid = str(v.get("id", ""))
        if "random_pair" in vid:
            exp = v.get("expect") or v.get("expected") or {}
            rp_vectors.append({"id": vid, "expect": exp})
    cooked_pct = None
    for v in a59.get("vectors", []):
        if v.get("id") == "catalog.cooked_catalog":
            exp = v.get("expect") or v.get("expected") or {}
            lvl2 = exp.get("level2") or {}
            cooked_pct = lvl2.get("random_pair_cost_percent")
    gen_lines = [i + 1 for i, l in enumerate(texts["a59_vectors"].splitlines())
                 if "random_pair" in l]
    findings.append({
        "id": "C4_a59_vectors_random_pair_expectation",
        "random_pair_vectors": rp_vectors,
        "catalog_level2_random_pair_cost_percent": cooked_pct,
        "vectors_json_random_pair_line_numbers": gen_lines[:12],
        "expected_from_original": (
            "random-pair combo cost must be computed from GetSingleChangeCost "
            "of the two picks and pct (default 70), not -1; the a59 edge "
            "vectors expect combo_cost=-1 for random-pair combos and expect "
            "random_pair_cost_percent=100, encoding the port simplification "
            "as the native expectation and masking the mismatch"),
        "mismatch": any((v["expect"].get("combo_cost") == -1
                         and v["expect"].get("is_combo")) for v in rp_vectors),
    })
    # 5. session header default
    sess_hits = line_hits(texts["session_h"], "= 100;")
    findings.append({
        "id": "C5_session_header_defaults_100",
        "lines": sess_hits,
        "expected_from_original": "default pair percent 70",
        "mismatch": bool(sess_hits),
    })
    return {"candidate_files": hashes, "findings": findings,
            "mismatch_count": sum(1 for f in findings if f.get("mismatch"))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--candidate", type=Path, default=REPO_ROOT)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    if not args.exe.exists():
        print("original exe not found:", args.exe)
        return 2
    exe_sha = sha256_file(args.exe)
    img = Image(args.exe)
    cdo = probe_cdo_ctor(img)
    props = probe_property_offsets(img)
    selector = probe_selector(img)
    predicate = probe_predicate(img)
    single = probe_single_change_cost(img)
    candidate = probe_candidate(args.candidate)
    checks = {
        "exe_sha256_matches_original": exe_sha == EXPECTED_EXE_SHA256,
        "cdo_ctor_defaults": cdo["ok"],
        "property_offsets": props["ok"],
        "selector_random_pair_flow_and_cost": selector["ok"],
        "predicate_set_overlap": predicate["ok"],
        "single_change_cost_reads_items": single["ok"],
    }
    candidate_head = None
    try:
        candidate_head = subprocess.check_output(
            ["git", "-C", str(args.candidate), "rev-parse", "HEAD"],
            text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        pass
    doc = {
        "schema": "dgps4.parity.par04_original_level_selector_probe/1",
        "task": "par04",
        "agent": 27,
        "rows": ["P04-E", "P04-A"],
        "candidate_head": candidate_head,
        "exe": {"name": args.exe.name, "bytes": args.exe.stat().st_size,
                "sha256": exe_sha},
        "expected_exe_sha256": EXPECTED_EXE_SHA256,
        "addresses": {
            "cdo_ctor_va": hex(CDO_CTOR_VA),
            "selector_va": hex(SELECTOR_VA),
            "selector_random_loop_va": hex(SELECTOR_RANDOM_LOOP_VA),
            "selector_pair_cost_va": hex(SELECTOR_PAIR_COST_VA),
            "weighted_pick_va": hex(WEIGHTED_PICK_VA),
            "compat_predicate_va": hex(PREDICATE_VA),
            "compat_set_builder_va": hex(PREDICATE_SET_BUILDER_VA),
            "single_change_cost_va": hex(SINGLE_CHANGE_COST_VA),
        },
        "cdo_constructor": cdo,
        "property_offsets": props,
        "selector": selector,
        "compat_predicate": predicate,
        "single_change_cost": single,
        "candidate_port": candidate,
        "checks": checks,
        "original_probe_ok": all(checks.values()),
        "summary": {
            "original_probe_checks": len(checks),
            "original_probe_failed": sum(1 for v in checks.values() if not v),
            "candidate_mismatch_findings": candidate["mismatch_count"],
            "verdict": ("MISMATCH: original CDO default "
                        "RandomFamSkillPairCostPercent=70 and native random-pair "
                        "cost/predicate flow are not implemented in the port; "
                        "port hard-codes 100 and combo_cost=-1"
                        if candidate["mismatch_count"] else "PASS"),
        },
    }
    out = args.out or (REPO_ROOT / OUT_REL)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=2, sort_keys=False) + "\n",
                   encoding="utf-8")
    if not args.quiet:
        print("exe sha256:", exe_sha)
        for k, v in checks.items():
            print(("PASS " if v else "FAIL ") + k)
        print("candidate mismatch findings:", candidate["mismatch_count"])
        for f in candidate["findings"]:
            print("  %-40s mismatch=%s" % (f["id"], f.get("mismatch")))
        print("cdo defaults:", json.dumps(cdo["defaults"]))
        print("wrote", out, out.stat().st_size, "bytes",
              "sha256", sha256_file(out))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
