using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Exports.Engine.Font;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.Core.Misc;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Serilog;

namespace FontProbe;

/// <summary>
/// b13 companion probe: decodes cooked font assets (UFont composite fonts,
/// UFontFace source filenames and font material assets) using CUE4Parse plus a
/// .usmap mapping generated from the shipping executable. Writes only a small
/// derived JSON summary (asset paths, import links, culture tags, char ranges).
/// </summary>
internal static class Program
{
    private const string Schema = "dgps4.font_probe/1";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";
    private const string ProjectPrefix = "PUKEY_GODDESS_SHOT_TRICK/";

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help")) { PrintUsage(); return 0; }

        string paksDir = DefaultPaks;
        string outPath = Path.Combine(Path.GetTempPath(), "dgps4_b13_font_dump.json");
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

        Log.Logger = new LoggerConfiguration().MinimumLevel.Error().WriteTo.Console().CreateLogger();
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
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_b13_font_probe.usmap");
            bool generated = UsmapGenerator.Generate(exePath, mappingInfoPath, EUsmapCompressionMethod.None);
            if (!generated || !File.Exists(mappingInfoPath)) { Console.Error.WriteLine("UsmapGenerator.Generate failed"); return 3; }
            mappingSource = "generated_from_shipping_executable";
        }

        var mappingBytes = File.ReadAllBytes(mappingInfoPath);
        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingInfoPath);
        provider.ReadScriptData = true;
        provider.Initialize();
        provider.Mount();

        var relToKey = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var key in provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal))
            relToKey.TryAdd(RelPath(key), key);

        // All font-related packages: game font directories plus the UINavigation plugin.
        var targets = relToKey.Keys
            .Where(r => r.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase)
                        && (r.StartsWith("Bacchus/Gameplay/Font/", StringComparison.OrdinalIgnoreCase)
                            || r.StartsWith("Bacchus/Art/UI/Font/", StringComparison.OrdinalIgnoreCase)
                            || r.StartsWith("Plugins/UINavigation/Content/Fonts/", StringComparison.OrdinalIgnoreCase)))
            .OrderBy(r => r, StringComparer.Ordinal)
            .ToList();

        var assetsOut = new List<Dictionary<string, object>>();
        int failed = 0;
        foreach (var rel in targets)
        {
            string key = relToKey[rel];
            var result = new Dictionary<string, object> { ["file"] = rel };
            try
            {
                var pkg = provider.LoadPackage(key);
                result["package"] = pkg.Name;
                result["export_count"] = pkg.ExportMapLength;
                result["import_count"] = pkg.ImportMapLength;
                var exportsOut = new List<Dictionary<string, object>>();
                foreach (var e in pkg.GetExports())
                {
                    var ed = new Dictionary<string, object>
                    {
                        ["name"] = e.Name,
                        ["class"] = e.Class?.Name.Text,
                    };
                    var props = new Dictionary<string, object>();
                    if (e.Properties != null)
                    {
                        foreach (var p in e.Properties)
                        {
                            props[p.Name.Text] = SummarizeValue(p.Tag, 0);
                        }
                    }
                    if (props.Count > 0) ed["properties"] = props;
                    // UFontFace source filename is serialized as an explicit export property, but
                    // cooked FontFace packages also keep it only in the raw FFontFaceData path; fall back
                    // to searching the export's serialized tags via GetOrDefault when available.
                    if (e.Class?.Name.Text == "FontFace" && !props.ContainsKey("SourceFilename"))
                    {
                        try
                        {
                            var cn = e.GetOrDefault<string>("SourceFilename", null);
                            if (!string.IsNullOrEmpty(cn)) props["SourceFilename"] = cn;
                        }
                        catch { /* ignore */ }
                        try
                        {
                            var fn = e.GetOrDefault<object>("FontFaceData", null);
                            if (fn != null) props["has_FontFaceData"] = true;
                        }
                        catch { /* ignore */ }
                    }
                    exportsOut.Add(ed);
                }
                result["exports"] = exportsOut;
                var primary = exportsOut.FirstOrDefault(x => x.ContainsKey("properties")
                    && ((Dictionary<string, object>)x["properties"]).ContainsKey("CompositeFont"))
                    ?? exportsOut.FirstOrDefault();
                result["cooked_class"] = primary?["class"];
                result["primary_export"] = primary?["name"];
            }
            catch (Exception ex)
            {
                result["error"] = ex.GetType().Name + ": " + ex.Message;
                failed++;
            }
            assetsOut.Add(result);
        }

        var manifest = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["tool"] = "tools/text/font_probe",
            ["cue4parse_version"] = Cue4ParseVersion,
            ["engine"] = new Dictionary<string, object>
            {
                ["egame"] = game.ToString(),
                ["note"] = "Cooked packages are unversioned; property decoding uses a .usmap mapping generated from the shipping executable."
            },
            ["mappings"] = new Dictionary<string, object>
            {
                ["source"] = mappingSource,
                ["usmap_bytes"] = mappingBytes.Length,
                ["usmap_sha256"] = Sha256Hex(mappingBytes),
                ["committed"] = false
            },
            ["targets"] = targets.Count,
            ["failed"] = failed,
            ["assets"] = assetsOut,
        };
        var json = JsonConvert.SerializeObject(manifest, Formatting.Indented);
        var outDir = Path.GetDirectoryName(outPath);
        if (!string.IsNullOrEmpty(outDir)) Directory.CreateDirectory(outDir);
        File.WriteAllText(outPath, json, new UTF8Encoding(false));
        Console.WriteLine($"[font-probe] targets={targets.Count} failed={failed} wrote {outPath} ({json.Length} chars, sha256={Sha256Hex(Encoding.UTF8.GetBytes(json))})");
        return failed == 0 ? 0 : 1;
    }

    private static object SummarizeValue(FPropertyTagType t, int depth)
    {
        if (t == null || depth > 24) return null;
        object g;
        try { g = t.GenericValue; } catch { return "<unreadable>"; }
        if (g == null) return null;
        switch (g)
        {
            case FFontData fd:
                return SummarizeFontData(fd);
            case FStructFallback fb:
                return SummarizeStruct(fb, depth + 1);
            case FScriptStruct fs:
                return fs.StructType switch
                {
                    FFontData fd2 => SummarizeFontData(fd2),
                    FStructFallback fb2 => SummarizeStruct(fb2, depth + 1),
                    _ => Trim(fs.StructType?.ToString()),
                };
            case UScriptArray arr:
                if (depth >= 16) return new Dictionary<string, object> { ["count"] = arr.Properties.Count };
                return new Dictionary<string, object>
                {
                    ["count"] = arr.Properties.Count,
                    ["items"] = arr.Properties.Take(64).Select(p => SummarizeValue(p, depth + 1)).ToList()
                };
            case FPackageIndex pi:
                return ResolveIndex(pi);
            case FName n:
                return n.Text;
            case FText ft:
                return "FText[" + ft.HistoryType + "]";
            case bool b: return b;
            case int i: return i;
            case long l: return l;
            case short sh: return sh;
            case byte by: return by;
            case uint ui: return ui;
            case ulong ul: return ul;
            case float f: return float.IsNaN(f) || float.IsInfinity(f) ? f.ToString(CultureInfo.InvariantCulture) : Math.Round(f, 4);
            case double d: return double.IsNaN(d) || double.IsInfinity(d) ? d.ToString(CultureInfo.InvariantCulture) : Math.Round(d, 4);
            case string s: return Trim(s);
            default: return Trim(g.ToString());
        }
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

    private static Dictionary<string, object> SummarizeFontData(FFontData fd)
    {
        var d = new Dictionary<string, object>();
        if (fd.LocalFontFaceAsset != null)
        {
            d["local_font_face_asset"] = ResolveIndex(fd.LocalFontFaceAsset);
        }
        if (!string.IsNullOrEmpty(fd.FontFilename))
        {
            d["font_filename"] = fd.FontFilename;
            d["hinting"] = fd.Hinting.ToString();
            d["loading_policy"] = fd.LoadingPolicy.ToString();
        }
        d["sub_face_index"] = fd.SubFaceIndex;
        return d;
    }

    private static Dictionary<string, object> ResolveIndex(FPackageIndex pi)
    {
        var d = new Dictionary<string, object> { ["index"] = pi.Index };
        if (pi.IsNull) return d;
        try
        {
            var ro = pi.ResolvedObject;
            if (ro != null)
            {
                d["name"] = ro.Name.Text;
                d["package"] = ro.Package?.Name;
                d["path"] = ro.GetPathName();
            }
        }
        catch { /* leave raw index only */ }
        return d;
    }

    private static string Trim(string s)
    {
        if (s == null) return "";
        s = s.Replace("\r", " ").Replace("\n", " ").Trim();
        return s.Length <= 400 ? s : s.Substring(0, 397) + "...";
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
        Console.WriteLine("Usage: FontProbe [--paks <dir>] [--out <json>] [--exe <shipping.exe>] [--mappings <file.usmap>] [--game <EGame>]");
    }
}
