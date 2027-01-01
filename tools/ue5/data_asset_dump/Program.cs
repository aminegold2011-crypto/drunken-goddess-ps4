using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Exports.Engine;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace DataAssetDump;

/// <summary>
/// b02 companion dumper: decodes the serialized properties of a selected list of
/// cooked unversioned DataAssets / DataTables using CUE4Parse + a .usmap mapping
/// generated from the shipping executable (the same prerequisite as task a07).
/// Only derived metadata is written; no raw package bytes are emitted.
/// </summary>
internal static class Program
{
    private const string Schema = "dgps4.data_asset_representatives/1";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";
    private const string ProjectPrefix = "PUKEY_GODDESS_SHOT_TRICK/";

    private static readonly string[] DefaultAssets =
    {
        "Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0010.uasset",
        "Bacchus/Gameplay/MainGame/Drink/DA_Drink_0010.uasset",
        "Bacchus/Gameplay/MainGame/DA_MainGameRule.uasset",
        "Bacchus/Gameplay/MainGame/InteractPoint/DA_InteractPoint_BarPainting.uasset",
        "Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus.uasset",
    };

    private const int MaxDepth = 8;
    private const int MaxArrayItems = 32;
    private const int MaxMapEntries = 16;
    private const int MaxStructFields = 64;
    private const int MaxStringLength = 400;

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help"))
        {
            PrintUsage();
            return 0;
        }

        string paksDir = DefaultPaks;
        string outPath = Path.Combine("analysis", "gameplay", "data_asset_representatives.json");
        string exePath = null;
        string mappingsPath = null;
        string gameName = DefaultGame;
        var requestedAssets = new List<string>(DefaultAssets);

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
                case "--assets":
                    var spec = Next();
                    requestedAssets = LoadAssetSpec(spec);
                    break;
                default:
                    Console.Error.WriteLine($"Unknown argument: {a}");
                    PrintUsage();
                    return 2;
            }
        }

        if (!Enum.TryParse<EGame>(gameName, true, out var game))
        {
            Console.Error.WriteLine($"Unknown --game '{gameName}' (expected e.g. {DefaultGame})");
            return 2;
        }

        if (!Directory.Exists(paksDir))
        {
            Console.Error.WriteLine($"Paks directory not found: {paksDir}");
            Console.Error.WriteLine("Run 'python bin\\ps4-fetch.py ensure' or pass --paks <dir>.");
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

        var totalSw = System.Diagnostics.Stopwatch.StartNew();

        // --- mappings: mandatory because every cooked package uses PKG_UnversionedProperties ---
        string mappingSource;
        string mappingInfoPath;
        if (mappingsPath != null)
        {
            if (!File.Exists(mappingsPath))
            {
                Console.Error.WriteLine($"Mapping file not found: {mappingsPath}");
                return 2;
            }
            mappingSource = "provided";
            mappingInfoPath = mappingsPath;
        }
        else
        {
            if (!File.Exists(exePath))
            {
                Console.Error.WriteLine($"Shipping executable not found for mapping generation: {exePath}");
                Console.Error.WriteLine("Pass --exe <exe> or --mappings <file.usmap> (packages are unversioned and need mappings).");
                return 2;
            }
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_b02_data_asset_dump.usmap");
            var msw = System.Diagnostics.Stopwatch.StartNew();
            bool generated = UsmapGenerator.Generate(exePath, mappingInfoPath, EUsmapCompressionMethod.None);
            msw.Stop();
            if (!generated || !File.Exists(mappingInfoPath))
            {
                Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                return 3;
            }
            mappingSource = "generated_from_shipping_executable";
            Console.WriteLine($"[dump] generated usmap from {Path.GetFileName(exePath)} in {msw.Elapsed.TotalSeconds:F1}s");
        }

        var mappingBytes = File.ReadAllBytes(mappingInfoPath);
        var mappingSha = Sha256Hex(mappingBytes);

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingInfoPath);
        provider.ReadScriptData = true;
        provider.Initialize();
        provider.Mount();

        var mappingTypes = provider.MappingsForGame?.Types;
        if (mappingTypes == null || mappingTypes.Count == 0)
        {
            Console.Error.WriteLine("Mappings failed to load from usmap; aborting.");
            return 3;
        }
        int mappingEnums = provider.MappingsForGame.Enums.Count;

        var relToKey = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var key in provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal))
        {
            string rel = RelPath(key);
            relToKey.TryAdd(rel, key);
        }

        var assetsOut = new List<Dictionary<string, object>>();
        int loadErrors = 0;
        foreach (var rel in requestedAssets)
        {
            string normalizedRel = rel.Replace('\\', '/').TrimStart('/');
            if (normalizedRel.StartsWith("Game/", StringComparison.OrdinalIgnoreCase))
                normalizedRel = normalizedRel.Substring("Game/".Length);
            if (!relToKey.TryGetValue(normalizedRel, out var key))
            {
                loadErrors++;
                assetsOut.Add(new Dictionary<string, object>
                {
                    ["file"] = normalizedRel,
                    ["asset_path"] = "/Game/" + normalizedRel,
                    ["error"] = "package path not found in mounted containers"
                });
                Console.Error.WriteLine($"[dump] NOT FOUND {normalizedRel}");
                continue;
            }

            var entry = DumpAsset(provider, key, normalizedRel);
            assetsOut.Add(entry);
            if (entry.ContainsKey("error"))
            {
                loadErrors++;
                Console.Error.WriteLine($"[dump] ERROR {normalizedRel}: {entry["error"]}");
            }
            else
            {
                Console.WriteLine($"[dump] {normalizedRel}: class={entry["cooked_class"]} exports={entry["export_count"]} props={entry["primary_export_property_count"]}");
            }
        }

        var manifest = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["tool"] = "tools/ue5/data_asset_dump",
            ["cue4parse_version"] = Cue4ParseVersion,
            ["engine"] = new Dictionary<string, object>
            {
                ["egame"] = game.ToString(),
                ["note"] = "Cooked packages are unversioned (PKG_UnversionedProperties); property decoding requires a .usmap mapping."
            },
            ["mappings"] = new Dictionary<string, object>
            {
                ["required_for_unversioned_packages"] = true,
                ["source"] = mappingSource,
                ["usmap_bytes"] = mappingBytes.Length,
                ["usmap_sha256"] = mappingSha,
                ["struct_types"] = mappingTypes.Count,
                ["enum_types"] = mappingEnums,
                ["committed"] = false
            },
            ["requested_assets"] = requestedAssets,
            ["loaded_assets"] = assetsOut.Count(a => !a.ContainsKey("error")),
            ["failed_assets"] = loadErrors,
            ["assets"] = assetsOut,
        };

        var json = JsonConvert.SerializeObject(manifest, Formatting.Indented);
        var outDir = Path.GetDirectoryName(outPath);
        if (!string.IsNullOrEmpty(outDir)) Directory.CreateDirectory(outDir);
        File.WriteAllText(outPath, json, new UTF8Encoding(false));

        totalSw.Stop();
        Console.WriteLine($"[dump] loaded={assetsOut.Count - loadErrors} failed={loadErrors} elapsed={totalSw.Elapsed.TotalSeconds:F1}s wrote {outPath} ({json.Length} chars, sha256={Sha256Hex(Encoding.UTF8.GetBytes(json))})");
        return loadErrors == 0 ? 0 : 1;
    }

    private static List<string> LoadAssetSpec(string spec)
    {
        if (spec.StartsWith("@", StringComparison.Ordinal))
        {
            string listPath = spec.Substring(1);
            return File.ReadAllLines(listPath)
                .Select(l => l.Trim())
                .Where(l => l.Length > 0 && !l.StartsWith("#", StringComparison.Ordinal))
                .ToList();
        }
        return spec.Split(new[] { ';', ',' }, StringSplitOptions.RemoveEmptyEntries)
            .Select(s => s.Trim())
            .Where(s => s.Length > 0)
            .ToList();
    }

    private static Dictionary<string, object> DumpAsset(DefaultFileProvider provider, string key, string rel)
    {
        var result = new Dictionary<string, object>
        {
            ["file"] = rel,
            ["asset_path"] = "/Game/" + rel,
        };
        try
        {
            var pkg = provider.LoadPackage(key);
            result["package"] = pkg.Name;
            result["flags"] = pkg.Summary.PackageFlags.ToString();
            result["name_count"] = pkg.NameMap.Length;
            result["import_count"] = pkg.ImportMapLength;
            result["export_count"] = pkg.ExportMapLength;

            var allExports = pkg.GetExports().ToList();
            var exportsOut = new List<Dictionary<string, object>>();
            Dictionary<string, object> tableOut = null;
            string baseName = Path.GetFileNameWithoutExtension(rel);

            for (int i = 0; i < allExports.Count; i++)
            {
                var e = allExports[i];
                bool isTop = e.Outer == null || e.Outer.ExportIndex < 0;
                var ed = new Dictionary<string, object>
                {
                    ["export_index"] = i,
                    ["name"] = e.Name,
                    ["export_type"] = e.ExportType,
                    ["class"] = e.Class?.Name.Text,
                    ["class_hierarchy"] = ClassHierarchy(e),
                    ["is_top_level"] = isTop,
                    ["outer_index"] = isTop ? (int?)null : e.Outer?.ExportIndex,
                    ["property_count"] = e.Properties?.Count ?? 0,
                };

                if (e.Properties != null && e.Properties.Count > 0)
                {
                    var props = new List<Dictionary<string, object>>();
                    foreach (var p in e.Properties)
                    {
                        var pd = new Dictionary<string, object>
                        {
                            ["name"] = p.Name.Text,
                            ["type"] = SafePropertyType(p),
                            ["value"] = SummarizeValue(p.Tag, 0),
                        };
                        props.Add(pd);
                    }
                    ed["properties"] = props;
                }

                if (e is UDataTable dt)
                {
                    var dtOut = DumpDataTable(dt);
                    ed["data_table"] = dtOut;
                    if (tableOut == null) tableOut = dtOut;
                }

                exportsOut.Add(ed);
            }

            // Same primary-export rule as tools/gameplay/data_asset_census.py:
            // exact basename match among top-level exports, then basename_ prefix
            // excluding Default__ CDOs, then first non-Default__, then first top-level.
            var topExports = exportsOut.Where(x => (bool)x["is_top_level"]).ToList();
            var main_export = topExports.FirstOrDefault(x => string.Equals((string)x["name"], baseName, StringComparison.Ordinal))
                              ?? topExports.FirstOrDefault(x => ((string)x["name"]).StartsWith(baseName + "_", StringComparison.Ordinal))
                              ?? topExports.FirstOrDefault(x => !((string)x["name"]).StartsWith("Default__", StringComparison.Ordinal))
                              ?? topExports.FirstOrDefault()
                              ?? exportsOut.FirstOrDefault();
            result["cooked_class"] = main_export?["class"];
            result["primary_export_property_count"] = main_export?["property_count"];
            result["primary_export_name"] = main_export?["name"];
            result["primary_export_index"] = main_export?["export_index"];
            result["top_level_export_count"] = topExports.Count;
            result["exports"] = exportsOut;
            if (tableOut != null) result["data_table"] = tableOut;
        }
        catch (Exception ex)
        {
            result["error"] = ex.GetType().Name + ": " + ex.Message;
        }
        return result;
    }

    private static List<string> ClassHierarchy(UObject e)
    {
        var chain = new List<string>();
        var cls = e.Class;
        int guard = 0;
        while (cls != null && guard++ < 24)
        {
            string name = cls.Name.Text;
            if (chain.Count > 0 && chain[^1] == name) break;
            chain.Add(name);
            cls = cls.Super;
        }
        return chain;
    }

    private static string SafePropertyType(FPropertyTag p)
    {
        try
        {
            string t = p.PropertyType.Text;
            if (!string.IsNullOrEmpty(t)) return t;
        }
        catch { /* fall through to tag type name */ }
        return p.Tag?.GetType().Name ?? "?";
    }

    private static Dictionary<string, object> DumpDataTable(UDataTable dt)
    {
        var rows = new List<Dictionary<string, object>>();
        foreach (var kv in dt.RowMap)
        {
            var values = new Dictionary<string, object>();
            foreach (var p in kv.Value.Properties)
                values[p.Name.Text] = SummarizeValue(p.Tag, 1);
            rows.Add(new Dictionary<string, object>
            {
                ["row_key"] = kv.Key.Text,
                ["values"] = values,
            });
        }
        var columns = dt.RowMap.FirstOrDefault().Value?.Properties
            .Select(p => new Dictionary<string, object>
            {
                ["name"] = p.Name.Text,
                ["type"] = SafePropertyType(p),
            }).ToList() ?? new List<Dictionary<string, object>>();

        return new Dictionary<string, object>
        {
            ["row_struct"] = dt.RowStructName,
            ["row_count"] = dt.RowMap.Count,
            ["columns"] = columns,
            ["rows"] = rows,
        };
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
                return "FText[" + ft.HistoryType + "]";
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
                    ["entries"] = map.Properties.Take(MaxMapEntries).Select(kv => new Dictionary<string, object>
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

    private static Dictionary<string, object> SummarizeStruct(FStructFallback fb, int depth)
    {
        var d = new Dictionary<string, object>();
        int n = 0;
        foreach (var p in fb.Properties)
        {
            if (n++ >= MaxStructFields) { d["__truncated__"] = fb.Properties.Count; break; }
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
        Console.WriteLine("Usage: DataAssetDump [--paks <dir>] [--out <json>] [--exe <shipping.exe>] [--mappings <file.usmap>] [--game <EGame>] [--assets <a.uasset;b.uasset|@list.txt>]");
        Console.WriteLine($"  --paks      default {DefaultPaks}");
        Console.WriteLine("  --out       output JSON (default analysis/gameplay/data_asset_representatives.json relative to cwd)");
        Console.WriteLine("  --exe       default <paks>\\..\\..\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe");
        Console.WriteLine("  --mappings  optional pre-generated .usmap; otherwise generated from --exe into %TEMP%");
        Console.WriteLine($"  --game      default {DefaultGame}");
        Console.WriteLine("  --assets    semicolon/comma-separated paths relative to Content/ (e.g. Bacchus/Gameplay/...uasset) or @file with one path per line");
        Console.WriteLine("              default = five b02 representative assets");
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
