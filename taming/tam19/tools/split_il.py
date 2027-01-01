#!/usr/bin/env python3
"""Split the full assembly IL dump into per-class .il.txt files under C:\\taming\\il\\classes."""
import re, pathlib

src = pathlib.Path(r'C:\taming\il\Assembly-CSharp.full.il.txt')
out = pathlib.Path(r'C:\taming\il\classes')
out.mkdir(exist_ok=True)
cls_rx = re.compile(r'^\.class\s+(.*)$')
kw = {'auto', 'ansi', 'serializable', 'beforefieldinit', 'sequential', 'sealed', 'abstract',
      'nested', 'private', 'public', 'family', 'assembly', 'interface', 'valuetype',
      'explicit', 'charSet', 'static', 'initonly', 'import', 'unicodestring', 'marshal',
      'custom', 'default', 'ansi', 'windows', 'unicode', 'autochar', 'layout', 'pack', 'size'}

def class_name(line: str):
    # take the token after the last visibility-ish keyword that ends class header
    toks = line.split()
    # find token after 'class' / 'valuetype' / 'interface' modifiers: name usually token containing '.' or identifier after modifiers
    for t in reversed(toks):
        tt = t.strip("'")
        # skip numbers (pack=) etc
        if tt in kw:
            continue
        if re.match(r'^[A-Za-z_<][\w<>`./$|@-]*$', tt):
            return tt
    return None

cur = None
buf = []
count = 0
seen = {}

def flush():
    global cur, buf
    if cur:
        safe = re.sub(r'[<>/`,|$@]', '_', cur)
        p = out / (safe + '.il.txt')
        if p.exists():
            seen[safe] = seen.get(safe, 0) + 1
            p = out / (safe + '__' + str(seen[safe]) + '.il.txt')
        p.write_text('\n'.join(buf), encoding='utf-8')

for line in src.open(encoding='utf-8', errors='replace'):
    line = line.rstrip('\n')
    m = cls_rx.match(line)
    if m:
        flush()
        count += 1
        cur = class_name(m.group(1))
        buf = [line]
    elif cur is not None:
        buf.append(line)
flush()
print('classes written', count)
