using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Exports.Engine;
using CUE4Parse.UE4.Assets.Exports.Sound;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace GameplayExtractor;

internal static class Program
{
    private const string ToolVersion = "1.0.0";
    private const string GameProject = "PUKEY_GODDESS_SHOT_TRICK";

    private static int Main(string[] args)
    {
        string? originalArg = null;
        string? outArg = null;
        string? usmapArg = null;
        var clean = false;
        for (var i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--original": originalArg = RequireValue(args, ref i); break;
                case "--out": outArg = RequireValue(args, ref i); break;
                case "--usmap": usmapArg = RequireValue(args, ref i); break;
                case "--clean": clean = true; break;
                case "-h" or "--help":
                    PrintUsage();
                    return 0;
                default:
                    Console.Error.WriteLine($"Unknown argument: {args[i]}");
                    PrintUsage();
                    return 2;
            }
        }

        var original = Path.GetFullPath(originalArg ?? @"C:\dgps4-cache\original\" + GameProject);
        var outDir = Path.GetFullPath(outArg ?? Path.Combine(Directory.GetCurrentDirectory(), "analysis", "gameplay", "extracted"));
        if (!Directory.Exists(original))
        {
            Console.Error.WriteLine($"Original game directory not found: {original}");
            return 2;
        }

        var paksDir = Path.Combine(original, "Content", "Paks");
        var exe = FindShippingExe(Path.Combine(original, "Binaries", "Win64"));
        if (!Directory.Exists(paksDir) || exe == null)
        {
            Console.Error.WriteLine($"Could not find Content/Paks or shipping exe under {original}");
            return 2;
        }

        if (clean && Directory.Exists(outDir))
        {
            Console.WriteLine($"[clean] removing {outDir}");
            Directory.Delete(outDir, recursive: true);
        }
        Directory.CreateDirectory(outDir);

        // 1. usmap mappings (required for unversioned cooked properties).
        var usmapPath = usmapArg;
        if (string.IsNullOrWhiteSpace(usmapPath))
        {
            var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(exe + "|" + new FileInfo(exe).Length)))[..12];
            usmapPath = Path.Combine(Path.GetTempPath(), $"dgps4_gameplay_{hash}.usmap");
        }
        if (!File.Exists(usmapPath))
        {
            Console.WriteLine($"[usmap] generating {usmapPath} from {Path.GetFileName(exe)}");
            var ok = UsmapGenerator.Generate(exe, usmapPath, EUsmapCompressionMethod.None);
            if (!ok || !File.Exists(usmapPath))
            {
                Console.Error.WriteLine("Usmap generation failed.");
                return 3;
            }
        }
        else
        {
            Console.WriteLine($"[usmap] using existing {usmapPath} ({new FileInfo(usmapPath).Length} bytes)");
        }

        // 2. Mount IoStore/pak provider. UE5.6 works where UE5.5 parsing fails on these packages.
        var sink = new CaptureSink();
        Log.Logger = new LoggerConfiguration().MinimumLevel.Warning().WriteTo.Sink(sink).CreateLogger();
        CUE4ParseLog.UseLogger(Log.Logger);

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(EGame.GAME_UE5_6));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(usmapPath);
        provider.Initialize();
        provider.Mount();

        var allMountedKeys = provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal).ToList();
        var contentPrefix = GameProject + "/Content/";
        var bacchusPrefix = contentPrefix + "Bacchus/";
        var uassetKeys = allMountedKeys
            .Where(k => k.StartsWith(bacchusPrefix, StringComparison.Ordinal) && k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase))
            .ToList();

        // Mounted path -> game asset path mapping (for external reference checks).
        var mountedAssetPaths = new HashSet<string>(StringComparer.Ordinal);
        var mountedMapPaths = new HashSet<string>(StringComparer.Ordinal);
        var mountedFileStems = new HashSet<string>(StringComparer.Ordinal);
        string? mountedContentAbs = null;
        foreach (var k in allMountedKeys)
        {
            var ci = k.IndexOf("/Content/", StringComparison.Ordinal);
            if (ci >= 0)
            {
                var contentRel = k[(ci + "/Content/".Length)..];
                mountedFileStems.Add("/Game/" + contentRel);
                if (contentRel.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase))
                    mountedAssetPaths.Add("/Game/" + contentRel[..^".uasset".Length]);
                else if (contentRel.EndsWith(".umap", StringComparison.OrdinalIgnoreCase))
                    mountedMapPaths.Add("/Game/" + contentRel[..^".umap".Length]);
            }
            else
            {
                mountedFileStems.Add(k);
            }
        }
        mountedContentAbs = Path.Combine(original, "Content");
        mountedFileStems.Add("/Game");

        var serializer = JsonSerializer.Create(new JsonSerializerSettings
        {
            ReferenceLoopHandling = ReferenceLoopHandling.Ignore,
            TypeNameHandling = TypeNameHandling.None,
            MaxDepth = 64,
            NullValueHandling = NullValueHandling.Include,
        });

        // 3. Process every Bacchus package.
        var inventory = new List<InventoryRow>();
        var scopeRecords = new List<ScopedRecord>(); // canonical records for generic data categories
        var textTables = new List<JObject>();
        var tableFiles = new List<(string Name, JObject Record)>();
        var scriptAssets = new List<(string Category, JObject Record)>();
        var soundWaveRecords = new List<JObject>();
        var soundCueRecords = new List<JObject>();
        var soundSystemRecords = new List<JObject>();
        var undecodableInScope = new List<JObject>();
        var packagesWithLogs = new List<JObject>();
        var allRootClassCounts = new SortedDictionary<string, int>(StringComparer.Ordinal);
        var allReferences = new HashSet<string>(StringComparer.Ordinal);
        int loadFailures = 0;
        int rootUnavailable = 0;
        var sw = Stopwatch.StartNew();

        foreach (var key in uassetKeys)
        {
            var assetPath = KeyToAssetPath(key);
            var shortName = assetPath[(assetPath.LastIndexOf('/') + 1)..];
            sink.Clear();
            List<UObject?> exports;
            var exportErrors = new Dictionary<int, string>();
            try
            {
                var pkg = provider.LoadPackage(key);
                exports = new List<UObject?>(pkg.ExportsLazy.Length);
                for (var i = 0; i < pkg.ExportsLazy.Length; i++)
                {
                    try
                    {
                        exports.Add(pkg.ExportsLazy[i].Value);
                    }
                    catch (Exception e)
                    {
                        exports.Add(null);
                        exportErrors[i] = $"{e.GetType().Name}: {e.Message}";
                    }
                }
            }
            catch (Exception e)
            {
                loadFailures++;
                var msg = $"{e.GetType().Name}: {e.Message}";
                inventory.Add(new InventoryRow(assetPath, "(package_load_failed)", 0, 0, "error", 1, msg));
                undecodableInScope.Add(new JObject { ["asset"] = assetPath, ["status"] = "package_load_failed", ["messages"] = new JArray(msg) });
                continue;
            }

            var logs = sink.Snapshot();
            var logMessages = logs.Select(SummarizeLogEvent).Where(m => m.Length > 0).ToList();
            var warningCount = logs.Count;

            // Root export: Outer is ResolvedPackageObject (or null in synthetic packages); prefer the export
            // whose name matches the package stem when a package contains more than one root-level export.
            var rootIdx = -1;
            for (var i = 0; i < exports.Count; i++)
            {
                var ex = exports[i];
                if (ex == null) continue;
                if (ex.Outer is null or ResolvedPackageObject)
                {
                    if (rootIdx < 0 || string.Equals(ex.Name, shortName, StringComparison.Ordinal)) rootIdx = i;
                }
            }
            if (rootIdx < 0)
            {
                for (var i = 0; i < exports.Count; i++)
                {
                    if (exports[i] != null && string.Equals(exports[i]!.Name, shortName, StringComparison.Ordinal))
                    {
                        rootIdx = i;
                        break;
                    }
                }
            }
            if (rootIdx < 0)
            {
                rootUnavailable++;
                var errs = exportErrors.Count > 0
                    ? string.Join("; ", exportErrors.OrderBy(k => k.Key).Select(k => $"[{k.Key}] {k.Value}"))
                    : "no exports loaded";
                inventory.Add(new InventoryRow(assetPath, "(root_unavailable)", exports.Count, 0, "error", Math.Max(1, warningCount), errs));
                undecodableInScope.Add(new JObject { ["asset"] = assetPath, ["status"] = "root_unavailable", ["messages"] = new JArray(errs) });
                continue;
            }

            var root = exports[rootIdx]!;
            var rootClass = root.ExportType;
            var rootName = root.Name;
            var rootProps = SafePropertyCount(root);
            allRootClassCounts[rootClass] = allRootClassCounts.GetValueOrDefault(rootClass) + 1;

            // Log capture may include repeated messages; keep unique ordered.
            var uniqueMessages = logMessages.Distinct().ToList();
            var rootFailed = root != null && RootFailedByLogs(rootClass, rootName, uniqueMessages);
            var loggedErrors = warningCount > 0;
            if (loggedErrors)
            {
                var msgs = new JArray(uniqueMessages.Take(8).Select(m => (JToken)m));
                packagesWithLogs.Add(new JObject
                {
                    ["asset"] = assetPath,
                    ["rootClass"] = rootClass,
                    ["rootName"] = rootName,
                    ["rootProperties"] = rootProps,
                    ["warningCount"] = warningCount,
                    ["rootDecodeFailed"] = rootFailed,
                    ["messages"] = msgs,
                });
            }

            // Scope classification.
            var scope = Classify(assetPath, rootClass);
            var scopeName = scope?.Category ?? "out-of-scope";

            // For in-scope records that fail or have warnings, note them in the undecodable report.
            if (scope != null)
            {
                if (root != null && rootFailed)
                {
                    undecodableInScope.Add(new JObject
                    {
                        ["asset"] = assetPath,
                        ["rootClass"] = rootClass,
                        ["status"] = "root_decode_failed",
                        ["warningCount"] = warningCount,
                        ["messages"] = new JArray(uniqueMessages.Take(8).Select(m => (JToken)m)),
                    });
                }
                else if (rootProps == 0 && scope.ExpectsProperties && warningCount == 0)
                {
                    undecodableInScope.Add(new JObject
                    {
                        ["asset"] = assetPath,
                        ["rootClass"] = rootClass,
                        ["status"] = "empty_root_properties",
                        ["note"] = "Root export decoded without error logs but has zero tagged properties; may be intentionally empty or natively serialized. Verify before relying on defaults.",
                        ["warningCount"] = 0,
                        ["messages"] = new JArray(),
                    });
                }
                else if (loggedErrors)
                {
                    undecodableInScope.Add(new JObject
                    {
                        ["asset"] = assetPath,
                        ["rootClass"] = rootClass,
                        ["status"] = "root_ok_with_child_warnings",
                        ["note"] = "Root/data properties decoded; one or more child/subobject exports (typically BlueprintGeneratedClass instances or functions) emitted decode errors.",
                        ["warningCount"] = warningCount,
                        ["messages"] = new JArray(uniqueMessages.Take(8).Select(m => (JToken)m)),
                    });
                }
            }

            if (scope == null || root == null)
            {
                inventory.Add(new InventoryRow(assetPath, rootClass, exports.Count, rootProps, scopeName, warningCount, uniqueMessages.FirstOrDefault() ?? ""));
                continue;
            }

            // Build the canonical record.
            try
            {
                JObject record;
                if (rootClass == "DataTable" && root is UDataTable dt)
                {
                    record = BuildDataTableRecord(assetPath, root, rootIdx, dt, serializer, allReferences);
                }
                else
                {
                    record = BuildGenericRecord(assetPath, exports, exportErrors, rootIdx, serializer, allReferences, out var objectsCount, out var childWarnings);
                }

                // Attach decode status metadata only when something was wrong.
                if (rootFailed)
                {
                    record["decodeStatus"] = "root_decode_failed";
                }
                if (loggedErrors)
                {
                    record["decodeWarningCount"] = warningCount;
                    record["decodeWarnings"] = new JArray(uniqueMessages.Take(6).Select(m => (JToken)m));
                }

                // Route record into the category output.
                switch (scope.Category)
                {
                    case "text_tables":
                        var textRecord = TransformLocalizeText(record, assetPath, shortName, rootIdx, out var textStats);
                        textTables.Add(textRecord);
                        scopeRecords.Add(new ScopedRecord(scope.Category, $"text/{shortName}.json", textRecord, textStats));
                        break;
                    case "data_tables":
                        tableFiles.Add((shortName, record));
                        break;
                    case "event_scripts":
                        scriptAssets.Add((scope.SubCategory ?? "other", record));
                        break;
                    case "sound_waves":
                        soundWaveRecords.Add(BuildSoundWaveRecord(record, root, assetPath));
                        break;
                    case "sound_cues":
                        soundCueRecords.Add(record);
                        break;
                    case "sound_system":
                        soundSystemRecords.Add(record);
                        break;
                    default:
                        scopeRecords.Add(new ScopedRecord(scope.Category, scope.File!, record, null));
                        break;
                }
            }
            catch (Exception e)
            {
                undecodableInScope.Add(new JObject
                {
                    ["asset"] = assetPath,
                    ["rootClass"] = rootClass,
                    ["status"] = "extraction_exception",
                    ["messages"] = new JArray($"{e.GetType().Name}: {e.Message}"),
                });
            }

            inventory.Add(new InventoryRow(assetPath, rootClass, exports.Count, rootProps, scopeName, warningCount, uniqueMessages.FirstOrDefault() ?? ""));
        }

        Console.WriteLine($"[scan] packages={uassetKeys.Count} loadFailures={loadFailures} rootUnavailable={rootUnavailable} warningsPackages={packagesWithLogs.Count} elapsed={sw.Elapsed.TotalSeconds:F1}s");

        // 4. Write category files.
        var writtenFiles = new SortedDictionary<string, FileStat>(StringComparer.Ordinal);
        var categoryFiles = new SortedDictionary<string, List<string>>(StringComparer.Ordinal);
        var categoryCounts = new SortedDictionary<string, int>(StringComparer.Ordinal);

        void WriteRawFile(string relPath, string text, string category, int recordCount)
        {
            var full = Path.Combine(outDir, relPath.Replace('/', Path.DirectorySeparatorChar));
            Directory.CreateDirectory(Path.GetDirectoryName(full)!);
            File.WriteAllText(full, text, new UTF8Encoding(false));
            var bytes = Encoding.UTF8.GetBytes(text);
            var sha = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
            writtenFiles[relPath] = new FileStat(bytes.Length, sha, recordCount, category);
            if (!categoryFiles.TryGetValue(category, out var list)) categoryFiles[category] = list = new List<string>();
            list.Add(relPath);
            categoryCounts[category] = categoryCounts.GetValueOrDefault(category) + recordCount;
        }
        void WriteFile(string relPath, JToken token, string category, int recordCount)
            => WriteRawFile(relPath, token.ToString(Formatting.None) + "\n", category, recordCount);

        // Group scopeRecords by category, preserving asset order.
        foreach (var grp in scopeRecords.GroupBy(r => r.Category).OrderBy(g => g.Key, StringComparer.Ordinal))
        {
            var first = grp.First();
            if (first.PerAssetFile)
            {
                // Per-asset files (localization tables).
                var langs = new List<string>();
                var entriesStats = new JArray();
                foreach (var rec in grp.OrderBy(r => (string)r.Record["asset"]!, StringComparer.Ordinal))
                {
                    WriteFile(rec.File!, rec.Record, grp.Key, 1);
                    if (rec.Record["languages"] is JArray la && langs.Count == 0 && la.Count > 0)
                        langs.AddRange(la.Select(x => (string)x!));
                    if (rec.Extra != null) entriesStats.Add(rec.Extra);
                }
                // text/index.json summary.
                var textIndex = new JObject
                {
                    ["category"] = "text_tables",
                    ["languageOrder"] = new JArray(langs),
                    ["totalKeys"] = entriesStats.Sum(e => (int)e["keyCount"]!),
                    ["tables"] = entriesStats,
                };
                WriteFile("text/index.json", textIndex, "text_tables", 0);
            }
            else
            {
                var assets = new JArray(grp.OrderBy(r => (string)r.Record["asset"]!, StringComparer.Ordinal).Select(r => (JToken)r.Record));
                var wrapper = new JObject
                {
                    ["category"] = grp.Key,
                    ["assetCount"] = assets.Count,
                    ["assets"] = assets,
                };
                WriteFile(first.File!, wrapper, grp.Key, assets.Count);
            }
        }

        // Event scripts grouped by folder category.
        foreach (var grp in scriptAssets.GroupBy(s => s.Category).OrderBy(g => g.Key, StringComparer.Ordinal))
        {
            var assets = new JArray(grp.OrderBy(s => (string)s.Record["asset"]!, StringComparer.Ordinal).Select(s => (JToken)s.Record));
            var wrapper = new JObject
            {
                ["category"] = grp.Key,
                ["assetCount"] = assets.Count,
                ["assets"] = assets,
            };
            WriteFile($"event_scripts/{grp.Key}.json", wrapper, "event_scripts", assets.Count);
        }

        // Data tables: write each DT file plus an aggregate? Per-table files only (indexed).
        foreach (var (name, rec) in tableFiles.OrderBy(t => t.Name, StringComparer.Ordinal))
        {
            WriteFile($"data/tables/{name}.json", rec, "data_tables", 1);
        }

        // Audio files.
        if (soundWaveRecords.Count > 0)
        {
            var sorted = soundWaveRecords.OrderBy(r => (string)r["asset"]!, StringComparer.Ordinal).ToList();
            WriteFile("audio/cues.json", new JObject
            {
                ["category"] = "audio_cues",
                ["assetCount"] = sorted.Count,
                ["assets"] = new JArray(sorted),
            }, "audio_cues", sorted.Count);
        }
        if (soundCueRecords.Count > 0)
        {
            var sorted = soundCueRecords.OrderBy(r => (string)r["asset"]!, StringComparer.Ordinal).ToList();
            WriteFile("audio/sound_cues.json", new JObject
            {
                ["category"] = "audio_sound_cues",
                ["assetCount"] = sorted.Count,
                ["assets"] = new JArray(sorted),
            }, "audio_sound_cues", sorted.Count);
        }
        if (soundSystemRecords.Count > 0)
        {
            var sorted = soundSystemRecords.OrderBy(r => (string)r["asset"]!, StringComparer.Ordinal).ToList();
            WriteFile("audio/sound_system.json", new JObject
            {
                ["category"] = "audio_sound_system",
                ["assetCount"] = sorted.Count,
                ["assets"] = new JArray(sorted),
            }, "audio_sound_system", sorted.Count);
        }

        // Curves are collected via generic scopeRecords already; UI asset index derived from inventory.
        var uiAssets = inventory
            .Where(r => r.Asset.StartsWith("/Game/Bacchus/Art/UI/", StringComparison.Ordinal))
            .OrderBy(r => r.Asset, StringComparer.Ordinal)
            .Select(r => new JObject
            {
                ["asset"] = r.Asset,
                ["rootClass"] = r.RootClass,
                ["exports"] = r.Exports,
                ["rootProperties"] = r.RootProperties,
                ["decoded"] = r.WarningCount == 0,
                ["warningCount"] = r.WarningCount,
            }).ToList();
        if (uiAssets.Count > 0)
        {
            WriteFile("ui/ui_asset_index.json", new JObject
            {
                ["category"] = "ui_asset_index",
                ["note"] = "Inventory of /Game/Bacchus/Art/UI uassets. Only DA_ComicMovie_* animation data, staff roll data, and localization tables are extracted; widget/blueprint bytecode is out of scope.",
                ["assetCount"] = uiAssets.Count,
                ["assets"] = new JArray(uiAssets),
            }, "ui_asset_index", uiAssets.Count);
        }

        // Inventory TSV (all Bacchus uassets).
        var invSb = new StringBuilder();
        invSb.Append("asset\troot_class\texports\troot_properties\tscope\twarning_count\tfirst_log\n");
        foreach (var r in inventory.OrderBy(r => r.Asset, StringComparer.Ordinal))
        {
            invSb.Append(r.Asset).Append('\t').Append(r.RootClass).Append('\t').Append(r.Exports).Append('\t').Append(r.RootProperties).Append('\t')
                .Append(r.Scope).Append('\t').Append(r.WarningCount).Append('\t').Append(CleanTsv(r.FirstLog)).Append('\n');
        }
        WriteRawFile("inventory.tsv", invSb.ToString(), "reports", 0);

        // Undecodable / warnings report.
        var undecodable = new JObject
        {
            ["schemaVersion"] = 1,
            ["summary"] = new JObject
            {
                ["bacchusUassets"] = inventory.Count,
                ["packageLoadFailures"] = loadFailures,
                ["rootUnavailable"] = rootUnavailable,
                ["packagesWithDecodeLogs"] = packagesWithLogs.Count,
                ["inScopeEntries"] = undecodableInScope.Count,
                ["inScopeRootDecodeFailed"] = undecodableInScope.Count(e => (string?)e["status"] == "root_decode_failed"),
                ["inScopeEmptyRootProperties"] = undecodableInScope.Count(e => (string?)e["status"] == "empty_root_properties"),
                ["inScopeRootOkWithChildWarnings"] = undecodableInScope.Count(e => (string?)e["status"] == "root_ok_with_child_warnings"),
                ["inScopeExtractionException"] = undecodableInScope.Count(e => (string?)e["status"] == "extraction_exception"),
            },
            ["inScopeIssues"] = new JArray(undecodableInScope.OrderBy(e => (string)e["asset"]!, StringComparer.Ordinal)),
            ["allBacchusPackagesWithDecodeLogs"] = new JArray(packagesWithLogs.OrderBy(e => (string)e["asset"]!, StringComparer.Ordinal)),
            ["notes"] = new JArray(
                "CUE4Parse 1.2.2.202612 with EGame.GAME_UE5_6 + generated usmap decoded every package container (0 load failures) but emitted non-fatal decode logs for some exports/classes.",
                "Out-of-scope art/blueprint packages (StaticMesh, SkeletalMesh assets, BlueprintGeneratedClass functions, Widget blueprints) account for most decode logs; all are listed in allBacchusPackagesWithDecodeLogs.",
                "BlueprintGeneratedClass assets referenced by skill items (BP_SkillEffect_* / GA_* abilities, templates .1) could not have their class/CDO defaults decoded; DataAsset records still keep the template/class references.",
                "Data_PlayerSearch failed root decode; Data_AbilitySet_Player and DA_Fam_SelectGrassAlgorithm decoded with zero tagged properties and no error log (verify natively serialized fields before assuming empty)."
            )
        };
        WriteFile("undecodable_assets.json", undecodable, "reports", 0);

        // Reference resolution report.
        var refList = allReferences.OrderBy(r => r, StringComparer.Ordinal).ToList();
        var resolvedAssets = new List<string>();
        var resolvedMaps = new List<string>();
        var resolvedOther = new List<string>();
        var unresolved = new List<string>();
        foreach (var r in refList)
        {
            if (mountedAssetPaths.Contains(r)) resolvedAssets.Add(r);
            else if (mountedMapPaths.Contains(r)) resolvedMaps.Add(r);
            else if (mountedFileStems.Contains(r) || IsMountedFileLike(r, allMountedKeys, mountedContentAbs)) resolvedOther.Add(r);
            else unresolved.Add(r);
        }
        var referencesReport = new JObject
        {
            ["summary"] = new JObject
            {
                ["uniqueExternalReferences"] = refList.Count,
                ["resolvedToUassetPackages"] = resolvedAssets.Count,
                ["resolvedToUmapMaps"] = resolvedMaps.Count,
                ["resolvedToOtherContentOrEnginePaths"] = resolvedOther.Count,
                ["unresolved"] = unresolved.Count,
            },
            ["unresolved"] = new JArray(unresolved),
            ["resolvedToUassetPackages"] = new JArray(resolvedAssets),
            ["resolvedToUmapMaps"] = new JArray(resolvedMaps),
            ["resolvedToOtherContentOrEnginePaths"] = new JArray(resolvedOther),
            ["note"] = "External asset references collected from extracted properties (object/soft-object references) and subobject templates. Resolved against the mounted original file list (.uasset packages and .umap maps). Unresolved entries are dangling or engine-internal paths (see validation/report).",
        };
        WriteFile("references_report.json", referencesReport, "reports", 0);

        // 5. index.json manifest.
        var filesToken = new JObject();
        foreach (var kv in writtenFiles)
        {
            filesToken[kv.Key] = new JObject
            {
                ["category"] = kv.Value.Category,
                ["recordCount"] = kv.Value.RecordCount,
                ["bytes"] = kv.Value.Bytes,
                ["sha256"] = kv.Value.Sha256,
            };
        }
        var categoriesToken = new JObject();
        foreach (var cat in categoryFiles.Keys.OrderBy(k => k, StringComparer.Ordinal))
        {
            categoriesToken[cat] = new JObject
            {
                ["recordCount"] = categoryCounts[cat],
                ["files"] = new JArray(categoryFiles[cat].OrderBy(f => f, StringComparer.Ordinal)),
            };
        }
        var classCountsToken = new JObject();
        foreach (var kv in allRootClassCounts) classCountsToken[kv.Key] = kv.Value;

        var index = new JObject
        {
            ["schemaVersion"] = 1,
            ["generator"] = new JObject
            {
                ["name"] = "tools/gameplay/GameplayExtractor",
                ["version"] = ToolVersion,
                ["runtime"] = ".NET 10 / CUE4Parse 1.2.2.202612",
                ["engineVersionGame"] = "EGame.GAME_UE5_6",
                ["mappings"] = "usmap generated from original shipping exe via UsmapGenerator (not committed)",
            },
            ["source"] = new JObject
            {
                ["game"] = "Drunken Goddess Reflux (PUKEY_GODDESS_SHOT_TRICK) original Windows UE5 build",
                ["originalDir"] = original,
                ["paksDir"] = paksDir,
                ["exe"] = Path.GetFileName(exe),
                ["mountedFiles"] = allMountedKeys.Count,
                ["bacchusUassets"] = uassetKeys.Count,
            },
            ["stats"] = new JObject
            {
                ["bacchusUassets"] = uassetKeys.Count,
                ["packagesLoaded"] = uassetKeys.Count - loadFailures,
                ["packageLoadFailures"] = loadFailures,
                ["rootUnavailable"] = rootUnavailable,
                ["packagesWithDecodeLogs"] = packagesWithLogs.Count,
                ["inScopeAssetCount"] = scopeRecords.Count + tableFiles.Count + scriptAssets.Count + soundWaveRecords.Count + soundCueRecords.Count + soundSystemRecords.Count,
                ["genericScopeRecords"] = scopeRecords.Count,
                ["dataTables"] = tableFiles.Count,
                ["localizeTables"] = textTables.Count,
                ["eventScripts"] = scriptAssets.Count,
                ["soundWaves"] = soundWaveRecords.Count,
                ["soundCues"] = soundCueRecords.Count,
                ["soundSystemAssets"] = soundSystemRecords.Count,
                ["writtenFilesIncludingManifest"] = writtenFiles.Count + 1,
            },
            ["bacchusRootClassCounts"] = classCountsToken,
            ["categories"] = categoriesToken,
            ["files"] = filesToken,
            ["references"] = new JObject
            {
                ["reportFile"] = "references_report.json",
                ["uniqueExternalReferences"] = refList.Count,
                ["resolvedToUassetPackages"] = resolvedAssets.Count,
                ["resolvedToUmapMaps"] = resolvedMaps.Count,
                ["resolvedToOtherContentOrEnginePaths"] = resolvedOther.Count,
                ["unresolved"] = unresolved.Count,
            },
            ["undecodableReport"] = new JObject
            {
                ["file"] = "undecodable_assets.json",
                ["inScopeIssues"] = undecodableInScope.Count,
                ["allBacchusPackagesWithDecodeLogs"] = packagesWithLogs.Count,
            },
            ["inventoryFile"] = "inventory.tsv",
            ["canonicalization"] = new JObject
            {
                ["ftext"] = "{table, key} for localized table references, {literal} for inline string literals, {text} for culture-invariant strings, null for empty FText.",
                ["soundWave"] = "Root properties omit CookedEnvelopeTimeData (waveform preview points, summarized as envelopePointCount); raw audio chunk bytes are never included; stream/audio summaries carry format, sizes, channels, sample rate, duration.",
                ["assetReference"] = "{asset: '/Game/...'} for root asset references; {asset, export?, class?, name?} for non-root external object references; {$ref: '#/objects/N'} or {$ref: '#'} for same-package exports.",
                ["softObjectPath"] = "{asset, subPath?}.",
                ["gameplayTag"] = "Flattened to dotted tag string.",
                ["maps"] = "TMap is an ordered array of {Key, Value} entries (raw CUE4Parse shape).",
                ["enums"] = "Strings of form EnumName::Value.",
                ["objects"] = "Per-record map keyed by export index string for non-root exports; refs use #/objects/<index>.",
            },
        };
        var indexPath = Path.Combine(outDir, "index.json");
        var indexText = index.ToString(Formatting.Indented) + "\n";
        File.WriteAllText(indexPath, indexText, new UTF8Encoding(false));

        Console.WriteLine($"[write] {outDir}: {writtenFiles.Count} data files + index.json; inScope={index["stats"]!["inScopeAssetCount"]}");
        Console.WriteLine($"[summary] textTables={textTables.Count} tables={tableFiles.Count} scripts={scriptAssets.Count} soundWaves={soundWaveRecords.Count} soundCues={soundCueRecords.Count} system={soundSystemRecords.Count} refs={refList.Count} unresolved={unresolved.Count}");
        return 0;
    }

    // ---------------------------------------------------------------------
    // Record builders
    // ---------------------------------------------------------------------

    private static JObject BuildGenericRecord(string assetPath, List<UObject?> exports, Dictionary<int, string> exportErrors, int rootIdx, JsonSerializer serializer, HashSet<string> allReferences, out int objectsCount, out int childWarnings)
    {
        objectsCount = 0;
        childWarnings = 0;
        var root = exports[rootIdx]!;
        var record = new JObject
        {
            ["asset"] = assetPath,
            ["className"] = root.ExportType,
            ["name"] = root.Name,
            ["exportIndex"] = rootIdx,
        };
        var canonicalizer = new Canonicalizer(assetPath, rootIdx, allReferences);
        record["properties"] = CanonicalizeProperties(root, serializer, canonicalizer, allReferences);

        JObject? objects = null;
        for (var i = 0; i < exports.Count; i++)
        {
            if (i == rootIdx) continue;
            var ex = exports[i];
            if (ex == null)
            {
                if (exportErrors.TryGetValue(i, out var loadError))
                {
                    objects ??= new JObject();
                    objects[i.ToString()] = new JObject { ["$error"] = loadError };
                    objectsCount++;
                }
                continue;
            }
            try
            {
                if (ex.Name == "Function" || ex.ExportType == "Function") continue;
                var child = new JObject
                {
                    ["name"] = ex.Name,
                    ["className"] = ex.ExportType,
                };
                // Outer index (local) or external ref.
                var outerToken = ResolveOuter(ex, assetPath, rootIdx, exports, allReferences);
                if (outerToken != null) child["outer"] = outerToken;
                if (ex.Template != null)
                {
                    var t = SerializeResolvedObject(ex.Template, serializer);
                    if (t != null) child["template"] = canonicalizer.Canonicalize(t);
                }
                child["properties"] = CanonicalizeProperties(ex, serializer, canonicalizer, allReferences);
                objects ??= new JObject();
                objects[i.ToString()] = child;
                objectsCount++;
            }
            catch (Exception e)
            {
                objects ??= new JObject();
                objects[i.ToString()] = new JObject
                {
                    ["name"] = TryGetExportName(ex),
                    ["className"] = TryGetExportClass(ex),
                    ["$error"] = $"{e.GetType().Name}: {e.Message}",
                };
                objectsCount++;
                childWarnings++;
            }
        }
        if (objects != null) record["objects"] = objects;
        return record;
    }

    private static string TryGetExportName(UObject ex)
    {
        try { return ex.Name; } catch { return "(unknown)"; }
    }

    private static string TryGetExportClass(UObject ex)
    {
        try { return ex.ExportType; } catch { return "(unknown)"; }
    }

    private static JObject BuildDataTableRecord(string assetPath, UObject root, int rootIdx, UDataTable table, JsonSerializer serializer, HashSet<string> allReferences)
    {
        var canonicalizer = new Canonicalizer(assetPath, rootIdx, allReferences);
        var record = new JObject
        {
            ["asset"] = assetPath,
            ["className"] = "DataTable",
            ["name"] = root.Name,
            ["exportIndex"] = rootIdx,
            ["rowStruct"] = table.RowStructName ?? "",
        };
        var rows = new JObject();
        foreach (var kv in table.RowMap.OrderBy(kv => kv.Key.Text, StringComparer.Ordinal))
        {
            JToken raw;
            try
            {
                raw = JToken.FromObject(kv.Value, serializer);
            }
            catch (Exception e)
            {
                raw = new JObject { ["$error"] = $"{e.GetType().Name}: {e.Message}" };
            }
            rows[kv.Key.Text] = canonicalizer.Canonicalize(raw);
        }
        record["rowCount"] = rows.Count;
        record["rows"] = rows;
        return record;
    }

    private static JObject BuildSoundWaveRecord(JObject record, UObject root, string assetPath)
    {
        var props = record["properties"] as JObject ?? new JObject();
        // CookedEnvelopeTimeData is a visual waveform envelope (hundreds of amplitude/time points per cue,
        // ~8 MB of JSON in total) and is not gameplay-relevant. Keep only its point count.
        if (props["CookedEnvelopeTimeData"] is JArray envelope)
        {
            record["envelopePointCount"] = envelope.Count;
            props.Remove("CookedEnvelopeTimeData");
        }
        long totalSamples = 0;
        var ts = props["TotalSamples"];
        if (ts != null)
        {
            if (ts.Type == JTokenType.Float) totalSamples = (long)(double)ts;
            else if (ts.Type == JTokenType.Integer) totalSamples = (long)ts;
        }

        var audio = new JObject
        {
            ["looping"] = props["bLooping"]?.Type == JTokenType.Boolean && (bool)props["bLooping"]!,
            ["channels"] = props["NumChannels"]?.Type == JTokenType.Integer ? (int)props["NumChannels"]! : (int?)null,
            ["sampleRate"] = props["SampleRate"]?.Type == JTokenType.Integer ? (int)props["SampleRate"]! : (int?)null,
            ["durationSeconds"] = props["Duration"]?.Type is JTokenType.Float or JTokenType.Integer ? (double?)props["Duration"] : null,
            ["totalSamples"] = totalSamples,
            ["soundGroup"] = props["SoundGroup"]?.Type == JTokenType.String ? (string?)props["SoundGroup"] : null,
            ["soundClass"] = props["SoundClassObject"] is JObject sco && sco["asset"] != null ? (string?)sco["asset"] : null,
        };

        // Keep root properties (canonicalized) and add compact stream metadata.
        if (root is USoundWave sw)
        {
            if (sw.RunningPlatformData != null)
            {
                var rpd = sw.RunningPlatformData;
                var stream = new JObject
                {
                    ["format"] = rpd.AudioFormat.Text,
                    ["chunks"] = rpd.NumChunks,
                    ["dataBytes"] = rpd.Chunks?.Sum(c => (long)c.DataSize) ?? 0,
                    ["audioDataBytes"] = rpd.Chunks?.Sum(c => (long)c.AudioDataSize) ?? 0,
                    ["sampleFrames"] = totalSamples,
                };
                if (rpd.Chunks != null && rpd.Chunks.Length > 0)
                {
                    stream["lastChunkSeekFrame"] = rpd.Chunks[^1].SeekOffsetInAudioFrames;
                    stream["bulkDataPayloadBytes"] = rpd.Chunks.Sum(c => (long)c.BulkData.Header.SizeOnDisk);
                }
                record["stream"] = stream;
                audio["format"] = rpd.AudioFormat.Text;
                audio["dataBytes"] = stream["dataBytes"];
            }
            if (sw.CompressedFormatData != null)
            {
                record["compressedFormatData"] = true;
            }
            if (sw.RawData != null)
            {
                record["rawDataBytes"] = sw.RawData.Header.SizeOnDisk;
            }
            if (sw.Subtitles is { Length: > 0 })
            {
                record["subtitles"] = JToken.FromObject(sw.Subtitles);
            }
        }
        // Derived category from path.
        var marker = "/Bacchus/Audio/";
        var idx = assetPath.IndexOf(marker, StringComparison.Ordinal);
        var cat = "Audio";
        if (idx >= 0)
        {
            var rest = assetPath[(idx + marker.Length)..];
            var slash = rest.IndexOf('/');
            cat = slash > 0 ? rest[..slash] : rest;
        }
        record["audioCategory"] = cat;
        audio["audioCategory"] = cat;
        record["audio"] = audio;
        return record;
    }

    private static JObject TransformLocalizeText(JObject record, string assetPath, string shortName, int rootIdx, out JObject stats)
    {
        var result = new JObject
        {
            ["asset"] = assetPath,
            ["className"] = "LocalizeTextData",
            ["name"] = shortName,
            ["exportIndex"] = rootIdx,
        };
        var props = record["properties"] as JObject ?? new JObject();
        var languages = (props["Languages"] as JArray)?.Select(x => (string)x!).ToList() ?? new List<string>();
        var entriesRaw = props["LocalizeTexts"] as JArray ?? new JArray();
        var entries = new JArray();
        var mismatch = 0;
        foreach (var e in entriesRaw.OfType<JObject>())
        {
            var key = (string?)e["Key"] ?? "";
            var texts = e["Texts"] as JArray ?? new JArray();
            var map = new JObject();
            for (var i = 0; i < languages.Count; i++)
            {
                map[languages[i]] = i < texts.Count ? (texts[i]?.DeepClone() ?? JValue.CreateNull()) : JValue.CreateNull();
            }
            if (texts.Count != languages.Count) mismatch++;
            entries.Add(new JObject { ["key"] = key, ["texts"] = map });
        }
        result["languages"] = new JArray(languages);
        result["entryCount"] = entries.Count;
        result["entries"] = entries;
        if (mismatch > 0) result["languageLengthMismatches"] = mismatch;
        stats = new JObject
        {
            ["asset"] = assetPath,
            ["file"] = $"text/{shortName}.json",
            ["keyCount"] = entries.Count,
            ["languages"] = languages.Count,
            ["lengthMismatches"] = mismatch,
        };
        return result;
    }

    // ---------------------------------------------------------------------
    // Helpers
    // ---------------------------------------------------------------------

    private static JToken? ResolveOuter(UObject ex, string assetPath, int rootIdx, List<UObject?> exports, HashSet<string> allReferences)
    {
        var outer = ex.Outer;
        if (outer is null or ResolvedPackageObject) return null;
        // ResolvedExportObject / ResolvedImportObject; serialize then canonicalize to local ref or external ref.
        var token = SerializeResolvedObject(outer, JsonSerializer.CreateDefault(new JsonSerializerSettings { ReferenceLoopHandling = ReferenceLoopHandling.Ignore, MaxDepth = 16 }));
        if (token == null) return null;
        var canon = new Canonicalizer(assetPath, rootIdx, allReferences);
        return canon.Canonicalize(token);
    }

    private static JToken? SerializeResolvedObject(ResolvedObject ro, JsonSerializer serializer)
    {
        try
        {
            var jo = new JObject
            {
                ["ObjectName"] = ro.GetFullName(false),
                ["ObjectPath"] = ro.ExportIndex != -1 ? $"{GetOuterMostName(ro)}.{ro.ExportIndex}" : GetOuterMostName(ro),
            };
            return jo;
        }
        catch
        {
            return null;
        }
    }

    private static string GetOuterMostName(ResolvedObject ro)
    {
        var cur = ro;
        while (cur.Outer != null) cur = cur.Outer;
        return cur.Name.Text;
    }

    private static JObject CanonicalizeProperties(UObject ex, JsonSerializer serializer, Canonicalizer canonicalizer, HashSet<string> allReferences)
    {
        var obj = new JObject();
        foreach (var prop in ex.Properties)
        {
            var key = prop.ArrayIndex > 0 ? $"{prop.Name.Text}[{prop.ArrayIndex}]" : prop.Name.Text;
            JToken raw;
            try
            {
                raw = prop.Tag == null ? JValue.CreateNull() : JToken.FromObject(prop.Tag, serializer);
            }
            catch (Exception e)
            {
                raw = new JObject { ["$error"] = $"{e.GetType().Name}: {e.Message}" };
            }
            obj[key] = canonicalizer.Canonicalize(raw);
        }
        return obj;
    }

    private static int SafePropertyCount(UObject? ex)
    {
        if (ex == null) return 0;
        try { return ex.Properties?.Count ?? 0; } catch { return 0; }
    }

    private static string SummarizeLogEvent(LogEvent ev)
    {
        var msg = ev.RenderMessage();
        if (msg.StartsWith('"') && msg.EndsWith('"') && msg.Length >= 2) msg = msg[1..^1];
        if (ev.Exception != null)
        {
            var exType = ev.Exception.GetType().Name;
            if (!msg.Contains(exType, StringComparison.Ordinal)) msg += $" [{exType}]";
        }
        return msg.Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ').Trim();
    }

    private static bool RootFailedByLogs(string rootClass, string rootName, List<string> messages)
    {
        foreach (var m in messages)
        {
            if (!m.Contains("Could not read", StringComparison.Ordinal)) continue;
            if (m.Contains(rootClass, StringComparison.Ordinal) && m.Contains(rootName, StringComparison.Ordinal)) return true;
            if (m.Contains($"\"{rootClass}\"", StringComparison.Ordinal) && m.Contains($"\"{rootName}\"", StringComparison.Ordinal)) return true;
            if (m.Contains($"\"{rootClass}\" named \"{rootName}\"", StringComparison.Ordinal)) return true;
        }
        return false;
    }

    private static string KeyToAssetPath(string key)
    {
        var idx = key.IndexOf("/Content/", StringComparison.Ordinal);
        var rel = idx >= 0 ? key[(idx + "/Content/".Length)..] : key;
        if (rel.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase)) rel = rel[..^".uasset".Length];
        return "/Game/" + rel;
    }

    private static bool IsMountedFileLike(string assetRef, List<string> allKeys, string? contentAbs)
    {
        if (contentAbs == null) return false;
        if (!assetRef.StartsWith("/Game/", StringComparison.Ordinal)) return false;
        var rel = assetRef["/Game/".Length..];
        var dir = Path.GetDirectoryName(rel.Replace('/', Path.DirectorySeparatorChar));
        var stem = Path.GetFileName(rel);
        var candidate = Path.Combine(contentAbs, dir ?? "", stem);
        return File.Exists(candidate);
    }

    private static string CleanTsv(string s) => s.Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ');

    private static string RequireValue(string[] args, ref int i)
    {
        if (i + 1 >= args.Length) throw new ArgumentException($"Missing value for {args[i]}");
        return args[++i];
    }

    private static string? FindShippingExe(string binDir)
    {
        if (!Directory.Exists(binDir)) return null;
        var cands = Directory.GetFiles(binDir, "*.exe").OrderByDescending(f => new FileInfo(f).Length).ToList();
        return cands.FirstOrDefault(f => f.Contains("Shipping", StringComparison.OrdinalIgnoreCase)) ?? cands.FirstOrDefault();
    }

    private static void PrintUsage()
    {
        Console.WriteLine("Usage: GameplayExtractor [--original <game root>] [--out <dir>] [--usmap <file>] [--clean]");
    }

    // ---------------------------------------------------------------------
    // Types
    // ---------------------------------------------------------------------

    private sealed record InventoryRow(string Asset, string RootClass, int Exports, int RootProperties, string Scope, int WarningCount, string FirstLog);
    private sealed record ScopedRecord(string Category, string File, JObject Record, JObject? Extra)
    {
        public bool PerAssetFile => Extra != null;
    }
    private sealed record FileStat(long Bytes, string Sha256, int RecordCount, string Category);
    private sealed class ScopeInfo
    {
        public required string Category { get; init; }
        public string? File { get; init; }
        public string? SubCategory { get; init; }
        public bool PerAssetFile { get; init; }
        public bool ExpectsProperties { get; init; } = true;
    }

    private static ScopeInfo? Classify(string assetPath, string rootClass)
    {
        // Audio subtree.
        if (assetPath.StartsWith("/Game/Bacchus/Audio/", StringComparison.Ordinal))
        {
            return rootClass switch
            {
                "SoundWave" => new ScopeInfo { Category = "sound_waves" },
                "SoundCue" => new ScopeInfo { Category = "sound_cues" },
                "SoundClass" or "SoundMix" or "SoundAttenuation" or "SoundSubmix"
                    or "BCS_SubmixEffectVoiceReflectionsPreset" or "SubmixEffectReverbPreset"
                    => new ScopeInfo { Category = "sound_system" },
                _ => null,
            };
        }

        switch (rootClass)
        {
            case "BCS_MainGameRuleDataAsset": return new ScopeInfo { Category = "main_game_rule", File = "data/main_game_rule.json" };
            case "BCS_DrinkDataAsset": return new ScopeInfo { Category = "drinks", File = "data/drinks.json" };
            case "BCS_DrinkDeckTemplateDataAsset": return new ScopeInfo { Category = "deck_templates", File = "data/deck_templates.json" };
            case "BCS_SkillItemDataAsset": return new ScopeInfo { Category = "skill_items", File = "data/skill_items.json" };
            case "BCS_FamSkillItemDataAsset": return new ScopeInfo { Category = "fam_skills", File = "data/fam_skills.json" };
            case "BCS_SkillItemDeckDataAsset": return new ScopeInfo { Category = "fam_skill_deck", File = "data/fam_skill_deck.json" };
            case "BCS_FamTrickCutInDataAsset": return new ScopeInfo { Category = "fam_trick_cutin", File = "data/fam_trick_cutin.json" };
            case "BCS_SoulDataAsset": return new ScopeInfo { Category = "souls", File = "data/souls.json" };
            case "BCS_KeyItemDataAsset": return new ScopeInfo { Category = "key_items", File = "data/key_items.json" };
            case "BCS_GameLevelDataAsset": return new ScopeInfo { Category = "game_levels", File = "data/game_levels.json" };
            case "BCS_InteractPointDataAsset": return new ScopeInfo { Category = "interact_points", File = "data/interact_points.json" };
            case "BCS_NegaPulseDataAsset": return new ScopeInfo { Category = "nega_pulse", File = "data/nega_pulse.json" };
            case "BCS_TipsDataAsset": return new ScopeInfo { Category = "tips", File = "data/tips.json" };
            case "BCS_DrinkerDataAsset": return new ScopeInfo { Category = "characters", File = "data/characters.json" };
            case "BCS_SearchModeCharacterDataAsset":
            case "BCS_AbilitySet":
            case "BCS_InputConfig":
            case "BCS_BartenderSelectGlassAlgorithmDataAsset":
            case "SIB_SteamInputActionMappings":
                return new ScopeInfo { Category = "character_setup", File = "data/character_setup.json" };
            case "BCS_ChobiAssetTable": return new ScopeInfo { Category = "chobi_asset_table", File = "data/chobi_asset_table.json" };
            case "BCS_FamMouthDataAsset": return new ScopeInfo { Category = "fam_mouth_table", File = "data/fam_mouth_table.json" };
            case "BCS_FamAnimationDataAsset":
                return assetPath.StartsWith("/Game/Bacchus/Art/UI/Comic/Movie/", StringComparison.Ordinal)
                    ? new ScopeInfo { Category = "ui_comic_movies", File = "ui/comic_movies.json" }
                    : new ScopeInfo { Category = "fam_animations", File = "data/fam_animations.json" };
            case "BCS_StaffRollDataAsset": return new ScopeInfo { Category = "ui_staff_rolls", File = "ui/staff_rolls.json" };
            case "BCS_LevelLookDataAsset": return new ScopeInfo { Category = "level_looks", File = "data/level_looks.json" };
            case "CurveFloat":
            case "CurveVector":
                return new ScopeInfo { Category = "curves", File = "data/curves.json" };
            case "LocalizeTextData": return new ScopeInfo { Category = "text_tables", PerAssetFile = true, ExpectsProperties = true };
            case "DataTable": return new ScopeInfo { Category = "data_tables", PerAssetFile = true };
            case "CBS_ScriptAsset":
                return new ScopeInfo { Category = "event_scripts", SubCategory = ScriptCategory(assetPath) };
            case "BCS_EventScriptDataAsset": return new ScopeInfo { Category = "event_scripts", SubCategory = "script_assets" };
            default: return null;
        }
    }

    private static string ScriptCategory(string assetPath)
    {
        const string marker = "/EventScript/";
        var idx = assetPath.IndexOf(marker, StringComparison.Ordinal);
        if (idx < 0) return "other";
        var rest = assetPath[(idx + marker.Length)..];
        var slash = rest.IndexOf('/');
        if (slash < 0) return "other";
        var seg = rest[..slash];
        return seg.ToLowerInvariant() switch
        {
            "battle" => "battle",
            "event" => "event",
            "search" => "search",
            "trick" => "trick",
            "comic" => "comic",
            "famanim" => "fam_anim",
            "title" => "title",
            "menu" => "menu",
            "old" => "old",
            _ => seg.ToLowerInvariant(),
        };
    }
}

internal sealed class CaptureSink : ILogEventSink
{
    private readonly List<LogEvent> _events = new();
    public void Emit(LogEvent logEvent)
    {
        lock (_events) _events.Add(logEvent);
    }
    public void Clear()
    {
        lock (_events) _events.Clear();
    }
    public List<LogEvent> Snapshot()
    {
        lock (_events) return _events.ToList();
    }
}
