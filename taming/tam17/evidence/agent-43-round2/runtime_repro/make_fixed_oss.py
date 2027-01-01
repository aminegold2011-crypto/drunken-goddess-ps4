#!/usr/bin/env python3
"""Create agent-43 reviewed OSS candidate: typed generic operations + LoadColumns key."""
from pathlib import Path
import difflib, hashlib, json

W = Path(r"C:\dgps4-a43\work\tam17_r2")
src_p = W / "owner_branch/taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs"
text = src_p.read_text(encoding="utf-8")

def rep(a, b, count=1):
    global text
    n = text.count(a)
    assert n == count, (n, count, a[:80])
    text = text.replace(a, b)

# --- ApplyLayers
rep("\t\t\tobject value = null;\n\t\t\tint obj = 47;", "\t\t\tint obj = 47;")
rep(
 "if (array2.Length >= 2 && ((Dictionary<object, object>)(object)members).TryGetValue((object)array2[0], out value))",
 "if (array2.Length >= 2 && members.TryGetValue(array2[0], out GameObject target))")
rep("\t\t\t\t\tTransform transform = ((GameObject)value).transform;\n\t\t\t\t\tTransform transform2 = FindDeep(transform, array2[1]);",
    "\t\t\t\t\tTransform transform = target.transform;\n\t\t\t\t\tTransform transform2 = FindDeep(transform, array2[1]);")

# --- ApplyEffect
rep("\t\t\tobject value = null;\n\t\t\tstring text2 = default;", "\t\t\tstring text2 = default;")
rep("if (((Dictionary<object, object>)(object)members).TryGetValue((object)key, out value))",
    "if (members.TryGetValue(key, out GameObject target))")
rep("\t\t\t\t\t\tTransform transform = ((GameObject)value).transform;\n\t\t\t\t\t\tbool flag = (object)transform == null;",
    "\t\t\t\t\t\tTransform transform = target.transform;\n\t\t\t\t\t\tbool flag = (object)transform == null;")

# --- ShakesOnEntry
rep('if (dictionary != null && ((Dictionary<object, object>)(object)dictionary).TryGetValue((object)"0", out object value))',
    'if (dictionary != null && dictionary.TryGetValue("0", out Row value))')

# --- LoadStageFile
rep("((List<object>)(object)list)[num] = value;", "list[num] = value;")
rep('int num3 = ((List<object>)(object)list).IndexOf((object)"Line");', 'int num3 = list.IndexOf("Line");')
rep("((Dictionary<object, object>)(object)dictionary)[(object)text4] = value3;", "dictionary[text4] = value3;")

# --- LoadColumns: key + set_Item
rep('''\t\t\t\t\t\t\t\tstring key = num2.ToString();''',
    '''\t\t\t\t\t\t\t\t// HYPOTHESIS (agent-43): lifted IL passed stale local num2 (loc9) to ToString(),
\t\t\t\t\t\t\t\t// colliding row 1/2 on key "0" (3 rows -> keys 0,1 / count 2). num (loc8) is the
\t\t\t\t\t\t\t\t// sequential non-blank row index; keys 0,1,2 verified in runtime repro.
\t\t\t\t\t\t\t\tstring key = num.ToString();''')
rep("((Dictionary<object, object>)(object)dictionary)[(object)key] = value2;", "dictionary[key] = value2;")

# --- MakeRow
rep("((Dictionary<object, object>)(object)row)[(object)text3] = value;", "row[text3] = value;")

# --- Switch: bool boxed into object never equals null (IL: sway & on; ldc.i4 0; ceq; brtrue ret)
rep('''\t\t\tobject obj = sway & on;
\t\t\tif (obj == null)
\t\t\t{
\t\t\t\treturn;
\t\t\t}''',
    '''\t\t\t// HYPOTHESIS (agent-43): lifted IL boxed `sway & on` into an object local and tested
\t\t\t// it against 0/ceq (IL_005e-007e), which is the boolean guard `if (!(sway & on)) return;`.
\t\t\t// The delivered `object obj = sway & on; if (obj == null) return;` never returned
\t\t\t// (boxed bool is never null) and always started Sway even when sway == false.
\t\t\tif (!(sway & on))
\t\t\t{
\t\t\t\treturn;
\t\t\t}''')

out = W / "OpeningStageScript.fixed.cs"
out.write_text(text, encoding="utf-8")

diff = "".join(difflib.unified_diff(
    src_p.read_text(encoding="utf-8").splitlines(keepends=True),
    text.splitlines(keepends=True),
    fromfile="a/taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs",
    tofile="b/taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs"))
(W / "oss_typed_fix.patch").write_text(diff, encoding="utf-8")

print("fixed bytes", out.stat().st_size, "sha256", hashlib.sha256(out.read_bytes()).hexdigest())
print("remaining invalid generic casts:",
      text.count("(Dictionary<object, object>)(object)") + text.count("(List<object>)(object)"))
print("diff lines", len(diff.splitlines()))
