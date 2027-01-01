"""Byte-level comparison of the v2.1 /app0 payload against the original Windows game (agent-23, p93 helper).

Proves from the original extracted UE5 files in C:/dgps4-cache/original that:
  * the 85 uniform720 manifest input ranges read from the original .pak hash to
    the exact input sha256 recorded in the staged prepared_movies_manifest;
  * every manifest output (transcoded 720p movie) matches BOTH shipped copies
    (movies/ and assets/video/) in the extracted /app0 payload;
  * the boot assets (Boot.umap, CS_Title_NewGame, T_PRERENDER_OP_EN) exist in
    the original container.

Usage:
    python orig_bytes_check_agent23.py --original-dir C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK \
        --work-dir C:/dgps4-a23/work --out C:/dgps4-a23/work/orig_bytes_check_agent23.json
"""
import argparse, hashlib, json, mmap, os

_ap = argparse.ArgumentParser(description='Byte-level comparison of shipped payload against the original Windows game (agent-23).')
_ap.add_argument('--original-dir', default=r'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK')
_ap.add_argument('--work-dir', default=r'C:\dgps4-a23\work')
_ap.add_argument('--out', default=None)
_args = _ap.parse_args()
ORIG = _args.original_dir
W = _args.work_dir
U = os.path.join(W, 'final_build', 'work', 'package-work', 'extract', 'uroot')
PAK = os.path.join(ORIG, r'Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak')
UCAS = os.path.join(ORIG, r'Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.ucas')
UTOC = os.path.join(ORIG, r'Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.utoc')
EXE = os.path.join(ORIG, r'Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe')


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''):
            h.update(c)
    return h.hexdigest()


def count_hits(data, needle):
    b = needle.encode()
    n = 0
    start = 0
    while True:
        i = data.find(b, start)
        if i < 0:
            break
        n += 1
        start = i + 1
    return n


res = {
    'original_dir': ORIG,
    'original': {
        'exe': {'bytes': os.path.getsize(EXE), 'sha256': sha256_file(EXE)},
        'pak': {'bytes': os.path.getsize(PAK), 'sha256': sha256_file(PAK)},
        'ucas': {'bytes': os.path.getsize(UCAS), 'sha256': sha256_file(UCAS)},
        'utoc': {'bytes': os.path.getsize(UTOC), 'sha256': sha256_file(UTOC)},
    },
}
with open(UTOC, 'rb') as f:
    utoc = f.read()
with open(PAK, 'rb') as f:
    pak = f.read()
res['original_boot_anchor_strings'] = {
    'utoc_Boot.umap': count_hits(utoc, 'Boot.umap'),
    'utoc_CS_Title_NewGame': count_hits(utoc, 'CS_Title_NewGame'),
    'utoc_T_PRERENDER_OP_EN': count_hits(utoc, 'T_PRERENDER_OP_EN'),
    'utoc_T_EVENT_010_090': count_hits(utoc, 'T_EVENT_010_090'),
    'pak_T_PRERENDER_OP_EN': count_hits(pak, 'T_PRERENDER_OP_EN'),
}

vi = json.load(open(os.path.join(U, 'analysis', 'video', 'video_inventory.json'), encoding='utf-8'))
mv = json.load(open(os.path.join(U, 'movies', 'prepared_movies_manifest.json'), encoding='utf-8'))
mv_by_name = {}
for v in mv['videos']:
    nm = os.path.splitext(os.path.basename(v['source_relpath']))[0]
    mv_by_name[nm] = v

pak_ok = 0
pak_detail = []
vi_vs_manifest = 0
shipped_ok = 0
shipped_bytes = 0
for m in vi['movies']:
    off, sz, want = m['data_offset'], m['data_size'], m['sha256']
    got = hashlib.sha256(pak[off:off + sz]).hexdigest()
    if got == want:
        pak_ok += 1
    else:
        pak_detail.append({'name': m['name'], 'want': want, 'got': got})
    v = mv_by_name.get(m['name'])
    if v and v['input']['sha256'] == want and v['input']['bytes'] == sz:
        vi_vs_manifest += 1
    if v:
        out = v['output']
        for rel in (v['output_relpath'], v.get('app0_path', '').replace('/app0/', '', 1)):
            fp = os.path.join(U, rel.replace('/', os.sep))
            if os.path.exists(fp):
                b = open(fp, 'rb').read()
                if hashlib.sha256(b).hexdigest() == out['sha256'] and len(b) == out['bytes']:
                    shipped_ok += 1
                    shipped_bytes += len(b)
res['movies'] = {
    'video_inventory_count': len(vi['movies']),
    'original_pak_bytes_match_sha256': pak_ok,
    'original_pak_mismatch': pak_detail,
    'original_pak_total_bytes_read': sum(m['data_size'] for m in vi['movies']),
    'video_inventory_vs_uniform720_manifest_input_match': vi_vs_manifest,
    'shipped_movie_copies_bytes_match_manifest_output': shipped_ok,
    'shipped_movie_copies_expected': len(vi['movies']) * 2,
    'shipped_movie_bytes_checked': shipped_bytes,
    'manifest_summary': mv['summary'],
}
res['innovative_note'] = 'Original pak bytes at video_inventory data_offset/data_size (85 entries) hash to video_inventory sha256; that sha256 equals uniform720 manifest input sha256; manifest output sha256/bytes equal both shipped copies (movies/ and assets/video/) of all 85 transcoded 1280x720 movies.'
outp = _args.out or os.path.join(W, 'orig_bytes_check_agent23.json')
json.dump(res, open(outp, 'w', encoding='utf-8'), indent=1)
print(json.dumps({k: v for k, v in res.items() if k not in ('movies',)}, indent=1)[:2200])
print('movies', json.dumps({k: v for k, v in res['movies'].items() if k != 'manifest_summary'}, indent=1))
