import re, sys
from pathlib import Path

il_path = Path(sys.argv[1]); outdir = Path(sys.argv[2]); outdir.mkdir(parents=True, exist_ok=True)
lines = il_path.read_text(encoding='utf-8', errors='replace').splitlines()
starts = []
for i, l in enumerate(lines):
    if re.match(r'\t\.method ', l):
        name = lines[i+1].strip() if i+1 < len(lines) else ''
        starts.append((i, name))
for k, (i, name) in enumerate(starts):
    end = starts[k+1][0] if k+1 < len(starts) else len(lines)
    safe = re.sub(r'[^A-Za-z0-9_]+', '_', name).strip('_')[:60]
    (outdir / f'{k:02d}_{safe}.il').write_text('\n'.join(lines[i:end]), encoding='utf-8')
    print(k, i+1, end, safe)
