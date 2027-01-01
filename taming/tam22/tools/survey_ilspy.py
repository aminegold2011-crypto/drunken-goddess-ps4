import json, re, sys
from pathlib import Path
cl = json.load(open(r'C:\dgps4-a57\repo\taming\tam22\evidence\cluster.json'))
il = Path(r'C:\taming\ilspy_all')
a = json.load(open(r'C:\dgps4-a57\repo\taming\tam22\evidence\ilspy_w3.json'))
pf = {k.replace('\\', '/').replace('ilspy_w3/', ''): v for k, v in a['per_file_errors'].items()}
base = json.load(open(r'C:\dgps4-a57\repo\taming\tam22\evidence\baseline_w3.json'))
be = {k.replace('\\', '/').replace('baseline_w3/', ''): v for k, v in base['per_file_errors'].items()}
bm = {k.replace('\\', '/').replace('baseline_w3/', ''): v for k, v in base['per_file_markers'].items()}
names = {p.name: p for p in il.rglob('*.cs')}
rows = []
for f in cl:
    p = names[Path(f).name]
    t = p.read_text(encoding='utf-8', errors='replace')
    notes = re.findall(r'NoteDecompilerIssue\("([^"]*)"', t)
    reasons = {}
    for n in notes:
        k = n.split(':')[0].split(' @')[0]
        k = re.sub(r'[0-9A-Fa-f]{6,}', '<hex>', k)
        reasons[k] = reasons.get(k, 0) + 1
    rows.append((f, be.get(f, 0), bm.get(f, 0), pf.get(f, 0), len(t.splitlines()),
                 t.count('//IL_'), len(notes),
                 len(re.findall(r'\([A-Za-z_][\w<>\[\], .]*\)\(ref ', t)), reasons))
rows.sort(key=lambda r: (r[3], r[4]))
for f, be_, bm_, pe, ln, ilc, nt, rc, rs in rows:
    print('%-50s b=%3d/%4d i=%2d lines=%4d il=%3d note=%2d ref=%2d %s' % (
        f, be_, bm_, pe, ln, ilc, nt, rc, rs))
