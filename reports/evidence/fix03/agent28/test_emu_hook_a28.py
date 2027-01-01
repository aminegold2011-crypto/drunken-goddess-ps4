import importlib.util, math, struct, sys, json
from pathlib import Path
cand = Path(sys.argv[1]).resolve()
ev = cand / "reports" / "evidence" / "fix03"
sys.path.insert(0, str(ev))
spec = importlib.util.spec_from_file_location("emu_lib_cand", ev / "emu_lib.py")
EL = importlib.util.module_from_spec(spec); spec.loader.exec_module(EL)
e = EL.Emu()
out = {}
out["candidate"] = str(cand)
out["call_site_bytes_0x144e07f57"] = bytes(e.uc.mem_read(0x144E07F57, 6)).hex()
out["expected_ff15b3a9ae01"] = out["call_site_bytes_0x144e07f57"] == "ff15b3a9ae01"
iat = struct.unpack("<Q", bytes(e.uc.mem_read(0x1468F2910, 8)))[0]
out["iat_0x1468f2910_qword"] = hex(iat)
out["iat_points_to_mapped_stub"] = int(iat) in [int(k) for k in e.hooked]
stub_bytes = bytes(e.uc.mem_read(iat, 2)).hex()
out["stub_bytes"] = stub_bytes
# ABI test: call stub with XMM0 set
from unicorn.x86_const import UC_X86_REG_XMM0
vals = [("finite_1.0", 1.0), ("finite_1.5", 1.5), ("finite_neg2", -2.0), ("finite_negzero", -0.0),
        ("finite_0", 0.0), ("finite_subnormal", 1.401298464e-45),
        ("posinf", float("inf")), ("neginf", float("-inf")), ("nan", float("nan")),
        ("snan_bits", struct.unpack("<d", struct.pack("<Q", 0x7ff0000000000001))[0]),
        ("f32_1.0_as_double", 1.0)]
out["abi"] = []
ok_abi = True
for name, v in vals:
    e.uc.reg_write(UC_X86_REG_XMM0, struct.unpack("<Q", struct.pack("<d", v))[0])
    e.uc.reg_write(EL.UC_X86_REG_RAX if hasattr(EL, "UC_X86_REG_RAX") else 0, 0xDEADBEEF) if False else None
    r = e.call(int(iat), ()) & 0xFFFFFFFF
    want = 1 if math.isfinite(v) else 0
    ok = (r == want); ok_abi = ok_abi and ok
    out["abi"].append({"name": name, "input": repr(v), "eax": r, "expected": want, "ok": ok})
out["abi_all_ok"] = ok_abi
# check mapped stub is reachable through the real call instruction inside effective_total_xp_impl
out["V_ATTRS"] = [k for k in dir(EL) if "FINITE" in k.upper()]
print(json.dumps(out, indent=1))
