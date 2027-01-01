from pathlib import Path
import struct

d = Path(r'C:\dgps4-a57\work\par03_e\raw_uassets\DA_MainGameRule.uasset').read_bytes()
print('--- raw bytes 10b8..1150 ---')
for i in range(0x10b8, 0x1150, 16):
    print(f'{i:04x}  ' + d[i:i+16].hex(' '))
print('--- aligned candidates 10b8..1150 ---')
for i in range(0x10b8, 0x1150):
    b = d[i:i+4]
    f = struct.unpack('<f', b)[0]
    if f in (1.0, 2.0, 1.5, 0.5):
        print(f'{i:#x}: {b.hex(" ")} f={f}')
print('--- all 1.0f/2.0f/1.5f occurrences with context ---')
for target in (1.0, 2.0, 1.5):
    pat = struct.pack('<f', target)
    pos = []
    k = 0
    while True:
        k = d.find(pat, k)
        if k < 0:
            break
        pos.append(hex(k))
        k += 1
    print(target, pos)
