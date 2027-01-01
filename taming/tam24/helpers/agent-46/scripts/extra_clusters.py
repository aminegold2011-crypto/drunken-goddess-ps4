import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import verify_all as V
from extract import make_tree, EXT, W

base_j = json.loads((W / 'baseline_compile.json').read_text(encoding='utf-8'))
base_m = V.metrics(base_j, V.BASE)
res = {}
for name, src in [('tam15_owner', 'tam15_owner'), ('tam16_owner', 'tam16_owner'), ('tam21_owner', 'tam21_owner')]:
    tree, applied = make_tree(name, [EXT / src])
    targets = {p.relative_to(EXT / src).as_posix() for p in (EXT / src).rglob('*.cs')}
    r = V.verify(name, tree, targets, base_m, base_j)
    r['applied'] = sorted(applied)
    res[name] = r
    # merge into summary
summary_path = V.OUT / 'verify_summary.json'
summary = json.loads(summary_path.read_text(encoding='utf-8'))
for name, r in res.items():
    summary[name] = {
        'before': {k: r['before'][k] for k in ('errors','files_with_errors','files_zero_error','files_zero_error_zero_markers','markers_total','hard_markers_total')},
        'after': {k: r['after'][k] for k in ('errors','files_with_errors','files_zero_error','files_zero_error_zero_markers','markers_total','hard_markers_total')},
        'targets_count': r['targets_count'], 'targets_clean': r['targets_clean'],
        'deltas': r['deltas'], 'zero_regressions': r['zero_regressions'], 'ok': r['ok'],
        'non_target_error_changes': r['non_target_error_changes'],
        'non_target_marker_changes': r['non_target_marker_changes'],
        'targets_not_clean': r['targets_not_clean'],
    }
summary_path.write_text(json.dumps(summary, indent=1), encoding='utf-8')
