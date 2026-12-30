import json, hashlib, io, os, re
from collections import Counter
from pathlib import Path

RAW = Path(r'C:\taming-work\raw\Assets\Scripts\Assembly-CSharp')
OV = Path(r'C:\taming-work\overrides\Assets\Scripts\Assembly-CSharp')
base = json.load(open(r'C:\taming-work\base.json'))
new = json.load(open(r'C:\taming-work\verify-result.json'))
files = ['ArinBlinkController.cs', 'ArinBlinkControllerSC.cs', 'ArinController.cs', 'ChapterTitle.cs', 'DataManager.cs', 'GameCalendar.cs', 'LobbyMenuButton.cs', 'PlayerData.cs']


def sha(p):
    h = hashlib.sha256()
    h.update(Path(p).read_bytes())
    return h.hexdigest()


def markers(txt):
    return {
        'il_warn_comments': len(re.findall(r'//IL_', txt)),
        'note_decompiler_issue': txt.count('NoteDecompilerIssue'),
        'cpp2il_using': txt.count('Cpp2ILInjected'),
        'throw_null': txt.count('throw new NullReferenceException'),
        'unmanaged_load': txt.count('Unmanaged memory load'),
        'invalid_instruction': txt.count('Invalid instruction'),
    }


out = []
for f in files:
    rawp, ovp = RAW / f, OV / f
    rt = io.open(rawp, encoding='utf-8-sig', errors='replace').read()
    ot = io.open(ovp, encoding='utf-8-sig', errors='replace').read()
    codes = Counter(d['code'] for d in base['diagnostics'] if d['file'] == f)
    newcodes = Counter(d['code'] for d in new['diagnostics'] if d['file'] == f)
    e = {
        'file': f,
        'raw_bytes': rawp.stat().st_size, 'raw_sha256': sha(rawp),
        'override_bytes': ovp.stat().st_size, 'override_sha256': sha(ovp),
        'errors_before': sum(codes.values()), 'error_codes_before': dict(sorted(codes.items())),
        'errors_after': sum(newcodes.values()),
        'raw_markers': markers(rt), 'override_markers': markers(ot),
    }
    out.append(e)
    print(json.dumps(e, indent=1))
Path(r'C:\taming-work\stats.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
print('slice totals: before=%d after=%d' % (sum(x['errors_before'] for x in out), sum(x['errors_after'] for x in out)))
