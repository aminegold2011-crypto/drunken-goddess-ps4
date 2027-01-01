import sys
from pathlib import Path

script = Path(sys.argv[1])
text = script.read_text(encoding="utf-8")

old_count = '    printf \'extra_file_count=%s\\n\' "${#EXTRA_HOSTS[@]}"\n'
assert text.count(old_count) == 1, text.count(old_count)
new_count = '''    if [[ -s "$OUT_DIR/package-report.json" ]]; then
        extra_total="$("$PYTHON_BIN" - "$(native "$OUT_DIR/package-report.json")" <<'PY'
import json
import sys

report = json.load(open(sys.argv[1], encoding="utf-8"))
print((report.get("staging") or {}).get("extra_asset_file_count", 0))
PY
)"
    else
        extra_total="${#EXTRA_HOSTS[@]}"
    fi
    printf 'extra_file_count=%s\\n' "$extra_total"
'''
text = text.replace(old_count, new_count)

old_manifest = '    printf \'prepared_movies_manifest=%s\\n\' "${PREPARED_MANIFEST:-none}"\n'
assert text.count(old_manifest) == 1, text.count(old_manifest)
new_manifest = old_manifest + '''    if [[ -n "$PREPARED_MANIFEST" ]]; then
        printf 'prepared_movies_manifest_sha256=%s\\n' "$(sha256sum "$PREPARED_MANIFEST" | awk '{print $1}')"
    fi
'''
text = text.replace(old_manifest, new_manifest)

old_repro = '''if [[ -n "$PREPARED_MANIFEST" ]]; then
    REPRO_ARGS+=(--prepared-movies-manifest "$PREPARED_MANIFEST")
fi
'''
assert text.count(old_repro) == 1, text.count(old_repro)

script.write_text(text, encoding="utf-8", newline="\n")
print("patched", script)
