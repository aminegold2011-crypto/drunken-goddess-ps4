import hashlib, json, os, re, shutil, subprocess, sys, time

SUCC = r'C:\dgps4-a20\work\succ'
TREE = os.path.join(SUCC, 'tree')
BUNDLE_SRC = os.path.join(SUCC, 'bundle_v2')
BUNDLE_READY = os.path.join(SUCC, 'bundle_ready')
RUNTIME = os.path.join(SUCC, 'runtime_inputs')
SHADERS = os.path.join(SUCC, 'shaders')

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''):
            h.update(c)
    return h.hexdigest()

# 1. Load a30 package-report expected hashes
pr_path = os.path.join(SUCC, 'a30_package_report.json')
if not os.path.exists(pr_path):
    data = subprocess.check_output(['git', '-C', r'C:\dgps4-a20\work\succ\tree', 'show',
                                    'origin/agent-30/help-p95:reports/evidence/p95/agent30/successor_release_metadata/package-report.json'])
    open(pr_path, 'wb').write(data)
pr = json.load(open(pr_path, encoding='utf-8'))
expected = {}
for a in pr['staging']['assets']:
    expected[a['path']] = a['sha256']
for e in pr['staging']['extras']:
    expected[e['path']] = e['sha256']
print('expected entries', len(expected), 'assets', len(pr['staging']['assets']), 'extras', len(pr['staging']['extras']))

# 2. Extract 47 font atlas pages from textures.dgpack
sys.path.insert(0, os.path.join(TREE, 'tools', 'assets'))
import dgpack
atlas_dir = os.path.join(RUNTIME, 'analysis', 'fonts', 'atlas')
os.makedirs(atlas_dir, exist_ok=True)
m = json.load(open(os.path.join(TREE, 'analysis', 'fonts', 'font_atlas_manifest.json')))
paths = ['textures/ui/font_atlas/font_atlas_%03d' % i for i in range(len(m['pages']))]
pack_path = os.path.join(BUNDLE_SRC, 'ui.dgpack')
t0 = time.time()
data = open(pack_path, 'rb').read()
parsed = dgpack.verify_pack(data)
entries = {e['path']: e for e in parsed['entries']}
print('textures.dgpack entries', len(entries), 'verify %.1fs' % (time.time() - t0))
bad = 0
for i, pth in enumerate(paths):
    ent = entries[pth]
    stored = data[ent['offset']:ent['offset'] + ent['stored_size']]
    payload = dgpack._decode_payload(stored, ent)
    dst = os.path.join(atlas_dir, 'font_atlas_%03d.r8' % i)
    open(dst, 'wb').write(payload)
    exp = expected['analysis/fonts/atlas/font_atlas_%03d.r8' % i]
    got = hashlib.sha256(payload).hexdigest()
    if got != exp:
        bad += 1
        print('ATLAS HASH MISMATCH', i, exp, got)
del data
print('atlas extracted', len(paths), 'bad', bad)

# 3. Bundle ready layout with video/ subdir
if not os.path.isdir(BUNDLE_READY):
    os.makedirs(os.path.join(BUNDLE_READY, 'video'), exist_ok=True)
    for name in os.listdir(BUNDLE_SRC):
        src = os.path.join(BUNDLE_SRC, name)
        if not os.path.isfile(src):
            continue
        if re.match(r'^movie_\d\d\.mp4$', name):
            dst = os.path.join(BUNDLE_READY, 'video', name)
        else:
            dst = os.path.join(BUNDLE_READY, name)
        if not os.path.exists(dst):
            try:
                os.link(src, dst)
            except OSError:
                shutil.copyfile(src, dst)
print('bundle manifest sha', sha(os.path.join(BUNDLE_READY, 'manifest.json')), 'expect', expected['assets/manifest.json'])
bad = 0
for i in range(85):
    exp = expected['assets/video/movie_%02d.mp4' % i]
    got = sha(os.path.join(BUNDLE_READY, 'video', 'movie_%02d.mp4' % i))
    if got != exp:
        bad += 1
        print('MOVIE HASH MISMATCH', i, exp, got)
print('bundle movies bad', bad)
for name in os.listdir(BUNDLE_SRC):
    if name.endswith('.dgpack'):
        exp = expected['assets/packs/' + name]
        got = sha(os.path.join(BUNDLE_READY, name))
        if got != exp:
            print('PACK HASH MISMATCH', name, exp, got)
print('packs checked')

# 4. Shaders
os.makedirs(SHADERS, exist_ok=True)
bad = 0
for name in sorted(os.listdir(os.path.join(SUCC, '..', 'p93', 'build', 'sb'))):
    src = os.path.join(SUCC, '..', 'p93', 'build', 'sb', name)
    dst = os.path.join(SHADERS, name)
    shutil.copyfile(src, dst)
    exp = expected['assets/shaders/' + name]
    got = sha(dst)
    if got != exp:
        bad += 1
        print('SHADER HASH MISMATCH', name, exp, got)
    else:
        print('shader ok', name, got)
print('shaders bad', bad)

# 5. Build TSV from reproduce.sh order, verify every host hash
txt = subprocess.check_output(['git', '-C', TREE, 'show',
                               'origin/agent-30/help-p95:reports/evidence/p95/agent30/successor_release_metadata/reproduce.sh']).decode('utf-8', 'replace')
pairs = re.findall(r"# extra_file_at_build='([^']+)' -> '([^']+)'", txt)
print('reproduce pairs', len(pairs))
assert len(pairs) == 313
rows = []
bad = 0
missing = []
for src_a30, dest in pairs:
    if dest.startswith('analysis/fonts/atlas/'):
        host = os.path.join(RUNTIME, dest.replace('/', os.sep))
    elif dest.startswith('movies/'):
        if dest == 'movies/prepared_movies_manifest.json':
            host = os.path.join(TREE, 'analysis', 'video', 'prepared_movies_manifest.json')
        else:
            host = os.path.join(BUNDLE_READY, 'video', os.path.basename(dest))
    else:
        host = os.path.join(TREE, dest.replace('/', os.sep))
    if not os.path.isfile(host):
        missing.append((dest, host))
        continue
    got = sha(host)
    exp = expected.get(dest)
    if got != exp:
        bad += 1
        if bad <= 15:
            print('EXTRA MISMATCH', dest, 'exp', exp, 'got', got, 'host', host)
    rows.append((host, dest))
print('extras rows', len(rows), 'missing', len(missing), 'hash bad', bad)
if missing[:5]:
    print('missing sample', missing[:5])
tsv = os.path.join(SUCC, 'extras_local.tsv')
with open(tsv, 'w', encoding='utf-8', newline='\n') as f:
    for host, dest in rows:
        f.write(host.replace('\\', '/') + '\t' + dest + '\n')
print('wrote', tsv)
# total bytes
tot = sum(os.path.getsize(h) for h, _ in rows)
print('extras total bytes', tot, 'expect', pr['staging']['extra_asset_total_bytes'])
print('PREP_DONE' if (bad == 0 and not missing and tot == pr['staging']['extra_asset_total_bytes']) else 'PREP_INCOMPLETE')
