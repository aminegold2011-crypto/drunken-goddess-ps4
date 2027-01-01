#!/usr/bin/env python3
"""Try one override file on the wave-3 baseline: copy baseline, apply override, compile, print target stats."""
import argparse, json, shutil, subprocess, sys, time
from pathlib import Path

W = Path(r'C:\dgps4-a47\work\tam19_a47')
TOOLS = W / 'tools'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rel', required=True, help='e.g. WRMY/Lobby/ProfileArinLook.cs')
    ap.add_argument('--file', required=True, help='override source file')
    ap.add_argument('--name', default='try')
    ap.add_argument('--keep-tree', action='store_true')
    args = ap.parse_args()
    rel = args.rel.replace('\\', '/')
    base = W / 'baseline_tree'
    work = W / ('scratch_' + args.name)
    if work.exists(): shutil.rmtree(work)
    shutil.copytree(base, work)
    shutil.copyfile(args.file, work / rel)
    log = W / ('compile_' + args.name + '.log')
    js = W / ('compile_' + args.name + '.json')
    t0 = time.time()
    r = subprocess.run([sys.executable, str(TOOLS / 'compile_real.py'), '--src', str(work), '--log', str(log),
                        '--json', str(js), '--refs', r'C:\taming\unityrefs\refs2',
                        '--real-unsafe', r'C:\taming\System.Runtime.CompilerServices.Unsafe.dll'],
                       capture_output=True, text=True)
    print('compile %.1fs rc=%s' % (time.time() - t0, r.returncode))
    print(r.stdout.strip()[:800])
    j = json.loads(js.read_text(encoding='utf-8'))
    def find(d, key):
        for k, v in d.items():
            if k.replace('\\', '/').endswith(key): return v
        return None
    te = find(j['per_file_errors'], rel) or 0
    tm = find(j['per_file_markers'], rel) or 0
    print('TARGET %s errors=%s markers=%s | totals errors=%s files=%s mk=%s zero0=%s' % (
        rel, te, tm, j['errors'], j['files_with_errors'], sum(j['per_file_markers'].values()), j['files_zero_error_zero_markers']))
    # error map for target
    subprocess.run([sys.executable, str(W / 'map.py'), str(work / rel), str(log)])
    if not args.keep_tree:
        shutil.rmtree(work, ignore_errors=True)

if __name__ == '__main__':
    main()
