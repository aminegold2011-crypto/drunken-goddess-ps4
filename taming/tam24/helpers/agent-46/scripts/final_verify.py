import json, sys, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import verify_all as V
from extract import make_tree, EXT, W, BASE

OUT = V.OUT
AUD = W / 'audit'
owners = ['tam15_owner', 'tam16_owner', 'tam17_owner', 'tam20_owner', 'tam21_owner', 'tam22_owner', 'tam23_owner']
owner_dirs = [EXT / x for x in owners]

base_j = json.loads((W / 'baseline_compile.json').read_text(encoding='utf-8'))
base_m = V.metrics(base_j, BASE)

# solo trees
results = {}
for name, extdir, rels in [
    ('opt_solo', EXT / 'a53_opt', {'OptionButtons.cs'}),
    ('m1fix_solo', EXT / 'a49_m1fix', {'M1Massage.cs'}),
]:
    tree, applied = make_tree(name, [extdir])
    r = V.verify(name, tree, rels, base_m, base_j)
    r['applied'] = sorted(applied)
    results[name] = r

# merged 74 trees
rec_dirs = owner_dirs + [EXT / 'a50_oss', EXT / 'a46_r3', EXT / 'a42_rage', EXT / 'a55_intro', EXT / 'a53_opt']
target_rels = set()
for d in owner_dirs + [EXT / 'a42_rage', EXT / 'a55_intro', EXT / 'a53_opt']:
    for p in d.rglob('*.cs'):
        target_rels.add(p.relative_to(d).as_posix())
# merged rec 74 unfixed
tree_u, applied_u = make_tree('merged_rec74_unfixed', rec_dirs)
r_u = V.verify('merged_rec74_unfixed', tree_u, target_rels, base_m, base_j)
r_u['applied'] = sorted(applied_u)
results['merged_rec74_unfixed'] = r_u
# merged rec 74 fixed
tree_f, applied_f = make_tree('merged_rec74_fixed', rec_dirs + [EXT / 'a49_m1fix'])
r_f = V.verify('merged_rec74_fixed', tree_f, target_rels, base_m, base_j)
r_f['applied'] = sorted(applied_f)
results['merged_rec74_fixed'] = r_f

summary_path = OUT / 'verify_summary.json'
summary = json.loads(summary_path.read_text(encoding='utf-8'))
for name, r in results.items():
    summary[name] = {
        'before': {k: r['before'][k] for k in ('errors', 'files_with_errors', 'files_zero_error', 'files_zero_error_zero_markers', 'markers_total', 'hard_markers_total')},
        'after': {k: r['after'][k] for k in ('errors', 'files_with_errors', 'files_zero_error', 'files_zero_error_zero_markers', 'markers_total', 'hard_markers_total')},
        'targets_count': r['targets_count'], 'targets_clean': r['targets_clean'],
        'deltas': r['deltas'], 'zero_regressions': r['zero_regressions'], 'ok': r['ok'],
        'non_target_error_changes': r['non_target_error_changes'],
        'non_target_marker_changes': r['non_target_marker_changes'],
        'targets_not_clean': r['targets_not_clean'],
    }
summary_path.write_text(json.dumps(summary, indent=1), encoding='utf-8')

# static audits for new files + optionbuttons ctor check
import re
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
def code_only(txt):
    out = []
    for l in txt.splitlines():
        s = l.strip()
        if s.startswith('//'):
            continue
        i = s.find('//')
        if i >= 0:
            s = s[:i]
        out.append(s)
    return '\n'.join(out)
CODE_TOKENS = ('NotImplementedException', 'TODO', 'FIXME', 'placeholder', 'stub', 'fake',
               '(string)(object)', 'new NullReferenceException', '//IL_', 'NoteDecompilerIssue', 'Method not found @',
               'throw new Exception', 'return default;', '= default;', '= default(', 'default;')
def audit_file(p):
    p = Path(p)
    txt = p.read_text(encoding='utf-8', errors='replace')
    lines = txt.splitlines()
    code = code_only(txt)
    return {
        'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
        'bytes': p.stat().st_size,
        'lines': len(lines),
        'active_markers': sum(txt.count(m) for m in MARKERS),
        'hard_markers': sum(txt.count(m) for m in HARD),
        'hypothesis_lines': sum(1 for l in lines if 'HYPOTHESIS' in l),
        'code_hits': {t: code.count(t) for t in CODE_TOKENS if code.count(t)},
        'unchecked_items': sum(1 for l in lines if re.match(r'\s*-\s*\[\s*\]', l)),
    }
new_aud = {
    'OptionButtons.cs (a53)': audit_file(EXT / 'a53_opt' / 'OptionButtons.cs'),
    'M1Massage.cs (a49 fix)': audit_file(EXT / 'a49_m1fix' / 'M1Massage.cs'),
    'M1Massage.cs (owner tam22)': audit_file(EXT / 'tam22_owner' / 'M1Massage.cs'),
}
(AUD / 'new_candidates_audit.json').write_text(json.dumps(new_aud, indent=1), encoding='utf-8')
print('new audit:', json.dumps(new_aud, indent=1))
