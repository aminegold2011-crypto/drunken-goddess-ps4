from pathlib import Path
import struct, json

js = json.load(open(r'C:\dgps4-a57\work\cand_par03e\analysis\gameplay\extracted\data\skill_items.json', encoding='utf-8'))['assets']
by = {a['name']: a['properties'] for a in js}
for p in sorted(Path(r'C:\dgps4-a57\work\par03_e\raw_uassets').glob('DA_SkillItemV2_*.uasset')):
    d = p.read_bytes(); name = p.stem; prop = by[name]
    arr = prop.get('RankRequiredAlcohol')
    if not arr:
        continue
    pat = struct.pack('<%di' % len(arr), *arr)
    i = d.find(pat)
    cnt_off = i - 4
    end = i + len(pat)
    post = d[end:end + 24]
    pre = d[max(0, cnt_off - 32):cnt_off]
    print(name, 'arr@%#x cnt@%#x' % (i, cnt_off), 'pre32=' + pre.hex(' '), 'post24=' + post.hex(' '),
          'post_u32=', [struct.unpack_from('<i', d, end + 4 * k)[0] for k in range(5) if end + 4 * k + 4 <= len(d)])
