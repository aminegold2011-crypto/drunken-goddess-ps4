import pathlib

P = pathlib.Path(__import__("os").environ.get("TAM08_DEMO_FILE", r"C:\taming\combined\DemoShowcase.cs"))
s = P.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (s.count(old), old[:80])
    s = s.replace(old, new)

# 1. Fade.MoveNext null guard: Cpp2IL rendered throw as 'return (byte)(int)ex != 0'
rep("""\t\t\tIL_021b:
\t\t\tNullReferenceException ex = new NullReferenceException();
\t\t\treturn (byte)(int)ex != 0;
""", """\t\t\tIL_021b:
\t\t\tthrow new NullReferenceException();
""")

# 2. PlayRoutine IDisposable.Dispose / _003C_003Em__Finally1: mangled enumerator pointer casts
rep("""\t\t[DebuggerHidden]
\t\tunsafe void IDisposable.Dispose()
\t\t{
\t\t\tif (_003C_003E1__state != -3)
\t\t\t{
\t\t\t\tobject obj = _003C_003E1__state + -7;
\t\t\t\tif ((nint)obj > 2)
\t\t\t\t{
\t\t\t\t\treturn;
\t\t\t\t}
\t\t\t}
\t\t\t_ = 4294967295L;
\t\t\tobject obj2 = default;
\t\t\tList<(List<Slide>, Color)>.Enumerator enumerator = (List<(List<Slide>, Color)>.Enumerator)(obj2 + 56);
\t\t\t((List<(List<Slide>, Color)>.Enumerator*)enumerator)->Dispose();
\t\t}
""", """\t\t[DebuggerHidden]
\t\tvoid IDisposable.Dispose()
\t\t{
\t\t\t_003C_003E7__wrap2.Dispose();
\t\t}
""")
rep("""\t\tprivate unsafe void _003C_003Em__Finally1()
\t\t{
\t\t\t_003C_003E1__state = -1;
\t\t\tList<(List<Slide>, Color)>.Enumerator enumerator = (List<(List<Slide>, Color)>.Enumerator)(this + 56);
\t\t\t((List<(List<Slide>, Color)>.Enumerator*)enumerator)->Dispose();
\t\t}
""", """\t\tprivate void _003C_003Em__Finally1()
\t\t{
\t\t\t_003C_003E1__state = -1;
\t\t\t_003C_003E7__wrap2.Dispose();
\t\t}
""")

# 3. ScaleLine MoveNext: clean reconstruction (smoothstep + Lerp on X axis of the chapter line)
start = s.index("\t\tprivate unsafe bool MoveNext()\n\t\t{\n\t\t\tif (_003C_003E1__state == 0)")
end = s.index("\t\tbool IEnumerator.MoveNext()", start)
new_move = """\t\tprivate bool MoveNext()
\t\t{
\t\t\tif (_003C_003E1__state == 0)
\t\t\t{
\t\t\t\t_003C_003E1__state = -1;
\t\t\t\t_003Ct_003E5__2 = 0f;
\t\t\t}
\t\t\telse
\t\t\t{
\t\t\t\tif (_003C_003E1__state != 1)
\t\t\t\t{
\t\t\t\t\treturn false;
\t\t\t\t}
\t\t\t\t_003C_003E1__state = -1;
\t\t\t\t_003Ct_003E5__2 += Time.unscaledDeltaTime;
\t\t\t}
\t\t\tif (seconds > _003Ct_003E5__2)
\t\t\t{
\t\t\t\tfloat num = Mathf.Clamp01(_003Ct_003E5__2 / seconds);
\t\t\t\tfloat num2 = num * -2f;
\t\t\t\tfloat num3 = num * 3f;
\t\t\t\tfloat num4 = num2 * num;
\t\t\t\tfloat num5 = num3 * num;
\t\t\t\tfloat num6 = num4 * num;
\t\t\t\tfloat num7 = num6 + num5;
\t\t\t\tfloat num8 = 1f - num7;
\t\t\t\tfloat num9 = Mathf.Clamp01(num8 * from + num7 * to);
\t\t\t\tif (line == null)
\t\t\t\t{
\t\t\t\t\tthrow new NullReferenceException();
\t\t\t\t}
\t\t\t\tline.localScale = new Vector3(num9, 1f, 1f);
\t\t\t\t_003C_003E2__current = null;
\t\t\t\t_003C_003E1__state = 1;
\t\t\t\treturn true;
\t\t\t}
\t\t\tif (line == null)
\t\t\t{
\t\t\t\tthrow new NullReferenceException();
\t\t\t}
\t\t\tline.localScale = new Vector3(to, 1f, 1f);
\t\t\treturn false;
\t\t}

"""
s = s[:start] + new_move + s[end:]

P.write_text(s, encoding="utf-8", newline="\n")
print("ok", len(s))
