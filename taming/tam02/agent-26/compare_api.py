import re, sys, io, json
from pathlib import Path

ORIG = Path(r'C:\taming-work\il')
MINE = Path(r'C:\taming-work\apicheck\mine-il')
TYPES = ['ArinBlinkController', 'ArinBlinkControllerSC', 'ArinController', 'ChapterTitle', 'DataManager', 'GameCalendar', 'LobbyMenuButton', 'PlayerData']


def outer_items(path):
    lines = io.open(path, encoding='utf-8', errors='replace').read().splitlines()
    fields, methods = [], []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('\t') and not ln.startswith('\t\t'):
            s = ln.strip()
            if s.startswith('.field'):
                # normalize: strip custom attrs not present; collapse spaces
                fields.append(re.sub(r'\s+', ' ', s))
            elif s.startswith('.method'):
                hdr = s
                sig = ''
                j = i + 1
                while j < len(lines) and not lines[j].strip().startswith('{'):
                    if lines[j].startswith('\t\t') and not lines[j].startswith('\t\t\t'):
                        sig = lines[j].strip()
                        break
                    j += 1
                methods.append((' '.join((hdr + ' ' + sig).split())))
        i += 1
    return fields, methods


def field_name(f):
    # ".field private int32 _shopState" or ".field public static literal valuetype LobbyMenuButton/ButtonType Save = int32(0)"
    m = re.search(r'(\w+)(?:\s*=\s*.*)?$', f)
    return m.group(1) if m else f


def method_key(m):
    # get method name and params, return type
    m2 = re.search(r'\.method\s+(?:.*?\s)?([\w\.\'<>`]+)\s*\(', m)
    name = m2.group(1) if m2 else m
    # special names
    if 'get_' in m and name.startswith('get_'):
        pass
    # parameter list
    p = re.search(r'\((.*?)\)\s*cil', m)
    params = p.group(1) if p else ''
    ret = ''
    m3 = re.search(r'\.method\s+(.*?)\s+([\w\.\'<>`]+)\s*\(', m)
    if m3:
        ret = m3.group(1)
    return name + '(' + params + ')'


report = {}
for t in TYPES:
    of, om = outer_items(ORIG / (t + '.il'))
    mf, mm = outer_items(MINE / (t + '.il'))
    of_names = sorted(field_name(x) for x in of)
    mf_names = sorted(field_name(x) for x in mf)
    om_keys = sorted(method_key(x) for x in om)
    mm_keys = sorted(method_key(x) for x in mm)
    d = {
        'orig_fields': len(of_names), 'mine_fields': len(mf_names),
        'fields_missing_in_mine': [x for x in of_names if x not in mf_names],
        'fields_extra_in_mine': [x for x in mf_names if x not in of_names],
        'orig_methods': len(om_keys), 'mine_methods': len(mm_keys),
        'methods_missing_in_mine': [x for x in om_keys if x not in mm_keys],
        'methods_extra_in_mine': [x for x in mm_keys if x not in om_keys],
        'orig_method_list': om_keys,
        'mine_method_list': mm_keys,
    }
    report[t] = d
    print('== %s == fields orig=%d mine=%d  methods orig=%d mine=%d' % (t, d['orig_fields'], d['mine_fields'], d['orig_methods'], d['mine_methods']))
    if d['fields_missing_in_mine']:
        print('  fields missing in mine:', d['fields_missing_in_mine'])
    if d['fields_extra_in_mine']:
        print('  fields extra in mine:', d['fields_extra_in_mine'])
    if d['methods_missing_in_mine']:
        print('  methods missing in mine:', d['methods_missing_in_mine'])
    if d['methods_extra_in_mine']:
        print('  methods extra in mine:', d['methods_extra_in_mine'])
Path(r'C:\taming-work\apicheck\api-compare.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
