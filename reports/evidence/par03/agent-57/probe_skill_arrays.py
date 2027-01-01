from pathlib import Path
import struct, json

js = json.load(open(r'C:\dgps4-a57\work\cand_par03e\analysis\gameplay\extracted\data\skill_items.json', encoding='utf-8'))['assets']
by = {a['name']: a['properties'] for a in js}
for p in sorted(Path(r'C:\dgps4-a57\work\par03_e\raw_uassets').glob('DA_SkillItemV2_*.uasset')):
    d = p.read_bytes()
    name = p.stem
    prop = by[name]
    arr = prop.get('RankRequiredAlcohol')
    print(f"===== {name} len={len(d)} json req={prop.get('RequiredAlcohol')} arr={arr} mode={prop.get('RankRequiredAlcoholMode')} rate={prop.get('RandomDrawRate')} pct={prop.get('bRequiredAlcoholIsPercentage')}")
    if arr:
        pat = struct.pack('<%di' % len(arr), *arr)
        i = d.find(pat)
        print(' array at', hex(i) if i >= 0 else i)
        if i >= 0:
            lo = max(0, i - 32)
            hi = min(len(d), i + len(pat) + 40)
            for off in range(lo, hi, 16):
                print(f'  {off:04x}  ' + d[off:off+16].hex(' '))
    # also search for common float scales
    for fv in (0.68, 0.7, 1.0, 1.5):
        pos = []
        pat = struct.pack('<f', fv)
        k = 0
        while True:
            k = d.find(pat, k)
            if k < 0:
                break
            pos.append(hex(k))
            k += 1
        print(' float', fv, 'at', pos[:12])
