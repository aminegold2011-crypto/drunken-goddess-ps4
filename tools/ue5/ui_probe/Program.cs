using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace UiProbe;

/// <summary>
/// Companion CUE4Parse probe for task b06 (UI screen and widget inventory).
/// Enumerates all mounted packages, resolves the primary cooked class of each,
/// and dumps detailed typed exports/properties for:
///   * every package under /Game/Bacchus/Art/UI/
///   * every related widget Blueprint package elsewhere under /Game/Bacchus/
///     (primary cooked class WidgetBlueprintGeneratedClass)
/// Only derived metadata is written; no raw package bytes or media are emitted.
/// </summary>
internal static class Program
{
    private const string Schema = "dgps4.ui_probe/1";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";

    private const int MaxDepth = 7;
    private const int MaxArrayItems = 40;
    private const int MaxMapEntries = 24;
    private const int MaxStructFields = 64;
    private const int MaxStringLength = 320;

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help"))
        {
            PrintUsage();
            return 0;
        }

        string paksDir = DefaultPaks;
        string outPath = Path.Combine(Path.GetTempPath(), "dgps4_b06_ui_probe.json");
        string exePath = null;
        string mappingsPath = null;
        string gameName = DefaultGame;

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
                return 2;
            }
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_b06_ui_probe.usmap");
            var msw = System.Diagnostics.Stopwatch.StartNew();
            bool generated = UsmapGenerator.Generate(exePath, mappingInfoPath, EUsmapCompressionMethod.None);
            msw.Stop();
            if (!generated || !File.Exists(mappingInfoPath))
            {
                Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                return 3;
            }
            mappingSource = "generated_from_shipping_executable";
            Console.WriteLine($"[ui-probe] generated usmap from {Path.GetFileName(exePath)} in {msw.Elapsed.TotalSeconds:F1}s");
        }

        var mappingBytes = File.ReadAllBytes(mappingInfoPath);
        var mappingSha = Sha256Hex(mappingBytes);

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingInfoPath);
        provider.ReadScriptData = false;
        provider.Initialize();
        provider.Mount();

        var mappingTypes = provider.MappingsForGame?.Types;
        if (mappingTypes == null || mappingTypes.Count == 0)
        {
            Console.Error.WriteLine("Mappings failed to load from usmap; aborting.");
            return 3;
        }
        int mappingEnums = provider.MappingsForGame.Enums.Count;

        bool HasBase(string cls, string baseName)
        {
            int guard = 0;
            while (!string.IsNullOrEmpty(cls) && guard++ < 40)
            {
                if (cls == baseName) return true;
                if (!mappingTypes.TryGetValue(cls, out var st) || string.IsNullOrEmpty(st.SuperType) || st.SuperType == cls) return false;
                cls = st.SuperType;
            }
            return false;
        }

        var mappingWidgetTypes = mappingTypes.Keys
            .Where(k => k.Contains("Widget", StringComparison.Ordinal) || k.StartsWith("WB_", StringComparison.Ordinal))
            .OrderBy(k => k, StringComparer.Ordinal)
            .ToList();

        var mappingSupertypeKeys = new HashSet<string>(StringComparer.Ordinal)
        {
            "UserWidget", "Widget", "PanelWidget", "TextLayoutWidget", "WidgetBlueprintGeneratedClass",
            "UINavWidget", "UINavComponent", "CommonUserWidget", "CommonActivatableWidget", "CommonButtonBase"
        };
        var mappingSupertypes = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var kv in mappingTypes)
        {
            if (kv.Key.StartsWith("BCS_", StringComparison.Ordinal)
                || kv.Key.StartsWith("WB_", StringComparison.Ordinal)
                || mappingSupertypeKeys.Contains(kv.Key))
            {
                mappingSupertypes[kv.Key] = kv.Value.SuperType ?? "";
            }
        }

        var packageKeys = provider.Files.Keys
            .Where(k => { var e = Path.GetExtension(k).ToLowerInvariant(); return e == ".uasset" || e == ".umap"; })
            .OrderBy(k => k, StringComparer.Ordinal)
            .ToList();

        var packageClasses = new SortedDictionary<string, string>(StringComparer.Ordinal);
        var assetHints = new SortedDictionary<string, object>(StringComparer.Ordinal);
        var uiPackages = new List<Dictionary<string, object>>();
        var otherWidgetPackages = new List<Dictionary<string, object>>();
        var localizationTables = new List<Dictionary<string, object>>();
        var failed = new List<Dictionary<string, object>>();
        int loadedOk = 0;
        var hintClasses = new HashSet<string>(StringComparer.Ordinal)
        {
            "FileMediaSource", "MediaPlayer", "MediaTexture", "Texture2D", "Texture2DArray"
        };
        var textureHintProps = new HashSet<string>(StringComparer.Ordinal)
        {
            "ImportedSize", "CompressionSettings", "NeverStream", "AddressX", "AddressY", "LODGroup"
        };

        foreach (var key in packageKeys)
        {
            string rel = RelPath(key);
            try
            {
                var pkg = provider.LoadPackage(key);
                // pkg.Name is the canonical package path (e.g. /Game/Bacchus/..., /Engine/..., /CommonUI/...).
                string packagePath = pkg.Name;
                string assetPath = packagePath + (rel.EndsWith(".umap", StringComparison.OrdinalIgnoreCase) ? ".umap" : ".uasset");
                var allExports = pkg.GetExports().ToList();
                var exportsMeta = allExports.Select(e => new ExportMeta(
                    e,
                    e.Name,
                    e.ExportType,
                    e.Class?.Name.Text,
                    ClassHierarchy(e),
                    e.Outer == null || e.Outer.ExportIndex < 0,
                    (e.Outer == null || e.Outer.ExportIndex < 0) ? (int?)null : e.Outer.ExportIndex,
                    e.Properties?.Count ?? 0)).ToList();
                var primary = SelectPrimary(exportsMeta, Path.GetFileNameWithoutExtension(rel));
                string primaryClass = primary?.ClassName;
                packageClasses[packagePath] = primaryClass;
                if (primary != null && hintClasses.Contains(primaryClass ?? ""))
                {
                    bool isTexture = primaryClass is "Texture2D" or "Texture2DArray";
                    var hintProps = new Dictionary<string, object>();
                    foreach (var hp in primary.Export.Properties ?? new List<FPropertyTag>())
                    {
                        string hn = hp.Name.Text;
                        if (isTexture && !textureHintProps.Contains(hn)) continue;
                        hintProps[hn] = SummarizeValue(hp.Tag, 0);
                    }
                    assetHints[packagePath] = new Dictionary<string, object>
                    {
                        ["class"] = primaryClass,
                        ["properties"] = hintProps,
                    };
                }
                loadedOk++;

                bool inArtUi = packagePath.StartsWith("/Game/Bacchus/Art/UI/", StringComparison.Ordinal);
                bool inText = rel.StartsWith("Bacchus/Text/", StringComparison.Ordinal);
                bool isWidget = primaryClass == "WidgetBlueprintGeneratedClass"
                    || exportsMeta.Any(x => x.ClassName == "WidgetBlueprintGeneratedClass"
                        || (x.ClassName != null && HasBase(x.ClassName, "UserWidget")));

                // Localization tables (used by the Python analyzer to resolve FText keys).
                if (inText && primaryClass == "LocalizeTextData")
                {
                    var locExport = allExports.FirstOrDefault(x => x.ExportType == "LocalizeTextData")
                        ?? allExports.FirstOrDefault();
                    if (locExport != null)
                    {
                        var table = ExtractLocalizationTable(locExport);
                        if (table != null)
                        {
                            table["file"] = rel;
                            table["asset"] = Path.GetFileNameWithoutExtension(rel);
                            localizationTables.Add(table);
                        }
                    }
                }

                if (inArtUi || isWidget)
                {
                    var entry = DumpUiPackage(rel, assetPath, packagePath, inArtUi ? "art_ui" : "related_widget", exportsMeta, primary);
                    uiPackages.Add(entry);
                    if (!inArtUi)
                    {
                        otherWidgetPackages.Add(new Dictionary<string, object>
                        {
                            ["file"] = rel,
                            ["asset_path"] = assetPath,
                            ["package"] = packagePath,
                            ["cooked_class"] = primaryClass,
                        });
                    }
                }
            }
            catch (Exception ex)
            {
                failed.Add(new Dictionary<string, object>
                {
                    ["file"] = rel,
                    ["error"] = ex.GetType().Name + ": " + ex.Message,
                });
            }
        }

        uiPackages = uiPackages.OrderBy(x => (string)x["file"], StringComparer.Ordinal).ToList();
        otherWidgetPackages = otherWidgetPackages.OrderBy(x => (string)x["file"], StringComparer.Ordinal).ToList();
        localizationTables = localizationTables.OrderBy(x => (string)x["asset"], StringComparer.Ordinal).ToList();
        int localizationEntries = localizationTables.Sum(t => ((System.Collections.ICollection)t["entries"]).Count);

        var manifest = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["tool"] = "tools/ue5/ui_probe",
            ["cue4parse_version"] = Cue4ParseVersion,
            ["engine"] = new Dictionary<string, object>
            {
                ["egame"] = game.ToString(),
                ["note"] = "Cooked packages are unversioned (PKG_UnversionedProperties); property decoding requires a .usmap mapping."
            },
            ["inputs"] = new Dictionary<string, object>
            {
                ["paks_dir"] = paksDir,
                ["exe"] = exePath,
            },
            ["mappings"] = new Dictionary<string, object>
            {
                ["required_for_unversioned_packages"] = true,
                ["source"] = mappingSource,
                ["usmap_bytes"] = mappingBytes.Length,
                ["usmap_sha256"] = mappingSha,
                ["struct_types"] = mappingTypes.Count,
                ["enum_types"] = mappingEnums,
                ["committed"] = false,
            },
            ["summary"] = new Dictionary<string, object>
            {
                ["packages_scanned"] = packageKeys.Count,
                ["loaded_ok"] = loadedOk,
                ["failed"] = failed.Count,
                ["ui_packages"] = uiPackages.Count,
                ["art_ui_packages"] = uiPackages.Count(x => (string)x["scope"] == "art_ui"),
                ["related_widget_packages"] = otherWidgetPackages.Count,
                ["art_ui_widget_blueprints"] = uiPackages.Count(x => (string)x["scope"] == "art_ui" && (string)x["cooked_class"] == "WidgetBlueprintGeneratedClass"),
                ["related_widget_blueprints"] = uiPackages.Count(x => (string)x["scope"] == "related_widget" && (string)x["cooked_class"] == "WidgetBlueprintGeneratedClass"),
                ["localization_tables"] = localizationTables.Count,
                ["localization_entries"] = localizationEntries,
                ["mapping_widget_types"] = mappingWidgetTypes.Count,
                ["logged_warnings"] = logs.Count,
            },
            ["mapping_widget_types"] = mappingWidgetTypes,
            ["mapping_supertypes"] = mappingSupertypes,
            ["ui_packages"] = uiPackages,
            ["other_widget_packages"] = otherWidgetPackages,
            ["localization_tables"] = localizationTables,
            ["asset_hints"] = assetHints,
            ["package_classes"] = packageClasses,
            ["failed_packages"] = failed,
            ["logged_warnings"] = logs.Take(50).ToList(),
        };

        var json = JsonConvert.SerializeObject(manifest, Formatting.None);
        var outDir = Path.GetDirectoryName(outPath);
        if (!string.IsNullOrEmpty(outDir)) Directory.CreateDirectory(outDir);
        File.WriteAllText(outPath, json, new UTF8Encoding(false));
        totalSw.Stop();
        Console.WriteLine($"[ui-probe] scanned={packageKeys.Count} loaded={loadedOk} failed={failed.Count} ui_packages={uiPackages.Count} related={otherWidgetPackages.Count} localization_tables={localizationTables.Count} localization_entries={localizationEntries} widget_mapping_types={mappingWidgetTypes.Count}");
        Console.WriteLine($"[ui-probe] elapsed={totalSw.Elapsed.TotalSeconds:F1}s wrote {outPath} ({json.Length} chars, sha256={Sha256Hex(Encoding.UTF8.GetBytes(json))})");
        return failed.Count == 0 ? 0 : 1;
    }

    private sealed record ExportMeta(
        UObject Export,
        string Name,
        string ExportType,
        string ClassName,
        List<string> ClassHierarchy,
        bool IsTopLevel,
        int? OuterIndex,
        int PropertyCount);

    private static ExportMeta SelectPrimary(List<ExportMeta> exports, string baseName)
    {
        var top = exports.Where(x => x.IsTopLevel).ToList();
        if (top.Count == 0) top = exports;
        return top.FirstOrDefault(x => string.Equals(x.Name, baseName, StringComparison.Ordinal))
            ?? top.FirstOrDefault(x => x.Name.StartsWith(baseName + "_", StringComparison.Ordinal))
            ?? top.FirstOrDefault(x => !x.Name.StartsWith("Default__", StringComparison.Ordinal))
            ?? top.FirstOrDefault()
            ?? exports.FirstOrDefault();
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
            try { cls = cls.Super; } catch { break; }
        }
        return chain;
    }

    private static Dictionary<string, object> DumpUiPackage(
        string rel,
        string assetPath,
        string packagePath,
        string scope,
        List<ExportMeta> exports,
        ExportMeta primary)
    {
        var result = new Dictionary<string, object>
        {
            ["file"] = rel,
            ["asset_path"] = assetPath,
            ["package"] = packagePath,
            ["scope"] = scope,
            ["cooked_class"] = primary?.ClassName,
            ["primary_export_name"] = primary?.Name,
            ["primary_export_index"] = primary != null ? exports.IndexOf(primary) : (int?)null,
            ["primary_class_hierarchy"] = primary?.ClassHierarchy ?? new List<string>(),
            ["export_count"] = exports.Count,
            ["top_level_export_count"] = exports.Count(x => x.IsTopLevel),
            ["property_count"] = exports.Sum(x => x.PropertyCount),
        };

        var exportsOut = new List<Dictionary<string, object>>();
        for (int exportIndex = 0; exportIndex < exports.Count; exportIndex++)
        {
            var x = exports[exportIndex];
            var ed = new Dictionary<string, object>
            {
                ["export_index"] = exportIndex,
                ["name"] = x.Name,
                ["export_type"] = x.ExportType,
                ["class"] = x.ClassName,
                ["class_hierarchy"] = x.ClassHierarchy,
                ["is_top_level"] = x.IsTopLevel,
                ["outer_index"] = x.OuterIndex,
                ["property_count"] = x.PropertyCount,
            };
            bool skipProps = IsMovieSceneNoise(x.ExportType, x.ClassHierarchy);
            if (!skipProps && x.Export.Properties != null && x.Export.Properties.Count > 0)
            {
                var props = new List<Dictionary<string, object>>();
                foreach (var p in x.Export.Properties)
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
            else if (skipProps)
            {
                ed["properties_skipped"] = "movie_scene_object";
            }
            exportsOut.Add(ed);
        }
        result["exports"] = exportsOut;
        return result;
    }

    private static Dictionary<string, object> ExtractLocalizationTable(UObject export)
    {
        if (export.Properties == null) return null;
        var languages = new List<string>();
        var entries = new List<Dictionary<string, object>>();
        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (var p in export.Properties)
        {
            if (p.Name.Text == "Languages" && p.Tag?.GenericValue is UScriptArray la)
            {
                foreach (var el in la.Properties)
                {
                    var s = el?.GenericValue?.ToString();
                    if (!string.IsNullOrEmpty(s)) languages.Add(s);
                }
            }
            else if (p.Name.Text == "LocalizeTexts" && p.Tag?.GenericValue is UScriptArray ta)
            {
                foreach (var el in ta.Properties)
                {
                    FStructFallback sf = el?.GenericValue switch
                    {
                        FScriptStruct fss => fss.StructType as FStructFallback,
                        FStructFallback fsf => fsf,
                        _ => null
                    };
                    if (sf == null) continue;
                    string key = null;
                    var texts = new List<string>();
                    foreach (var fp in sf.Properties)
                    {
                        if (fp.Name.Text == "Key")
                        {
                            key = fp.Tag?.GenericValue?.ToString();
                        }
                        else if (fp.Name.Text == "Texts" && fp.Tag?.GenericValue is UScriptArray tarr)
                        {
                            foreach (var t in tarr.Properties)
                                texts.Add(t?.GenericValue?.ToString() ?? "");
                        }
                    }
                    if (!string.IsNullOrEmpty(key) && seen.Add(key))
                        entries.Add(new Dictionary<string, object> { ["key"] = key, ["texts"] = texts });
                }
            }
        }
        if (languages.Count == 0 && entries.Count == 0) return null;
        return new Dictionary<string, object>
        {
            ["languages"] = languages,
            ["entry_count"] = entries.Count,
            ["entries"] = entries,
        };
    }

    private static bool IsMovieSceneNoise(string exportType, List<string> hierarchy)
    {
        if (string.IsNullOrEmpty(exportType)) return false;
        if (exportType.StartsWith("MovieScene", StringComparison.Ordinal)) return true;
        if (exportType is "CompiledData" or "MovieSceneCompiledData" or "MovieSceneBuiltInEasingFunction") return true;
        return hierarchy.Any(h => h.StartsWith("MovieScene", StringComparison.Ordinal));
    }

    private static string SafePropertyType(FPropertyTag p)
    {
        try
        {
            string t = p.PropertyType.Text;
            if (!string.IsNullOrEmpty(t)) return t;
        }
        catch { /* fall through */ }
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
                return SummarizeText(ft);
            case FScriptStruct fs:
                return fs.StructType is FStructFallback fb
                    ? SummarizeStruct(fb, depth)
                    : TrimText(fs.StructType?.ToString() ?? "FScriptStruct", MaxStringLength);
            case FInstancedStruct fi:
                if (fi.ScriptStruct?.StructType is FStructFallback isfb) return SummarizeStruct(isfb, depth);
                if (fi.NonConstStruct != null) return SummarizeStruct(fi.NonConstStruct, depth);
                return "FInstancedStruct";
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

    private static Dictionary<string, object> SummarizeText(FText ft)
    {
        var d = new Dictionary<string, object>
        {
            ["kind"] = "FText",
            ["history"] = ft.HistoryType.ToString(),
        };
        switch (ft.TextHistory)
        {
            case FTextHistory.StringTableEntry ste:
                d["table"] = ste.TableId.Text;
                d["key"] = TrimText(ste.Key ?? "", MaxStringLength);
                if (!string.IsNullOrEmpty(ste.SourceString)) d["source"] = TrimText(ste.SourceString, MaxStringLength);
                if (!string.IsNullOrEmpty(ste.LocalizedString)) d["localized"] = TrimText(ste.LocalizedString, MaxStringLength);
                break;
            case FTextHistory.None none:
                if (!string.IsNullOrEmpty(none.CultureInvariantString)) d["text"] = TrimText(none.CultureInvariantString, MaxStringLength);
                break;
            case FTextHistory.Base b:
                if (!string.IsNullOrEmpty(b.Namespace)) d["namespace"] = TrimText(b.Namespace, 120);
                if (!string.IsNullOrEmpty(b.Key)) d["key"] = TrimText(b.Key, MaxStringLength);
                if (!string.IsNullOrEmpty(b.SourceString)) d["source"] = TrimText(b.SourceString, MaxStringLength);
                if (!string.IsNullOrEmpty(b.LocalizedString)) d["localized"] = TrimText(b.LocalizedString, MaxStringLength);
                break;
            default:
                if (!string.IsNullOrEmpty(ft.Text)) d["text"] = TrimText(ft.Text, MaxStringLength);
                break;
        }
        return d;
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
        return key;
    }

    private static string Sha256Hex(byte[] data)
    {
        using var sha = SHA256.Create();
        return Convert.ToHexString(sha.ComputeHash(data)).ToLowerInvariant();
    }

    private static void PrintUsage()
    {
        Console.WriteLine("Usage: UiProbe [--paks <dir>] [--out <json>] [--exe <shipping.exe>] [--mappings <file.usmap>] [--game <EGame>]");
        Console.WriteLine($"  --paks      default {DefaultPaks}");
        Console.WriteLine("  --out       output JSON (default %TEMP%\\dgps4_b06_ui_probe.json)");
        Console.WriteLine("  --exe       default <paks>\\..\\..\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe");
        Console.WriteLine("  --mappings  optional pre-generated .usmap; otherwise generated from --exe into %TEMP%");
        Console.WriteLine($"  --game      default {DefaultGame}");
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
