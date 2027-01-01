import json
b = json.load(open(r'C:\taming\logs\merged.json', encoding='utf-8'))
d = json.load(open(r'C:\taming\logs\merged_after.json', encoding='utf-8'))
def norm(dc, strip):
    out = {}
    for k, v in dc.items():
        k = k.replace('/', '\\')
        if strip and k.startswith('merged\\'):
            k = k[len('merged\\'):]
        out[k] = v
    return out
be = norm(b['per_file_errors'], False)
de = norm(d['per_file_errors'], True)
print('error key sets equal:', set(be) == set(de), len(be), len(de))
reg = [(f, be.get(f, 0), de.get(f, 0)) for f in sorted(set(be) | set(de)) if de.get(f, 0) > be.get(f, 0)]
imp = [(f, be.get(f, 0), de.get(f, 0)) for f in sorted(set(be) | set(de)) if de.get(f, 0) < be.get(f, 0)]
print('regressions:', reg)
print('improvements:', imp)
bm = b['per_file_markers']; dm = d['per_file_markers']
print('marker keys equal:', set(bm) == set(dm))
regm = [(f, bm.get(f, 0), dm.get(f, 0)) for f in sorted(set(bm) | set(dm)) if dm.get(f, 0) > bm.get(f, 0)]
impm = [(f, bm.get(f, 0), dm.get(f, 0)) for f in sorted(set(bm) | set(dm)) if dm.get(f, 0) < bm.get(f, 0)]
print('marker regressions:', regm)
print('marker improvements:', impm)
print('totals errors', b['errors'], '->', d['errors'], 'delta', d['errors'] - b['errors'])
print('totals markers', sum(bm.values()), '->', sum(dm.values()), 'delta', sum(dm.values()) - sum(bm.values()))
print('zero-error files', b['files_zero_error'], '->', d['files_zero_error'])
print('zero-error+0-marker files', b['files_zero_error_zero_markers'], '->', d['files_zero_error_zero_markers'])
