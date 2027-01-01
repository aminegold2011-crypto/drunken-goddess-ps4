import sys

p = r'C:\dgps4-a14\work\p93\src_final\scripts\ps4\ci\build-ps4-full-package.sh'
s = open(p, encoding='utf-8', newline='').read()
nl = '\r\n' if '\r\n' in s else '\n'
old1 = "    printf 'extra_file_count=%s\\n' \"${#EXTRA_HOSTS[@]}\"" + nl
assert old1 in s, 'old1 not found'
s = s.replace(old1, '', 1)
old2 = 'emit("extra_asset_file_count", staging.get("extra_asset_file_count"))' + nl
assert old2 in s, 'old2 not found'
new2 = (
    old2
    + 'emit("extra_file_count", staging.get("extra_asset_file_count"))' + nl
    + 'emit("prepared_movies_manifest_sha256", next((e.get("sha256") for e in staging.get("extras", []) if e.get("path") == "assets/prepared_movies_manifest.json"), None))' + nl
)
s = s.replace(old2, new2, 1)
open(p, 'w', encoding='utf-8', newline='').write(s)
print('patched ok; newline=', 'CRLF' if nl == '\r\n' else 'LF')
