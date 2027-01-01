"""Boot-slice crash-chain matrix on hardlink clones of the extracted /app0 payload (agent-23, p93 helper).

Runs the host boot-slice CLI (dg_boot_slice_cli.exe) against the full payload
and against clones missing the three crash-fix boot files
(analysis/gameplay/blueprint_probe.json, analysis/gameplay/extracted/event_scripts/title.json,
analysis/video/video_inventory.json), singly and together, proving each file is
required to reach the title screen with the golden trace.

Usage:
    python crash_chain_boot_slice_agent23.py --work-dir C:/dgps4-a23/work \
        --cli C:/dgps4-a23/work/bootslice_build/bin/dg_boot_slice_cli.exe
"""
import os, sys, json, shutil, subprocess, hashlib

W = r'C:\dgps4-a23\work'
CLI = os.path.join(W, 'bootslice_build', 'bin', 'dg_boot_slice_cli.exe')
CTRL = os.path.join(W, 'crash_ctrl')
OUT = os.path.join(W, 'crash_out')
BASE = os.path.join(CTRL, 'full')

BOOT_FILES = [
    'analysis/gameplay/blueprint_probe.json',
    'analysis/gameplay/extracted/event_scripts/title.json',
    'analysis/video/video_inventory.json',
]


def linktree(src, dst):
    n = 0
    for dp, dn, fn in os.walk(src):
        rel = os.path.relpath(dp, src)
        od = os.path.join(dst, rel) if rel != '.' else dst
        os.makedirs(od, exist_ok=True)
        for f in fn:
            os.link(os.path.join(dp, f), os.path.join(od, f))
            n += 1
    return n


def run_case(name, root):
    od = os.path.join(OUT, name)
    if os.path.exists(od):
        shutil.rmtree(od)
    p = subprocess.run([CLI, '--repo-root', root, '--output-dir', od, '--fresh'],
                       capture_output=True, text=True)
    sp = os.path.join(od, 'summary.json')
    s = {}
    if os.path.exists(sp):
        s = json.load(open(sp, encoding='utf-8'))
    tr = os.path.join(od, 'trace.txt')
    th = hashlib.sha256(open(tr, 'rb').read()).hexdigest() if os.path.exists(tr) else None
    res = {
        'case': name, 'exit': p.returncode,
        'ok': s.get('ok'), 'reached_title': s.get('reached_title'),
        'final_phase': s.get('final_phase'), 'ticks': s.get('ticks'),
        'error_code': s.get('error_code'), 'error': s.get('error'),
        'error_detail': s.get('error_detail'),
        'trace_hash': (s.get('trace') or {}).get('hash'),
        'trace_lines': (s.get('trace') or {}).get('lines'),
        'assets_loaded': sum(1 for a in s.get('assets', []) if a.get('loaded')),
        'assets_total': len(s.get('assets', [])),
        'entered_states': s.get('entered_states'),
        'trace_file_sha256': th,
        'stdout_tail': p.stdout.strip().splitlines()[-8:],
    }
    return res


def main():
    global W, CLI, CTRL, OUT, BASE
    import argparse
    ap = argparse.ArgumentParser(description='Boot-slice crash-chain proof on hardlink clones of the extracted uroot (agent-23).')
    ap.add_argument('--work-dir', default=W)
    ap.add_argument('--cli', default=CLI)
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    W = args.work_dir
    CLI = args.cli
    CTRL = os.path.join(W, 'crash_ctrl')
    OUT = args.out or os.path.join(W, 'crash_out')
    BASE = os.path.join(CTRL, 'full')
    os.makedirs(CTRL, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    if not os.path.isdir(BASE):
        linktree(os.path.join(W, 'final_build', 'work', 'package-work', 'extract', 'uroot'), BASE)
    results = []
    # A: full extracted uroot (hardlink mirror)
    results.append(('full_uroot', BASE))
    # B: minus the 3 boot pins (interim shape for boot data)
    a = os.path.join(CTRL, 'minus3')
    if os.path.exists(a): shutil.rmtree(a)
    linktree(BASE, a)
    for f in BOOT_FILES:
        os.unlink(os.path.join(a, f))
    results.append(('minus_3_boot_files', a))
    # C: + blueprint_probe only
    b = os.path.join(CTRL, 'plus_blueprint')
    if os.path.exists(b): shutil.rmtree(b)
    linktree(a, b)
    os.link(os.path.join(BASE, BOOT_FILES[0]), os.path.join(b, BOOT_FILES[0]))
    results.append(('plus_blueprint_probe', b))
    # D: + blueprint_probe + title.json
    c = os.path.join(CTRL, 'plus_blueprint_title')
    if os.path.exists(c): shutil.rmtree(c)
    linktree(b, c)
    os.link(os.path.join(BASE, BOOT_FILES[1]), os.path.join(c, BOOT_FILES[1]))
    results.append(('plus_title_json', c))
    # E: + video_inventory (all 3 restored)
    d = os.path.join(CTRL, 'plus_all3')
    if os.path.exists(d): shutil.rmtree(d)
    linktree(c, d)
    os.link(os.path.join(BASE, BOOT_FILES[2]), os.path.join(d, BOOT_FILES[2]))
    results.append(('restored_all_3_boot_files', d))
    out = [run_case(n, r) for n, r in results]
    os.makedirs(OUT, exist_ok=True)
    json.dump({'cases': out}, open(os.path.join(OUT, 'crash_chain_results.json'), 'w', encoding='utf-8'), indent=2)
    for r in out:
        print(r['case'], 'exit', r['exit'], 'ok', r['ok'], 'phase', r['final_phase'], 'ticks', r['ticks'],
              'err', r['error_code'], repr(r['error'])[:110], 'trace', r['trace_hash'],
              'assets', f"{r['assets_loaded']}/{r['assets_total']}")


if __name__ == '__main__':
    main()
