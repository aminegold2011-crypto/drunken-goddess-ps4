import json, sys
from pathlib import Path
W = Path(r'C:\dgps4-a46\work\wave3_a46')
b = json.load(open(W / 'baseline_compile.json', encoding='utf-8'))
j = json.load(open(W / 'audit' / 'rejected.json', encoding='utf-8'))
pre = 'work\\wave3_a46\\audit\\rejected_tree\\'
def norm(m):
    out = {}
    for k, v in m.items():
        kk = k.replace('/', '\\')
        if kk.startswith(pre):
            kk = kk[len(pre):]
        out[kk.replace('\\', '/')] = v
    return out
pe = norm(j['per_file_errors']); pm = norm(j['per_file_markers'])
targets = ['Reception/Controllers/DanaArmSelector.cs', 'Reception/Utils/GuestDebugUI.cs', 'WRMY/Lobby/MeasureBody.cs']
for t in targets:
    print(t, 'before', b['per_file_errors'].get(t, 0), b['per_file_markers'].get(t, 0), 'after', pe.get(t, 0), pm.get(t, 0))
allk = set(pe) | set(pm) | set(b['per_file_errors']) | set(b['per_file_markers'])
dE = sum(pe.values()) - sum(b['per_file_errors'].values())
dM = sum(pm.values()) - sum(b['per_file_markers'].values())
ntE = sum(pe.get(k, 0) - b['per_file_errors'].get(k, 0) for k in allk if k not in targets)
ntM = sum(pm.get(k, 0) - b['per_file_markers'].get(k, 0) for k in allk if k not in targets)
tE = sum(pe.get(k, 0) - b['per_file_errors'].get(k, 0) for k in targets)
tM = sum(pm.get(k, 0) - b['per_file_markers'].get(k, 0) for k in targets)
print('dE', dE, 'tE', tE, 'ntE', ntE, 'consE', dE == tE + ntE)
print('dM', dM, 'tM', tM, 'ntM', ntM, 'consM', dM == tM + ntM)
regE = [(k, b['per_file_errors'].get(k, 0), pe.get(k, 0)) for k in allk if pe.get(k, 0) > b['per_file_errors'].get(k, 0)]
regM = [(k, b['per_file_markers'].get(k, 0), pm.get(k, 0)) for k in allk if pm.get(k, 0) > b['per_file_markers'].get(k, 0)]
print('regE', regE, 'regM', regM)
zzb = sum(1 for k in allk if b['per_file_errors'].get(k, 0) == 0 and b['per_file_markers'].get(k, 0) == 0)
zza = sum(1 for k in allk if pe.get(k, 0) == 0 and pm.get(k, 0) == 0)
print('zero_error_zero_markers before', zzb, 'after', zza, 'delta', zza - zzb)
print('errors', sum(b['per_file_errors'].values()), '->', sum(pe.values()), 'markers', sum(b['per_file_markers'].values()), '->', sum(pm.values()))
res = {'targets': {t: {'before': [b['per_file_errors'].get(t, 0), b['per_file_markers'].get(t, 0)], 'after': [pe.get(t, 0), pm.get(t, 0)]} for t in targets},
       'totals': {'errors_before': sum(b['per_file_errors'].values()), 'errors_after': sum(pe.values()),
                  'markers_before': sum(b['per_file_markers'].values()), 'markers_after': sum(pm.values()),
                  'zero_error_zero_markers_before': zzb, 'zero_error_zero_markers_after': zza},
       'deltas': {'errors': dE, 'targets': tE, 'non_targets': ntE, 'conserved': dE == tE + ntE,
                  'markers': dM, 'targets_m': tM, 'non_targets_m': ntM, 'conserved_m': dM == tM + ntM},
       'regressions': {'errors': regE, 'markers': regM}}
(W / 'audit' / 'rejected_verify.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
