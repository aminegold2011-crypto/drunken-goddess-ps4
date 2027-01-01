#!/usr/bin/env python3
"""agent-13 independent original-exe anchor verification for fix12 final tree.

Parses the shipping PE, maps VAs to file offsets, disassembles the cited
functions with capstone and asserts the instruction-level anchors that the
fix12 F2/F6/F7/F3-F4/F5 fixes rely on. Independent of the owner/helper audit
tools (own PE parser + own disassembler pass).
"""
from __future__ import annotations
import hashlib, json, struct, sys
from pathlib import Path
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXPECT_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"


def load_sections(data: bytes):
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[pe:pe + 4] == b"PE\0\0"
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    imgbase = struct.unpack_from("<Q", data, opt + 24)[0]
    secs = []
    off = opt + optsz
    for i in range(nsec):
        name = data[off:off + 8].rstrip(b"\0").decode("latin1")
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, off + 8)
        secs.append((name, vaddr, vsize, rptr, rsize))
        off += 40
    return imgbase, secs


def va_to_off(va, imgbase, secs):
    rva = va - imgbase
    for name, vaddr, vsize, rptr, rsize in secs:
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return rptr + (rva - vaddr)
    raise KeyError(hex(va))


class Dis:
    def __init__(self, data, imgbase, secs):
        self.data = data
        self.imgbase = imgbase
        self.secs = secs
        self.md = Cs(CS_ARCH_X86, CS_MODE_64)
        self.md.detail = False

    def func(self, va, max_bytes=0x600):
        off = va_to_off(va, self.imgbase, self.secs)
        code = self.data[off:off + max_bytes]
        out = []
        for ins in self.md.disasm(code, va):
            out.append((ins.address, ins.mnemonic, ins.op_str, ins.bytes))
            # stop at ret/int3 padding once we've seen a ret and hit padding
            if ins.mnemonic == "int3":
                break
        return out


def find(insns, va_exact=None, mnemonic=None, op_contains=None, near=None):
    for addr, mn, op, raw in insns:
        if va_exact is not None and addr != va_exact:
            continue
        if mnemonic is not None and mn != mnemonic:
            continue
        if op_contains is not None and op_contains not in op:
            continue
        if near is not None and abs(addr - near) > 0x40:
            continue
        return addr, mn, op, raw
    return None


def main():
    data = EXE.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    imgbase, secs = load_sections(data)
    d = Dis(data, imgbase, secs)
    checks = []
    dump = []

    def check(name, cond, detail):
        checks.append({"name": name, "ok": bool(cond), "detail": detail})

    # 1. IsFamOverkill 0x144df26b0: cmp byte [rdx+0x120],0 ; test dl,dl ; jne -> false
    ins = d.func(0x144df26b0, 0x180)
    dump.append(("IsFamOverkill_0x144df26b0", ins))
    hit_cmp = find(ins, mnemonic="cmp", op_contains="byte ptr [rdx + 0x120]", near=0x144df273c)
    check("isfamoverkill_reads_player_status_0x120",
          hit_cmp is not None and hit_cmp[0] == 0x144df273c,
          hit_cmp)
    hit_test = find(ins, mnemonic="test", op_contains="dl, dl")
    hit_jne = find(ins, mnemonic="jne", near=0x144df2765)
    check("isfamoverkill_busted_gate_branch",
          hit_test is not None and hit_jne is not None,
          {"test": hit_test, "jne": hit_jne})

    # 2. CalcVictoryCoinReward 0x144ded2b0: call IsFamOverkill at 0x144ded350
    ins = d.func(0x144ded2b0, 0x260)
    dump.append(("CalcVictoryCoinReward_0x144ded2b0", ins))
    call_ok = find(ins, mnemonic="call", op_contains="0x144df26b0", near=0x144ded350)
    check("calcvictorycoinreward_calls_isfamoverkill_at_144ded350",
          call_ok is not None and call_ok[0] == 0x144ded350, call_ok)
    # +5*excess term only on the IsFamOverkill==true path (test al,al; je base-only):
    #   0x144ded357 je 0x144ded3a1; 0x144ded386 mov ecx,5;
    #   0x144ded393 imul rcx,rax; 0x144ded397 add rcx,rbp; base-only cvtsi2sd xmm0,rbp
    by_addr = {a: (mn, op) for a, mn, op, r in ins}
    je = by_addr.get(0x144ded357)
    mov5 = by_addr.get(0x144ded386)
    imul = by_addr.get(0x144ded393)
    add = by_addr.get(0x144ded397)
    base_only = by_addr.get(0x144ded3a4)
    ok = (je is not None and je[0] == "je" and "0x144ded3a1" in je[1] and
          mov5 is not None and mov5[0] == "mov" and mov5[1].replace(" ", "") == "ecx,5" and
          imul is not None and imul[0] == "imul" and imul[1].replace(" ", "") == "rcx,rax" and
          add is not None and add[0] == "add" and add[1].replace(" ", "") == "rcx,rbp" and
          base_only is not None and base_only[0] == "cvtsi2sd" and base_only[1].replace(" ", "") == "xmm0,rbp")
    check("calcvictorycoinreward_overkill_bonus_5x_only_when_isfamoverkill", ok,
          {"je": je, "mov5": mov5, "imul": imul, "add": add, "base_only": base_only})

    # 3. MarkFamWon 0x144e0d530: reads byte [reg+0x1b8]; returns AL=0 if set else sets and AL=1
    ins = d.func(0x144e0d530, 0x120)
    dump.append(("MarkFamWon_0x144e0d530", ins))
    hit = find(ins, mnemonic="cmp", op_contains="byte ptr [", near=0x144e0d530)
    hit_1b8 = find(ins, op_contains="0x1b8")
    mov_1 = find(ins, mnemonic="mov", op_contains="byte ptr [", near=0x144e0d530)
    set_1b8 = None
    for a, mn, op, r in ins:
        if mn == "mov" and "byte ptr [" in op and "0x1b8" in op:
            set_1b8 = (a, mn, op)
    check("markfamwon_reads_save_0x1b8", hit_1b8 is not None, hit_1b8)
    check("markfamwon_writes_save_0x1b8", set_1b8 is not None, set_1b8)
    al1 = [x for x in ins if x[1] in ("mov", "sete", "setne", "seta", "setb") and x[2].startswith("al")]
    rets = find(ins, mnemonic="ret")
    check("markfamwon_returns_flag", bool(al1) and rets is not None, al1[:4])

    # 4. ResetProgressForNewGame 0x144e106f0: early returns before rebuild; challenge tail at 0x144e0e970..0x144e0ea8a writes [save+0x1b8]=1
    ins = d.func(0x144e106f0, 0x700)
    dump.append(("ResetProgressForNewGame_0x144e106f0", ins))
    addrs = {a for a, _, _, _ in ins}
    for label, target in (("ret_144e1077f", 0x144e1077f),
                          ("ret_144e10843", 0x144e10843),
                          ("pre_rebuild_144e10ca4", 0x144e10ca4),
                          ("rebuild_144e10ca9", 0x144e10ca9)):
        check(f"resetprogress_anchor_{label}", target in addrs, target in addrs)
    check("resetprogress_early_ret_144e1077f_is_ret",
          any(a == 0x144e1077f and mn == "ret" for a, mn, op, r in ins), None)
    check("resetprogress_early_ret_144e10843_is_ret",
          any(a == 0x144e10843 and mn == "ret" for a, mn, op, r in ins), None)
    # Challenge progress tail 0x144e0e970 is called from 0x144e0e055 (E8 rel32).
    text = [s for s in secs if s[0] == ".text"][0]
    _, vaddr, vsize, rptr, rsize = text
    blob = data[rptr:rptr + rsize]
    xrefs = []
    tgt = 0x144e0e970
    for i in range(len(blob) - 5):
        if blob[i] == 0xE8:
            rel = int.from_bytes(blob[i + 1:i + 5], "little", signed=True)
            va = imgbase + vaddr + i
            if va + 5 + rel == tgt:
                xrefs.append(va)
    check("challenge_tail_called_from_0x144e0e055", 0x144e0e055 in xrefs, [hex(x) for x in xrefs])

    ins_ch = d.func(0x144e0e970, 0x180)
    dump.append(("ChallengeTail_0x144e0e970", ins_ch))
    # sets ecx=1 at 0x144e0ea58 then writes save+0x1b8 = cl at 0x144e0ea8a
    hit_ch = None
    mov_ecx1 = None
    for a, mn, op, r in ins_ch:
        if a == 0x144e0ea8a:
            hit_ch = (a, mn, op)
        if a == 0x144e0ea58 and mn == "mov" and op.replace(" ", "").startswith("ecx,1"):
            mov_ecx1 = (a, mn, op)
    check("challenge_tail_sets_0x1b8_at_144e0ea8a",
          hit_ch is not None and hit_ch[1] == "mov" and "0x1b8" in hit_ch[2] and hit_ch[2].split(",")[-1].strip() == "cl",
          hit_ch)
    check("challenge_tail_ecx_one_at_144e0ea58", mov_ecx1 is not None, mov_ecx1)

    # 5. SetLevelUpOnly 0x144e65f50: mov byte ptr [rcx+0x328], dl ; ret
    ins = d.func(0x144e65f50, 0x20)
    dump.append(("SetLevelUpOnly_0x144e65f50", ins))
    ok = (len(ins) >= 2 and ins[0][1] == "mov" and "byte ptr [rcx + 0x328]" in ins[0][2]
          and ins[0][2].split(",")[-1].strip() == "dl" and ins[1][1] == "ret")
    check("setleveluponly_mov_rcx_328_dl_ret", ok, ins[:3])

    # 6. ResolveRetryButtonText 0x144e65ec0: +0x340 hide, +0x330 override, calls GetEmpty 0x1411ffe80 / IsEmpty 0x141205d30
    ins = d.func(0x144e65ec0, 0x140)
    dump.append(("ResolveRetryButtonText_0x144e65ec0", ins))
    check("resolvretrytext_reads_0x340_hide", find(ins, op_contains="0x340") is not None, find(ins, op_contains="0x340"))
    check("resolvretrytext_reads_0x330_override", find(ins, op_contains="0x330") is not None, find(ins, op_contains="0x330"))
    check("resolvretrytext_calls_getempty",
          any(mn == "call" and "0x1411ffe80" in op for _, mn, op, _ in ins),
          [x[:3] for x in ins if x[1] == "call"])
    check("resolvretrytext_calls_isempty",
          any(mn == "call" and "0x141205d30" in op for _, mn, op, _ in ins),
          [x[:3] for x in ins if x[1] == "call"])
    check("resolvretrytext_cmovne", any(mn == "cmovne" for _, mn, _, _ in ins),
          [x[:3] for x in ins if x[1].startswith("cmov")])

    # 7. GetRetryOpenLevelOptions 0x144e65a70 exists and is non-trivial
    ins = d.func(0x144e65a70, 0x200)
    dump.append(("GetRetryOpenLevelOptions_0x144e65a70", ins))
    check("getretryopenleveloptions_exists", len(ins) >= 12, {"insns": len(ins)})

    # 8. ShowGrowthScreen Execute 0x144d86f30 calls SetLevelUpOnly 0x144e65f50 (edx=0) and SetRetryText 0x144e65f60
    ins = d.func(0x144d86f30, 0x400)
    dump.append(("ShowGrowthScreenExecute_0x144d86f30", ins))
    c_lvl = [x for x in ins if x[1] == "call" and "0x144e65f50" in x[2]]
    c_txt = [x for x in ins if x[1] == "call" and "0x144e65f60" in x[2]]
    check("showgrowthscreen_calls_setleveluponly", bool(c_lvl), c_lvl[:2])
    check("showgrowthscreen_calls_setretrytext", bool(c_txt), c_txt[:2])
    check("showgrowthscreen_calls_fresh_widget_config_slot_0x2e8",
          any(x[1] == "call" and "[rax + 0x2e8]" in x[2] for x in ins),
          [x[:3] for x in ins if x[1] == "call" and "0x2e8" in x[2]])
    # 8b. LeftOnly fresh-widget config override 0x144d872c0: FText::GetEmpty ->
    #     SetRetryText (empty override) + hide byte [rbx+0x340]=1.
    ins_lo = d.func(0x144d872c0, 0x40)
    dump.append(("ShowGrowthScreenLeftOnlyConfig_0x144d872c0", ins_lo))
    by_lo = {a: (mn, op) for a, mn, op, r in ins_lo}
    check("leftonly_calls_getempty_and_setretrytext",
          any(mn == "call" and "0x1411ffe80" in op for _, mn, op, _ in ins_lo) and
          any(mn == "call" and "0x144e65f60" in op for _, mn, op, _ in ins_lo),
          [x[:3] for x in ins_lo if x[1] == "call"])
    hide_w = by_lo.get(0x144d872d9)
    check("leftonly_sets_hide_byte_0x340_at_0x144d872d9",
          hide_w is not None and hide_w[0] == "mov" and
          hide_w[1].replace(" ", "") == "byteptr[rbx+0x340],1",
          hide_w)
    if c_lvl:
        idx = ins.index(c_lvl[0])
        prev = ins[max(0, idx - 8):idx]
        check("showgrowthscreen_leveluponly_arg_zero",
              any(p[1] == "xor" and p[2].replace(" ", "") == "edx,edx" for p in prev),
              [p[:3] for p in prev])

    # 9. ShowLevelUp Execute 0x144d890b0 sets IsLevelUpOnly=1 (calls 0x144e65f50 with edx=1)
    ins = d.func(0x144d890b0, 0x420)
    dump.append(("ShowLevelUpExecute_0x144d890b0", ins))
    c_lvl = [x for x in ins if x[1] == "call" and "0x144e65f50" in x[2]]
    ok = False
    if c_lvl:
        idx = ins.index(c_lvl[0])
        prev = ins[max(0, idx - 8):idx]
        ok = any(p[1] == "mov" and p[2].replace(" ", "") in ("dl,1", "edx,1") for p in prev)
    check("showlevelup_sets_leveluponly_one", bool(c_lvl) and ok,
          {"call": c_lvl[:1], "prev": [p[:3] for p in ins[max(0, ins.index(c_lvl[0]) - 8):ins.index(c_lvl[0])]] if c_lvl else []})

    # 10. AchieveEnding 0x144e051a0 touches +0x168 ending id array
    ins = d.func(0x144e051a0, 0x260)
    dump.append(("AchieveEnding_0x144e051a0", ins))
    check("achieveending_references_0x168", find(ins, op_contains="0x168") is not None, find(ins, op_contains="0x168"))

    passed = sum(1 for c in checks if c["ok"])
    failed = [c for c in checks if not c["ok"]]
    print(f"EXE sha256={sha} bytes={len(data)}")
    print(f"imagebase={hex(imgbase)} sections={[(s[0], hex(s[1])) for s in secs]}")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["name"] + ("" if c["ok"] else f" :: {c['detail']}"))
    print(f"SUMMARY passed={passed}/{len(checks)} failed={len(failed)}")

    out_dir = Path(r"C:\dgps4-a13\work\a13_exe_evidence")
    out_dir.mkdir(exist_ok=True)
    serial = []
    for c in checks:
        d0 = c["detail"]
        serial.append({"name": c["name"], "ok": bool(c["ok"]),
                       "detail": str(d0) if not isinstance(d0, (dict, list, str, int, float, bool, type(None))) else d0})
    (out_dir / "indep_exe_anchor_checks.json").write_text(json.dumps({
        "exe_sha256": sha, "exe_bytes": len(data), "checks": serial,
        "passed": passed, "total": len(checks),
    }, indent=2, default=str), encoding="utf-8")
    with (out_dir / "indep_exe_disasm_anchors.txt").open("w", encoding="utf-8") as f:
        for name, insns in dump:
            f.write(f"=== {name} ({len(insns)} insns) ===\n")
            for a, mn, op, raw in insns:
                f.write(f"{a:012x}  {raw.hex():24s} {mn} {op}\n")
            f.write("\n")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
