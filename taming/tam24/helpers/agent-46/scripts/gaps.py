import subprocess, re, hashlib, json
repo = r'C:\dgps4-a46\repo'

def git(*a):
    return subprocess.check_output(['git', '-C', repo, *a], text=True, errors='replace')

refs = [r for r in git('for-each-ref', '--format=%(refname:short)', 'refs/remotes/origin').splitlines()
        if re.search(r'agent-\d+/(help-)?tam(1[5-9]|2[0-4])$', r)]
own = {}
for r in refs:
    if '/help-' not in r and re.search(r'/tam(1[5-9]|2[0-3])$', r):
        own[r.split('/')[-1]] = r

def tree_files(r):
    return git('ls-tree', '-r', '--name-only', r).splitlines()

def get(r, p):
    return subprocess.run(['git', '-C', repo, 'show', f'{r}:{p}'], capture_output=True).stdout

for t in sorted(own):
    oref = own[t]
    ofs = tree_files(oref)
    opaths = {}
    pref = f'taming/{t}/overrides/'
    for p in ofs:
        if p.startswith(pref) and p.endswith('.cs') and '/Assembly-CSharp/' in p:
            opaths[p.split('/Assembly-CSharp/', 1)[1]] = (p, hashlib.sha256(get(oref, p)).hexdigest())
    print(f'\n== {t} owner={oref} overrides={len(opaths)}')
    for r in sorted(refs):
        if r == oref or r.split('/')[-1] not in (t, 'help-' + t):
            continue
        for p in tree_files(r):
            if p.endswith('.cs') and '/Assembly-CSharp/' in p and (
                    p.startswith(f'taming/{t}/helpers/') or p.startswith(f'taming/{t}/overrides/')):
                rel = p.split('/Assembly-CSharp/', 1)[1]
                h = hashlib.sha256(get(r, p)).hexdigest()
                if rel not in opaths:
                    print(f'  NEW  {r.split("origin/")[1]:26} {rel} ({h[:10]}) {p.replace('taming/','',1)[:100]}')
                elif h != opaths[rel][1]:
                    print(f'  DIFF {r.split("origin/")[1]:26} {rel} ({h[:10]} vs owner {opaths[rel][1][:10]}) {p.replace('taming/','',1)[:100]}')

