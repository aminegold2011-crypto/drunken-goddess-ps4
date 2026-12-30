import json, sys
base = json.load(open(sys.argv[1]))
new = json.load(open(sys.argv[2]))
mine = ['ArinBlinkController', 'ArinBlinkControllerSC', 'ArinController', 'ChapterTitle', 'DataManager', 'GameCalendar', 'LobbyMenuButton', 'PlayerData']
ptnames = [n + '.cs' for n in mine]
print('baseline errors in my slice:', sum(base['per_file'].get(n, 0) for n in ptnames))
for n in ptnames:
    print('  %s: base=%d now=%d' % (n, base['per_file'].get(n, 0), new['per_file'].get(n, 0)))
print('now zero-error:', [n for n in ptnames if n in new['zero_error_files']])
print('total base/new:', base['errors'], new['errors'], 'errfiles', base['error_files'], new['error_files'], 'zerofiles', len(base['zero_error_files']), len(new['zero_error_files']))
changes = []
for f in set(base['per_file']) | set(new['per_file']):
    b = base['per_file'].get(f, 0)
    a = new['per_file'].get(f, 0)
    if a != b:
        changes.append((a - b, f, b, a))
changes.sort()
print('files with changed counts:', len(changes))
for c in changes:
    print('  delta=%+d %s base=%d now=%d' % c)
# diagnostics in changed non-slice files: show newly introduced errors
base_set = set((d['file'], d['line'], d['code'], d['msg']) for d in base['diagnostics'])
new_set = set((d['file'], d['line'], d['code'], d['msg']) for d in new['diagnostics'])
added = sorted(new_set - base_set)
print('new diagnostics (not in baseline):', len(added))
for d in added[:60]:
    print('  +', d)
