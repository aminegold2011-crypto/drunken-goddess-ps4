import pefile, struct
exe = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
pe = pefile.PE(exe, fast_load=True); base = pe.OPTIONAL_HEADER.ImageBase
for va in (0x14784c0c0, 0x14784c100, 0x14784c140, 0x14784c180, 0x14784c080, 0x14784c000):
    try:
        o = pe.get_offset_from_rva(va-base); b = pe.__data__[o:o+0x40]
        print(hex(va), b.hex())
    except Exception as e: print(hex(va), e)
# find ascii/utf16 occurrences of LogoMovie in file
data = pe.__data__
import re
for pat in [b'LogoMovie', 'LogoMovie'.encode('utf-16le'), b'T_PRERENDER_OP']:
    hits=[m.start() for m in re.finditer(re.escape(pat), data)]
    print(pat, len(hits), [hex(pe.OPTIONAL_HEADER.ImageBase+pe.get_rva_from_offset(h)) for h in hits[:10]])
