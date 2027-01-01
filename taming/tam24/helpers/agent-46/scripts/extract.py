import os, subprocess, shutil, hashlib, json, sys
from pathlib import Path

REPO = r'C:\dgps4-a46\repo'
BASE = Path(r'C:\taming\baseline_wave3')
W = Path(r'C:\dgps4-a46\work\wave3_a46')
EXT = W / 'extracted'
TREES = W / 'trees'

def git(*a, binary=False):
    r = subprocess.run(['git', '-C', REPO, *a], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode('utf-8', 'replace'))
    return r.stdout if binary else r.stdout.decode('utf-8', errors='replace')

def ls(ref, path=''):
    return [p for p in git('ls-tree', '-r', '--name-only', ref, path).splitlines() if p]

def extract_path(ref, prefix, dst):
    """Extract files under prefix (e.g. 'taming/tam23/overrides/') preserving path after Assembly-CSharp/."""
    dst = Path(dst)
    out = {}
    for p in ls(ref, prefix.rstrip('/')):
        if not p.endswith('.cs'):
            continue
        parts = p.split('/Assembly-CSharp/', 1)
        if len(parts) != 2:
            continue
        rel = parts[1]
        data = git('show', f'{ref}:{p}', binary=True)
        fp = dst / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_bytes(data)
        out[rel] = {'src': p, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
    return out

def make_tree(name, overlay_dirs, base=BASE):
    dst = TREES / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(base, dst)
    applied = []
    for od in overlay_dirs:
        od = Path(od)
        if not od.exists():
            continue
        for p in sorted(od.rglob('*.cs')):
            rel = p.relative_to(od).as_posix()
            t = dst / rel
            if not t.exists():
                print(f'WARN {name}: extra file not in baseline: {rel}')
                continue
            shutil.copyfile(p, t)
            applied.append(rel)
    return dst, applied

if __name__ == '__main__':
    if EXT.exists():
        shutil.rmtree(EXT)
    EXT.mkdir(parents=True)
    plan = {
        'tam15_owner': ('origin/agent-49/tam15', 'taming/tam15/overrides'),
        'tam16_owner': ('origin/agent-52/tam16', 'taming/tam16/overrides'),
        'tam17_owner': ('origin/agent-58/tam17', 'taming/tam17/overrides'),
        'tam20_owner': ('origin/agent-59/tam20', 'taming/tam20/overrides'),
        'tam21_owner': ('origin/agent-60/tam21', 'taming/tam21/overrides'),
        'tam22_owner': ('origin/agent-57/tam22', 'taming/tam22/overrides'),
        'tam23_owner': ('origin/agent-56/tam23', 'taming/tam23/overrides'),
        'a46_r3': ('origin/agent-46/help-tam23', 'taming/tam23/helpers/agent-46/round3'),
        'a54_tam23': ('origin/agent-54/help-tam23', 'taming/tam23/helpers/agent-54'),
        'a55_tam23': ('origin/agent-55/help-tam23', 'taming/tam23/helpers/agent-55'),
        'a50_oss': ('origin/agent-50/help-tam17', 'taming/tam17/helpers/agent-50'),
        'a42_rage': ('origin/agent-42/help-tam20', 'taming/tam20/overrides'),
        'a50_tam16': ('origin/agent-58/help-tam16', 'taming/tam16/helpers/agent-58'),
        'a51_tam16': ('origin/agent-51/help-tam16', 'taming/tam16/helpers/agent-51'),
        'a55_intro': ('origin/agent-55/help-tam22', 'taming/tam22/overrides'),
        'a47_fc': ('origin/agent-47/help-tam20', 'taming/tam20/helpers/agent-47'),
    }
    meta = {}
    for name, (ref, pref) in plan.items():
        try:
            files = extract_path(ref, pref, EXT / name)
        except Exception as e:
            print('ERR', name, e)
            files = {}
        meta[name] = {'ref': ref, 'prefix': pref, 'files': files}
        print(f'{name}: {len(files)} files')
        for rel, v in files.items():
            print(f'   {rel} {v["sha256"][:12]} {v["bytes"]}')
    (W / 'extracted_meta.json').write_text(json.dumps(meta, indent=1), encoding='utf-8')
