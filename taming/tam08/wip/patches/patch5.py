import pathlib

P = pathlib.Path(__import__("os").environ.get("TAM08_DEMO_FILE", r"C:\taming\combined\DemoShowcase.cs"))
s = P.read_text(encoding="utf-8")
old = """\tprivate Color Breathing(float t)
\t{
\t\tfloat wave = (Mathf.Sin(t * 3f) + 1f) * 0.5f;
\t\treturn WithAlpha(textColor, 0.35f + 0.65f * wave);
\t}
"""
new = """\tprivate Color Breathing(float t)
\t{
\t\t// IL keeps t*3 but the Mathf.Sin result was lost (@1803B1560);
\t\t// standard 0.5+0.5*sin pulse alpha is inferred and flagged in the report.
\t\tfloat wave = 0.5f + 0.5f * Mathf.Sin(t * 3f);
\t\treturn WithAlpha(textColor, wave);
\t}
"""
assert s.count(old) == 1
s = s.replace(old, new)
P.write_text(s, encoding="utf-8")
print("patched Breathing pulse", len(s))
