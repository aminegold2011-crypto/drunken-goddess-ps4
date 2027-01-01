from pathlib import Path
import struct, json

js = json.load(open(r'C:\dgps4-a57\work\cand_par03e\analysis\gameplay\extracted\data\skill_items.json', encoding='utf-8'))['assets']
by = {a['name']: a['properties'] for a in js}
for p in sorted(Path(r'C:\dgps4-a57\work\par03_e\raw_uassets').glob('DA_SkillItem*.uasset')):
    d = p.read_bytes()
    name = p.stem
    prop = by[name]
    hp = d.find(struct.pack('<f', 0.68))
    if hp >= 0:
        rate, req, cnt = struct.unpack_from('<iii', d, hp + 4)
        arr = list(struct.unpack_from('<%di' % cnt, d, hp + 16)) if 0 <= cnt < 10 else []
        print(f"{name:24s} f68@{hp:#x} rate={rate} req={req} cnt={cnt} arr={arr} | json rate={prop.get('RandomDrawRate')} req={prop.get('RequiredAlcohol')} arr={prop.get('RankRequiredAlcohol')} mode={prop.get('RankRequiredAlcoholMode')}")
    else:
        print(f"{name:24s} no 0.68 | json rate={prop.get('RandomDrawRate')} req={prop.get('RequiredAlcohol')} arr={prop.get('RankRequiredAlcohol')} mode={prop.get('RankRequiredAlcoholMode')}")
