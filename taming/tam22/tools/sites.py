import re, sys
from pathlib import Path
p = Path(sys.argv[1])
lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
print("LINES", len(lines))
cur_method = "?"
for i, l in enumerate(lines):
    s = l.strip()
    if re.match(r"^(public|private|protected|internal|static|sealed|override|virtual|\[)", s) and "(" in s and ")" in s and "{" not in s and ";" not in s and not s.startswith("["):
        cur_method = s[:100]
    if "NoteDecompilerIssue" in s or "//IL_" in s or "Method not found" in s:
        print("%4d [%s] %s" % (i + 1, cur_method[:60], s[:150]))
