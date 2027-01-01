#!/usr/bin/env python3
"""Generate runtime repro .cs files from the delivered OSS override.

delivered_repro.cs  = verbatim Row + ShakesOnEntry + Load..ParseLine excerpts
typed_fix_repro.cs  = same excerpts with only the 6 invalid generic-cast
                      expressions replaced by their typed equivalents
full_fix_repro.cs   = typed_fix_repro.cs + LoadColumns key = num.ToString()
"""
import re
from pathlib import Path

W = Path(r"C:\dgps4-a43\work\tam17_r2")
SRC = W / "owner_branch/taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs"
OUT = W / "runtime_repro"
OUT.mkdir(exist_ok=True)

src = SRC.read_text(encoding="utf-8").splitlines()

def block(sig_regex):
    st = next(i for i, l in enumerate(src) if re.search(sig_regex, l))
    # find matching closing brace by brace counting from first '{'
    depth = 0
    started = False
    for i in range(st, len(src)):
        for ch in src[i]:
            if ch == "{":
                depth += 1
                started = True
            elif ch == "}":
                depth -= 1
        if started and depth == 0:
            return "\n".join(src[st:i + 1])
    raise RuntimeError("no end for " + sig_regex)

row_src = block(r"private class Row :")

shakes = block(r"public static bool ShakesOnEntry\(")
load = block(r"private static Dictionary<string, Row> Load\(string file\)")
stage = block(r"private static Dictionary<string, Row> LoadStageFile\(string file\)")
cols = block(r"private static Dictionary<string, Row> LoadColumns\(string file\)")
makerow = block(r"private static Row MakeRow\(List<string> header, List<string> fields\)")
cell = block(r"private static string Cell\(List<string> f, int i\)")
parseline = block(r"private static List<string> ParseLine\(string line\)")

body_delivered = "\n\n".join([row_src, shakes, load, stage, cols, makerow, cell, parseline])

REPL = [
    ('((Dictionary<object, object>)(object)dictionary).TryGetValue((object)"0", out object value)',
     'dictionary.TryGetValue("0", out Row value)'),
    ('((List<object>)(object)list)[num] = value;', 'list[num] = value;'),
    ('int num3 = ((List<object>)(object)list).IndexOf((object)"Line");',
     'int num3 = list.IndexOf("Line");'),
    ('((Dictionary<object, object>)(object)dictionary)[(object)text4] = value3;',
     'dictionary[text4] = value3;'),
    ('((Dictionary<object, object>)(object)dictionary)[(object)key] = value2;',
     'dictionary[key] = value2;'),
    ('((Dictionary<object, object>)(object)row)[(object)text3] = value;',
     'row[text3] = value;'),
]
body_typed = body_delivered
for a, b in REPL:
    assert a in body_typed, a
    body_typed = body_typed.replace(a, b)

assert 'string key = num2.ToString();' in body_typed
body_full = body_typed.replace('string key = num2.ToString();', 'string key = num.ToString(); // agent-43 HYPOTHESIS fix: sequential non-blank row index')

HARNESS = r'''
#nullable disable
using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

Repro.Tests.Run();

namespace UnityEngine
{
    public class TextAsset { public string text; public TextAsset(string t) { text = t; } }
    public static class Resources
    {
        public static Dictionary<string, TextAsset> Assets = new Dictionary<string, TextAsset>();
        public static T Load<T>(string path) where T : class
        {
            if (Assets.TryGetValue(path, out TextAsset a)) return a as T;
            return null;
        }
    }
    public static class Debug { public static void LogWarning(object o) { Console.WriteLine("[warn] " + o); } }
}

namespace Repro
{
    public static class OpeningStageScript
    {
__BODY__
    }

    public static class Tests
    {
        static void Test(string name, Action a)
        {
            Console.Write(name + ": ");
            try { a(); }
            catch (Exception e) { Console.WriteLine("THREW " + e.GetType().FullName + ": " + e.Message); }
        }

        public static void Run()
        {
            UnityEngine.Resources.Assets["Dialogue/stage1_stage"] = new UnityEngine.TextAsset("Line,Effect,Say\n0,Arin:shake,Hello\n");
            UnityEngine.Resources.Assets["Dialogue/stage2"] = new UnityEngine.TextAsset("Line,Effect,Say\n0,Arin:shake,Hello\n1,Arin:shake,Two\n2,Jan:shake,Three\n");
            Test("A ShakesOnEntry(stage1, LoadStageFile path)", () => Console.WriteLine("result=" + OpeningStageScript.ShakesOnEntry("stage1", "Arin")));
            Test("B ShakesOnEntry(stage2, LoadColumns fallback)", () => Console.WriteLine("result=" + OpeningStageScript.ShakesOnEntry("stage2", "Arin")));
            Test("C ShakesOnEntry(missing)", () => Console.WriteLine("result=" + OpeningStageScript.ShakesOnEntry("missing", "Arin")));
            var flags = System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static;
            var lc = typeof(OpeningStageScript).GetMethod("LoadColumns", flags);
            var ls = typeof(OpeningStageScript).GetMethod("LoadStageFile", flags);
            Test("D LoadColumns(stage2, 3 data rows) keys", () => {
                var d = (System.Collections.IDictionary)lc.Invoke(null, new object[] { "stage2" });
                var keys = new List<string>();
                foreach (var k in d.Keys) keys.Add(k.ToString());
                keys.Sort();
                Console.WriteLine("keys=[" + string.Join(",", keys) + "] count=" + d.Count);
            });
            Test("E LoadStageFile(stage1, 1 data row) keys", () => {
                var d = (System.Collections.IDictionary)ls.Invoke(null, new object[] { "stage1" });
                var keys = new List<string>();
                foreach (var k in d.Keys) keys.Add(k.ToString());
                keys.Sort();
                Console.WriteLine("keys=[" + string.Join(",", keys) + "] count=" + d.Count);
            });
        }
    }
}
'''

for name, body in [("delivered_repro.cs", body_delivered),
                   ("typed_fix_repro.cs", body_typed),
                   ("full_fix_repro.cs", body_full)]:
    text = HARNESS.replace("__BODY__", body)
    (OUT / name).write_text(text, encoding="utf-8")
    print(name, len(text), "chars")
