import re, sys, json, collections

ERR_RX = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")
SKIP_NAMES = {'if','else','for','foreach','while','switch','catch','using','lock','return','new','fixed','checked','unchecked','get','set','add','remove','delegate','class','struct','interface','enum','record','namespace','try','do','finally','operator?'}

def analyze(path, log_path=None, rel_key=None, root=None):
    text = open(path, encoding='utf-8-sig', errors='replace').read()
    lines = text.splitlines()
    n = len(lines)
    # find method bodies by brace matching when a line looks like method/ctor header (possibly multi-line sig)
    methods = []
    # Candidate header: line containing '(' and ending with ')' or '}'? and not control keyword, not class decl
    i = 0
    while i < n:
        ln = lines[i]
        st = ln.strip()
        if (st.endswith(')') and '(' in st and not st.startswith('//') and not st.startswith('[')
            and not re.match(r'^(if|else|for|foreach|while|switch|catch|using|lock|return|new|fixed|checked|unchecked|delegate|class|struct|interface|enum|record|namespace|case|goto|throw|yield|await|when)\b', st)
            and not st.startswith('return ') and not st.startswith('throw ') and '=>' not in st and ';' not in st
            and not re.match(r'^[\w\.<>\[\], ]+\s*=\s*', st)):
            # look ahead for '{' within 3 lines
            j = i + 1
            while j < n and lines[j].strip() == '':
                j += 1
            if j < n and lines[j].strip() == '{':
                depth = 0; k = j
                while k < n:
                    depth += lines[k].count('{') - lines[k].count('}')
                    if depth <= 0:
                        break
                    k += 1
                # extract name: last identifier before '('
                m = re.search(r'([A-Za-z_][A-Za-z0-9_]*)\s*\(', st)
                name = m.group(1) if m else st[:60]
                indent = len(ln) - len(ln.lstrip('\t'))
                methods.append({'name': name, 'sig': st[:150], 'start': i + 1, 'end': k + 1, 'indent': indent})
                # do not skip: allow local functions inside; but avoid matching same header twice? advance i+1
        i += 1
    # filter: only keep methods that are inside a type/method body (any indent >=1) and not duplicates; restrict to lines where header is not an invocation (e.g. 'foo(' alone can be call? statements end with ';' normally, so ok)
    # dedupe by (start,end)
    seen = set(); out = []
    for m in methods:
        key = (m['start'], m['end'])
        if key in seen: continue
        seen.add(key); out.append(m)
    # markers per method (innermost/overlapping - count any line in range)
    for m in out:
        seg = lines[m['start']-1:m['end']]
        s = '\n'.join(seg)
        m['il_comments'] = s.count('//IL_')
        m['ndi_calls'] = s.count('NoteDecompilerIssue')
        m['mnf'] = s.count('Method not found @')
        m['hard'] = sum(s.count(h) for h in ('/*Error', 'Error near IL_', 'Stack underflow', 'void x ='))
        m['notimpl'] = s.count('NotImplementedException')
        m['lines'] = m['end'] - m['start'] + 1
    # errors by line -> smallest containing method range
    errs = []
    if log_path:
        for l in open(log_path, encoding='utf-8', errors='replace'):
            mm = ERR_RX.match(l.strip('\ufeff\r\n'))
            if not mm: continue
            pth = mm.group(1)
            if rel_key and rel_key.replace('\\','/').lower() not in pth.replace('\\','/').lower(): continue
            errs.append((int(mm.group(2)), mm.group(4), mm.group(5)))
    by_line = collections.defaultdict(list)
    for ln, code, msg in errs:
        by_line[ln].append((code, msg))
    for m in out:
        m['errors'] = sum(len(v) for ln, v in by_line.items() if m['start'] <= ln <= m['end'])
    # assign errors to innermost (smallest span) method
    ecount = collections.Counter(); ecode = collections.defaultdict(collections.Counter)
    unassigned = 0
    spans = sorted(out, key=lambda m: m['end'] - m['start'])
    for ln, items in by_line.items():
        cand = [m for m in spans if m['start'] <= ln <= m['end']]
        if cand:
            m = cand[0]
            key = '%s:%d-%d' % (m['name'], m['start'], m['end'])
            ecount[key] += len(items)
            for c, _ in items: ecode[key][c] += 1
        else:
            unassigned += len(items)
    return {'path': path, 'lines': n, 'bytes': len(text.encode('utf-8')), 'method_count': len(out),
            'methods': out, 'error_total': len(errs), 'errors_by_method': dict(ecount.most_common()),
            'error_codes_by_method': {k: dict(v) for k, v in ecode.items()}, 'errors_unassigned': unassigned,
            'markers': {'il_comments': text.count('//IL_'), 'ndi': text.count('NoteDecompilerIssue'),
                        'mnf': text.count('Method not found @'),
                        'hard': sum(text.count(h) for h in ('/*Error', 'Error near IL_', 'Stack underflow', 'void x =')),
                        'notimpl': text.count('NotImplementedException')}}

if __name__ == '__main__':
    path = sys.argv[1]; log = sys.argv[2] if len(sys.argv) > 2 else None
    rel = sys.argv[3] if len(sys.argv) > 3 else None
    r = analyze(path, log, rel)
    print(json.dumps({k: v for k, v in r.items() if k not in ('methods',)}, indent=1)[:4000])
    for m in sorted(r['methods'], key=lambda m: (-m['ndi_calls'], -m['errors']))[:25]:
        print('L%d-%d %s ndi=%d ilc=%d err=%d sig=%s' % (m['start'], m['end'], m['name'], m['ndi_calls'], m['il_comments'], m['errors'], m['sig'][:90]))
