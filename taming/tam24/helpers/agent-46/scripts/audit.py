import json, hashlib, re, subprocess, sys, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from extract import make_tree, EXT, BASE, W, git

OUT = W / 'compile'
AUD = W / 'audit'
AUD.mkdir(parents=True, exist_ok=True)
MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
FORBIDDEN = ("TODO", "FIXME", "NotImplementedException", "NotSupportedException", "placeholder", "Placeholder", "stub", "Stub", "fake", "ILSpy could not decompile", "Error decompiling")
SUSPICIOUS = ("(string)(object)", "new NullReferenceException", "//IL_", "NoteDecompilerIssue", "Method not found @", "throw new Exception", "return default;", "= default;", "= default(")

def code_only(txt):
    out = []
    for l in txt.splitlines():
        s = l.strip()
        if s.startswith('//'):
            continue
        i = s.find('//')
        if i >= 0:
            s = s[:i]
        out.append(s)
    return '\n'.join(out)

CODE_TOKENS = ('NotImplementedException', 'NotSupportedException', 'TODO', 'FIXME', 'placeholder', 'stub', 'fake',
               '(string)(object)', 'new NullReferenceException', '//IL_', 'NoteDecompilerIssue', 'Method not found @',
               'throw new Exception', 'return default;', '= default;', '= default(', 'default;')

def audit_file(p):
    txt = Path(p).read_text(encoding='utf-8', errors='replace')
    lines = txt.splitlines()
    code = code_only(txt)
    return {
        'sha256': hashlib.sha256(Path(p).read_bytes()).hexdigest(),
        'bytes': Path(p).stat().st_size,
        'lines': len(lines),
        'active_markers': sum(txt.count(m) for m in MARKERS),
        'hard_markers': sum(txt.count(m) for m in HARD),
        'hypothesis_lines': sum(1 for l in lines if 'HYPOTHESIS' in l),
        'forbidden': {t: txt.count(t) for t in FORBIDDEN if txt.count(t)},
        'suspicious': {t: txt.count(t) for t in SUSPICIOUS if txt.count(t)},
        'code_hits': {t: code.count(t) for t in CODE_TOKENS if code.count(t)},
        'unchecked_items': sum(1 for l in lines if re.match(r'\s*-\s*\[\s*\]', l)),
    }

# 1) tam23 owner evidence vs actual
fov_txt = git('show', 'origin/agent-56/tam23:taming/tam23/evidence/final_overrides_verify.json')
fov = json.loads(fov_txt)
(AUD / 'tam23_final_overrides_verify.json').write_text(fov_txt, encoding='utf-8')
tam23_tree = W / 'trees' / 'tam23_owner'
tam23_before = json.loads((W / 'baseline_compile.json').read_text(encoding='utf-8'))
tam23_after = json.loads((OUT / 'tam23_owner.json').read_text(encoding='utf-8'))
t23 = {'evidence': {}, 'stale_hash': [], 'metric_match': [], 'metric_mismatch': []}
for rel, ev in fov.get('targets', {}).items():
    fp = tam23_tree / rel
    act = audit_file(fp)
    stale = []
    for fld, key in (('sha256', 'sha256_override'), ('bytes', 'bytes'), ('lines', 'lines')):
        if str(ev.get(key)) != str(act[fld]):
            stale.append({'field': key, 'recorded': ev.get(key), 'actual': act[fld]})
    if stale:
        t23['stale_hash'].append({'file': rel, 'diffs': stale})
    bm = {'before_errors': tam23_before['per_file_errors'].get(rel, 0), 'after_errors': tam23_after['per_file_errors'].get(rel, 0),
          'before_markers': tam23_before['per_file_markers'].get(rel, 0), 'after_markers': tam23_after['per_file_markers'].get(rel, 0)}
    em = {k: ev.get(k) for k in bm}
    t23['metric_match' if bm == em else 'metric_mismatch'].append(rel)
    t23['evidence'][rel] = {'actual': act, 'evidence_sha': ev.get('sha256_override'), 'evidence_bytes': ev.get('bytes'), 'evidence_lines': ev.get('lines'),
                            'evidence_before': em, 'fresh': bm}
(AUD / 'tam23_owner_vs_evidence.json').write_text(json.dumps(t23, indent=1), encoding='utf-8')
print('tam23 stale hash files:', [x['file'] for x in t23['stale_hash']])
print('tam23 metric match:', len(t23['metric_match']), 'mismatch:', t23['metric_mismatch'])

# 2) static audit of all files in merged_recommended and cluster trees
def audit_tree(tree):
    return {p.relative_to(tree).as_posix(): audit_file(p) for p in sorted(Path(tree).rglob('*.cs'))}

rec_tree = W / 'trees' / 'merged_recommended'
owners_rels = set()
for d in ['tam15_owner','tam16_owner','tam17_owner','tam20_owner','tam21_owner','tam22_owner','tam23_owner']:
    owners_rels |= {p.relative_to(EXT / d).as_posix() for p in (EXT / d).rglob('*.cs')}
rec_rels = {'RageReaction.cs', 'WRMY/Opening/OpeningIntro.cs'} | {'WRMY/Lobby/OpeningStageScript.cs', 'LockerMiniGame/LockerLobbyReturn.cs', 'LockerMiniGame/ArinStandingLook.cs', 'BraPeekSlider.cs'}
all_aud = audit_tree(rec_tree)
focus = sorted(owners_rels | rec_rels)
focus_audit = {r: all_aud[r] for r in focus if r in all_aud}
(AUD / 'audit_overrides_all.json').write_text(json.dumps(focus_audit, indent=1), encoding='utf-8')
bad = {r: a for r, a in focus_audit.items() if a['active_markers'] or a['hard_markers'] or a['forbidden']}
print('override files audited:', len(focus_audit), 'with markers/forbidden:', bad)

# 3) blockers in merged trees
base_j = tam23_before
for tree_name, files in [('merged_owner', ['WRMY/Lobby/MeasureBody.cs', 'Reception/Controllers/DanaArmSelector.cs', 'Reception/Utils/GuestDebugUI.cs']),
                         ('merged_recommended', ['WRMY/Lobby/MeasureBody.cs', 'Reception/Controllers/DanaArmSelector.cs', 'Reception/Utils/GuestDebugUI.cs',
                                                 'WRMY/Lobby/FertilityPage.cs', 'BodyPoseController.cs', 'Reception/Controllers/CommandExecutor.cs', 'MassageTutorial.cs',
                                                 'ArinRequest.cs', 'Reception/Controllers/ExpressionResolver.cs'])]:
    j = json.loads((OUT / f'{tree_name}.json').read_text(encoding='utf-8'))
    print(tree_name, 'blockers:', {f: {'errors': j['per_file_errors'].get(f, 0), 'markers': j['per_file_markers'].get(f, 0),
                                         'base_errors': base_j['per_file_errors'].get(f, 0), 'base_markers': base_j['per_file_markers'].get(f, 0)} for f in files})

# 4) rejected candidates compile (a54)
rej = AUD / 'rejected_tree'
if rej.exists():
    shutil.rmtree(rej)
shutil.copytree(BASE, rej)
for rel in ['Reception/Controllers/DanaArmSelector.cs', 'Reception/Utils/GuestDebugUI.cs', 'WRMY/Lobby/MeasureBody.cs']:
    shutil.copyfile(EXT / 'a54_tam23' / rel, rej / rel)
log = AUD / 'rejected.log'; js = AUD / 'rejected.json'
r = subprocess.run([sys.executable, r'C:\taming\tools\compile_real.py', '--src', str(rej), '--log', str(log), '--json', str(js)], capture_output=True, text=True)
print('rejected compile:', r.stdout.splitlines()[0] if r.stdout else r.stderr)
rej_aud = {}
for rel in ['Reception/Controllers/DanaArmSelector.cs', 'Reception/Utils/GuestDebugUI.cs', 'WRMY/Lobby/MeasureBody.cs']:
    a = audit_file(rej / rel)
    txt = (rej / rel).read_text(encoding='utf-8', errors='replace')
    a['pattern_counts'] = {
        'new NullReferenceException': txt.count('new NullReferenceException'),
        '(string)(object)': txt.count('(string)(object)'),
        'default;': txt.count('default;'),
        '= default': txt.count('= default'),
        'return null': txt.count('return null'),
        'throw': txt.count('throw'),
        'empty_body': len(re.findall(r'\{\s*\}', txt)),
        'HYPOTHESIS': txt.count('HYPOTHESIS'),
    }
    rej_aud[rel] = a
(AUD / 'rejected_candidates_audit.json').write_text(json.dumps(rej_aud, indent=1), encoding='utf-8')
print('rejected audit:', json.dumps(rej_aud, indent=1)[:1200])

# 5) tam20 RageReaction / tam22 OpeningIntro / tam17 OSS fix detail
for name, rel, tree in [('RageReaction', 'RageReaction.cs', W / 'trees' / 'tam20_owner_rage'),
                        ('OpeningIntro', 'WRMY/Opening/OpeningIntro.cs', W / 'trees' / 'tam22_owner_intro'),
                        ('OSS_fix', 'WRMY/Lobby/OpeningStageScript.cs', W / 'trees' / 'tam17_fix')]:
    a = audit_file(tree / rel)
    print(name, {k: a[k] for k in ('sha256', 'bytes', 'lines', 'active_markers', 'hard_markers', 'hypothesis_lines', 'forbidden', 'suspicious')})

# 6) check tam15/tam21/tam16 etc evidence numbers from verify summary
summary = json.loads((OUT / 'verify_summary.json').read_text(encoding='utf-8'))
print('\nsummary targets:', {k: (v['after']['errors'], v['targets_clean'], v['targets_count'], v['ok']) for k, v in summary.items()})
