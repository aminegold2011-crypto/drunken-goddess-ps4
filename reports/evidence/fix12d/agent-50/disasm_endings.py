import sys, json, hashlib, struct
import pefile, capstone

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
BASE = 0x140000000
pe = pefile.PE(EXE, fast_load=True)
data = open(EXE, "rb").read()
h = hashlib.sha256(data).hexdigest()
secs = [(s.Name.rstrip(b"\x00").decode(), s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData) for s in pe.sections]
def va_to_off(va):
    rva = va - BASE
    for n, vaddr, vsize, praw, rsize in secs:
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return praw + (rva - vaddr)
    raise ValueError(hex(va))
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = False

def disasm(va, max_bytes=1200, stop_after_ret=2):
    off = va_to_off(va)
    code = data[off:off+max_bytes]
    out = []
    rets = 0
    for ins in md.disasm(code, va):
        out.append(f"0x{ins.address:x}: {ins.bytes.hex():<22} {ins.mnemonic} {ins.op_str}".rstrip())
        if ins.mnemonic == "ret":
            rets += 1
            if rets >= stop_after_ret:
                break
    return out

funcs = {
  "AchieveEnding": 0x144e051a0,
  "ShowEnding": 0x144d86610,
  "HideEnding": 0x144d7f010,
}
res = {"exe": EXE, "exe_size": len(data), "exe_sha256": h, "image_base": hex(BASE), "sections": secs, "functions": {}}
for name, va in funcs.items():
    lines = disasm(va, 1400)
    res["functions"][name] = {"va": hex(va), "bytes": len(lines), "lines": lines}
    with open(rf"C:\dgps4-a50\work\a50-fix12d\disasm_{name}.txt", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(name, hex(va), len(lines), "instructions; first:", lines[0] if lines else "")
json.dump(res, open(r"C:\dgps4-a50\work\a50-fix12d\disasm_endings.json", "w"), indent=1)
print("sha256", h)
