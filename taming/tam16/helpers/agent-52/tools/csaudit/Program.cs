using System.Text;
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

// csaudit - Roslyn syntax-level structural audit used by tam16 agent-52
// verification. It does NOT compile (compile happens through the canonical
// compile_real.py Roslyn harness); it inventories declarations and detects
// placeholder/empty/ILSpy-failure bodies so a candidate cannot pass by
// deleting or hollowing out members.

static class Program
{
    static readonly string[] MarkerStrings = { "//IL_", "NoteDecompilerIssue", "Method not found @" };
    static readonly string[] SuspiciousStrings = {
        "ILSpy could not decompile", "Error decompiling", "NotImplementedException",
        "TODO", "FIXME", "placeholder", "stub"
    };

    static string NormType(string s)
    {
        var sb = new StringBuilder();
        foreach (var ch in s) if (!char.IsWhiteSpace(ch)) sb.Append(ch);
        return sb.ToString();
    }

    static string ParamTypes(ParameterListSyntax pl)
    {
        if (pl == null) return "";
        return string.Join(",", pl.Parameters.Select(p => NormType(p.Type?.ToString() ?? "")));
    }

    static string TypeKey(SyntaxNode decl)
    {
        var names = new List<string>();
        for (var n = decl; n != null; n = n.Parent)
        {
            if (n is BaseNamespaceDeclarationSyntax ns)
            {
                names.Insert(0, ns.Name.ToString());
            }
            else if (n is TypeDeclarationSyntax td)
            {
                names.Insert(0, td.Identifier.ValueText);
            }
        }
        return string.Join(".", names);
    }

    static string MemberKey(SyntaxNode m)
    {
        string owner = m.Parent is TypeDeclarationSyntax pt ? TypeKey(pt) : "";
        switch (m)
        {
            case MethodDeclarationSyntax md:
                return owner + "::" + md.Identifier.ValueText + "(" + ParamTypes(md.ParameterList) + ")";
            case ConstructorDeclarationSyntax cd:
                return owner + "::.ctor(" + ParamTypes(cd.ParameterList) + ")";
            case PropertyDeclarationSyntax pd:
                return owner + "::" + pd.Identifier.ValueText;
            case FieldDeclarationSyntax fd:
                return owner + "::" + string.Join("|", fd.Declaration.Variables.Select(v => v.Identifier.ValueText));
            case EventFieldDeclarationSyntax ed:
                return owner + "::event:" + string.Join("|", ed.Declaration.Variables.Select(v => v.Identifier.ValueText));
            default:
                return owner + "::?" + m.Kind();
        }
    }

    static (string kind, int stmts, bool emptyLike, bool ilspyError, bool comments, bool markers, int line) DescribeMethod(SyntaxNode m)
    {
        SyntaxNode body = null;
        if (m is MethodDeclarationSyntax md) body = (SyntaxNode)md.Body ?? md.ExpressionBody;
        else if (m is ConstructorDeclarationSyntax cd) body = (SyntaxNode)cd.Body ?? cd.ExpressionBody;
        int stmts = -1;
        bool emptyLike = false;
        string kind = "no-body";
        if (m is MethodDeclarationSyntax m2 && m2.Body == null && m2.ExpressionBody == null) kind = "no-body";
        else if (m is ConstructorDeclarationSyntax c2 && c2.Body == null && c2.ExpressionBody == null) kind = "no-body";
        else if (body is BlockSyntax bs)
        {
            stmts = bs.Statements.Count;
            if (stmts == 0) { emptyLike = true; kind = "empty-body"; }
            else
            {
                var only = bs.Statements.Count == 1 ? bs.Statements[0] : null;
                if (only is ThrowStatementSyntax ts)
                {
                    emptyLike = true;
                    kind = "throw-only";
                }
            }
        }
        else if (body is ArrowExpressionClauseSyntax ae)
        {
            stmts = 1;
            var expr = ae.Expression;
            if (expr is ThrowExpressionSyntax te)
            {
                emptyLike = true;
                kind = "throw-expression";
            }
        }
        var text = body?.ToString() ?? "";
        var full = m.ToFullString();
        bool ilspyError = full.Contains("ILSpy could not decompile") || full.Contains("Error decompiling");
        bool comments = body != null && body.DescendantTrivia(descendIntoTrivia: true).Any(t => t.IsKind(SyntaxKind.SingleLineCommentTrivia) || t.IsKind(SyntaxKind.MultiLineCommentTrivia));
        bool markers = MarkerStrings.Any(s => text.Contains(s));
        int line = m.GetLocation().GetLineSpan().StartLinePosition.Line + 1;
        return (kind, stmts, emptyLike, ilspyError, comments, markers, line);
    }

    static Dictionary<string, object> Audit(string path)
    {
        string text = File.ReadAllText(path, Encoding.UTF8);
        var tree = CSharpSyntaxTree.ParseText(text, new CSharpParseOptions(LanguageVersion.Preview), path: path);
        var root = tree.GetRoot();
        var diags = tree.GetDiagnostics().Where(d => d.Severity == DiagnosticSeverity.Error).ToList();
        var parseErrors = diags.Select(d => new Dictionary<string, object> {
            ["id"] = d.Id,
            ["line"] = d.Location.GetLineSpan().StartLinePosition.Line + 1,
            ["col"] = d.Location.GetLineSpan().StartLinePosition.Character + 1,
            ["msg"] = d.GetMessage()
        }).ToList();

        var types = new List<string>();
        foreach (var t in root.DescendantNodes().OfType<BaseTypeDeclarationSyntax>())
            types.Add(TypeKey(t));
        types = types.Distinct().OrderBy(x => x).ToList();

        var methods = new List<string>();
        var ctors = new List<string>();
        var props = new List<string>();
        var fields = new List<string>();
        var emptyLike = new List<Dictionary<string, object>>();
        int methodsWithMarkers = 0;

        foreach (var m in root.DescendantNodes())
        {
            if (m is MethodDeclarationSyntax || m is ConstructorDeclarationSyntax)
            {
                bool isCtor = m is ConstructorDeclarationSyntax;
                string key = MemberKey(m);
                if (isCtor) ctors.Add(key); else methods.Add(key);
                var d = DescribeMethod(m);
                if (d.markers) methodsWithMarkers++;
                if (d.emptyLike)
                {
                    emptyLike.Add(new Dictionary<string, object> {
                        ["key"] = key,
                        ["type"] = m.Parent is TypeDeclarationSyntax pt ? TypeKey(pt) : "",
                        ["kind"] = d.kind,
                        ["statements"] = d.stmts,
                        ["ilspy_error"] = d.ilspyError,
                        ["has_comments"] = d.comments,
                        ["has_markers"] = d.markers,
                        ["line"] = d.line
                    });
                }
            }
            else if (m is PropertyDeclarationSyntax pd) props.Add(MemberKey(pd));
        }
        // Field keys: one entry per variable
        foreach (var fd in root.DescendantNodes().OfType<FieldDeclarationSyntax>())
        {
            string owner = fd.Parent is TypeDeclarationSyntax pt ? TypeKey(pt) : "";
            foreach (var v in fd.Declaration.Variables)
                fields.Add(owner + "::" + v.Identifier.ValueText);
        }
        // Indexer / event declarations recorded as properties/fields are not used by targets; counts kept via summary.

        // Preprocessor directives
        var pp = new Dictionary<string, int>();
        foreach (var tr in root.DescendantTrivia())
        {
            if (tr.IsKind(SyntaxKind.IfDirectiveTrivia)) pp["if"] = pp.GetValueOrDefault("if") + 1;
            else if (tr.IsKind(SyntaxKind.ElifDirectiveTrivia)) pp["elif"] = pp.GetValueOrDefault("elif") + 1;
            else if (tr.IsKind(SyntaxKind.DefineDirectiveTrivia)) pp["define"] = pp.GetValueOrDefault("define") + 1;
            else if (tr.IsKind(SyntaxKind.PragmaWarningDirectiveTrivia)) pp["pragma_warning"] = pp.GetValueOrDefault("pragma_warning") + 1;
            else if (tr.IsKind(SyntaxKind.ErrorDirectiveTrivia)) pp["error"] = pp.GetValueOrDefault("error") + 1;
        }

        // Suspicious tokens (line numbers + counts)
        var susp = new Dictionary<string, object>();
        var lines = text.Replace("\r\n", "\n").Split('\n');
        foreach (var tok in SuspiciousStrings)
        {
            var hitLines = new List<int>();
            for (int i = 0; i < lines.Length; i++)
                if (lines[i].Contains(tok, StringComparison.Ordinal)) hitLines.Add(i + 1);
            susp[tok] = new Dictionary<string, object> { ["count"] = hitLines.Count, ["lines"] = hitLines.Take(20).ToList() };
        }
        var hypLines = new List<int>();
        for (int i = 0; i < lines.Length; i++)
            if (lines[i].Contains("HYPOTHESIS", StringComparison.OrdinalIgnoreCase)) hypLines.Add(i + 1);

        var markerLineHits = new Dictionary<string, int>();
        foreach (var tok in MarkerStrings)
            markerLineHits[tok] = lines.Count(l => l.Contains(tok));

        int throwStmts = root.DescendantNodes().OfType<ThrowStatementSyntax>().Count()
            + root.DescendantNodes().OfType<ThrowExpressionSyntax>().Count();
        int returnNullDefault = root.DescendantNodes().OfType<ReturnStatementSyntax>()
            .Count(r => r.Expression is LiteralExpressionSyntax le && le.IsKind(SyntaxKind.NullLiteralExpression)
                     || r.Expression is DefaultExpressionSyntax
                     || r.Expression is LiteralExpressionSyntax ld && ld.IsKind(SyntaxKind.DefaultLiteralExpression));
        int returnStmts = root.DescendantNodes().OfType<ReturnStatementSyntax>().Count();

        return new Dictionary<string, object> {
            ["path"] = path,
            ["throw_statements"] = throwStmts,
            ["return_statements"] = returnStmts,
            ["return_null_or_default"] = returnNullDefault,
            ["bytes"] = new FileInfo(path).Length,
            ["lines"] = lines.Length,
            ["parse_errors"] = parseErrors,
            ["parse_error_count"] = parseErrors.Count,
            ["types"] = types,
            ["methods"] = methods.OrderBy(x => x).ToList(),
            ["constructors"] = ctors.OrderBy(x => x).ToList(),
            ["properties"] = props.OrderBy(x => x).ToList(),
            ["fields"] = fields.OrderBy(x => x).ToList(),
            ["empty_like_methods"] = emptyLike,
            ["methods_with_markers"] = methodsWithMarkers,
            ["markers"] = new Dictionary<string, object> {
                ["total"] = text.Split("//IL_").Length - 1 + text.Split("NoteDecompilerIssue").Length - 1 + text.Split("Method not found @").Length - 1,
                ["line_hits"] = markerLineHits
            },
            ["preprocessor"] = pp,
            ["suspicious_tokens"] = susp,
            ["hypothesis_lines"] = hypLines,
            ["hypothesis_count"] = hypLines.Count,
            ["summary"] = new Dictionary<string, object> {
                ["types"] = types.Count,
                ["methods"] = methods.Count,
                ["constructors"] = ctors.Count,
                ["properties"] = props.Count,
                ["fields"] = fields.Count,
                ["empty_like_methods"] = emptyLike.Count,
                ["methods_with_markers"] = methodsWithMarkers,
                ["parse_errors"] = parseErrors.Count
            }
        };
    }

    static int Main(string[] args)
    {
        var opts = new JsonSerializerOptions { WriteIndented = true };
        if (args.Length >= 2 && args[0] == "audit")
        {
            Console.WriteLine(JsonSerializer.Serialize(Audit(args[1]), opts));
            return 0;
        }
        if (args.Length >= 3 && args[0] == "--compare")
        {
            var a = Audit(args[1]);
            var b = Audit(args[2]);
            List<string> L(Dictionary<string, object> d, string k) => (List<string>)d[k];
            var aSet = new HashSet<string>(L(a, "types"));
            var bSet = new HashSet<string>(L(b, "types"));
            var am = new HashSet<string>(L(a, "methods"));
            var bm = new HashSet<string>(L(b, "methods"));
            var ac = new HashSet<string>(L(a, "constructors"));
            var bc = new HashSet<string>(L(b, "constructors"));
            var ap = new HashSet<string>(L(a, "properties"));
            var bp = new HashSet<string>(L(b, "properties"));
            var af = new HashSet<string>(L(a, "fields"));
            var bf = new HashSet<string>(L(b, "fields"));

            var baseEmpty = ((List<Dictionary<string, object>>)a["empty_like_methods"]).ToDictionary(x => (string)x["key"], x => x);
            var candEmpty = (List<Dictionary<string, object>>)b["empty_like_methods"];
            var candEmptyAnnotated = new List<Dictionary<string, object>>();
            foreach (var e in candEmpty)
            {
                var d = new Dictionary<string, object>(e);
                var key = (string)e["key"];
                bool present = baseEmpty.TryGetValue(key, out var be);
                d["base_present"] = present;
                d["base_empty"] = present;
                if (present)
                {
                    d["base_ilspy_error"] = be["ilspy_error"];
                    d["base_statements"] = be["statements"];
                    d["base_has_comments"] = be["has_comments"];
                    d["base_has_markers"] = be["has_markers"];
                    d["base_kind"] = be["kind"];
                }
                else
                {
                    d["base_ilspy_error"] = false;
                    d["base_statements"] = null;
                    d["base_has_comments"] = false;
                    d["base_has_markers"] = false;
                    d["base_kind"] = null;
                }
                candEmptyAnnotated.Add(d);
            }

            var result = new Dictionary<string, object> {
                ["base_path"] = args[1],
                ["candidate_path"] = args[2],
                ["base_summary"] = a["summary"],
                ["candidate_summary"] = b["summary"],
                ["base_markers"] = a["markers"],
                ["candidate_markers"] = b["markers"],
                ["candidate_parse_errors"] = b["parse_errors"],
                ["candidate_parse_error_count"] = b["parse_error_count"],
                ["types_missing_in_candidate"] = aSet.Except(bSet).OrderBy(x => x).ToList(),
                ["types_added_in_candidate"] = bSet.Except(aSet).OrderBy(x => x).ToList(),
                ["methods_missing_in_candidate"] = am.Except(bm).OrderBy(x => x).ToList(),
                ["methods_added_in_candidate"] = bm.Except(am).OrderBy(x => x).ToList(),
                ["constructors_missing_in_candidate"] = ac.Except(bc).OrderBy(x => x).ToList(),
                ["constructors_added_in_candidate"] = bc.Except(ac).OrderBy(x => x).ToList(),
                ["properties_missing_in_candidate"] = ap.Except(bp).OrderBy(x => x).ToList(),
                ["properties_added_in_candidate"] = bp.Except(ap).OrderBy(x => x).ToList(),
                ["fields_missing_in_candidate"] = af.Except(bf).OrderBy(x => x).ToList(),
                ["fields_added_in_candidate"] = bf.Except(af).OrderBy(x => x).ToList(),
                ["candidate_empty_like_methods"] = candEmptyAnnotated,
                ["base_empty_like_methods"] = a["empty_like_methods"],
                ["candidate_preprocessor"] = b["preprocessor"],
                ["candidate_suspicious_tokens"] = b["suspicious_tokens"],
                ["candidate_hypothesis_lines"] = b["hypothesis_lines"],
                ["candidate_hypothesis_count"] = b["hypothesis_count"],
                ["candidate_lines"] = b["lines"],
                ["base_lines"] = a["lines"],
                ["candidate_throw_statements"] = b["throw_statements"],
                ["base_throw_statements"] = a["throw_statements"],
                ["candidate_return_statements"] = b["return_statements"],
                ["base_return_statements"] = a["return_statements"],
                ["candidate_return_null_or_default"] = b["return_null_or_default"],
                ["base_return_null_or_default"] = a["return_null_or_default"]
            };
            Console.WriteLine(JsonSerializer.Serialize(result, opts));
            return 0;
        }
        Console.Error.WriteLine("usage: csaudit audit <file.cs> | csaudit --compare <base.cs> <candidate.cs>");
        return 2;
    }
}
