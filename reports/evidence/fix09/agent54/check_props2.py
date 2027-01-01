import pefile, struct
exe = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
pe = pefile.PE(exe, fast_load=True); base = pe.OPTIONAL_HEADER.ImageBase
def off(va): return pe.get_offset_from_rva(va-base)
for va in (0x14784c420, 0x14784c430, 0x14784c478, 0x14784c4c8):
    o=off(va); b=pe.__data__[o:o+32]
    print(hex(va), b[:16].hex(), repr(b.split(b'\0')[0]))
for va,label in ((0x14784c0c0,'?'),(0x14784c100,'?'),(0x14784c140,'?')):
    o=off(va); b=pe.__data__[o:o+0x40]
    print(hex(va), ' '.join(b[i:i+8].hex() for i in range(0,0x40,8)))
    # UE5 FProperty: Owner(8) Next(8) NamePrivate(8) FlagsPrivate(4+4) ArrayDim(4) ElementSize(4) PropertyFlags(8) RepIndex(2)+pad Offset_Internal(4)...
    for offx in range(0,0x3c,2):
        val=struct.unpack_from('<I', b, offx)[0] if offx+4<=len(b) else None
        if val in (0x348,0x350,0x358): print('   candidate Offset_Internal at +%#x = %#x'%(offx,val))
