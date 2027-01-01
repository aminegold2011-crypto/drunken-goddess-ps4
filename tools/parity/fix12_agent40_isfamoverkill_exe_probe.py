#!/usr/bin/env python3
"""fix12 / agent-40: independent original-exe evidence for the IsFamOverkill player-busted gate.

Disassembles the original UE5.8 shipping executable (Capstone + pefile) and pins,
with exact VAs, the recovered semantics that gate the Fam overkill bonus:

  * IsFamOverkill 0x144df26b0 (Fam component [obj+0xb8]+0x340, Player component
    [obj+0xb0]+0x340, Rule [obj+0x2d0]+0xec with min 1 / default 10):
      rbx = [rcx+0xb8]; rbx = [rbx+0x340]        ; Fam DrinkerStatus
      call GetExcessAlcohol 0x144daa4d0          ; esi = max(0, fam.alcohol - fam.max)
      rax = [rdi+0x2d0]; eax = max(1, [rax+0xec]) or 10
      rcx = [rdi+0xb0]; rdx = [rcx+0x340]        ; Player DrinkerStatus
      cmp byte ptr [rdx+0x120], 0                ; 0x144df273c
      je  -> xor dl, dl ; else mov dl, 1          ; busted flag
      cmp esi, eax ; jl -> return false
      test dl, dl ; jne -> return false          ; 0x144df2763
      mov al, 1 / xor al, al ; ret
  * CalcVictoryCoinReward 0x144ded2b0:
      esi = FamStatus[+0x124], edi = PlayerStatus[+0x124]
      level multiplier default 2 -> base = (fam + player) * mult
      call IsFamOverkill @0x144ded350 ; test al, al ; je skip
      on true: excess = GetExcessAlcohol(FamStatus) @0x144ded367,
               rate = max(0, Rule[+0xf0]) or default 5,
               coins = base + excess * rate
  * IsBusted 0x144cf8d30 reads the same Player DrinkerStatus byte [rcx+0x120].
  * Exactly 4 direct call sites of IsFamOverkill exist in .text
    (0x144d2398e Kismet predicate thunk, 0x144d9156e bool wrapper,
     0x144ded350 CalcVictoryCoinReward, 0x144df7f66 composite predicate); all of
    them therefore observe the live player status byte.

Consequence for the port: the original never awards the
+OverkillCoinPerAlcohol(5) * excess bonus when the player is busted
(byte_0x120 != 0), e.g. BustBoth/T27 where both player and Fam bust. The final
owner tree af2ddd78 hardcoded `byte_0x120 = 0` in scoring.cpp and evaluated
overkill before `player_busted`; the review fix threads
`VictoryCoinInput.player_busted` / `evaluate_overkill(..., player_busted)`.

This tool changes no production code and defines no gameplay formulas; it only
pins what the original executable does. Static original-exe evidence only; live
runtime capture stays B_RUNTIME_CAPTURE and PS4 console parity stays PENDING.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.fix12_agent40.isfamoverkill_exe_probe/1"

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

PIN_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
PIN_SIZE = 151393064
PIN_IMAGE_BASE = 0x140000000

IS_FAM_OVERKILL = 0x144DF26B0
GET_EXCESS_ALCOHOL = 0x144DAA4D0
CALC_VICTORY_COIN_REWARD = 0x144DED2B0
IS_BUSTED = 0x144CF8D30
EXPECTED_CALLERS = [
    (0x144D2398E, 0x144D23970, "kismet_predicate_thunk"),
    (0x144D9156E, 0x144D91550, "bool_wrapper"),
    (0x144DED350, 0x144DED2B0, "calc_victory_coin_reward"),
    (0x144DF7F66, 0x144DF7EF0, "composite_predicate"),
]

# (No gameplay formula is invented here; the probe only pins original-exe code.)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class PeImage:
    def __init__(self, path: Path):
        import pefile  # noqa: F401  (fail closed if missing)

        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.image_base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.sections = []
        for s in self.pe.sections:
            self.sections.append(
                (
                    s.Name.rstrip(b"\x00").decode("ascii", "replace"),
                    int(s.VirtualAddress),
                    int(s.Misc_VirtualSize),
                    int(s.PointerToRawData),
                    int(s.SizeOfRawData),
                )
            )
        self._pdata = None

    def section(self, name: str):
        for s in self.sections:
            if s[0] == name:
                return s
        raise KeyError(name)

    def rva_to_off(self, rva: int):
        for _name, vsz, vsize, raw, rsize in self.sections:
            if vsz <= rva < vsz + vsize:
                return raw + (rva - vsz)
        return None

    def read(self, va: int, n: int) -> bytes:
        off = self.rva_to_off(va - self.image_base)
        if off is None:
            raise ValueError("VA not mapped: 0x%x" % va)
        return self.data[off:off + n]

    def function_of(self, va: int):
        if self._pdata is None:
            _n, vsz, _vsize, raw, rsize = self.section(".pdata")
            blob = self.data[raw:raw + rsize]
            entries = []
            for i in range(0, len(blob) - 11, 12):
                b, e, _u = struct.unpack_from("<III", blob, i)
                if b == 0 or e == 0:
                    continue
                entries.append((self.image_base + b, self.image_base + e))
            entries.sort()
            self._pdata = entries
        lo, hi = 0, len(self._pdata)
        while lo < hi:
            mid = (lo + hi) // 2
            if self._pdata[mid][0] <= va:
                lo = mid + 1
            else:
                hi = mid
        idx = lo - 1
        if idx >= 0:
            b, e = self._pdata[idx]
            if b <= va < e:
                return b, e
        return None


def disasm_range(img: PeImage, start: int, end: int):
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False
    out = []
    for ins in md.disasm(img.read(start, end - start), start):
        out.append(
            {
                "va": "0x%x" % ins.address,
                "addr": ins.address,
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
                "text": "%s %s" % (ins.mnemonic, ins.op_str) if ins.op_str else ins.mnemonic,
            }
        )
    return out


def find_direct_calls_to(img: PeImage, target_va: int):
    """Scan .text for E8 rel32 calls whose target is target_va."""
    _name, vsz, _vsize, raw, rsize = img.section(".text")
    base = img.image_base + vsz
    data = img.data[raw:raw + rsize]
    hits = []
    n = len(data) - 5
    pos = 0
    while True:
        i = data.find(b"\xe8", pos)
        if i < 0 or i > n:
            break
        rel = struct.unpack_from("<i", data, i + 1)[0]
        if base + i + 5 + rel == target_va:
            hits.append(base + i)
        pos = i + 1
    return hits


def build_probe(exe_path: Path):
    import capstone
    import pefile

    img = PeImage(exe_path)
    size = len(img.data)
    digest = sha256_file(exe_path)
    checks = []

    def check(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    check("exe_sha256_pin", digest == PIN_SHA256, "%s == %s" % (digest, PIN_SHA256))
    check("exe_size_pin", size == PIN_SIZE, "%d == %d" % (size, PIN_SIZE))
    check("image_base_pin", img.image_base == PIN_IMAGE_BASE,
          "0x%x == 0x%x" % (img.image_base, PIN_IMAGE_BASE))

    # ---- IsFamOverkill 0x144df26b0 ---------------------------------------
    f_start, f_end = img.function_of(IS_FAM_OVERKILL)
    check("is_fam_overkill_function_start", f_start == IS_FAM_OVERKILL,
          "0x%x" % f_start)
    fam_ins = disasm_range(img, f_start, f_end)
    fam_by_va = {i["addr"]: i for i in fam_ins}
    fam_text = "\n".join("%s: %s" % (i["va"], i["text"]) for i in fam_ins)

    def has_ins(ins_map, va, mnemonic, op_str=None):
        ins = ins_map.get(va)
        if ins is None or ins["mnemonic"] != mnemonic:
            return False
        return op_str is None or ins["op_str"] == op_str

    anchors = []

    def anchor(aid, va, mnemonic, op_str, ok, note):
        anchors.append(
            {
                "id": aid,
                "va": "0x%x" % va,
                "asm": "%s %s" % (mnemonic, op_str),
                "ok": bool(ok),
                "note": note,
            }
        )
        check("anchor_" + aid, ok, "0x%x %s %s" % (va, mnemonic, op_str))

    anchor("fam_component_ctor_b8", 0x144DF26BF, "mov", "rbx, qword ptr [rcx + 0xb8]",
           has_ins(fam_by_va, 0x144DF26BF, "mov", "rbx, qword ptr [rcx + 0xb8]"),
           "IsFamOverkill loads the Fam component from the owner object +0xb8")
    anchor("fam_status_340", 0x144DF26D7, "mov", "rbx, qword ptr [rbx + 0x340]",
           has_ins(fam_by_va, 0x144DF26D7, "mov", "rbx, qword ptr [rbx + 0x340]"),
           "Fam DrinkerStatus at component +0x340")
    anchor("get_excess_alcohol_call", 0x144DF26F5, "call", "0x144daa4d0",
           has_ins(fam_by_va, 0x144DF26F5, "call", "0x144daa4d0"),
           "esi = GetExcessAlcohol(FamStatus) 0x144daa4d0")
    anchor("rule_margin_ec", 0x144DF270D, "mov", "eax, dword ptr [rax + 0xec]",
           has_ins(fam_by_va, 0x144DF270D, "mov", "eax, dword ptr [rax + 0xec]"),
           "Rule.OverkillAlcoholMargin at Rule +0xec")
    anchor("rule_margin_min1", 0x144DF2718, "cmp", "eax, ecx",
           has_ins(fam_by_va, 0x144DF2718, "cmp", "eax, ecx")
           and has_ins(fam_by_va, 0x144DF2713, "mov", "ecx, 1")
           and has_ins(fam_by_va, 0x144DF271A, "cmovl", "eax, ecx"),
           "margin = max(1, Rule[+0xec])")
    anchor("rule_margin_default10", 0x144DF271F, "mov", "eax, 0xa",
           has_ins(fam_by_va, 0x144DF271F, "mov", "eax, 0xa"),
           "default margin 10 when Rule is null (CDO value)")
    anchor("player_component_b0", 0x144DF2724, "mov", "rcx, qword ptr [rdi + 0xb0]",
           has_ins(fam_by_va, 0x144DF2724, "mov", "rcx, qword ptr [rdi + 0xb0]"),
           "IsFamOverkill loads the Player component from the owner object +0xb0")
    anchor("player_status_340", 0x144DF2730, "mov", "rdx, qword ptr [rcx + 0x340]",
           has_ins(fam_by_va, 0x144DF2730, "mov", "rdx, qword ptr [rcx + 0x340]"),
           "Player DrinkerStatus at component +0x340")
    anchor("player_status_busted_byte_120", 0x144DF273C, "cmp", "byte ptr [rdx + 0x120], 0",
           has_ins(fam_by_va, 0x144DF273C, "cmp", "byte ptr [rdx + 0x120], 0"),
           "Player DrinkerStatus.busted byte[+0x120] compared to 0")
    anchor("busted_flag_dl_1", 0x144DF2745, "mov", "dl, 1",
           has_ins(fam_by_va, 0x144DF2745, "mov", "dl, 1")
           and has_ins(fam_by_va, 0x144DF2749, "xor", "dl, dl"),
           "dl = (player_status[+0x120] != 0)")
    anchor("excess_ge_margin", 0x144DF275F, "cmp", "esi, eax",
           has_ins(fam_by_va, 0x144DF275F, "cmp", "esi, eax")
           and has_ins(fam_by_va, 0x144DF2761, "jl", "0x144df2779"),
           "excess < margin -> return false")
    anchor("busted_returns_false", 0x144DF2763, "test", "dl, dl",
           has_ins(fam_by_va, 0x144DF2763, "test", "dl, dl")
           and has_ins(fam_by_va, 0x144DF2765, "jne", "0x144df2779"),
           "player busted (byte[+0x120] != 0) -> return false even when excess >= margin")
    anchor("return_true_al_1", 0x144DF2767, "mov", "al, 1",
           has_ins(fam_by_va, 0x144DF2767, "mov", "al, 1")
           and has_ins(fam_by_va, 0x144DF277E, "xor", "al, al"),
           "returns al=1 only when Fam excess >= margin AND player byte_0x120 == 0")

    # ---- IsBusted 0x144cf8d30 --------------------------------------------
    b_fn = img.function_of(IS_BUSTED)
    if b_fn is None:
        # Leaf Kismet thunk without a .pdata RUNTIME_FUNCTION entry; its body
        # ends at the ret at 0x144cf8d4f (0x20 bytes).
        b_start, b_end = IS_BUSTED, IS_BUSTED + 0x20
    else:
        b_start, b_end = b_fn
    check("is_busted_function_start", b_start == IS_BUSTED, "0x%x" % b_start)
    busted_ins = disasm_range(img, b_start, min(b_end, b_start + 0x40))
    busted_by_va = {i["addr"]: i for i in busted_ins}
    anchor("is_busted_reads_byte_120", 0x144CF8D45, "movzx", "eax, byte ptr [rcx + 0x120]",
           has_ins(busted_by_va, 0x144CF8D45, "movzx", "eax, byte ptr [rcx + 0x120]"),
           "Kismet IsBusted reads the same DrinkerStatus byte[+0x120]")

    # ---- CalcVictoryCoinReward 0x144ded2b0 --------------------------------
    c_start, c_end = img.function_of(CALC_VICTORY_COIN_REWARD)
    check("calc_victory_coin_reward_function_start", c_start == CALC_VICTORY_COIN_REWARD,
          "0x%x" % c_start)
    coin_ins = disasm_range(img, c_start, c_end)
    coin_by_va = {i["addr"]: i for i in coin_ins}
    anchor("coin_fam_alcohol_124", 0x144DED2E8, "mov", "esi, dword ptr [rax + 0x124]",
           has_ins(coin_by_va, 0x144DED2E8, "mov", "esi, dword ptr [rax + 0x124]"),
           "esi = Fam DrinkerStatus.alcohol (+0x124)")
    anchor("coin_player_alcohol_124", 0x144DED30B, "mov", "edi, dword ptr [rcx + 0x124]",
           has_ins(coin_by_va, 0x144DED30B, "mov", "edi, dword ptr [rcx + 0x124]"),
           "edi = Player DrinkerStatus.alcohol (+0x124)")
    anchor("coin_multiplier_default2", 0x144DED335, "mov", "eax, 2",
           has_ins(coin_by_va, 0x144DED335, "mov", "eax, 2")
           and has_ins(coin_by_va, 0x144DED343, "lea", "eax, [rdi + rsi]")
           and has_ins(coin_by_va, 0x144DED349, "imul", "rbp, rcx"),
           "base = (fam_alcohol + player_alcohol) * level_multiplier (default 2)")
    anchor("coin_calls_is_fam_overkill", 0x144DED350, "call", "0x144df26b0",
           has_ins(coin_by_va, 0x144DED350, "call", "0x144df26b0")
           and has_ins(coin_by_va, 0x144DED355, "test", "al, al")
           and has_ins(coin_by_va, 0x144DED357, "je", "0x144ded3a1"),
           "CalcVictoryCoinReward calls IsFamOverkill @0x144ded350 and skips the bonus when false")
    anchor("coin_overkill_rate_f0", 0x144DED378, "mov", "ecx, dword ptr [rcx + 0xf0]",
           has_ins(coin_by_va, 0x144DED378, "mov", "ecx, dword ptr [rcx + 0xf0]")
           and has_ins(coin_by_va, 0x144DED386, "mov", "ecx, 5")
           and has_ins(coin_by_va, 0x144DED393, "imul", "rcx, rax")
           and has_ins(coin_by_va, 0x144DED397, "add", "rcx, rbp"),
           "bonus = max(0, Rule[+0xf0] default 5) * excess added to base")
    anchor("coin_skip_path_no_bonus", 0x144DED3A1, "xorps", "xmm0, xmm0",
           has_ins(coin_by_va, 0x144DED3A1, "xorps", "xmm0, xmm0")
           and has_ins(coin_by_va, 0x144DED3A4, "cvtsi2sd", "xmm0, rbp"),
           "IsFamOverkill false path converts only the base rbp (no bonus)")

    # ---- all direct call sites of IsFamOverkill ----------------------------
    call_sites = find_direct_calls_to(img, IS_FAM_OVERKILL)
    callers = []
    for site in call_sites:
        fn = img.function_of(site)
        callers.append(
            {
                "site": "0x%x" % site,
                "func_start": "0x%x" % fn[0] if fn else None,
                "func_end": "0x%x" % fn[1] if fn else None,
            }
        )
        # confirm the instruction at site really is `call 0x144df26b0`
        ok_call = False
        if fn:
            for ins in disasm_range(img, fn[0], fn[1]):
                if ins["addr"] == site:
                    ok_call = ins["mnemonic"] == "call" and ins["op_str"] == "0x144df26b0"
                    break
        check("caller_is_real_call_0x%x" % site, ok_call, "instruction at call site")
    got = [(int(c["site"], 16), int(c["func_start"], 16) if c["func_start"] else 0)
           for c in callers]
    check("exactly_four_call_sites", len(callers) == 4, "count=%d" % len(callers))
    check("expected_call_sites", got == [(s, f) for s, f, _r in EXPECTED_CALLERS],
          "got=%s" % [(hex(s), hex(f)) for s, f in got])
    roles = {f: r for _s, f, r in EXPECTED_CALLERS}
    for c in callers:
        c["role"] = roles.get(int(c["func_start"], 16) if c["func_start"] else 0, "unknown")

    passed = sum(1 for c in checks if c["ok"])
    return {
        "schema": SCHEMA,
        "source": {
            "path": img.path.name,
            "size": size,
            "sha256": digest,
            "sha256_ok": digest == PIN_SHA256,
            "size_ok": size == PIN_SIZE,
            "image_base": "0x%x" % img.image_base,
            "image_base_ok": img.image_base == PIN_IMAGE_BASE,
        },
        "tool_versions": {
            "capstone": getattr(capstone, "__version__", "unknown"),
            "pefile": getattr(pefile, "__version__", "unknown"),
        },
        "functions": {
            "is_fam_overkill": {
                "va": "0x%x" % f_start,
                "end": "0x%x" % f_end,
                "size": f_end - f_start,
                "disasm": ["%s: %s" % (i["va"], i["text"]) for i in fam_ins],
            },
            "calc_victory_coin_reward": {
                "va": "0x%x" % c_start,
                "end": "0x%x" % c_end,
                "size": c_end - c_start,
                "disasm": ["%s: %s" % (i["va"], i["text"]) for i in coin_ins],
            },
            "is_busted": {
                "va": "0x%x" % b_start,
                "end": "0x%x" % b_end,
                "size": b_end - b_start,
                "disasm": ["%s: %s" % (i["va"], i["text"]) for i in busted_ins],
            },
        },
        "anchors": anchors,
        "callers": callers,
        "recovered_semantics": {
            "is_fam_overkill": (
                "FamStatus present && PlayerStatus present && "
                "GetExcessAlcohol(FamStatus) >= max(1, Rule.OverkillAlcoholMargin "
                "default 10) && PlayerStatus.byte[+0x120] == 0"
            ),
            "calc_victory_coin_reward": (
                "base = (FamStatus.alcohol + PlayerStatus.alcohol) * "
                "level_multiplier(default 2); if IsFamOverkill(): "
                "coins = base + max(0, Rule.OverkillCoinPerAlcohol default 5) * "
                "GetExcessAlcohol(FamStatus); else coins = base"
            ),
            "player_busted_gate": (
                "Player DrinkerStatus byte[+0x120] != 0 (same byte read by "
                "IsBusted 0x144cf8d30) makes IsFamOverkill() return false, so a "
                "busted player never receives the Fam overkill bonus (BustBoth/T27)."
            ),
        },
        "port_mapping": {
            "original_status_byte": "Player DrinkerStatus byte[+0x120]",
            "port_field": "VictoryCoinInput.player_busted / evaluate_overkill(..., player_busted) / SessionContext.last_player_busted",
            "superseded_owner_tree_af2ddd78_defect": (
                "scoring.cpp hardcoded status_obj[\"byte_0x120\"]=0 in "
                "evaluate_overkill/evaluate_victory_coin_reward and "
                "main_game_session.cpp CheerState evaluated overkill before "
                "computing player_busted -> BustBoth over-awarded +5*excess."
            ),
            "parallel_review_fix_commit_a21": "9480e9de66a362864a38d482985e098c8a453f2c",
            "integrated_final_tree_fix_commit_a16": "d899995c16333df7feeb72f615cb2808e8052c93",
            "final_source_tree": "168120a5f6b9ec46497091e4d248b481722fbfdc",
            "final_owner_branch_head": "e4803e4d5",
            "final_tree_note": (
                "Both 9480e9de (a21, parallel review preview) and d899995c1 "
                "(a16, integrated by owner a20 into final source tree 168120a5) "
                "implement the same recovered gate: VictoryCoinInput.player_busted, "
                "evaluate_overkill(..., bool player_busted=false), "
                "evaluate_victory_coin_reward status_obj byte_0x120, CheerState "
                "bust flags before overkill, and threading into "
                "apply_fam_overkill/apply_battle_overkill/bind_overkill."
            ),
        },
        "checks": {
            "total": len(checks),
            "passed": passed,
            "all_ok": passed == len(checks),
            "items": checks,
        },
        "residuals": {
            "B_RUNTIME_CAPTURE": "no live original/PS4 runtime capture; static exe + host traces only",
            "PS4_hardware": "0/12 PENDING",
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=None, help="write derived evidence JSON (LF)")
    args = ap.parse_args(argv)
    exe = Path(args.exe)
    if not exe.exists():
        print("ERROR: original exe not found: %s (fetch with bin/ps4-fetch.py ensure)" % exe,
              file=sys.stderr)
        return 2
    probe = build_probe(exe)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(probe, fh, indent=2, ensure_ascii=True)
            fh.write("\n")
    c = probe["checks"]
    print("fix12 agent-40 IsFamOverkill original-exe probe: %d/%d checks passed" % (
        c["passed"], c["total"]))
    for item in c["items"]:
        if not item["ok"]:
            print("  [FAIL] %s: %s" % (item["id"], item["detail"]))
    print("  is_fam_overkill=0x%x size=%d anchors=%d callers=%d" % (
        int(probe["functions"]["is_fam_overkill"]["va"], 16),
        probe["functions"]["is_fam_overkill"]["size"],
        len(probe["anchors"]), len(probe["callers"])))
    print("  exe=%s sha256=%s" % (probe["source"]["path"], probe["source"]["sha256"]))
    return 0 if c["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
