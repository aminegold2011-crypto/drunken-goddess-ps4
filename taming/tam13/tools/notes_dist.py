import re, collections, pathlib, sys

p = pathlib.Path(sys.argv[1])
t = p.read_text(encoding='utf-8', errors='replace')
notes = re.findall(r'NoteDecompilerIssue\("([^"]*)"\)', t)
c = collections.Counter()
for n in notes:
    n2 = re.sub(r'\[[^\]]*\]', '[...]', n)
    n2 = re.sub(r'@[0-9A-Fa-f]+', '@ADDR', n2)
    c[n2] += 1
for k, v in c.most_common(40):
    print(v, k)
print('total', len(notes), 'distinct', len(c))
print('--- raw strings (first 40) ---')
for n in notes[:40]:
    print(' ', n)
