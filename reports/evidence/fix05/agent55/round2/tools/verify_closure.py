#!/usr/bin/env python3
"""Independent closure verifier for the agent-55 owner-adapter Orbis ELF.

Reads the ELF directly (stdlib only, no external tools) and prints:
  * artifact sizes + SHA-256 (ELF/OELF/eboot/PKG)
  * raw machine-code bytes of ps4OpenH264HookCompiled / aacDecoderCompiled
  * defined Wels/aacDecoder symbols with sizes
  * Mp4MovieAudioPcmSource::open overload present (demuxer-borrowing API)
  * .data.rel.ro vtable relocations for Mp4MovieAudioPcmSource
  * focused call-chain symbols present in .symtab
"""
import hashlib
import struct
from pathlib import Path

OUT = Path(r"C:\dgps4-a55\work\orbis\out")
ELF = OUT / "drunken_goddess.elf"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_elf(path: Path):
    b = path.read_bytes()
    e_shoff = struct.unpack_from("<Q", b, 0x28)[0]
    e_shentsize, e_shnum, _ = struct.unpack_from("<HHH", b, 0x3A)
    secs = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        vals = struct.unpack_from("<IIQQQQIIQQ", b, off)
        secs.append(vals)
    return b, secs


def cstr(b, base, idx):
    if not idx:
        return ""
    end = b.find(b"\0", base + idx)
    return b[base + idx:end].decode("utf-8", "replace")


b, secs = parse_elf(ELF)
symsec = [s for s in secs if s[1] == 2][0]
strbase = secs[symsec[6]][4]
syms = {}
for k in range(symsec[5] // 24):
    off = symsec[4] + k * 24
    st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", b, off)
    nm = cstr(b, strbase, st_name)
    if not nm:
        continue
    syms.setdefault(nm, []).append((st_value, st_size, st_info, st_shndx))


def sec_of(va):
    for s in secs:
        if s[1] == 1 and s[3] <= va < s[3] + s[5]:
            return s
    return None


def bytes_at(va, n):
    s = sec_of(va)
    if not s:
        return None
    off = s[4] + (va - s[3])
    return b[off:off + n]


lines = []
lines.append("agent-55 fix05 round 2: independent owner-adapter Orbis ELF closure verification (verify_closure.py)")
for name in ("drunken_goddess.elf", "drunken_goddess.oelf", "drunken_goddess.eboot.bin",
             "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"):
    p = OUT / name
    lines.append(f"ARTIFACT {name}: {p.stat().st_size} bytes sha256={sha256(p)}")

eboot = (OUT / "drunken_goddess.eboot.bin").read_bytes()
lines.append(f"SELF magic eboot: {eboot[:4].hex()} ({'fSELF' if eboot[:4] == bytes.fromhex('4f153d1d') else 'UNEXPECTED'})")

# 1. raw hook bytes
for sym in ("_ZN2dg5video23ps4OpenH264HookCompiledEv", "_ZN2dg5video18aacDecoderCompiledEv"):
    ent = syms.get(sym, [None])[0]
    if not ent:
        lines.append(f"HOOK {sym}: NOT FOUND")
        continue
    va, size, _, _ = ent
    raw = bytes_at(va, 8)
    ok = raw[:8] == bytes.fromhex("554889e5b0015dc3")
    lines.append(f"HOOK {sym}: va=0x{va:x} size={size} bytes={raw.hex()} compiled_true={ok}")

# 2. decode symbols defined
for sym in ("WelsCreateDecoder", "WelsDestroyDecoder"):
    ent = syms.get(sym)
    if ent:
        va, size, info, shndx = ent[0]
        lines.append(f"VIDEO_LIB {sym}: va=0x{va:x} size={size} type={info & 0xf} defined_in_text={shndx == 1}")
    else:
        lines.append(f"VIDEO_LIB {sym}: NOT FOUND")
for sym in ("aacDecoder_Open", "aacDecoder_ConfigRaw", "aacDecoder_Fill", "aacDecoder_DecodeFrame",
            "aacDecoder_Close", "aacDecoder_SetParam", "aacDecoder_GetStreamInfo"):
    ent = syms.get(sym)
    if ent:
        va, size, info, shndx = ent[0]
        lines.append(f"AUDIO_LIB {sym}: va=0x{va:x} size={size} type={info & 0xf} defined_in_text={shndx == 1}")
    else:
        lines.append(f"AUDIO_LIB {sym}: NOT FOUND")

# 3. owner-adapter API overload
opens = [n for n in syms if "Mp4MovieAudioPcmSource4open" in n]
lines.append("SOURCE OPEN OVERLOADS:")
for n in sorted(opens):
    va, size, _, _ = syms[n][0]
    kind = "demuxer-borrowing (owner adapter)" if "ERKNS0_10Mp4DemuxerE" in n else "OTHER"
    lines.append(f"  {n} va=0x{va:x} size={size} [{kind}]")
lines.append(f"  path-based open(std::string) present: {any('Mp4MovieAudioPcmSource4openERKNSt3__112basic_string' in n for n in syms)}")

# 4. vtable relocations
rela_secs = [s for s in secs if s[1] == 4]  # SHT_RELA (.rela.dyn, .rela.plt)
lines.append("VTABLE _ZTVN2dg5video22Mp4MovieAudioPcmSourceE relocations (SHT_RELA):")
for off in [o for s in rela_secs for o in range(s[4], s[4] + s[5], 24)]:
    r_offset, r_info, r_addend = struct.unpack_from("<QQq", b, off)
    if 0x7a3eb8 <= r_offset < 0x7a3ef0:
        tgt = r_addend if r_info & 0xffffffff == 8 else None
        nm = ""
        if tgt is not None:
            for n, ents in syms.items():
                if any(v == tgt for v, *_ in ents):
                    nm = n
                    break
        lines.append(f"  0x{r_offset:x}: type={r_info & 0xffffffff} -> 0x{tgt:x} {nm}")
# destructor/entry symbols to map vtable slots
vtable_slots = {
    0x7a3ec8: "~D1", 0x7a3ed0: "~D0 (deleting)", 0x7a3ed8: "seekTo",
    0x7a3ee0: "readPcm", 0x7a3ee8: "atEnd",
}
lines.append("VTABLE slot roles: " + ", ".join(f"0x{k:x}={v}" for k, v in vtable_slots.items()))

# 5. chain symbols
chain = [
    "_ZN2dg5video22Mp4MovieAudioPcmSource4openERKNS0_10Mp4DemuxerEPNSt3__112basic_stringIcNS5_11char_traitsIcEENS5_9allocatorIcEEEE",
    "_ZN2dg5video10Mp4Demuxer8openFileERKNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEEPS8_",
    "_ZN2dg7runtime18MovieAudioPlayback7prepareERKNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEEPS8_",
    "_ZN2dg7runtime18MovieAudioPlayback5startEdPNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEE",
    "_ZN2dg7runtime18MovieAudioPlayback4seekEdPNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEE",
    "_ZN2dg7runtime13mixMovieAudioEPNS0_18MovieAudioPlaybackEPfm",
    "_ZN2dg6ps4app15Ps4RuntimePorts4Impl19audioRenderCallbackEPvPfm",
    "_ZN2dg5audio15Ps4AudioRuntime16openWithCallbackERKNS0_9AudioSpecEPFvPvPfmES5_PNSt3__112basic_stringIcNS9_11char_traitsIcEENS9_9allocatorIcEEEE",
    "_ZN2dg6ps4app15Ps4RuntimePorts13tickBootVideoEdPNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEE",
    "_ZN2dg6ps4app15Ps4RuntimePorts12playBootLogoENSt3__117basic_string_viewIcNS2_11char_traitsIcEEEEPNS2_12basic_stringIcS5_NS2_9allocatorIcEEEE",
    "_ZN2dg7runtime20Ps4VideoPresentation4tickEdRKNSt3__18functionIFbRNS_6render8RendererERKNS4_3ps422Ps4VideoPresentContextEPNS2_12basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEEEEE",
]
lines.append("CHAIN SYMBOLS:")
for n in chain:
    ent = syms.get(n)
    if ent:
        va, size, _, shndx = ent[0]
        lines.append(f"  DEFINED 0x{va:x} size={size} {n}")
    else:
        lines.append(f"  MISSING {n}")

text = "\n".join(lines) + "\n"
Path(r"C:\dgps4-a55\work\orbis\verify_closure_out.txt").write_text(text, encoding="utf-8")
print(text)
