import struct, json, sys
import capstone

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
d = open(EXE, "rb").read()
e_lfanew = struct.unpack_from("<I", d, 0x3c)[0]
assert d[e_lfanew:e_lfanew+4] == b"PE\0\0"
coff = e_lfanew + 4
machine, nsec, ts, symptr, nsym, optsize, chars = struct.unpack_from("<HHIIIHH", d, coff)
opt = coff + 20
magic = struct.unpack_from("<H", d, opt)[0]
image_base = struct.unpack_from("<Q", d, opt + 24)[0]
sec_off = opt + optsize
sections = []
for i in range(nsec):
    s = sec_off + i * 40
    name = d[s:s+8].rstrip(b"\0").decode("ascii", "replace")
    vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", d, s + 8)
    sections.append(dict(name=name, vsize=vsize, vaddr=vaddr, rsize=rsize, rptr=rptr))
print("image_base", hex(image_base), "sections", [(s["name"], hex(s["vaddr"]), hex(s["rsize"]), hex(s["rptr"])) for s in sections])

def off_to_rva(off):
    for s in sections:
        if s["rptr"] <= off < s["rptr"] + s["rsize"]:
            return s["vaddr"] + (off - s["rptr"]), s["name"]
    return None, None

def find_utf16(sub):
    hits = []
    pat = sub.encode("utf-16le")
    start = 0
    while True:
        i = d.find(pat, start)
        if i < 0: break
        hits.append(i); start = i + 1
    return hits
def find_ascii(sub):
    hits=[]; pat=sub.encode("ascii"); start=0
    while True:
        i=d.find(pat,start)
        if i<0: break
        hits.append(i); start=i+1
    return hits

targets = {
    "NoEOS": find_utf16("NoEOS"),
    " -NoEOS": find_utf16(" -NoEOS"),
    "NOSPLASH": find_utf16("NOSPLASH"),
    "SaveGames/": find_utf16("SaveGames/"),
    "%sSaveGames/%s.sav": find_utf16("%sSaveGames/%s.sav"),
    "%s.sav": find_utf16("%s.sav"),
    "MySaveModule": find_utf16("MySaveModule"),
    "DrunkenGoddessReflux": find_utf16("DrunkenGoddessReflux"),
    "GameDefaultMap": find_ascii("GameDefaultMap"),
    "TitleMap": find_ascii("TitleMap"),
    "ServerDefaultMap": find_ascii("ServerDefaultMap"),
    "GameInstanceClass": find_ascii("GameInstanceClass"),
    "GlobalDefaultGameMode": find_ascii("GlobalDefaultGameMode"),
    "FEngineLoop::PreInitPreStartupScreen": find_ascii("FEngineLoop::PreInitPreStartupScreen"),
}
rvamap = {}
for name, offs in targets.items():
    for off in offs:
        rva, sec = off_to_rva(off)
        rvamap.setdefault(rva, []).append((name, off))
        print(f"target {name!r} file_off={off:#x} rva={rva:#x} sec={sec}")

text = next(s for s in sections if s["name"] == ".text")
tb = d[text["rptr"]:text["rptr"] + text["rsize"]]
base_rva = text["vaddr"]
# collect xrefs
xrefs = {}
import re
pat = re.compile(rb"[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]")
count = 0
for m in pat.finditer(tb):
    i = m.start()
    if i + 7 > len(tb): continue
    disp = struct.unpack_from("<i", tb, i + 3)[0]
    insn_rva = base_rva + i
    tgt = insn_rva + 7 + disp
    if tgt in rvamap:
        xrefs.setdefault(tgt, []).append(insn_rva)
for tgt, insns in sorted(xrefs.items()):
    names = sorted(set(n for n, _ in rvamap[tgt]))
    print("XREF", names, "target_rva", hex(tgt), "insns", len(insns), [hex(x) for x in insns[:8]])
# data pointers (VA or RVA) in non-exec sections
for tgt, names in rvamap.items():
    if tgt in xrefs: continue
    va = image_base + tgt
    p8 = struct.pack("<Q", va); p4 = struct.pack("<I", tgt)
    hits8 = [i for i in range(0, len(d)-8) if False]
print("done xref scan; targets with xrefs:", len(xrefs), "of", len(rvamap))
json.dump({names[0][0] if False else ",".join(sorted(set(n for n,_ in rvamap[t]))): [hex(x) for x in xs] for t, xs in xrefs.items()}, open("xref_scan.json", "w"), indent=1)
