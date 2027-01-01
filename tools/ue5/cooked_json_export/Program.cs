using System.Collections;
using System.Diagnostics;
using System.Globalization;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider;
using CUE4Parse.UE4.Assets;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Exports.Engine;
using CUE4Parse.UE4.Assets.Exports.Internationalization;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Objects.Core.Math;
using CUE4Parse.UE4.Objects.Core.Misc;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.Engine;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace CookedJsonExport;

/// <summary>
/// Task a14 bulk exporter: loads the shipped UE 5.8 IoStore + Pak containers once with
/// CUE4Parse, generates the .usmap mapping once per run, then writes one typed JSON file
/// per indexed /Game/Bacchus package (.uasset / .umap) under an external output root and
/// an aggregate manifest in the repository. Only derived metadata is written; no raw
/// package bytes, media, or mapping binaries are committed by this tool.
/// </summary>
internal static class Program
{
    private const string ToolVersion = "1.0.0";
    private const string AssetSchema = "dgps4.cooked_asset_json/1";
    private const string ManifestSchema = "dgps4.cooked_export_manifest/1";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string DefaultOutRoot = @"C:\dgps4-cache\extracted\cooked_json";
    private const string DefaultManifest = @"analysis\gameplay\cooked_export_manifest.json";
    private const string DefaultRoot = "/Game/Bacchus";
    private const string DefaultExtensions = ".uasset,.umap";
    private const string MarkerFileName = ".dgps4_cooked_json_root";

    // Generous limits so regular gameplay data is never truncated; truncations are recorded
    // in both per-package JSON and the aggregate manifest if any extreme value hits a cap.
    private const int MaxDepth = 24;
    private const int MaxArrayItems = 100000;
    private const int MaxMapEntries = 100000;
    private const int MaxSetItems = 100000;
    private const int MaxStructFields = 8192;
    private const int MaxStringLength = 1000000;
    private const int MaxReflectDepth = 12;
    private const int MaxPlainItems = 4096;

    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";
    private const string ProjectPrefix = "PUKEY_GODDESS_SHOT_TRICK/";

    private static readonly Regex FieldGuidSuffix = new(@"_(\d+)_[0-9A-Fa-f]{32}$", RegexOptions.Compiled);
    private static readonly Regex QuotedRawRegex = new(@"^(?<cls>[A-Za-z0-9_]+)'(?<inner>.*)'$", RegexOptions.Compiled);
    private static readonly Regex GamePathRegex = new(@"/Game/[A-Za-z0-9_\-/\.]+", RegexOptions.Compiled);
    private static readonly Regex ScriptPathRegex = new(@"/Script/[A-Za-z0-9_\-/\.]+", RegexOptions.Compiled);

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help"))
        {
            PrintUsage();
            return 0;
        }

        string paksDir = DefaultPaks;
        string outRoot = DefaultOutRoot;
        string manifestPath = DefaultManifest;
        string exePath = null;
        string mappingsPath = null;
        string gameName = DefaultGame;
        string rootArg = DefaultRoot;
        string extensionsArg = DefaultExtensions;
        string filter = null;
        int limit = 0;
        int jobs = Math.Min(4, Math.Max(1, Environment.ProcessorCount));
        bool cleanExisting = true;
        bool allowRepoOutput = false;
        int progressEvery = 500;

        try
        {
            for (int i = 0; i < args.Length; i++)
            {
                string a = args[i];
                string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException($"Missing value for {a}");
                switch (a)
                {
                    case "--paks": paksDir = Path.GetFullPath(Next()); break;
                    case "--out-root": outRoot = Path.GetFullPath(Next()); break;
                    case "--manifest": manifestPath = Path.GetFullPath(Next()); break;
                    case "--exe": exePath = Path.GetFullPath(Next()); break;
                    case "--mappings": mappingsPath = Path.GetFullPath(Next()); break;
                    case "--game": gameName = Next(); break;
                    case "--root": rootArg = Next(); break;
                    case "--extensions": extensionsArg = Next(); break;
                    case "--filter": filter = Next(); break;
                    case "--limit": limit = int.Parse(Next(), CultureInfo.InvariantCulture); break;
                    case "--jobs": jobs = int.Parse(Next(), CultureInfo.InvariantCulture); break;
                    case "--progress-every": progressEvery = int.Parse(Next(), CultureInfo.InvariantCulture); break;
                    case "--keep-existing": cleanExisting = false; break;
                    case "--allow-repo-output": allowRepoOutput = true; break;
                    default:
                        Console.Error.WriteLine($"Unknown argument: {a}");
                        PrintUsage();
                        return 2;
                }
            }
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"Argument error: {ex.Message}");
            PrintUsage();
            return 2;
        }

        jobs = Math.Clamp(jobs, 1, 64);
        progressEvery = Math.Max(1, progressEvery);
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
        if (!rootArg.StartsWith("/Game/", StringComparison.OrdinalIgnoreCase))
        {
            Console.Error.WriteLine($"--root must start with /Game/ (got '{rootArg}')");
            return 2;
        }
        rootArg = rootArg.TrimEnd('/');

        var extensions = extensionsArg
            .Split(new[] { ',', ';' }, StringSplitOptions.RemoveEmptyEntries)
            .Select(e => e.Trim().ToLowerInvariant())
            .Select(e => e.StartsWith('.') ? e : "." + e)
            .Distinct()
            .OrderBy(e => e, StringComparer.Ordinal)
            .ToList();
        if (extensions.Count == 0)
        {
            Console.Error.WriteLine("--extensions must list at least one extension");
            return 2;
        }

        outRoot = Path.GetFullPath(outRoot);
        manifestPath = Path.GetFullPath(manifestPath);

        // Refuse to write extracted JSON inside the current working tree (normally the repo).
        string cwd = Path.GetFullPath(Directory.GetCurrentDirectory());
        if (!allowRepoOutput && (outRoot.Equals(cwd, StringComparison.OrdinalIgnoreCase) ||
            outRoot.StartsWith(cwd.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)))
        {
            Console.Error.WriteLine($"Refusing to write output root inside the current directory/repository: {outRoot}");
            Console.Error.WriteLine("Use the default C:\\dgps4-cache\\extracted\\cooked_json or pass --allow-repo-output explicitly.");
            return 2;
        }
        if (outRoot.Equals(Path.GetPathRoot(outRoot), StringComparison.OrdinalIgnoreCase) || outRoot.Length < 8)
        {
            Console.Error.WriteLine($"Refusing unsafe output root: {outRoot}");
            return 2;
        }

        if (exePath == null)
        {
            var gameRoot = Directory.GetParent(Directory.GetParent(paksDir)?.FullName ?? paksDir)?.FullName ?? paksDir;
            exePath = Path.Combine(gameRoot, "Binaries", "Win64", "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe");
        }

        var logLines = new List<string>();
        Log.Logger = new LoggerConfiguration()
            .MinimumLevel.Warning()
            .WriteTo.Console()
            .WriteTo.Sink(new CollectSink(logLines))
            .CreateLogger();
        CUE4ParseLog.UseLogger(Log.Logger);

        var totalSw = Stopwatch.StartNew();

        // --- output root preparation (safe clean; marker prevents deleting unrelated directories) ---
        if (Directory.Exists(outRoot))
        {
            bool hasMarker = File.Exists(Path.Combine(outRoot, MarkerFileName));
            bool isEmpty = !Directory.EnumerateFileSystemEntries(outRoot).Any();
            if (cleanExisting)
            {
                if (hasMarker || isEmpty)
                {
                    Directory.Delete(outRoot, true);
                }
                else
                {
                    Console.Error.WriteLine($"Refusing to clean non-empty directory without marker {MarkerFileName}: {outRoot}");
                    Console.Error.WriteLine("Pass --keep-existing to write alongside existing files or choose another --out-root.");
                    return 2;
                }
            }
        }
        Directory.CreateDirectory(outRoot);
        File.WriteAllText(Path.Combine(outRoot, MarkerFileName), "dgps4 a14 cooked_json output root; safe to clean on next run\n", new UTF8Encoding(false));

        // --- mappings: generated exactly once per run unless --mappings is supplied ---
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
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_a14_mappings.usmap");
            var msw = Stopwatch.StartNew();
            bool generated = UsmapGenerator.Generate(exePath, mappingInfoPath, EUsmapCompressionMethod.None);
            msw.Stop();
            if (!generated || !File.Exists(mappingInfoPath))
            {
                Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                return 3;
            }
            mappingSource = "generated_from_shipping_executable";
            Console.WriteLine($"[export] generated usmap once from {Path.GetFileName(exePath)} in {msw.Elapsed.TotalSeconds:F1}s");
        }

        byte[] mappingBytes = File.ReadAllBytes(mappingInfoPath);
        string mappingSha = Sha256Hex(mappingBytes);

        // --- hash container inputs once (provenance; no raw files committed) ---
        var inputSw = Stopwatch.StartNew();
        var inputFiles = new List<Dictionary<string, object>>();
        foreach (var f in Directory.GetFiles(paksDir).OrderBy(f => Path.GetFileName(f), StringComparer.Ordinal))
        {
            var fi = new FileInfo(f);
            inputFiles.Add(new Dictionary<string, object>
            {
                ["name"] = fi.Name,
                ["bytes"] = fi.Length,
                ["sha256"] = Sha256File(f),
            });
        }
        Dictionary<string, object> exeInfo = null;
        if (File.Exists(exePath))
        {
            var ei = new FileInfo(exePath);
            exeInfo = new Dictionary<string, object>
            {
                ["name"] = ei.Name,
                ["bytes"] = ei.Length,
                ["sha256"] = Sha256File(exePath),
            };
        }
        string detectedRelease = File.Exists(exePath) ? DetectUeRelease(exePath) : null;
        inputSw.Stop();

        // --- mount containers once ---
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

        var mounted = provider.MountedVfs.Select(v => new Dictionary<string, object>
        {
            ["name"] = v.Name,
            ["files"] = v.FileCount,
            ["game"] = v.Game.ToString(),
        }).ToList();
        var unmounted = new List<Dictionary<string, object>>();
        foreach (var v in provider.UnloadedVfs)
        {
            object hasIndex = null;
            try { hasIndex = v.HasDirectoryIndex; } catch { /* property unavailable */ }
            unmounted.Add(new Dictionary<string, object>
            {
                ["name"] = v.Name,
                ["has_directory_index"] = hasIndex,
                ["reason"] = (hasIndex is bool b && !b)
                    ? "no directory index; global container not enumerable by CUE4Parse DirectoryIndex"
                    : "not mounted",
            });
        }

        // --- enumerate indexed packages under root ---
        string rootRelPrefix = rootArg.Substring("/Game/".Length).Trim('/') + "/";
        var allFiles = provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal).ToList();
        int rootIndexedFiles = 0;
        var rootExtCounts = new SortedDictionary<string, int>(StringComparer.Ordinal);
        var packageItems = new List<PackageItem>();
        foreach (var key in allFiles)
        {
            string rel = RelPath(key);
            if (!rel.StartsWith(rootRelPrefix, StringComparison.OrdinalIgnoreCase)) continue;
            rootIndexedFiles++;
            string ext = Path.GetExtension(rel).ToLowerInvariant();
            if (string.IsNullOrEmpty(ext)) ext = "(none)";
            rootExtCounts[ext] = rootExtCounts.GetValueOrDefault(ext) + 1;
            if (!extensions.Contains(ext)) continue;
            if (!string.IsNullOrEmpty(filter) && rel.IndexOf(filter, StringComparison.OrdinalIgnoreCase) < 0) continue;
            packageItems.Add(new PackageItem { Key = key, Rel = rel, Extension = ext });
        }
        packageItems = packageItems.OrderBy(p => p.Rel, StringComparer.Ordinal).ToList();
        int matchingBeforeLimit = packageItems.Count;
        if (limit > 0 && packageItems.Count > limit)
            packageItems = packageItems.Take(limit).ToList();

        int uassetMatching = packageItems.Count(p => p.Extension == ".uasset");
        int umapMatching = packageItems.Count(p => p.Extension == ".umap");
        Console.WriteLine($"[export] engine={game} detected_release={detectedRelease ?? "n/a"} mounted_files={allFiles.Count} mappings structs={mappingTypes.Count} enums={mappingEnums} usmap_bytes={mappingBytes.Length} sha256={mappingSha}");
        Console.WriteLine($"[export] root={rootArg} indexed_files={rootIndexedFiles} extensions={string.Join(",", extensions)} selected={packageItems.Count} uasset={uassetMatching} umap={umapMatching} jobs={jobs}");

        // --- bulk processing ---
        var results = new PackageResult[packageItems.Count];
        int doneCount = 0, okCount = 0, failCount = 0;
        var processSw = Stopwatch.StartNew();
        Parallel.For(0, packageItems.Count, new ParallelOptions { MaxDegreeOfParallelism = jobs }, i =>
        {
            var item = packageItems[i];
            PackageResult result;
            try
            {
                result = ProcessPackage(provider, item, outRoot);
            }
            catch (Exception ex)
            {
                result = PackageResult.Failed(item, CategorizeException(ex), ex.GetType().Name + ": " + TrimTo(ex.Message, 400));
            }
            results[i] = result;
            int done = Interlocked.Increment(ref doneCount);
            if (result.Status == "ok") Interlocked.Increment(ref okCount);
            else Interlocked.Increment(ref failCount);
            if (done % progressEvery == 0 || done == packageItems.Count)
            {
                Console.WriteLine($"[export] progress {done}/{packageItems.Count} ok={Volatile.Read(ref okCount)} failed={Volatile.Read(ref failCount)} elapsed={processSw.Elapsed.TotalSeconds:F1}s");
            }
        });
        processSw.Stop();

        // --- aggregate manifest ---
        var ordered = results.OrderBy(r => r.File, StringComparer.Ordinal).ToList();
        var okResults = ordered.Where(r => r.Status == "ok").ToList();
        var failedResults = ordered.Where(r => r.Status != "ok").ToList();

        var packageEntries = ordered.Select(r => r.ToManifestEntry()).ToList();

        var byExtension = new Dictionary<string, object>();
        foreach (var g in ordered.GroupBy(r => r.Extension).OrderBy(g => g.Key, StringComparer.Ordinal))
        {
            var list = g.ToList();
            byExtension[g.Key] = new Dictionary<string, object>
            {
                ["total"] = list.Count,
                ["succeeded"] = list.Count(r => r.Status == "ok"),
                ["failed"] = list.Count(r => r.Status != "ok"),
                ["json_bytes"] = list.Sum(r => r.JsonBytes),
                ["imports"] = list.Sum(r => (long)r.ImportCount),
                ["exports"] = list.Sum(r => (long)r.ExportCount),
                ["properties"] = list.Sum(r => (long)r.PropertyCount),
                ["references"] = list.Sum(r => (long)r.ReferenceCount),
            };
        }

        var byGroup = new Dictionary<string, object>();
        foreach (var g in ordered.GroupBy(r => GroupOf(r.File)).OrderBy(g => g.Key, StringComparer.Ordinal))
        {
            var list = g.ToList();
            byGroup[g.Key] = new Dictionary<string, object>
            {
                ["total"] = list.Count,
                ["succeeded"] = list.Count(r => r.Status == "ok"),
                ["failed"] = list.Count(r => r.Status != "ok"),
                ["json_bytes"] = list.Sum(r => r.JsonBytes),
                ["imports"] = list.Sum(r => (long)r.ImportCount),
                ["exports"] = list.Sum(r => (long)r.ExportCount),
                ["properties"] = list.Sum(r => (long)r.PropertyCount),
            };
        }

        var byCookedClass = new Dictionary<string, int>();
        foreach (var g in okResults.Where(r => !string.IsNullOrEmpty(r.CookedClass))
                     .GroupBy(r => r.CookedClass, StringComparer.Ordinal)
                     .OrderByDescending(g => g.Count()).ThenBy(g => g.Key, StringComparer.Ordinal))
        {
            byCookedClass[g.Key] = g.Count();
        }

        var exportClassCounts = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var r in okResults)
            foreach (var kv in r.ExportClassCounts)
                exportClassCounts[kv.Key] = exportClassCounts.GetValueOrDefault(kv.Key) + kv.Value;
        var topExportClasses = new Dictionary<string, int>();
        foreach (var kv in exportClassCounts.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).Take(60))
            topExportClasses[kv.Key] = kv.Value;

        var dataTables = new List<Dictionary<string, object>>();
        foreach (var r in okResults.OrderBy(r => r.File, StringComparer.Ordinal))
        {
            foreach (var dt in r.DataTables)
            {
                dataTables.Add(new Dictionary<string, object>
                {
                    ["file"] = r.File,
                    ["json_file"] = r.JsonFile,
                    ["export_index"] = dt["export_index"],
                    ["export_name"] = dt["export_name"],
                    ["row_struct"] = dt["row_struct"],
                    ["row_count"] = dt["row_count"],
                    ["columns"] = dt["columns"],
                });
            }
        }

        var stringTables = new List<Dictionary<string, object>>();
        foreach (var r in okResults.OrderBy(r => r.File, StringComparer.Ordinal))
        {
            foreach (var st in r.StringTables)
            {
                stringTables.Add(new Dictionary<string, object>
                {
                    ["file"] = r.File,
                    ["json_file"] = r.JsonFile,
                    ["export_index"] = st["export_index"],
                    ["export_name"] = st["export_name"],
                    ["table_namespace"] = st["table_namespace"],
                    ["key_count"] = st["key_count"],
                });
            }
        }

        var localizationAssets = okResults.Where(r => r.LocalizationEntries >= 0)
            .OrderBy(r => r.File, StringComparer.Ordinal)
            .Select(r => new Dictionary<string, object>
            {
                ["file"] = r.File,
                ["entries"] = r.LocalizationEntries,
                ["languages"] = r.LocalizationLanguages,
            }).ToList();

        var errorCategories = new Dictionary<string, int>();
        var errorCategoryDetails = new List<Dictionary<string, object>>();
        foreach (var g in failedResults.GroupBy(r => r.ErrorCategory ?? "Unknown")
                     .OrderByDescending(g => g.Count()).ThenBy(g => g.Key, StringComparer.Ordinal))
        {
            var list = g.ToList();
            errorCategories[g.Key] = list.Count;
            errorCategoryDetails.Add(new Dictionary<string, object>
            {
                ["category"] = g.Key,
                ["count"] = list.Count,
                ["examples"] = list.Take(10).Select(r => new Dictionary<string, object>
                {
                    ["file"] = r.File,
                    ["message"] = r.ErrorMessage,
                }).ToList(),
            });
        }

        int totalValueErrors = ordered.Sum(r => r.ValueErrorCount);
        var valueErrorCats = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var r in ordered)
            foreach (var kv in r.ValueErrorCategories)
                valueErrorCats[kv.Key] = valueErrorCats.GetValueOrDefault(kv.Key) + kv.Value;
        var valueErrorSamples = new List<Dictionary<string, object>>();
        foreach (var r in ordered.Where(r => r.ValueErrorSamples.Count > 0))
        {
            foreach (var s in r.ValueErrorSamples)
            {
                if (valueErrorSamples.Count >= 20) break;
                valueErrorSamples.Add(new Dictionary<string, object>
                {
                    ["file"] = r.File,
                    ["path"] = s["path"],
                    ["category"] = s["category"],
                    ["message"] = s["message"],
                });
            }
            if (valueErrorSamples.Count >= 20) break;
        }

        int totalTruncations = ordered.Sum(r => r.TruncatedValueCount);
        var truncationKinds = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var r in ordered)
            foreach (var kv in r.TruncationKinds)
                truncationKinds[kv.Key] = truncationKinds.GetValueOrDefault(kv.Key) + kv.Value;

        var referenceKinds = new Dictionary<string, int>(StringComparer.Ordinal);
        var targetCounts = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var r in okResults)
        {
            foreach (var kv in r.ReferenceKinds)
                referenceKinds[kv.Key] = referenceKinds.GetValueOrDefault(kv.Key) + kv.Value;
            foreach (var t in r.ExternalTargetPackages)
                targetCounts[t] = targetCounts.GetValueOrDefault(t) + 1;
        }
        var topReferenced = targetCounts.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).Take(30)
            .Select(kv => new Dictionary<string, object> { ["target"] = kv.Key, ["packages_referencing"] = kv.Value }).ToList();

        int totalJsonFiles = okResults.Count;
        long totalJsonBytes = okResults.Sum(r => r.JsonBytes);
        long totalImports = okResults.Sum(r => (long)r.ImportCount);
        long totalExports = okResults.Sum(r => (long)r.ExportCount);
        long totalTopLevelExports = okResults.Sum(r => (long)r.TopLevelExportCount);
        long totalProperties = okResults.Sum(r => (long)r.PropertyCount);
        long totalReferences = okResults.Sum(r => (long)r.ReferenceCount);

        var summary = new Dictionary<string, object>
        {
            ["packages_total"] = ordered.Count,
            ["uasset_total"] = ordered.Count(r => r.Extension == ".uasset"),
            ["umap_total"] = ordered.Count(r => r.Extension == ".umap"),
            ["succeeded"] = okResults.Count,
            ["failed"] = failedResults.Count,
            ["success_rate"] = ordered.Count == 0 ? 0.0 : Math.Round((double)okResults.Count / ordered.Count, 6),
            ["uasset_succeeded"] = okResults.Count(r => r.Extension == ".uasset"),
            ["uasset_failed"] = failedResults.Count(r => r.Extension == ".uasset"),
            ["uasset_success_rate"] = ordered.Count(r => r.Extension == ".uasset") == 0 ? 0.0 : Math.Round((double)okResults.Count(r => r.Extension == ".uasset") / ordered.Count(r => r.Extension == ".uasset"), 6),
            ["acceptance_95pct_uasset_met"] = ordered.Count(r => r.Extension == ".uasset") > 0 && (double)okResults.Count(r => r.Extension == ".uasset") / ordered.Count(r => r.Extension == ".uasset") >= 0.95,
            ["total_json_files"] = totalJsonFiles,
            ["total_json_bytes"] = totalJsonBytes,
            ["total_imports"] = totalImports,
            ["total_exports"] = totalExports,
            ["top_level_exports"] = totalTopLevelExports,
            ["subobject_exports"] = totalExports - totalTopLevelExports,
            ["total_properties"] = totalProperties,
            ["total_references"] = totalReferences,
            ["unique_cooked_classes"] = byCookedClass.Count,
            ["unique_export_classes"] = exportClassCounts.Count,
            ["data_tables_count"] = dataTables.Count,
            ["data_table_rows_total"] = dataTables.Sum(d => Convert.ToInt64(d["row_count"], CultureInfo.InvariantCulture)),
            ["string_tables_count"] = stringTables.Count,
            ["localization_data_assets_count"] = localizationAssets.Count,
            ["localization_entries_total"] = localizationAssets.Sum(a => Convert.ToInt64(a["entries"], CultureInfo.InvariantCulture)),
            ["value_errors_total"] = totalValueErrors,
            ["truncated_values_total"] = totalTruncations,
            ["by_extension"] = byExtension,
            ["by_group"] = byGroup,
            ["by_cooked_class"] = byCookedClass,
        };

        var manifest = new Dictionary<string, object>
        {
            ["schema"] = ManifestSchema,
            ["tool"] = "tools/ue5/cooked_json_export",
            ["tool_version"] = ToolVersion,
            ["cue4parse_version"] = Cue4ParseVersion,
            ["asset_schema"] = AssetSchema,
            ["engine"] = new Dictionary<string, object>
            {
                ["egame"] = game.ToString(),
                ["detected_exe_release"] = detectedRelease ?? "not_scanned",
                ["note"] = "Shipping packages are UE 5.8 unversioned (PKG_UnversionedProperties); GAME_UE5_8 + .usmap mappings are required.",
            },
            ["inputs"] = new Dictionary<string, object>
            {
                ["paks_dir_label"] = "PUKEY_GODDESS_SHOT_TRICK/Content/Paks",
                ["container_files"] = inputFiles,
                ["exe"] = exeInfo,
            },
            ["mappings"] = new Dictionary<string, object>
            {
                ["required_for_unversioned_packages"] = true,
                ["source"] = mappingSource,
                ["generated_once_per_run"] = true,
                ["usmap_bytes"] = mappingBytes.Length,
                ["usmap_sha256"] = mappingSha,
                ["struct_types"] = mappingTypes.Count,
                ["enum_types"] = mappingEnums,
                ["committed"] = false,
            },
            ["containers"] = new Dictionary<string, object>
            {
                ["mounted"] = mounted,
                ["unmounted"] = unmounted,
                ["total_mounted_files"] = allFiles.Count,
            },
            ["selection"] = new Dictionary<string, object>
            {
                ["root"] = rootArg,
                ["root_indexed_files"] = rootIndexedFiles,
                ["root_files_by_extension"] = rootExtCounts.ToDictionary(kv => kv.Key, kv => kv.Value),
                ["package_extensions"] = extensions,
                ["packages_matching_root_and_extensions"] = matchingBeforeLimit,
                ["uasset_matching"] = packageItems.Count(p => p.Extension == ".uasset"),
                ["umap_matching"] = packageItems.Count(p => p.Extension == ".umap"),
                ["filter"] = filter,
                ["limit"] = limit > 0 ? limit : (int?)null,
                ["packages_selected"] = packageItems.Count,
            },
            ["run"] = new Dictionary<string, object>
            {
                ["jobs"] = jobs,
                ["log_warning_count"] = logLines.Count,
                ["log_warnings_distinct_sorted"] = logLines.Distinct(StringComparer.Ordinal).OrderBy(x => x, StringComparer.Ordinal).Take(20).ToList(),
                ["parallel_packages"] = jobs > 1,
                ["mapping_generation_count"] = mappingSource == "generated_from_shipping_executable" ? 1 : 0,
                ["clean_output_root"] = cleanExisting,
                ["output_root_default"] = DefaultOutRoot,
                ["manifest_default"] = "analysis/gameplay/cooked_export_manifest.json",
                ["per_package_json_layout"] = "<out-root>/<relative-package-path>.json (e.g. Bacchus/Gameplay/MainGame/DA_MainGameRule.uasset.json)",
            },
            ["summary"] = summary,
            ["top_export_classes"] = topExportClasses,
            ["references"] = new Dictionary<string, object>
            {
                ["total"] = totalReferences,
                ["by_kind"] = referenceKinds.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).ToDictionary(kv => kv.Key, kv => kv.Value),
                ["top_referenced_packages"] = topReferenced,
            },
            ["data_tables"] = dataTables,
            ["string_tables"] = stringTables,
            ["localization_data_assets"] = localizationAssets,
            ["errors"] = new Dictionary<string, object>
            {
                ["failed_packages"] = failedResults.Count,
                ["by_category"] = errorCategories,
                ["categories"] = errorCategoryDetails,
            },
            ["value_errors"] = new Dictionary<string, object>
            {
                ["total"] = totalValueErrors,
                ["by_category"] = valueErrorCats.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).ToDictionary(kv => kv.Key, kv => kv.Value),
                ["examples"] = valueErrorSamples,
            },
            ["truncations"] = new Dictionary<string, object>
            {
                ["total"] = totalTruncations,
                ["by_kind"] = truncationKinds.OrderBy(kv => kv.Key, StringComparer.Ordinal).ToDictionary(kv => kv.Key, kv => kv.Value),
            },
            ["packages"] = packageEntries,
            ["limitations"] = new List<string>
            {
                "Packages are cooked unversioned (PKG_UnversionedProperties); the .usmap mapping is generated once per run from the shipping executable (or supplied via --mappings) and is never committed.",
                $"global.utoc has no directory index and is not mounted by CUE4Parse; the main .pak and .utoc mount and cover all indexed packages (log_warning_count={logLines.Count}).",
                "FText properties are serialized with their history metadata (StringTableEntry table_id/key/source_string/localized_string); localized text is not joined against LocalizeTextData assets in this exporter.",
                "Kismet bytecode of UFunction exports is not decompiled; only function flags and script expression counts are recorded.",
                "Native engine structs without reflected fields in cooked data (e.g. NiagaraParameterStore, PointerToUberGraphFrame) serialize as {} and optional native fields (e.g. uncooked PerPlatform maps) serialize as null; gameplay DataAssets, DataTables and LocalizeTextData are fully populated.",
                "Static-array properties keep their list order and carry array_index/array_size when set; DataTable rows are emitted in RowMap order.",
                "Only derived typed metadata is written; no raw .uasset payload bytes, media, Oodle DLLs, or .usmap binaries are committed.",
            },
        };

        var manifestJson = JsonConvert.SerializeObject(manifest, Formatting.Indented);
        var manifestDir = Path.GetDirectoryName(manifestPath);
        if (!string.IsNullOrEmpty(manifestDir)) Directory.CreateDirectory(manifestDir);
        var manifestBytes = new UTF8Encoding(false).GetBytes(manifestJson);
        File.WriteAllBytes(manifestPath, manifestBytes);

        totalSw.Stop();
        Console.WriteLine($"[export] hashed_inputs={inputFiles.Count} exe={(exeInfo != null ? "yes" : "no")} input_hash_elapsed={inputSw.Elapsed.TotalSeconds:F1}s process_elapsed={processSw.Elapsed.TotalSeconds:F1}s");
        Console.WriteLine($"[export] done total={ordered.Count} succeeded={okResults.Count} failed={failedResults.Count} uasset_ok={summary["uasset_succeeded"]}/{summary["uasset_total"]} uasset_pct={((double)okResults.Count(r => r.Extension == ".uasset") / Math.Max(1, ordered.Count(r => r.Extension == ".uasset")) * 100.0):F2}% json_files={totalJsonFiles} json_bytes={totalJsonBytes} imports={totalImports} exports={totalExports} properties={totalProperties} references={totalReferences} value_errors={totalValueErrors} truncations={totalTruncations}");
        Console.WriteLine($"[export] data_tables={dataTables.Count} string_tables={stringTables.Count} localize_assets={localizationAssets.Count} log_warnings={logLines.Count} elapsed={totalSw.Elapsed.TotalSeconds:F1}s");
        Console.WriteLine($"[export] wrote manifest {manifestPath} ({manifestBytes.Length} bytes, sha256={Sha256Hex(manifestBytes)})");
        Console.WriteLine($"[export] json output root {outRoot}");

        bool acceptance = ordered.Count(r => r.Extension == ".uasset") > 0 &&
                          (double)okResults.Count(r => r.Extension == ".uasset") / ordered.Count(r => r.Extension == ".uasset") >= 0.95;
        // Smoke runs (filters/umap-only selections) succeed when every selected package succeeded.
        // Full runs also require the >=95% .uasset acceptance bar recorded in the manifest.
        return (failedResults.Count == 0 || acceptance) ? 0 : 1;
    }

    private static PackageResult ProcessPackage(DefaultFileProvider provider, PackageItem item, string outRoot)
    {
        var sw = Stopwatch.StartNew();
        try
        {
            var pkg = provider.LoadPackage(item.Key);
            var allExports = pkg.GetExports().ToList();
            var vc = new PackageContext
            {
                AssetPath = "/Game/" + item.Rel,
                SelfPackagePath = "/Game/" + StripExtension(item.Rel),
            };

            var exportsOut = new List<Dictionary<string, object>>();
            var dataTables = new List<Dictionary<string, object>>();
            var stringTables = new List<Dictionary<string, object>>();
            var exportClassCounts = new Dictionary<string, int>(StringComparer.Ordinal);
            int dataTableRows = 0;
            int stringTableKeys = 0;
            int localizationEntries = -1;
            int localizationLanguages = -1;
            bool anyDataTable = false;
            bool anyStringTable = false;
            long propertyCount = 0;

            for (int i = 0; i < allExports.Count; i++)
            {
                var e = allExports[i];
                var ed = new Dictionary<string, object> { ["export_index"] = i };
                try
                {
                    bool isTop = e.Outer == null || e.Outer.ExportIndex < 0;
                    string ename = e.Name ?? "";
                    string exportClass = e.Class?.Name.Text;
                    ed["name"] = ename;
                    ed["export_type"] = e.ExportType;
                    ed["class"] = exportClass;
                    ed["class_hierarchy"] = ClassHierarchy(e);
                    ed["is_top_level"] = isTop;
                    ed["outer_index"] = isTop ? (int?)null : e.Outer?.ExportIndex;
                    ed["flags"] = e.Flags.ToString();
                    vc.ExportIndex = i;
                    vc.ExportName = ename;

                    if (!string.IsNullOrEmpty(exportClass))
                        exportClassCounts[exportClass] = exportClassCounts.GetValueOrDefault(exportClass) + 1;

                    var props = new List<Dictionary<string, object>>();
                    if (e.Properties != null)
                    {
                        foreach (var p in e.Properties)
                        {
                            string pname = p.Name.Text;
                            var pd = new Dictionary<string, object>
                            {
                                ["name"] = pname,
                                ["type"] = SafePropertyType(p),
                            };
                            AddPropertyTypeDetails(pd, p);
                            object val;
                            try
                            {
                                val = SerializeValue(p.Tag, 0, vc, pname);
                            }
                            catch (Exception ex)
                            {
                                vc.NoteValueError(ex, pname);
                                val = "<unreadable>";
                            }
                            pd["value"] = val;
                            props.Add(pd);
                        }
                    }
                    propertyCount += props.Count;
                    ed["property_count"] = props.Count;
                    if (props.Count > 0) ed["properties"] = props;

                    if (e is UDataTable dt)
                    {
                        var dtOut = DumpDataTable(dt, vc);
                        ed["data_table"] = dtOut;
                        anyDataTable = true;
                        int rows = dtOut["row_count"] is int rc ? rc : 0;
                        dataTableRows += rows;
                        dataTables.Add(new Dictionary<string, object>
                        {
                            ["export_index"] = i,
                            ["export_name"] = ename,
                            ["row_struct"] = dtOut["row_struct"],
                            ["row_count"] = rows,
                            ["columns"] = dtOut["columns"],
                        });
                    }
                    if (e is UStringTable st)
                    {
                        var stOut = DumpStringTable(st, vc);
                        ed["string_table"] = stOut;
                        anyStringTable = true;
                        int keys = stOut["key_count"] is int kc ? kc : 0;
                        stringTableKeys += keys;
                        stringTables.Add(new Dictionary<string, object>
                        {
                            ["export_index"] = i,
                            ["export_name"] = ename,
                            ["table_namespace"] = stOut["table_namespace"],
                            ["key_count"] = keys,
                        });
                    }
                    if (e is UUserDefinedStruct us)
                    {
                        ed["user_defined_struct"] = DumpUserDefinedStruct(us, vc);
                    }
                    if (e is UFunction fn)
                    {
                        ed["function"] = new Dictionary<string, object>
                        {
                            ["function_flags"] = fn.FunctionFlags.ToString(),
                            ["script_expression_count"] = fn.ScriptBytecode?.Length ?? 0,
                        };
                    }
                    if (exportClass == "LocalizeTextData" && e.Properties != null)
                    {
                        foreach (var p in e.Properties)
                        {
                            try
                            {
                                if (p.Tag?.GenericValue is UScriptArray arr)
                                {
                                    if (p.Name.Text == "LocalizeTexts") localizationEntries = Math.Max(localizationEntries, arr.Properties.Count);
                                    else if (p.Name.Text == "Languages") localizationLanguages = Math.Max(localizationLanguages, arr.Properties.Count);
                                }
                            }
                            catch { /* counted as value error if encountered during serialization */ }
                        }
                    }
                }
                catch (Exception ex)
                {
                    vc.NoteValueError(ex, "export[" + i + "]");
                    ed["error"] = ex.GetType().Name + ": " + TrimTo(ex.Message, 300);
                }
                exportsOut.Add(ed);
            }

            // Primary export rule (same as b02 data_asset_census.py / data_asset_dump):
            // exact basename match among top-level exports, then basename_ prefix,
            // then first non-Default__, then first top-level export.
            string baseName = Path.GetFileNameWithoutExtension(item.Rel);
            var topExports = exportsOut.Where(x => x.TryGetValue("is_top_level", out var t) && t is bool b && b).ToList();
            static string ExName(Dictionary<string, object> x) => x.TryGetValue("name", out var n) ? n as string ?? "" : "";
            var mainExport = topExports.FirstOrDefault(x => string.Equals(ExName(x), baseName, StringComparison.Ordinal))
                             ?? topExports.FirstOrDefault(x => ExName(x).StartsWith(baseName + "_", StringComparison.Ordinal))
                             ?? topExports.FirstOrDefault(x => !ExName(x).StartsWith("Default__", StringComparison.Ordinal))
                             ?? topExports.FirstOrDefault()
                             ?? exportsOut.FirstOrDefault();
            string cookedClass = mainExport != null && mainExport.TryGetValue("class", out var mc) ? mc as string : null;
            int primaryProps = mainExport != null && mainExport.TryGetValue("property_count", out var pc) && pc is int pci ? pci : 0;

            var importsOut = BuildImports(pkg);
            int importCount = pkg.ImportMapLength;

            string jsonFile = item.Rel + ".json";
            var doc = new Dictionary<string, object>
            {
                ["schema"] = AssetSchema,
                ["asset_path"] = "/Game/" + item.Rel,
                ["file"] = item.Rel,
                ["extension"] = item.Extension,
                ["cooked_class"] = cookedClass,
                ["class_hierarchy"] = mainExport != null && mainExport.TryGetValue("class_hierarchy", out var ch) ? ch : null,
                ["primary_export_name"] = mainExport != null ? ExName(mainExport) : null,
                ["primary_export_index"] = mainExport != null && mainExport.TryGetValue("export_index", out var pei) ? pei : null,
                ["primary_export_property_count"] = primaryProps,
                ["export_count"] = exportsOut.Count,
                ["top_level_export_count"] = topExports.Count,
                ["property_count"] = propertyCount,
                ["package"] = new Dictionary<string, object>
                {
                    ["name"] = pkg.Name,
                    ["flags"] = pkg.Summary.PackageFlags.ToString(),
                    ["name_count"] = pkg.NameMap.Length,
                    ["import_count"] = importCount,
                    ["export_count"] = pkg.ExportMapLength,
                    ["top_level_export_count"] = topExports.Count,
                    ["package_name"] = pkg.Summary.PackageName,
                    ["soft_object_paths_count"] = pkg.Summary.SoftObjectPathsCount,
                },
                ["imports"] = importsOut,
                ["exports"] = exportsOut,
                ["data_tables"] = dataTables,
                ["string_tables"] = stringTables,
                ["references"] = vc.References,
                ["reference_count"] = vc.References.Count,
            };
            if (localizationEntries >= 0 || localizationLanguages >= 0)
            {
                doc["localization"] = new Dictionary<string, object>
                {
                    ["entries"] = localizationEntries >= 0 ? localizationEntries : 0,
                    ["languages"] = localizationLanguages >= 0 ? localizationLanguages : 0,
                };
            }
            if (vc.ValueErrorCount > 0)
            {
                doc["value_errors"] = new Dictionary<string, object>
                {
                    ["count"] = vc.ValueErrorCount,
                    ["by_category"] = vc.ValueErrorCategories.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).ToDictionary(kv => kv.Key, kv => kv.Value),
                    ["samples"] = vc.ValueErrorSamples,
                };
            }
            if (vc.TruncatedCount > 0)
            {
                doc["truncations"] = new Dictionary<string, object>
                {
                    ["count"] = vc.TruncatedCount,
                    ["by_kind"] = vc.TruncationKinds.OrderBy(kv => kv.Key, StringComparer.Ordinal).ToDictionary(kv => kv.Key, kv => kv.Value),
                };
            }

            string json = JsonConvert.SerializeObject(doc, Formatting.Indented);
            byte[] bytes = new UTF8Encoding(false).GetBytes(json);
            string outPath = Path.Combine(outRoot, item.Rel.Replace('/', Path.DirectorySeparatorChar) + ".json");
            Directory.CreateDirectory(Path.GetDirectoryName(outPath));
            File.WriteAllBytes(outPath, bytes);

            sw.Stop();
            return new PackageResult
            {
                File = item.Rel,
                AssetPath = "/Game/" + item.Rel,
                Extension = item.Extension,
                JsonFile = jsonFile,
                Status = "ok",
                CookedClass = cookedClass,
                ImportCount = importCount,
                ExportCount = exportsOut.Count,
                TopLevelExportCount = topExports.Count,
                PropertyCount = (int)propertyCount,
                ReferenceCount = vc.References.Count,
                JsonBytes = bytes.Length,
                JsonSha256 = Sha256Hex(bytes),
                HasDataTable = anyDataTable,
                DataTableRows = dataTableRows,
                HasStringTable = anyStringTable,
                StringTableKeys = stringTableKeys,
                LocalizationEntries = localizationEntries,
                LocalizationLanguages = localizationLanguages,
                DataTables = dataTables,
                StringTables = stringTables,
                ExportClassCounts = exportClassCounts,
                ReferenceKinds = vc.ReferenceKinds,
                ExternalTargetPackages = vc.ExternalTargetPackages,
                ValueErrorCount = vc.ValueErrorCount,
                ValueErrorCategories = vc.ValueErrorCategories,
                ValueErrorSamples = vc.ValueErrorSamples,
                TruncatedValueCount = vc.TruncatedCount,
                TruncationKinds = vc.TruncationKinds,
            };
        }
        catch (Exception ex)
        {
            try
            {
                string outPath = Path.Combine(outRoot, item.Rel.Replace('/', Path.DirectorySeparatorChar) + ".json");
                if (File.Exists(outPath)) File.Delete(outPath);
            }
            catch { /* best effort cleanup */ }
            return PackageResult.Failed(item, CategorizeException(ex), ex.GetType().Name + ": " + TrimTo(ex.Message, 400));
        }
    }

    private static Dictionary<string, object> DumpDataTable(UDataTable dt, PackageContext vc)
    {
        var rowMap = dt.RowMap ?? new Dictionary<FName, FStructFallback>();
        var rows = new List<Dictionary<string, object>>();
        var columns = new List<Dictionary<string, object>>();
        bool columnsCaptured = false;
        foreach (var kv in rowMap)
        {
            string rowKey = kv.Key.Text;
            var values = new Dictionary<string, object>();
            var props = kv.Value?.Properties;
            if (props != null)
            {
                foreach (var p in props)
                {
                    string pname = p.Name.Text;
                    if (!columnsCaptured)
                    {
                        columns.Add(new Dictionary<string, object>
                        {
                            ["name"] = pname,
                            ["type"] = SafePropertyType(p),
                        });
                    }
                    object v;
                    string vp = "data_table[" + SanitizeLabel(rowKey, 80) + "]." + pname;
                    try { v = SerializeValue(p.Tag, 1, vc, vp); }
                    catch (Exception ex) { vc.NoteValueError(ex, vp); v = "<unreadable>"; }
                    values[pname] = v;
                }
            }
            columnsCaptured = true;
            rows.Add(new Dictionary<string, object>
            {
                ["row_key"] = rowKey,
                ["values"] = values,
            });
        }
        return new Dictionary<string, object>
        {
            ["row_struct"] = dt.RowStructName,
            ["row_count"] = rowMap.Count,
            ["columns"] = columns,
            ["rows"] = rows,
        };
    }

    private static Dictionary<string, object> DumpStringTable(UStringTable st, PackageContext vc)
    {
        var table = st.StringTable;
        var entries = new Dictionary<string, object>();
        var metadata = new Dictionary<string, object>();
        int keyCount = 0;
        if (table?.KeysToEntries != null)
        {
            keyCount = table.KeysToEntries.Count;
            foreach (var k in table.KeysToEntries.Keys.OrderBy(x => x, StringComparer.Ordinal))
            {
                object val = table.KeysToEntries[k];
                entries[k] = val is string s ? TrimText(s, vc, null) : val;
            }
        }
        if (table?.KeysToMetaData != null && table.KeysToMetaData.Count > 0)
        {
            foreach (var k in table.KeysToMetaData.Keys.OrderBy(x => x, StringComparer.Ordinal))
            {
                var md = new Dictionary<string, object>();
                var src = table.KeysToMetaData[k];
                if (src != null)
                {
                    foreach (var mk in src.Keys.OrderBy(x => x.Text, StringComparer.Ordinal))
                    {
                        object mv = src[mk];
                        md[mk.Text] = mv is string ms ? TrimText(ms, vc, null) : mv;
                    }
                }
                metadata[k] = md;
            }
        }
        var d = new Dictionary<string, object>
        {
            ["table_namespace"] = table?.TableNamespace ?? "",
            ["key_count"] = keyCount,
            ["entries"] = entries,
        };
        if (metadata.Count > 0) d["metadata"] = metadata;
        return d;
    }

    private static Dictionary<string, object> DumpUserDefinedStruct(UUserDefinedStruct us, PackageContext vc)
    {
        var fields = new List<string>();
        if (us.ChildProperties != null)
        {
            foreach (var cp in us.ChildProperties)
                fields.Add(FieldGuidSuffix.Replace(cp.Name.Text, ""));
        }
        var defaults = new Dictionary<string, object>();
        if (us.DefaultProperties != null)
        {
            foreach (var dp in us.DefaultProperties)
            {
                string name = FieldGuidSuffix.Replace(dp.Name.Text, "");
                object v;
                string vp = "user_defined_struct." + name;
                try { v = SerializeValue(dp.Tag, 1, vc, vp); }
                catch (Exception ex) { vc.NoteValueError(ex, vp); v = "<unreadable>"; }
                defaults[name] = v;
            }
        }
        var d = new Dictionary<string, object>
        {
            ["field_count"] = fields.Count,
            ["fields"] = fields,
            ["default_property_count"] = us.DefaultProperties?.Count ?? 0,
        };
        if (defaults.Count > 0) d["defaults"] = defaults;
        return d;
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
        catch { /* fall through */ }
        return p.Tag?.GetType().Name ?? "?";
    }

    private static void AddPropertyTypeDetails(Dictionary<string, object> pd, FPropertyTag p)
    {
        try
        {
            var td = p.TagData;
            if (td == null) return;
            if (!string.IsNullOrEmpty(td.StructType)) pd["struct_type"] = td.StructType;
            if (!string.IsNullOrEmpty(td.EnumName)) pd["enum_type"] = td.EnumName;
            if (!string.IsNullOrEmpty(td.InnerType)) pd["inner_type"] = td.InnerType;
            if (!string.IsNullOrEmpty(td.ValueType)) pd["value_type"] = td.ValueType;
        }
        catch { /* optional metadata */ }
        try
        {
            // Static-array properties share a name and differ by ArrayIndex (0..ArraySize-1).
            if (p.ArrayIndex > 0) pd["array_index"] = p.ArrayIndex;
            if (p.ArraySize > 1) pd["array_size"] = p.ArraySize;
        }
        catch { /* optional metadata */ }
    }

    private static string ImportNameText(FName n)
    {
        try
        {
            string s = n.Text;
            return string.IsNullOrEmpty(s) || s == "None" ? null : s;
        }
        catch { return null; }
    }

    private static List<Dictionary<string, object>> BuildImports(IPackage pkg)
    {
        var importsOut = new List<Dictionary<string, object>>();

        // IoStore packages keep a compiled FPackageObjectIndex[] import table. Resolve each entry
        // to its target name/path without loading the imported package's exports.
        if (pkg is CUE4Parse.UE4.Assets.IoPackage ioPkg && ioPkg.ImportMap != null)
        {
            for (int ii = 0; ii < ioPkg.ImportMap.Length; ii++)
            {
                var idx = ioPkg.ImportMap[ii];
                var id = new Dictionary<string, object> { ["index"] = ii };
                try { id["type"] = idx.Type.ToString(); } catch { /* optional */ }
                try { id["value"] = idx.Value; } catch { /* optional */ }
                try
                {
                    if (idx.IsNull)
                    {
                        id["null"] = true;
                        importsOut.Add(id);
                        continue;
                    }
                    var ro = ioPkg.ResolveObjectIndex(idx);
                    if (ro != null)
                    {
                        try
                        {
                            string nm = ro.Name.Text;
                            if (!string.IsNullOrEmpty(nm)) id["name"] = nm;
                        }
                        catch { /* optional */ }
                        try { id["target"] = ro.ToString(); } catch { /* optional */ }
                        try { id["path"] = ro.GetPathName(); } catch { /* optional */ }
                    }
                }
                catch (Exception ex)
                {
                    id["error"] = ex.GetType().Name + ": " + TrimTo(ex.Message, 160);
                }
                importsOut.Add(id);
            }
            return importsOut;
        }

        // Legacy Package layout (used by non-IoStore mounts).
        if (pkg is CUE4Parse.UE4.Assets.Package rawPkg && rawPkg.ImportMap != null)
        {
            for (int ii = 0; ii < rawPkg.ImportMap.Length; ii++)
            {
                var imp = rawPkg.ImportMap[ii];
                if (imp == null) continue;
                var id = new Dictionary<string, object> { ["index"] = ii };
                string cp = ImportNameText(imp.ClassPackage);
                string cn = ImportNameText(imp.ClassName);
                string pn = ImportNameText(imp.PackageName);
                string on = ImportNameText(imp.ObjectName);
                if (cp != null) id["class_package"] = cp;
                if (cn != null) id["class_name"] = cn;
                if (pn != null) id["package_name"] = pn;
                if (on != null) id["object_name"] = on;
                try
                {
                    if (imp.OuterIndex != null && !imp.OuterIndex.IsNull) id["outer_index"] = imp.OuterIndex.Index;
                }
                catch { /* optional metadata */ }
                try { if (imp.ImportOptional) id["optional"] = true; } catch { /* optional metadata */ }
                importsOut.Add(id);
            }
        }
        return importsOut;
    }

    private static object SerializeValue(FPropertyTagType t, int depth, PackageContext vc, string path)
    {
        if (t == null) return null;
        if (depth > MaxDepth)
        {
            vc?.NoteTruncation("depth");
            return "<max-depth>";
        }
        object g;
        try { g = t.GenericValue; }
        catch (Exception ex)
        {
            vc?.NoteValueError(ex, path);
            return "<unreadable>";
        }
        return SerializeUnknown(g, depth, vc, path);
    }

    private static object SerializeUnknown(object g, int depth, PackageContext vc, string path)
    {
        if (g == null) return null;
        if (depth > MaxDepth)
        {
            vc?.NoteTruncation("depth");
            return "<max-depth>";
        }
        switch (g)
        {
            case FText ft:
                return SerializeText(ft, depth, vc, path);
            case FName fn:
                return TrimText(fn.Text ?? fn.ToString() ?? "", vc, path);
            case FScriptStruct fs:
                if (fs.StructType is FStructFallback fb) return SerializeStructFallback(fb, depth + 1, vc, path);
                // Route native struct types back through SerializeUnknown so FSoftObjectPath,
                // FName, FPackageIndex, etc. keep their canonical string form and references.
                return fs.StructType != null ? SerializeUnknown(fs.StructType, depth + 1, vc, path) : null;
            case FInstancedStruct inst:
                return inst.ScriptStruct != null ? SerializeUnknown(inst.ScriptStruct, depth + 1, vc, path) : null;
            case FStructFallback fb2:
                return SerializeStructFallback(fb2, depth + 1, vc, path);
            case UScriptArray arr:
                return SerializeArray(arr, depth, vc, path);
            case UScriptMap map:
                return SerializeMap(map, depth, vc, path);
            case UScriptSet set:
                return SerializeSet(set, depth, vc, path);
            case FSoftObjectPath sp:
                {
                    string s = "";
                    try { s = sp.ToString() ?? ""; } catch { s = ""; }
                    if (!string.IsNullOrEmpty(s) && s != "None") vc?.AddReference("soft_object", s, path);
                    return TrimText(s, vc, path);
                }
            case FPackageIndex pi:
                {
                    string s = "None";
                    try
                    {
                        if (!pi.IsNull)
                        {
                            s = pi.ToString() ?? "None";
                            if (string.IsNullOrEmpty(s) || s == "0") s = "None";
                        }
                    }
                    catch { s = "None"; }
                    if (s != "None") vc?.AddReference("object", s, path);
                    return TrimText(s, vc, path);
                }
            case FScriptDelegate del:
                return SerializeScriptDelegate(del, depth, vc, path);
            case FMulticastScriptDelegate mdel:
                {
                    var list = new List<object>();
                    if (mdel.InvocationList != null)
                    {
                        int n = 0;
                        foreach (var d in mdel.InvocationList)
                        {
                            if (n++ >= MaxPlainItems) { vc?.NoteTruncation("delegate_list"); break; }
                            list.Add(SerializeScriptDelegate(d, depth + 1, vc, path + "[" + (n - 1) + "]"));
                        }
                    }
                    return list;
                }
            case FScriptInterface iface:
                {
                    string s = "None";
                    try { if (iface.Object != null && !iface.Object.IsNull) s = iface.Object.ToString() ?? "None"; } catch { s = "None"; }
                    if (s != "None" && s != "0") vc?.AddReference("interface_object", s, path);
                    return TrimText(s, vc, path);
                }
            case FUniqueObjectGuid uog:
                return uog.Guid.ToString();
            case FFieldPath fp:
                {
                    var d = new Dictionary<string, object>();
                    if (fp.Path != null) d["path"] = fp.Path.Select(n => n.Text).ToList();
                    try
                    {
                        if (fp.ResolvedOwner != null && !fp.ResolvedOwner.IsNull)
                        {
                            string s = fp.ResolvedOwner.ToString() ?? "None";
                            if (!string.IsNullOrEmpty(s) && s != "0") vc?.AddReference("field_owner", s, path + ".owner");
                            d["owner"] = s;
                        }
                    }
                    catch { /* ignore */ }
                    return d;
                }
            case string s:
                ScanStringRefs(s, "string_path", path, vc);
                return TrimText(s, vc, path);
            case char c:
                return c.ToString();
            case bool b:
                return b;
            case byte by:
                return by;
            case sbyte sb:
                return sb;
            case short sh:
                return sh;
            case ushort us:
                return us;
            case int i:
                return i;
            case uint ui:
                return ui;
            case long l:
                return l;
            case ulong ul:
                return ul;
            case float f:
                return float.IsNaN(f) || float.IsInfinity(f) ? f.ToString(CultureInfo.InvariantCulture) : f;
            case double db:
                return double.IsNaN(db) || double.IsInfinity(db) ? db.ToString(CultureInfo.InvariantCulture) : db;
            case decimal dec:
                return dec;
            case Enum en:
                return en.ToString();
            case byte[] bytes:
                {
                    var bd = new Dictionary<string, object>
                    {
                        ["$type"] = "ByteArray",
                        ["length"] = bytes.Length,
                    };
                    // Preserve short opaque blobs (e.g. 4-byte Niagara VarData) losslessly; cap at 256 bytes.
                    if (bytes.Length > 0 && bytes.Length <= 256) bd["base64"] = Convert.ToBase64String(bytes);
                    return bd;
                }
            case IDictionary dict:
                {
                    var entries = new List<object>();
                    int count = dict.Count;
                    int n = 0;
                    foreach (DictionaryEntry de in dict)
                    {
                        if (n++ >= MaxPlainItems) { vc?.NoteTruncation("dictionary"); break; }
                        entries.Add(new Dictionary<string, object>
                        {
                            ["key"] = SerializeUnknown(de.Key, depth + 1, vc, path + ".key[" + (n - 1) + "]"),
                            ["value"] = SerializeUnknown(de.Value, depth + 1, vc, path + "{" + (n - 1) + "}"),
                        });
                    }
                    var d = new Dictionary<string, object> { ["count"] = count, ["entries"] = entries };
                    if (entries.Count < count) d["truncated"] = true;
                    return d;
                }
            case IEnumerable enumerable:
                {
                    var items = new List<object>();
                    int count = 0;
                    foreach (var item in enumerable)
                    {
                        count++;
                        if (items.Count >= MaxPlainItems) { vc?.NoteTruncation("sequence"); continue; }
                        items.Add(SerializeUnknown(item, depth + 1, vc, path + "[" + (items.Count) + "]"));
                    }
                    var d = new Dictionary<string, object> { ["count"] = count, ["items"] = items };
                    if (items.Count < count) d["truncated"] = true;
                    return d;
                }
        }

        var type = g.GetType();
        if (type.IsPrimitive)
        {
            try { return Convert.ToString(g, CultureInfo.InvariantCulture); } catch { return g.ToString(); }
        }
        if (type.Namespace != null && type.Namespace.StartsWith("CUE4Parse", StringComparison.Ordinal) && depth < MaxReflectDepth)
            return SerializeNativeObject(g, depth + 1, vc, path);
        string raw;
        try { raw = g.ToString() ?? ""; } catch { raw = ""; }
        return TrimText(raw, vc, path);
    }

    private static Dictionary<string, object> SerializeText(FText ft, int depth, PackageContext vc, string path)
    {
        var d = new Dictionary<string, object> { ["$type"] = "FText" };
        try { d["history_type"] = ft.HistoryType.ToString(); } catch { /* optional */ }
        var h = ft.TextHistory;
        switch (h)
        {
            case FTextHistory.StringTableEntry ste:
                d["table_id"] = TrimText(ste.TableId.Text ?? "", vc, path + ".table_id");
                d["key"] = TrimText(ste.Key ?? "", vc, path + ".key");
                if (!string.IsNullOrEmpty(ste.SourceString)) d["source_string"] = TrimText(ste.SourceString, vc, path + ".source_string");
                if (!string.IsNullOrEmpty(ste.LocalizedString)) d["localized_string"] = TrimText(ste.LocalizedString, vc, path + ".localized_string");
                if (!string.IsNullOrEmpty(ste.Text)) d["text"] = TrimText(ste.Text, vc, path + ".text");
                break;
            case FTextHistory.Base bs:
                if (!string.IsNullOrEmpty(bs.Namespace)) d["namespace"] = TrimText(bs.Namespace, vc, path + ".namespace");
                if (!string.IsNullOrEmpty(bs.Key)) d["key"] = TrimText(bs.Key, vc, path + ".key");
                if (!string.IsNullOrEmpty(bs.SourceString)) d["source_string"] = TrimText(bs.SourceString, vc, path + ".source_string");
                if (!string.IsNullOrEmpty(bs.LocalizedString)) d["localized_string"] = TrimText(bs.LocalizedString, vc, path + ".localized_string");
                break;
            case FTextHistory.None none:
                if (!string.IsNullOrEmpty(none.CultureInvariantString)) d["culture_invariant_string"] = TrimText(none.CultureInvariantString, vc, path + ".culture_invariant_string");
                break;
            default:
                if (h != null && depth < MaxDepth)
                {
                    try
                    {
                        string htext = h.Text;
                        if (!string.IsNullOrEmpty(htext)) d["text"] = TrimText(htext, vc, path + ".text");
                    }
                    catch { /* optional */ }
                }
                break;
        }
        if (!d.ContainsKey("text"))
        {
            try
            {
                string ts = ft.ToString();
                if (!string.IsNullOrEmpty(ts)) d["text"] = TrimText(ts, vc, path + ".text");
            }
            catch { /* optional */ }
        }
        return d;
    }

    private static Dictionary<string, object> SerializeScriptDelegate(FScriptDelegate del, int depth, PackageContext vc, string path)
    {
        var d = new Dictionary<string, object>();
        string objRaw = "None";
        try
        {
            if (del.Object != null && !del.Object.IsNull)
            {
                objRaw = del.Object.ToString() ?? "None";
                if (string.IsNullOrEmpty(objRaw) || objRaw == "0") objRaw = "None";
            }
        }
        catch { objRaw = "None"; }
        if (objRaw != "None") vc?.AddReference("delegate_object", objRaw, path + ".object");
        d["object"] = TrimText(objRaw, vc, path + ".object");
        string fn = "";
        try { fn = del.FunctionName.Text ?? ""; } catch { /* ignore */ }
        d["function"] = TrimText(fn, vc, path + ".function");
        return d;
    }

    private static Dictionary<string, object> SerializeArray(UScriptArray arr, int depth, PackageContext vc, string path)
    {
        int count = arr.Properties?.Count ?? 0;
        var items = new List<object>(Math.Min(count, MaxArrayItems));
        int n = 0;
        if (arr.Properties != null)
        {
            foreach (var p in arr.Properties)
            {
                if (n >= MaxArrayItems) { vc?.NoteTruncation("array"); break; }
                object v;
                string ip = path + "[" + n + "]";
                try { v = SerializeValue(p, depth + 1, vc, ip); }
                catch (Exception ex) { vc?.NoteValueError(ex, ip); v = "<unreadable>"; }
                items.Add(v);
                n++;
            }
        }
        var d = new Dictionary<string, object>
        {
            ["count"] = count,
            ["items"] = items,
        };
        if (items.Count < count) d["truncated"] = true;
        return d;
    }

    private static Dictionary<string, object> SerializeMap(UScriptMap map, int depth, PackageContext vc, string path)
    {
        int count = map.Properties?.Count ?? 0;
        var entries = new List<object>();
        int n = 0;
        if (map.Properties != null)
        {
            foreach (var kv in map.Properties)
            {
                if (n >= MaxMapEntries) { vc?.NoteTruncation("map"); break; }
                object k, v;
                string kp = path + ".key[" + n + "]";
                try { k = SerializeValue(kv.Key, depth + 1, vc, kp); }
                catch (Exception ex) { vc?.NoteValueError(ex, kp); k = "<unreadable>"; }
                string vp = path + "{" + LabelForPath(k) + "}";
                try { v = SerializeValue(kv.Value, depth + 1, vc, vp); }
                catch (Exception ex) { vc?.NoteValueError(ex, vp); v = "<unreadable>"; }
                entries.Add(new Dictionary<string, object>
                {
                    ["key"] = k,
                    ["value"] = v,
                });
                n++;
            }
        }
        var d = new Dictionary<string, object>
        {
            ["count"] = count,
            ["entries"] = entries,
        };
        if (entries.Count < count) d["truncated"] = true;
        return d;
    }

    private static Dictionary<string, object> SerializeSet(UScriptSet set, int depth, PackageContext vc, string path)
    {
        int count = set.Properties?.Count ?? 0;
        var items = new List<object>(Math.Min(count, MaxSetItems));
        int n = 0;
        if (set.Properties != null)
        {
            foreach (var p in set.Properties)
            {
                if (n >= MaxSetItems) { vc?.NoteTruncation("set"); break; }
                object v;
                string ip = path + "[" + n + "]";
                try { v = SerializeValue(p, depth + 1, vc, ip); }
                catch (Exception ex) { vc?.NoteValueError(ex, ip); v = "<unreadable>"; }
                items.Add(v);
                n++;
            }
        }
        var d = new Dictionary<string, object>
        {
            ["count"] = count,
            ["items"] = items,
        };
        if (items.Count < count) d["truncated"] = true;
        return d;
    }

    private static Dictionary<string, object> SerializeStructFallback(FStructFallback fb, int depth, PackageContext vc, string path)
    {
        var d = new Dictionary<string, object>();
        int total = fb.Properties?.Count ?? 0;
        int n = 0;
        if (fb.Properties != null)
        {
            foreach (var p in fb.Properties)
            {
                if (n >= MaxStructFields)
                {
                    d["__truncated__"] = total;
                    vc?.NoteTruncation("struct_fields");
                    break;
                }
                string name = p.Name.Text;
                object v;
                string fp = path + "." + name;
                try { v = SerializeValue(p.Tag, depth, vc, fp); }
                catch (Exception ex) { vc?.NoteValueError(ex, fp); v = "<unreadable>"; }
                d[name] = v;
                n++;
            }
        }
        return d;
    }

    private static object SerializeNativeObject(object obj, int depth, PackageContext vc, string path)
    {
        if (obj == null) return null;
        if (depth > MaxReflectDepth)
        {
            vc?.NoteTruncation("depth");
            return TrimText(obj.ToString() ?? "", vc, path);
        }
        var type = obj.GetType();
        if (type.IsPrimitive || obj is string || obj is decimal || obj is Enum)
            return SerializeUnknown(obj, depth, vc, path);
        if (obj is FName fn) return TrimText(fn.Text ?? fn.ToString() ?? "", vc, path);
        if (obj is FText ft) return SerializeText(ft, depth, vc, path);
        if (obj is FPropertyTagType pt) return SerializeValue(pt, depth, vc, path);

        var d = new Dictionary<string, object>();
        int count = 0;
        foreach (var f in type.GetFields(BindingFlags.Public | BindingFlags.Instance))
        {
            if (f.IsStatic) continue;
            if (IsIgnoredMemberName(f.Name)) continue;
            if (f.FieldType == typeof(IPackage) || f.FieldType == typeof(IFileProvider)) continue;
            if (count++ >= MaxStructFields) { vc?.NoteTruncation("native_struct_fields"); break; }
            object val;
            try { val = f.GetValue(obj); } catch { continue; }
            string fp = path + "." + f.Name;
            try { d[f.Name] = SerializeUnknown(val, depth + 1, vc, fp); }
            catch (Exception ex) { vc?.NoteValueError(ex, fp); d[f.Name] = "<unreadable>"; }
        }
        if (d.Count == 0 && count == 0)
        {
            foreach (var p in type.GetProperties(BindingFlags.Public | BindingFlags.Instance))
            {
                if (!p.CanRead || p.GetIndexParameters().Length > 0) continue;
                if (IsIgnoredMemberName(p.Name)) continue;
                object val;
                try { val = p.GetValue(obj); } catch { continue; }
                if (count++ >= MaxStructFields) { vc?.NoteTruncation("native_struct_fields"); break; }
                string fp = path + "." + p.Name;
                try { d[p.Name] = SerializeUnknown(val, depth + 1, vc, fp); }
                catch (Exception ex) { vc?.NoteValueError(ex, fp); d[p.Name] = "<unreadable>"; }
            }
        }
        if (d.Count > 0) return d;
        string raw;
        try { raw = obj.ToString() ?? ""; } catch { raw = ""; }
        return TrimText(raw, vc, path);
    }

    private static bool IsIgnoredMemberName(string name) =>
        name is "Owner" or "Outer" or "Package" or "Provider" or "Archive" or "Class" or "Super" or "Template" or "Game" or "Mappings";

    private static string LabelForPath(object v)
    {
        if (v == null) return "null";
        if (v is string s) return SanitizeLabel(s, 60);
        if (v is bool b) return b ? "true" : "false";
        if (v is Dictionary<string, object> d)
        {
            if (d.TryGetValue("$type", out var ty) && Equals(ty, "FText"))
            {
                if (d.TryGetValue("key", out var k) && k != null) return "FText:" + SanitizeLabel(k.ToString(), 40);
                return "FText";
            }
            if (d.TryGetValue("count", out var c)) return "count=" + c;
        }
        try { return SanitizeLabel(Convert.ToString(v, CultureInfo.InvariantCulture) ?? "", 60); }
        catch { return "?"; }
    }

    private static string SanitizeLabel(string s, int max)
    {
        if (s == null) return "";
        s = s.Replace("\r", " ").Replace("\n", " ").Trim();
        return s.Length <= max ? s : s.Substring(0, max) + "...";
    }

    private static string StripExtension(string rel)
    {
        int idx = rel.LastIndexOf('.');
        return idx > rel.LastIndexOf('/') ? rel.Substring(0, idx) : rel;
    }

    private static void ScanStringRefs(string s, string kind, string path, PackageContext vc)
    {
        if (vc == null || string.IsNullOrEmpty(s)) return;
        if (s.IndexOf("/Game/", StringComparison.Ordinal) < 0 && s.IndexOf("/Script/", StringComparison.Ordinal) < 0) return;
        foreach (Match m in GamePathRegex.Matches(s))
            vc.AddReference(kind, m.Value, path);
        foreach (Match m in ScriptPathRegex.Matches(s))
            vc.AddReference(kind, m.Value, path);
    }

    private static string TrimText(string s, PackageContext vc, string path)
    {
        if (s == null) return "";
        if (s.Length <= MaxStringLength) return s;
        vc?.NoteTruncation("string");
        return s.Substring(0, MaxStringLength) + "<truncated:" + (s.Length - MaxStringLength) + ">";
    }

    private static string TrimTo(string s, int max)
    {
        if (s == null) return "";
        s = s.Replace("\r", " ").Replace("\n", " ").Trim();
        return s.Length <= max ? s : s.Substring(0, max - 3) + "...";
    }

    private static string CategorizeException(Exception ex)
    {
        for (var e = ex; e != null; e = e.InnerException)
        {
            string tn = e.GetType().Name;
            if (tn.Contains("Mapping", StringComparison.OrdinalIgnoreCase)) return "MappingException";
            if (tn.Contains("Version", StringComparison.OrdinalIgnoreCase)) return "VersionException";
            if (tn.Contains("OutOfMemory", StringComparison.OrdinalIgnoreCase)) return "OutOfMemoryException";
            if (e is IOException || e is UnauthorizedAccessException) return "IoException";
        }
        return ex?.GetType().Name ?? "Unknown";
    }

    private static string RelPath(string key)
    {
        if (key.StartsWith(ContentPrefix, StringComparison.Ordinal)) return key.Substring(ContentPrefix.Length);
        if (key.StartsWith(ProjectPrefix, StringComparison.Ordinal)) return key.Substring(ProjectPrefix.Length);
        return key;
    }

    private static string GroupOf(string rel)
    {
        var segs = rel.Split('/');
        if (segs.Length >= 2) return segs[0] + "/" + segs[1];
        return rel;
    }

    private static string Sha256Hex(byte[] data)
    {
        return Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant();
    }

    private static string Sha256File(string path)
    {
        using var fs = File.OpenRead(path);
        return Convert.ToHexString(SHA256.HashData(fs)).ToLowerInvariant();
    }

    private static string DetectUeRelease(string exePath)
    {
        try
        {
            byte[] pattern = Encoding.Unicode.GetBytes("++UE5+Release-");
            const int chunkSize = 4 * 1024 * 1024;
            byte[] buffer = new byte[chunkSize + pattern.Length];
            using var fs = File.OpenRead(exePath);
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
                    while (at + 1 < total && buffer[at + 1] == 0 &&
                           ((buffer[at] >= (byte)'0' && buffer[at] <= (byte)'9') || buffer[at] == (byte)'.'))
                    {
                        sb.Append((char)buffer[at]);
                        at += 2;
                    }
                    if (sb.Length > 0) return sb.ToString();
                    pos += found + 1;
                }
                carry = pattern.Length;
                Array.Copy(buffer, total - carry, buffer, 0, carry);
            }
        }
        catch { /* detection is best-effort */ }
        return null;
    }

    private static void PrintUsage()
    {
        Console.WriteLine("Usage: CookedJsonExport [--paks <dir>] [--out-root <dir>] [--manifest <json>] [--exe <shipping.exe>] [--mappings <file.usmap>]");
        Console.WriteLine("                        [--game GAME_UE5_8] [--root /Game/Bacchus] [--extensions .uasset,.umap] [--jobs N]");
        Console.WriteLine("                        [--filter substr] [--limit N] [--progress-every N] [--keep-existing] [--allow-repo-output]");
        Console.WriteLine($"  --paks      default {DefaultPaks}");
        Console.WriteLine($"  --out-root  default {DefaultOutRoot} (refuses paths inside the current working directory)");
        Console.WriteLine($"  --manifest  default {DefaultManifest} (relative to cwd; run.ps1 resolves inside repo)");
        Console.WriteLine("  --exe       default <game-root>\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe");
        Console.WriteLine("  --mappings  optional pre-generated .usmap; otherwise generated once per run from --exe into %TEMP%");
        Console.WriteLine($"  --game      default {DefaultGame}");
        Console.WriteLine($"  --root      package root to export, default {DefaultRoot}");
        Console.WriteLine($"  --extensions package extensions, default {DefaultExtensions}");
        Console.WriteLine($"  --jobs      parallel package workers, default {Math.Min(4, Math.Max(1, Environment.ProcessorCount))} (1 = sequential)");
        Console.WriteLine("  --filter    optional case-insensitive substring filter on Content-relative path (for smoke tests)");
        Console.WriteLine("  --limit     optional max package count after filtering (for smoke tests)");
        Console.WriteLine("  --keep-existing  do not clean output root before export");
    }

    private sealed class PackageItem
    {
        public string Key;
        public string Rel;
        public string Extension;
    }

    private sealed class PackageResult
    {
        public string File;
        public string AssetPath;
        public string Extension;
        public string JsonFile;
        public string Status;
        public string CookedClass;
        public int ImportCount;
        public int ExportCount;
        public int TopLevelExportCount;
        public int PropertyCount;
        public int ReferenceCount;
        public long JsonBytes;
        public string JsonSha256;
        public bool HasDataTable;
        public int DataTableRows;
        public bool HasStringTable;
        public int StringTableKeys;
        public int LocalizationEntries = -1;
        public int LocalizationLanguages = -1;
        public List<Dictionary<string, object>> DataTables = new();
        public List<Dictionary<string, object>> StringTables = new();
        public Dictionary<string, int> ExportClassCounts = new(StringComparer.Ordinal);
        public Dictionary<string, int> ReferenceKinds = new(StringComparer.Ordinal);
        public HashSet<string> ExternalTargetPackages = new(StringComparer.Ordinal);
        public int ValueErrorCount;
        public Dictionary<string, int> ValueErrorCategories = new(StringComparer.Ordinal);
        public List<Dictionary<string, object>> ValueErrorSamples = new();
        public int TruncatedValueCount;
        public Dictionary<string, int> TruncationKinds = new(StringComparer.Ordinal);
        public string ErrorCategory;
        public string ErrorMessage;

        public static PackageResult Failed(PackageItem item, string category, string message)
        {
            return new PackageResult
            {
                File = item.Rel,
                AssetPath = "/Game/" + item.Rel,
                Extension = item.Extension,
                JsonFile = null,
                Status = "error",
                CookedClass = null,
                JsonBytes = 0,
                JsonSha256 = null,
                ErrorCategory = category,
                ErrorMessage = message,
            };
        }

        public Dictionary<string, object> ToManifestEntry()
        {
            var e = new Dictionary<string, object>
            {
                ["file"] = File,
                ["asset_path"] = AssetPath,
                ["json_file"] = Status == "ok" ? JsonFile : null,
                ["extension"] = Extension,
                ["status"] = Status,
                ["cooked_class"] = CookedClass,
                ["import_count"] = ImportCount,
                ["export_count"] = ExportCount,
                ["top_level_export_count"] = TopLevelExportCount,
                ["property_count"] = PropertyCount,
                ["reference_count"] = ReferenceCount,
                ["json_bytes"] = JsonBytes,
                ["json_sha256"] = JsonSha256,
            };
            if (HasDataTable) e["data_table_rows"] = DataTableRows;
            if (HasStringTable) e["string_table_keys"] = StringTableKeys;
            if (LocalizationEntries >= 0) e["localization_entries"] = LocalizationEntries;
            if (ValueErrorCount > 0) e["value_errors"] = ValueErrorCount;
            if (TruncatedValueCount > 0) e["truncated_values"] = TruncatedValueCount;
            if (Status != "ok")
            {
                e["error_category"] = ErrorCategory;
                e["error"] = ErrorMessage;
            }
            return e;
        }
    }

    private sealed class PackageContext
    {
        public string AssetPath;
        public string SelfPackagePath;
        public int ExportIndex;
        public string ExportName;
        public List<Dictionary<string, object>> References = new();
        public HashSet<string> RefKeys = new(StringComparer.Ordinal);
        public Dictionary<string, int> ReferenceKinds = new(StringComparer.Ordinal);
        public HashSet<string> ExternalTargetPackages = new(StringComparer.Ordinal);
        public int ValueErrorCount;
        public Dictionary<string, int> ValueErrorCategories = new(StringComparer.Ordinal);
        public List<Dictionary<string, object>> ValueErrorSamples = new();
        public int TruncatedCount;
        public Dictionary<string, int> TruncationKinds = new(StringComparer.Ordinal);

        public void NoteValueError(Exception ex, string path)
        {
            ValueErrorCount++;
            string cat = CategorizeException(ex);
            ValueErrorCategories[cat] = ValueErrorCategories.GetValueOrDefault(cat) + 1;
            if (ValueErrorSamples.Count < 10)
            {
                ValueErrorSamples.Add(new Dictionary<string, object>
                {
                    ["path"] = TrimTo(path, 200),
                    ["category"] = cat,
                    ["message"] = TrimTo(ex?.GetType().Name + ": " + ex?.Message, 300),
                });
            }
        }

        public void NoteTruncation(string kind)
        {
            TruncatedCount++;
            TruncationKinds[kind] = TruncationKinds.GetValueOrDefault(kind) + 1;
        }

        public void AddReference(string kind, string raw, string path)
        {
            if (string.IsNullOrWhiteSpace(raw)) return;
            raw = raw.Trim();
            if (raw == "None" || raw == "0" || raw == "null") return;

            string className = null;
            string inner = raw;
            var q = QuotedRawRegex.Match(raw);
            if (q.Success)
            {
                className = q.Groups["cls"].Value;
                inner = q.Groups["inner"].Value;
            }

            string target = null;
            string subPath = null;
            if (inner.StartsWith("/Game/", StringComparison.Ordinal) || inner.StartsWith("/Script/", StringComparison.Ordinal))
                target = inner;
            else
            {
                var gm = GamePathRegex.Match(inner);
                if (gm.Success) target = gm.Value;
                else
                {
                    var sm = ScriptPathRegex.Match(inner);
                    if (sm.Success) target = sm.Value;
                }
            }
            if (target == null)
            {
                // Unknown reference shape: keep raw as target so nothing is silently lost.
                target = raw;
            }
            else if (target.StartsWith("/Game/", StringComparison.Ordinal))
            {
                int colon = target.IndexOf(':');
                if (colon >= 0)
                {
                    subPath = target.Substring(colon + 1);
                    target = target.Substring(0, colon);
                }
                int lastSlash = target.LastIndexOf('/');
                if (lastSlash >= 0)
                {
                    string seg = target.Substring(lastSlash + 1);
                    int dot = seg.IndexOf('.');
                    if (dot >= 0) target = target.Substring(0, lastSlash + 1) + seg.Substring(0, dot);
                }
            }

            string dedupeKey = ExportIndex + "\u001f" + path + "\u001f" + kind + "\u001f" + target + "\u001f" + raw;
            if (!RefKeys.Add(dedupeKey)) return;

            ReferenceKinds[kind] = ReferenceKinds.GetValueOrDefault(kind) + 1;
            References.Add(new Dictionary<string, object>
            {
                ["export_index"] = ExportIndex,
                ["export_name"] = ExportName,
                ["property"] = TrimTo(path, 240),
                ["kind"] = kind,
                ["class_name"] = className,
                ["target"] = target,
                ["sub_path"] = subPath,
                ["raw"] = TrimTo(raw, 500),
            });
            if (!string.IsNullOrEmpty(SelfPackagePath) &&
                target.StartsWith("/Game/", StringComparison.Ordinal) &&
                !string.Equals(target, SelfPackagePath, StringComparison.OrdinalIgnoreCase))
            {
                ExternalTargetPackages.Add(target);
            }
        }
    }

    private sealed class CollectSink : ILogEventSink
    {
        private readonly List<string> _sink;
        private readonly object _lock = new();
        public CollectSink(List<string> sink) => _sink = sink;
        public void Emit(LogEvent logEvent)
        {
            if (logEvent.Level >= LogEventLevel.Warning)
            {
                lock (_lock) _sink.Add(logEvent.RenderMessage());
            }
        }
    }
}
