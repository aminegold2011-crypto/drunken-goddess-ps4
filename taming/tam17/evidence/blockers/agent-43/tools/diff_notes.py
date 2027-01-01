import re, collections, json, sys
from pathlib import Path
cs_path, json_path = sys.argv[1], sys.argv[2]
t = Path(cs_path).read_text(encoding='utf-8-sig')
cs = collections.Counter(m.group(1).replace('\\"', '"') for m in re.finditer(r'NoteDecompilerIssue\("((?:[^"\\]|\\.)*)"\)', t))
j = json.loads(Path(json_path).read_text(encoding='utf-8'))
il = collections.Counter()
for m in j['il_methods']:
    for n in m['notes']:
        if not n['text'].startswith('Warning:'):
            il[n['text']] += 1
print('cs nonwarn total', sum(cs.values()), 'il', sum(il.values()))
diff = [(k, cs.get(k, 0), il.get(k, 0)) for k in set(cs) | set(il) if cs.get(k, 0) != il.get(k, 0)]
print('diff count', len(diff))
for k, a, b in diff[:20]:
    print('  cs=%d il=%d | %s' % (a, b, k[:140]))
for k in ('Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+10]', 'Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+18]'):
    print(k, 'cs', cs.get(k), 'il', il.get(k))
