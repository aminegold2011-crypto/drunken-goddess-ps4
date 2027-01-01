import hashlib
import json
import pathlib
import re

tpl = pathlib.Path(r"C:\dgps4-a12\work\fix10_agent12\live_ini_a33.ini").read_bytes()
live = tpl.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
src = pathlib.Path(
    r"C:\dgps4-a12\work\fix10_a12_owner\src\save\src\bcs_settings_ini.cpp"
).read_text(encoding="utf-8")
m = re.search(r"kFreshBcsGameUserSettingsIniLines\[\] = \{(.*?)\n\};", src, re.S)
lines = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))
out = "".join(line + "\r\n" for line in lines).encode("utf-8")
key_lines = sum(
    1 for line in out.split(b"\r\n") if b"=" in line and not line.startswith(b";")
)
doc = {
    "schema": "dgps4.fix10.agent12.ini-template-check/1",
    "source_file": "src/save/src/bcs_settings_ini.cpp@5f5762fb",
    "template_lines": len(lines),
    "template_bytes": len(out),
    "template_sha256": hashlib.sha256(out).hexdigest(),
    "live_original_source": "origin/agent-33/help-fix10:reports/evidence/fix10/agent33/GameUserSettings.original_live_270902ab.ini (LF normalized in git)",
    "live_crlf_bytes": len(live),
    "live_crlf_sha256": hashlib.sha256(live).hexdigest(),
    "live_lines": live.count(b"\r\n"),
    "byte_identical": out == live,
    "sections": len(re.findall(rb"^\[", out, re.M)),
    "key_lines": key_lines,
}
out_path = pathlib.Path(
    r"C:\dgps4-a12\repo\reports\evidence\fix10\agent12\ini_template_check.json"
)
out_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
print(json.dumps(doc, indent=1))
