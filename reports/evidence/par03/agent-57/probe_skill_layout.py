from pathlib import Path
import struct, json

js = json.load(open(r'C:\dgps4-a57\work\cand_par03e\analysis\gameplay\extracted\data\skill_items.json', encoding='utf-8'))['assets']
by = {a['name']: a['properties'] for a in js}
for p in sorted(Path(r'C:\dgps4-a57\work\par03_e\raw_uassets').glob('DA_SkillItemV2_*.uasset')):
    d = p.read_bytes()
    name = p.stem
    prop = by[name]
    arr = prop.get('RankRequiredAlcohol')
    print(f"===== {name} len={len(d)} id={prop.get('SkillItemID')} req={prop.get('RequiredAlcohol')} rate={prop.get('RandomDrawRate')} scale={prop.get('DescriptionImageScale')} decay={prop.get('HandCountDrawDecay')} mode={prop.get('RankRequiredAlcoholMode')} pct={prop.get('bRequiredAlcoholIsPercentage')} special={prop.get('bIsSpecial')} glass={prop.get('bRequiresUnopenedGlass')}")
    if arr:
        pat = struct.pack('<%di' % len(arr), *arr)
        i = d.find(pat)
        print(' arr', arr, 'at', hex(i) if i >= 0 else i)
        if i >= 0:
            # look backwards for count
            cnt = len(arr)
            for back in range(4, 25, 4):
                if i - back >= 0 and struct.unpack_from('<i', d, i - back)[0] == cnt:
                    print('  count %d at %#x' % (cnt, i - back))
            lo = max(0, i - 28); hi = min(len(d), i + len(pat) + 28)
            for off in range(lo, hi, 16):
                print(f'  {off:04x}  ' + d[off:off+16].hex(' '))
    # search for --4 nearby for offset-mode item
    if name == 'DA_SkillItemV2_0009':
        pat = struct.pack('<4i', -4, -3, -2, -1)
        i = d.find(pat)
        print(' offset arr at', hex(i))
        for off in range(max(0, i - 40), min(len(d), i + 40), 16):
            print(f'  {off:04x}  ' + d[off:off+16].hex(' '))
    # find bIsSpecial / mode byte patterns: search ASCII enum string
    for needle in (b'OffsetFromAlcoholMax', b'EBCS_RankRequiredAlcoholMode'):
        j = d.find(needle)
        if j >= 0:
            print(' string', needle.decode(), 'at', hex(j))
            for off in range(max(0, j - 16), min(len(d), j + 48), 16):
                print(f'  {off:04x}  ' + d[off:off+16].hex(' '))
            break
