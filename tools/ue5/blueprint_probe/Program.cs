using System.Security.Cryptography;
using System.Text.Json;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Exports.Engine;
using CUE4Parse.UE4.Objects.Engine;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Serilog;

namespace BlueprintProbe;

// Minimal cooked-BP class/superclass extractor for the shipped Drunken Goddess Reflux build.
// Reuses CUE4Parse 1.2.2.202612 + a .usmap generated from the shipping executable.
internal static class Program
{
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";
    private const string ProjectPrefix = "PUKEY_GODDESS_SHOT_TRICK/";

    private static int Main(string[] args)
    {
        string paksDir = DefaultPaks;
        string outPath = Path.Combine("analysis", "gameplay", "blueprint_probe.json");
        string exePath = null;
        string mappingsPath = null;
        string gameName = "GAME_UE5_8";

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
                default: Console.Error.WriteLine($"Unknown argument: {a}"); return 2;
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

        Log.Logger = new LoggerConfiguration().MinimumLevel.Error().CreateLogger();
        CUE4ParseLog.UseLogger(Log.Logger);

        string mappingInfoPath = mappingsPath;
        if (mappingInfoPath == null)
        {
            if (!File.Exists(exePath))
            {
                Console.Error.WriteLine($"Shipping executable not found: {exePath}");
                return 2;
            }
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_a07_mappings.usmap");
            var msw = System.Diagnostics.Stopwatch.StartNew();
            bool generated = UsmapGenerator.Generate(exePath, mappingInfoPath, EUsmapCompressionMethod.None);
            if (!generated || !File.Exists(mappingInfoPath))
            {
                Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                return 3;
            }
            Console.WriteLine($"[blueprint-probe] generated usmap in {msw.Elapsed.TotalSeconds:F1}s");
        }
        else if (!File.Exists(mappingInfoPath))
        {
            Console.Error.WriteLine($"Mapping file not found: {mappingInfoPath}");
            return 2;
        }

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingInfoPath);
        provider.ReadScriptData = true;
        provider.Initialize();
        provider.Mount();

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

        static string PackagePathFromRel(string rel)
        {
            var noExt = rel.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase) || rel.EndsWith(".umap", StringComparison.OrdinalIgnoreCase)
                ? rel[..rel.LastIndexOf('.')] : rel;
            var segs = noExt.Split('/');
            if (segs.Length >= 1 && segs[0] == "Bacchus") return "/Game/" + noExt;
            if (segs.Length >= 1 && segs[0] == "_Fab") return "/Game/" + noExt;
            if (segs.Length >= 1 && segs[0] == "Engine" && segs.Length >= 2 && segs[1] == "Content") return "/Engine/" + string.Join('/', segs.Skip(2));
            return "/" + noExt;
        }

        var entries = new List<Dictionary<string, object>>();
        int ok = 0, failed = 0, totalPackages = 0;
        foreach (var key in packageKeys)
        {
            totalPackages++;
            try
            {
                var rel = RelPath(key);
                var pkg = provider.LoadPackage(key);
                var exports = pkg.GetExports().ToList();
                ok++;

                var classExports = new List<UObject>();
                foreach (var e in exports)
                {
                    bool isTop = e.Outer == null || e.Outer.ExportIndex < 0;
                    if (!isTop) continue;
                    string cn = e.Class?.Name.Text ?? e.ExportType;
                    if (cn == "WidgetBlueprintGeneratedClass" || cn == "BlueprintGeneratedClass" ||
                        e is UWidgetBlueprintGeneratedClass || e is UBlueprintGeneratedClass)
                    {
                        classExports.Add(e);
                    }
                }
                if (classExports.Count == 0) continue;

                foreach (var ce in classExports)
                {
                    string className = ce.Name;
                    bool isWidget = (ce.Class?.Name.Text ?? ce.ExportType) == "WidgetBlueprintGeneratedClass" || ce is UWidgetBlueprintGeneratedClass;
                    string parent = null;
                    string parentEvidence = null;

                    // The CDO export's Class is the generated class itself; its Super is the cooked parent class.
                    foreach (var e in exports)
                    {
                        string ecls = e.Class?.Name.Text;
                        if (ecls != className) continue;
                        var sup = e.Class?.Super?.Name.Text;
                        if (!string.IsNullOrEmpty(sup))
                        {
                            parent = sup;
                            parentEvidence = "CDO.Class.Super";
                            if (e.Name.StartsWith("Default__", StringComparison.Ordinal)) break;
                        }
                    }

                    // Fallback: serialized SuperStruct tag on the generated class export, if present.
                    if (parent == null)
                    {
                        foreach (var p in ce.Properties)
                        {
                            if (p.Name.Text is "SuperStruct" or "SuperClass")
                            {
                                var s = p.Tag?.GenericValue?.ToString();
                                if (!string.IsNullOrEmpty(s))
                                {
                                    parent = s;
                                    parentEvidence = "class." + p.Name.Text;
                                    break;
                                }
                            }
                        }
                    }

                    int functionCount = 0;
                    long exprCount = 0;
                    foreach (var e in exports)
                    {
                        if (e is UFunction fn)
                        {
                            functionCount++;
                            exprCount += fn.ScriptBytecode?.Length ?? 0;
                        }
                    }

                    entries.Add(new Dictionary<string, object>
                    {
                        ["asset"] = rel,
                        ["package"] = PackagePathFromRel(rel),
                        ["generated_class"] = className,
                        ["kind"] = isWidget ? "widget_blueprint" : "blueprint",
                        ["parent"] = parent,
                        ["parent_evidence"] = parentEvidence,
                        ["export_count"] = exports.Count,
                        ["function_count"] = functionCount,
                        ["script_expressions"] = exprCount
                    });
                }
            }
            catch (Exception ex)
            {
                failed++;
                Console.Error.WriteLine($"[blueprint-probe] failed {key}: {ex.Message}");
            }
        }

        entries = entries.OrderBy(e => (string)e["asset"], StringComparer.Ordinal).ToList();
        var doc = new Dictionary<string, object>
        {
            ["schema"] = "dgps4.blueprint_probe/1",
            ["tool"] = "tools/ue5/blueprint_probe",
            ["cue4parse_version"] = "1.2.2.202612",
            ["paks_dir"] = paksDir,
            ["packages_scanned"] = totalPackages,
            ["packages_ok"] = ok,
            ["packages_failed"] = failed,
            ["blueprint_classes"] = entries.Count,
            ["widget_classes"] = entries.Count(e => (string)e["kind"] == "widget_blueprint"),
            ["non_widget_classes"] = entries.Count(e => (string)e["kind"] == "blueprint"),
            ["entries"] = entries
        };

        Directory.CreateDirectory(Path.GetDirectoryName(outPath) ?? ".");
        var json = JsonSerializer.Serialize(doc, new JsonSerializerOptions { WriteIndented = true });
        json = json.Replace("\r\n", "\n");
        File.WriteAllText(outPath, json + "\n", new System.Text.UTF8Encoding(false));
        Console.WriteLine($"[blueprint-probe] packages={totalPackages} ok={ok} failed={failed} blueprints={entries.Count} widgets={entries.Count(e => (string)e["kind"] == "widget_blueprint")} -> {outPath}");
        return 0;
    }
}
