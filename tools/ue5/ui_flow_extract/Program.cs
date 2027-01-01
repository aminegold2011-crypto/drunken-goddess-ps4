using System.Security.Cryptography;
using System.Text;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Exports.Engine;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Kismet;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace UiFlowExtract;

/// <summary>
/// Wave-5 p10 UI/UMG flow extractor. Loads all shipped WidgetBlueprint
/// packages with CUE4Parse and dumps the Kismet bytecode AST of every
/// UFunction plus class/export metadata to an external raw dump directory.
/// Derived, compact artifacts are committed separately (no raw game data).
/// </summary>
internal static class Program
{
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";

    private static int Main(string[] args)
    {
        string paksDir = DefaultPaks;
        string outDir = null;
        string exePath = null;
        string mappingsPath = null;
        string gameName = DefaultGame;
        string filter = null;
        bool includeBlueprints = false;

        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i];
            string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException($"Missing value for {a}");
            switch (a)
            {
                case "--paks": paksDir = Path.GetFullPath(Next()); break;
                case "--out-dir": outDir = Path.GetFullPath(Next()); break;
                case "--exe": exePath = Path.GetFullPath(Next()); break;
                case "--mappings": mappingsPath = Path.GetFullPath(Next()); break;
                case "--game": gameName = Next(); break;
                case "--filter": filter = Next(); break;
                case "--include-blueprints": includeBlueprints = true; break;
                default:
                    Console.Error.WriteLine($"Unknown argument: {a}");
                    return 2;
            }
        }
        if (outDir == null)
        {
            Console.Error.WriteLine("--out-dir is required (external cache directory; never inside the repo)");
            return 2;
        }
        if (!Enum.TryParse<EGame>(gameName, true, out var game))
        {
            Console.Error.WriteLine($"Unknown --game '{gameName}'");
            return 2;
        }
        if (!Directory.Exists(paksDir))
        {
            Console.Error.WriteLine($"Paks directory not found: {paksDir}");
            return 2;
        }
        if (exePath == null)
        {
            var gameRoot = Directory.GetParent(Directory.GetParent(paksDir)?.FullName ?? paksDir)?.FullName ?? paksDir;
            exePath = Path.Combine(gameRoot, "Binaries", "Win64", "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe");
        }

        var logs = new List<string>();
        Log.Logger = new LoggerConfiguration()
            .MinimumLevel.Warning()
            .WriteTo.Console()
            .WriteTo.Sink(new CollectSink(logs))
            .CreateLogger();
        CUE4ParseLog.UseLogger(Log.Logger);

        string mappingPath;
        if (mappingsPath != null)
        {
            mappingPath = mappingsPath;
        }
        else
        {
            mappingPath = Path.Combine(Path.GetTempPath(), "dgps4_p10_ui_flow_extract.usmap");
            if (!File.Exists(mappingPath))
            {
                if (!File.Exists(exePath))
                {
                    Console.Error.WriteLine($"Shipping executable not found: {exePath}");
                    return 3;
                }
                if (!UsmapGenerator.Generate(exePath, mappingPath, EUsmapCompressionMethod.None) || !File.Exists(mappingPath))
                {
                    Console.Error.WriteLine("UsmapGenerator.Generate failed");
                    return 3;
                }
            }
        }

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingPath);
        provider.ReadScriptData = true;
        provider.Initialize();
        provider.Mount();

        Directory.CreateDirectory(outDir);
        var candidates = new List<(string Key, string Rel)>();
        foreach (var key in provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal))
        {
            string fileName = key.Substring(key.LastIndexOf('/') + 1);
            if (!fileName.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase)) continue;
            bool isWb = fileName.StartsWith("WB_", StringComparison.Ordinal) || fileName.StartsWith("WBP_", StringComparison.Ordinal);
            if (!isWb && !includeBlueprints) continue;
            string rel = key;
            int idx = rel.IndexOf("Content/", StringComparison.Ordinal);
            if (idx >= 0) rel = rel.Substring(idx + 8);
            if (filter != null && rel.IndexOf(filter, StringComparison.OrdinalIgnoreCase) < 0) continue;
            candidates.Add((key, rel));
        }
        candidates = candidates.OrderBy(c => c.Rel, StringComparer.Ordinal).ToList();

        int ok = 0, failed = 0, totalFunctions = 0, totalExpr = 0;
        foreach (var (key, rel) in candidates)
        {
            try
            {
                var pkg = provider.LoadPackage(key);
                var exports = pkg.GetExports().ToList();
                var doc = new JObject
                {
                    ["schema"] = "dgps4.ui_flow_raw/1",
                    ["file"] = rel,
                    ["package"] = SafeStr(() => pkg.Name),
                    ["exports"] = DumpExports(pkg, exports, ref totalFunctions, ref totalExpr),
                };
                string outPath = Path.Combine(outDir, rel + ".json");
                Directory.CreateDirectory(Path.GetDirectoryName(outPath)!);
                File.WriteAllText(outPath, doc.ToString(Formatting.None), new UTF8Encoding(false));
                ok++;
            }
            catch (Exception ex)
            {
                failed++;
                Console.Error.WriteLine($"[flow] ERROR {rel}: {ex.GetType().Name}: {ex.Message}");
            }
        }
        Console.WriteLine($"[flow] packages={candidates.Count} ok={ok} failed={failed} functions={totalFunctions} expressions={totalExpr} out={outDir}");
        return failed == 0 ? 0 : 1;
    }

    private static string SafeStr(Func<string> f)
    {
        try { return f(); } catch { return null; }
    }

    private static JArray DumpExports(IPackage pkg, List<UObject> exports, ref int totalFunctions, ref int totalExpr)
    {
        var arr = new JArray();
        for (int i = 0; i < exports.Count; i++)
        {
            var e = exports[i];
            var o = new JObject
            {
                ["index"] = i,
                ["name"] = SafeStr(() => e.Name),
                ["class"] = SafeStr(() => e.Class?.Name.Text),
                ["export_type"] = SafeStr(() => e.ExportType),
            };
            if (e is UFunction fn)
            {
                totalFunctions++;
                var bc = fn.ScriptBytecode;
                totalExpr += bc?.Length ?? 0;
                o["kind"] = "function";
                o["function_flags"] = SafeStr(() => fn.FunctionFlags.ToString());
                if (bc == null) { o["bytecode"] = null; }
                else { var bcArr = new JArray(); foreach (var ex in bc) bcArr.Add(ExprToJToken(ex)); o["bytecode"] = bcArr; }
                var super = SafeStr(() => fn.SuperStruct?.Name);
                if (super != null) o["super_struct"] = super;
            }
            else if (e is UStruct st)
            {
                o["kind"] = "struct";
                var super = SafeStr(() => st.SuperStruct?.Name);
                if (super != null) o["super_struct"] = super;
            }
            else
            {
                o["kind"] = "object";
                string cls = SafeStr(() => e.Class?.Name.Text) ?? "";
                if (cls == "WidgetNavigation" || cls == "WidgetTree")
                {
                    try
                    {
                        var props = new JObject();
                        if (e.Properties != null)
                        {
                            foreach (var p in e.Properties)
                            {
                                string pn = SafeStr(() => p.Name.Text) ?? "?";
                                if (cls == "WidgetTree" && pn != "RootWidget") continue;
                                props[pn] = DumpValue(p.Tag?.GenericValue, 0, exports);
                            }
                        }
                        o["properties"] = props;
                    }
                    catch (Exception ex)
                    {
                        o["properties_error"] = ex.GetType().Name + ": " + ex.Message;
                    }
                }
            }
            arr.Add(o);
        }
        return arr;
    }

    private static JToken ExprToJToken(KismetExpression e)
    {
        if (e == null) return JValue.CreateNull();
        var o = new JObject
        {
            ["Token"] = e.Token.ToString(),
            ["Off"] = e.StatementIndex,
        };
        foreach (var f in e.GetType().GetFields(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Instance))
        {
            if (f.Name == "StatementIndex") continue;
            object v;
            try { v = f.GetValue(e); } catch { continue; }
            o[f.Name] = ToToken(v);
        }
        return o;
    }

    private static JToken DumpValue(object v, int depth, List<UObject> exports)
    {
        if (v == null) return JValue.CreateNull();
        if (depth > 12) return new JValue("<deep>");
        if (v is FPropertyTagType ptt) return DumpValue(ptt.GenericValue, depth + 1, exports);
        if (v is FName fn) return new JValue(fn.Text);
        if (v is string s) return new JValue(s);
        if (v is bool b) return new JValue(b);
        if (v is byte by) return new JValue((int)by);
        if (v is sbyte sb) return new JValue((int)sb);
        if (v is short sh) return new JValue((int)sh);
        if (v is ushort us) return new JValue((int)us);
        if (v is int i) return new JValue(i);
        if (v is uint ui) return new JValue(ui);
        if (v is long l) return new JValue(l);
        if (v is ulong ul) return new JValue(ul);
        if (v is float f) return new JValue(f);
        if (v is double d) return new JValue(d);
        if (v is Enum en) return new JValue(en.ToString());
        if (v is FPackageIndex pi)
        {
            var o = new JObject();
            try
            {
                var ro = pi.ResolvedObject;
                if (ro != null)
                {
                    o["name"] = SafeStr(() => ro.Name.Text);
                    try { o["export_index"] = ro.ExportIndex; } catch { }
                }
            }
            catch { }
            try { o["index"] = pi.Index; } catch { }
            if (o["name"] == null && pi.IsExport)
            {
                int idx = pi.Index - 1;
                if (idx >= 0 && idx < exports.Count)
                {
                    o["name"] = SafeStr(() => exports[idx].Name);
                    o["export_index"] = idx;
                }
            }
            return o;
        }
        if (v is FStructFallback fb)
        {
            var o = new JObject();
            if (fb.Properties != null)
                foreach (var p in fb.Properties)
                    o[SafeStr(() => p.Name.Text) ?? "?"] = DumpValue(p.Tag?.GenericValue, depth + 1, exports);
            return o;
        }
        if (v is System.Collections.IEnumerable en2)
        {
            var a = new JArray();
            foreach (var x in en2) a.Add(DumpValue(x, depth + 1, exports));
            return a;
        }
        // Fallback: public fields
        var o2 = new JObject();
        try
        {
            foreach (var fi in v.GetType().GetFields(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Instance))
            {
                object fv;
                try { fv = fi.GetValue(v); } catch { continue; }
                o2[fi.Name] = DumpValue(fv, depth + 1, exports);
            }
            if (o2.Count > 0) return o2;
        }
        catch { }
        return new JValue(v.ToString());
    }

    private static JToken ToToken(object v)
    {
        if (v == null) return JValue.CreateNull();
        if (v is KismetExpression k) return ExprToJToken(k);
        if (v is KismetExpression[] arr)
        {
            var a = new JArray();
            foreach (var x in arr) a.Add(ExprToJToken(x));
            return a;
        }
        if (v is string || v is bool || v is int || v is uint || v is long || v is ulong || v is float || v is double || v is byte || v is short || v is ushort || v is Enum)
            return JToken.FromObject(v);
        try { return JToken.FromObject(v); }
        catch { return new JValue(v.ToString()); }
    }

    private sealed class CollectSink : ILogEventSink
    {
        private readonly List<string> _logs;
        public CollectSink(List<string> logs) { _logs = logs; }
        public void Emit(LogEvent logEvent) { _logs.Add(logEvent.RenderMessage()); }
    }
}
