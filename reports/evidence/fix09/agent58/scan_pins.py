import json, hashlib, os, sys, re

root = sys.argv[1]
os.chdir(root)

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

stale = []
g = json.load(open('analysis/release_gaps.json', encoding='utf-8'))

def walk(o, path=''):
    if isinstance(o, dict):
        if 'path' in o and 'sha256' in o and isinstance(o['path'], str):
            p = o['path']
            if os.path.exists(p):
                act = sha(p)
                b = os.path.getsize(p)
                if act != o['sha256'] or b != o.get('bytes'):
                    stale.append((p, o.get('bytes'), o['sha256'][:12], b, act[:12], path))
        for k, v in o.items():
            walk(v, path + '/' + k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, path + '[%d]' % i)

walk(g)
print('release_gaps stale entries:', len(stale))
for s in stale:
    print(' STALE', s[0], 'rec', s[1], s[2], 'actual', s[3], s[4], 'at', s[5])

for p in ['analysis/video/prepared_movies_manifest.json', 'analysis/video/video_fragment.json',
          'analysis/video/video_fragment_uniform720.json', 'analysis/bundle/bundle_lock.json',
          'analysis/bundle/budget_report.json', 'analysis/bundle/bundle_report.json']:
    print(p, os.path.getsize(p), sha(p))

# bundle lock fragment pins
lock = json.load(open('analysis/bundle/bundle_lock.json', encoding='utf-8'))
def find_frag(o):
    if isinstance(o, dict):
        if 'fragment' in o and isinstance(o['fragment'], str) and 'sha256' in o:
            yield o
        for v in o.values():
            yield from find_frag(v)
    elif isinstance(o, list):
        for v in o:
            yield from find_frag(v)
print('--- bundle_lock fragment records ---')
for r in find_frag(lock):
    fp = r['fragment']
    act = sha(fp) if os.path.exists(fp) else None
    b = os.path.getsize(fp) if os.path.exists(fp) else None
    # also CRLF-normalized form (what build_game_bundle writes?)
    raw = open(fp, 'rb').read() if os.path.exists(fp) else b''
    crlf = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    print(fp, 'bytes', r.get('bytes'), 'sha', r.get('sha256', '')[:12], '| actual bytes', b, 'sha', (act or '')[:12],
          '| CRLF-form', len(crlf), hashlib.sha256(crlf).hexdigest()[:12])

# bundle reports fragment shas
for rp in ['analysis/bundle/budget_report.json', 'analysis/bundle/bundle_report.json']:
    txt = open(rp, encoding='utf-8').read()
    print('---', rp, 'mentions of fragment shas ---')
    for m in re.finditer(r'"(?:sha256|fragment_sha256)"\s*:\s*"([0-9a-f]{12,64})"', txt):
        pass
    # locate uniform720 mentions
    for m in re.finditer(r'video_fragment_uniform720\.json', txt):
        st = max(0, m.start() - 200); en = min(len(txt), m.end() + 400)
        seg = txt[st:en]
        shas = re.findall(r'[0-9a-f]{64}', seg)
        print(' ctx shas:', [x[:12] for x in shas])
