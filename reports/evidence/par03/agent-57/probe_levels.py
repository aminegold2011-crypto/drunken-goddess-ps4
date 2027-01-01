from pathlib import Path
import struct, json

js = json.load(open(r'C:\dgps4-a57\work\cand_par03e\analysis\gameplay\extracted\data\game_levels.json', encoding='utf-8'))['assets']
by = {a['name']: a['properties'] for a in js}
for p in sorted(Path(r'C:\dgps4-a57\work\par03_e\raw_uassets').glob('DA_GameLevel_*.uasset')):
    d = p.read_bytes(); name = p.stem; prop = by[name]
    print(f"===== {name} len={len(d)} keys={list(prop.keys())} LevelIndex={prop.get('LevelIndex')} RerollCostBase={prop.get('RerollCostBase')}")
    print('  Rounds=', json.dumps(prop['Rounds']))
    # build pattern of the 3 rounds structs
    vals = []
    for r in prop['Rounds']:
        vals += [r['InternalLevel'], r['FamTableLevel'], r['FamAlcoholMax'], r['RerollCostBaseOverride']]
    pat = struct.pack('<%di' % len(vals), *vals)
    i = d.find(pat)
    print('  rounds ints', vals, 'found at', hex(i) if i >= 0 else i)
    if i >= 0:
        lo = max(0, i - 32); hi = min(len(d), i + len(pat) + 48)
        for off in range(lo, hi, 16):
            print(f'  {off:04x}  ' + d[off:off+16].hex(' '))
    # search RerollCostBase as int
    if 'RerollCostBase' in prop:
        pat2 = struct.pack('<i', prop['RerollCostBase'])
        pos = []
        k = 0
        while True:
            k = d.find(pat2, k)
            if k < 0: break
            pos.append(hex(k)); k += 1
        print('  RerollCostBase value positions:', pos[:20])
    if 'LevelIndex' in prop:
        print('  LevelIndex field present, value', prop['LevelIndex'])
    # look for ASCII names
    for needle in (b'VictoryCoinMultiplier', b'LevelIndex', b'RerollCostBase'):
        print('  contains', needle.decode(), ':', d.find(needle) >= 0)
