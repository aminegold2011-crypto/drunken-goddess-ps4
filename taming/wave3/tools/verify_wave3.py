#!/usr/bin/env python3
"""Independent wave-3 candidate verifier (tam24 helper agent-47).

Checks (always):
  * 73 override files under taming/wave3/overrides/Assets/Scripts/Assembly-CSharp match
    evidence/manifest.json sha256/bytes and are byte-identical to the wave-3 override
    files inside taming/wave3/candidate/taming-overrides/Assets/Scripts/Assembly-CSharp;
  * candidate overlay manifest: 539 asset entries, sha256/bytes match files on disk;
  * zero active markers / zero hard markers in the 73 override files;
  * evidence/verification.json: 73/73 targets clean (0e/0mk/0hard), delta conservation
    true, 0 regressions, baseline 12,849e -> after 6,349e.

With --work (full Roslyn compile):
  * copies --baseline-dir (default C:\\taming\\baseline_wave3) to <work>/after_src and
    overlays the 73 files from taming/wave3/overrides/...;
  * runs <compile-tool> (default C:\\taming\\tools\\compile_real.py) with the tam13
    calibrated refs (C:\\taming\\unityrefs\\refs2 + System.Runtime.CompilerServices.Unsafe.dll);
  * normalizes per-file keys (compile_real.py mixes after_src\\ and relative keys, which
    inflated tam13's zero-error+0-marker count 275 vs true 271), scans tree markers/hard
    markers, recomputes per-file deltas/conservation/regressions, and compares against
    evidence/verification.json + evidence/compile_after.json.

Exit 0 = PASS, 1 = FAIL. No Unity/device build is attempted here (host Roslyn only).
"""
import argparse, hashlib, json, re, shutil, subprocess, sys
from pathlib import Path

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
DEFAULT_BASELINE = r"C:\taming\baseline_wave3"
DEFAULT_COMPILE = r"C:\taming\tools\compile_real.py"
DEFAULT_REFS = r"C:\taming\unityrefs\refs2"
DEFAULT_UNSAFE = r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll"
EXPECT_BEFORE = {'errors': 12849, 'files_with_errors': 111, 'files_zero_error': 277,
                 'files_zero_error_zero_markers': 271, 'markers_total': 23496, 'hard_markers_total': 0}
EXPECT_AFTER = {'errors': 6349, 'files_with_errors': 38, 'files_zero_error': 350,
                'files_zero_error_zero_markers': 344, 'markers_total': 12092, 'hard_markers_total': 0}


def die(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def norm_key(k):
    kk = k.replace('\\', '/')
    m = re.search(r'(?:after_src|before_src)/(.*)$', kk)
    return m.group(1) if m else kk


def scan_tree(src):
    pm, ph = {}, {}
    for p in sorted(Path(src).rglob('*.cs')):
        t = p.read_text(encoding='utf-8', errors='replace')
        rel = p.relative_to(src).as_posix()
        pm[rel] = sum(t.count(m) for m in MARKERS)
        ph[rel] = sum(t.count(m) for m in HARD)
    return pm, ph


def metrics(j, pm, ph):
    pe = j['per_file_errors']
    z = [k for k in pm if pe.get(k, 0) == 0]
    return {
        'errors': j['errors'], 'files_with_errors': j['files_with_errors'],
        'files_zero_error': len(z),
        'files_zero_error_zero_markers': sum(1 for k in z if pm[k] == 0),
        'markers_total': sum(pm.values()),
        'hard_markers_total': sum(ph.values()),
        'files_hard_markers': sum(1 for v in ph.values() if v > 0),
    }


def check_evidence(repo):
    w3 = repo / 'taming' / 'wave3'
    ev = w3 / 'evidence'
    ov = w3 / 'candidate' / 'taming-overrides'
    mirror = w3 / 'overrides' / 'Assets' / 'Scripts' / 'Assembly-CSharp'
    for f in ['manifest.json', 'verification.json', 'compile_before.json', 'compile_after.json',
              'pushlist.json', 'blockers.json', 'quarantine.json']:
        if not (ev / f).exists():
            die("missing evidence/" + f)
    man = json.loads((ev / 'manifest.json').read_text(encoding='utf-8'))
    ver = json.loads((ev / 'verification.json').read_text(encoding='utf-8'))
    targets = man['targets']
    if len(targets) != 73:
        die(f"manifest targets {len(targets)} != 73")
    if not man['candidate']['all_clean']:
        die("manifest all_clean is false")
    if ver['applied_overrides'] != 73 or ver['targets_clean_count'] != 73:
        die("verification applied/clean counts != 73")
    cons = ver['conservation']
    for k in ('error_delta_conserved', 'marker_delta_conserved', 'hard_marker_delta_conserved',
              'zero_regressions', 'zero_marker_regressions', 'zero_hard_marker_regressions'):
        if not cons.get(k):
            die("conservation flag false: " + k)
    if not cons.get('all_deltas_conserved_with_0_regressions'):
        die("all_deltas_conserved_with_0_regressions false")
    for name, exp in (('before', EXPECT_BEFORE), ('after', EXPECT_AFTER)):
        got = {k: ver[name][k] for k in exp}
        if got != exp:
            die(f"verification.{name} mismatch: {got} != {exp}")
    # per-file manifest vs mirror vs candidate overlay
    marker_total = hard_total = 0
    for t in targets:
        rel = t['path']
        mp = mirror / rel
        op = ov / 'Assets' / 'Scripts' / 'Assembly-CSharp' / rel
        for p in (mp, op):
            if not p.exists():
                die("missing file " + str(p))
            raw = p.read_bytes()
            if sha256_bytes(raw) != t['sha256'] or len(raw) != t['bytes']:
                die("sha/bytes mismatch vs manifest: " + str(p))
        if mp.read_bytes() != op.read_bytes():
            die("mirror != candidate overlay: " + rel)
        txt = mp.read_text(encoding='utf-8', errors='replace')
        m = sum(txt.count(x) for x in MARKERS)
        h = sum(txt.count(x) for x in HARD)
        marker_total += m
        hard_total += h
        if m or h or t['after_errors'] or t['after_markers'] or t['after_hard']:
            die(f"target not clean: {rel} markers={m} hard={h} after={t['after_errors']}/{t['after_markers']}/{t['after_hard']}")
        if not (t['before_errors'] + t['delta_errors'] == t['after_errors'] == 0):
            die("delta error conservation mismatch: " + rel)
        if not (t['before_markers'] + t['delta_markers'] == t['after_markers'] == 0):
            die("delta marker conservation mismatch: " + rel)
    if marker_total or hard_total:
        die(f"override markers={marker_total} hard={hard_total}")
    # overlay manifest check
    oman = json.loads((ov / 'manifest.json').read_text(encoding='utf-8'))
    entries = oman['files']
    if len(entries) != 539:
        die(f"overlay manifest entries {len(entries)} != 539")
    if entries and abs(sum(e['bytes'] for e in entries) - oman['summary']['bytes']) != 0:
        die("overlay summary bytes mismatch")
    for e in entries:
        fp = ov / e['path']
        if not fp.exists():
            die("overlay file missing on disk: " + e['path'])
        raw = fp.read_bytes()
        if len(raw) != e['bytes'] or sha256_bytes(raw) != e['sha256']:
            die("overlay file hash/bytes mismatch: " + e['path'])
    disk = sorted(p.relative_to(ov).as_posix() for p in ov.rglob('*')
                  if p.is_file() and p.relative_to(ov).as_posix() not in ('manifest.json', 'README.md'))
    if disk != sorted(e['path'] for e in entries + [{'path': 'deletions.json'}]) and \
       disk != sorted(set(e['path'] for e in entries) | {'deletions.json'}):
        die("overlay disk files != manifest entries (+deletions.json)")
    if oman.get('overlay_revision') != 5:
        die("overlay_revision != 5")
    pl = json.loads((ev / 'pushlist.json').read_text(encoding='utf-8'))
    if pl['summary']['changed_total'] != 99 or pl['summary']['added'] != 92 or pl['summary']['modified'] != 7:
        die("pushlist expected added=92 modified=7 changed_total=99")
    print("EVIDENCE CHECK PASS: 73/73 clean targets, 539 overlay entries, 0 markers/0 hard, +92/-7 changed vs tam12 base (99), conservation true")
    return targets


def run_compile(args, repo, targets):
    w3 = repo / 'taming' / 'wave3'
    ev = w3 / 'evidence'
    work = Path(args.work)
    if not args.keep and work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    out = Path(args.out) if args.out else work / 'out'
    out.mkdir(parents=True, exist_ok=True)
    base = Path(args.baseline_dir)
    if not base.is_dir():
        die("baseline dir missing: " + str(base))
    src = work / 'after_src'
    if src.exists():
        shutil.rmtree(src)
    shutil.copytree(base, src)
    mirror = w3 / 'overrides' / 'Assets' / 'Scripts' / 'Assembly-CSharp'
    applied = []
    for t in targets:
        rel = t['path']
        dst = src / rel
        if not dst.exists():
            die("override path not in baseline: " + rel)
        shutil.copyfile(mirror / rel, dst)
        applied.append(rel)
    if len(applied) != 73:
        die("applied != 73")
    log = out / 'compile_after.log'
    js = out / 'compile_after.json'
    cmd = [sys.executable, args.compile_tool, '--src', str(src), '--log', str(log), '--json', str(js),
           '--refs', args.refs, '--real-unsafe', args.unsafe]
    print("RUN:", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(work))
    if not js.exists():
        die("compile tool produced no json: " + (r.stdout + r.stderr)[-2000:])
    a = json.loads(js.read_text(encoding='utf-8'))
    a['per_file_errors'] = {norm_key(k): v for k, v in a['per_file_errors'].items()}
    pm, ph = scan_tree(src)
    am = metrics(a, pm, ph)
    cb = json.loads((ev / 'compile_before.json').read_text(encoding='utf-8'))
    b = {'per_file_errors': {norm_key(k): v for k, v in cb['per_file_errors'].items()},
         'errors': cb['errors'], 'files_with_errors': cb['files_with_errors']}
    bpm, bph = cb['per_file_markers'], cb['per_file_hard_markers']
    bm = metrics(b, bpm, bph)
    print("BASELINE:", bm)
    print("RECOMPILED:", am)
    got = {k: am[k] for k in EXPECT_AFTER}
    if got != EXPECT_AFTER:
        die(f"recompiled metrics mismatch: {got} != {EXPECT_AFTER}")
    if {k: bm[k] for k in EXPECT_BEFORE} != EXPECT_BEFORE:
        die("baseline markers/errors do not match recorded baseline (baseline tree changed?)")
    pe_b, pe_a = b['per_file_errors'], a['per_file_errors']
    tset = set(applied)
    targets_ok = 0
    for rel in applied:
        if pe_a.get(rel, 0) == 0 and pm.get(rel, 0) == 0 and ph.get(rel, 0) == 0:
            targets_ok += 1
    if targets_ok != 73:
        die(f"recompiled targets clean {targets_ok} != 73")
    reg = []
    nt_e = 0
    nt_m = 0
    allk = sorted(set(pe_b) | set(pe_a) | set(pm) | set(bpm))
    for rel in allk:
        if rel in tset:
            continue
        if pe_a.get(rel, 0) > pe_b.get(rel, 0):
            reg.append(('error', rel, pe_b.get(rel, 0), pe_a.get(rel, 0)))
        nt_e += pe_a.get(rel, 0) - pe_b.get(rel, 0)
        if pm.get(rel, 0) > bpm.get(rel, 0):
            reg.append(('marker', rel, bpm.get(rel, 0), pm.get(rel, 0)))
        nt_m += pm.get(rel, 0) - bpm.get(rel, 0)
    if reg:
        die("regressions: " + repr(reg))
    tde = sum(pe_a.get(k, 0) - pe_b.get(k, 0) for k in applied)
    tdm = sum(pm.get(k, 0) - bpm.get(k, 0) for k in applied)
    if (am['errors'] - bm['errors']) != tde + nt_e or (am['markers_total'] - bm['markers_total']) != tdm + nt_m:
        die("delta conservation failed on recompile")
    res = {'baseline': bm, 'recompiled': am, 'targets_clean': targets_ok,
           'delta_errors': am['errors'] - bm['errors'], 'delta_markers': am['markers_total'] - bm['markers_total'],
           'non_target_error_delta': nt_e, 'non_target_marker_delta': nt_m, 'regressions': reg,
           'conservation_ok': True}
    (out / 'verify_wave3_result.json').write_text(json.dumps(res, indent=2) + '\n', encoding='utf-8')
    print("RECOMPILE CHECK PASS:", json.dumps({k: res[k] for k in ('targets_clean', 'delta_errors', 'delta_markers', 'non_target_error_delta', 'non_target_marker_delta', 'conservation_ok')}))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    here = Path(__file__).resolve()
    ap.add_argument('--repo', default=str(here.parents[3]))
    ap.add_argument('--check-only', action='store_true', help='hash/evidence checks only (no Roslyn compile)')
    ap.add_argument('--work', default='', help='work dir for tree + compile logs')
    ap.add_argument('--out', default='', help='output dir for compile json/log (default <work>/out)')
    ap.add_argument('--baseline-dir', default=DEFAULT_BASELINE)
    ap.add_argument('--compile-tool', default=DEFAULT_COMPILE)
    ap.add_argument('--refs', default=DEFAULT_REFS)
    ap.add_argument('--unsafe', default=DEFAULT_UNSAFE)
    ap.add_argument('--keep', action='store_true')
    a = ap.parse_args()
    repo = Path(a.repo)
    targets = check_evidence(repo)
    if a.check_only:
        return 0
    if not a.work:
        die("--work <dir> is required for full compile verification (or use --check-only)")
    run_compile(a, repo, targets)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
