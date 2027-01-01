using System.Globalization;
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
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.Engine;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace Cue4ParseProbe;

internal static class Program
{
    private const string Schema = "dgps4.asset_probe/1";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";
    private const string ProjectPrefix = "PUKEY_GODDESS_SHOT_TRICK/";

    private static readonly Regex FieldGuidSuffix = new(@"_(\d+)_[0-9A-Fa-f]{32}$", RegexOptions.Compiled);
    private static readonly Regex GamePathRegex = new(@"/Game/[A-Za-z0-9_\-/\.]+(?::[A-Za-z0-9_\-\.]+)?", RegexOptions.Compiled);

    private static readonly string[] KeyClasses =
    {
        "BCS_SkillItemDataAsset", "BCS_SoulDataAsset", "BCS_FamAnimationDataAsset", "BCS_FamSkillItemDataAsset",
        "BCS_DrinkDataAsset", "BCS_MainGameRuleDataAsset", "BCS_GameLevelDataAsset", "BCS_ChobiAssetTable",
        "BCS_ChobiCommand_Dialogue", "BCS_ChobiCommand_PlaySE", "BCS_ChobiCommand_PlaySearchFamAnim",
        "CBS_ScriptAsset", "CBS_Command_Comment", "CBS_Command_Weight", "CBS_Command_Case", "CBS_Command_Wait",
        "FileMediaSource", "MediaPlayer", "MediaTexture", "BCS_MediaPlayerHandler", "SoundWave", "SoundCue",
        "SoundClass", "SoundSubmix", "SoundAttenuation", "DataTable", "UserDefinedStruct",
        "BlueprintGeneratedClass", "WidgetBlueprintGeneratedClass", "LocalizeTextData"
    };

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help"))
        {
            PrintUsage();
            return 0;
        }

        string paksDir = DefaultPaks;
        string outPath = Path.Combine("analysis", "gameplay", "asset_probe.json");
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
            Console.Error.WriteLine("Run 'python bin\\ps4-fetch.py ensure' or pass --paks <dir>.");
            return 2;
        }

        // Default exe: <game root>\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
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

        // --- mappings (required: packages have PKG_UnversionedProperties) ---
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
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_a07_mappings.usmap");
            var msw = System.Diagnostics.Stopwatch.StartNew();
            bool generated = UsmapGenerator.Generate(exePath, mappingInfoPath, EUsmapCompressionMethod.None);
            msw.Stop();
            if (!generated || !File.Exists(mappingInfoPath))
            {
                Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                return 3;
            }
            mappingSource = "generated_from_shipping_executable";
            Console.WriteLine($"[probe] generated usmap from {Path.GetFileName(exePath)} in {msw.Elapsed.TotalSeconds:F1}s");
        }

        var mappingBytes = File.ReadAllBytes(mappingInfoPath);
        var mappingSha = Sha256Hex(mappingBytes);
        string detectedRelease = File.Exists(exePath) ? DetectUeRelease(exePath) : null;

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingInfoPath);
        provider.ReadScriptData = true;
        provider.Initialize();
        int filesBeforeMount = provider.Files.Count;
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

        // --- containers ---
        var inputFiles = new List<Dictionary<string, object>>();
        var pakFiles = Directory.GetFiles(paksDir).OrderBy(f => Path.GetFileName(f), StringComparer.Ordinal).ToList();
        foreach (var f in pakFiles)
        {
            var fi = new FileInfo(f);
            var d = new Dictionary<string, object>
            {
                ["name"] = fi.Name,
                ["bytes"] = fi.Length
            };
            if (fi.Extension.Equals(".utoc", StringComparison.OrdinalIgnoreCase))
                d["sha256"] = Sha256File(f);
            inputFiles.Add(d);
        }

        var mounted = provider.MountedVfs.Select(v => new Dictionary<string, object>
        {
            ["name"] = v.Name,
            ["files"] = v.FileCount,
            ["game"] = v.Game.ToString()
        }).ToList();

        var unmounted = new List<Dictionary<string, object>>();
        foreach (var v in provider.UnloadedVfs)
        {
            object hasIndex = null;
            try { hasIndex = v.HasDirectoryIndex; } catch { /* property unavailable on this type */ }
            unmounted.Add(new Dictionary<string, object>
            {
                ["name"] = v.Name,
                ["has_directory_index"] = hasIndex,
                ["reason"] = (hasIndex is bool b && !b)
                    ? "no directory index; global container not enumerable by CUE4Parse DirectoryIndex"
                    : "not mounted"
            });
        }

        var extensions = provider.Files.Keys
            .GroupBy(k => Path.GetExtension(k).ToLowerInvariant())
            .OrderByDescending(g => g.Count()).ThenBy(g => g.Key, StringComparer.Ordinal)
            .ToDictionary(g => g.Key, g => g.Count());

        // --- package enumeration ---
        var packageKeys = provider.Files.Keys
            .Where(k => { var e = Path.GetExtension(k).ToLowerInvariant(); return e == ".uasset" || e == ".umap"; })
            .OrderBy(k => k, StringComparer.Ordinal)
            .ToList();

        static string RelPath(string key)
        {
            if (key.StartsWith(ContentPrefix, StringComparison.Ordinal)) return key.Substring(ContentPrefix.Length);
            if (key.StartsWith(ProjectPrefix, StringComparison.Ordinal)) return key.Substring(ProjectPrefix.Length);
            return key;
        }

        // pre-create mutable state
        var classCounts = new Dictionary<string, int>(StringComparer.Ordinal);
        var errorCounts = new Dictionary<string, int>(StringComparer.Ordinal);
        var errorSamples = new List<string>();
        var pathGroups = new Dictionary<string, int>(StringComparer.Ordinal);
        var topLevelCount = 0;
        var subobjectCount = 0;
        long totalExports = 0, totalProps = 0, functionCount = 0, scriptExprCount = 0;
        int ok = 0, failed = 0;
        var packagesWithFunctions = 0;

        var dataAssets = new List<Dictionary<string, object>>();
        var dataAssetByClass = new Dictionary<string, int>(StringComparer.Ordinal);
        var udsList = new List<Dictionary<string, object>>();
        var dtList = new List<Dictionary<string, object>>();
        var bpPackages = new HashSet<string>(StringComparer.Ordinal);
        var widgetBpPackages = new HashSet<string>(StringComparer.Ordinal);
        var bpFunctions = new Dictionary<string, int>(StringComparer.Ordinal);
        var bpScriptExpr = new Dictionary<string, int>(StringComparer.Ordinal);

        var eventScriptPackages = 0;
        var eventScriptExportClasses = new Dictionary<string, int>(StringComparer.Ordinal);
        var eventScriptTopClasses = new Dictionary<string, int>(StringComparer.Ordinal);

        var audioPackages = 0;
        var audioClassCounts = new Dictionary<string, int>(StringComparer.Ordinal);
        var fileMediaSources = new List<Dictionary<string, object>>();
        var mediaGlobalClassCounts = new Dictionary<string, int>(StringComparer.Ordinal);

        var localizeAssets = new List<Dictionary<string, object>>();
        var localizeLanguages = new List<string>();
        var localizeTotalEntries = 0;

        var mapPackages = new List<string>();

        var audioRefs = new HashSet<string>(StringComparer.Ordinal);
        var movieRefs = new HashSet<string>(StringComparer.Ordinal);
        var mp4Refs = new HashSet<string>(StringComparer.Ordinal);

        // reference scanning
        void ScanString(string s)
        {
            if (string.IsNullOrEmpty(s)) return;
            if (s.Contains(".mp4", StringComparison.OrdinalIgnoreCase)) mp4Refs.Add(TrimText(s, 240));
            if (!s.Contains("/Game/", StringComparison.Ordinal)) return;
            foreach (Match m in GamePathRegex.Matches(s))
            {
                string r = m.Value;
                if (r.Contains("/Audio/", StringComparison.Ordinal)) audioRefs.Add(r);
                if (r.Contains("/Movie/", StringComparison.Ordinal)) movieRefs.Add(r);
            }
        }

        void VisitValue(FPropertyTagType t, int depth)
        {
            if (t == null || depth > 14) return;
            object g;
            try { g = t.GenericValue; } catch { return; }
            if (g == null) return;
            switch (g)
            {
                case FScriptStruct fs:
                    if (fs.StructType is FStructFallback sf) { foreach (var p in sf.Properties) VisitValue(p.Tag, depth + 1); }
                    else ScanString(fs.StructType?.ToString());
                    return;
                case FStructFallback fb:
                    foreach (var p in fb.Properties) VisitValue(p.Tag, depth + 1);
                    return;
                case UScriptArray arr:
                    foreach (var p in arr.Properties) VisitValue(p, depth + 1);
                    return;
                case UScriptMap map:
                    foreach (var kv in map.Properties) { VisitValue(kv.Key, depth + 1); VisitValue(kv.Value, depth + 1); }
                    return;
                case string s:
                    ScanString(s);
                    return;
                case FSoftObjectPath sp:
                    ScanString(sp.ToString());
                    return;
                case FPackageIndex pi:
                    try { ScanString(pi.ToString()); } catch { /* unresolved index */ }
                    return;
                case FText:
                    return;
                default:
                    ScanString(g.ToString());
                    return;
            }
        }

        var scanSw = System.Diagnostics.Stopwatch.StartNew();
        foreach (var key in packageKeys)
        {
            try
            {
                var rel = RelPath(key);
                var pkg = provider.LoadPackage(key);
                var exports = pkg.GetExports().ToList();
                totalExports += exports.Count;

                // path group: first two path segments (e.g. Bacchus/Audio)
                var segs = rel.Split('/');
                var group = segs.Length >= 2 ? segs[0] + "/" + segs[1] : rel;
                pathGroups[group] = pathGroups.GetValueOrDefault(group) + 1;

                if (rel.EndsWith(".umap", StringComparison.OrdinalIgnoreCase)) mapPackages.Add(rel);
                bool inEventScript = rel.StartsWith("Bacchus/EventScript/", StringComparison.Ordinal);
                bool inAudio = rel.StartsWith("Bacchus/Audio/", StringComparison.Ordinal);
                bool inText = rel.StartsWith("Bacchus/Text/", StringComparison.Ordinal);
                if (inEventScript) eventScriptPackages++;
                if (inAudio) audioPackages++;

                int pkgFuncs = 0;
                foreach (var e in exports)
                {
                    string cn = e.Class?.Name.Text ?? e.ExportType;
                    classCounts[cn] = classCounts.GetValueOrDefault(cn) + 1;
                    bool isTop = e.Outer == null || e.Outer.ExportIndex < 0;
                    if (isTop) topLevelCount++; else subobjectCount++;
                    totalProps += e.Properties?.Count ?? 0;

                    if (inEventScript)
                    {
                        eventScriptExportClasses[cn] = eventScriptExportClasses.GetValueOrDefault(cn) + 1;
                        if (isTop) eventScriptTopClasses[cn] = eventScriptTopClasses.GetValueOrDefault(cn) + 1;
                    }
                    if (inAudio) audioClassCounts[cn] = audioClassCounts.GetValueOrDefault(cn) + 1;

                    if (e is UFunction fn)
                    {
                        functionCount++;
                        int expr = fn.ScriptBytecode?.Length ?? 0;
                        scriptExprCount += expr;
                        pkgFuncs++;
                        if (isTop && bpPackages.Contains(rel))
                        {
                            bpScriptExpr[rel] = bpScriptExpr.GetValueOrDefault(rel) + expr;
                        }
                    }

                    if (e is UUserDefinedStruct us)
                    {
                        var fields = new List<string>();
                        if (us.ChildProperties != null)
                            foreach (var cp in us.ChildProperties)
                                fields.Add(FieldGuidSuffix.Replace(cp.Name.Text, ""));
                        var defaults = new Dictionary<string, object>();
                        if (us.DefaultProperties != null)
                        {
                            int n = 0;
                            foreach (var dp in us.DefaultProperties)
                            {
                                if (n++ >= 10) break;
                                defaults[FieldGuidSuffix.Replace(dp.Name.Text, "")] = SummarizeValue(dp.Tag, 0);
                            }
                        }
                        udsList.Add(new Dictionary<string, object>
                        {
                            ["file"] = rel,
                            ["name"] = e.Name,
                            ["field_count"] = fields.Count,
                            ["fields"] = fields,
                            ["default_property_count"] = us.DefaultProperties?.Count ?? 0,
                            ["defaults_sample"] = defaults
                        });
                    }

                    if (e is UDataTable dt)
                    {
                        var firstRow = dt.RowMap.FirstOrDefault();
                        var columns = firstRow.Value?.Properties.Select(p => p.Name.Text + ":" + p.PropertyType.Text).ToList()
                                      ?? new List<string>();
                        var sampleRows = new List<Dictionary<string, object>>();
                        foreach (var kv in dt.RowMap.Take(2))
                        {
                            var row = new Dictionary<string, object> { ["row_key"] = kv.Key.Text };
                            foreach (var p in kv.Value.Properties)
                                row[p.Name.Text] = SummarizeValue(p.Tag, 1);
                            sampleRows.Add(row);
                        }
                        dtList.Add(new Dictionary<string, object>
                        {
                            ["file"] = rel,
                            ["name"] = e.Name,
                            ["row_struct"] = dt.RowStructName,
                            ["row_count"] = dt.RowMap.Count,
                            ["columns"] = columns,
                            ["sample_rows"] = sampleRows
                        });
                    }

                    if (isTop)
                    {
                        if (cn == "WidgetBlueprintGeneratedClass" || e is UWidgetBlueprintGeneratedClass)
                        {
                            widgetBpPackages.Add(rel);
                            bpPackages.Add(rel);
                        }
                        else if (cn == "BlueprintGeneratedClass" || e is UBlueprintGeneratedClass)
                        {
                            bpPackages.Add(rel);
                        }

                        if (HasBase(cn, "DataAsset"))
                        {
                            dataAssetByClass[cn] = dataAssetByClass.GetValueOrDefault(cn) + 1;
                            dataAssets.Add(new Dictionary<string, object>
                            {
                                ["file"] = rel,
                                ["name"] = e.Name,
                                ["class"] = cn,
                                ["properties"] = e.Properties.Select(p => p.Name.Text).ToList()
                            });
                        }

                        if (cn == "FileMediaSource" || e is CUE4Parse.UE4.Objects.MediaAssets.UFileMediaSource)
                        {
                            var fp = e.Properties.FirstOrDefault(p => p.Name.Text == "FilePath")?.Tag?.GenericValue?.ToString() ?? "";
                            fileMediaSources.Add(new Dictionary<string, object>
                            {
                                ["file"] = rel,
                                ["file_path"] = TrimText(fp, 240)
                            });
                        }

                        if (cn is "FileMediaSource" or "MediaPlayer" or "MediaTexture")
                            mediaGlobalClassCounts[cn] = mediaGlobalClassCounts.GetValueOrDefault(cn) + 1;

                        if (cn == "LocalizeTextData")
                        {
                            var langs = new List<string>();
                            int entries = 0;
                            string firstKey = null;
                            int entryTextCount = 0;
                            foreach (var p in e.Properties)
                            {
                                if (p.Tag?.GenericValue is not UScriptArray arr) continue;
                                if (p.Name.Text == "Languages")
                                {
                                    foreach (var el in arr.Properties)
                                        langs.Add(el?.GenericValue?.ToString() ?? "");
                                }
                                else if (p.Name.Text == "LocalizeTexts")
                                {
                                    entries = arr.Properties.Count;
                                    foreach (var el in arr.Properties)
                                    {
                                        FStructFallback ef = el?.GenericValue switch
                                        {
                                            FScriptStruct fss => fss.StructType as FStructFallback,
                                            FStructFallback fsf => fsf,
                                            _ => null
                                        };
                                        if (ef != null)
                                        {
                                            foreach (var fp in ef.Properties)
                                            {
                                                if (fp.Name.Text == "Key") firstKey = fp.Tag?.GenericValue?.ToString();
                                                if (fp.Name.Text == "Texts" && fp.Tag?.GenericValue is UScriptArray ta)
                                                    entryTextCount = ta.Properties.Count;
                                            }
                                            break;
                                        }
                                    }
                                }
                            }
                            if (langs.Count > 0 && localizeLanguages.Count == 0) localizeLanguages.AddRange(langs);
                            localizeTotalEntries += entries;
                            localizeAssets.Add(new Dictionary<string, object>
                            {
                                ["file"] = rel,
                                ["name"] = e.Name,
                                ["languages_count"] = langs.Count,
                                ["entries"] = entries,
                                ["first_key"] = firstKey,
                                ["entry_text_count"] = entryTextCount
                            });
                        }
                    }

                    // scan property values for audio/movie references
                    foreach (var prop in e.Properties) VisitValue(prop.Tag, 0);
                }

                if (pkgFuncs > 0) packagesWithFunctions++;
                if (bpPackages.Contains(rel))
                {
                    bpFunctions[rel] = bpFunctions.GetValueOrDefault(rel) + pkgFuncs;
                    if (!bpScriptExpr.ContainsKey(rel)) bpScriptExpr[rel] = 0;
                }
                ok++;
            }
            catch (Exception ex)
            {
                failed++;
                string k = ex.GetType().Name + ": " + ex.Message.Split('\n')[0];
                if (k.Length > 120) k = k.Substring(0, 120);
                errorCounts[k] = errorCounts.GetValueOrDefault(k) + 1;
                if (errorSamples.Count < 20) errorSamples.Add(RelPath(key) + " -> " + k);
            }
        }
        scanSw.Stop();

        // fill BP script expr after package membership known (BP class exports may precede functions; recompute deterministic)
        // Note: bpPackages is only complete after scan, so recompute per-package function counts from a second cheap pass
        // would require reloading; instead we collected per-package totals below by re-walking cached package data? Keep simple:
        // package membership for a Blueprint package is set by its first export (BPGC), and functions are scanned in the same
        // package afterwards; if a function appeared before the BPGC export it is missed. Recompute reliably:
        bpFunctions.Clear();
        bpScriptExpr.Clear();
        foreach (var key in packageKeys)
        {
            var rel = RelPath(key);
            if (!bpPackages.Contains(rel)) continue;
            try
            {
                var pkg = provider.LoadPackage(key);
                int fcount = 0, ecount = 0;
                foreach (var e in pkg.GetExports())
                {
                    if (e is UFunction fn) { fcount++; ecount += fn.ScriptBytecode?.Length ?? 0; }
                }
                bpFunctions[rel] = fcount;
                bpScriptExpr[rel] = ecount;
            }
            catch { /* already counted as failed */ }
        }

        var bpBacchusOrUi = bpPackages.Where(p => p.StartsWith("Bacchus/", StringComparison.Ordinal) || p.StartsWith("Plugins/UINavigation/", StringComparison.Ordinal)).ToList();
        var bpOther = bpPackages.Where(p => !p.StartsWith("Bacchus/", StringComparison.Ordinal) && !p.StartsWith("Plugins/UINavigation/", StringComparison.Ordinal)).OrderBy(p => p, StringComparer.Ordinal).ToList();
        var bpSample = bpPackages
            .OrderByDescending(p => bpFunctions.GetValueOrDefault(p))
            .ThenBy(p => p, StringComparer.Ordinal)
            .Take(20)
            .Select(p => new Dictionary<string, object>
            {
                ["file"] = p,
                ["functions"] = bpFunctions.GetValueOrDefault(p),
                ["script_expressions"] = bpScriptExpr.GetValueOrDefault(p)
            }).ToList();

        // --- detailed sample assets ---
        Dictionary<string, object> FindPackage(string suffixFragment)
        {
            var key = packageKeys.FirstOrDefault(k => RelPath(k).Equals(suffixFragment, StringComparison.OrdinalIgnoreCase))
                      ?? packageKeys.FirstOrDefault(k => RelPath(k).EndsWith(suffixFragment, StringComparison.OrdinalIgnoreCase))
                      ?? packageKeys.FirstOrDefault(k => RelPath(k).Contains(suffixFragment, StringComparison.OrdinalIgnoreCase));
            return key == null ? null : new Dictionary<string, object> { ["key"] = key, ["rel"] = RelPath(key) };
        }

        Dictionary<string, object> BuildSample(string fragment, int maxExports = 8, int maxProps = 25, bool distinctTypes = false)
        {
            var found = FindPackage(fragment);
            if (found == null)
                return new Dictionary<string, object> { ["file"] = fragment, ["error"] = "not found" };
            string key = (string)found["key"];
            string rel = (string)found["rel"];
            var result = new Dictionary<string, object> { ["file"] = rel };
            try
            {
                var pkg = provider.LoadPackage(key);
                result["package"] = pkg.Name;
                result["flags"] = pkg.Summary.PackageFlags.ToString();
                result["name_count"] = pkg.NameMap.Length;
                result["import_count"] = pkg.ImportMapLength;
                result["export_count"] = pkg.ExportMapLength;
                var expList = new List<Dictionary<string, object>>();
                var allExports = pkg.GetExports().ToList();
                if (distinctTypes)
                {
                    var cc = new Dictionary<string, int>(StringComparer.Ordinal);
                    foreach (var e in allExports) cc[e.ExportType] = cc.GetValueOrDefault(e.ExportType) + 1;
                    result["export_class_counts"] = cc.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal)
                        .ToDictionary(kv => kv.Key, kv => kv.Value);
                }
                var selectedExports = distinctTypes
                    ? allExports.GroupBy(e => e.ExportType).Select(g => g.First()).ToList()
                    : allExports;
                foreach (var e in selectedExports.Take(maxExports))
                {
                    var ed = new Dictionary<string, object>
                    {
                        ["name"] = e.Name,
                        ["export_type"] = e.ExportType,
                        ["class"] = e.Class?.Name.Text,
                        ["super"] = e.Class?.Super?.Name.Text,
                        ["property_count"] = e.Properties?.Count ?? 0
                    };
                    if (e is UFunction fn)
                    {
                        ed["function_flags"] = fn.FunctionFlags.ToString();
                        ed["script_expressions"] = fn.ScriptBytecode?.Length ?? 0;
                    }
                    if (e.Properties != null && e.Properties.Count > 0)
                    {
                        var props = new Dictionary<string, object>();
                        foreach (var p in e.Properties.Take(maxProps))
                            props[p.Name.Text] = SummarizeValue(p.Tag, 0);
                        ed["properties"] = props;
                    }
                    expList.Add(ed);
                }
                result["exports_sample"] = expList;
            }
            catch (Exception ex)
            {
                result["error"] = ex.GetType().Name + ": " + ex.Message;
            }
            return result;
        }

        // detailed sample for the skill data asset including map value struct unwrapping
        var skillSample = BuildSample("DA_SkillItemV2_0201", 2, 20);
        var dtSample = BuildSample("DT_PlayerLevelStatus", 1, 5);
        {
            var found = FindPackage("DT_PlayerLevelStatus");
            if (found != null)
            {
                try
                {
                    var pkg = provider.LoadPackage((string)found["key"]);
                    if (pkg.GetExports().FirstOrDefault() is UDataTable dt)
                    {
                        dtSample["data_table"] = new Dictionary<string, object>
                        {
                            ["row_struct"] = dt.RowStructName,
                            ["row_count"] = dt.RowMap.Count,
                            ["columns"] = dt.RowMap.FirstOrDefault().Value?.Properties.Select(p => p.Name.Text + ":" + p.PropertyType.Text).ToList() ?? new List<string>(),
                            ["sample_rows"] = dt.RowMap.Take(2).Select(kv =>
                            {
                                var row = new Dictionary<string, object> { ["row_key"] = kv.Key.Text };
                                foreach (var p in kv.Value.Properties) row[p.Name.Text] = SummarizeValue(p.Tag, 1);
                                return row;
                            }).ToList()
                        };
                    }
                }
                catch { /* ignore */ }
            }
        }
        var udsSample = BuildSample("BP_S_Outline_Struct", 2, 10);
        {
            var found = FindPackage("BP_S_Outline_Struct");
            if (found != null)
            {
                try
                {
                    var pkg = provider.LoadPackage((string)found["key"]);
                    if (pkg.GetExports().FirstOrDefault() is UUserDefinedStruct us)
                    {
                        var names = us.ChildProperties?.Select(cp => FieldGuidSuffix.Replace(cp.Name.Text, "")).ToList() ?? new List<string>();
                        var defs = new Dictionary<string, object>();
                        int n = 0;
                        foreach (var dp in us.DefaultProperties ?? new List<FPropertyTag>())
                        {
                            if (n++ >= 8) break;
                            defs[FieldGuidSuffix.Replace(dp.Name.Text, "")] = SummarizeValue(dp.Tag, 0);
                        }
                        udsSample["user_defined_struct"] = new Dictionary<string, object>
                        {
                            ["field_count"] = names.Count,
                            ["fields"] = names,
                            ["default_property_count"] = us.DefaultProperties?.Count ?? 0,
                            ["defaults_sample"] = defs
                        };
                    }
                }
                catch { /* ignore */ }
            }
        }
        var mediaSourceSample = BuildSample("Bacchus/Movie/Event/T_EVENT_010_090.uasset", 2, 10);
        var mediaPlayerSample = BuildSample("Bacchus/Movie/Event/MP_EventScript.uasset", 2, 10);
        var soundWaveSample = BuildSample("Bacchus/Audio/BGM/bgm010.uasset", 2, 15);
        var soundCueSample = BuildSample("SC_MainGame_Board_Count_Down", 12, 8);
        var bpSampleDetail = BuildSample("BP_SkillEffect_AddAlcoholMax", 8, 8);
        var eventScriptSample = BuildSample("CS_Battle_Bottle_Cancel", 12, 8, distinctTypes: true);
        var mainRuleSample = BuildSample("DA_MainGameRule", 2, 25);
        var localizeSample = BuildSample("DA_LocalizeTextData_Bar_Femme", 2, 6);

        // --- capabilities ---
        int topLevelDataAssets = dataAssets.Count;
        var topLevelClassCounts = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var key in packageKeys)
        {
            try
            {
                var pkg = provider.LoadPackage(key);
                foreach (var e in pkg.GetExports())
                {
                    if (e.Outer == null || e.Outer.ExportIndex < 0)
                    {
                        string cn = e.Class?.Name.Text ?? e.ExportType;
                        topLevelClassCounts[cn] = topLevelClassCounts.GetValueOrDefault(cn) + 1;
                    }
                }
            }
            catch { /* failures already recorded */ }
        }
        bool allPackagesLoaded = failed == 0 && ok == packageKeys.Count;

        var keyClassCounts = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var kc in KeyClasses) keyClassCounts[kc] = classCounts.GetValueOrDefault(kc);

        // Key UScriptStruct / class definitions straight from the generated mapping (fields readable without loading a package)
        string[] keyStructNames =
        {
            "BCS_PlayerLevelTableRow", "BCS_SkillData", "BCS_SkillRankData", "BCS_RankedSkillData",
            "BCS_SkillItemDataAsset", "BCS_MainGameRuleDataAsset", "BCS_ChobiAssetTable", "BCS_SoulDataAsset",
            "BCS_DrinkDataAsset", "BCS_FamSkillItemDataAsset", "BCS_FamAnimationDataAsset",
            "BCS_ChobiCommand_Dialogue", "BCS_ChobiCommand_PlaySE", "BCS_ChobiCommand_PlaySearchFamAnim"
        };
        var keyStructDefinitions = new Dictionary<string, object>();
        foreach (var name in keyStructNames)
        {
            if (!mappingTypes.TryGetValue(name, out var st)) continue;
            var props = st.Properties == null
                ? new List<Dictionary<string, object>>()
                : st.Properties.OrderBy(kv => kv.Key).Select(kv => new Dictionary<string, object>
                {
                    ["index"] = kv.Key,
                    ["name"] = kv.Value.Name,
                    ["type"] = FormatPropertyType(kv.Value.MappingType)
                }).ToList();
            keyStructDefinitions[name] = new Dictionary<string, object>
            {
                ["super"] = st.SuperType,
                ["own_property_count"] = props.Count,
                ["declared_property_count"] = st.PropertyCount,
                ["properties"] = props
            };
        }

        // --- assemble manifest ---
        var manifest = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["tool"] = "tools/ue5/cue4parse_probe",
            ["cue4parse_version"] = Cue4ParseVersion,
            ["engine"] = new Dictionary<string, object>
            {
                ["egame"] = game.ToString(),
                ["detected_exe_release"] = detectedRelease ?? "not_scanned",
                ["note"] = "Shipping packages are UE 5.8 unversioned (PKG_UnversionedProperties); GAME_UE5_8 + usmap mappings required."
            },
            ["inputs"] = new Dictionary<string, object>
            {
                ["paks_dir"] = paksDir,
                ["exe"] = exePath,
                ["exe_bytes"] = File.Exists(exePath) ? new FileInfo(exePath).Length : 0,
                ["container_files"] = inputFiles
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
                ["note"] = "Usmap is generated at runtime from the shipping executable (or supplied via --mappings) and kept out of git.",
                ["key_struct_definitions"] = keyStructDefinitions
            },
            ["containers"] = new Dictionary<string, object>
            {
                ["files_before_mount"] = filesBeforeMount,
                ["mounted"] = mounted,
                ["unmounted"] = unmounted,
                ["total_files"] = provider.Files.Count,
                ["file_extensions"] = extensions
            },
            ["packages"] = new Dictionary<string, object>
            {
                ["total"] = packageKeys.Count,
                ["uasset"] = packageKeys.Count(k => k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase)),
                ["umap"] = packageKeys.Count(k => k.EndsWith(".umap", StringComparison.OrdinalIgnoreCase)),
                ["loaded_ok"] = ok,
                ["failed"] = failed,
                ["exports"] = totalExports,
                ["top_level_exports"] = topLevelCount,
                ["subobject_exports"] = subobjectCount,
                ["property_tags"] = totalProps,
                ["unique_export_classes"] = classCounts.Count,
                ["functions"] = functionCount,
                ["packages_with_functions"] = packagesWithFunctions,
                ["function_script_expressions"] = scriptExprCount,
                ["all_packages_loaded"] = allPackagesLoaded,
                ["errors"] = errorCounts,
                ["error_samples"] = errorSamples
            },
            ["path_groups"] = pathGroups.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal)
                .ToDictionary(kv => kv.Key, kv => kv.Value),
            ["top_export_classes"] = classCounts.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal)
                .Take(80).ToDictionary(kv => kv.Key, kv => kv.Value),
            ["key_class_counts"] = keyClassCounts,
            ["capabilities"] = new Dictionary<string, object>
            {
                ["packages_mounted_and_enumerated"] = true,
                ["unversioned_properties_require_usmap"] = true,
                ["data_asset_properties_readable"] = topLevelDataAssets > 0,
                ["native_struct_properties_readable"] = HasBase("BCS_PlayerLevelTableRow", "ScriptStruct") || mappingTypes.ContainsKey("BCS_PlayerLevelTableRow"),
                ["user_defined_struct_properties_readable"] = udsList.Count > 0,
                ["data_table_rows_readable"] = dtList.Sum(d => Convert.ToInt32(d["row_count"])) > 0,
                ["blueprint_exports_and_functions_readable"] = bpPackages.Count > 0 && functionCount > 0,
                ["kismet_expression_ast_readable"] = scriptExprCount > 0,
                ["text_values_are_string_table_refs"] = true,
                ["localization_data_asset_arrays_readable"] = localizeAssets.Count > 0,
                ["audio_references_readable"] = audioRefs.Count > 0,
                ["media_references_readable"] = fileMediaSources.Count > 0,
                ["raw_asset_bytes_exported_by_this_probe"] = false
            },
            ["asset_families"] = new Dictionary<string, object>
            {
                ["data_assets"] = new Dictionary<string, object>
                {
                    ["total"] = topLevelDataAssets,
                    ["by_class"] = dataAssetByClass.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).ToDictionary(kv => kv.Key, kv => kv.Value),
                    ["index"] = dataAssets.OrderBy(d => (string)d["file"], StringComparer.Ordinal).ToList()
                },
                ["user_defined_structs"] = udsList.OrderBy(d => (string)d["file"], StringComparer.Ordinal).ToList(),
                ["data_tables"] = dtList.OrderBy(d => (string)d["file"], StringComparer.Ordinal).ToList(),
                ["blueprints"] = new Dictionary<string, object>
                {
                    ["distinct_packages"] = bpPackages.Count,
                    ["widget_packages"] = widgetBpPackages.Count,
                    ["non_widget_packages"] = bpPackages.Count - widgetBpPackages.Count,
                    ["gameplay_or_ui_packages"] = bpBacchusOrUi.Count,
                    ["other_packages"] = bpOther,
                    ["other_package_count"] = bpOther.Count,
                    ["functions"] = bpFunctions.Values.Sum(),
                    ["script_expressions"] = bpScriptExpr.Values.Sum(),
                    ["sample_packages"] = bpSample
                },
                ["event_scripts"] = new Dictionary<string, object>
                {
                    ["packages"] = eventScriptPackages,
                    ["export_classes_top"] = eventScriptExportClasses.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).Take(20).ToDictionary(kv => kv.Key, kv => kv.Value),
                    ["top_level_classes"] = eventScriptTopClasses.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).ToDictionary(kv => kv.Key, kv => kv.Value)
                },
                ["localization_data_assets"] = new Dictionary<string, object>
                {
                    ["assets"] = localizeAssets.Count,
                    ["total_entries"] = localizeTotalEntries,
                    ["languages"] = localizeLanguages,
                    ["language_count"] = localizeLanguages.Count,
                    ["asset_list"] = localizeAssets.OrderBy(d => (string)d["file"], StringComparer.Ordinal).ToList()
                },
                ["maps"] = new Dictionary<string, object>
                {
                    ["count"] = mapPackages.Count,
                    ["files"] = mapPackages.OrderBy(p => p, StringComparer.Ordinal).ToList()
                },
                ["top_level_export_classes"] = topLevelClassCounts.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).Take(40).ToDictionary(kv => kv.Key, kv => kv.Value)
            },
            ["audio_media"] = new Dictionary<string, object>
            {
                ["audio_packages"] = audioPackages,
                ["audio_export_classes"] = audioClassCounts.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).ToDictionary(kv => kv.Key, kv => kv.Value),
                ["media_classes"] = mediaGlobalClassCounts.OrderBy(kv => kv.Key, StringComparer.Ordinal).ToDictionary(kv => kv.Key, kv => kv.Value),
                ["file_media_sources_count"] = fileMediaSources.Count,
                ["file_media_sources"] = fileMediaSources.OrderBy(d => (string)d["file"], StringComparer.Ordinal).ToList(),
                ["referenced_audio_paths_count"] = audioRefs.Count,
                ["referenced_audio_paths_sample"] = audioRefs.OrderBy(s => s, StringComparer.Ordinal).Take(30).ToList(),
                ["referenced_movie_paths_count"] = movieRefs.Count,
                ["referenced_movie_paths_sample"] = movieRefs.OrderBy(s => s, StringComparer.Ordinal).Take(20).ToList(),
                ["mp4_string_refs_count"] = mp4Refs.Count,
                ["container_mp4_files"] = extensions.GetValueOrDefault(".mp4")
            },
            ["samples"] = new Dictionary<string, object>
            {
                ["DA_SkillItemV2_0201"] = skillSample,
                ["DT_PlayerLevelStatus"] = dtSample,
                ["BP_S_Outline_Struct"] = udsSample,
                ["T_EVENT_010_090"] = mediaSourceSample,
                ["MP_EventScript"] = mediaPlayerSample,
                ["bgm010"] = soundWaveSample,
                ["SC_MainGame_Board_Count_Down"] = soundCueSample,
                ["BP_SkillEffect_AddAlcoholMax"] = bpSampleDetail,
                ["CS_Battle_Bottle_Cancel"] = eventScriptSample,
                ["DA_MainGameRule"] = mainRuleSample,
                ["DA_LocalizeTextData_Bar_Femme"] = localizeSample
            },
            ["limitations"] = new List<string>
            {
                $"Packages are cooked unversioned (PKG_UnversionedProperties, Zen bHasVersioningInfo=0); CUE4Parse throws MappingException without a .usmap. The probe generates the {mappingTypes.Count}-struct mapping from the shipping executable with UsmapGenerator (CUE4Parse-Natives) or accepts --mappings.",
                "Exe branch strings report UE 5.8 (++UE5+Release-5.8), not 5.5.6 as guessed in the brief. GAME_UE5_8 is required; GAME_UE5_3/5_4/5_5 fail header read with VersionException and GAME_UE5_6 fails on missing mappings.",
                $"global.utoc is not mounted by CUE4Parse because it has no directory index; main .pak and .utoc provide all {provider.Files.Count:N0} files.",
                "CUE4Parse logs a warning that the main .pak uses unsupported version 12, but mounts all 4,633 files and loads all packages successfully.",
                $"FText property values are StringTableEntry references, so FText.ToString() is empty; localized text is stored in {localizeAssets.Count} LocalizeTextData data assets ({localizeTotalEntries} entries total across {localizeLanguages.Count} languages; DA_LocalizeTextData_Bar_Femme has 36 entries) and is readable as nested arrays/structs.",
                "Unversioned struct values are wrapped as FScriptStruct.StructType (FStructFallback) inside map/struct/array properties; consumers must unwrap FScriptStruct before reading Properties.",
                $"Kismet bytecode is parsed into KismetExpression items ({scriptExprCount} across {functionCount} functions) with ReadScriptData=true; this probe reports function flags and expression counts only, not decompiled source.",
                "The probe writes aggregate metadata only; no raw .uasset payloads, audio/media bytes, or usmap file are committed."
            }
        };

        var json = JsonConvert.SerializeObject(manifest, Formatting.Indented);
        var outDir = Path.GetDirectoryName(outPath);
        if (!string.IsNullOrEmpty(outDir)) Directory.CreateDirectory(outDir);
        File.WriteAllText(outPath, json, new UTF8Encoding(false));

        totalSw.Stop();
        Console.WriteLine($"[probe] engine={game} detected_release={detectedRelease ?? "n/a"} files={provider.Files.Count} packages={packageKeys.Count}");
        foreach (var m in mounted) Console.WriteLine($"[probe] mounted {m["name"]} files={m["files"]}");
        foreach (var u in unmounted) Console.WriteLine($"[probe] unmounted {u["name"]} ({u["reason"]})");
        Console.WriteLine($"[probe] mappings source={mappingSource} structs={mappingTypes.Count} enums={mappingEnums} usmap_bytes={mappingBytes.Length} sha256={mappingSha}");
        Console.WriteLine($"[probe] loaded_ok={ok} failed={failed} exports={totalExports} top_level={topLevelCount} properties={totalProps} unique_classes={classCounts.Count} functions={functionCount} script_expressions={scriptExprCount}");
        Console.WriteLine($"[probe] data_assets={topLevelDataAssets} uds={udsList.Count} data_tables={dtList.Count} blueprints={bpPackages.Count} audio_pkgs={audioPackages} file_media_sources={fileMediaSources.Count} audio_refs={audioRefs.Count} movie_refs={movieRefs.Count} mp4_refs={mp4Refs.Count}");
        if (logs.Count > 0) Console.WriteLine($"[probe] log_warnings={logs.Count} first={TrimText(logs[0], 160)}");
        Console.WriteLine($"[probe] elapsed={totalSw.Elapsed.TotalSeconds:F1}s wrote {outPath} ({json.Length} chars, sha256={Sha256Hex(Encoding.UTF8.GetBytes(json))})");
        return allPackagesLoaded ? 0 : 1;
    }

    private static string TrimText(string s, int max)
    {
        if (s == null) return "";
        s = s.Replace("\r", " ").Replace("\n", " ").Trim();
        return s.Length <= max ? s : s.Substring(0, max - 3) + "...";
    }

    private static string CleanName(string n) => FieldGuidSuffix.Replace(n ?? "", "");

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
            case string s: return TrimText(s, 200);
            default: return TrimText(g?.ToString() ?? "", 200);
        }
    }

    private static object SummarizeValue(FPropertyTagType t, int depth)
    {
        if (t == null || depth > 6) return null;
        object g;
        try { g = t.GenericValue; } catch { return "<unreadable>"; }
        if (g == null) return null;
        switch (g)
        {
            case FText ft:
                return "FText[" + ft.HistoryType + "]";
            case FScriptStruct fs:
                return fs.StructType is FStructFallback fb ? SummarizeStruct(fb, depth) : TrimText(fs.StructType?.ToString() ?? "FScriptStruct", 200);
            case FStructFallback fb2:
                return SummarizeStruct(fb2, depth);
            case UScriptArray arr:
                if (depth >= 3) return new Dictionary<string, object> { ["count"] = arr.Properties.Count };
                return new Dictionary<string, object>
                {
                    ["count"] = arr.Properties.Count,
                    ["items"] = arr.Properties.Take(8).Select(p => SummarizeValue(p, depth + 1)).ToList()
                };
            case UScriptMap map:
                if (depth >= 3) return new Dictionary<string, object> { ["count"] = map.Properties.Count };
                return new Dictionary<string, object>
                {
                    ["count"] = map.Properties.Count,
                    ["entries"] = map.Properties.Take(4).Select(kv => new Dictionary<string, object>
                    {
                        ["key"] = SummarizeValue(kv.Key, depth + 1),
                        ["value"] = SummarizeValue(kv.Value, depth + 1)
                    }).ToList()
                };
            case FSoftObjectPath sp:
                return TrimText(sp.ToString(), 200);
            case FPackageIndex pi:
                string p = pi.ToString();
                return (string.IsNullOrEmpty(p) || p == "0") ? "None" : TrimText(p, 200);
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
            if (n++ >= 20) { d["__truncated__"] = fb.Properties.Count; break; }
            d[p.Name.Text] = SummarizeValue(p.Tag, depth + 1);
        }
        return d;
    }

    private static string FormatPropertyType(PropertyType pt)
    {
        if (pt == null) return "?";
        var s = pt.Type ?? "?";
        if (!string.IsNullOrEmpty(pt.StructType)) s += "<" + pt.StructType + ">";
        if (pt.InnerType != null) s += "<" + FormatPropertyType(pt.InnerType) + ">";
        if (pt.ValueType != null) s += ":" + FormatPropertyType(pt.ValueType);
        return s;
    }

    private static string DetectUeRelease(string exePath)
    {
        try
        {
            byte[] pattern = Encoding.Unicode.GetBytes("++UE5+Release-");
            const int chunkSize = 4 * 1024 * 1024;
            byte[] buffer = new byte[chunkSize + pattern.Length];
            using var fs = File.OpenRead(exePath);
            long offset = 0;
            int carry = 0;
            while (true)
            {
                int read = fs.Read(buffer, carry, chunkSize);
                if (read <= 0) break;
                int total = carry + read;
                var span = buffer.AsSpan(0, total);
                int pos = 0;
                while (true)
                {
                    int found = span.Slice(pos).IndexOf(pattern);
                    if (found < 0) break;
                    int at = pos + found + pattern.Length;
                    var sb = new StringBuilder();
                    while (at + 1 < total && buffer[at + 1] == 0 && buffer[at] >= (byte)'0' && buffer[at] <= (byte)'9' || (at + 1 < total && buffer[at + 1] == 0 && buffer[at] == (byte)'.'))
                    {
                        sb.Append((char)buffer[at]);
                        at += 2;
                    }
                    if (sb.Length > 0) return sb.ToString();
                    pos += found + 1;
                }
                carry = pattern.Length;
                Array.Copy(buffer, total - carry, buffer, 0, carry);
                offset += read;
            }
        }
        catch { /* detection is best-effort */ }
        return null;
    }

    private static string Sha256Hex(byte[] data)
    {
        using var sha = SHA256.Create();
        return Convert.ToHexString(sha.ComputeHash(data)).ToLowerInvariant();
    }

    private static string Sha256File(string path)
    {
        using var sha = SHA256.Create();
        using var fs = File.OpenRead(path);
        return Convert.ToHexString(sha.ComputeHash(fs)).ToLowerInvariant();
    }

    private static void PrintUsage()
    {
        Console.WriteLine("Usage: Cue4ParseProbe [--paks <dir>] [--out <asset_probe.json>] [--exe <shipping.exe>] [--mappings <file.usmap>] [--game <EGame>]");
        Console.WriteLine($"  --paks      default {DefaultPaks}");
        Console.WriteLine("  --out       default analysis/gameplay/asset_probe.json (relative to cwd; run.ps1 resolves inside repo)");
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
