import subprocess, json
REPO = r"C:\dgps4-a45\repo"
def git_bytes(spec):
    return subprocess.run(["git", "-C", REPO, "cat-file", "blob", spec], capture_output=True).stdout
a = json.loads(git_bytes("5ad3c14a:data/gameplay/index.json"))
b = json.loads(git_bytes("2c594d427ecd8ce812937b0572227aa940326d69:data/gameplay/index.json"))
def walk(x, y, path=""):
    if type(x) != type(y):
        print("TYPE", path, type(x), type(y)); return
    if isinstance(x, dict):
        for k in sorted(set(x)|set(y)):
            if k not in x or k not in y:
                print("KEY", path+"/"+k, "only in", "src" if k in x else "cand")
            else:
                walk(x[k], y[k], path+"/"+k)
    elif isinstance(x, list):
        if len(x) != len(y):
            print("LEN", path, len(x), len(y)); return
        for i,(xi,yi) in enumerate(zip(x,y)):
            walk(xi, yi, f"{path}[{i}]")
    else:
        if x != y:
            sx, sy = str(x), str(y)
            print(f"DIFF {path}: {sx[:90]} -> {sy[:90]}")
walk(a, b)
