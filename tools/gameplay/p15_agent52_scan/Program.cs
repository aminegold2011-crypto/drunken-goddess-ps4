using System.Collections;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.IO.Objects;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace P15Agent52Scan;

/// <summary>
/// p15 helper (agent-52) Q3 scanner: loads every cooked Bacchus package from the
/// shipping IoStore containers and inspects NameMap, ImportMap and ExportMap
/// separately for target Blueprint class names. Emits derived metadata only.
/// </summary>
internal static class Program
{
    private const string Schema = "dgps4.p15_agent52_scan/1";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";
    private const string ProjectPrefix = "PUKEY_GODDESS_SHOT_TRICK/";
    private const string DefaultTargets = "GA_MainGameState_CoinFlip,GA_MainGameState_CustomDeck,GA_MainGameState_1stCheers,GA_MainGameState_ReduceAlcohol";

    private static int Main(string[] args)
    {
        string paksDir = DefaultPaks;
        string outPath = "p15_agent52_q3_scan.json";
        string exePath = null;
        string mappingsPath = null;
        string gameName = "GAME_UE5_8";
        string targetSpec = DefaultTargets;
        int limit = 0;
        string only = null;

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
                case "--targets": targetSpec = Next(); break;
                case "--limit": limit = int.Parse(Next()); break;
                case "--only": only = Next(); break;
                case "-h":
                case "--help":
                    Console.WriteLine("Usage: P15Agent52Scan [--paks <dir>] [--exe <shipping.exe>] [--mappings <file.usmap>] [--game GAME_UE5_8] [--targets a,b,c] [--out <json>]");
                    return 0;
                default:
                    Console.Error.WriteLine($"Unknown argument: {a}");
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

        var targets = targetSpec.Split(',', StringSplitOptions.RemoveEmptyEntries).Select(s => s.Trim()).Where(s => s.Length > 0).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
        var targetRegexes = targets.ToDictionary(t => t, t => new Regex(Regex.Escape(t), RegexOptions.IgnoreCase | RegexOptions.Compiled), StringComparer.OrdinalIgnoreCase);

        Log.Logger = new LoggerConfiguration()
            .MinimumLevel.Error()
            .WriteTo.Sink(new CollectSink())
            .CreateLogger();
        CUE4ParseLog.UseLogger(Log.Logger);

        string mappingInfoPath;
        if (mappingsPath != null)
        {
            if (!File.Exists(mappingsPath)) { Console.Error.WriteLine($"Mapping file not found: {mappingsPath}"); return 2; }
            mappingInfoPath = mappingsPath;
        }
        else
        {
            if (!File.Exists(exePath)) { Console.Error.WriteLine($"Shipping executable not found: {exePath}"); return 2; }
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_b05_state_probe.usmap");
            if (!File.Exists(mappingInfoPath))
            {
                bool generated = UsmapGenerator.Generate(exePath, mappingInfoPath, EUsmapCompressionMethod.None);
                if (!generated || !File.Exists(mappingInfoPath))
                {
                    Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                    return 3;
                }
            }
        }
        var mappingSha = Sha256Hex(File.ReadAllBytes(mappingInfoPath));

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingInfoPath);
        provider.ReadScriptData = true;
        provider.Initialize();
        provider.Mount();

        var relToKey = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var key in provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal))
            relToKey.TryAdd(RelPath(key), key);

        var keys = relToKey.Keys
            .Where(k => k.StartsWith("Bacchus/", StringComparison.OrdinalIgnoreCase)
                        && (k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase) || k.EndsWith(".umap", StringComparison.OrdinalIgnoreCase))
                        && (only == null || k.Contains(only, StringComparison.OrdinalIgnoreCase)))
            .OrderBy(k => k, StringComparer.Ordinal)
            .ToList();

        long totalNames = 0, totalImports = 0, totalExports = 0;
        var targetStats = targets.ToDictionary(
            t => t,
            _ => new Dictionary<string, object>
            {
                ["name_hits"] = 0L,
                ["name_hit_packages"] = new HashSet<string>(StringComparer.Ordinal),
                ["import_hits"] = 0L,
                ["import_hit_packages"] = new HashSet<string>(StringComparer.Ordinal),
                ["export_hits"] = 0L,
                ["export_hit_packages"] = new HashSet<string>(StringComparer.Ordinal),
            },
            StringComparer.OrdinalIgnoreCase);
        var matches = new List<Dictionary<string, object>>();
        var errors = new List<string>();
        int scanned = 0, failed = 0;
        long resolvedImports = 0, unresolvedImports = 0, nullImportSlots = 0, resolvedExports = 0;
        var unresolvedSamples = new List<Dictionary<string, object>>();
        var debug = Environment.GetEnvironmentVariable("P15_SCAN_DEBUG") == "1";

        foreach (var rel in keys)
        {
            try
            {
                var pkg = provider.LoadPackage(relToKey[rel]);
                var pkgType = pkg.GetType();
                var resolveMethod = FindMethod(pkgType, "ResolveObjectIndex", 1);
                var createFNameMethod = FindMethod(pkgType, "CreateFNameFromMappedName", 1);
                var localResolved = new Dictionary<ulong, ResolveInfo>();
                var matchedNames = new HashSet<string>(StringComparer.Ordinal);
                var matchedImports = new List<Dictionary<string, object>>();
                var matchedExports = new List<Dictionary<string, object>>();
                var hitTargets = new SortedSet<string>(StringComparer.OrdinalIgnoreCase);

                foreach (var name in pkg.NameMap)
                {
                    string s = FNameText(name);
                    if (string.IsNullOrEmpty(s)) continue;
                    totalNames++;
                    foreach (var t in targets)
                    {
                        if (targetRegexes[t].IsMatch(s))
                        {
                            hitTargets.Add(t);
                            ((HashSet<string>)targetStats[t]["name_hit_packages"]).Add(rel);
                            targetStats[t]["name_hits"] = (long)targetStats[t]["name_hits"] + 1;
                            matchedNames.Add(s);
                        }
                    }
                }

                var importField = GetFieldWalk(pkgType, "ImportMap");
                if (importField != null)
                {
                    var rawImports = importField.GetValue(pkg) as IEnumerable;
                    if (rawImports != null)
                    {
                        int impIdx = 0;
                        foreach (var rawImp in rawImports)
                        {
                            if (rawImp == null) { impIdx++; continue; }
                            totalImports++;
                            string resolved = null;
                            ResolveInfo info = null;
                            string rawType = "";
                            if (rawImp is FPackageObjectIndex poi)
                            {
                                rawType = Safe(() => poi.Type.ToString()) ?? "";
                                if (poi.IsNull)
                                {
                                    nullImportSlots++;
                                    impIdx++;
                                    continue;
                                }
                                var key = poi.TypeAndId;
                                if (!localResolved.TryGetValue(key, out info))
                                {
                                    info = ResolveObjectInfo(pkg, resolveMethod, poi);
                                    localResolved[key] = info;
                                }
                                resolved = info?.Path;
                                if (resolved != null)
                                {
                                    resolvedImports++;
                                }
                                else
                                {
                                    unresolvedImports++;
                                    if (unresolvedSamples.Count < 100)
                                        unresolvedSamples.Add(new Dictionary<string, object>
                                        {
                                            ["file"] = rel,
                                            ["import_index"] = impIdx,
                                            ["raw_type"] = rawType,
                                            ["type_and_id"] = poi.TypeAndId,
                                        });
                                }
                            }
                            else
                            {
                                string cp = MemberText(rawImp, "ClassPackage");
                                string cn = MemberText(rawImp, "ClassName");
                                string pn = MemberText(rawImp, "PackageName");
                                string on = MemberText(rawImp, "ObjectName");
                                resolved = $"{cp}.{cn}:{on} {pn}".Trim();
                            }
                            if (debug && only != null && impIdx < 30)
                                Console.Error.WriteLine($"  import[{impIdx}] rawType={rawType} raw={rawImp} resolved=[{resolved ?? "null"}] outer=[{string.Join(" -> ", info?.OuterChain ?? new List<string>())}]");
                            impIdx++;
                            if (string.IsNullOrEmpty(resolved)) continue;
                            string searchable = resolved + " " + string.Join(" ", info?.OuterChain ?? new List<string>());
                            bool hit = false;
                            foreach (var t in targets)
                            {
                                if (targetRegexes[t].IsMatch(searchable))
                                {
                                    hit = true;
                                    hitTargets.Add(t);
                                    ((HashSet<string>)targetStats[t]["import_hit_packages"]).Add(rel);
                                    targetStats[t]["import_hits"] = (long)targetStats[t]["import_hits"] + 1;
                                }
                            }
                            if (hit)
                            {
                                matchedImports.Add(new Dictionary<string, object>
                                {
                                    ["import_index"] = impIdx - 1,
                                    ["raw_type"] = rawType,
                                    ["resolved"] = resolved,
                                    ["outer_chain"] = info?.OuterChain ?? new List<string>(),
                                });
                            }
                        }
                    }
                }

                var exportField = GetFieldWalk(pkgType, "ExportMap");
                if (exportField != null)
                {
                    var rawExports = exportField.GetValue(pkg) as IEnumerable;
                    if (rawExports != null)
                    {
                        int expIdx = 0;
                        foreach (var rawExp in rawExports)
                        {
                            if (rawExp == null) { expIdx++; continue; }
                            totalExports++;
                            string on = null, cn = null;
                            if (rawExp is FExportMapEntry fme)
                            {
                                on = Safe(() => FNameText(createFNameMethod?.Invoke(pkg, new object[] { fme.ObjectName }))) ?? "";
                                var ck = fme.ClassIndex;
                                if (!localResolved.TryGetValue(ck.TypeAndId, out var cinfo))
                                {
                                    cinfo = ResolveObjectInfo(pkg, resolveMethod, ck);
                                    localResolved[ck.TypeAndId] = cinfo;
                                }
                                cn = cinfo?.Path;
                                if (cn != null) resolvedExports++;
                                cn ??= "";
                            }
                            else if (rawExp is FObjectExport fe)
                            {
                                cn = Safe(() => fe.ClassName) ?? "";
                                on = Safe(() => FNameText(fe.ObjectName)) ?? "";
                            }
                            else
                            {
                                continue;
                            }
                            string searchable = $"{cn}:{on}";
                            bool hit = false;
                            foreach (var t in targets)
                            {
                                if (targetRegexes[t].IsMatch(searchable))
                                {
                                    hit = true;
                                    hitTargets.Add(t);
                                    ((HashSet<string>)targetStats[t]["export_hit_packages"]).Add(rel);
                                    targetStats[t]["export_hits"] = (long)targetStats[t]["export_hits"] + 1;
                                }
                            }
                            if (hit)
                            {
                                matchedExports.Add(new Dictionary<string, object>
                                {
                                    ["export_index"] = expIdx,
                                    ["class_name"] = cn,
                                    ["object_name"] = on,
                                });
                            }
                            expIdx++;
                        }
                    }
                }

                if (hitTargets.Count > 0)
                {
                    matches.Add(new Dictionary<string, object>
                    {
                        ["file"] = rel,
                        ["targets"] = hitTargets.ToList(),
                        ["matched_names"] = matchedNames.OrderBy(s => s, StringComparer.Ordinal).Take(120).ToList(),
                        ["matched_imports"] = matchedImports.Take(120).ToList(),
                        ["matched_exports"] = matchedExports.Take(120).ToList(),
                    });
                }
            }
            catch (Exception ex)
            {
                failed++;
                if (errors.Count < 60) errors.Add(rel + ": " + ex.GetType().Name + ": " + ex.Message);
            }
            scanned++;
            if (scanned % 300 == 0)
                Console.WriteLine($"[p15-scan] {scanned}/{keys.Count} scanned, matches={matches.Count}, failed={failed}, names={totalNames}, imports={totalImports}, resolved={resolvedImports}, unresolved={unresolvedImports}, nullSlots={nullImportSlots}, exports={totalExports}, resolvedClasses={resolvedExports}");
            if (limit > 0 && scanned >= limit) break;
        }

        var targetSummary = new Dictionary<string, object>();
        foreach (var t in targets)
        {
            var st = targetStats[t];
            targetSummary[t] = new Dictionary<string, object>
            {
                ["name_hits"] = st["name_hits"],
                ["name_hit_packages"] = ((HashSet<string>)st["name_hit_packages"]).OrderBy(s => s, StringComparer.Ordinal).ToList(),
                ["import_hits"] = st["import_hits"],
                ["import_hit_packages"] = ((HashSet<string>)st["import_hit_packages"]).OrderBy(s => s, StringComparer.Ordinal).ToList(),
                ["export_hits"] = st["export_hits"],
                ["export_hit_packages"] = ((HashSet<string>)st["export_hit_packages"]).OrderBy(s => s, StringComparer.Ordinal).ToList(),
            };
        }

        var outDoc = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["targets"] = targets,
            ["mapping_sha256"] = mappingSha,
            ["packages_scanned"] = scanned,
            ["packages_failed"] = failed,
            ["totals"] = new Dictionary<string, object>
            {
                ["name_entries"] = totalNames,
                ["import_entries"] = totalImports,
                ["resolved_import_paths"] = resolvedImports,
                ["unresolved_nonnull_imports"] = unresolvedImports,
                ["null_import_slots"] = nullImportSlots,
                ["export_entries"] = totalExports,
                ["resolved_export_class_paths"] = resolvedExports,
            },
            ["unresolved_import_samples"] = unresolvedSamples,
            ["target_stats"] = targetSummary,
            ["matching_packages"] = matches.Count,
            ["errors"] = errors,
            ["matches"] = matches,
        };
        var json = JsonConvert.SerializeObject(outDoc, Formatting.Indented);
        File.WriteAllText(outPath, json);
        Console.WriteLine($"[p15-scan] done: scanned={scanned} failed={failed} matching={matches.Count} names={totalNames} imports={totalImports} resolvedImports={resolvedImports} unresolvedImports={unresolvedImports} nullSlots={nullImportSlots} exports={totalExports} resolvedExportClasses={resolvedExports} -> {outPath} (sha256={Sha256Hex(Encoding.UTF8.GetBytes(json))})");
        return 0;
    }

    private static System.Reflection.PropertyInfo FindProperty(Type t, string name)
    {
        for (var cur = t; cur != null; cur = cur.BaseType)
        {
            var p = cur.GetProperty(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.DeclaredOnly);
            if (p != null) return p;
        }
        return null;
    }

    private static FieldInfo GetFieldWalk(Type t, string name)
    {
        for (var cur = t; cur != null; cur = cur.BaseType)
        {
            var f = cur.GetField(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.DeclaredOnly);
            if (f != null) return f;
        }
        return null;
    }

    private static MethodInfo FindMethod(Type t, string name, int parameterCount)
    {
        for (var cur = t; cur != null; cur = cur.BaseType)
        {
            foreach (var m in cur.GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.DeclaredOnly))
                if (m.Name == name && m.GetParameters().Length == parameterCount) return m;
        }
        return null;
    }

    private sealed class ResolveInfo
    {
        public string Path;
        public List<string> OuterChain = new List<string>();
    }

    private static ResolveInfo ResolveObjectInfo(object pkg, MethodInfo resolveMethod, FPackageObjectIndex idx)
    {
        var info = new ResolveInfo();
        if (resolveMethod == null || idx.IsNull) return info;
        try
        {
            var ro = resolveMethod.Invoke(pkg, new object[] { idx });
            if (ro == null) return info;
            var roType = ro.GetType();
            string name = Safe(() => MemberText(ro, "Name"));
            if (Environment.GetEnvironmentVariable("P15_SCAN_DEBUG_RESOLVE") == "1" && debugResolvePrinted++ < 10)
                Console.Error.WriteLine($"  RESOLVE idxType={idx.Type} name=[{name}] roType={roType.FullName}");
            string path = null;
            try { path = (string)roType.GetMethod("GetPathName", new[] { typeof(bool) })?.Invoke(ro, new object[] { false }); } catch { }
            info.Path = !string.IsNullOrEmpty(path) ? path : name;
            object cur = FindProperty(roType, "Outer")?.GetValue(ro);
            for (int depth = 0; depth < 16 && cur != null; depth++)
            {
                string outerName = Safe(() => MemberText(cur, "Name"));
                if (!string.IsNullOrEmpty(outerName)) info.OuterChain.Add(outerName);
                cur = FindProperty(cur.GetType(), "Outer")?.GetValue(cur);
            }
            return info;
        }
        catch
        {
            return info;
        }
    }

    private static int debugResolvePrinted;

    private static string RelPath(string key)
    {
        if (key.StartsWith(ContentPrefix, StringComparison.Ordinal)) return key.Substring(ContentPrefix.Length);
        if (key.StartsWith(ProjectPrefix, StringComparison.Ordinal)) return key.Substring(ProjectPrefix.Length);
        return key;
    }

    private static string FNameText(object value)
    {
        if (value == null) return null;
        try
        {
            var t = value.GetType();
            var textProp = t.GetProperty("Text", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
            if (textProp != null)
            {
                var v = textProp.GetValue(value) as string;
                if (!string.IsNullOrEmpty(v)) return v;
            }
            var nameProp = t.GetProperty("Name", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
            if (nameProp != null)
            {
                var nv = nameProp.GetValue(value);
                if (nv != null)
                {
                    var nvText = nv.GetType().GetProperty("Text", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(nv) as string;
                    if (!string.IsNullOrEmpty(nvText)) return nvText;
                    var s = nv.ToString();
                    if (!string.IsNullOrEmpty(s)) return s;
                }
            }
            return value.ToString();
        }
        catch
        {
            return Safe(() => value.ToString());
        }
    }

    private static string MemberText(object obj, string member)
    {
        try
        {
            var t = obj.GetType();
            object v = t.GetField(member, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(obj);
            if (v == null) v = t.GetProperty(member, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)?.GetValue(obj);
            return FNameText(v);
        }
        catch
        {
            return null;
        }
    }

    private static T Safe<T>(Func<T> f)
    {
        try { return f(); } catch { return default; }
    }

    private static string Sha256Hex(byte[] data)
    {
        using var sha = SHA256.Create();
        return Convert.ToHexString(sha.ComputeHash(data)).ToLowerInvariant();
    }

    private sealed class CollectSink : ILogEventSink
    {
        public void Emit(LogEvent logEvent) { }
    }
}
