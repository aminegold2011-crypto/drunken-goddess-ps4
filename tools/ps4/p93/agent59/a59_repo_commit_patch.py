import sys
from pathlib import Path

p = Path(sys.argv[1])
t = p.read_text(encoding="utf-8")

old = 'TOOLCHAIN_SHA256="$(toolchain_meta_value openorbis_sha256 "${OPENORBIS_SHA256:-}")"\n'
assert t.count(old) == 1, t.count(old)
new = old + '''
REPO_COMMIT="${PS4_REPO_COMMIT:-}"
if [[ -z "$REPO_COMMIT" ]]; then
    REPO_COMMIT="$(git -C "$REPO_ROOT" rev-parse HEAD 2>/dev/null || true)"
fi
if [[ -z "$REPO_COMMIT" ]]; then
    REPO_COMMIT="unknown"
fi
if [[ "$REPO_COMMIT" != unknown && ! "$REPO_COMMIT" =~ ^[0-9a-f]{40}$ ]]; then
    printf '[ps4-full-package] ERROR: REPO_COMMIT must be a 40-char lowercase hex SHA (got %s)\\n' "$REPO_COMMIT" >&2
    exit 1
fi
'''
t = t.replace(old, new)

old2 = '''    --repo-commit "$(git -C "$REPO_ROOT" rev-parse HEAD 2>/dev/null || printf 'unknown')"
'''
assert t.count(old2) == 1, t.count(old2)
t = t.replace(old2, '''    --repo-commit "$REPO_COMMIT"
''')

old3 = "    printf 'reproduce_script=reproduce.sh\\n'\n"
assert t.count(old3) == 1, t.count(old3)
t = t.replace(old3, old3 + "    printf 'repo_commit=%s\\n' \"$REPO_COMMIT\"\n")

p.write_text(t, encoding="utf-8", newline="\n")
print("patched", p)
