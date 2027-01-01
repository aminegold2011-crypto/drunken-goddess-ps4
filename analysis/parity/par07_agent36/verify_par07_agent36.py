#!/usr/bin/env python3
"""par07 agent-36 P07-E independent verification.

Re-checks the native-exe facts behind the P07-E (progression / unlock / economy)
helper evidence and, optionally, the pinned candidate source state.

Native checks are pure-stdlib PE parsing plus exact byte assertions at pinned
VAs (no capstone required).  --full-scan additionally requires capstone and
re-runs the aligned full-.text store scan for +0x39c (priceScale) on functions
carrying the BCS_MainGameSubsystem field signature.

Usage:
  python verify_par07_agent36.py --exe <shipping exe> \
      [--candidate <candidate checkout>] [--crossreview <p95 crossreview json>] \
      [--full-scan]
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

IB = 0x140000000
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

CAND_PINS = {
    "src/gameplay/main_game_session.cpp": "86fca4147274bab1a113fc7e9d02a585eeebf7a0b3038aa4680af6bc2e053d8f",
    "src/gameplay/main_game_session.h": "cbeb9294fbc7f218f194d611f24d91345a84b40ea853983a22a8fc801d31c024",
    "src/gameplay/p16_agent37_fam_session.cpp": "e0ff323a9bc6c6a099d664cf686e0bb6ce6bdeaf505bee6b6bfe84bc034b3097",
    "src/gameplay/p87_agent43_fam_level_state.h": "19b9cac0db382f5b3769b5860c34d14260fd570f13294a288c6eeec40f24376f",
    "src/gameplay/p87_agent43_fam_level_state.cpp": "e46df6a04c39438cff26ee54f142f749c7a0e437835833b2591c0387989191c7",
    "analysis/gameplay/extracted/data/game_levels.json": "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705",
}
CROSSREVIEW_SHA256 = "11c9fa0bb127cf2094dc3addd384d83a4f161ad554bd4e655231318ec72c43ab"

results = []


def check(cid, ok, detail):
    results.append((cid, bool(ok), detail))
    print("[%s] %s: %s" % ("PASS" if ok else "FAIL", cid, detail))


class PE:
    def __init__(self, path):
        self.b = Path(path).read_bytes()
        b = self.b
        pe = struct.unpack_from("<I", b, 0x3C)[0]
        n = struct.unpack_from("<H", b, pe + 6)[0]
        osz = struct.unpack_from("<H", b, pe + 20)[0]
        self.secs = []
        for i in range(n):
            o = pe + 24 + osz + i * 40
            nm = b[o:o + 8].rstrip(b"\0").decode()
            vs, va, rs, ro = struct.unpack_from("<IIII", b, o + 8)
            self.secs.append((nm, va, vs, ro, rs))

    def sec(self, name):
        for s in self.secs:
            if s[0] == name:
                return s
        raise KeyError(name)

    def va2off(self, va):
        r = va - IB
        for nm, vs, vsz, ro, rs in self.secs:
            if vs <= r < vs + max(vsz, rs):
                return ro + (r - vs)
        raise ValueError("VA not mapped: %#x" % va)

    def raw(self, va, n):
        o = self.va2off(va)
        return self.b[o:o + n]

    def u32(self, va):
        return struct.unpack("<I", self.raw(va, 4))[0]

    def i32(self, va):
        return struct.unpack("<i", self.raw(va, 4))[0]

    def wide(self, va, maxchars=120):
        o = self.va2off(va)
        out = []
        for i in range(0, maxchars * 2, 2):
            ch = struct.unpack_from("<H", self.b, o + i)[0]
            if ch == 0:
                break
            out.append(chr(ch))
        return "".join(out)

    def rel_target(self, va, ins_len):
        """Relative target of an E8/E9 call/jmp or rip-relative disp at end of instruction."""
        first = self.raw(va, 1)[0]
        if first in (0xE8, 0xE9):
            return va + ins_len + self.i32(va + 1)
        return va + ins_len + self.i32(va + ins_len - 4)


def lea_target(pe, va):
    """Decode 48 8d {05,0d,15,1d,25,2d,35,3d} disp32 -> target."""
    b = pe.raw(va, 7)
    assert b[0:2] == b"\x48\x8d" and (b[2] & 0xC7) == 0x05, (va, b.hex())
    return va + 7 + struct.unpack_from("<i", b, 3)[0]


def native_checks(pe):
    b = pe.b
    sha = hashlib.sha256(b).hexdigest()
    check("exe.identity", len(b) == EXE_SIZE and sha == EXE_SHA256,
          "size=%d sha256=%s" % (len(b), sha))

    txt = pe.sec(".text")
    pdt = pe.sec(".pdata")
    check("pe.sections",
          txt[1] == 0x1000 and txt[3] == 0x600 and pdt[1] == 0x8B74000 and pdt[3] == 0x87F6600 and pdt[4] == 0x53FC00,
          ".text va=%#x roff=%#x ; .pdata va=%#x roff=%#x rsize=%#x" % (txt[1], txt[3], pdt[1], pdt[3], pdt[4]))

    # Class identity: registration functions -> wide FName strings -> ctor thunk -> ctor.
    check("class.pp_name", pe.wide(0x147919BD0) == "BCS_PlayerProgressSubsystem",
          "wide string @0x147919bd0 = %r" % pe.wide(0x147919BD0))
    check("class.mg_name", pe.wide(0x147915E60) == "BCS_MainGameSubsystem",
          "wide string @0x147915e60 = %r" % pe.wide(0x147915E60))
    check("class.script_path", pe.wide(0x1478458C0) == "/Script/Bacchus",
          "wide string @0x1478458c0 = %r" % pe.wide(0x1478458C0))

    # BCS_PlayerProgressSubsystem registration 0x144cfba40
    check("class.pp_reg_name_ref", lea_target(pe, 0x144CFBA8E) == 0x147919BD0,
          "lea @0x144cfba8e -> %#x" % lea_target(pe, 0x144CFBA8E))
    check("class.pp_reg_ctor_ref", lea_target(pe, 0x144CFBAAF) == 0x144D0F5C0,
          "lea @0x144cfbaaf -> %#x" % lea_target(pe, 0x144CFBAAF))
    check("class.pp_size", pe.raw(0x144CFBADD, 8).hex() == "c744242010050000",
          "0x144cfbadd bytes=%s -> mov dword [rsp+0x20],0x510" % pe.raw(0x144CFBADD, 8).hex())
    check("class.pp_thunk_to_ctor",
          pe.raw(0x144D0F5CE, 1)[0] == 0xE9 and pe.rel_target(0x144D0F5CE, 5) == 0x144D11460,
          "thunk jmp @0x144d0f5ce -> %#x" % pe.rel_target(0x144D0F5CE, 5))

    # BCS_MainGameSubsystem registration 0x144d01be0
    check("class.mg_reg_name_ref", lea_target(pe, 0x144D01C2E) == 0x147915E60,
          "lea @0x144d01c2e -> %#x" % lea_target(pe, 0x144D01C2E))
    check("class.mg_reg_ctor_ref", lea_target(pe, 0x144D01C4F) == 0x144D0F260,
          "lea @0x144d01c4f -> %#x" % lea_target(pe, 0x144D01C4F))
    check("class.mg_size", pe.raw(0x144D01C7D, 8).hex() == "c7442420c8060000",
          "0x144d01c7d bytes=%s -> mov dword [rsp+0x20],0x6c8" % pe.raw(0x144D01C7D, 8).hex())
    check("class.mg_thunk_to_ctor",
          pe.raw(0x144D0F26E, 1)[0] == 0xE9 and pe.rel_target(0x144D0F26E, 5) == 0x144D10D50,
          "thunk jmp @0x144d0f26e -> %#x" % pe.rel_target(0x144D0F26E, 5))

    # Ctor witnesses: MainGameSubsystem ctor writes +0x39c=1.0f; PP ctor writes +0x19c=1.
    check("ctor.mg_price_scale_1f",
          pe.raw(0x144D110C4, 10).hex() == "c7839c0300000000803f",
          "0x144d110c4 bytes=%s -> mov dword [rbx+0x39c],0x3f800000" % pe.raw(0x144D110C4, 10).hex())
    check("ctor.pp_level_index_1",
          pe.raw(0x144D11474, 10).hex() == "c7839c01000001000000",
          "0x144d11474 bytes=%s -> mov dword [rbx+0x19c],1" % pe.raw(0x144D11474, 10).hex())

    # Other MainGameSubsystem +0x39c writers found by the aligned scan: both 1.0f reset/init paths.
    check("reset1.price_scale_1f",
          pe.raw(0x144DF8687, 10).hex() == "c7879c0300000000803f",
          "0x144df8687 bytes=%s -> mov dword [rdi+0x39c],0x3f800000 (fn 0x144df841a-0x144df8be5)" % pe.raw(0x144DF8687, 10).hex())
    check("reset1.epoch_cache_reset",
          pe.raw(0x144DF8A2B, 10).hex() == "c7876c060000ffffffff",
          "0x144df8a2b bytes=%s -> mov dword [rdi+0x66c],-1" % pe.raw(0x144DF8A2B, 10).hex())
    check("reset2.price_scale_1f",
          pe.raw(0x144DEFDFA, 10).hex() == "c7879c0300000000803f",
          "0x144defdfa bytes=%s -> mov dword [rdi+0x39c],0x3f800000 (fn 0x144defce4-0x144deffe7)" % pe.raw(0x144DEFDFA, 10).hex())

    # Cost paths read +0x39c as float.
    check("load.get_reroll_cost",
          pe.raw(0x144DF0CAD, 8).hex() == "f30f10bf9c030000",
          "0x144df0cad bytes=%s -> movss xmm7,[rdi+0x39c]" % pe.raw(0x144DF0CAD, 8).hex())
    check("load.get_fam_rule_change_cost",
          pe.raw(0x144DF1516, 8).hex() == "f30f108b9c030000",
          "0x144df1516 bytes=%s -> movss xmm1,[rbx+0x39c]" % pe.raw(0x144DF1516, 8).hex())
    check("load.fam_rule_change_cost_branch2",
          pe.raw(0x144DF1592, 4).hex() == "f30f10bb" and pe.raw(0x144DF1596, 4).hex() == "9c030000",
          "0x144df1592 bytes=%s -> movss xmm7,[rbx+0x39c]" % pe.raw(0x144DF1592, 8).hex())

    # GetRerollCost 0x144df0c30-0x144df0d24.
    check("get_reroll_cost.entry", pe.raw(0x144DF0C30, 5).hex() == "48895c2408",
          "0x144df0c30 bytes=%s -> mov [rsp+8],rbx" % pe.raw(0x144DF0C30, 5).hex())
    check("get_reroll_cost.base_call",
          pe.raw(0x144DF0C53, 1)[0] == 0xE8 and pe.rel_target(0x144DF0C53, 5) == 0x144DF0F90,
          "call @0x144df0c53 -> %#x" % pe.rel_target(0x144DF0C53, 5))
    check("get_reroll_cost.difficulty_mult_load",
          pe.raw(0x144DF0C9E, 4).hex() == "f30f1070" and pe.raw(0x144DF0CA2, 1) == b"\x34",
          "0x144df0c9e bytes=%s -> movss xmm6,[rax+0x34]" % pe.raw(0x144DF0C9E, 5).hex())
    check("get_reroll_cost.scaler_tail",
          pe.raw(0x144DF0D1F, 1)[0] == 0xE9 and pe.rel_target(0x144DF0D1F, 5) == 0x144DECD20,
          "jmp @0x144df0d1f -> %#x (cost scaler)" % pe.rel_target(0x144DF0D1F, 5))

    # Single direct E8 caller of GetRerollCost in .text.
    tbytes = b[txt[3]:txt[3] + txt[4]]
    tbase = IB + txt[1]
    callers = []
    for i in range(len(tbytes) - 5):
        if tbytes[i] == 0xE8:
            rel = struct.unpack_from("<i", tbytes, i + 1)[0]
            if tbase + i + 5 + rel == 0x144DF0C30:
                callers.append(tbase + i)
    check("get_reroll_cost.single_caller", callers == [0x144D1EA66],
          "direct E8 callers: %s" % [hex(x) for x in callers])

    # Wrapper 0x144d1e9f0-0x144d1ea82 stores eax straight into out pointer *rsi.
    check("wrapper.call_get_reroll_cost",
          pe.raw(0x144D1EA66, 5).hex() == "e8c5210d00" and pe.rel_target(0x144D1EA66, 5) == 0x144DF0C30,
          "0x144d1ea66 bytes=%s -> call %#x" % (pe.raw(0x144D1EA66, 5).hex(), pe.rel_target(0x144D1EA66, 5)))
    tail = pe.raw(0x144D1EA6B, 0x144D1EA82 - 0x144D1EA6B).hex()
    check("wrapper.out_store_no_post_multiply",
          tail == "488b5c2430488b6c24408906488b7424484883c4205fc3",
          "0x144d1ea6b..ret bytes=%s (ends mov [rsi],eax; ...; ret)" % tail)

    # PayFamRuleChangeCost 0x144df3310.
    check("pay_fam_rule_change_cost.call_cost",
          pe.raw(0x144DF331B, 5).hex() == "e8e0e0ffff" and pe.rel_target(0x144DF331B, 5) == 0x144DF1400,
          "0x144df331b bytes=%s -> call %#x (GetFamRuleChangeCost)" % (pe.raw(0x144DF331B, 5).hex(), pe.rel_target(0x144DF331B, 5)))
    check("pay_fam_rule_change_cost.coin_read",
          pe.raw(0x144DF3333, 7).hex() == "4c638038020000",
          "0x144df3333 bytes=%s -> movsxd r8,[rax+0x238]" % pe.raw(0x144DF3333, 7).hex())
    check("pay_fam_rule_change_cost.coin_apply",
          pe.raw(0x144DF3360, 5)[0] == 0xE8 and pe.rel_target(0x144DF3360, 5) == 0x144E12810,
          "0x144df3360 bytes=%s -> call %#x" % (pe.raw(0x144DF3360, 5).hex(), pe.rel_target(0x144DF3360, 5)))
    check("pay_fam_rule_change_cost.change_count_inc",
          pe.raw(0x144DF3365, 6).hex() == "ff8378060000",
          "0x144df3365 bytes=%s -> inc dword [rbx+0x678]" % pe.raw(0x144DF3365, 6).hex())

    check("probe.always_false", pe.raw(0x144480680, 4).hex() == "32c0c3cc",
          "0x144480680 bytes=%s -> xor al,al; ret; int3" % pe.raw(0x144480680, 4).hex())

    # Difficulty multiplier property names (serialized names in rodata, ASCII).
    for off, name in [(0x78A3870, b"DrinkRerollCostMultiplier"),
                      (0x78A3988, b"FamRuleChangeCostMultiplier"),
                      (0x78A39A8, b"TrickUseCoinCostMultiplier")]:
        check("string." + name.decode(), b[off:off + len(name)] == name,
              "file offset %#x = %r" % (off, b[off:off + len(name)].decode()))
    for pat in [b"PriceScale", b"priceScale", "PriceScale".encode("utf-16le"), "priceScale".encode("utf-16le")]:
        check("nostring.%s.%s" % (pat.decode("utf-16le" if len(pat) > 10 else "ascii"), "utf16" if len(pat) > 10 else "ascii"),
              b.count(pat) == 0, "occurrences=%d" % b.count(pat))


def candidate_checks(cand):
    cand = Path(cand)
    for rel, want in CAND_PINS.items():
        p = cand / rel
        ok = p.exists()
        got = hashlib.sha256(p.read_bytes()).hexdigest() if ok else "MISSING"
        check("candidate.pin." + rel, ok and got == want, "sha256=%s" % got)

    src = cand / "src"
    mgs = (cand / "src/gameplay/main_game_session.cpp").read_text(encoding="utf-8", errors="ignore")
    mgs_lines = mgs.splitlines()
    check("candidate.session.no_pay_fam_rule_change_cost", "pay_fam_rule_change_cost" not in mgs,
          "occurrences in main_game_session.cpp=%d" % mgs.count("pay_fam_rule_change_cost"))
    check("candidate.session.no_check_level_advance", "check_level_advance" not in mgs,
          "occurrences in main_game_session.cpp=%d" % mgs.count("check_level_advance"))
    spend_lines = [i + 1 for i, l in enumerate(mgs_lines) if "fam_session_spend_cost" in l]
    check("candidate.session.spend_cost_lines", spend_lines == [842, 853, 2180],
          "fam_session_spend_cost in main_game_session.cpp lines=%s" % spend_lines)
    ps_lines = [i + 1 for i, l in enumerate(mgs_lines) if "price_scale" in l]
    check("candidate.session.price_scale_from_ctx",
          "st.price_scale = ctx.price_scale;" in mgs and ps_lines == [787],
          "st.price_scale = ctx.price_scale at line %s" % ps_lines)

    all_src = []
    ctx_assign_level = []
    ctx_assign_price = []
    pay_hits = []
    for p in sorted(src.rglob("*")):
        if p.suffix not in (".cpp", ".h"):
            continue
        t = p.read_text(encoding="utf-8", errors="ignore")
        for i, l in enumerate(t.splitlines(), 1):
            if "pay_fam_rule_change_cost" in l:
                pay_hits.append("%s:%d" % (p.relative_to(cand).as_posix(), i))
            if re.search(r"ctx\.game_level_index\s*=\s*(?!=)", l):
                ctx_assign_level.append("%s:%d" % (p.relative_to(cand).as_posix(), i))
            if re.search(r"ctx\.price_scale\s*=\s*(?!=)", l):
                ctx_assign_price.append("%s:%d" % (p.relative_to(cand).as_posix(), i))
    check("candidate.src.pay_fam_only_definition",
          pay_hits == ["src/gameplay/p87_agent43_fam_level_state.cpp:498",
                       "src/gameplay/p87_agent43_fam_level_state.h:265"],
          "pay_fam_rule_change_cost hits=%s" % pay_hits)
    check("candidate.src.no_ctx_game_level_index_writes", ctx_assign_level == [],
          "ctx.game_level_index = hits=%s" % ctx_assign_level)
    check("candidate.src.no_ctx_price_scale_writes", ctx_assign_price == [],
          "ctx.price_scale = hits=%s" % ctx_assign_price)


def crossreview_check(path):
    p = Path(path)
    b = p.read_bytes()
    sha = hashlib.sha256(b).hexdigest()
    d = json.loads(b.decode("utf-8"))
    c = d.get("counts", {})
    warns = [x.get("id") for x in d.get("checks", []) if x.get("status") == "WARN"]
    check("crossreview.sha256", sha == CROSSREVIEW_SHA256, "sha256=%s" % sha)
    check("crossreview.counts", (c.get("pass"), c.get("warn"), c.get("fail")) == (14, 2, 0),
          "pass=%s warn=%s fail=%s total=%s verdict=%s warns=%s" % (
              c.get("pass"), c.get("warn"), c.get("fail"), c.get("total"), d.get("verdict"), warns))


def full_scan(pe):
    try:
        import capstone
    except ImportError:
        check("fullscan.capstone", False, "capstone not installed; skip --full-scan")
        return
    import bisect
    b = pe.b
    _, pva, pvsz, pro, prs = pe.sec(".pdata")
    funcs = []
    for i in range(0, prs - 11, 12):
        beg, end, unw = struct.unpack_from("<III", b, pro + i)
        if beg and end and end > beg:
            funcs.append((IB + beg, IB + end))
    funcs.sort()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    STRONG = {0x66C, 0x670, 0x674, 0x678, 0x680, 0x688, 0x690, 0x694, 0x698, 0x6A0, 0x6A8, 0x6AC, 0x6B0, 0x6B4}
    rows = []
    npat = 0
    for fa, fb in funcs:
        if fa < 0x144000000:
            continue
        size = fb - fa
        if size > 200000:
            continue
        o = pe.va2off(fa)
        blob = b[o:o + size]
        if (b"\x9c\x03\x00\x00" not in blob) and (b"\x98\x03\x00\x00" not in blob):
            continue
        npat += 1
        offs = set()
        stores = []
        for ins in md.disasm(blob, fa):
            for op in ins.operands:
                if op.type == capstone.x86.X86_OP_MEM:
                    offs.add(op.mem.disp)
            if len(ins.operands) >= 1 and ins.operands[0].type == capstone.x86.X86_OP_MEM:
                m = ins.operands[0].mem
                sz = ins.operands[0].size or 0
                if sz and 0x390 <= m.disp <= 0x39C < m.disp + sz and ins.mnemonic not in ("cmp", "test", "call", "jmp"):
                    if m.base != capstone.x86.X86_REG_RSP and m.base != capstone.x86.X86_REG_RBP:
                        stores.append((ins.address, ins.mnemonic, ins.op_str, m.disp, sz))
        strong = offs & STRONG
        if stores and len(strong) >= 2:
            rows.append((fa, fb, sorted(strong), stores))
    print("-- full-scan: functions >=0x144000000 with 0x39c/0x398 pattern=%d, strong-row candidates=%d" % (npat, len(rows)))
    for fa, fb, strong, stores in rows:
        print("   fn %#x-%#x strong=%s" % (fa, fb, [hex(x) for x in strong]))
        for addr, mn, ops, disp, sz in stores:
            print("      %#x: %-8s %s (disp=%#x size=%d)" % (addr, mn, ops, disp, sz))
    known = {
        0x144D10D50: "BCS_MainGameSubsystem ctor (1.0f)",
        0x144DF841A: "MainGameSubsystem reset/init #1 (1.0f)",
        0x144DEFCE4: "MainGameSubsystem reset/init #2 (1.0f)",
    }
    writes_39c = []
    for fa, fb, strong, stores in rows:
        for addr, mn, ops, disp, sz in stores:
            if disp <= 0x39C < disp + sz and mn not in ("call", "test", "cmp"):
                writes_39c.append((fa, addr, mn, ops))
    # Strong-row writers to +0x39c that are confirmed BCS_MainGameSubsystem sites: the ctor
    # and reset #1 (both 1.0f).  reset #2 (0x144defdfa, also 1.0f) lacks the >=2-strong-field
    # signature and is byte-verified in native_checks.  All other strong-row hits are
    # unrelated classes (different vtables/ctors; see helper report).
    mg_sites = {0x144D110C4, 0x144DF8687}
    found_mg = {addr for fa, addr, mn, ops in writes_39c if addr in mg_sites}
    check("fullscan.mg_1f_writers_only",
          found_mg == mg_sites and len(writes_39c) == 8,
          "MainGameSubsystem +0x39c writers found in strong rows=%s ; strong-row covering stores=%d" % (
              [hex(x) for x in sorted(found_mg)], len(writes_39c)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--candidate")
    ap.add_argument("--crossreview")
    ap.add_argument("--full-scan", action="store_true")
    args = ap.parse_args()

    pe = PE(args.exe)
    native_checks(pe)
    if args.candidate:
        candidate_checks(args.candidate)
    if args.crossreview:
        crossreview_check(args.crossreview)
    if args.full_scan:
        full_scan(pe)

    npass = sum(1 for _, ok, _ in results if ok)
    nfail = len(results) - npass
    print("SUMMARY: %d PASS / %d FAIL / %d checks" % (npass, nfail, len(results)))
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
