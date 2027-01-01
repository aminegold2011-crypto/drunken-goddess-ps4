import json, os, shutil, subprocess, sys, hashlib, gzip
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from extract import make_tree, EXT, BASE, W

TREES = W / 'trees'
OUT = W / 'compile'
OUT.mkdir(parents=True, exist_ok=True)
COMPILE = r'C:\taming\tools\compile_real.py'
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")

def hard_scan(tree):
    per = {}
    for p in sorted(Path(tree).rglob('*.cs')):
        txt = p.read_text(encoding='utf-8', errors='replace')
        c = sum(txt.count(m) for m in HARD)
        if c:
            per[p.relative_to(tree).as_posix()] = c
    return per

def scan_tree(tree):
    out = {}
    for p in sorted(Path(tree).rglob('*.cs')):
        txt = p.read_text(encoding='utf-8', errors='replace')
        rel = p.relative_to(tree).as_posix()
        out[rel] = {
            'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
            'bytes': p.stat().st_size,
            'lines': txt.count('\n') + 1,
            'active_markers': sum(txt.count(m) for m in MARKERS),
            'hard_markers': sum(txt.count(m) for m in HARD),
            'hypothesis_lines': sum(1 for l in txt.splitlines() if 'HYPOTHESIS' in l),
        }
    return out

def compile_tree(name, tree):
    log = OUT / f'{name}.log'
    js = OUT / f'{name}.json'
    r = subprocess.run([sys.executable, COMPILE, '--src', str(tree), '--log', str(log), '--json', str(js)],
                       capture_output=True, text=True)
    if not js.exists():
        print(r.stdout, r.stderr)
        raise SystemExit(f'compile failed for {name}')
    data = json.loads(js.read_text(encoding='utf-8'))
    for side in (log,):
        with open(side, 'rb') as fi, gzip.GzipFile(filename=str(OUT / (name + '.log.gz')), mode='wb', compresslevel=9, mtime=0) as fo:
            shutil.copyfileobj(fi, fo)
    return data

def normalize_keys(j, tree, name):
    tree_s = str(tree).replace('\\', '/')
    def norm(k):
        kk = k.replace('\\', '/')
        if kk.startswith(tree_s + '/'):
            return kk[len(tree_s) + 1:]
        marker = f'/trees/{name}/'
        if marker in kk:
            return kk.split(marker, 1)[1]
        return kk
    for field in ('per_file_errors', 'per_file_markers'):
        j[field] = {norm(k): v for k, v in j.get(field, {}).items()}
    return j

def metrics(j, tree):
    hs = hard_scan(tree)
    htotal = sum(hs.values())
    mk = j['per_file_markers']
    er = j['per_file_errors']
    zz = sum(1 for k in mk if mk[k] == 0 and er.get(k, 0) == 0)
    return {
        'rc': j['rc'], 'sources': j['sources'], 'refs': j['refs'],
        'errors': j['errors'], 'files_with_errors': j['files_with_errors'],
        'files_zero_error': j['files_zero_error'],
        'files_zero_error_zero_markers': zz,
        'files_zero_error_zero_markers_reported': j['files_zero_error_zero_markers'],
        'markers_total': sum(mk.values()),
        'hard_markers_total': htotal,
        'hard_marker_files': hs,
        'per_code_top': dict(list(j['per_code'].items())[:15]),
    }

def verify(name, tree, target_rels, before_m, before_j):
    j = compile_tree(name, tree)
    j = normalize_keys(j, tree, name)
    (OUT / f'{name}.json').write_text(json.dumps(j, indent=1), encoding='utf-8')
    m = metrics(j, tree)
    er_b, er_a = before_j['per_file_errors'], j['per_file_errors']
    mk_b, mk_a = before_j['per_file_markers'], j['per_file_markers']
    hd_b, hd_a = before_m['hard_marker_files'], m['hard_marker_files']
    targets = {}
    for rel in sorted(set(target_rels)):
        targets[rel] = {
            'before_errors': er_b.get(rel, 0), 'after_errors': er_a.get(rel, 0),
            'before_markers': mk_b.get(rel, 0), 'after_markers': mk_a.get(rel, 0),
            'before_hard': hd_b.get(rel, 0), 'after_hard': hd_a.get(rel, 0),
            'clean_0e_0mk_0hard': er_a.get(rel, 0) == 0 and mk_a.get(rel, 0) == 0 and hd_a.get(rel, 0) == 0,
        }
        targets[rel]['delta_errors'] = targets[rel]['after_errors'] - targets[rel]['before_errors']
        targets[rel]['delta_markers'] = targets[rel]['after_markers'] - targets[rel]['before_markers']
    allk = sorted(set(er_b) | set(er_a) | set(mk_b) | set(mk_a) | set(hd_b) | set(hd_a))
    non_target_err = []
    non_target_mk = []
    reg_err = []
    reg_mk = []
    reg_hard = []
    for k in allk:
        if k in target_rels:
            continue
        if er_a.get(k, 0) > er_b.get(k, 0):
            reg_err.append({'path': k, 'before': er_b.get(k, 0), 'after': er_a.get(k, 0)})
        elif er_a.get(k, 0) < er_b.get(k, 0):
            non_target_err.append({'path': k, 'before': er_b.get(k, 0), 'after': er_a.get(k, 0)})
        if mk_a.get(k, 0) > mk_b.get(k, 0):
            reg_mk.append({'path': k, 'before': mk_b.get(k, 0), 'after': mk_a.get(k, 0)})
        elif mk_a.get(k, 0) < mk_b.get(k, 0):
            non_target_mk.append({'path': k, 'before': mk_b.get(k, 0), 'after': mk_a.get(k, 0)})
        if hd_a.get(k, 0) > hd_b.get(k, 0):
            reg_hard.append({'path': k, 'before': hd_b.get(k, 0), 'after': hd_a.get(k, 0)})
    tgt_de = sum(t['delta_errors'] for t in targets.values())
    tgt_dm = sum(t['delta_markers'] - t['before_markers'] + t['before_markers'] - t['before_markers'] for t in targets.values())
    tgt_dm = sum(t['delta_markers'] for t in targets.values())
    non_de = sum(x['after'] - x['before'] for x in non_target_err)
    non_dm = sum(x['after'] - x['before'] for x in non_target_mk)
    total_de = m['errors'] - before_m['errors']
    total_dm = m['markers_total'] - before_m['markers_total']
    res = {
        'name': name,
        'tree': str(tree),
        'targets_count': len(target_rels),
        'targets_clean': sum(1 for t in targets.values() if t['clean_0e_0mk_0hard']),
        'targets_not_clean': {k: v for k, v in targets.items() if not v['clean_0e_0mk_0hard']},
        'targets': targets,
        'before': before_m,
        'after': m,
        'deltas': {
            'total_errors': total_de, 'target_errors': tgt_de, 'non_target_errors': non_de,
            'errors_conserved': total_de == tgt_de + non_de,
            'total_markers': total_dm, 'target_markers': tgt_dm, 'non_target_markers': non_dm,
            'markers_conserved': total_dm == tgt_dm + non_dm,
            'total_hard_markers': m['hard_markers_total'] - before_m['hard_markers_total'],
        },
        'non_target_error_changes': non_target_err,
        'non_target_marker_changes': non_target_mk,
        'regressions_errors': reg_err,
        'regressions_markers': reg_mk,
        'regressions_hard': reg_hard,
        'zero_regressions': not (reg_err or reg_mk or reg_hard),
        'ok': (not (reg_err or reg_mk or reg_hard) and all(t['clean_0e_0mk_0hard'] for t in targets.values())
               and total_de == tgt_de + non_de and total_dm == tgt_dm + non_dm and m['hard_markers_total'] == 0),
    }
    (OUT / f'{name}.verify.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(f"{name:22} err={m['errors']} fwe={m['files_with_errors']} zero={m['files_zero_error']} zz={m['files_zero_error_zero_markers']} mk={m['markers_total']} hard={m['hard_markers_total']} | targets {res['targets_clean']}/{res['targets_count']} clean | dE={total_de} (t {tgt_de} + nt {non_de} cons={res['deltas']['errors_conserved']}) dMk={total_dm} (t {tgt_dm} + nt {non_dm}) reg={len(reg_err)}/{len(reg_mk)}/{len(reg_hard)} OK={res['ok']}")
    return res

def main():
    # baseline
    base_j = json.loads((W / 'baseline_compile.json').read_text(encoding='utf-8'))
    base_m = metrics(base_j, BASE)
    print('baseline', {k: base_m[k] for k in ('errors','files_with_errors','files_zero_error','files_zero_error_zero_markers','markers_total','hard_markers_total')})
    (OUT / 'baseline.verify.json').write_text(json.dumps(base_m, indent=1), encoding='utf-8')

    owners = ['tam15_owner','tam16_owner','tam17_owner','tam20_owner','tam21_owner','tam22_owner','tam23_owner']
    owner_dirs = [EXT / x for x in owners]
    # trees
    trees = {
        'tam23_owner': ([EXT/'tam23_owner'], None),
        'tam23_r3': ([EXT/'tam23_owner', EXT/'a46_r3'], None),
        'tam23_r3_a54lr': ([EXT/'tam23_owner', EXT/'a46_r3'], ['LockerMiniGame/LockerLobbyReturn.cs']),  # special handling below
        'tam17_owner': ([EXT/'tam17_owner'], None),
        'tam17_fix': ([EXT/'tam17_owner', EXT/'a50_oss'], None),
        'tam20_owner': ([EXT/'tam20_owner'], None),
        'tam20_owner_rage': ([EXT/'tam20_owner', EXT/'a42_rage'], None),
        'tam22_owner': ([EXT/'tam22_owner'], None),
        'tam22_owner_intro': ([EXT/'tam22_owner', EXT/'a55_intro'], None),
        'merged_owner': (owner_dirs, None),
        'merged_recommended': (owner_dirs + [EXT/'a50_oss', EXT/'a46_r3', EXT/'a42_rage', EXT/'a55_intro'], None),
    }
    results = {}
    for name, (dirs, special) in trees.items():
        tree, applied = make_tree(name, dirs)
        if name == 'tam23_r3_a54lr':
            # a54_tam23 dir contains LockerLobbyReturn with arinSD comment (plus other duplicate files); copy only LR
            shutil.copyfile(EXT/'a54_tam23'/'LockerMiniGame'/'LockerLobbyReturn.cs', tree/'LockerMiniGame'/'LockerLobbyReturn.cs')
            applied = sorted(set([p.relative_to(EXT/'tam23_owner').as_posix() for p in (EXT/'tam23_owner').rglob('*.cs')] +
                                 [p.relative_to(EXT/'a46_r3').as_posix() for p in (EXT/'a46_r3').rglob('*.cs')]))
        if name == 'tam23_r3_a54lr':
            targets = set(applied)
        elif special is None:
            targets = set()
            for d in dirs:
                targets |= {p.relative_to(d).as_posix() for p in Path(d).rglob('*.cs')}
        else:
            targets = set(special)
        r = verify(name, tree, targets, base_m, base_j)
        r['applied'] = sorted(applied) if name != 'tam23_r3_a54lr' else sorted(targets)
        results[name] = r
    # save compact summary
    summary = {}
    for name, r in results.items():
        summary[name] = {
            'before': {k: r['before'][k] for k in ('errors','files_with_errors','files_zero_error','files_zero_error_zero_markers','markers_total','hard_markers_total')},
            'after': {k: r['after'][k] for k in ('errors','files_with_errors','files_zero_error','files_zero_error_zero_markers','markers_total','hard_markers_total')},
            'targets_count': r['targets_count'], 'targets_clean': r['targets_clean'],
            'deltas': r['deltas'], 'zero_regressions': r['zero_regressions'], 'ok': r['ok'],
            'non_target_error_changes': r['non_target_error_changes'],
            'non_target_marker_changes': r['non_target_marker_changes'],
            'targets_not_clean': r['targets_not_clean'],
        }
    (OUT / 'verify_summary.json').write_text(json.dumps(summary, indent=1), encoding='utf-8')
    print('done')

if __name__ == '__main__':
    main()
