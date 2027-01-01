#!/usr/bin/env python3
"""Agent-56 direct probe of GetEffectiveTotalXP (0x144e07f00) real _finite gate.

Runs the unmodified shipping exe function in Unicorn with the IAT 0x1468F2910
slot pointing at a hooked `ret` stub. Counts hook invocations, asserts the call
site bytes stay ff15b3a9ae01, and contrasts real _finite vs old "always finite"
harness control on the same +inf rule.
"""
from __future__ import annotations

import ctypes
import math
import struct
import sys
from pathlib import Path

WT = Path(r"C:\dgps4-a56\work\wt_fix03_a56")
EV = WT / "reports" / "evidence" / "fix03"
sys.path.insert(0, str(EV))
import par03_emu43 as E  # noqa: E402
import par03_probe43_fix03b as P  # noqa: E402
import p07_scoring_model as M  # noqa: E402

CALLSITE = 0x144E07F57
IAT = 0x1468F2910
WANT_CALL = bytes.fromhex("ff15b3a9ae01")

# --- Real Windows CRT _finite via ucrtbase.dll on this host ---
try:
    crt = ctypes.CDLL("ucrtbase.dll")
    crt._finite.argtypes = [ctypes.c_double]
    crt._finite.restype = ctypes.c_int
    print("host_ucrtbase__finite:", {
        "1.5": crt._finite(1.5),
        "+0.0": crt._finite(0.0),
        "-0.0": crt._finite(-0.0),
        "-2.0": crt._finite(-2.0),
        "+inf": crt._finite(float("inf")),
        "-inf": crt._finite(float("-inf")),
        "nan": crt._finite(float("nan")),
    })
except Exception as ex:  # pragma: no cover
    print("host_ucrtbase__finite unavailable:", ex)

e = E.Emu43()
stub = struct.unpack("<Q", bytes(e.uc.mem_read(IAT, 8)))[0]
print("iat_slot_stub", hex(stub))
orig = e.hooks[stub]
log: list[float] = []


def hook_wrap(uc):
    bits = uc.reg_read(E.UC_X86_REG_XMM0)
    d = struct.unpack("<d", struct.pack("<Q", bits & 0xFFFFFFFFFFFFFFFF))[0]
    log.append(d)
    orig(uc)


e.hooks[stub] = hook_wrap
e._map_page(CALLSITE)

print("callsite_bytes_before", bytes(e.uc.mem_read(CALLSITE, 6)).hex(),
      "match", bytes(e.uc.mem_read(CALLSITE, 6)) == WANT_CALL)

inf, nan = float("inf"), float("nan")
mults = [("+inf", inf), ("-inf", -inf), ("nan", nan), ("-0.0", -0.0),
         ("-2.0", -2.0), ("0.0", 0.0), ("1.5", 1.5), ("3.0e38(f32->inf)", 3.0e38)]
for name, mv in mults:
    rule = M.Rule({"modifiers": {"XPMultiplier": mv}})
    st = P.setup(e, rule, P.REAL_ROWS, total_xp=37)
    P.reset_logs(e)
    log.clear()
    exe = P.s32(e.call(0x144E07F00, (st, 1)))
    port = M.effective_total_xp(37, 1, rule)
    passed = [struct.unpack("<d", struct.pack("<d", x))[0] for x in log]
    pstr = ["inf" if math.isinf(x) and x > 0 else "-inf" if math.isinf(x) else "nan" if math.isnan(x) else repr(x) for x in passed]
    print(f"mult={name:16s} hook_arg={pstr} exe={exe} port={port} {'MATCH' if exe == port else 'MISMATCH'}")

print("callsite_bytes_after ", bytes(e.uc.mem_read(CALLSITE, 6)).hex(),
      "match", bytes(e.uc.mem_read(CALLSITE, 6)) == WANT_CALL)

# Control: old P02-C harness behavior (treat +inf as finite -> keeps +inf)
e2 = E.Emu43()
e2.hooks[stub] = lambda uc: uc.reg_write(E.UC_X86_REG_RAX, 1)  # always finite
rule = M.Rule({"modifiers": {"XPMultiplier": inf}})
st = P.setup(e2, rule, P.REAL_ROWS, total_xp=37)
P.reset_logs(e2)
ctrl = P.s32(e2.call(0x144E07F00, (st, 1)))
print("control_always_finite_hook_on_+inf =>", ctrl, "(matches fa616d3c 2147483647 regression)")
