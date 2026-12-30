import json, hashlib
from pathlib import Path

base = json.load(open(r'C:\taming-work\base.json'))
new = json.load(open(r'C:\taming-work\verify-result.json'))
stats = json.load(open(r'C:\taming-work\stats.json'))
api = json.load(open(r'C:\taming-work\apicheck\api-compare.json'))

slice_names = [s['file'] for s in stats]
changes = []
for f in sorted(set(base['per_file']) | set(new['per_file'])):
    b, a = base['per_file'].get(f, 0), new['per_file'].get(f, 0)
    if a != b:
        codes_gone = {}
        bd = [d for d in base['diagnostics'] if d['file'] == f]
        nd = [d for d in new['diagnostics'] if d['file'] == f]
        nset = set((d['line'], d['code'], d['msg']) for d in nd)
        bset = set((d['line'], d['code'], d['msg']) for d in bd)
        gone = [x for x in bset if x not in nset]
        added = [x for x in nset if x not in bset]
        for (_, c, _) in gone:
            codes_gone[c] = codes_gone.get(c, 0) + 1
        changes.append({'file': f, 'before': b, 'after': a, 'delta': a - b,
                        'removed_codes': codes_gone,
                        'added_codes': {c: sum(1 for x in added if x[1] == c) for c in sorted(set(x[1] for x in added))}})

base_keys = set((d['file'], d['line'], d['code'], d['msg']) for d in base['diagnostics'])
new_keys = set((d['file'], d['line'], d['code'], d['msg']) for d in new['diagnostics'])
added_total = sorted(new_keys - base_keys)

api_summary = {t: {k: v for k, v in d.items() if k not in ('orig_method_list', 'mine_method_list')} for t, d in api.items()}

tol = {
    'tool': 'Roslyn csc from .NET SDK 10.0.405 (C:\\Program Files\\dotnet\\sdk\\10.0.405\\Roslyn\\bincore\\csc.dll)',
    'csc_flags': '-nologo -noconfig -nostdlib+ -target:library -langversion:9.0 -unsafe+ -nowarn:CS0162,CS0168,CS0219,CS0414,CS0649,CS0108,CS0114,CS0618,CS1998,CS0169,CS0067',
    'refs': 'Unity 6000.0.85f1 Managed/UnityEngine/*.dll + NetStandard 2.1 ref/shims/Extensions/EditorExtensions + new-export Plugins/*.dll + Assembly-CSharp-firstpass.dll (from run 52768422933)',
    'baseline_tree': 'raw new-export scripts (388 files, 1 empty = 387 compiled) + 2 in-memory harness patches needed to get body diagnostics: FertilityCycle.cs invalid Cpp2IL ref-expression parse fix, Spine.Animation/Spine.AnimationState qualification in FacePartTransitions.cs/SelfActions.cs/BodyPoseController.cs',
    'baseline_json': {'files': base['files'], 'errors': base['errors'], 'error_files': base['error_files'], 'zero_error_files': len(base['zero_error_files']), 'by_code': base['by_code']},
    'with_agent26_overrides': {'files': new['files'], 'errors': new['errors'], 'error_files': new['error_files'], 'zero_error_files': len(new['zero_error_files']), 'by_code': new['by_code']},
    'delta': {'errors': new['errors'] - base['errors'], 'error_files': new['error_files'] - base['error_files'], 'zero_error_files': len(new['zero_error_files']) - len(base['zero_error_files'])},
    'slice_before': sum(s['errors_before'] for s in stats),
    'slice_after': sum(s['errors_after'] for s in stats),
    'new_diagnostics_not_in_baseline': len(added_total),
    'new_diagnostics_sample': [list(x) for x in added_total[:20]],
    'files_with_changed_error_counts': changes,
    'slice_files': stats,
    'api_surface_compare': {
        'method': 'Compiled the 8 override files with stubs.cs (stub external project types) to agent26-subset.dll (%d B, sha256 %s) and compared outer-level .field / .method metadata lines from ilspycmd -il against original new Assembly-CSharp.dll per type.' % (Path(r'C:\taming-work\apicheck\agent26-subset.dll').stat().st_size, hashlib.sha256(Path(r'C:\taming-work\apicheck\agent26-subset.dll').read_bytes()).hexdigest()),
        'result': api_summary,
        'notes': 'No missing or extra fields/methods in any of the 8 classes. Deliberate visibility widenings: DataManager.fonts private->internal, PlayerData._shopState private->internal (fixes 66 CS0122 errors in 12 other files). Compiler-generated nested iterator state machines are re-emitted by Roslyn and excluded from outer-level comparison.',
    },
    'gamecalendar_console_test': {
        'command': 'dotnet run --project C:\\taming-work\\caltest -c Release (GameCalendar.cs + test Main)',
        'output': ['1/1/1=0', '1/1/2=1', '1/6/12=1', 'month lengths: 31 28 31 30 31 30 31 31 30 31 30 31', 'bad=0 (weekday increments by 1 mod 7 for every consecutive day across year 1; 1/12/31=0 -> 2/1/1=1)'],
    },
}
Path(r'C:\taming-work\verification.json').write_text(json.dumps(tol, indent=1), encoding='utf-8')
print('verification.json bytes', Path(r'C:\taming-work\verification.json').stat().st_size)
print('slice before/after', tol['slice_before'], tol['slice_after'])
print('total before/after', base['errors'], new['errors'], 'delta', tol['delta'])
print('added diagnostics', len(added_total))
