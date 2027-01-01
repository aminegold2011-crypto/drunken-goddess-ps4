#!/usr/bin/env python3
"""F6 probe: original GetRetryOpenLevelOptions (0x144e65a70) + thunk 0x144d208e0.

Self-contained (stdlib only; Capstone is optional and only used to emit the
annotated disassembly text). Proves from the pinned original Shipping exe:

  * thunk 0x144d208e0..0x144d20959 advances ctor cursor [rdx+0x20], calls the
    impl at 0x144d20905 and copy-assigns/frees the returned sret FString;
  * impl 0x144e65a70..0x144e65be5:
      - 0x144e65a90 call 0x143d87310 (GameInstance); null -> NewGame path
      - 0x144e65a9d call 0x144da8e20 (subsystem from GI); null -> NewGame path
      - 0x144e65aad call 0x144e0c370 (ChallengeCheck); true -> empty FString
      - 0x144e65ac2 cmp byte [rbx+0x1b7],0  -> "From=Continue?" (beats +0x1d4/+0x1b5)
      - 0x144e65ad9 cmp byte [rbx+0x1d4],0 / 0x144e65ae2 cmp byte [rbx+0x1b5],0
        -> empty FString
      - otherwise -> "From=NewGame?"
      - literals at 0x14793e968 ("From=Continue?") and 0x14793e988 ("From=NewGame?")
  * ChallengeCheck 0x144e0c370..0x144e0c39a:
      - call 0x144480680 (ShippingDemoFlag; bytes 32 c0 c3 = xor al,al; ret)
      - cmp byte [rbx+0x3f0], 1 (exact equality, so flag values like 2 are not
        challenge); true -> al=1 else al=0
  * truth table over (subsystem_present, challenge_flag, continue_flag,
    flag_1d4, flag_1b5) = 32 rows; cross-check against
    analysis/gameplay/scoring_vectors.json U16_018..U16_027.

Usage (from repo root):
  python tools/parity/fix12_agent22_retry_open_level_options.py \
      --exe C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \
      --out reports/evidence/fix12/agent22

Exit code 0 only when every pin/byte/call/lea/vector check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
PIN_SIZE = 151393064
PIN_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
PIN_IMAGE_BASE = 0x140000000

IMPL_VA = 0x144E65A70
IMPL_RET_VA = 0x144E65BE5
THUNK_VA = 0x144D208E0
THUNK_RET_VA = 0x144D20959
CHALLENGE_VA = 0x144E0C370
CHALLENGE_RET_VA = 0x144E0C39A
DEMO_FLAG_VA = 0x144480680
CONTINUE_LITERAL_VA = 0x14793E968
NEWGAME_LITERAL_VA = 0x14793E988


class PE:
    """Minimal PE32+ parser with RVA<->file-offset mapping."""

    def __init__(self, path: Path):
        data = path.read_bytes()
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not an MZ image")
        e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
        if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff = e_lfanew + 4
        (self.machine, self.nsec, _ts, _sym, _nsym,
         self.opt_size, self.characteristics) = struct.unpack_from("<HHIIIHH", data, coff)
        opt = coff + 20
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError("not PE32+ (magic=%#x)" % magic)
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.size_of_headers = struct.unpack_from("<I", data, opt + 60)[0]
        self.subsystem = struct.unpack_from("<H", data, opt + 68)[0]
        self.num_rva_and_sizes = struct.unpack_from("<I", data, opt + 108)[0]
        self.data_dirs = []
        dd = opt + 112
        for i in range(min(self.num_rva_and_sizes, 16)):
            rva, size = struct.unpack_from("<II", data, dd + 8 * i)
            self.data_dirs.append((rva, size))
        sec = opt + self.opt_size
        self.sections = []
        for i in range(self.nsec):
            off = sec + 40 * i
            name = data[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
            chars = struct.unpack_from("<I", data, off + 36)[0]
            self.sections.append(dict(name=name, vsize=vsize, vaddr=vaddr,
                                      rawsize=rawsize, rawptr=rawptr, chars=chars))

    def off_for_va(self, va: int):
        rva = va - self.image_base
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rawsize"]):
                delta = rva - s["vaddr"]
                if delta >= s["rawsize"]:
                    return None
                return s["rawptr"] + delta
        return None

    def read_va(self, va: int, n: int):
        off = self.off_for_va(va)
        if off is None or off + n > len(self.data):
            return None
        return self.data[off:off + n]

    def wstr(self, va: int, maxchars: int = 128):
        off = self.off_for_va(va)
        if off is None:
            return None
        out = []
        for i in range(maxchars):
            if off + 2 * i + 2 > len(self.data):
                break
            ch = struct.unpack_from("<H", self.data, off + 2 * i)[0]
            if ch == 0:
                break
            out.append(chr(ch))
        return "".join(out)

    def pdata_lookup(self, va: int):
        """Find RUNTIME_FUNCTION entry containing va in the exception directory."""
        rva = va - self.image_base
        if len(self.data_dirs) <= 3:
            return None
        prva, psize = self.data_dirs[3]
        off = self.off_for_va(self.image_base + prva)
        if off is None or psize < 12:
            return None
        count = psize // 12
        for i in range(count):
            begin, end, unwind = struct.unpack_from("<III", self.data, off + 12 * i)
            if begin <= rva < end:
                return {
                    "begin_va": hex(self.image_base + begin),
                    "end_va": hex(self.image_base + end),
                    "unwind_va": hex(self.image_base + unwind),
                }
        return None


def rel32_target(pe: PE, call_va: int):
    raw = pe.read_va(call_va, 5)
    if raw is None or raw[0] != 0xE8:
        return None
    rel = struct.unpack_from("<i", raw, 1)[0]
    return call_va + 5 + rel


def lea_rip_target(pe: PE, lea_va: int):
    raw = pe.read_va(lea_va, 7)
    if raw is None or raw[:3] != b"\x48\x8d\x15":
        return None
    disp = struct.unpack_from("<i", raw, 3)[0]
    return lea_va + 7 + disp


# Raw-byte anchors pinned from the original Shipping exe (verified 2027-01-01).
BYTE_CHECKS = [
    # Thunk 0x144d208e0: frame, cursor advance [rdx+0x20], sret call, copy/free, ret.
    (0x144D208E0, "48895c2408574883ec30", "thunk prologue: mov [rsp+8],rbx; push rdi; sub rsp,0x30"),
    (0x144D208EA, "4c8b4a20", "thunk: mov r9,[rdx+0x20] (ctor cursor)"),
    (0x144D208EE, "33c0", "thunk: xor eax,eax"),
    (0x144D208F0, "4d85c9", "thunk: test r9,r9"),
    (0x144D208F9, "4903c1", "thunk: add rax,r9"),
    (0x144D208FC, "48894220", "thunk: mov [rdx+0x20],rax (cursor += (r9?1:0)+r9)"),
    (0x144D20900, "488d542420", "thunk: lea rdx,[rsp+0x20] (sret buffer)"),
    (0x144D20905, "e866511400", "thunk: call 0x144e65a70 GetRetryOpenLevelOptions"),
    (0x144D2091A, "e8113b4afc", "thunk: call 0x1411c4430 free old [rdi]"),
    (0x144D2094A, "e8e13a4afc", "thunk: call 0x1411c4430 free temp sret"),
    (0x144D20959, "c3", "thunk: ret"),
    (0x144D2095A, "cc", "thunk: int3 padding after ret"),
    # Impl 0x144e65a70.
    (0x144E65A70, "48895c240848896c2410565741564883ec70",
     "impl prologue: save rbx/rbp; push rsi,rdi,r14; sub rsp,0x70"),
    (0x144E65A82, "4533f6", "impl: xor r14d,r14d (zero reg for flags/empty)"),
    (0x144E65A85, "488bfa", "impl: mov rdi,rdx (sret FString out)"),
    (0x144E65A90, "e87b18f2fe", "impl: call 0x143d87310 (GameInstance)"),
    (0x144E65A95, "4885c0", "impl: test rax,rax"),
    (0x144E65A98, "7435", "impl: je 0x144e65acf (no GI -> rbx=0 -> NewGame path)"),
    (0x144E65A9A, "488bc8", "impl: mov rcx,rax"),
    (0x144E65A9D, "e87e33f4ff", "impl: call 0x144da8e20 (subsystem from GI)"),
    (0x144E65AA2, "488bd8", "impl: mov rbx,rax (subsystem)"),
    (0x144E65AA5, "4885c0", "impl: test rax,rax"),
    (0x144E65AA8, "7428", "impl: je 0x144e65ad2 (no subsystem -> al=0 -> NewGame path)"),
    (0x144E65AAA, "488bc8", "impl: mov rcx,rax"),
    (0x144E65AAD, "e8be68faff", "impl: call 0x144e0c370 (ChallengeCheck)"),
    (0x144E65AB2, "84c0", "impl: test al,al"),
    (0x144E65AB4, "740c", "impl: je 0x144e65ac2 (not challenge)"),
    (0x144E65AB6, "4c8937", "impl: mov [rdi],r14 (FString.Data = null)"),
    (0x144E65AB9, "4c897708", "impl: mov [rdi+8],r14 (FString length/cap = 0)"),
    (0x144E65ABD, "e90c010000", "impl: jmp 0x144e65bce (return empty string)"),
    (0x144E65AC2, "4438b3b7010000", "impl: cmp byte [rbx+0x1b7],r14b (continue flag)"),
    (0x144E65AC9, "7407", "impl: je 0x144e65ad2 (no continue -> al=0 path)"),
    (0x144E65ACB, "b001", "impl: mov al,1 (continue seen)"),
    (0x144E65ACD, "eb0a", "impl: jmp 0x144e65ad9"),
    (0x144E65ACF, "498bde", "impl: mov rbx,r14 (no GI -> subsystem null)"),
    (0x144E65AD2, "32c0", "impl: xor al,al"),
    (0x144E65AD4, "4885db", "impl: test rbx,rbx"),
    (0x144E65AD7, "7453", "impl: je 0x144e65b2c (NewGame literal)"),
    (0x144E65AD9, "4438b3d4010000", "impl: cmp byte [rbx+0x1d4],r14b (block flag 1)"),
    (0x144E65AE0, "750d", "impl: jne 0x144e65aef (blocked path)"),
    (0x144E65AE2, "4438b3b5010000", "impl: cmp byte [rbx+0x1b5],r14b (block flag 2)"),
    (0x144E65AE9, "7504", "impl: jne 0x144e65aef (blocked path)"),
    (0x144E65AEB, "84c0", "impl: test al,al (continue flag?)"),
    (0x144E65AED, "743d", "impl: je 0x144e65b2c (NewGame literal)"),
    (0x144E65AEF, "84c0", "impl: test al,al"),
    (0x144E65AF1, "7425", "impl: je 0x144e65b18 (empty literal branch)"),
    (0x144E65AF3, "488d156e8ead02", "impl: lea rdx,[rip+0x2ad8e6e] -> 0x14793e968"),
    (0x144E65B18, "4c89742448", "impl: empty path: mov [rsp+0x48],r14 (null FString ptr)"),
    (0x144E65B2C, "488d15558ead02", "impl: lea rdx,[rip+0x2ad8e55] -> 0x14793e988"),
    (0x144E65B33, "488d4c2460", "impl: lea rcx,[rsp+0x60] (temp FString)"),
    (0x144E65B3D, "bb0c000000", "impl: mov ebx,0xc (NewGame literal length)"),
    (0x144E65B7D, "4c8937", "impl: zero sret FString data"),
    (0x144E65BC1, "4885f6", "impl: test rsi,rsi (literal temp)"),
    (0x144E65BE5, "c3", "impl: ret"),
    # ChallengeCheck 0x144e0c370.
    (0x144E0C370, "40534883ec20488bd9", "ChallengeCheck prologue: push rbx; sub rsp,0x20; mov rbx,rcx"),
    (0x144E0C379, "e8024367ff", "ChallengeCheck: call 0x144480680 (ShippingDemoFlag)"),
    (0x144E0C37E, "84c0", "ChallengeCheck: test al,al"),
    (0x144E0C380, "7511", "ChallengeCheck: jne 0x144e0c393 (demo build -> false)"),
    (0x144E0C382, "80bbf003000001", "ChallengeCheck: cmp byte [rbx+0x3f0],1 (exact challenge flag)"),
    (0x144E0C389, "7508", "ChallengeCheck: jne 0x144e0c393 (not exactly 1 -> false)"),
    (0x144E0C38B, "b001", "ChallengeCheck: mov al,1"),
    (0x144E0C393, "32c0", "ChallengeCheck: xor al,al"),
    (0x144E0C39A, "c3", "ChallengeCheck: ret"),
    (0x144E0C39B, "cc", "ChallengeCheck: int3 padding"),
    # ShippingDemoFlag 0x144480680.
    (0x144480680, "32c0c3", "0x144480680: xor al,al; ret (demo flag false in Shipping exe)"),
]

CALL_CHECKS = [
    (0x144D20905, 0x144E65A70, "thunk -> GetRetryOpenLevelOptions impl"),
    (0x144E65A90, 0x143D87310, "impl -> GameInstance getter"),
    (0x144E65A9D, 0x144DA8E20, "impl -> subsystem getter"),
    (0x144E65AAD, 0x144E0C370, "impl -> ChallengeCheck"),
    (0x144E65B64, 0x1411C4430, "impl -> FString free #1"),
    (0x144E65B78, 0x1411C4430, "impl -> FString free #2"),
    (0x144E65BC9, 0x1411C4430, "impl -> FString free #3"),
    (0x144D2091A, 0x1411C4430, "thunk -> FString free #1"),
    (0x144D2094A, 0x1411C4430, "thunk -> FString free #2"),
    (0x144E0C379, 0x144480680, "ChallengeCheck -> ShippingDemoFlag"),
]

LEA_CHECKS = [
    (0x144E65AF3, CONTINUE_LITERAL_VA, "From=Continue?", "impl Continue literal"),
    (0x144E65B2C, NEWGAME_LITERAL_VA, "From=NewGame?", "impl NewGame literal"),
]


def evaluate_disasm_policy(has_gi: bool, has_subsystem: bool, challenge_flag: int,
                           continue_flag: int, flag_1d4: int, flag_1b5: int,
                           demo_build: bool = False, exact_challenge_offset: bool = True) -> str:
    """Faithful translation of the pinned impl bytes (not the C++ port)."""
    if not has_gi or not has_subsystem:
        return "From=NewGame?"
    challenge = (not demo_build) and (
        (challenge_flag & 0xFF) == 1 if exact_challenge_offset else bool(challenge_flag & 0xFF))
    if challenge:
        return ""
    if continue_flag & 0xFF:
        return "From=Continue?"
    if (flag_1d4 & 0xFF) or (flag_1b5 & 0xFF):
        return ""
    return "From=NewGame?"


def vector_eval(inp: dict) -> str:
    return evaluate_disasm_policy(
        has_gi=inp.get("has_gi", True),
        has_subsystem=inp.get("has_subsystem", True),
        challenge_flag=int(inp.get("challenge_flag_3f0", 0)),
        continue_flag=int(inp.get("continue_flag_1b7", 0)),
        flag_1d4=int(inp.get("flag_1d4", 0)),
        flag_1b5=int(inp.get("flag_1b5", 0)),
        demo_build=bool(inp.get("demo_build", False)),
    )


def disassemble(pe: PE):
    try:
        import capstone  # type: ignore
    except Exception as exc:  # pragma: no cover - optional dependency
        return None, {"available": False, "error": str(exc)}
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    ranges = [
        ("thunk_144d208e0_GetRetryOpenLevelOptions_ctor", THUNK_VA, THUNK_RET_VA + 2),
        ("impl_144e65a70_GetRetryOpenLevelOptions", IMPL_VA, IMPL_RET_VA + 1),
        ("ChallengeCheck_144e0c370", CHALLENGE_VA, CHALLENGE_RET_VA + 2),
        ("ShippingDemoFlag_144480680", DEMO_FLAG_VA, DEMO_FLAG_VA + 3),
    ]
    lines = []
    info = {"available": True, "version": getattr(capstone, "__version__", "unknown"),
            "ranges": []}
    for name, start, end in ranges:
        raw = pe.read_va(start, end - start)
        lines.append("######## %s  %#x..%#x ########" % (name, start, end - 1))
        count = 0
        for ins in md.disasm(raw, start):
            notes = []
            for op in ins.operands:
                if op.type == capstone.x86.X86_OP_IMM:
                    tgt = op.imm & 0xFFFFFFFFFFFFFFFF
                    if ins.mnemonic == "call":
                        notes.append("call -> %#x" % tgt)
                    elif ins.mnemonic.startswith("j"):
                        notes.append("jmp -> %#x" % tgt)
                elif op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                    tgt = ins.address + ins.size + op.mem.disp
                    note = "rip -> %#x" % tgt
                    w = pe.wstr(tgt, 64)
                    if w and len(w) >= 3 and all(32 <= ord(ch) < 0x3000 for ch in w[:20]):
                        note += " wstr=%r" % w
                    notes.append(note)
            line = "%#x: %-24s %-8s %s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str)
            if notes:
                line += "   ; " + " | ".join(notes)
            lines.append(line)
            count += 1
        lines.append("")
        info["ranges"].append({"name": name, "start": hex(start), "end": hex(end - 1),
                               "instructions": count})
    return "\n".join(lines) + "\n", info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=str(REPO_ROOT / "reports" / "evidence" / "fix12" / "agent22"))
    ap.add_argument("--vectors", default=str(REPO_ROOT / "analysis" / "gameplay" / "scoring_vectors.json"))
    ap.add_argument("--skip-vectors", action="store_true")
    args = ap.parse_args()

    exe_path = Path(args.exe)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    problems = []
    checks = []

    if not exe_path.is_file():
        print("FAIL: exe not found: %s" % exe_path)
        return 2
    data = exe_path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    size = len(data)
    if size != PIN_SIZE:
        problems.append("exe size mismatch: %d != pinned %d" % (size, PIN_SIZE))
    if sha != PIN_SHA256:
        problems.append("exe sha256 mismatch: %s != pinned %s" % (sha, PIN_SHA256))

    pe = PE(exe_path)
    if pe.image_base != PIN_IMAGE_BASE:
        problems.append("image base mismatch: %#x != pinned %#x" % (pe.image_base, PIN_IMAGE_BASE))

    # Byte-level anchors.
    byte_results = []
    for va, hexbytes, desc in BYTE_CHECKS:
        want = bytes.fromhex(hexbytes)
        got = pe.read_va(va, len(want))
        ok = got == want
        byte_results.append({"va": hex(va), "bytes": hexbytes, "desc": desc, "ok": ok,
                             "got": None if got is None else got.hex()})
        if not ok:
            problems.append("byte mismatch at %#x (%s): got %s" % (
                va, desc, None if got is None else got.hex()))

    # Relative call targets.
    call_results = []
    for va, want, desc in CALL_CHECKS:
        got = rel32_target(pe, va)
        ok = got == want and pe.read_va(va, 1) == b"\xe8"
        call_results.append({"va": hex(va), "target": None if got is None else hex(got),
                             "expected": hex(want), "desc": desc, "ok": ok})
        if not ok:
            problems.append("call target mismatch at %#x (%s): got %s" % (
                va, desc, None if got is None else hex(got)))

    # RIP-relative string literals (raw bytes + UTF-16 decode).
    lea_results = []
    for va, want_va, want_str, desc in LEA_CHECKS:
        got_va = lea_rip_target(pe, va)
        got_str = pe.wstr(got_va, 64) if got_va is not None else None
        ok = got_va == want_va and got_str == want_str
        lea_results.append({"va": hex(va), "target": None if got_va is None else hex(got_va),
                            "expected_target": hex(want_va), "string": got_str,
                            "expected_string": want_str, "desc": desc, "ok": ok})
        if not ok:
            problems.append("lea literal mismatch at %#x (%s): target=%s str=%r" % (
                va, desc, None if got_va is None else hex(got_va), got_str))

    # .pdata bounds (subsystem-version dependent, recorded not required).
    pdata = {}
    for name, va in [("thunk", THUNK_VA), ("impl", IMPL_VA),
                     ("challenge_check", CHALLENGE_VA), ("demo_flag", DEMO_FLAG_VA)]:
        pdata[name] = pe.pdata_lookup(va)

    # Truth table over 5 flags (has_gi=True, demo_build=False).
    rows = []
    counts = {"From=NewGame?": 0, "From=Continue?": 0, "": 0}
    for mask in range(32):
        subsystem = bool(mask & 0x10)
        challenge = bool(mask & 0x08)
        cont = bool(mask & 0x04)
        f1d4 = bool(mask & 0x02)
        f1b5 = bool(mask & 0x01)
        out = evaluate_disasm_policy(True, subsystem, int(challenge), int(cont),
                                     int(f1d4), int(f1b5), False)
        counts[out] += 1
        rows.append({
            "subsystem_present": subsystem, "challenge_flag_3f0_eq_1": challenge,
            "continue_flag_1b7": cont, "flag_1d4": f1d4, "flag_1b5": f1b5, "result": out,
        })
    if counts != {"From=NewGame?": 17, "From=Continue?": 4, "": 11}:
        problems.append("truth-table counts unexpected: %r" % counts)

    extra_rows = []
    extra_cases = [
        ("no_gi", dict(has_gi=False)),
        ("no_subsystem", dict(has_subsystem=False)),
        ("challenge_eq_1", dict(challenge_flag=1)),
        ("challenge_eq_2_not_challenge", dict(challenge_flag=2)),
        ("challenge_beats_continue", dict(challenge_flag=1, continue_flag=1)),
        ("challenge_beats_block", dict(challenge_flag=1, flag_1d4=1)),
        ("continue_beats_1d4", dict(continue_flag=1, flag_1d4=1)),
        ("continue_beats_1b5", dict(continue_flag=1, flag_1b5=1)),
        ("continue_eq_2_nonzero", dict(continue_flag=2)),
        ("block_1_d4", dict(flag_1d4=1)),
        ("block_1_b5", dict(flag_1b5=1)),
        ("block_both", dict(flag_1d4=1, flag_1b5=1)),
        ("demo_challenge_ignored", dict(challenge_flag=1, demo_build=True)),
    ]
    for name, kw in extra_cases:
        out = evaluate_disasm_policy(
            has_gi=kw.get("has_gi", True), has_subsystem=kw.get("has_subsystem", True),
            challenge_flag=kw.get("challenge_flag", 0),
            continue_flag=kw.get("continue_flag", 0),
            flag_1d4=kw.get("flag_1d4", 0), flag_1b5=kw.get("flag_1b5", 0),
            demo_build=kw.get("demo_build", False))
        extra_rows.append({"case": name, "inputs": kw, "result": out})

    # U16 vector cross-check (only the get_retry_open_level_options runner rows).
    vector_check = {"path": args.vectors, "checked": 0, "matched": 0, "rows": []}
    if not args.skip_vectors:
        vpath = Path(args.vectors)
        if not vpath.is_file():
            problems.append("vectors file missing: %s" % vpath)
        else:
            vdoc = json.loads(vpath.read_text(encoding="utf-8"))
            for vec in vdoc.get("vectors", []):
                if vec.get("runner") != "get_retry_open_level_options":
                    continue
                got = vector_eval(vec.get("inputs", {}))
                want = vec.get("expected")
                ok = got == want
                vector_check["checked"] += 1
                vector_check["matched"] += int(ok)
                vector_check["rows"].append({"id": vec.get("id"), "inputs": vec.get("inputs", {}),
                                             "expected": want, "got": got, "ok": ok})
            if vector_check["checked"] == 0:
                problems.append("no U16 get_retry_open_level_options vectors found")
            elif vector_check["matched"] != vector_check["checked"]:
                problems.append("U16 vector mismatch: %d/%d" % (
                    vector_check["matched"], vector_check["checked"]))

    disasm_text, disasm_info = disassemble(pe)
    if disasm_text:
        (out_dir / "retry_open_level_options_disasm.txt").write_text(
            disasm_text, encoding="utf-8", newline="\n")

    report = {
        "schema": "fix12.agent22.retry_open_level_options_probe.v1",
        "task": "fix12",
        "agent": 22,
        "method": "raw PE byte anchors (stdlib) + optional Capstone disassembly text",
        "exe": {
            "path": str(exe_path),
            "size": size,
            "sha256": sha,
            "image_base": hex(pe.image_base),
            "pinned_size": PIN_SIZE,
            "pinned_sha256": PIN_SHA256,
            "pinned_image_base": hex(PIN_IMAGE_BASE),
            "size_ok": size == PIN_SIZE,
            "sha256_ok": sha == PIN_SHA256,
        },
        "functions": {
            "thunk": {"va": hex(THUNK_VA), "ret_va": hex(THUNK_RET_VA),
                      "pdata": pdata.get("thunk")},
            "impl": {"va": hex(IMPL_VA), "ret_va": hex(IMPL_RET_VA),
                     "pdata": pdata.get("impl")},
            "challenge_check": {"va": hex(CHALLENGE_VA), "ret_va": hex(CHALLENGE_RET_VA),
                                "pdata": pdata.get("challenge_check")},
            "shipping_demo_flag": {"va": hex(DEMO_FLAG_VA), "pdata": pdata.get("demo_flag")},
        },
        "byte_checks": {"total": len(byte_results),
                        "passed": sum(1 for c in byte_results if c["ok"]),
                        "rows": byte_results},
        "call_checks": {"total": len(call_results),
                        "passed": sum(1 for c in call_results if c["ok"]),
                        "rows": call_results},
        "lea_checks": {"total": len(lea_results),
                       "passed": sum(1 for c in lea_results if c["ok"]),
                       "rows": lea_results},
        "recovered_precedence": [
            "!has_gi || !subsystem_present -> 'From=NewGame?'",
            "ChallengeCheck(subsystem, +0x3f0 == 1, demo) -> '' (empty FString; demo_build forces false)",
            "byte [+0x1b7] != 0 -> 'From=Continue?' (checked before +0x1d4/+0x1b5)",
            "byte [+0x1d4] != 0 || byte [+0x1b5] != 0 -> ''",
            "else -> 'From=NewGame?'",
        ],
        "truth_table": {"dimensions": ["subsystem_present", "challenge_flag_3f0_eq_1",
                                        "continue_flag_1b7", "flag_1d4", "flag_1b5"],
                        "has_gi": True, "demo_build": False,
                        "rows": rows, "counts": counts},
        "extra_cases": extra_rows,
        "u16_vector_crosscheck": vector_check,
        "capstone": disasm_info,
        "problems": problems,
        "verdict": "PASS" if not problems else "FAIL",
    }
    probe_path = out_dir / "retry_open_level_options_probe.json"
    probe_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8", newline="\n")

    print("exe: %s (%d B, sha256 %s)" % (exe_path, size, sha))
    print("pins: size_ok=%s sha256_ok=%s image_base=%#x" % (
        size == PIN_SIZE, sha == PIN_SHA256, pe.image_base))
    print("byte_checks: %d/%d" % (report["byte_checks"]["passed"], len(byte_results)))
    print("call_checks: %d/%d" % (report["call_checks"]["passed"], len(call_results)))
    print("lea_checks: %d/%d" % (report["lea_checks"]["passed"], len(lea_results)))
    for name, entry in pdata.items():
        print("pdata[%s]: %s" % (name, entry))
    print("truth_table counts: %s" % json.dumps(counts))
    print("u16 vectors: %d/%d matched" % (vector_check["matched"], vector_check["checked"]))
    print("capstone: %s" % json.dumps(disasm_info))
    if problems:
        for p in problems:
            print("PROBLEM: %s" % p)
        print("VERDICT: FAIL")
        return 1
    print("wrote: %s" % probe_path)
    if disasm_text:
        print("wrote: %s" % (out_dir / "retry_open_level_options_disasm.txt"))
    print("VERDICT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
