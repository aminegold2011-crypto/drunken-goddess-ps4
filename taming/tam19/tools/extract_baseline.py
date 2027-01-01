import subprocess, os, shutil, sys
from pathlib import Path

REPO = r'C:\dgps4-a47\repo'
W = Path(r'C:\dgps4-a47\work\tam19_a47')
RAW = Path(r'C:\taming\raw388')
FIX = Path(r'C:\taming\parse_fixtures')

def git_out(args):
    return subprocess.run(['git', '-C', REPO] + args, capture_output=True, check=True).stdout

def extract_tree(ref, tree_path, dest_root):
    out = git_out(['ls-tree', '-r', '-z', ref, '--', tree_path]).split(b'\0')
    n = 0
    proc = subprocess.Popen(['git', '-C', REPO, 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    entries = []
    prefix = tree_path.encode() + b'/'
    for rec in out:
        if not rec: continue
        meta, path = rec.split(b'\t', 1)
        mode, typ, sha = meta.split()
        relpath = path[len(prefix):].decode('utf-8')
        entries.append((sha, relpath))
    for sha, rel in entries:
        proc.stdin.write(sha + b'\n')
        proc.stdin.flush()
        hdr = proc.stdout.readline().split()
        size = int(hdr[2])
        data = proc.stdout.read(size)
        proc.stdout.read(1)
        dst = dest_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        n += 1
    proc.stdin.close()
    proc.wait()
    return n

def apply_over(root_src, dst):
    n = 0
    for p in sorted(root_src.rglob('*.cs')):
        rel = p.relative_to(root_src)
        t = dst / rel
        if t.exists():
            shutil.copyfile(p, t)
            n += 1
        else:
            print('WARN not in tree:', rel)
    return n

def apply_root(root_src, dst):
    """Apply a root that may be Assets/Scripts/Assembly-CSharp or contain it."""
    cand = root_src / 'Assets' / 'Scripts' / 'Assembly-CSharp'
    if cand.is_dir():
        root_src = cand
    return apply_over(root_src, dst)

def build_baseline(base):
    inp = W / 'inputs'
    if inp.exists(): shutil.rmtree(inp)
    inp.mkdir(parents=True)
    if base.exists(): shutil.rmtree(base)
    shutil.copytree(RAW, base)
    print('raw388 files:', sum(1 for _ in base.rglob('*.cs')))
    print('fixtures applied:', apply_root(FIX, base))
    layers = [
        ('tam02', 'origin/agent-59/tam02', 'taming/overrides/Assets/Scripts/Assembly-CSharp'),
        ('tam09', 'origin/agent-38/tam09', 'taming/overrides/Assets/Scripts/Assembly-CSharp'),
        ('tam10', 'origin/agent-9/tam10', 'taming/overrides/Assets/Scripts/Assembly-CSharp'),
        ('tam11', 'origin/agent-18/tam11', 'taming/overrides/Assets/Scripts/Assembly-CSharp'),
        ('tam12', 'origin/agent-38/tam12', 'taming/tam12/candidate/taming-overrides/Assets/Scripts/Assembly-CSharp'),
        ('tam13', 'origin/agent-59/tam13', 'taming/overrides/Assets/Scripts/Assembly-CSharp'),
    ]
    for name, ref, path in layers:
        d = inp / name
        if d.exists(): shutil.rmtree(d)
        d.mkdir(parents=True)
        n = extract_tree(ref, path, d)
        a = apply_over(d, base)
        print(name, 'extracted', n, 'applied', a)
    print('total cs in baseline:', sum(1 for _ in base.rglob('*.cs')))
    return base

if __name__ == '__main__':
    base = build_baseline(W / 'baseline_tree')
    (W / 'baseline_tree_list.txt').write_text('\n'.join(sorted(p.relative_to(base).as_posix() for p in base.rglob('*.cs'))), encoding='utf-8')
