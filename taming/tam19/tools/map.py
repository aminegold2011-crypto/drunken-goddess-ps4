import re, sys, collections
from pathlib import Path

src = Path(sys.argv[1]); log = Path(sys.argv[2])
lines = src.read_text(encoding='utf-8', errors='replace').splitlines()
# map line -> enclosing method rough: track lines matching method signature / nested methods
meth_at = [None] * (len(lines) + 2)
cur = '<top>'
rx_m = re.compile(r'^\s*(?:public|private|internal|protected)?\s*(?:static|unsafe|virtual|override|sealed|new|\s)*[\w<>\[\].,? ]+\s+(\w+)\s*\([^;]*\)\s*$')
rx_local = re.compile(r'^\s*(?:unsafe\s+)?(?:[\w<>\[\].,? ]+)\s+(\w+)\s*\([^;]*\)\s*$')
depth = 0
for i, l in enumerate(lines, 1):
    s = l.strip()
    # count braces before this line to know depth
    if depth <= 2 and ('(' in s) and s.endswith(')') and not s.startswith(('if', 'for', 'while', 'switch', 'using', 'return', 'catch', 'lock', 'else', 'new ')):
        m = rx_local.match(l)
        if m and m.group(1) not in ('if','for','while','switch','catch','using','lock'):
            cur = m.group(1)
    meth_at[i] = cur
    depth += l.count('{') - l.count('}')

errs = collections.Counter(); ecodes = collections.defaultdict(collections.Counter)
rel = src.name
for l in log.read_text(encoding='utf-8', errors='replace').splitlines():
    m = re.match(r'^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$', l)
    if not m: continue
    if Path(m.group(1)).name != rel: continue
    ln = int(m.group(2))
    mm = meth_at[ln] if ln < len(meth_at) else '?'
    errs[mm] += 1; ecodes[mm][m.group(4)] += 1
print('errors', sum(errs.values()), 'methods', len(errs))
for k, v in errs.most_common():
    print(f'{v:4d} {k:40s} {dict(ecodes[k].most_common(4))}')
# markers per method
mk = collections.Counter()
for i, l in enumerate(lines, 1):
    c = l.count('//IL_') + l.count('NoteDecompilerIssue') + l.count('Method not found @')
    if c: mk[meth_at[i]] += c
print('--- markers by method')
for k, v in mk.most_common(): print(f'{v:4d} {k}')
