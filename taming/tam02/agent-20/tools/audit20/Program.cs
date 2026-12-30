using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

class MemberInfo {
    public string key;
    public string kind;
    public int weight;
    public bool hasMarkers;
    public string snippet;
}

class TypeInfo {
    public List<string> members = new();
    public Dictionary<string, MemberInfo> byKey = new();
}

class Program {
    static int Weight(SyntaxNode body) {
        if (body == null) return 0;
        int w = 0;
        foreach (var n in body.DescendantNodesAndSelf()) {
            if (n is StatementSyntax && n is not BlockSyntax) w += 1;
            else if (n is InvocationExpressionSyntax) w += 1;
            else if (n is ThrowStatementSyntax) w += 2;
            else if (n is IfStatementSyntax || n is ForStatementSyntax || n is WhileStatementSyntax || n is DoStatementSyntax || n is CommonForEachStatementSyntax || n is SwitchStatementSyntax || n is TryStatementSyntax) w += 2;
        }
        return w;
    }

    static string Norm(string s) => (s ?? "").Replace("\r", " ").Replace("\n", " ").Trim();

    static Dictionary<string, TypeInfo> ParseTree(string text, out int parseErrors) {
        var tree = CSharpSyntaxTree.ParseText(text, new CSharpParseOptions(LanguageVersion.Latest));
        parseErrors = tree.GetDiagnostics().Count(d => d.Severity == DiagnosticSeverity.Error);
        var result = new Dictionary<string, TypeInfo>();
        foreach (var td in tree.GetRoot().DescendantNodes().OfType<TypeDeclarationSyntax>()) {
            var names = new List<string>();
            SyntaxNode p = td;
            while (p != null) {
                if (p is TypeDeclarationSyntax t) names.Insert(0, t.Identifier.Text);
                p = p.Parent;
            }
            string tname = string.Join(".", names);
            if (!result.TryGetValue(tname, out var ti)) { ti = new TypeInfo(); result[tname] = ti; }
            foreach (var m in td.Members) {
                if (m is MethodDeclarationSyntax md) {
                    int pc = md.ParameterList.Parameters.Count;
                    string k = $"M:{md.Identifier.Text}/{pc}";
                    string bodyText = Norm(md.Body?.ToString() ?? md.ExpressionBody?.ToString() ?? "");
                    var mi = new MemberInfo {
                        key = k, kind = "method",
                        weight = Weight((SyntaxNode)md.Body ?? md.ExpressionBody),
                        hasMarkers = bodyText.Contains("NoteDecompilerIssue") || bodyText.Contains("Method not found") || bodyText.Contains("NotImplementedException"),
                        snippet = bodyText.Length > 160 ? bodyText.Substring(0, 160) : bodyText
                    };
                    string kk = k; int idx = 1;
                    while (ti.byKey.ContainsKey(kk)) { idx++; kk = k + "#" + idx; }
                    mi.key = kk; ti.byKey[kk] = mi; ti.members.Add(kk);
                } else if (m is ConstructorDeclarationSyntax cd) {
                    int pc = cd.ParameterList.Parameters.Count;
                    string k = $"C:{pc}";
                    string bodyText = Norm(cd.Body?.ToString() ?? cd.ExpressionBody?.ToString() ?? "");
                    var mi = new MemberInfo {
                        key = k, kind = "ctor", weight = Weight((SyntaxNode)cd.Body ?? cd.ExpressionBody),
                        hasMarkers = bodyText.Contains("NoteDecompilerIssue") || bodyText.Contains("NotImplementedException"),
                        snippet = bodyText.Length > 160 ? bodyText.Substring(0, 160) : bodyText
                    };
                    string kk = k; int idx = 1;
                    while (ti.byKey.ContainsKey(kk)) { idx++; kk = k + "#" + idx; }
                    mi.key = kk; ti.byKey[kk] = mi; ti.members.Add(kk);
                } else if (m is PropertyDeclarationSyntax pd) {
                    string k = $"P:{pd.Identifier.Text}";
                    string bodyText = Norm((pd.AccessorList?.ToString() ?? "") + (pd.ExpressionBody?.ToString() ?? ""));
                    var mi = new MemberInfo {
                        key = k, kind = "property",
                        weight = Weight(pd.ExpressionBody) + Weight(pd.AccessorList),
                        hasMarkers = bodyText.Contains("NoteDecompilerIssue") || bodyText.Contains("NotImplementedException"),
                        snippet = bodyText.Length > 160 ? bodyText.Substring(0, 160) : bodyText
                    };
                    string kk = k; int idx = 1;
                    while (ti.byKey.ContainsKey(kk)) { idx++; kk = k + "#" + idx; }
                    mi.key = kk; ti.byKey[kk] = mi; ti.members.Add(kk);
                } else if (m is FieldDeclarationSyntax fd) {
                    foreach (var v in fd.Declaration.Variables) {
                        string k = $"F:{v.Identifier.Text}";
                        var mi = new MemberInfo { key = k, kind = "field", weight = 0, snippet = Norm(fd.ToString()) };
                        string kk = k; int idx = 1;
                        while (ti.byKey.ContainsKey(kk)) { idx++; kk = k + "#" + idx; }
                        mi.key = kk; ti.byKey[kk] = mi; ti.members.Add(kk);
                    }
                }
            }
        }
        return result;
    }

    static int Main(string[] args) {
        if (args.Length < 4) {
            Console.Error.WriteLine("usage: audit20 <overrideRoot> <refRoot> <relativeListFile> <outJson>");
            return 2;
        }
        string root = args[0], refRoot = args[1], listFile = args[2], outJson = args[3];
        var files = File.ReadAllLines(listFile).Select(l => l.Trim()).Where(l => l.Length > 0).ToList();
        var report = new List<object>();
        int flagged = 0;
        foreach (var rel in files) {
            string op = Path.Combine(root, rel.Replace('/', Path.DirectorySeparatorChar));
            string rp = Path.Combine(refRoot, rel.Replace('/', Path.DirectorySeparatorChar));
            string otext = File.ReadAllText(op);
            string rtext = File.Exists(rp) ? File.ReadAllText(rp) : "";
            var ot = ParseTree(otext, out int operr);
            var rt = ParseTree(rtext, out int rperr);
            var missingMembers = new List<string>();
            var gutted = new List<object>();
            var stubs = new List<object>();
            var pairs = new List<object>();
            int ototal = 0, rtotal = 0;
            foreach (var kv in ot) {
                var ti = kv.Value;
                foreach (var mi in ti.byKey.Values) {
                    ototal++;
                    MemberInfo rm = null;
                    if (rt.TryGetValue(kv.Key, out var rti)) rti.byKey.TryGetValue(mi.key, out rm);
                    if (rm != null) rtotal++;
                    if (mi.kind != "field" && mi.weight <= 2 && (mi.snippet == "" || mi.snippet.StartsWith("{") || mi.snippet.StartsWith("=>") || mi.snippet.Contains("return"))) {
                        stubs.Add(new { type = kv.Key, member = mi.key, weight = mi.weight, snippet = mi.snippet });
                    }
                    if (rm != null && mi.kind != "field" && mi.weight <= 2 && rm.weight >= 8) {
                        gutted.Add(new { type = kv.Key, member = mi.key, overrideWeight = mi.weight, refWeight = rm.weight, refSnippet = rm.snippet });
                    }
                    if (rm != null && mi.kind != "field") {
                        pairs.Add(new { type = kv.Key, member = mi.key, ow = mi.weight, rw = rm.weight, osnip = mi.snippet, rsnip = rm.snippet });
                    }
                }
                if (rt.TryGetValue(kv.Key, out var rt2)) {
                    foreach (var rk in rt2.byKey.Keys) if (!ti.byKey.ContainsKey(rk)) missingMembers.Add(kv.Key + "::" + rk);
                }
            }
            var extraTypes = ot.Keys.Where(t => !rt.ContainsKey(t)).ToList();
            var missingTypes = rt.Keys.Where(t => !ot.ContainsKey(t)).ToList();
            bool isFlag = gutted.Count > 0 || missingMembers.Count > 0 || extraTypes.Count > 0 || missingTypes.Count > 0;
            if (isFlag) flagged++;
            report.Add(new {
                path = rel, parseErrors = operr, refParseErrors = rperr,
                types = ot.Count, members = ototal, refMembers = rtotal,
                missingTypes, extraTypes, missingMembers, gutted, stubCount = stubs.Count,
                stubs = stubs.Take(12), pairs
            });
        }
        File.WriteAllText(outJson, JsonSerializer.Serialize(new { files = files.Count, flagged, results = report },
            new JsonSerializerOptions { WriteIndented = true }));
        Console.WriteLine(JsonSerializer.Serialize(new { files = files.Count, flagged }));
        return 0;
    }
}
