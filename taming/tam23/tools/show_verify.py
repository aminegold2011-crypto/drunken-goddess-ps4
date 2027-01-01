import json, sys
p = sys.argv[1]
d = json.load(open(p, encoding='utf-8'))
print("label", d.get('label'), "files", len(d['targets']))
print("before", d['before'])
print("after ", d['after'])
print("conserved", d['conservation']['conserved'], "zero_regressions", d['zero_regressions'], "all_clean", d['all_targets_clean'])
if d.get('regressions'):
    print("REGRESSIONS:", d['regressions'])
if d.get('non_target_marker_changes'):
    print("MARKER REGRESSIONS:", d['non_target_marker_changes'])
if d.get('non_target_changes'):
    print("non_target_changes:", [(x['path'], x['delta']) for x in d['non_target_changes']])
if d.get('hard_regressions'):
    print("hard_regressions:", d['hard_regressions'])
for k, v in sorted(d['targets'].items()):
    print(f"{k:48s} {v['before_errors']:3d}->{v['after_errors']:3d}  mk {v['before_markers']:3d}->{v['after_markers']:3d}  clean={v['clean_0e_0mk']}  hyp={v['text_scan']['hypothesis_tags']}  bytes={v['bytes']}")
