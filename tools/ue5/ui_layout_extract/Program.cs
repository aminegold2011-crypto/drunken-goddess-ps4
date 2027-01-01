using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace UiLayoutExtract;

/// <summary>
/// e06 UI layout extractor. Decodes all shipped WidgetBlueprint (WB_/WBP_)
/// packages with CUE4Parse + a .usmap mapping generated from the shipping
/// executable and writes deterministic derived JSON (no original media, no
/// raw package bytes) under analysis/ui/layouts/.
/// </summary>
internal static class Program
{
    private const string Tool = "tools/ue5/ui_layout_extract";
    private const string IndexSchema = "dgps4.ui_layout_index/1";
    private const string ScreensSchema = "dgps4.ui_layout_screens/1";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";

    // Presentation order for aggregate screens.json and index summaries.
    private static readonly string[] ScreenOrder =
    {
        "title", "boot", "main_hud", "bar_drink", "result", "game_menu", "settings",
        "game_over", "ending", "choice", "comic", "tips", "search_mode", "common_ui",
        "fx_misc", "engine_common", "misc"
    };

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help"))
        {
            PrintUsage();
            return 0;
        }

        string paksDir = DefaultPaks;
        string outDir = Path.Combine("analysis", "ui", "layouts");
        string exePath = null;
        string mappingsPath = null;
        string gameName = DefaultGame;
        List<string> requestedAssets = null;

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
                case "--assets": requestedAssets = LoadAssetSpec(Next()); break;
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

        // --- mappings: cooked unversioned packages require a .usmap ---
        string mappingSource;
        string mappingPathForProvider;
        if (mappingsPath != null)
        {
            if (!File.Exists(mappingsPath))
            {
                Console.Error.WriteLine($"Mapping file not found: {mappingsPath}");
                return 2;
            }
            mappingSource = "provided";
            mappingPathForProvider = mappingsPath;
        }
        else
        {
            if (!File.Exists(exePath))
            {
                Console.Error.WriteLine($"Shipping executable not found for mapping generation: {exePath}");
                Console.Error.WriteLine("Pass --exe <exe> or --mappings <file.usmap> (packages are unversioned and need mappings).");
                return 2;
            }
            mappingPathForProvider = Path.Combine(Path.GetTempPath(), "dgps4_e06_ui_layout_extract.usmap");
            var msw = System.Diagnostics.Stopwatch.StartNew();
            bool generated = UsmapGenerator.Generate(exePath, mappingPathForProvider, EUsmapCompressionMethod.None);
            msw.Stop();
            if (!generated || !File.Exists(mappingPathForProvider))
            {
                Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                return 3;
            }
            mappingSource = "generated_from_shipping_executable";
            Console.WriteLine($"[ui] generated usmap from {Path.GetFileName(exePath)} in {msw.Elapsed.TotalSeconds:F1}s");
        }

        var mappingBytes = File.ReadAllBytes(mappingPathForProvider);
        var mappingSha = Sha256Hex(mappingBytes);

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingPathForProvider);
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

        // --- discover widget packages ---
        var candidates = new List<(string Key, string Rel)>();
        if (requestedAssets != null)
        {
            var relToKey = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            foreach (var key in provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal))
                relToKey.TryAdd(MapKey(key).Rel, key);
            foreach (var raw in requestedAssets)
            {
                string norm = raw.Replace('\\', '/').TrimStart('/');
                if (relToKey.TryGetValue(norm, out var key))
                    candidates.Add((key, MapKey(key).Rel));
                else
                    Console.Error.WriteLine($"[ui] NOT FOUND in mounted containers: {norm}");
            }
        }
        else
        {
            foreach (var key in provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal))
            {
                string fileName = key.Substring(key.LastIndexOf('/') + 1);
                if (!fileName.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase)) continue;
                if (!(fileName.StartsWith("WB_", StringComparison.Ordinal) || fileName.StartsWith("WBP_", StringComparison.Ordinal))) continue;
                var mapped = MapKey(key);
                candidates.Add((key, mapped.Rel));
            }
        }
        candidates = candidates.OrderBy(c => c.Rel, StringComparer.Ordinal).ToList();

        string MappingSuper(string name)
        {
            if (name != null && provider.MappingsForGame.Types.TryGetValue(name, out var st))
                return st.SuperType;
            return null;
        }

        var packageDocs = new List<Dictionary<string, object>>();
        var packageIndexEntries = new List<Dictionary<string, object>>();
        var failed = new List<Dictionary<string, object>>();
        var nonWidgetSkipped = new List<string>();

        foreach (var (key, rel) in candidates)
        {
            try
            {
                var pkg = provider.LoadPackage(key);
                var exports = pkg.GetExports().ToList();
                bool isWidget = exports.Any(e =>
                {
                    try { return e.Class?.Name.Text == "WidgetBlueprintGeneratedClass" && !e.Name.StartsWith("Default__", StringComparison.Ordinal); }
                    catch { return false; }
                });
                if (!isWidget)
                {
                    if (requestedAssets != null)
                        failed.Add(new Dictionary<string, object> { ["file"] = rel, ["error"] = "no WidgetBlueprintGeneratedClass export" });
                    else
                        nonWidgetSkipped.Add(rel);
                    continue;
                }

                var extractor = new WidgetPackageExtractor(MappingSuper);
                var doc = extractor.Extract(rel, exports);
                string packageName = null;
                try { packageName = pkg.Name; } catch { }
                if (string.IsNullOrEmpty(packageName) || !packageName.StartsWith("/", StringComparison.Ordinal))
                {
                    // Fallback: game packages live under /Game/, engine plugin packages under their key file name.
                    packageName = rel.StartsWith("Bacchus/", StringComparison.Ordinal)
                        ? "/Game/" + StripUasset(rel)
                        : "/" + Path.GetFileNameWithoutExtension(rel);
                }
                doc["file"] = rel;
                doc["package"] = packageName;

                var screens = ClassifyScreens(rel);
                doc["screens"] = new Dictionary<string, object>
                {
                    ["primary"] = screens[0],
                    ["groups"] = screens.Cast<object>().ToList(),
                };

                var wb = (Dictionary<string, object>)doc["widget_blueprint"];
                var counts = (Dictionary<string, object>)doc["counts"];
                string widgetRel = StripUasset(rel);
                string widgetOutput = "widgets/" + widgetRel + ".json";

                string rootWidgetName = doc["root_widget"] as string;
                string rootWidgetClass = null;
                if (string.IsNullOrEmpty(rootWidgetClass) && doc["widgets"] is List<object> wl && wl.Count > 0 && wl[0] is Dictionary<string, object> first)
                    rootWidgetClass = first["class"] as string;

                var indexEntry = new Dictionary<string, object>
                {
                    ["file"] = rel,
                    ["package"] = packageName,
                    ["asset_name"] = StripUasset(rel).Substring(StripUasset(rel).LastIndexOf('/') + 1),
                    ["widget_output"] = widgetOutput,
                    ["class"] = wb["class_export"],
                    ["parent_class"] = wb["parent_class"],
                    ["class_hierarchy"] = wb["class_hierarchy"],
                    ["root_widget"] = rootWidgetName,
                    ["root_widget_class"] = rootWidgetClass,
                    ["screen_primary"] = screens[0],
                    ["screen_groups"] = screens.Cast<object>().ToList(),
                    ["counts"] = counts,
                };
                packageIndexEntries.Add(indexEntry);
                packageDocs.Add(doc);

                Console.WriteLine($"[ui] {rel}: widgets={counts["widgets"]} reachable={counts["widgets_reachable"]} texts={counts["texts"]} anims={counts["animations"]} refs={counts["asset_refs"]} issues={counts["issues"]}");
            }
            catch (Exception ex)
            {
                failed.Add(new Dictionary<string, object>
                {
                    ["file"] = rel,
                    ["error"] = ex.GetType().Name + ": " + ex.Message,
                });
                Console.Error.WriteLine($"[ui] ERROR {rel}: {ex.GetType().Name}: {ex.Message}");
            }
        }

        // --- per-screen aggregate ---
        var screenEntries = new List<Dictionary<string, object>>();
        var screenIndexSummaries = new List<Dictionary<string, object>>();
        int totalPackages = packageDocs.Count;
        int totalWidgets = 0, totalReachable = 0, totalSlots = 0, totalSlotExports = 0;
        int totalTexts = 0, totalAnimations = 0, totalAssetRefs = 0, totalUnresolved = 0, totalIssues = 0, totalExports = 0;

        foreach (var doc in packageDocs)
        {
            var counts = (Dictionary<string, object>)doc["counts"];
            totalWidgets += (int)counts["widgets"];
            totalReachable += (int)counts["widgets_reachable"];
            totalSlots += (int)counts["widget_slots"];
            totalSlotExports += (int)counts["slot_exports"];
            totalTexts += (int)counts["texts"];
            totalAnimations += (int)counts["animations"];
            totalAssetRefs += (int)counts["asset_refs"];
            totalUnresolved += (int)counts["unresolved_refs"];
            totalIssues += (int)counts["issues"];
            totalExports += (int)counts["exports"];
        }

        foreach (var screen in ScreenOrder)
        {
            var primary = new List<object>();
            var secondary = new List<object>();
            int sw = 0, ssh = 0, sText = 0, sAnim = 0, sRefs = 0;
            foreach (var entry in packageIndexEntries)
            {
                var groups = (List<object>)entry["screen_groups"];
                if (!groups.Contains(screen)) continue;
                bool isPrimary = (string)entry["screen_primary"] == screen;
                var counts = (Dictionary<string, object>)entry["counts"];
                sw += (int)counts["widgets"];
                ssh += (int)counts["widget_slots"];
                sText += (int)counts["texts"];
                sAnim += (int)counts["animations"];
                sRefs += (int)counts["asset_refs"];
                var refEntry = new Dictionary<string, object>
                {
                    ["file"] = entry["file"],
                    ["package"] = entry["package"],
                    ["asset_name"] = entry["asset_name"],
                    ["class"] = entry["class"],
                    ["parent_class"] = entry["parent_class"],
                    ["widget_output"] = entry["widget_output"],
                    ["counts"] = counts,
                };
                if (isPrimary) primary.Add(refEntry);
                else secondary.Add(refEntry);
            }
            if (primary.Count == 0 && secondary.Count == 0) continue;
            var totals = new Dictionary<string, object>
            {
                ["widgets"] = sw,
                ["widget_slots"] = ssh,
                ["texts"] = sText,
                ["animations"] = sAnim,
                ["asset_refs"] = sRefs,
            };
            screenEntries.Add(new Dictionary<string, object>
            {
                ["id"] = screen,
                ["package_count"] = primary.Count + secondary.Count,
                ["primary_package_count"] = primary.Count,
                ["secondary_package_count"] = secondary.Count,
                ["totals"] = totals,
                ["primary_packages"] = primary,
                ["secondary_packages"] = secondary,
            });
            screenIndexSummaries.Add(new Dictionary<string, object>
            {
                ["id"] = screen,
                ["package_count"] = primary.Count + secondary.Count,
                ["primary_package_count"] = primary.Count,
                ["secondary_package_count"] = secondary.Count,
                ["totals"] = totals,
            });
        }

        // --- write outputs (deterministic, UTF-8 no BOM, LF) ---
        Directory.CreateDirectory(outDir);
        var widgetsDir = Path.Combine(outDir, "widgets");
        if (Directory.Exists(widgetsDir)) Directory.Delete(widgetsDir, true);
        Directory.CreateDirectory(widgetsDir);

        foreach (var doc in packageDocs)
        {
            string rel = (string)doc["file"];
            string widgetPath = Path.Combine(widgetsDir, StripUasset(rel).Replace('/', Path.DirectorySeparatorChar) + ".json");
            string dir = Path.GetDirectoryName(widgetPath);
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
            WriteJson(widgetPath, doc);
        }

        var screensDoc = new Dictionary<string, object>
        {
            ["schema"] = ScreensSchema,
            ["tool"] = Tool,
            ["cue4parse_version"] = Cue4ParseVersion,
            ["engine"] = new Dictionary<string, object>
            {
                ["egame"] = game.ToString(),
                ["note"] = "Cooked UE5 packages are unversioned (PKG_UnversionedProperties); decoding requires a .usmap mapping. " +
                          "screen groups are derived from package paths and secondary group membership is inferred from name/path, not serialized UI state.",
            },
            ["screen_order"] = ScreenOrder.Cast<object>().ToList(),
            ["counts"] = new Dictionary<string, object>
            {
                ["packages"] = totalPackages,
                ["screens_with_packages"] = screenEntries.Count,
            },
            ["screens"] = screenEntries,
        };

        var indexDoc = new Dictionary<string, object>
        {
            ["schema"] = IndexSchema,
            ["tool"] = Tool,
            ["cue4parse_version"] = Cue4ParseVersion,
            ["engine"] = new Dictionary<string, object>
            {
                ["egame"] = game.ToString(),
                ["note"] = "Cooked UE5 packages are unversioned (PKG_UnversionedProperties); decoding requires a .usmap mapping.",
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
            ["extraction"] = new Dictionary<string, object>
            {
                ["discovery"] = requestedAssets != null
                    ? "explicit --assets list"
                    : "all mounted *.uasset whose filename starts with WB_ or WBP_ and exports a non-Default__ WidgetBlueprintGeneratedClass",
                ["candidates"] = candidates.Count,
                ["loaded"] = totalPackages,
                ["failed"] = failed.Count,
                ["skipped_non_widget"] = nonWidgetSkipped.Count,
                ["number_format"] = "floats rounded to 4 decimals (AwayFromZero); -0 normalized to 0",
                ["default_omitted_fields"] = "Cooked packages omit properties equal to native defaults. Layout/slot defaults are filled from UMG/CDO defaults and documented per package in README; CDO defaults only contain serialized (non-default) properties.",
            },
            ["counts"] = new Dictionary<string, object>
            {
                ["packages"] = totalPackages,
                ["packages_failed"] = failed.Count,
                ["exports"] = totalExports,
                ["widgets"] = totalWidgets,
                ["widgets_reachable"] = totalReachable,
                ["widget_slots"] = totalSlots,
                ["slot_exports"] = totalSlotExports,
                ["texts"] = totalTexts,
                ["animations"] = totalAnimations,
                ["asset_refs"] = totalAssetRefs,
                ["unresolved_refs"] = totalUnresolved,
                ["issues"] = totalIssues,
            },
            ["screen_order"] = ScreenOrder.Cast<object>().ToList(),
            ["screens"] = screenIndexSummaries,
            ["packages"] = packageIndexEntries,
            ["failed"] = failed,
            ["skipped_non_widget"] = nonWidgetSkipped.Cast<object>().ToList(),
        };

        WriteJson(Path.Combine(outDir, "screens.json"), screensDoc);
        WriteJson(Path.Combine(outDir, "index.json"), indexDoc);

        totalSw.Stop();
        var indexText = NormalizeJson(JsonConvert.SerializeObject(indexDoc, Formatting.Indented));
        var screensText = NormalizeJson(JsonConvert.SerializeObject(screensDoc, Formatting.Indented));
        Console.WriteLine($"[ui] packages={totalPackages} failed={failed.Count} skipped_non_widget={nonWidgetSkipped.Count} widgets={totalWidgets} slots={totalSlots} texts={totalTexts} animations={totalAnimations} refs={totalAssetRefs} unresolved={totalUnresolved} issues={totalIssues}");
        Console.WriteLine($"[ui] index.json sha256={Sha256Hex(Encoding.UTF8.GetBytes(indexText))} chars={indexText.Length}");
        Console.WriteLine($"[ui] screens.json sha256={Sha256Hex(Encoding.UTF8.GetBytes(screensText))} chars={screensText.Length}");
        Console.WriteLine($"[ui] elapsed={totalSw.Elapsed.TotalSeconds:F1}s out={outDir}");
        return failed.Count == 0 ? 0 : 1;
    }

    private static List<string> ClassifyScreens(string relPath)
    {
        string p = relPath.Replace('\\', '/');
        string name = StripUasset(p);
        name = name.Substring(name.LastIndexOf('/') + 1);

        if (!p.StartsWith("Bacchus/", StringComparison.OrdinalIgnoreCase)) return new List<string> { "engine_common" };
        if (p.StartsWith("Bacchus/Art/Prop/Skill/BurnFX/", StringComparison.Ordinal)) return new List<string> { "fx_misc" };
        if (p.StartsWith("Bacchus/Gameplay/Prop/Glass/", StringComparison.Ordinal)) return new List<string> { "fx_misc", "main_hud" };
        if (p.StartsWith("Bacchus/Gameplay/MainGame/State/ED/", StringComparison.Ordinal)) return new List<string> { "ending", "result" };
        if (p.StartsWith("Bacchus/Art/UI/Title/", StringComparison.Ordinal)) return new List<string> { "title" };
        if (p.StartsWith("Bacchus/Art/UI/Logo/", StringComparison.Ordinal)) return new List<string> { "title" };
        if (p.StartsWith("Bacchus/Art/UI/Boot/", StringComparison.Ordinal)) return new List<string> { "boot" };
        if (p.StartsWith("Bacchus/Art/UI/Choice/", StringComparison.Ordinal)) return new List<string> { "choice", "bar_drink" };
        if (p.StartsWith("Bacchus/Art/UI/Comic/", StringComparison.Ordinal)) return new List<string> { "comic" };
        if (p.StartsWith("Bacchus/Art/UI/GameMenu/", StringComparison.Ordinal)) return new List<string> { "game_menu" };
        if (p.StartsWith("Bacchus/Art/UI/Setting/", StringComparison.Ordinal)) return new List<string> { "settings", "game_menu" };
        if (p.StartsWith("Bacchus/Art/UI/GameOver/", StringComparison.Ordinal)) return new List<string> { "game_over", "result" };
        if (p.StartsWith("Bacchus/Art/UI/Ending/", StringComparison.Ordinal)) return new List<string> { "ending", "result" };
        if (p.StartsWith("Bacchus/Art/UI/Tips/", StringComparison.Ordinal)) return new List<string> { "tips" };
        if (p.StartsWith("Bacchus/Art/UI/SeachMode/", StringComparison.Ordinal))
        {
            if (name.StartsWith("WB_SoulResult", StringComparison.Ordinal) || name == "WB_SoulTrickResult")
                return new List<string> { "result", "search_mode" };
            if (name == "WB_ItemGet" || name == "WB_RewardAcceptDialogue")
                return new List<string> { "search_mode", "result" };
            return new List<string> { "search_mode" };
        }
        if (p.StartsWith("Bacchus/Art/UI/MainGame/", StringComparison.Ordinal))
        {
            if (p.Contains("/MainGame/Board/", StringComparison.Ordinal)) return new List<string> { "bar_drink", "main_hud" };
            if (p.Contains("/MainGame/DrinkResult/", StringComparison.Ordinal)) return new List<string> { "result", "bar_drink" };
            if (p.Contains("/MainGame/CoinFlip/", StringComparison.Ordinal))
            {
                if (name == "WB_CoinFlipResult") return new List<string> { "result", "main_hud" };
                return new List<string> { "main_hud" };
            }
            return new List<string> { "main_hud" };
        }
        if (p.StartsWith("Bacchus/Art/UI/Common/", StringComparison.Ordinal))
        {
            if (name == "WB_CommonDialogue_ForSearch") return new List<string> { "common_ui", "search_mode" };
            return new List<string> { "common_ui" };
        }
        if (p.StartsWith("Bacchus/Art/UI/OperateGuide/", StringComparison.Ordinal) ||
            p.StartsWith("Bacchus/Art/UI/PlayerAnimation/", StringComparison.Ordinal) ||
            p.StartsWith("Bacchus/Art/UI/UINav/", StringComparison.Ordinal))
            return new List<string> { "common_ui" };
        return new List<string> { "misc" };
    }

    private static (string Rel, string KeyPath) MapKey(string key)
    {
        if (key.StartsWith(ContentPrefix, StringComparison.Ordinal))
            return (key.Substring(ContentPrefix.Length), key);
        // Engine plugin content keeps its full pak path (e.g. Engine/Plugins/Runtime/CommonUI/Content/WBP_VirtualPointer.uasset)
        // so widget output paths cannot collide with game content paths.
        return (key, key);
    }

    private static string StripUasset(string rel)
    {
        return rel.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase) ? rel[..^".uasset".Length] : rel;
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

    private static string NormalizeJson(string json)
    {
        return json.Replace("\r\n", "\n").Replace("\r", "\n") + "\n";
    }

    private static void WriteJson(string path, object value)
    {
        string json = NormalizeJson(JsonConvert.SerializeObject(value, Formatting.Indented));
        File.WriteAllText(path, json, new UTF8Encoding(false));
    }

    private static string Sha256Hex(byte[] data)
    {
        using var sha = SHA256.Create();
        return Convert.ToHexString(sha.ComputeHash(data)).ToLowerInvariant();
    }

    private static void PrintUsage()
    {
        Console.WriteLine("Usage: UiLayoutExtract [--paks <dir>] [--out-dir <dir>] [--exe <shipping.exe>] [--mappings <file.usmap>] [--game <EGame>] [--assets <a.uasset;b.uasset|@list.txt>]");
        Console.WriteLine($"  --paks     default {DefaultPaks}");
        Console.WriteLine("  --out-dir  output directory (default analysis/ui/layouts relative to cwd)");
        Console.WriteLine("  --exe      default <paks>\\..\\..\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe");
        Console.WriteLine("  --mappings optional pre-generated .usmap; otherwise generated from --exe into %TEMP%");
        Console.WriteLine($"  --game     default {DefaultGame}");
        Console.WriteLine("  --assets   optional explicit list (content-relative or full mount key); default = all mounted WB_*/WBP_* widget packages");
        Console.WriteLine("Outputs: index.json, screens.json, widgets/<Content-relative-path>.json");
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
