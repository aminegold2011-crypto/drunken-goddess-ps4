import re, subprocess, collections
branches = subprocess.check_output(["git","for-each-ref","--format=%(refname:short)","refs/remotes/origin"], text=True).splitlines()
targets = [b for b in branches if re.search(r"/(help-)?(fix12|fix03|par03|par12|par04)$", b)]
headers_read = 0
within_dups = []
uses = collections.defaultdict(lambda: collections.defaultdict(list))
for b in targets:
    try:
        txt = subprocess.check_output(["git","show",f"{b}:src/gameplay/main_game_session.h"], text=True, stderr=subprocess.DEVNULL)
    except Exception:
        continue
    headers_read += 1
    head = txt.split("struct SessionContext")[0]
    local = collections.defaultdict(list)
    for name, val in re.findall(r"inline constexpr dg::core::EventType\s+(\w+)\s*=\s*(\d+)\s*;", head):
        local[int(val)].append(name)
        uses[int(val)][name].append(b)
    for val, names in local.items():
        if len(names) > 1:
            within_dups.append((b, val, names))
print("branches_matched", len(targets), "headers_read", headers_read)
print("within_branch_duplicate_ids", within_dups)
print("ids_1010_to_1023:")
for val in sorted(uses):
    if 1010 <= val <= 1023:
        names = {n: len(bs) for n, bs in uses[val].items()}
        print(" ", val, names)
print("branches_with_1022_1023:")
for b in targets:
    try:
        txt = subprocess.check_output(["git","show",f"{b}:src/gameplay/main_game_session.h"], text=True, stderr=subprocess.DEVNULL)
    except Exception:
        continue
    if "= 1022" in txt or "= 1023" in txt:
        found = re.findall(r"inline constexpr dg::core::EventType\s+(\w+)\s*=\s*(\d+)\s*;", txt)
        print(" ", b, [(n,v) for n,v in found if v in ("1022","1023")])
