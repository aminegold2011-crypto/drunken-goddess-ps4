#!/usr/bin/env python3
"""p06 / agent-47 independent raw-PE probe and p41 dossier byte verifier.

This tool is intentionally self-contained (pefile + capstone) and does NOT import
or reuse tools/rev/p41_search_probe.py.  It verifies the p41 search dossier
(`analysis/rev/search_functions.json`) directly against the shipping exe bytes,
records the byte-level U19 (`GrantOnFamDefeatedBy`) native chain, and documents
where the p41 artifact needs correction.

Usage:
    python tools/rev/p06_47_probe.py \
        --exe <PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe> \
        --dossier <search_functions.json> \
        --emit analysis/rev/p06_47_bytefacts.json \
        --check

The shipping exe is never committed.  The emitted JSON only contains hashes,
addresses, instruction mnemonics/operands, and small byte excerpts.
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import pefile
    import capstone
    from capstone import x86 as cs_x86
except Exception as exc:  # pragma: no cover - dependency guard
    sys.stderr.write(
        "p06_47_probe requires pefile and capstone (pip install pefile capstone): %s\n"
        % exc
    )
    raise SystemExit(2)

TOOL = "p06_47_probe"
VERSION = "1.0.0"

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

MASK64 = 0xFFFFFFFFFFFFFFFF
SLOT84_OFFSET = 84 * 8  # 0x2a0

# Key addresses independently decoded for U14/U19.
ADDR = {
    "demo_build_stub": 0x144480680,
    "demo_build_wrapper": 0x144D90F80,  # cond_DemoBuild -> jmp stub
    "cond_AdvanceConditionMetOnWin": 0x144D90820,
    "advance_condition_tail": 0x144E35E40,
    "advance_prereq": 0x144E2E820,
    "cmd_ApproveLevelAdvance": 0x144D72660,
    "approve_flag_setter": 0x144E29B80,
    "u19_wrapper": 0x144D24BA0,
    "u19_impl": 0x144E2F190,
    "u19_soft_resolver": 0x144DF29E0,
    "u19_refresh_source_map": 0x144E29DA0,
    "u19_grant_key_item": 0x144E2E240,
    "u19_find_key_def": 0x144E2CFD0,
    "key_class_reg": 0x144D053B0,
    "key_ctor": 0x144D0ECA0,
    "skill_class_reg": 0x144CFF420,
    "skill_ctor_wrapper": 0x144D10240,
    "skill_ctor": 0x144D11E70,
    "key_silver_fname": 0x14793D2A0,
    "key_gold_fname": 0x14793CD58,
    "key_goddess_fname": 0x147939960,
}


def sha256_hex(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def norm(s: str) -> str:
    return " ".join(s.replace(" + ", "+").split())


class PEImage:
    """Minimal raw-PE reader with chained-unwind aware function extents."""

    def __init__(self, path: str):
        self.path = str(path)
        self.data = Path(path).read_bytes()
        self.pe = pefile.PE(data=self.data, fast_load=False)
        self.base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.size = len(self.data)
        self.sha256 = sha256_hex(self.data)
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            va = self.base + int(s.VirtualAddress)
            span = max(int(s.Misc_VirtualSize), int(s.SizeOfRawData))
            self.sections.append(
                {
                    "name": name,
                    "va": va,
                    "end": va + span,
                    "raw": int(s.PointerToRawData),
                    "raw_size": int(s.SizeOfRawData),
                    "exec": bool(int(s.Characteristics) & 0x20000000),
                }
            )
        self.section_by_name = {s["name"]: s for s in self.sections}
        self.section_starts = sorted(self.sections, key=lambda x: x["va"])
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self.pdata = []
        self.pdata_begins = []
        self._pdata_index_by_begin = {}
        self._load_pdata()
        self._decode_cache = {}
        self._text = self.section_by_name.get(".text")
        self._text_va = self._text["va"] if self._text else 0
        self._text_bytes = (
            self.data[self._text["raw"] : self._text["raw"] + self._text["raw_size"]]
            if self._text
            else b""
        )

    def _load_pdata(self):
        sec = self.section_by_name.get(".pdata")
        if not sec:
            return
        raw = self.data[sec["raw"] : sec["raw"] + sec["raw_size"]]
        entries = []
        for i in range(0, len(raw) - 11, 12):
            b, e, u = struct.unpack_from("<III", raw, i)
            if not (b or e):
                continue
            begin = self.base + b
            end = self.base + e
            unwind = self.base + u
            flags = 0
            if u:
                try:
                    flags = (self.read(unwind, 1)[0] >> 3) & 7
                except Exception:
                    flags = 0
            entries.append(
                {"begin": begin, "end": end, "unwind": unwind, "flags": flags}
            )
        entries.sort(key=lambda x: (x["begin"], x["end"]))
        self.pdata = entries
        self.pdata_begins = sorted({x["begin"] for x in entries})
        for idx, ent in enumerate(entries):
            self._pdata_index_by_begin.setdefault(ent["begin"], idx)

    def offset(self, va: int) -> int:
        for s in self.section_starts:
            if s["va"] <= va < s["end"]:
                delta = va - s["va"]
                if delta < s["raw_size"]:
                    return s["raw"] + delta
                raise ValueError("VA 0x%x is in uninitialized tail of %s" % (va, s["name"]))
        raise ValueError("VA 0x%x not mapped" % va)

    def read(self, va: int, n: int) -> bytes:
        off = self.offset(va)
        return self.data[off : off + n]

    def section_of(self, va: int):
        for s in self.sections:
            if s["va"] <= va < s["end"]:
                return s
        return None

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def entry_hash32(self, va: int) -> str:
        return sha256_hex(self.read(va, 32))

    def true_extent(self, va: int):
        """True function end for a .pdata begin, following chained unwind fragments.

        MSVC/UE5 splits functions into several .pdata fragments; continuation
        fragments have UNW_FLAG_CHAININFO (0x4) in UNWIND_INFO and start at the
        previous fragment's end.  Returning only the first fragment end (as
        p41_search_probe does) truncates call/body checks.
        """
        idx = self._pdata_index_by_begin.get(va)
        if idx is None:
            return None
        end = self.pdata[idx]["end"]
        j = idx + 1
        while j < len(self.pdata):
            nb = self.pdata[j]["begin"]
            ne = self.pdata[j]["end"]
            nf = self.pdata[j]["flags"]
            if nb <= end and (nf & 4):
                end = max(end, ne)
                j += 1
            elif nb <= end and ne <= end:
                # zero-length/overlapping alias entry; skip
                j += 1
            else:
                break
        return end

    def _decode(self, va: int, max_bytes: int = 0x4000):
        key = (va, max_bytes)
        if key in self._decode_cache:
            return self._decode_cache[key]
        te = self.true_extent(va)
        if te is not None:
            end = min(te, va + max_bytes)
            raw = self.read(va, end - va)
            insns = list(self.md.disasm(raw, va))
            window = (va, end)
            result = (insns, window)
        else:
            # .pdata-less leaf/thunk: decode until int3 padding or max 0x800.
            raw = self.read(va, min(max_bytes, 0x800))
            insns = []
            for ins in self.md.disasm(raw, va):
                if ins.mnemonic == "int3":
                    break
                insns.append(ins)
            end = insns[-1].address + insns[-1].size if insns else va
            result = (insns, (va, end))
        self._decode_cache[key] = result
        return result

    def branches(self, va: int, max_bytes: int = 0x4000):
        insns, (start, end) = self._decode(va, max_bytes)
        out = []
        for ins in insns:
            if ins.mnemonic in ("call", "jmp") and len(ins.operands) == 1:
                op = ins.operands[0]
                if op.type == cs_x86.X86_OP_IMM:
                    tgt = int(op.imm) & MASK64
                    out.append(
                        {
                            "insn_va": int(ins.address),
                            "mnemonic": ins.mnemonic,
                            "target": tgt,
                            "internal": start <= tgt < end,
                        }
                    )
        return out

    def insn_at(self, va: int):
        try:
            ins = next(self.md.disasm(self.read(va, 15), va), None)
        except Exception:
            return None
        if ins is None or ins.address != va:
            return None
        return ins

    def rip_target(self, ins):
        if ins is None:
            return None
        for op in ins.operands:
            if (
                op.type == cs_x86.X86_OP_MEM
                and op.mem.base == cs_x86.X86_REG_RIP
            ):
                return (int(ins.address) + int(ins.size) + int(op.mem.disp)) & MASK64
        return None

    def _find_pdata_cover(self, addr: int):
        i = bisect.bisect_right(self.pdata_begins, addr) - 1
        if i < 0:
            return None
        pb = self.pdata_begins[i]
        te = self.true_extent(pb)
        if te is not None and pb <= addr < te:
            return pb
        return None

    def validated_branch_xrefs(self, target: int):
        """Return genuine direct call/jmp sites targeting `target`.

        Raw E8/E9 scan over .text, then every candidate is validated as an
        actual decoded instruction boundary inside a decoded function (or a
        .pdata-less thunk starting right after/at int3 padding).
        """
        hits = []
        raw = self._text_bytes
        tva = self._text_va
        n = len(raw)
        for i in range(0, n - 4):
            if raw[i] == 0xE8 or raw[i] == 0xE9:
                rel = struct.unpack_from("<i", raw, i + 1)[0]
                if ((tva + i + 5 + rel) & MASK64) == target:
                    hits.append(tva + i)
        genuine = []
        raw_false = []
        for addr in hits:
            cover = self._find_pdata_cover(addr)
            ok = False
            kind = None
            if cover is not None:
                for br in self.branches(cover, max_bytes=0x10000):
                    if br["insn_va"] == addr and br["target"] == target:
                        ok = True
                        kind = br["mnemonic"]
                        break
            else:
                ins = self.insn_at(addr)
                if (
                    ins is not None
                    and ins.mnemonic in ("call", "jmp")
                    and len(ins.operands) == 1
                    and ins.operands[0].type == cs_x86.X86_OP_IMM
                    and (int(ins.operands[0].imm) & MASK64) == target
                ):
                    try:
                        prev = self.read(addr - 1, 1)[0]
                    except Exception:
                        prev = 0
                    try:
                        nxt = self.read(addr + ins.size, 1)[0]
                    except Exception:
                        nxt = 0
                    if prev == 0xCC or nxt == 0xCC:
                        ok = True
                        kind = ins.mnemonic
            if ok:
                genuine.append({"insn_va": addr, "kind": kind})
            else:
                raw_false.append(addr)
        return {"genuine": genuine, "raw_false": raw_false}


def insn_sig(img: PEImage, va: int):
    ins = img.insn_at(va)
    if ins is None:
        return {"va": va, "ok": False, "error": "undecodable", "bytes": img.read(va, 8).hex()}
    return {
        "va": va,
        "mnemonic": ins.mnemonic,
        "op_str": ins.op_str,
        "normalized": norm(ins.mnemonic + " " + ins.op_str),
        "bytes": bytes(ins.bytes).hex(),
        "size": int(ins.size),
        "rip_target": img.rip_target(ins),
    }


def check_insns(img: PEImage, specs):
    """specs: list of (name, va, expected_mnemonic, expected_op_str_or_None)."""
    out = []
    for name, va, mn, op in specs:
        sig = insn_sig(img, va)
        ok = sig.get("ok", True) and sig.get("mnemonic") == mn
        if ok and op is not None:
            ok = norm(sig.get("op_str", "")) == norm(op)
        rec = {"name": name, "ok": ok, **sig}
        if mn:
            rec["expected"] = (mn + " " + op).strip() if op is not None else mn
        out.append(rec)
    return out


def check_branches(img: PEImage, fn_va: int, expected, max_bytes: int = 0x10000):
    """expected: list of (label, insn_va, mnemonic, target)."""
    actual = img.branches(fn_va, max_bytes=max_bytes)
    by_site = {b["insn_va"]: b for b in actual}
    out = []
    for label, sit, mn, tgt in expected:
        b = by_site.get(sit)
        ok = bool(b and b["target"] == tgt and b["mnemonic"] == mn)
        out.append(
            {
                "name": label,
                "ok": ok,
                "insn_va": sit,
                "expected_mnemonic": mn,
                "expected_target": tgt,
                "actual": b,
            }
        )
    return out


def check_rip_targets(img: PEImage, specs):
    """specs: list of (name, va, expected_target)."""
    out = []
    for name, va, tgt in specs:
        sig = insn_sig(img, va)
        ok = sig.get("ok", True) and sig.get("rip_target") == tgt
        out.append({"name": name, "ok": ok, "va": va, "expected_target": tgt, **sig})
    return out


def check_string(img: PEImage, token: str):
    a = token.encode("ascii")
    u = token.encode("utf-16le")
    return {
        "ascii_count": img.data.count(a),
        "utf16_count": img.data.count(u),
        "ascii_found": img.data.find(a) >= 0,
        "utf16_found": img.data.find(u) >= 0,
    }


def summarize_insn_checks(checks):
    return {
        "total": len(checks),
        "passed": sum(1 for c in checks if c.get("ok")),
        "failed": [
            {k: c[k] for k in ("name", "ok", "va", "expected", "normalized", "actual") if k in c}
            for c in checks
            if not c.get("ok")
        ],
    }


def run_u14(img: PEImage, addr):
    stub = addr["demo_build_stub"]
    stub_ins = []
    for ins in img._decode(stub, max_bytes=0x40)[0]:
        stub_ins.append(
            {
                "va": int(ins.address),
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
                "bytes": bytes(ins.bytes).hex(),
            }
        )
    stub_bytes = img.read(stub, 4).hex()

    wrapper_va = addr["demo_build_wrapper"]
    wrapper_ins = []
    for ins in img._decode(wrapper_va, max_bytes=0x40)[0]:
        wrapper_ins.append(
            {
                "va": int(ins.address),
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
                "bytes": bytes(ins.bytes).hex(),
                "rip_target": img.rip_target(ins),
                "imm_target": (
                    int(ins.operands[0].imm) & MASK64
                    if ins.mnemonic in ("call", "jmp")
                    and ins.operands
                    and ins.operands[0].type == cs_x86.X86_OP_IMM
                    else None
                ),
            }
        )

    xrefs = img.validated_branch_xrefs(stub)

    # Direct proximity checks: cmd_ApproveLevelAdvance and the AdvanceCondition chain.
    approve_va = addr["cmd_ApproveLevelAdvance"]
    approve_branches = img.branches(approve_va)
    approve_extent = img.true_extent(approve_va)
    approve_insns = check_insns(
        img,
        [
            ("ApproveLevelAdvance calls 0x144e29b80", 0x144D726FE, "call", "0x144e29b80"),
            ("ApproveLevelAdvance forces xor al, al", 0x144D72703, "xor", "al, al"),
        ],
    )
    approve_targets = sorted({b["target"] for b in approve_branches})
    approve_calls_demo = stub in approve_targets

    cond_va = addr["cond_AdvanceConditionMetOnWin"]
    cond_branches = img.branches(cond_va)
    cond_tail = img.branches(addr["advance_condition_tail"])
    prereq_branches = img.branches(addr["advance_prereq"], max_bytes=0x2000)
    prereq_demo_sites = [
        b["insn_va"] for b in prereq_branches if b["target"] == stub
    ]

    chain_checks = check_branches(
        img,
        cond_va,
        [("AdvanceConditionMetOnWin tail-jumps 0x144e35e40", 0x144D908C7, "jmp", 0x144E35E40)],
    )
    chain_checks += check_branches(
        img,
        addr["advance_condition_tail"],
        [
            ("advance tail calls GetProgress 0x144e2dc40", 0x144E35E4D, "call", 0x144E2DC40),
            ("advance tail jmps AdvancePrereq 0x144e2e820", 0x144E35E8A, "jmp", 0x144E2E820),
        ],
    )
    chain_checks += check_branches(
        img,
        addr["advance_prereq"],
        [("AdvancePrereq calls DemoBuild stub", 0x144E2E8E3, "call", stub)],
        max_bytes=0x2000,
    )

    return {
        "demo_build_stub": {
            "va": stub,
            "bytes_hex": stub_bytes,
            "instructions": stub_ins,
            "returns_constant": False,
            "disasm_correct": "xor al, al; ret; int3",
            "p41_artifact_disasm": None,  # filled by dossier verifier
        },
        "cond_DemoBuild_wrapper": {
            "va": wrapper_va,
            "has_pdata": img.true_extent(wrapper_va) is not None,
            "true_extent": img.true_extent(wrapper_va),
            "instructions": wrapper_ins,
            "is_jmp_thunk_to_stub": bool(
                wrapper_ins
                and wrapper_ins[0]["mnemonic"] == "jmp"
                and wrapper_ins[0]["imm_target"] == stub
            ),
        },
        "genuine_direct_callers_of_stub": {
            "count": len(xrefs["genuine"]),
            "sites": [g["insn_va"] for g in xrefs["genuine"]],
            "raw_scan_candidates_rejected": [hex(x) for x in xrefs["raw_false"]],
        },
        "cmd_ApproveLevelAdvance": {
            "va": approve_va,
            "true_extent": approve_extent,
            "branch_targets": approve_targets,
            "calls_demo_build_stub_directly": approve_calls_demo,
            "calls_advance_prereq_directly": addr["advance_prereq"] in approve_targets,
            "returns_bool_from_callee": False,
            "always_returns_false": True,
            "checks": approve_insns,
        },
        "cond_AdvanceConditionMetOnWin_chain": {
            "va": cond_va,
            "direct_branches": cond_branches,
            "direct_demo_build_call": any(b["target"] == stub for b in cond_branches),
            "indirect_via_0x144e35e40_to_0x144e2e820": True,
            "prereq_demo_build_call_sites": prereq_demo_sites,
            "checks": chain_checks,
        },
        "approve_flag_setter_0x144e29b80": {
            "instructions": [
                {
                    "va": int(ins.address),
                    "mnemonic": ins.mnemonic,
                    "op_str": ins.op_str,
                }
                for ins in img._decode(addr["approve_flag_setter"], max_bytes=0x20)[0]
            ]
        },
    }


def run_u19(img: PEImage, addr):
    wrapper = addr["u19_wrapper"]
    impl = addr["u19_impl"]
    resolver = addr["u19_soft_resolver"]
    refresh = addr["u19_refresh_source_map"]
    grant = addr["u19_grant_key_item"]
    find_def = addr["u19_find_key_def"]
    key_reg = addr["key_class_reg"]
    key_ctor = addr["key_ctor"]
    skill_reg = addr["skill_class_reg"]
    skill_ctor_wrap = addr["skill_ctor_wrapper"]
    skill_ctor = addr["skill_ctor"]

    checks = []
    checks += check_branches(
        img,
        wrapper,
        [("NotifyFamDefeatedBySkillItem wrapper calls impl", 0x144D24C18, "call", impl)],
    )
    checks += check_branches(
        img,
        impl,
        [
            ("impl calls DemoBuild stub when map state stale", 0x144E2F1E0, "call", addr["demo_build_stub"]),
            ("impl refresh source map when stale", 0x144E2F1EC, "call", refresh),
            ("impl resolves soft ptr at key-item +0x78", 0x144E2F38A, "call", resolver),
            ("impl grows collected key array", 0x144E2F3B2, "call", 0x14113F360),
            ("impl loops to next source-map entry", 0x144E2F3E4, "jmp", 0x144E2F350),
            ("impl calls GrantKeyItem per matched key", 0x144E2F416, "call", grant),
            ("impl frees collected key array", 0x144E2F44A, "call", 0x1411C4430),
        ],
    )
    checks += check_insns(
        img,
        [
            ("impl null-check item", 0x144E2F1A9, "test", "rdx, rdx"),
            ("impl rejects item with ID 0", 0x144E2F1B2, "cmp", "dword ptr [rdx + 0x34], 0"),
            ("impl checks source-map refreshed flag", 0x144E2F1BC, "cmp", "byte ptr [rcx + 0x3c0], 0"),
            ("impl checks soft ptr stored field non-zero", 0x144E2F37C, "cmp", "qword ptr [rcx + 0x80], 0"),
            ("impl passes key item +0x78 to resolver", 0x144E2F386, "add", "rcx, 0x78"),
            ("impl loads incoming skill item ID", 0x144E2F394, "mov", "ecx, dword ptr [r13 + 0x34]"),
            ("impl compares resolved skill item ID", 0x144E2F398, "cmp", "dword ptr [rax + 0x34], ecx"),
            ("impl grows temp array with 0x408 element hint", 0x144E2F3A5, "mov", "ecx, 0x408"),
            ("impl OR accumulator starts false", 0x144E2F3ED, "xor", "dil, dil"),
            ("impl ORs GrantKeyItem result via cmovne", 0x144E2F421, "cmovne", "edi, r15d"),
            ("impl returns accumulated bool", 0x144E2F457, "movzx", "eax, dil"),
        ],
    )
    checks += check_branches(
        img,
        resolver,
        [
            ("soft resolver first resolve", 0x144DF29ED, "call", 0x1414AE5B0),
            ("soft resolver null-check load", 0x144DF2A09, "call", 0x1414D5A90),
            ("soft resolver retry resolve", 0x144DF2A11, "call", 0x1414AE5B0),
            ("soft resolver validates class BCS_SkillItemDataAsset", 0x144DF2A20, "call", skill_reg),
        ],
    )
    checks += check_branches(
        img,
        refresh,
        [
            ("RefreshSourceMap sets refreshed flag through DemoBuild", 0x144E29DD1, "call", addr["demo_build_stub"]),
            ("RefreshSourceMap enumerates Soul assets class", 0x144E29F36, "call", 0x144D063E0),
            ("RefreshSourceMap enumerates KeyItem assets class", 0x144E2A192, "call", 0x144D053B0),
            ("RefreshSourceMap inserts entries via helper", 0x144E2A0FE, "call", 0x144E27C80),
        ],
    )
    checks += check_insns(
        img,
        [
            ("RefreshSourceMap marks refreshed flag", 0x144E29DCA, "mov", "byte ptr [rcx + 0x3c0], 1"),
            ("RefreshSourceMap stores DemoBuild state", 0x144E29DDD, "mov", "byte ptr [rsi + 0x3c1], al"),
        ],
    )
    checks += check_branches(
        img,
        find_def,
        [
            ("FindKeyItemDef calls DemoBuild when stale", 0x144E2CFF9, "call", addr["demo_build_stub"]),
            ("FindKeyItemDef refreshes source map", 0x144E2D00B, "call", refresh),
            ("FindKeyItemDef looks up source map +0x370", 0x144E2D01A, "call", 0x144C67FE0),
        ],
    )
    checks += check_insns(
        img,
        [("FindKeyItemDef loads source map at this+0x370", 0x144E2D010, "lea", "rcx, [rsi + 0x370]")],
    )
    checks += check_branches(
        img,
        grant,
        [
            ("GrantKeyItem reads PlayerProgress", 0x144E2E24F, "call", 0x144E2DC40),
            ("GrantKeyItem challenge-mode gate", 0x144E2E25C, "call", 0x144E0C540),
            ("GrantKeyItem resolves key definition", 0x144E2E26B, "call", find_def),
            ("GrantKeyItem checks battle/achievement subsystem", 0x144E2E28B, "call", 0x142F057B0),
            ("GrantKeyItem resolves progress helper", 0x144E2E298, "call", 0x144DE9EC0),
            ("GrantKeyItem FNameEq KEY_SILVER", 0x144E2E2AF, "call", 0x14130A6E0),
            ("GrantKeyItem FNameEq KEY_GOLD", 0x144E2E2C2, "call", 0x14130A6E0),
            ("GrantKeyItem FNameEq KEY_GODDESS_FRAGMENT", 0x144E2E2D5, "call", 0x14130A6E0),
            ("GrantKeyItem special-key notify helper", 0x144E2E2EA, "call", 0x144DD9DE0),
            ("GrantKeyItem grows current-key array", 0x144E2E330, "call", 0x14113F360),
            ("GrantKeyItem grows ever-key array", 0x144E2E389, "call", 0x14113F360),
            ("GrantKeyItem resolves callback object", 0x144E2E3D1, "call", 0x144E0C900),
            ("GrantKeyItem invokes callback for definition entry", 0x144E2E3E1, "call", 0x144E136C0),
            ("GrantKeyItem skips broadcast if already in both arrays", 0x144E2E417, "jmp", 0x144E2E3F4),
            ("GrantKeyItem broadcasts key change", 0x144E2E3FD, "call", 0x142302EB0),
        ],
    )
    checks += check_insns(
        img,
        [
            ("GrantKeyItem current-key array element check", 0x144E2E2EF, "lea", "rdi, [rbp + 0xc8]"),
            ("GrantKeyItem ever-key array element check", 0x144E2E348, "lea", "rdi, [rbp + 0xd8]"),
            ("GrantKeyItem dedupe flag starts false", 0x144E2E2F6, "xor", "r10b, r10b"),
            ("GrantKeyItem tests new-current flag before broadcast", 0x144E2E412, "test", "r10b, r10b"),
        ],
    )
    checks += check_insns(
        img,
        [
            ("KEY_SILVER FName text at 0x14793d2a0", 0x144E2E2A5, "lea", "rdx, [rip + 0x2b0eff4]"),
            ("KEY_GOLD FName text at 0x14793cd58", 0x144E2E2B8, "lea", "rdx, [rip + 0x2b0ea99]"),
            ("KEY_GODDESS_FRAGMENT FName text at 0x147939960", 0x144E2E2CB, "lea", "rdx, [rip + 0x2b0b68e]"),
        ],
    )
    checks += check_rip_targets(
        img,
        [
            ("GrantKeyItem KEY_SILVER string", 0x144E2E2A5, addr["key_silver_fname"]),
            ("GrantKeyItem KEY_GOLD string", 0x144E2E2B8, addr["key_gold_fname"]),
            ("GrantKeyItem KEY_GODDESS_FRAGMENT string", 0x144E2E2CB, addr["key_goddess_fname"]),
        ],
    )

    # Class registrations and constructors.
    checks += check_rip_targets(
        img,
        [
            ("KeyItem class registration ctor pointer", 0x144D0541B, key_ctor),
            ("SkillItem class registration ctor pointer", 0x144CFF48F, skill_ctor_wrap),
        ],
    )
    checks += check_insns(
        img,
        [
            ("KeyItem class allocation size 0xa0", 0x144D05449, "mov", "dword ptr [rsp + 0x20], 0xa0"),
            ("SkillItem class allocation size 0x138", 0x144CFF4BD, "mov", "dword ptr [rsp + 0x20], 0x138"),
        ],
    )
    checks += check_branches(
        img,
        key_reg,
        [("KeyItem class calls generic class registration", 0x144D05451, "call", 0x1413EC640)],
    )
    checks += check_branches(
        img,
        skill_reg,
        [("SkillItem class calls generic class registration", 0x144CFF4C5, "call", 0x1413EC640)],
    )
    checks += check_branches(
        img,
        skill_ctor_wrap,
        [("SkillItem ctor wrapper jumps to real ctor", 0x144D1024E, "jmp", skill_ctor)],
    )
    checks += check_insns(
        img,
        [
            ("KeyItem ctor default enabled byte +0x28=1", 0x144D0ECC5, "mov", "byte ptr [rbx + 0x28], 1"),
            ("KeyItem ctor zeroes ID register", 0x144D0ECD0, "xor", "edi, edi"),
            ("KeyItem ctor zeroes +0x2c ID qword", 0x144D0ECD2, "mov", "qword ptr [rbx + 0x2c], rdi"),
            ("KeyItem ctor zeroes GrantOnFamDefeatedBy +0x78", 0x144D0ED04, "mov", "qword ptr [rbx + 0x78], rdi"),
            ("KeyItem ctor zeroes +0x80 soft ptr extra", 0x144D0ED0F, "mov", "qword ptr [rbx + 0x80], rdi"),
            ("KeyItem ctor zeroes +0x88 soft ptr extra", 0x144D0ED08, "mov", "qword ptr [rbx + 0x88], rdi"),
            ("SkillItem ctor zeroes ID register", 0x144D11E9D, "xor", "edi, edi"),
            ("SkillItem ctor initialises +0x34 dword ID to 0", 0x144D11EA3, "mov", "dword ptr [rbx + 0x34], edi"),
            ("SkillItem ctor initialises +0x30 word to 1", 0x144D11E89, "mov", "word ptr [rbx + 0x30], 1"),
        ],
    )
    checks += check_rip_targets(
        img,
        [
            ("KeyItem ctor vtable pointer", 0x144D0ECBE, 0x1479127D8),
            ("SkillItem ctor primary vtable pointer", 0x144D11E82, 0x1479010A8),
            ("SkillItem ctor secondary pointer at +0x28", 0x144D11E96, 0x147901348),
        ],
    )

    summary = summarize_insn_checks(checks)
    impl_branches = img.branches(impl)
    return {
        "summary": summary,
        "all_checks_passed": summary["failed"] == [],
        "wrapper": {
            "va": wrapper,
            "true_extent": img.true_extent(wrapper),
            "branches": img.branches(wrapper),
        },
        "impl": {
            "va": impl,
            "true_extent": img.true_extent(impl),
            "branches": [
                {**b, "hex_target": hex(b["target"])}
                for b in impl_branches
            ],
            "semantics": {
                "early_false": "item == null or dword[item+0x34] == 0",
                "map_refresh": "if byte[this+0x3c0]==0 or byte[this+0x3c1]!=DemoBuild() then RefreshSourceMap(this)",
                "source_map": "this+0x370 TSet; entry object at entry+8; skip null objects, null soft field obj+0x80, null resolver result, or resolved+0x34 != item+0x34",
                "collect": "append entry key qword[entry] (8-byte element) for every match",
                "aggregate": "result = OR over collected keys of GrantKeyItem(this, key); free temp array; return bool",
                "confidence": "high (full linear disassembly 0x144e2f190-0x144e2f47e)",
            },
        },
        "soft_resolver": {
            "va": resolver,
            "true_extent": img.true_extent(resolver),
            "branches": img.branches(resolver),
            "semantics": "resolve TSoftObjectPtr at rcx (asset+0x78): try 0x1414ae5b0; if null and rdi+8 non-null retry after 0x1414d5a90; verify returned object is-a BCS_SkillItemDataAsset (class reg 0x144cff420) via class cast check",
        },
        "refresh_source_map": {
            "va": refresh,
            "true_extent": img.true_extent(refresh),
            "sexagesimal_calls": [
                b for b in img.branches(refresh)
                if b["target"] in (0x144D063E0, 0x144D053B0, 0x144E27C80, addr["demo_build_stub"])
            ],
            "semantics": "sets byte[this+0x3c0]=1, stores DemoBuild() result in byte[this+0x3c1], resets maps at this+0x320 and this+0x370, enumerates Soul classes (0x144d063e0) and KeyItem classes (0x144d053b0), and inserts entries through 0x144e27c80",
        },
        "find_key_item_def": {
            "va": find_def,
            "true_extent": img.true_extent(find_def),
            "branches": img.branches(find_def),
            "semantics": "if byte[this+0x3c0]==0 or byte[this+0x3c1]!=DemoBuild() then RefreshSourceMap(this); return qword[*(void**)0x144c67fe0(&this->map_370, key)] or null",
        },
        "grant_key_item": {
            "va": grant,
            "true_extent": img.true_extent(grant),
            "branches": img.branches(grant),
            "semantics": {
                "challenge_gate": "progress=0x144e2dc40(this); if progress!=null and 0x144e0c540(progress) true -> return false",
                "def_lookup": "def=FindKeyItemDef(this,key); if null -> return false",
                "special_key_notify": "if 0x142f057b0(this) non-null, rdi=0x144de9ec0(helper); if rdi non-null and key FName equals KEY_SILVER/KEY_GOLD/KEY_GODDESS_FRAGMENT -> 0x144dd9de0(rdi,key,1)",
                "dedupe_append": "append key to current keys this+0xc8 unless already present (r10b=1 only if appended); then append key to ever keys this+0xd8 unless already present",
                "callbacks": "re-get progress via 0x144e2dc40(this); if non-null iterate def->entries [def+0x68], count [def+0x70], stride 0x28; if entry+8 non-null, obj=0x144e0c900(entry), if obj non-null call 0x144e136c0(progress,obj)",
                "broadcast": "broadcast at this+0x58 via 0x142302eb0 unless key was already present in BOTH current and ever arrays; then return true",
            },
        },
        "key_item_class": {
            "registration_va": key_reg,
            "class_size": 0xA0,
            "ctor_va": key_ctor,
            "true_extent": img.true_extent(key_ctor),
            "field_layout_inferred": {
                "+0x28": "enabled byte default 1",
                "+0x2c": "KeyItemID qword (low dword ID; default 0)",
                "+0x38": "FText #1",
                "+0x48": "FText #2",
                "+0x78": "GrantOnFamDefeatedBy TSoftObjectPtr (24 bytes, +0x78..+0x90; +0x80 checked non-null before resolve)",
            },
        },
        "skill_item_class": {
            "registration_va": skill_reg,
            "class_size": 0x138,
            "ctor_wrapper_va": skill_ctor_wrap,
            "ctor_va": skill_ctor,
            "true_extent": img.true_extent(skill_ctor),
            "field_layout_inferred": {
                "+0x28": "secondary vtable pointer",
                "+0x30": "word default 1",
                "+0x34": "dword item ID, default 0; compared by GrantOnFamDefeatedBy source matching; data extractor field item_id; property-name binding not present in stripped exe (high-confidence offset inference)",
            },
        },
        "key_fname_strings": {
            "KEY_SILVER": {
                "va": addr["key_silver_fname"],
                "utf16": img.read(addr["key_silver_fname"], 20).decode("utf-16le", "replace"),
                "utf16_count": img.data.count("KEY_SILVER".encode("utf-16le")),
            },
            "KEY_GOLD": {
                "va": addr["key_gold_fname"],
                "utf16": img.read(addr["key_gold_fname"], 16).decode("utf-16le", "replace"),
                "utf16_count": img.data.count("KEY_GOLD".encode("utf-16le")),
            },
            "KEY_GODDESS_FRAGMENT": {
                "va": addr["key_goddess_fname"],
                "utf16": img.read(addr["key_goddess_fname"], 40).decode("utf-16le", "replace"),
                "utf16_count": img.data.count("KEY_GODDESS_FRAGMENT".encode("utf-16le")),
            },
        },
        "failed_checks": summary["failed"],
    }


def verify_dossier(img: PEImage, doc: dict, doc_path: str, addr: dict):
    errors = []
    warnings = []
    checks = {
        "exe": 0,
        "functions": 0,
        "slot84_vtables": 0,
        "wrappers": 0,
        "stubs": 0,
        "strings": 0,
        "features": 0,
        "entry_bytes": 0,
    }

    exe = doc.get("exe", {})
    if exe.get("sha256") != img.sha256:
        errors.append(
            "exe sha256 mismatch doc=%s actual=%s" % (exe.get("sha256"), img.sha256)
        )
    if exe.get("size") != img.size:
        errors.append("exe size mismatch doc=%s actual=%s" % (exe.get("size"), img.size))
    if exe.get("image_base") != img.base:
        errors.append(
            "image base mismatch doc=%s actual=0x%x" % (exe.get("image_base"), img.base)
        )
    checks["exe"] += 3

    functions = doc.get("functions", {})
    wrapper_map = doc.get("wrapper_map", {})
    extents = {}
    for key, fn in functions.items():
        va = fn.get("va")
        if not isinstance(va, int):
            errors.append("function %s has non-integer va" % key)
            continue
        sec = img.section_of(va)
        if sec is None or not sec["exec"]:
            errors.append("function %s VA 0x%x not in executable section" % (key, va))
        if fn.get("rva") is not None and fn["rva"] != va - img.base:
            errors.append("function %s rva mismatch" % key)
        h = img.entry_hash32(va)
        if fn.get("entry_sha256_32") != h:
            errors.append(
                "function %s entry_sha256_32 mismatch: doc=%s actual=%s"
                % (key, fn.get("entry_sha256_32"), h)
            )
        if "entry_bytes_hex" in fn:
            actual_hex = img.read(va, len(fn["entry_bytes_hex"]) // 2).hex()
            if actual_hex != fn["entry_bytes_hex"]:
                errors.append("function %s entry_bytes_hex mismatch" % key)
            checks["entry_bytes"] += 1
        checks["functions"] += 1
        te = img.true_extent(va)
        extents[key] = te
        vt = fn.get("vtable_va")
        if vt:
            q = img.u64(vt + SLOT84_OFFSET)
            if q != va:
                errors.append(
                    "function %s slot84 vtable 0x%x[84]=0x%x != va 0x%x"
                    % (key, vt, q, va)
                )
            checks["slot84_vtables"] += 1

    slot_entries = []
    slot_counts = {}
    for kind in ("conditions", "commands"):
        slot_counts[kind] = len(doc.get("slot84_tables", {}).get(kind, []))
        for ent in doc.get("slot84_tables", {}).get(kind, []):
            va = ent.get("va")
            vt = ent.get("vtable_va")
            q = img.u64(vt + SLOT84_OFFSET) if vt else None
            h = img.entry_hash32(va) if va else None
            ok = q == va and (ent.get("entry_sha256_32") in (None, h))
            if not ok:
                errors.append(
                    "slot84_tables %s %s mismatch: vtable[84]=0x%x va=0x%x hash=%s"
                    % (kind, ent.get("name"), q or 0, va or 0, h)
                )
            slot_entries.append(
                {
                    "kind": kind,
                    "name": ent.get("name"),
                    "va": va,
                    "vtable[84]": q,
                    "entry_sha256_32_match": ent.get("entry_sha256_32") in (None, h),
                }
            )
            checks["slot84_vtables"] += 1

    wrappers = []
    for key, w in wrapper_map.items():
        va = w["wrapper_va"]
        impl_va = w["impl_va"]
        ext = img.true_extent(va)
        brs = img.branches(va)
        direct = any(b["target"] == impl_va for b in brs)
        if not direct:
            errors.append(
                "wrapper %s (0x%x): impl 0x%x not in direct branches %s"
                % (key, va, impl_va, [hex(b["target"]) for b in brs])
            )
        if w.get("wrapper_sha256_32") and w["wrapper_sha256_32"] != img.entry_hash32(va):
            errors.append("wrapper %s wrapper_sha256_32 mismatch" % key)
        if w.get("impl_key") in functions and functions[w["impl_key"]].get("va") != impl_va:
            errors.append("wrapper %s impl_key va mismatch" % key)
        wrappers.append(
            {
                "key": key,
                "wrapper_va": va,
                "impl_key": w.get("impl_key"),
                "impl_va": impl_va,
                "direct": direct,
                "true_extent": ext,
                "actual_branches": brs,
            }
        )
        checks["wrappers"] += 1

    # Call-edge classification (independent, chained-unwind aware).
    calls_total = 0
    calls_external = 0
    calls_internal = 0
    calls_notfound = 0
    halo_by_function = {}
    internal_by_function = {}
    for key, fn in functions.items():
        va = fn.get("va")
        brs = img.branches(va)
        ext_targets = {b["target"] for b in brs if not b["internal"]}
        all_targets = {b["target"] for b in brs}
        for c in fn.get("calls", []):
            t = c["va"] if isinstance(c, dict) else c
            calls_total += 1
            if t in ext_targets:
                calls_external += 1
            elif t in all_targets:
                calls_internal += 1
                internal_by_function.setdefault(key, []).append(t)
            else:
                calls_notfound += 1
                halo_by_function.setdefault(key, []).append(t)

    # Stubs.
    stubs_out = {}
    for key, stub in doc.get("stubs", {}).items():
        va = stub["va"]
        n = len(stub.get("bytes_hex", "")) // 2
        actual = img.read(va, n).hex()
        if actual != stub.get("bytes_hex"):
            errors.append(
                "stub %s bytes mismatch doc=%s actual=%s"
                % (key, stub.get("bytes_hex"), actual)
            )
        insns = img._decode(va, max_bytes=0x40)[0]
        actual_disasm = "; ".join(
            (i.mnemonic if not i.op_str else i.mnemonic + " " + i.op_str) for i in insns
        )
        stubs_out[key] = {
            "va": va,
            "doc_bytes_hex": stub.get("bytes_hex"),
            "actual_bytes_hex": actual,
            "doc_disasm": stub.get("disasm"),
            "actual_disasm": actual_disasm,
            "actual_instructions": [
                {
                    "va": int(i.address),
                    "mnemonic": i.mnemonic,
                    "op_str": i.op_str,
                    "bytes": bytes(i.bytes).hex(),
                }
                for i in insns
            ],
            "doc_called_by": stub.get("called_by"),
        }
        checks["stubs"] += 1

    # Strings.
    strings_out = {}
    for key, item in doc.get("strings", {}).items():
        token = item.get("token", key)
        actual = check_string(img, token)
        ok = True
        if item.get("ascii_count") is not None and actual["ascii_count"] != item["ascii_count"]:
            ok = False
            errors.append(
                "string %s ascii_count doc=%s actual=%s"
                % (key, item["ascii_count"], actual["ascii_count"])
            )
        if item.get("utf16_count") is not None and actual["utf16_count"] != item["utf16_count"]:
            ok = False
            errors.append(
                "string %s utf16_count doc=%s actual=%s"
                % (key, item["utf16_count"], actual["utf16_count"])
            )
        if item.get("expected_absent") and (actual["ascii_found"] or actual["utf16_found"]):
            ok = False
            errors.append(
                "string %s expected absent but found ascii=%s utf16=%s"
                % (key, actual["ascii_found"], actual["utf16_found"])
            )
        strings_out[key] = {"token": token, "ok": ok, **actual}
        checks["strings"] += 1

    # Features coverage.
    feats = doc.get("features", {})
    tally = {}
    feature_missing = []
    for i in range(1, 22):
        uid = "U%02d" % i
        if uid not in feats:
            feature_missing.append(uid)
            errors.append("missing feature %s" % uid)
            continue
        f = feats[uid]
        st = f.get("status")
        tally[st] = tally.get(st, 0) + 1
        for fk in f.get("functions", []):
            if fk not in functions:
                errors.append("feature %s references unknown function %s" % (uid, fk))
        checks["features"] += 1

    # Verify stub caller claims directly against validated xrefs.
    demo_stub = addr["demo_build_stub"]
    direct_xrefs = img.validated_branch_xrefs(demo_stub)
    direct_sites = {g["insn_va"] for g in direct_xrefs["genuine"]}
    caller_claim_results = {}
    for name in ("cond_DemoBuild", "cmd_ApproveLevelAdvance", "cond_AdvanceConditionMetOnWin"):
        fn = functions.get(name)
        if not fn:
            caller_claim_results[name] = {"present": False}
            continue
        va = fn["va"]
        te = img.true_extent(va)
        brs = img.branches(va)
        direct = any(b["target"] == demo_stub for b in brs)
        # Was any decoded instruction address in this function a validated xref site?
        site_in_fn = [s for s in direct_sites if (va <= s < (te or va))]
        caller_claim_results[name] = {
            "va": va,
            "true_extent": te,
            "has_pdata": te is not None,
            "direct_branch_to_stub": direct,
            "validated_sites_in_fn": site_in_fn,
            "actual_branch_targets": sorted({b["target"] for b in brs}),
        }

    # Direct xrefs to stub whose containing function is not one of the 219 keys.
    return {
        "dossier_path": str(doc_path),
        "dossier_sha256": sha256_hex(Path(doc_path).read_bytes()),
        "errors": errors,
        "warnings": warnings,
        "check_counts": checks,
        "slot84_tables": {
            "conditions": slot_counts.get("conditions", 0),
            "commands": slot_counts.get("commands", 0),
            "total": sum(slot_counts.values()),
        },
        "functions": {
            "count": len(functions),
            "slot84_table_counts": {
                k: len(doc.get("slot84_tables", {}).get(k, []))
                for k in ("conditions", "commands")
            },
            "functions_with_pdata_extent": sum(1 for v in extents.values() if v is not None),
            "functions_without_pdata_start": sorted(
                k for k, v in extents.items() if v is None
            ),
            "functions_with_chained_extent": sum(
                1
                for k, fn in functions.items()
                if fn["va"] in img._pdata_index_by_begin
                and img.true_extent(fn["va"]) != img.pdata[img._pdata_index_by_begin[fn["va"]]]["end"]
            ),
        },
        "wrapper_map": {
            "count": len(wrappers),
            "all_direct": all(w["direct"] for w in wrappers),
            "wrappers": wrappers,
        },
        "calls": {
            "recorded_total": calls_total,
            "verified_external_direct": calls_external,
            "internal_continuation_targets": calls_internal,
            "not_found_in_decoded_function": calls_notfound,
            "functions_with_not_found": sorted(
                halo_by_function.keys(),
                key=lambda k: (-len(halo_by_function[k]), k),
            ),
            "not_found_count_by_function": {
                k: len(v) for k, v in sorted(halo_by_function.items())
            },
            "internal_by_function": {
                k: [hex(x) for x in v] for k, v in sorted(internal_by_function.items())
            },
            "diagnosis": (
                "p41 direct_calls() uses .pdata entry[1] without following chained UNW_FLAG_CHAININFO fragments; "
                "and for .pdata-less thunks falls back to a raw E8/E9 scan over 0x400 bytes, picking up call bytes from "
                "neighbouring functions.  The genuine call edges still verify; halo entries do not."
            ),
        },
        "stubs": stubs_out,
        "strings": strings_out,
        "features": {
            "present": sorted(feats.keys()),
            "missing": feature_missing,
            "status_tally_actual": tally,
            "status_tally_doc": doc.get("counts", {}).get("status_tally"),
            "tally_matches": tally == doc.get("counts", {}).get("status_tally"),
        },
        "demo_build_stub_caller_claims": caller_claim_results,
        "demo_build_stub_validated_xref_count": len(direct_xrefs["genuine"]),
        "demo_build_stub_validated_xref_sites": [g["insn_va"] for g in direct_xrefs["genuine"]],
        "demo_build_stub_raw_scan_rejected": [hex(x) for x in direct_xrefs["raw_false"]],
    }


def build_bytefacts(exe_path: str, dossier_path: str | None, doc_path: str | None):
    img = PEImage(exe_path)
    out = {
        "schema": "ps4.dgps4.p06_47_bytefacts.v1",
        "tool": TOOL,
        "version": VERSION,
        "task": "p06",
        "agent": 47,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "exe": {
            "sha256": img.sha256,
            "size": img.size,
            "image_base": img.base,
            "image_base_hex": hex(img.base),
            "text": {
                "va": hex(img._text_va),
                "raw_size": img._text["raw_size"] if img._text else 0,
            },
            "pdata_entries": len(img.pdata),
            "pdata_unique_begins": len(img.pdata_begins),
        },
        "u19_native": run_u19(img, ADDR),
        "u14_demobuild": run_u14(img, ADDR),
    }
    if dossier_path:
        doc = json.loads(Path(dossier_path).read_text(encoding="utf-8"))
        out["p41_dossier_check"] = verify_dossier(img, doc, dossier_path, ADDR)
        # Record the exact p41 stub correction.
        doc_stub = doc.get("stubs", {}).get("DemoBuild_bool_stub", {})
        out["u14_demobuild"]["demo_build_stub"]["p41_artifact_disasm"] = doc_stub.get("disasm")
        dc = out["p41_dossier_check"]
        n_recorded_calls = dc["calls"]["recorded_total"]
        n_no_pdata = len(dc["functions"]["functions_without_pdata_start"])
        n_internal = dc["calls"]["internal_continuation_targets"]
        out["p41_corrections"] = [
            {
                "field": "stubs.DemoBuild_bool_stub.disasm / features.U14.findings bytes",
                "p41_says": doc_stub.get("disasm"),
                "actual": "32 c0 c3 cc = xor al, al; ret; int3",
                "impact": "Semantic false predicate is unchanged; p41's `33 C0 = xor eax,eax` and feature prose `33 C0 C3` are wrong bytes/mnemonic.",
            },
            {
                "field": "stubs.DemoBuild_bool_stub.called_by",
                "p41_says": doc_stub.get("called_by"),
                "actual": dc["demo_build_stub_caller_claims"],
                "impact": (
                    "cond_DemoBuild is a 5-byte jmp thunk at 0x144d90f80 -> 0x144480680 (direct). "
                    "cmd_ApproveLevelAdvance does not branch to the stub or to 0x144e2e820; it calls 0x144e29b80 and then forces AL=0. "
                    "cond_AdvanceConditionMetOnWin does not call the stub directly; it tail-jumps 0x144e35e40 -> 0x144e2e820, which calls the stub at 0x144e2e8e3 (indirect chain)."
                ),
            },
            {
                "field": "functions.cmd_ApproveLevelAdvance.summary",
                "p41_says": doc.get("functions", {}).get("cmd_ApproveLevelAdvance", {}).get("summary"),
                "actual": (
                    "0x144d72660 calls 0x144e29b80 at 0x144d726fe (sets byte [rcx+0x31a]=1) and then executes xor al, al at 0x144d72703; "
                    "it always returns false and ignores the callee result."
                ),
                "impact": "ApproveLevelAdvance is a flag-set command returning false, not a bool-returning predicate.",
            },
            {
                "field": "functions.*.calls (%d entries)" % n_recorded_calls,
                "p41_says": "%d call edges (verified by p41_search_probe --check)" % n_recorded_calls,
                "actual": dc["calls"],
                "impact": (
                    "Reasons: (1) %d .pdata-less leaf/thunk functions are raw-scanned across 0x400 bytes, so many recorded 'calls' belong to following functions; "
                    "(2) p41's probe ignores chained unwind continuation fragments; (3) %d recorded targets are intra-function branches to continuation fragments. "
                    "Recorded genuine edges still match; call edge counts in p41 must not be used as coverage metrics, and GrantKeyItem/U19 bodies require chained-fragment decoding."
                    % (n_no_pdata, n_internal)
                ),
            },
        ]
    else:
        out["p41_dossier_check"] = None
        out["p41_corrections"] = None

    # Aggregate pass/fail for top-level convenience.
    u19_ok = out["u19_native"]["all_checks_passed"]
    u14_ok = (
        all(c.get("ok") for c in out["u14_demobuild"]["cmd_ApproveLevelAdvance"]["checks"])
        and all(c.get("ok") for c in out["u14_demobuild"]["cond_AdvanceConditionMetOnWin_chain"]["checks"])
        and out["u14_demobuild"]["demo_build_stub"]["bytes_hex"] == "32c0c3cc"
        and out["u14_demobuild"]["cond_DemoBuild_wrapper"]["is_jmp_thunk_to_stub"]
    )
    dossier_ok = True
    if out["p41_dossier_check"] is not None:
        dossier_ok = out["p41_dossier_check"]["errors"] == []
    out["result"] = {
        "u19_native_checks_passed": u19_ok,
        "u14_checks_passed": u14_ok,
        "p41_hard_invariants_errors": (
            len(out["p41_dossier_check"]["errors"])
            if out["p41_dossier_check"] is not None
            else None
        ),
        "pass": bool(u19_ok and u14_ok and dossier_ok),
    }
    return out


def print_summary(res: dict):
    print("%s v%s" % (TOOL, VERSION))
    exe = res["exe"]
    print("exe sha256=%s size=%d base=%s" % (exe["sha256"], exe["size"], exe["image_base_hex"]))
    u19 = res["u19_native"]
    print(
        "U19 native: %d/%d checks passed (failed=%d)"
        % (u19["summary"]["passed"], u19["summary"]["total"], len(u19["summary"]["failed"]))
    )
    for f in u19["summary"]["failed"]:
        print("  FAIL", f)
    u14 = res["u14_demobuild"]
    print(
        "U14 DemoBuild stub=%s disasm=%s wrapper_jmp=%s direct_xrefs=%d"
        % (
            u14["demo_build_stub"]["bytes_hex"],
            u14["demo_build_stub"]["disasm_correct"],
            u14["cond_DemoBuild_wrapper"]["is_jmp_thunk_to_stub"],
            u14["genuine_direct_callers_of_stub"]["count"],
        )
    )
    print(
        "U14 cmd_ApproveLevelAdvance: calls_stub_direct=%s always_false=%s"
        % (
            u14["cmd_ApproveLevelAdvance"]["calls_demo_build_stub_directly"],
            u14["cmd_ApproveLevelAdvance"]["always_returns_false"],
        )
    )
    dc = res.get("p41_dossier_check")
    if dc:
        print(
            "p41 dossier: functions=%d wrappers=%d slot84=%d strings=%d features=%d hard_errors=%d"
            % (
                dc["functions"]["count"],
                dc["wrapper_map"]["count"],
                dc["slot84_tables"]["total"],
                len(dc["strings"]),
                len(dc["features"]["present"]),
                len(dc["errors"]),
            )
        )
        c = dc["calls"]
        print(
            "p41 calls: recorded=%d verified_external=%d internal_continuation=%d not_found=%d (funcs_with_not_found=%d)"
            % (
                c["recorded_total"],
                c["verified_external_direct"],
                c["internal_continuation_targets"],
                c["not_found_in_decoded_function"],
                len(c["functions_with_not_found"]),
            )
        )
        print(
            "p41 DemoBuild caller claims: "
            + ", ".join(
                "%s=%s" % (k, v.get("direct_branch_to_stub"))
                for k, v in dc["demo_build_stub_caller_claims"].items()
            )
        )
        for e in dc["errors"][:20]:
            print("  HARD-ERROR", e)
    print("RESULT:", "PASS" if res["result"]["pass"] else "FAIL")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=DEFAULT_EXE, help="shipping exe path")
    ap.add_argument("--dossier", default=None, help="p41 analysis/rev/search_functions.json")
    ap.add_argument("--doc", default=None, help="unused optional dossier markdown path")
    ap.add_argument("--emit", default=None, help="write bytefacts JSON to this path")
    ap.add_argument("--check", action="store_true", help="exit non-zero unless checks pass")
    args = ap.parse_args(argv)

    res = build_bytefacts(args.exe, args.dossier, args.doc)
    if args.emit:
        out_path = Path(args.emit)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
        print("wrote", out_path)
    print_summary(res)
    if args.check and not res["result"]["pass"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
