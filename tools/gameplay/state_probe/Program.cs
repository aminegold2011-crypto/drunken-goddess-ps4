using System.Collections;
using System.Globalization;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Exports.Engine;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Kismet;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.Core.Misc;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace StateProbe;

/// <summary>
/// b05 cooked Blueprint probe: decodes selected /Game/Bacchus gameplay and UI
/// packages with CUE4Parse, emitting Blueprint class/CDO properties, widget-tree
/// nodes, function metadata and a reflection-based Kismet bytecode disassembly.
/// Derived metadata only; no raw package bytes are written.
/// </summary>
internal static class Program
{
    private const string Schema = "dgps4.state_probe/1";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";
    private const string ProjectPrefix = "PUKEY_GODDESS_SHOT_TRICK/";
    private const int MaxDepth = 7;
    private const int MaxArrayItems = 64;
    private const int MaxStringLength = 500;

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help"))
        {
            PrintUsage();
            return 0;
        }

        string paksDir = DefaultPaks;
        string outPath = Path.Combine("analysis", "gameplay", "state_probe.json");
        string exePath = null;
        string mappingsPath = null;
        string gameName = DefaultGame;
        string assetSpec = "";
        string dumpMappings = null;
        string scanRefs = null;
        bool includeKismet = true;

        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i];
            string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException($"Missing value for {a}");
            switch (a)
            {
                case "--paks": paksDir = Path.GetFullPath(Next()); break;
                case "--out": outPath = Path.GetFullPath(Next()); break;
                case "--exe": exePath = Path.GetFullPath(Next()); break;
                case "--mappings": mappingsPath = Path.GetFullPath(Next()); break;
                case "--game": gameName = Next(); break;
                case "--assets": assetSpec = Next(); break;
                case "--dump-mappings": dumpMappings = Next(); break;
                case "--scan-refs": scanRefs = Next(); break;
                case "--no-kismet": includeKismet = false; break;
                default:
                    Console.Error.WriteLine($"Unknown argument: {a}");
                    PrintUsage();
                    return 2;
            }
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

        string mappingSource;
        string mappingInfoPath;
        if (mappingsPath != null)
        {
            if (!File.Exists(mappingsPath)) { Console.Error.WriteLine($"Mapping file not found: {mappingsPath}"); return 2; }
            mappingSource = "provided";
            mappingInfoPath = mappingsPath;
        }
        else
        {
            if (!File.Exists(exePath)) { Console.Error.WriteLine($"Shipping executable not found: {exePath}"); return 2; }
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_b05_state_probe.usmap");
            if (!File.Exists(mappingInfoPath))
            {
                var msw = System.Diagnostics.Stopwatch.StartNew();
                bool generated = UsmapGenerator.Generate(exePath, mappingInfoPath, EUsmapCompressionMethod.None);
                msw.Stop();
                if (!generated || !File.Exists(mappingInfoPath))
                {
                    Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                    return 3;
                }
                Console.WriteLine($"[state-probe] generated usmap in {msw.Elapsed.TotalSeconds:F1}s");
            }
            mappingSource = "generated_from_shipping_executable";
        }
        var mappingBytes = File.ReadAllBytes(mappingInfoPath);
        var mappingSha = Sha256Hex(mappingBytes);

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingInfoPath);
        provider.ReadScriptData = true;
        provider.Initialize();
        provider.Mount();

        if (!string.IsNullOrEmpty(dumpMappings))
        {
            return DumpMappings(provider, dumpMappings);
        }

        var relToKey = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var key in provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal))
            relToKey.TryAdd(RelPath(key), key);

        if (!string.IsNullOrEmpty(scanRefs))
        {
            return ScanRefs(provider, relToKey, scanRefs, outPath);
        }

        List<string> requested;
        if (!string.IsNullOrWhiteSpace(assetSpec))
        {
            requested = assetSpec.StartsWith("@", StringComparison.Ordinal)
                ? File.ReadAllLines(assetSpec.Substring(1)).Select(l => l.Trim()).Where(l => l.Length > 0 && !l.StartsWith("#")).ToList()
                : assetSpec.Split(new[] { ';', ',' }, StringSplitOptions.RemoveEmptyEntries).Select(s => s.Trim()).ToList();
        }
        else
        {
            requested = relToKey.Keys
                .Where(r => r.StartsWith("Bacchus/Gameplay/MainGame/State/", StringComparison.OrdinalIgnoreCase)
                            || r.StartsWith("Bacchus/Gameplay/System/", StringComparison.OrdinalIgnoreCase)
                            || r.StartsWith("Bacchus/Art/UI/", StringComparison.OrdinalIgnoreCase))
                .OrderBy(r => r, StringComparer.Ordinal)
                .ToList();
        }

        var assetsOut = new List<Dictionary<string, object>>();
        int failures = 0;
        foreach (var rawRel in requested)
        {
            string rel = rawRel.Replace('\\', '/').TrimStart('/');
            if (rel.StartsWith("Game/", StringComparison.OrdinalIgnoreCase)) rel = rel.Substring("Game/".Length);
            if (!relToKey.TryGetValue(rel, out var key))
            {
                failures++;
                assetsOut.Add(new Dictionary<string, object> { ["file"] = rel, ["error"] = "package not found" });
                Console.Error.WriteLine($"[state-probe] NOT FOUND {rel}");
                continue;
            }
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var entry = DumpAsset(provider, key, rel, includeKismet);
            sw.Stop();
            assetsOut.Add(entry);
            if (entry.ContainsKey("error"))
            {
                failures++;
                Console.Error.WriteLine($"[state-probe] ERROR {rel}: {entry["error"]}");
            }
            else
            {
                Console.WriteLine($"[state-probe] {rel}: exports={entry.GetValueOrDefault("export_count", 0)} functions={entry.GetValueOrDefault("function_count", 0)} widgets={entry.GetValueOrDefault("widget_count", 0)} {sw.ElapsedMilliseconds}ms");
            }
        }

        var manifest = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["tool"] = "tools/gameplay/state_probe",
            ["cue4parse_version"] = "1.2.2.202612",
            ["engine"] = new Dictionary<string, object> { ["egame"] = game.ToString() },
            ["mappings"] = new Dictionary<string, object>
            {
                ["source"] = mappingSource,
                ["usmap_bytes"] = mappingBytes.Length,
                ["usmap_sha256"] = mappingSha,
                ["committed"] = false,
            },
            ["requested_count"] = requested.Count,
            ["loaded_count"] = assetsOut.Count(a => !a.ContainsKey("error")),
            ["failed_count"] = failures,
            ["assets"] = assetsOut,
        };
        var json = JsonConvert.SerializeObject(manifest, Formatting.Indented);
        var outDir = Path.GetDirectoryName(outPath);
        if (!string.IsNullOrEmpty(outDir)) Directory.CreateDirectory(outDir);
        File.WriteAllText(outPath, json, new UTF8Encoding(false));
        Console.WriteLine($"[state-probe] loaded={assetsOut.Count - failures} failed={failures} wrote {outPath} ({json.Length} chars, sha256={Sha256Hex(Encoding.UTF8.GetBytes(json))})");
        return failures == 0 ? 0 : 1;
    }

    private static int DumpMappings(DefaultFileProvider provider, string pattern)
    {
        var rx = new System.Text.RegularExpressions.Regex(pattern, System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        var mappings = provider.MappingsForGame;
        Console.WriteLine($"# mappings types={mappings.Types.Count} enums={mappings.Enums.Count} filter={pattern}");
        foreach (var kv in mappings.Types.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            if (!rx.IsMatch(kv.Key)) continue;
            var st = kv.Value;
            Console.WriteLine($"CLASS {kv.Key} : {st.SuperType} ({st.PropertyCount} props incl. super)");
            foreach (var p in st.Properties.OrderBy(p => p.Key))
            {
                var pt = p.Value.MappingType;
                var desc = pt.Type + (pt.StructType != null ? $"<{pt.StructType}>" : "") + (pt.EnumName != null ? $" enum={pt.EnumName}" : "") + (pt.InnerType != null ? $" inner={pt.InnerType.Type}" : "") + (pt.ValueType != null ? $" value={pt.ValueType.Type}" : "");
                Console.WriteLine($"  {p.Value.Index,4} {p.Value.Name} : {desc}");
            }
        }
        // Enums is a dictionary whose value type is discovered by reflection (name -> values)
        foreach (var kv in mappings.Enums.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            if (!rx.IsMatch(kv.Key)) continue;
            Console.WriteLine($"ENUM {kv.Key}");
            if (kv.Value is IDictionary dict)
            {
                foreach (DictionaryEntry de in dict) Console.WriteLine($"  {de.Key} = {de.Value}");
            }
            else
            {
                foreach (var f in kv.Value.GetType().GetFields(BindingFlags.Public | BindingFlags.Instance))
                    Console.WriteLine($"  {f.Name} = {f.GetValue(kv.Value)}");
                foreach (var p in kv.Value.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance))
                {
                    if (p.GetIndexParameters().Length > 0) continue;
                    var v = p.GetValue(kv.Value);
                    if (v is IDictionary d2) { foreach (DictionaryEntry de in d2) Console.WriteLine($"  {de.Key} = {de.Value}"); }
                    else Console.WriteLine($"  {p.Name} = {v}");
                }
            }
        }
        return 0;
    }

    /// <summary>
    /// b16: package-wide reference scan. Loads every Bacchus *.uasset/*.umap package
    /// and checks its NameMap (plus best-effort import/export names) against a regex;
    /// emits only matching package paths and symbol names (derived metadata, no raw bytes).
    /// </summary>
    private static int ScanRefs(DefaultFileProvider provider, Dictionary<string, string> relToKey, string pattern, string outPath)
    {
        Regex rx;
        try { rx = new Regex(pattern, RegexOptions.IgnoreCase | RegexOptions.Compiled); }
        catch (Exception ex) { Console.Error.WriteLine($"Invalid --scan-refs regex: {ex.Message}"); return 2; }
        var keys = relToKey.Keys
            .Where(k => k.StartsWith("Bacchus/", StringComparison.OrdinalIgnoreCase)
                        && (k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase) || k.EndsWith(".umap", StringComparison.OrdinalIgnoreCase)))
            .OrderBy(k => k, StringComparer.Ordinal).ToList();
        var results = new List<Dictionary<string, object>>();
        int scanned = 0, failed = 0;
        var errors = new List<string>();
        foreach (var rel in keys)
        {
            try
            {
                var pkg = provider.LoadPackage(relToKey[rel]);
                var names = pkg.NameMap.Select(n => Safe(() => n.Name) ?? Safe(() => n.ToString()) ?? "").Where(s => s.Length > 0).ToList();
                var matchedNames = names.Where(n => rx.IsMatch(n)).Distinct(StringComparer.Ordinal).Take(60).ToList();
                var matchedImports = new List<string>();
                var matchedExports = new List<string>();
                if (matchedNames.Count > 0)
                {
                    try
                    {
                        var importMapProp = pkg.GetType().GetProperty("ImportMap");
                        var importMap = importMapProp?.GetValue(pkg) as IEnumerable;
                        if (importMap != null)
                        {
                            foreach (var imp in importMap)
                            {
                                if (imp == null) continue;
                                var it = imp.GetType();
                                string cn = Safe(() => ((FName)it.GetProperty("ClassName")?.GetValue(imp)).Text);
                                string cp = Safe(() => ((FName)it.GetProperty("ClassPackage")?.GetValue(imp)).Text);
                                string on = Safe(() => ((FName)it.GetProperty("Name")?.GetValue(imp)).Text);
                                string joined = $"{cp}.{cn}:{on}";
                                if (rx.IsMatch(cn ?? "") || rx.IsMatch(on ?? "") || rx.IsMatch(joined))
                                    matchedImports.Add(joined);
                            }
                        }
                    }
                    catch { }
                    try
                    {
                        foreach (var e in pkg.GetExports())
                        {
                            string en = e.Name;
                            if (rx.IsMatch(en ?? "")) matchedExports.Add(en);
                        }
                    }
                    catch { }
                    results.Add(new Dictionary<string, object>
                    {
                        ["file"] = rel,
                        ["matched_names"] = matchedNames,
                        ["matched_imports"] = matchedImports.Distinct(StringComparer.Ordinal).Take(40).ToList(),
                        ["matched_exports"] = matchedExports.Distinct(StringComparer.Ordinal).Take(40).ToList(),
                    });
                }
            }
            catch (Exception ex)
            {
                failed++;
                if (errors.Count < 40) errors.Add(rel + ": " + ex.GetType().Name + ": " + ex.Message);
            }
            scanned++;
            if (scanned % 200 == 0) Console.WriteLine($"[scan-refs] {scanned}/{keys.Count} scanned, {results.Count} matching packages, {failed} failed");
        }
        var outDoc = new Dictionary<string, object>
        {
            ["schema"] = "dgps4.scan_refs/1",
            ["pattern"] = pattern,
            ["packages_scanned"] = scanned,
            ["packages_failed"] = failed,
            ["matching_packages"] = results.Count,
            ["errors"] = errors,
            ["matches"] = results,
        };
        File.WriteAllText(outPath, JsonConvert.SerializeObject(outDoc, Formatting.Indented));
        Console.WriteLine($"[scan-refs] done: scanned={scanned} failed={failed} matching={results.Count} -> {outPath}");
        return 0;
    }

    private static Dictionary<string, object> DumpAsset(DefaultFileProvider provider, string key, string rel, bool includeKismet)
    {
        var result = new Dictionary<string, object> { ["file"] = rel, ["asset_path"] = "/Game/" + rel };
        try
        {
            var pkg = provider.LoadPackage(key);
            result["package"] = pkg.Name;
            result["flags"] = pkg.Summary.PackageFlags.ToString();
            result["name_count"] = pkg.NameMap.Length;
            result["import_count"] = pkg.ImportMapLength;
            result["export_count"] = pkg.ExportMapLength;
            result["names"] = pkg.NameMap.Select(n => Safe(() => n.Name) ?? Safe(() => n.ToString()) ?? "").Where(s => s.Length > 0).ToList();

            var imports = new List<Dictionary<string, object>>();
            var importMapProp = pkg.GetType().GetProperty("ImportMap");
            var importMap = importMapProp?.GetValue(pkg) as IEnumerable;
            if (importMap != null)
            {
                int idx = 0;
                foreach (var imp in importMap)
                {
                    if (imp == null) { idx++; continue; }
                    var it = imp.GetType();
                    string ClassPackageText(object o) { try { var v = it.GetProperty("ClassPackage")?.GetValue(o); return v == null ? null : Safe(() => ((FName)v).Text); } catch { return null; } }
                    string NameText(object o) { try { var v = it.GetProperty("Name")?.GetValue(o); return v == null ? null : Safe(() => ((FName)v).Text); } catch { return null; } }
                    var entry = new Dictionary<string, object> { ["index"] = idx };
                    try
                    {
                        var cn = it.GetProperty("ClassName")?.GetValue(imp);
                        entry["class_name"] = cn == null ? null : Safe(() => ((FName)cn).Text) ?? Safe(() => cn.ToString());
                        entry["class_package"] = ClassPackageText(imp);
                        entry["object_name"] = NameText(imp);
                        var oi = it.GetProperty("OuterIndex")?.GetValue(imp);
                        if (oi != null) entry["outer_index"] = Safe(() => oi.GetType().GetProperty("Index")?.GetValue(oi));
                    }
                    catch { entry["error"] = "unreadable"; }
                    imports.Add(entry);
                    idx++;
                }
            }
            result["imports"] = imports;

            var allExports = pkg.GetExports().ToList();
            var exportsOut = new List<Dictionary<string, object>>();
            int functionCount = 0;
            int widgetCount = 0;
            for (int i = 0; i < allExports.Count; i++)
            {
                var e = allExports[i];
                bool isTop = e.Outer == null || e.Outer.ExportIndex < 0;
                string cn = e.Class?.Name.Text ?? e.ExportType;
                var ed = new Dictionary<string, object>
                {
                    ["export_index"] = i,
                    ["name"] = e.Name,
                    ["export_type"] = e.ExportType,
                    ["class"] = cn,
                    ["is_top_level"] = isTop,
                    ["outer_index"] = isTop ? (int?)null : e.Outer?.ExportIndex,
                };
                if (e is UFunction fn)
                {
                    functionCount++;
                    ed["kind"] = "function";
                    ed["function_flags"] = Safe(() => fn.FunctionFlags.ToString());
                    ed["parameter_count"] = Safe(() => fn.ChildProperties?.Length ?? 0);
                    var parms = new List<Dictionary<string, object>>();
                    foreach (var cp in fn.ChildProperties ?? Array.Empty<FField>())
                    {
                        string pn = cp.Name.Text;
                        bool isReturn = pn.StartsWith("ReturnValue", StringComparison.Ordinal);
                        parms.Add(new Dictionary<string, object>
                        {
                            ["name"] = isReturn ? "ReturnValue" : pn,
                            ["type"] = FieldTypeName(cp),
                        });
                    }
                    ed["parameters"] = parms;
                    ed["script_expression_count"] = fn.ScriptBytecode?.Length ?? 0;
                    if (fn.ScriptBytecode != null && fn.ScriptBytecode.Length > 0)
                    {
                        var s = new Dictionary<string, object>();
                        var calls = new List<string>();
                        var virtualCalls = new List<string>();
                        var strings = new List<string>();
                        var nameConsts = new List<string>();
                        var objects = new List<string>();
                        var boundFns = new List<string>();
                        var vars = new List<string>();
                        foreach (var expr in fn.ScriptBytecode)
                            CollectKismet(expr, calls, virtualCalls, strings, nameConsts, objects, boundFns, vars, 0);
                        s["calls"] = calls.Distinct().ToList();
                        s["virtual_calls"] = virtualCalls.Distinct().ToList();
                        s["strings"] = strings.Distinct().ToList();
                        s["name_consts"] = nameConsts.Distinct().ToList();
                        s["object_consts"] = objects.Distinct().ToList();
                        s["bound_functions"] = boundFns.Distinct().ToList();
                        s["variables"] = vars.Distinct().ToList();
                        ed["summary"] = s;
                    }
                    if (includeKismet && fn.ScriptBytecode != null && fn.ScriptBytecode.Length > 0)
                    {
                        var lines = new List<string>();
                        foreach (var expr in fn.ScriptBytecode)
                            lines.AddRange(DumpKismet(expr, 0));
                        ed["kismet"] = lines;
                    }
                }
                else
                {
                    if (cn.Contains("Widget", StringComparison.OrdinalIgnoreCase) || cn == "WidgetTree" || cn == "CanvasPanel" || cn == "Overlay" || cn == "TextBlock" || cn == "Image" || cn == "SizeBox" || cn == "VerticalBox" || cn == "HorizontalBox" || cn == "WidgetSwitcher" || cn == "Button" || cn == "Border" || cn == "ScrollBox")
                    {
                        widgetCount++;
                    }
                    if (e.Properties != null && e.Properties.Count > 0)
                    {
                        var props = new List<Dictionary<string, object>>();
                        foreach (var p in e.Properties)
                        {
                            props.Add(new Dictionary<string, object>
                            {
                                ["name"] = p.Name.Text,
                                ["type"] = SafePropertyType(p),
                                ["value"] = SummarizeValue(p.Tag, 0),
                            });
                        }
                        ed["properties"] = props;
                    }
                }
                exportsOut.Add(ed);
            }
            result["function_count"] = functionCount;
            result["widget_count"] = widgetCount;
            result["exports"] = exportsOut;
        }
        catch (Exception ex)
        {
            result["error"] = ex.GetType().Name + ": " + ex.Message;
        }
        return result;
    }

    private static string FieldTypeName(FField cp)
    {
        try
        {
            var t = cp.GetType();
            var prop = t.GetProperty("PropertyType") ?? t.GetProperty("Type");
            if (prop != null)
            {
                var v = prop.GetValue(cp);
                if (v is FName n && !string.IsNullOrEmpty(n.Text)) return n.Text;
                if (v is string s && !string.IsNullOrEmpty(s)) return s;
            }
        }
        catch { }
        return cp.GetType().Name;
    }

    private static void CollectKismet(KismetExpression expr, List<string> calls, List<string> virtualCalls, List<string> strings, List<string> names, List<string> objects, List<string> boundFns, List<string> vars, int depth)
    {
        if (expr == null || depth > 16) return;
        string tname = expr.GetType().Name;
        foreach (var (name, val) in KismetMembers(expr))
        {
            if (val is KismetExpression child)
            {
                CollectKismet(child, calls, virtualCalls, strings, names, objects, boundFns, vars, depth + 1);
            }
            else if (val is IEnumerable en && val is not string)
            {
                foreach (var item in en)
                {
                    if (item is KismetExpression ce) CollectKismet(ce, calls, virtualCalls, strings, names, objects, boundFns, vars, depth + 1);
                }
            }
            else if (name == "StackNode" && tname.Contains("Function", StringComparison.Ordinal))
            {
                string c = CleanObjectRef(val);
                if (!string.IsNullOrEmpty(c)) calls.Add(c);
            }
            else if (name == "VirtualFunctionName")
            {
                string c = CleanObjectRef(val);
                if (!string.IsNullOrEmpty(c)) virtualCalls.Add(c);
            }
            else if (name == "Value" && tname == "EX_StringConst" && val is string sv) strings.Add(sv);
            else if (name == "Value" && tname == "EX_UnicodeStringConst" && val is string uv) strings.Add(uv);
            else if (name == "Value" && tname == "EX_NameConst") names.Add(CleanObjectRef(val));
            else if (name == "Value" && tname == "EX_ObjectConst") objects.Add(CleanObjectRef(val));
            else if (name == "FunctionName" && tname == "EX_BindDelegate") boundFns.Add(CleanObjectRef(val));
            else if (name == "Variable" && (tname == "EX_InstanceVariable" || tname == "EX_DefaultVariable" || tname == "EX_LocalVariable"))
            {
                string v = CleanObjectRef(val);
                if (!string.IsNullOrEmpty(v)) vars.Add(v);
            }
        }
    }

    private static string CleanObjectRef(object val)
    {
        if (val == null) return null;
        string s = Safe(() => val.ToString()) ?? "";
        if (s == "None" || s.Length == 0) return null;
        // FName prints as {New:{Path:[...] ResolvedOwner:...}}; extract Path if present.
        int idx = s.IndexOf("Path:[", StringComparison.Ordinal);
        if (idx >= 0)
        {
            int end = s.IndexOf(']', idx);
            if (end > idx) return s.Substring(idx + 6, end - idx - 6);
        }
        return s;
    }

    // ---- Kismet bytecode disassembly via public properties ----------------

    private static readonly HashSet<string> SkipExprProps = new(StringComparer.Ordinal)
    {
        "Token", "StatementIndex", "Parent", "ScriptBytecode", "ExpressionIndex",
    };

    private static IEnumerable<(string Name, object Value)> KismetMembers(object obj)
    {
        var t = obj.GetType();
        foreach (var f in t.GetFields(BindingFlags.Public | BindingFlags.Instance).OrderBy(x => x.Name, StringComparer.Ordinal))
        {
            if (SkipExprProps.Contains(f.Name)) continue;
            if (f.Name.StartsWith("__", StringComparison.Ordinal)) continue;
            object val;
            try { val = f.GetValue(obj); } catch { continue; }
            if (val == null) continue;
            yield return (f.Name, val);
        }
        foreach (var p in t.GetProperties(BindingFlags.Public | BindingFlags.Instance).OrderBy(x => x.Name, StringComparer.Ordinal))
        {
            if (!p.CanRead || p.GetIndexParameters().Length > 0 || SkipExprProps.Contains(p.Name)) continue;
            object val;
            try { val = p.GetValue(obj); } catch { continue; }
            if (val == null) continue;
            yield return (p.Name, val);
        }
    }

    private static List<string> DumpKismet(KismetExpression expr, int depth)
    {
        var lines = new List<string>();
        if (expr == null || depth > 12)
        {
            lines.Add("null");
            return lines;
        }
        string tname = expr.GetType().Name;
        string token = Safe(() => expr.Token.ToString());
        var parts = new List<string> { $"{token}<{tname}>@{Safe(() => expr.StatementIndex.ToString())}" };
        foreach (var (name, val) in KismetMembers(expr))
        {
            string formatted = FormatKismetValue(val, depth + 1);
            if (!string.IsNullOrEmpty(formatted)) parts.Add($"{name}={formatted}");
        }
        lines.Add(new string(' ', Math.Min(depth, 20) * 2) + string.Join(" ", parts));
        // For statement-like expressions that contain arrays of expressions (e.g. jump targets are offsets; parameters are expressions already formatted inline)
        return lines;
    }

    private static string FormatKismetValue(object val, int depth)
    {
        if (val == null) return "";
        if (depth > 14) return "...";
        switch (val)
        {
            case string s: return Quote(s);
            case bool b: return b ? "true" : "false";
            case KismetExpression ke:
                return FormatKismetInline(ke, depth + 1);
            case FName n:
                return n.Text;
            case FPackageIndex pi:
                return Safe(() => pi.ToString());
            case FSoftObjectPath sop:
                return Safe(() => sop.ToString());
            case FText ft:
                return "FText";
            case FGuid g:
                return g.ToString();
            case IEnumerable en:
                var items = new List<string>();
                int cnt = 0;
                foreach (var it in en)
                {
                    if (cnt++ >= 200) { items.Add("..."); break; }
                    items.Add(FormatKismetValue(it, depth + 1));
                }
                return "[" + string.Join(", ", items) + "]";
            default:
                var t = val.GetType();
                if (t.IsPrimitive || val is decimal)
                {
                    if (val is float f) return f.ToString("R", CultureInfo.InvariantCulture);
                    if (val is double d) return d.ToString("R", CultureInfo.InvariantCulture);
                    return Convert.ToString(val, CultureInfo.InvariantCulture);
                }
                // struct or object: dump public fields/properties compactly
                var fields = new List<string>();
                foreach (var f in t.GetFields(BindingFlags.Public | BindingFlags.Instance).OrderBy(x => x.Name, StringComparer.Ordinal))
                {
                    object fv;
                    try { fv = f.GetValue(val); } catch { continue; }
                    if (fv == null) continue;
                    string fstr = FormatKismetValue(fv, depth + 1);
                    if (fstr.Length > 0 && fstr != "0") fields.Add($"{f.Name}:{fstr}");
                }
                if (fields.Count == 0)
                {
                    var s = Safe(() => val.ToString());
                    return string.IsNullOrEmpty(s) || s == t.FullName ? t.Name : s;
                }
                return "{" + string.Join(" ", fields) + "}";
        }
    }

    private static string FormatKismetInline(KismetExpression ke, int depth)
    {
        if (ke == null) return "null";
        if (depth > 12) return "...";
        string tname = ke.GetType().Name;
        var parts = new List<string>();
        foreach (var (name, val) in KismetMembers(ke))
        {
            string f = FormatKismetValue(val, depth + 1);
            if (!string.IsNullOrEmpty(f)) parts.Add($"{name}={f}");
        }
        return tname + "(" + string.Join(" ", parts) + ")";
    }

    private static string Quote(string s)
    {
        if (s == null) return "null";
        if (s.Length > MaxStringLength) s = s.Substring(0, MaxStringLength - 3) + "...";
        return "\"" + s.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r", "\\r").Replace("\n", "\\n") + "\"";
    }

    private static T Safe<T>(Func<T> f)
    {
        try { return f(); } catch { return default; }
    }

    // ---- property value summary (same rules as data_asset_dump) -----------

    private static string SafePropertyType(FPropertyTag p)
    {
        try
        {
            string t = p.PropertyType.Text;
            if (!string.IsNullOrEmpty(t)) return t;
        }
        catch { }
        return p.Tag?.GetType().Name ?? "?";
    }

    private static object SummarizeValue(FPropertyTagType t, int depth)
    {
        if (t == null || depth > MaxDepth) return null;
        object g;
        try { g = t.GenericValue; } catch { return "<unreadable>"; }
        if (g == null) return null;
        switch (g)
        {
            case FText ft:
                return "FText[" + ft.HistoryType + "]:" + Safe(() => ft.ToString()) + ":" + DescribeFTextHistory(ft);
            case FScriptStruct fs:
                return fs.StructType is FStructFallback fb
                    ? SummarizeStruct(fb, depth)
                    : TrimText(fs.StructType?.ToString() ?? "FScriptStruct", MaxStringLength);
            case FStructFallback fb2:
                return SummarizeStruct(fb2, depth);
            case UScriptArray arr:
                if (depth >= 5) return new Dictionary<string, object> { ["count"] = arr.Properties.Count };
                return new Dictionary<string, object>
                {
                    ["count"] = arr.Properties.Count,
                    ["items"] = arr.Properties.Take(MaxArrayItems).Select(p => SummarizeValue(p, depth + 1)).ToList()
                };
            case UScriptMap map:
                if (depth >= 5) return new Dictionary<string, object> { ["count"] = map.Properties.Count };
                return new Dictionary<string, object>
                {
                    ["count"] = map.Properties.Count,
                    ["entries"] = map.Properties.Take(MaxArrayItems).Select(kv => new Dictionary<string, object>
                    {
                        ["key"] = SummarizeValue(kv.Key, depth + 1),
                        ["value"] = SummarizeValue(kv.Value, depth + 1)
                    }).ToList()
                };
            case FSoftObjectPath sp:
                return TrimText(sp.ToString(), MaxStringLength);
            case FPackageIndex pi:
                string p = pi.ToString();
                return (string.IsNullOrEmpty(p) || p == "0") ? "None" : TrimText(p, MaxStringLength);
            default:
                return Primitive(g);
        }
    }

    private static string DescribeFTextHistory(FText ft)
    {
        try
        {
            var h = ft.GetType().GetProperty("History")?.GetValue(ft);
            if (h == null) return "";
            var parts = new List<string>();
            foreach (var f in h.GetType().GetFields(BindingFlags.Public | BindingFlags.Instance))
            {
                object v;
                try { v = f.GetValue(h); } catch { continue; }
                if (v == null) continue;
                string s = Safe(() => v.ToString()) ?? "";
                if (s.Length > 0 && s != "0" && s != "False") parts.Add(f.Name + "=" + TrimText(s, 200));
            }
            return string.Join(";", parts);
        }
        catch { return ""; }
    }

    private static Dictionary<string, object> SummarizeStruct(FStructFallback fb, int depth)
    {
        var d = new Dictionary<string, object>();
        int n = 0;
        foreach (var p in fb.Properties)
        {
            if (n++ >= 64) { d["__truncated__"] = fb.Properties.Count; break; }
            d[p.Name.Text] = SummarizeValue(p.Tag, depth + 1);
        }
        return d;
    }

    private static object Primitive(object g)
    {
        switch (g)
        {
            case bool b: return b;
            case int i: return i;
            case long l: return l;
            case short sh: return sh;
            case byte by: return by;
            case uint ui: return ui;
            case ulong ul: return ul;
            case float f:
                if (float.IsNaN(f) || float.IsInfinity(f)) return f.ToString(CultureInfo.InvariantCulture);
                return Math.Round(f, 4);
            case double d:
                if (double.IsNaN(d) || double.IsInfinity(d)) return d.ToString(CultureInfo.InvariantCulture);
                return Math.Round(d, 4);
            case string s: return TrimText(s, MaxStringLength);
            default: return TrimText(g?.ToString() ?? "", MaxStringLength);
        }
    }

    private static string TrimText(string s, int max)
    {
        if (s == null) return "";
        s = s.Replace("\r", " ").Replace("\n", " ").Trim();
        return s.Length <= max ? s : s.Substring(0, max - 3) + "...";
    }

    private static string RelPath(string key)
    {
        if (key.StartsWith(ContentPrefix, StringComparison.Ordinal)) return key.Substring(ContentPrefix.Length);
        if (key.StartsWith(ProjectPrefix, StringComparison.Ordinal)) return key.Substring(ProjectPrefix.Length);
        return key;
    }

    private static string Sha256Hex(byte[] data)
    {
        using var sha = SHA256.Create();
        return Convert.ToHexString(sha.ComputeHash(data)).ToLowerInvariant();
    }

    private static void PrintUsage()
    {
        Console.WriteLine("Usage: StateProbe [--paks <dir>] [--out <json>] [--exe <shipping.exe>] [--mappings <file.usmap>] [--game <EGame>] [--assets <a.uasset;b.uasset|@list.txt>] [--no-kismet]");
        Console.WriteLine($"  --paks      default {DefaultPaks}");
        Console.WriteLine("  --out       output JSON (default analysis/gameplay/state_probe.json)");
        Console.WriteLine("  --assets    semicolon/comma-separated paths relative to Content/, or @list.txt; default = MainGame/State + System + Art/UI");
        Console.WriteLine("  --exe       shipping exe used to generate the mandatory .usmap mapping");
        Console.WriteLine("  --scan-refs <regex>  scan every Bacchus package NameMap/import/export names for regex; writes matches to --out and exits");
    }

    private sealed class CollectSink : ILogEventSink
    {
        private readonly List<string> _sink;
        public CollectSink(List<string> sink) => _sink = sink;
        public void Emit(LogEvent logEvent)
        {
            if (logEvent.Level >= LogEventLevel.Warning)
                _sink.Add(logEvent.RenderMessage());
        }
    }
}
