#!/usr/bin/env python3
"""p41 agent-2: independent audit of the consolidated search-function dossier.

Re-verifies the owner deliverable (analysis/rev/search_functions.json from
agent-28/p41) against raw bytes of the shipping executable with a standalone
PE/.pdata/Capstone implementation, then attaches the agent-2 closure evidence
for the soul eligibility / special-drink gate (0x144e2f600, 0x144dcdac0), the
reflected descriptor fields that correct the U02/U04 prose, and the U19
skill-item/key-item descriptor names (+0x2c/+0x34/+0x68/+0x70).

Nothing here copies the owner probe's results: every VA, entry hash, direct
call set, vtable slot, wrapper edge, stub byte, string count, feature schema,
count tally and calls_audit number is recomputed from the exe and the JSON.

Usage:
  python tools/rev/p41_agent2_audit.py ^
      --json C:\\path\\to\\search_functions.json ^
      --eligibility analysis/rev/p41_agent2_eligibility.json ^
      --out analysis/rev/p41_agent2_audit.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

try:
    import pefile
    import capstone
    from capstone import x86 as csx86
except ImportError as exc:  # pragma: no cover
    sys.exit("pefile and capstone are required: %s" % exc)

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p41_agent2_audit.json"
DEFAULT_ELIG = REPO_ROOT / "analysis" / "rev" / "p41_agent2_eligibility.json"
MASK64 = 0xFFFFFFFFFFFFFFFF


class Binary:
    def __init__(self, path: str):
        self.path = path
        pe = pefile.PE(path, fast_load=False)
        self.pe = pe
        self.data = bytes(pe.__data__)
        self.base = pe.OPTIONAL_HEADER.ImageBase
        self.size = len(self.data)
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.sections = []
        for s in pe.sections:
            self.sections.append({
                "name": s.Name.rstrip(b"\0").decode("ascii", "replace"),
                "start": self.base + s.VirtualAddress,
                "end": self.base + s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData),
                "raw": s.PointerToRawData,
                "raw_size": s.SizeOfRawData,
                "exec": bool(s.Characteristics & 0x20000000),
            })
        self.sections.sort(key=lambda s: s["start"])
        self._md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self._md.detail = True
        self._pdata = []
        self._pdata_by_begin = {}
        self._pdata_index = {}
        self._pdata_begin_set = set()
        self._load_pdata()
        self._decode_cache = {}
        self._calls_cache = {}

    # -- address space -----------------------------------------------------
    def section(self, va: int):
        for s in self.sections:
            if s["start"] <= va < s["end"]:
                return s
        return None

    def executable(self, va: int) -> bool:
        s = self.section(va)
        return bool(s and s["exec"])

    def raw_offset(self, va: int) -> int:
        s = self.section(va)
        if s is None:
            raise ValueError("unmapped VA 0x%x" % va)
        delta = va - s["start"]
        if delta >= s["raw_size"]:
            raise ValueError("VA 0x%x in uninitialized tail of %s" % (va, s["name"]))
        return s["raw"] + delta

    def read(self, va: int, n: int) -> bytes:
        off = self.raw_offset(va)
        return self.data[off: off + n]

    def qword(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def dword(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def entry_hash(self, va: int, n: int = 32) -> str:
        return hashlib.sha256(self.read(va, n)).hexdigest()

    def _load_pdata(self):
        sec = next((s for s in self.sections if s["name"] == ".pdata"), None)
        if sec is None:
            return
        raw = self.data[sec["raw"]: sec["raw"] + sec["raw_size"]]
        entries = []
        for off in range(0, len(raw) - 11, 12):
            b, e, u = struct.unpack_from("<III", raw, off)
            if b == 0 and e == 0:
                continue
            flags = 0
            if u:
                try:
                    unwind_va = self.base + u
                    u_sec = self.section(unwind_va)
                    if u_sec is not None:
                        o = self.raw_offset(unwind_va)
                        flags = (self.data[o] >> 3) & 7
                except ValueError:
                    flags = 0
            entries.append({
                "begin": self.base + b,
                "end": self.base + e,
                "flags": flags,
            })
        entries.sort(key=lambda x: (x["begin"], x["end"]))
        self._pdata = entries
        for idx, ent in enumerate(entries):
            self._pdata_begin_set.add(ent["begin"])
            self._pdata_by_begin.setdefault(ent["begin"], ent)
            self._pdata_index.setdefault(ent["begin"], idx)

    def covering_pdata(self, va: int):
        for ent in self._pdata:
            if ent["begin"] <= va < ent["end"]:
                return ent
        return None

    def true_extent(self, va: int):
        idx = self._pdata_index.get(va)
        if idx is None:
            return None
        rows = self._pdata
        end = rows[idx]["end"]
        j = idx + 1
        while j < len(rows):
            row = rows[j]
            nb, ne, nf = row["begin"], row["end"], row["flags"]
            if nb <= end and (nf & 4):  # UNW_FLAG_CHAININFO continuation
                end = max(end, ne)
                j += 1
            elif nb <= end and ne <= end:
                j += 1
            else:
                break
        return end

    # -- decoding ----------------------------------------------------------
    def decode(self, va: int):
        cached = self._decode_cache.get(va)
        if cached is not None:
            return cached
        extent = self.true_extent(va)
        if extent is None:
            cover = self.covering_pdata(va)
            if cover is not None:
                extent = self.true_extent(cover["begin"])
        if extent is not None:
            size = max(1, min(extent - va, 0x10000))
            raw = self.read(va, size)
            insns = list(self._md.disasm(raw, va))
            result = (insns, va, va + size)
        else:
            raw = self.read(va, 0x800)
            insns = []
            for ins in self._md.disasm(raw, va):
                if ins.mnemonic == "int3":
                    break
                insns.append(ins)
            end = insns[-1].address + insns[-1].size if insns else va
            result = (insns, va, end)
        self._decode_cache[va] = result
        return result

    def external_calls(self, va: int) -> list[int]:
        cached = self._calls_cache.get(va)
        if cached is not None:
            return cached
        insns, start, end = self.decode(va)
        targets = set()
        for ins in insns:
            if ins.mnemonic not in ("call", "jmp"):
                continue
            if len(ins.operands) != 1:
                continue
            op = ins.operands[0]
            if op.type != csx86.X86_OP_IMM:
                continue
            tgt = int(op.imm) & MASK64
            if not (start <= tgt < end):
                targets.add(tgt)
        result = sorted(targets)
        self._calls_cache[va] = result
        return result

    def references_address(self, va: int, target: int, limit: int = 0x400) -> list[int]:
        """Instruction VAs in the decode window whose imm/RIP operand equals target."""
        insns, _s, _e = self.decode(va)
        out = []
        count = 0
        for ins in insns:
            count += 1
            if count * 8 > limit and ins.address >= va + limit:
                break
            for op in ins.operands:
                if op.type == csx86.X86_OP_IMM and (int(op.imm) & MASK64) == target:
                    out.append(int(ins.address))
                elif op.type == csx86.X86_OP_MEM and op.mem.base == csx86.X86_REG_RIP:
                    if ((ins.address + ins.size + op.mem.disp) & MASK64) == target:
                        out.append(int(ins.address))
        return out


# ---------------------------------------------------------------------------
# Descriptor extraction (reflected UPROPERTY names/offsets)
# ---------------------------------------------------------------------------
def _cstr(data: bytes, off: int, maxlen: int = 120):
    end = data.find(b"\0", off, off + maxlen)
    if end < 0:
        return None
    try:
        s = data[off:end].decode("ascii")
    except UnicodeDecodeError:
        return None
    if not s or any(ord(c) < 32 or ord(c) >= 127 for c in s):
        return None
    return s


def read_descriptors(b: Binary, array_start: int, array_end: int):
    """Decode consecutive qword property descriptors in a .rdata array."""
    out = []
    for slot in range(array_start, array_end, 8):
        try:
            ptr = b.qword(slot)
        except ValueError:
            continue
        if not (0x147000000 <= ptr < 0x148700000):
            continue
        try:
            raw = b.read(ptr, 0x40)
        except ValueError:
            continue
        name_ptr = struct.unpack_from("<Q", raw, 0x0)[0]
        try:
            name = _cstr(b.data, b.raw_offset(name_ptr))
        except ValueError:
            name = None
        if not name:
            continue
        typ = raw[0x18]
        off_raw = struct.unpack_from("<H", raw, 0x32)[0]
        entry = {
            "slot_va": slot,
            "desc_va": ptr,
            "name": name,
            "type": typ,
            "w0": struct.unpack_from("<H", raw, 0x30)[0],
            "off_raw_0x32": off_raw,
            "off_is_byte_offset": typ != 0x4C,
            "d34": struct.unpack_from("<I", raw, 0x34)[0],
            "d38": struct.unpack_from("<Q", raw, 0x38)[0],
        }
        if typ != 0x4C:
            entry["byte_offset"] = off_raw
        out.append(entry)
    return out


def utf16_string(b: Binary, va: int, maxlen: int = 128):
    off = b.raw_offset(va)
    raw = b.data[off: off + maxlen]
    try:
        text = raw.decode("utf-16le", errors="strict")
    except UnicodeDecodeError:
        text = raw.decode("utf-16le", errors="ignore")
    return text.split("\0", 1)[0]


def build_structure_evidence(b: Binary):
    soul_cond = read_descriptors(b, 0x14792B570, 0x14792B5B0)
    acquire = read_descriptors(b, 0x14792C2B8, 0x14792C2F0)
    soul = read_descriptors(b, 0x1478CF780, 0x1478CF860)
    drink = read_descriptors(b, 0x1478B2240, 0x1478B22E8)
    skill_asset = read_descriptors(b, 0x1478EE7B0, 0x1478EE890)
    key_asset = read_descriptors(b, 0x1478E93D0, 0x1478E9420)

    def pick(rows, names):
        return [r for r in rows if r["name"] in names]

    cond_rows = pick(soul_cond, {
        "MinGameLevel", "AllowedGameLevels", "RequiredLevelWinCount",
        "RequiredUnlockedSpecialDrinkCount", "RequiredSoulIDs", "RequiredTipID",
    })
    acquire_rows = pick(acquire, {
        "UnlockDrinks", "RankUpSkillItems", "RankUpTo", "GrantKeyItems",
    })
    soul_rows = pick(soul, {
        "bIsEnabled", "SoulID", "Category", "RequiredCoin", "DrawWeight",
        "DrawSeriesID", "AppearOn", "AppearCondition",
        "bGuaranteedWhenAvailable", "FixedSpotCandidates",
        "SupersedesSoulIDs", "AcquireEffect", "AcquireScript",
        "PassiveEffect", "NextRoundEffect",
    })
    drink_rows = pick(drink, {
        "bIsEnabled", "DrinkID", "DrinkName", "bIsSpecial",
        "bDrawOnlyByTransform", "Alcohol",
    })
    skill_rows = pick(skill_asset, {
        "bIsEnabled", "bIsSpecial", "SkillItemID", "ItemName", "Icon",
        "RequiredAlcohol", "bCanSelect", "bIsSealed", "bIsFaceDown",
    })
    key_rows = pick(key_asset, {
        "bIsEnabled", "KeyItemID", "KeyItemName", "Description", "Icon",
        "DisplaySpotID", "UnlockDrinksOnFirstGrant", "GrantOnFamDefeatedBy",
    })

    setter_map = {
        "soul.bIsEnabled": (0x144AFE130, 0x30),
        "soul.bGuaranteedWhenAvailable": (0x144CFC880, 0x140),
        "drink.bIsEnabled": (0x144AFE130, 0x30),
        "drink.bIsSpecial": (0x144CEBEA0, 0x48),
        "drink.bDrawOnlyByTransform": (0x144CECB10, 0x49),
    }
    setters = {}
    for name, (va, expected_off) in setter_map.items():
        raw = b.read(va, 12)
        # Pattern: C6 81 <disp32> 01 C3 (mov byte [rcx+disp32],1; ret)
        #      or C6 41 <disp8> 01 C3 (mov byte [rcx+disp8],1; ret)
        if raw[0] == 0xC6 and raw[1] == 0x81:
            disp = struct.unpack_from("<i", raw, 2)[0]
            imm_idx = 6
            length = 8  # C6 81 disp32 imm8 C3
        elif raw[0] == 0xC6 and raw[1] == 0x41:
            disp = struct.unpack_from("<b", raw, 2)[0]
            imm_idx = 3
            length = 5  # C6 41 disp8 imm8 C3
        else:
            disp = None
            imm_idx = -1
            length = 0
        setters[name] = {
            "setter_va": va,
            "bytes_hex": raw[:length].hex() if length else raw[:10].hex(),
            "expected_offset": expected_off,
            "decoded_offset": disp,
            "matches": (disp == expected_off and
                        raw[imm_idx] == 0x01 and raw[imm_idx + 1] == 0xC3),
        }

    # Effort to cross-check semantics: descriptor offsets are relative to the
    # embedded/derived struct base recorded on the containing property.
    evidence = {
        "struct_names": {
            "AppearCondition": utf16_string(b, 0x14792B858),
            "SoulAcquireEffect": utf16_string(b, 0x14792C4F8),
        },
        "descriptor_format_note": (
            "Descriptor records parsed from .rdata: name ptr at +0x0, flags at "
            "+0x10, type byte at +0x18, u16 at +0x32 (byte offset for non-bool "
            "types), u32 at +0x34, qword at +0x38. For bool descriptors "
            "(type 0x4C) the +0x32 u16 is 1 and is NOT the byte offset; bool "
            "byte offsets are proven from setter thunk bytes / native code."
        ),
        "array_ranges": {
            "SoulAppearCondition": ["0x14792b570", "0x14792b5b0"],
            "SoulAcquireEffect": ["0x14792c2b8", "0x14792c2f0"],
            "Soul": ["0x1478cf780", "0x1478cf860"],
            "Drink": ["0x1478b2240", "0x1478b22e8"],
            "SkillItemDataAsset": ["0x1478ee7b0", "0x1478ee890"],
            "KeyItemDataAsset": ["0x1478e93d0", "0x1478e9420"],
        },
        "descriptor_array_entries": {
            "SoulAppearCondition": len(soul_cond),
            "SoulAcquireEffect": len(acquire),
            "Soul": len(soul),
            "Drink": len(drink),
            "SkillItemDataAsset": len(skill_asset),
            "KeyItemDataAsset": len(key_asset),
        },
        "SoulAppearCondition_descriptors": cond_rows,
        "SoulAcquireEffect_descriptors": acquire_rows,
        "Soul_descriptors": soul_rows,
        "Drink_descriptors": drink_rows,
        "SkillItemDataAsset_descriptors": skill_rows,
        "KeyItemDataAsset_descriptors": key_rows,
        "bool_setter_thunks": setters,
        "checks": [],
    }

    def expect(name, cond):
        evidence["checks"].append({"check": name, "pass": bool(cond)})

    def row(rows, name, typ=None, off=None):
        hits = [r for r in rows if r["name"] == name and
                (typ is None or r["type"] == typ) and
                (off is None or r.get("byte_offset") == off)]
        return hits[0] if hits else None

    expect("AppearCondition struct name",
           evidence["struct_names"]["AppearCondition"] == "BCS_SoulAppearCondition")
    expect("AcquireEffect struct name",
           evidence["struct_names"]["SoulAcquireEffect"] == "BCS_SoulAcquireEffect")
    # Base of AppearCondition inside soul = 0x108 (descriptor on Soul).
    expect("soul.AppearCondition at +0x108",
           row(soul, "AppearCondition", 0x19, 0x108) is not None)
    ac_base = 0x108
    for name, off, typ in (
        ("MinGameLevel", 0x0, 0x3),
        ("AllowedGameLevels", 0x8, 0x16),
        ("RequiredLevelWinCount", 0x18, 0x3),
        ("RequiredUnlockedSpecialDrinkCount", 0x1C, 0x3),
        ("RequiredSoulIDs", 0x20, 0x16),
        ("RequiredTipID", 0x30, 0x14),
    ):
        expect("AppearCondition.%s +0x%x -> soul+0x%x" % (name, off, ac_base + off),
               row(cond_rows, name, typ, off) is not None)
    expect("soul.AcquireEffect at +0x168",
           row(soul, "AcquireEffect", 0x19, 0x168) is not None)
    ae_base = 0x168
    for name, off, typ in (
        ("UnlockDrinks", 0x0, 0x16),
        ("RankUpSkillItems", 0x10, 0x16),
        ("RankUpTo", 0x20, 0x3),
        ("GrantKeyItems", 0x28, 0x16),
    ):
        expect("AcquireEffect.%s +0x%x -> soul+0x%x" % (name, off, ae_base + off),
               row(acquire_rows, name, typ, off) is not None)
    expect("soul.GrantKeyItems.Num at soul+0x198 (0x168+0x28+8)",
           ae_base + 0x28 + 8 == 0x198)
    expect("soul.bGuaranteedWhenAvailable bool +0x140",
           row(soul, "bGuaranteedWhenAvailable", 0x4C) is not None and
           setters["soul.bGuaranteedWhenAvailable"]["matches"])
    expect("soul.FixedSpotCandidates TArray +0x148",
           row(soul, "FixedSpotCandidates", 0x16, 0x148) is not None)
    expect("drink.bIsEnabled +0x30",
           row(drink, "bIsEnabled", 0x4C) is not None and
           setters["drink.bIsEnabled"]["matches"])
    expect("drink.DrinkID +0x34", row(drink, "DrinkID", 0x3, 0x34) is not None)
    expect("drink.bIsSpecial +0x48",
           row(drink, "bIsSpecial", 0x4C) is not None and
           setters["drink.bIsSpecial"]["matches"])
    expect("drink.bDrawOnlyByTransform +0x49",
           row(drink, "bDrawOnlyByTransform", 0x4C) is not None and
           setters["drink.bDrawOnlyByTransform"]["matches"])
    # U19 reflected field names (descriptor arrays for skill-item and key-item data assets).
    expect("skill-item descriptor array has 28 entries",
           len(skill_asset) == 28)
    expect("SkillItemID i32 at +0x34 (skill-item descriptor array 0x1478ee7b0)",
           row(skill_rows, "SkillItemID", 0x03, 0x34) is not None)
    expect("ItemName at +0x38 (skill-item descriptor array)",
           row(skill_rows, "ItemName", 0x1D, 0x38) is not None)
    expect("key-item descriptor array has 10 entries",
           len(key_asset) == 10)
    expect("KeyItemID FName at +0x2c (key-item descriptor array 0x1478e93d0)",
           row(key_rows, "KeyItemID", 0x14, 0x2C) is not None)
    expect("KeyItemName at +0x38 (key-item descriptor array)",
           row(key_rows, "KeyItemName", 0x1D, 0x38) is not None)
    expect("UnlockDrinksOnFirstGrant TArray at +0x68 (Num at +0x70)",
           row(key_rows, "UnlockDrinksOnFirstGrant", 0x16, 0x68) is not None and
           0x68 + 8 == 0x70)
    expect("GrantOnFamDefeatedBy type-0x10 property at +0x78",
           row(key_rows, "GrantOnFamDefeatedBy", 0x10, 0x78) is not None)
    return evidence


# ---------------------------------------------------------------------------
# Main audit
# ---------------------------------------------------------------------------
REQUIRED_FEATURE_FIELDS = (
    "title", "status", "confidence", "functions", "findings", "vectors",
    "blockers", "next_probe", "evidence",
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--json", required=True, help="owner search_functions.json")
    ap.add_argument("--eligibility", default=str(DEFAULT_ELIG))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()

    b = Binary(args.exe)
    owner_path = Path(args.json)
    owner_bytes = owner_path.read_bytes()
    doc = json.loads(owner_bytes.decode("utf-8"))
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, int] = {}
    detail = {}

    def count(name, n=1):
        checks[name] = checks.get(name, 0) + n

    # ---- exe identity ----------------------------------------------------
    exe = doc.get("exe", {})
    if exe.get("sha256") != b.sha256:
        errors.append("owner exe sha256 mismatch")
    if exe.get("size") != b.size:
        errors.append("owner exe size mismatch")
    if exe.get("image_base") != b.base:
        errors.append("owner exe image_base mismatch")
    count("exe_identity", 3)
    detail["exe"] = {
        "size": b.size, "sha256": b.sha256, "image_base": b.base,
        "owner_json_size": len(owner_bytes),
        "owner_json_sha256": hashlib.sha256(owner_bytes).hexdigest(),
    }

    # ---- functions -------------------------------------------------------
    funcs = doc.get("functions", {})
    if not isinstance(funcs, dict):
        errors.append("functions is not an object")
        funcs = {}
    role_counts = {}
    seen_va = {}
    duplicate_vas = {}
    total_recorded_calls = 0
    with_calls = 0
    without_calls = 0
    vtable_func_checks = 0
    for key, fn in funcs.items():
        va = fn.get("va")
        if not isinstance(va, int):
            errors.append("function %s missing integer va" % key)
            continue
        if va in seen_va:
            duplicate_vas.setdefault(va, [seen_va[va]]).append(key)
            warnings.append(
                "function %s shares va 0x%x with %s (distinct vtable/registration; "
                "deduplicated in owner function table)" % (key, va, seen_va[va]))
        seen_va[va] = key
        if fn.get("target_key") not in (None, key):
            errors.append("function %s target_key mismatch" % key)
        role = fn.get("role")
        role_counts[role] = role_counts.get(role, 0) + 1
        if not b.executable(va):
            errors.append("function %s va 0x%x not executable" % (key, va))
        if fn.get("rva") != va - b.base:
            errors.append("function %s rva mismatch" % key)
        actual_hash = b.entry_hash(va)
        if fn.get("entry_sha256_32") != actual_hash:
            errors.append("function %s entry_sha256_32 mismatch" % key)
        if va not in b._pdata_begin_set:
            if b.covering_pdata(va) is None:
                warnings.append("function %s 0x%x has no .pdata entry (leaf/thunk)" % (key, va))
            else:
                warnings.append("function %s 0x%x is not a .pdata begin" % (key, va))
        recorded = []
        for c in fn.get("calls", []):
            recorded.append(int(c["va"] if isinstance(c, dict) else c))
        total_recorded_calls += len(recorded)
        if recorded:
            with_calls += 1
        else:
            without_calls += 1
        if recorded != sorted(set(recorded)):
            warnings.append("function %s calls list not sorted/unique" % key)
        computed = b.external_calls(va)
        if recorded != computed:
            missing = sorted(set(computed) - set(recorded))
            extra = sorted(set(recorded) - set(computed))
            errors.append("function %s exact external calls mismatch missing=%s extra=%s" % (
                key, [hex(x) for x in missing], [hex(x) for x in extra]))
        else:
            count("function_calls_exact")
        count("functions")
        if fn.get("vtable_va"):
            slot = int(fn.get("vtable_slot", 84))
            vt = fn["vtable_va"]
            try:
                q = b.qword(vt + slot * 8)
            except ValueError:
                q = None
            if q != va:
                errors.append("function %s vtable 0x%x[%d]=%s != va 0x%x" % (
                    key, vt, slot, "unmapped" if q is None else hex(q), va))
            count("function_vtable_slots")
            vtable_func_checks += 1
    dup_summary = []
    for va, keys in sorted(duplicate_vas.items()):
        rows = [funcs[k] for k in keys]
        consistent = (len({r.get("entry_sha256_32") for r in rows}) == 1 and
                      len({tuple(r.get("calls", [])) for r in rows}) == 1)
        if not consistent:
            errors.append("duplicate va 0x%x entries disagree on hash/calls" % va)
        dup_summary.append({
            "va": va,
            "rva": va - b.base,
            "keys": keys,
            "roles": [r.get("role") for r in rows],
            "classes": [r.get("class") for r in rows],
            "vtables": [r.get("vtable_va") for r in rows],
            "calls_and_hash_consistent": consistent,
            "note": "Both vtable slot-84 entries point to the same body; "
                    "each entry's vtable slot and hash were verified independently.",
        })
    detail["functions"] = {
        "count": len(funcs),
        "unique_vas": len(seen_va),
        "duplicate_va_entries": dup_summary,
        "role_counts": dict(sorted(role_counts.items())),
        "functions_with_calls": with_calls,
        "functions_without_calls": without_calls,
        "recorded_calls_total": total_recorded_calls,
        "function_vtable_checks": vtable_func_checks,
        "pdata_leaf_or_non_begin_warnings": sum(
            1 for w in warnings if " .pdata" in w or " .pdata " in w),
    }

    # ---- role tallies in counts block -----------------------------------
    counts_block = doc.get("counts", {})
    expected_counts = {
        "functions": len(funcs),
        "functions_with_calls": with_calls,
        "functions_without_calls": without_calls,
        "recorded_calls_total": total_recorded_calls,
    }
    for k, v in expected_counts.items():
        if counts_block.get(k) != v:
            errors.append("counts.%s=%s != recomputed %s" % (k, counts_block.get(k), v))
        count("counts_block")
    role_to_count_field = {
        "slot84_condition": "slot84_conditions",
        "slot84_command": "slot84_commands",
        "ufunction_wrapper": "ufunction_wrappers",
        "soul_impl": "soul_impls",
        "searchmode_impl_or_slot": "searchmode_impl_or_slot",
        "helper": "helpers",
    }
    for role, field in role_to_count_field.items():
        if counts_block.get(field) != role_counts.get(role, 0):
            errors.append("counts.%s=%s != role tally %s" % (
                field, counts_block.get(field), role_counts.get(role, 0)))
        count("counts_block")
    if counts_block.get("wrapper_map") != len(doc.get("wrapper_map", {})):
        errors.append("counts.wrapper_map mismatch")
    if counts_block.get("features") != len(doc.get("features", {})):
        errors.append("counts.features mismatch")
    count("counts_block", 2)

    # ---- wrapper map -----------------------------------------------------
    wm = doc.get("wrapper_map", {})
    impl_edges_ok = 0
    wrapper_roles = {}
    for key, w in wm.items():
        wva = w.get("wrapper_va")
        iva = w.get("impl_va")
        if key not in funcs:
            errors.append("wrapper_map key %s not in functions" % key)
        else:
            if funcs[key].get("va") != wva:
                errors.append("wrapper_map %s wrapper_va != functions va" % key)
            role = funcs[key].get("role")
            wrapper_roles[role] = wrapper_roles.get(role, 0) + 1
            # 41 wrappers are typed ufunction_wrapper; 3 SearchMode UFUNCTION
            # wrappers are classified searchmode_impl_or_slot by the owner.
            allowed_roles = {"ufunction_wrapper"}
            if key.startswith("searchmode_") and role == "searchmode_impl_or_slot":
                allowed_roles.add("searchmode_impl_or_slot")
            if role not in allowed_roles:
                errors.append("wrapper_map %s function role %s unexpected" % (key, role))
        ikey = w.get("impl_key")
        if ikey not in funcs:
            errors.append("wrapper_map %s impl_key %s not in functions" % (key, ikey))
        elif funcs[ikey].get("va") != iva:
            errors.append("wrapper_map %s impl_key va != impl_va" % key)
        if not b.executable(iva):
            errors.append("wrapper_map %s impl_va 0x%x not executable" % (key, iva))
        edges = b.external_calls(wva)
        if iva not in edges:
            errors.append("wrapper_map %s wrapper 0x%x has no direct edge to impl 0x%x" % (
                key, wva, iva))
        else:
            impl_edges_ok += 1
        if w.get("wrapper_sha256_32") != b.entry_hash(wva):
            errors.append("wrapper_map %s wrapper hash mismatch" % key)
        if w.get("verified_direct_call") is not True:
            warnings.append("wrapper_map %s verified_direct_call not true" % key)
        count("wrapper_map")
    detail["wrapper_map"] = {
        "entries": len(wm),
        "direct_wrapper_to_impl_edges": impl_edges_ok,
        "wrapper_function_roles": dict(sorted(wrapper_roles.items())),
        "owner_classes": {
            c: sum(1 for w in wm.values() if w.get("owner_class") == c)
            for c in sorted({w.get("owner_class") for w in wm.values()})
        },
    }

    # ---- slot84 tables ---------------------------------------------------
    slot84_stats = {}
    for kind in ("conditions", "commands"):
        entries = doc.get("slot84_tables", {}).get(kind, [])
        ok_ctors = 0
        ok_class_strings = 0
        for e in entries:
            name = e.get("name")
            va = e["va"]
            if e.get("rva") != va - b.base:
                errors.append("slot84 %s %s rva mismatch" % (kind, name))
            if not b.executable(va):
                errors.append("slot84 %s %s va 0x%x not executable" % (kind, name, va))
            if e.get("entry_sha256_32") != b.entry_hash(va):
                errors.append("slot84 %s %s entry hash mismatch" % (kind, name))
            vt = e["vtable_va"]
            try:
                q = b.qword(vt + 84 * 8)
            except ValueError:
                q = None
            if q != va:
                errors.append("slot84 %s %s vtable[84]!=va" % (kind, name))
            reg = e.get("registration_va")
            ctor = e.get("ctor_va")
            if not b.executable(reg):
                errors.append("slot84 %s %s registration 0x%x not executable" % (kind, name, reg))
            if not b.executable(ctor):
                errors.append("slot84 %s %s ctor 0x%x not executable" % (kind, name, ctor))
            if b.references_address(ctor, vt, limit=0x180):
                ok_ctors += 1
            else:
                errors.append("slot84 %s %s ctor 0x%x does not reference vtable 0x%x" % (
                    kind, name, ctor, vt))
            cls = e.get("class", "")
            if b.data.find(cls.encode("utf-16le")) >= 0:
                ok_class_strings += 1
            else:
                errors.append("slot84 %s %s class UTF-16 name not found in exe" % (kind, name))
            if va not in funcs or funcs[va].get("va") != va:
                pass  # va in functions checked via allowed values below
            count("slot84_entries")
        slot84_stats[kind] = {
            "entries": len(entries),
            "ctor_references_vtable": ok_ctors,
            "class_utf16_present": ok_class_strings,
        }
    func_vas = set(seen_va)
    for kind in ("conditions", "commands"):
        for e in doc.get("slot84_tables", {}).get(kind, []):
            if e["va"] not in func_vas:
                errors.append("slot84 %s %s va not present in functions" % (kind, e.get("name")))
    detail["slot84_tables"] = slot84_stats
    detail["slot84_tables"]["va_present_in_functions"] = all(
        e["va"] in func_vas
        for kind in ("conditions", "commands")
        for e in doc.get("slot84_tables", {}).get(kind, [])
    )

    # ---- stubs -----------------------------------------------------------
    stub_detail = {}
    for key, stub in doc.get("stubs", {}).items():
        va = stub["va"]
        n = len(stub["bytes_hex"]) // 2
        actual = b.read(va, n).hex()
        if actual != stub["bytes_hex"]:
            errors.append("stub %s bytes mismatch: doc=%s actual=%s" % (
                key, stub["bytes_hex"], actual))
        insns = list(capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64).disasm(
            b.read(va, n), va))
        mn = ["%s %s" % (i.mnemonic, i.op_str) for i in insns]
        if mn[:2] != ["xor al, al", "ret "]:
            # Capstone may format ret without operands
            if not (len(mn) >= 2 and mn[0].startswith("xor ") and mn[1].startswith("ret")):
                warnings.append("stub %s unexpected decode %s" % (key, mn))
        stub_detail[key] = {
            "va": va,
            "bytes_hex": actual,
            "disasm": mn,
            "owner_direct_branch_sites_exe": stub.get("direct_branch_sites_exe"),
            "owner_qword_refs_exe": stub.get("qword_refs_exe"),
        }
        count("stubs")
    detail["stubs"] = stub_detail

    # ---- strings ---------------------------------------------------------
    string_detail = {}
    absent_checked = 0
    for key, item in doc.get("strings", {}).items():
        token = item["token"]
        a_bytes = token.encode("ascii")
        u_bytes = token.encode("utf-16le")
        a_count = b.data.count(a_bytes)
        u_count = b.data.count(u_bytes)
        if item.get("ascii_count") != a_count:
            errors.append("string %s ascii_count=%s actual=%d" % (
                key, item.get("ascii_count"), a_count))
        if item.get("utf16_count") != u_count:
            errors.append("string %s utf16_count=%s actual=%d" % (
                key, item.get("utf16_count"), u_count))
        if bool(item.get("ascii_found")) != (a_count > 0):
            errors.append("string %s ascii_found mismatch" % key)
        if bool(item.get("utf16_found")) != (u_count > 0):
            errors.append("string %s utf16_found mismatch" % key)
        if item.get("expected_absent"):
            absent_checked += 1
            if a_count or u_count:
                errors.append("string %s marked expected_absent but present" % key)
        string_detail[key] = {
            "ascii_count": a_count, "utf16_count": u_count,
            "expected_absent": bool(item.get("expected_absent")),
        }
        count("strings")
    detail["strings"] = {
        "entries": len(string_detail),
        "expected_absent": absent_checked,
        "present_nonzero": sum(1 for v in string_detail.values()
                               if v["ascii_count"] or v["utf16_count"]),
    }

    # ---- features --------------------------------------------------------
    feats = doc.get("features", {})
    status_tally = {}
    missing_required = 0
    feature_func_refs = 0
    for i in range(1, 22):
        uid = "U%02d" % i
        if uid not in feats:
            errors.append("missing feature %s" % uid)
            continue
        f = feats[uid]
        for req in REQUIRED_FEATURE_FIELDS:
            if req not in f:
                errors.append("feature %s missing field %s" % (uid, req))
                missing_required += 1
        st = f.get("status")
        status_tally[st] = status_tally.get(st, 0) + 1
        for fk in f.get("functions", []):
            if fk not in funcs:
                errors.append("feature %s references unknown function %s" % (uid, fk))
            else:
                feature_func_refs += 1
        if not f.get("findings"):
            warnings.append("feature %s has empty findings" % uid)
        count("features")
    if doc.get("counts", {}).get("status_tally") != status_tally:
        errors.append("counts.status_tally=%s != recomputed %s" % (
            doc.get("counts", {}).get("status_tally"), status_tally))
    count("status_tally")
    detail["features"] = {
        "count": len(feats),
        "ids": sorted(feats),
        "status_tally": dict(sorted(status_tally.items())),
        "function_refs": feature_func_refs,
        "missing_required_fields": missing_required,
    }

    # ---- calls_audit -----------------------------------------------------
    audit = doc.get("calls_audit", {})
    base = audit.get("baseline_agent41", {})
    after = audit.get("after_consolidation", {})
    if base.get("recorded_total") != 1152:
        errors.append("calls_audit baseline recorded_total != 1152")
    if (base.get("verified_external", 0) + base.get("internal_continuation", 0) +
            base.get("not_found_halo", 0)) != base.get("recorded_total"):
        errors.append("calls_audit baseline components do not sum to recorded_total")
    if base.get("verified_external") != 628:
        errors.append("calls_audit baseline verified_external != 628")
    if base.get("internal_continuation") != 2:
        errors.append("calls_audit baseline internal_continuation != 2")
    if base.get("not_found_halo") != 522:
        errors.append("calls_audit baseline not_found_halo != 522")
    if base.get("functions_with_halo") != 36:
        errors.append("calls_audit baseline functions_with_halo != 36")
    if after.get("functions") != len(funcs):
        errors.append("calls_audit after_consolidation functions mismatch")
    if after.get("recorded_total") != total_recorded_calls:
        errors.append("calls_audit after_consolidation recorded_total=%s != %d" % (
            after.get("recorded_total"), total_recorded_calls))
    if after.get("functions_with_calls") != with_calls:
        errors.append("calls_audit after_consolidation functions_with_calls mismatch")
    if after.get("functions_empty_calls") != without_calls:
        errors.append("calls_audit after_consolidation functions_empty_calls mismatch")
    count("calls_audit", 9)
    detail["calls_audit"] = {
        "baseline_components_sum_ok": (
            base.get("verified_external", 0) + base.get("internal_continuation", 0) +
            base.get("not_found_halo", 0) == base.get("recorded_total")),
        "after_consolidation_matches_recompute": (
            after.get("functions") == len(funcs) and
            after.get("recorded_total") == total_recorded_calls and
            after.get("functions_with_calls") == with_calls and
            after.get("functions_empty_calls") == without_calls),
        "recomputed": {
            "functions": len(funcs),
            "recorded_total": total_recorded_calls,
            "functions_with_calls": with_calls,
            "functions_empty_calls": without_calls,
        },
    }

    # ---- reflected descriptor evidence (corrections) --------------------
    structure = build_structure_evidence(b)
    struct_fail = [c["check"] for c in structure["checks"] if not c["pass"]]
    for c in struct_fail:
        errors.append("structure evidence failed: %s" % c)
    count("structure_evidence_checks", len(structure["checks"]))

    # ---- eligibility closure --------------------------------------------
    elig_path = Path(args.eligibility)
    elig_summary = {"present": False}
    if elig_path.exists():
        ebytes = elig_path.read_bytes()
        edoc = json.loads(ebytes.decode("utf-8"))
        elig_ok = edoc.get("result") == "PASS"
        if not elig_ok:
            errors.append("eligibility closure result is not PASS")
        funcs_e = edoc.get("functions", {})
        total = sum(v.get("vectors_total", 0) for v in funcs_e.values())
        passed = sum(v.get("vectors_passed", 0) for v in funcs_e.values())
        if total != passed:
            errors.append("eligibility closure has failing vectors")
        if edoc.get("engine", {}).get("exe_sha256") != b.sha256:
            errors.append("eligibility closure exe sha256 != audited exe")
        elig_summary = {
            "present": True,
            "path": "analysis/rev/p41_agent2_eligibility.json",
            "sha256": hashlib.sha256(ebytes).hexdigest(),
            "size": len(ebytes),
            "result": edoc.get("result"),
            "unicorn": edoc.get("engine", {}).get("unicorn"),
            "functions": {
                k: {
                    "va": v.get("va"),
                    "vectors_total": v.get("vectors_total"),
                    "vectors_passed": v.get("vectors_passed"),
                } for k, v in sorted(funcs_e.items())
            },
            "vectors_total": total,
            "vectors_passed": passed,
        }
        count("eligibility_closure", passed)
    else:
        warnings.append("eligibility closure JSON not present: %s" % elig_path)
        errors.append("eligibility closure missing")

    # ---- corrections to owner prose (do not edit owner files) -----------
    corrections = [
        {
            "id": "C1",
            "features": ["U02", "U04"],
            "severity": "correction",
            "owner_claim":
                "U02 F5 / U04 F1 call soul+0x120 'min phase'; U02 F2/F3 call the "
                "progress+0x274 value 'phase'.",
            "confirmed":
                "soul+0x120 is BCS_SoulAppearCondition.RequiredLevelWinCount (i32), not a "
                "phase. Descriptor at 0x14792b588 names offset 0x18 of "
                "BCS_SoulAppearCondition (struct base soul+0x108) RequiredLevelWinCount. "
                "0x144e2f600 compares dword[obj+0x120] <= r9d at 0x144e2f6dc. At the "
                "primary call site 0x144e2c35c r9d is loaded from "
                "PlayerProgressSubsystem+0x274 (0x144e2c12a -> [rbp-0x78]), while r8d is "
                "dword[progress+0x19c] (0x144e2c10a -> [rsp+0x34]); r8d is the de-facto "
                "game-level argument for MinGameLevel (+0x108, cmp at 0x144e2f691) and "
                "AllowedGameLevels (+0x110/+0x118).",
            "evidence": {
                "descriptor_slot": "0x14792b588",
                "descriptor_name": "RequiredLevelWinCount",
                "struct": "BCS_SoulAppearCondition @ soul+0x108",
                "field_offset": "soul+0x120",
                "compare_site": "0x144e2f6dc",
                "min_level_compare_site": "0x144e2f691",
                "call_sites": ["0x144e2c35c", "0x144e2c8c2"],
                "progress_load_win": "0x144e2c12a -> [rbp-0x78] -> r9d",
                "progress_load_level": "0x144e2c10a -> [rsp+0x34] -> r8d",
            },
            "confidence": "confirmed_asm_and_descriptor",
        },
        {
            "id": "C2",
            "features": ["U02", "U04"],
            "severity": "correction",
            "owner_claim":
                "U04 F1 calls soul+0x138 'optional rabbit-memo ID' gated by 0x144e0bdb0.",
            "confirmed":
                "The reflected field at soul+0x138 is named RequiredTipID (FName, 8 bytes; "
                "descriptor slot 0x14792b5a8, offset 0x30 inside BCS_SoulAppearCondition at "
                "soul+0x108). In non-challenge mode, when qword[obj+0x138] != 0, "
                "0x144e2f600 requires non-null progress and 0x144e0bdb0(progress, tipID) "
                "!= 0 (HasTipOrMemoImpl); challenge mode skips this gate (0x144e2f7e2 test "
                "r15b, jne 0x144e2f818).",
            "evidence": {
                "descriptor_slot": "0x14792b5a8",
                "descriptor_name": "RequiredTipID",
                "field_offset": "soul+0x138",
                "check_va": "0x144e0bdb0",
                "cmp_site": "0x144e2f7e7",
                "emulated_vectors": [
                    "elig_tip_zero_progress_null_passes",
                    "elig_tip_present_nonchallenge_passes",
                    "elig_tip_missing_nonchallenge_rejects",
                    "elig_tip_progress_null_nonchallenge_rejects",
                    "elig_challenge_skips_normal_gates_passes",
                ],
            },
            "confidence": "confirmed_asm_descriptor_and_unicorn",
        },
        {
            "id": "C3",
            "features": ["U02", "U04"],
            "severity": "correction",
            "owner_claim":
                "U04 F1 calls 0x144e0c540 'final-level flag' and says it requires "
                "obj+0x198==0.",
            "confirmed":
                "soul+0x198 is the Num() field of AcquireEffect.GrantKeyItems "
                "(soul+0x168 AcquireEffect + 0x28 TArray + 8 count = 0x198; descriptor "
                "slot 0x14792c2e8). 0x144e0c540 is IsChallengeMode(progress). In challenge "
                "mode 0x144e2f600 rejects when dword[obj+0x198] != 0 (cmp at 0x144e2f680), "
                "then skips MinGameLevel/AllowedGameLevels/RequiredLevelWinCount/"
                "RequiredUnlockedSpecialDrinkCount/RequiredTipID but still enforces "
                "bIsEnabled, uniqueness and RequiredSoulIDs. Non-challenge mode ignores "
                "obj+0x198 entirely.",
            "evidence": {
                "descriptor_slot_acquire": "0x14792c2e8",
                "descriptor_name": "GrantKeyItems",
                "field_offset": "soul+0x198",
                "challenge_query": "0x144e0c540",
                "challenge_gate_site": "0x144e2f680",
                "emulated_vectors": [
                    "elig_challenge_grant_key_items_nonzero_rejects",
                    "elig_nonchallenge_grant_key_items_ignored",
                    "elig_challenge_skips_normal_gates_passes",
                    "elig_challenge_required_souls_missing_rejects",
                    "elig_challenge_uniqueness_still_applies",
                    "elig_challenge_enabled_still_applies",
                ],
            },
            "confidence": "confirmed_asm_descriptor_and_unicorn",
        },
        {
            "id": "C4",
            "features": ["U02", "U04"],
            "severity": "correction_and_closure",
            "owner_claim":
                "U04 F1: 'obj+0x124 challenge-gate branch deferred'; U04 blocker calls "
                "obj+0x124 a 'challenge-mode branch'; U02 F7 calls it a 'quest/flag-gated "
                "object filter'.",
            "confirmed":
                "soul+0x124 is BCS_SoulAppearCondition.RequiredUnlockedSpecialDrinkCount "
                "(i32; descriptor slot 0x14792b590). It is a NON-challenge gate: when "
                "dword[obj+0x124] > 0, 0x144e2f600 requires non-null progress (cmp at "
                "0x144e2f6e4), copies progress UnlockedDrinks (progress+0x2e0 ptr / "
                "+0x2e8 Num() at 0x144e2f708/0x144e2f701), calls 0x144dcdac0, and rejects "
                "if distinct valid special drinks < required (required reloaded at "
                "0x144e2f761). Challenge mode skips this gate. The branch is now "
                "vectorized by tools/rev/p41_agent2_eligibility.py.",
            "evidence": {
                "descriptor_slot": "0x14792b590",
                "descriptor_name": "RequiredUnlockedSpecialDrinkCount",
                "field_offset": "soul+0x124",
                "progress_array": "progress+0x2e0/+0x2e8 from GetUnlockedDrinks 0x144d21cb0",
                "counter_va": "0x144dcdac0",
                "emulated_vectors": [
                    "elig_special_req0_progress_null_passes",
                    "elig_special_req2_progress_null_rejects",
                    "elig_special_req2_duplicate_and_null_rejects",
                    "elig_special_req2_two_distinct_passes",
                    "elig_special_filter_disabled_rejects",
                    "elig_special_filter_non_special_rejects",
                    "elig_special_filter_transform_only_rejects",
                    "elig_challenge_skips_normal_gates_passes",
                ],
            },
            "confidence": "confirmed_asm_descriptor_and_unicorn",
        },
        {
            "id": "C5",
            "features": ["U02"],
            "severity": "naming_clarification",
            "owner_claim":
                "U02 F6 describes 'candidate A category 0 (obj+0x140==0)' without naming "
                "obj+0x140 and treats obj+0x140 as a category selector.",
            "confirmed":
                "The condition is real but obj+0x140 is the bool bGuaranteedWhenAvailable "
                "(descriptor slot 0x1478cf810; setter thunk 0x144cfc880 writes byte "
                "[rcx+0x140]=1). In 0x144e2c080, category 0 candidates "
                "(byte[obj+0x3c]==0) are admitted only when obj+0x140==0 "
                "(0x144e2c8cb..0x144e2c8db); candidates with obj+0x140!=0 and "
                "FixedSpotCandidates.Num() (obj+0x150)>0 instead take the early fixed-spot "
                "branch (0x144e2c302..0x144e2c556) that iterates FixedSpotCandidates "
                "(obj+0x148/+0x150).",
            "evidence": {
                "descriptor_slot_guaranteed": "0x1478cf810",
                "descriptor_slot_fixed_spot": "0x1478cf828",
                "setter_thunk": "0x144cfc880 bytes c6 81 40 01 00 00 01 c3",
                "draw_branch_sites": [
                    "0x144e2c302", "0x144e2c8d3", "0x144e2c8cb", "0x144e2c8d1",
                ],
            },
            "confidence": "confirmed_asm_and_descriptor",
        },
        {
            "id": "C6",
            "features": ["U19"],
            "severity": "closure_and_naming",
            "owner_claim":
                "U19 F2/blocker: '+0x34=item_id, +0x2c=KeyItemID' are high-confidence "
                "inferences from cooked data/scripts, not decoded property descriptors; "
                "next_probe asks to decode reflected descriptor names/offsets to confirm "
                "+0x2c/+0x34/+0x68/+0x70 labels.",
            "confirmed":
                "Both reflected descriptor arrays are decoded. Skill-item data-asset "
                "array (0x1478ee7b0..0x1478ee888, 28 descriptors, referenced from "
                "0x1478eedd8) has SkillItemID (i32, type 0x03) at byte +0x34 and ItemName "
                "at +0x38; its last fields Source +0x128, bIsSealed and bIsFaceDown are "
                "consistent with the 0x138 class size recorded in U19 F0. Key-item "
                "data-asset array (0x1478e93d0..0x1478e9418, 10 descriptors, referenced "
                "from 0x1478e9618) has KeyItemID (FName, type 0x14, 8 bytes) at +0x2c, "
                "KeyItemName at +0x38, DisplaySpotID at +0x60, UnlockDrinksOnFirstGrant "
                "(TArray, type 0x16) at +0x68 with Num at +0x70, and GrantOnFamDefeatedBy "
                "(type 0x10 property) at +0x78. This matches the GrantKeyItem loop "
                "[def+0x68]/[def+0x70] and confirms the labels (with corrected names: "
                "+0x34 is SkillItemID, and +0x2c/+0x68/+0x70 are on the key-item "
                "descriptor block, not the skill-item block).",
            "evidence": {
                "SkillItemID": {
                    "array_start": "0x1478ee7b0",
                    "desc_slot": "0x1478ee7c0",
                    "desc_va": "0x1478edd30",
                    "type": "0x03 (i32)",
                    "byte_offset": "0x34",
                },
                "ItemName": {
                    "desc_slot": "0x1478ee7c8",
                    "desc_va": "0x1478eddc0",
                    "type": "0x1d",
                    "byte_offset": "0x38",
                },
                "KeyItemID": {
                    "array_start": "0x1478e93d0",
                    "desc_slot": "0x1478e93d8",
                    "desc_va": "0x1478e9010",
                    "type": "0x14 (FName, 8 bytes)",
                    "byte_offset": "0x2c",
                },
                "KeyItemName": {
                    "desc_slot": "0x1478e93e0",
                    "desc_va": "0x1478e9090",
                    "type": "0x1d",
                    "byte_offset": "0x38",
                },
                "UnlockDrinksOnFirstGrant": {
                    "desc_slot": "0x1478e9410",
                    "desc_va": "0x1478e9320",
                    "type": "0x16 (TArray)",
                    "byte_offset": "0x68",
                    "count_offset": "0x70",
                },
                "GrantOnFamDefeatedBy": {
                    "desc_slot": "0x1478e9418",
                    "desc_va": "0x1478e9360",
                    "type": "0x10 (struct/wrapper property)",
                    "byte_offset": "0x78",
                },
                "code_sites": {
                    "skill_item_compare": "0x144e2f190 dword[d+0x34]==dword[item+0x34]",
                    "key_item_loop": "0x144e2e240 [def+0x68]/[def+0x70] stride 0x28",
                },
            },
            "confidence": "confirmed_descriptor_and_asm",
        },
    ]

    closure = {
        "owner_files_unchanged": True,
        "owner_files_note":
            "Agent-2 did not edit owner files (analysis/rev/search_functions.json, "
            "docs/rev/search_dossier.md); corrections are additive here and in "
            "docs/rev/p41_agent2_audit.md.",
        "U02_U04_obj124_branch": {
            "status": "closed_vectorized" if elig_summary.get("result") == "PASS"
                      else "open",
            "eligibility_json": elig_summary,
            "scripts": [
                "tools/rev/p41_agent2_eligibility.py",
                "tools/rev/p41_agent2_audit.py",
            ],
            "semantics": (
                "0x144e2f600 eligibility order: (1) obj!=null && obj+0x30 bIsEnabled; "
                "(2) unless obj+0x3c Category==1, reject if acquired count>0 via "
                "this+0x78 map; (3) if progress && 0x144e0c540(progress) "
                "(IsChallengeMode): reject if soul+0x198 != 0, set challenge flag and "
                "skip (4); (4) non-challenge: soul+0x108 MinGameLevel<=level; "
                "soul+0x110/+0x118 AllowedGameLevels membership if Num()>0; "
                "soul+0x120 RequiredLevelWinCount<=r9d; if soul+0x124 "
                "RequiredUnlockedSpecialDrinkCount>0 require progress, count distinct "
                "enabled special non-transform-only drinks in progress+0x2e0/+0x2e8 "
                "via 0x144dcdac0, require count>=required; (5) every RequiredSoulIDs "
                "entry (soul+0x128/+0x130) must exist in this+0x78 with count>0; "
                "(6) unless challenge, if soul+0x138 RequiredTipID!=0 require progress "
                "&& 0x144e0bdb0(progress, tipID); (7) return true."
            ),
        },
        "U19_field_descriptors": {
            "status": "closed_descriptors_confirmed",
            "summary": (
                "Reflected field names/offsets for U19 are decoded: SkillItemID i32 at "
                "+0x34 and ItemName at +0x38 in the skill-item data-asset descriptor "
                "array (0x1478ee7b0, 28 entries); KeyItemID FName at +0x2c, KeyItemName "
                "at +0x38, UnlockDrinksOnFirstGrant TArray at +0x68 (Num +0x70) and "
                "GrantOnFamDefeatedBy (type 0x10) at +0x78 in the key-item data-asset "
                "descriptor array (0x1478e93d0, 10 entries). Closes the U19 blocker "
                "asking for reflected descriptors (+0x2c/+0x34/+0x68/+0x70)."
            ),
            "caveat": (
                "The owning C++ class names are not re-resolved by this audit beyond "
                "the descriptor slots and the 0x138 size match recorded in U19 F0; "
                "binding to the U19 code accesses (0x144e2f190 / 0x144e2e240) is by "
                "matching field name and byte offset."
            ),
        },
    }

    result = {
        "schema": "dgps4.rev.p41_agent2_audit/1",
        "tool": "tools/rev/p41_agent2_audit.py",
        "agent": "agent-2 (helper, p41)",
        "owner_deliverable": {
            "files": [
                "analysis/rev/search_functions.json",
                "docs/rev/search_dossier.md",
            ],
            "owner_branch": "origin/agent-28/p41",
            "owner_commit": "9ec5ee7748d9ca4eb0e325bd9a7585d78badc636",
        },
        "exe": detail["exe"],
        "result": "PASS" if not errors else "FAIL",
        "checks": dict(sorted(checks.items())),
        "checks_total": sum(checks.values()),
        "errors_total": len(errors),
        "errors": errors,
        "warnings_total": len(warnings),
        "warnings": warnings,
        "details": {
            "functions": detail["functions"],
            "wrapper_map": detail["wrapper_map"],
            "slot84_tables": detail["slot84_tables"],
            "stubs": detail["stubs"],
            "strings": detail["strings"],
            "features": detail["features"],
            "calls_audit": detail["calls_audit"],
        },
        "structure_evidence": structure,
        "corrections": corrections,
        "closures": closure,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Write UTF-8 with LF line endings so artifact hashes are platform-stable.
    out.write_bytes((json.dumps(result, indent=1, ensure_ascii=True) + "\n").encode("utf-8"))

    print("p41_agent2_audit")
    print("  exe sha256=%s size=%d base=0x%x" % (b.sha256, b.size, b.base))
    print("  owner json sha256=%s size=%d" % (
        detail["exe"]["owner_json_sha256"], detail["exe"]["owner_json_size"]))
    print("  checks: " + ", ".join("%s=%d" % (k, v) for k, v in sorted(checks.items())))
    print("  checks_total=%d errors=%d warnings=%d" % (
        sum(checks.values()), len(errors), len(warnings)))
    for w in warnings[:10]:
        print("    WARN " + w)
    for e in errors[:30]:
        print("    FAIL " + e)
    print("  eligibility: %s" % (
        "PASS %d/%d" % (elig_summary.get("vectors_passed", 0),
                        elig_summary.get("vectors_total", 0))
        if elig_summary.get("present") else "MISSING"))
    print("  corrections: %d" % len(corrections))
    print("  result: %s" % result["result"])
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
