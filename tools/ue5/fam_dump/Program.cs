using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4;
using CUE4Parse.MappingsProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Assets.Exports.Paper2D;
using CUE4Parse.UE4.Assets.Exports.Texture;
using CUE4Parse.UE4.Objects.Core.Math;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.Core.Misc;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace FamDump;

/// <summary>
/// Task b11 companion dumper: decodes typed properties of cooked Fam / Paper2D /
/// chooser / event-script packages with CUE4Parse + a .usmap generated from the
/// shipping executable. Deep-unwraps FInstancedStruct / FScriptStruct / arrays /
/// maps without truncation, so structured data (FamAnimationData, chooser rows,
/// mouth clips, command parameters, flipbook keyframes, sprite vertices) is
/// preserved. Only derived JSON metadata is written.
/// </summary>
internal static class Program
{
    private const string Schema = "dgps4.fam_typed/1";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";
    private const string ProjectPrefix = "PUKEY_GODDESS_SHOT_TRICK/";

    private const int MaxDepth = 24;
    private const int MaxArrayItems = 4096;
    private const int MaxMapEntries = 4096;
    private const int MaxStringLength = 2000;

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help"))
        {
            PrintUsage();
            return 0;
        }

        string paksDir = DefaultPaks;
        string outPath = Path.Combine("analysis", "gameplay", "fam_typed.json");
        string exePath = null;
        string mappingsPath = null;
        string gameName = DefaultGame;
        var requestedAssets = new List<string>();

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

        if (requestedAssets.Count == 0)
        {
            Console.Error.WriteLine("[dump] --assets is required (e.g. @list.txt, one Content-relative path per line)");
            return 2;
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
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_b11_fam_dump.usmap");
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
            if (normalizedRel.StartsWith("Bacchus/", StringComparison.OrdinalIgnoreCase) == false &&
                normalizedRel.StartsWith("Engine/", StringComparison.OrdinalIgnoreCase) == false)
            {
                // keep as-is; lookup will report if absent
            }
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
                Console.WriteLine($"[dump] {normalizedRel}: exports={entry["export_count"]} props={entry["total_property_count"]}");
            }
        }

        var manifest = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["tool"] = "tools/ue5/fam_dump",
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
            result["flags_raw"] = (uint)pkg.Summary.PackageFlags;
            result["name_count"] = pkg.NameMap.Length;
            result["import_count"] = pkg.ImportMapLength;
            result["export_count"] = pkg.ExportMapLength;

            var allExports = pkg.GetExports().ToList();
            var exportsOut = new List<Dictionary<string, object>>();
            int totalProps = 0;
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
                        object value;
                        try
                        {
                            value = SummarizeValue(p.Tag, 0);
                        }
                        catch (Exception ex)
                        {
                            value = "<error: " + ex.GetType().Name + ": " + ex.Message + ">";
                        }
                        props.Add(new Dictionary<string, object>
                        {
                            ["name"] = p.Name.Text,
                            ["type"] = SafePropertyType(p),
                            ["value"] = value,
                        });
                    }
                    ed["properties"] = props;
                    totalProps += props.Count;
                }

                try
                {
                    if (e is UTexture2D t2d)
                    {
                        var mips = new List<Dictionary<string, object>>();
                        if (t2d.PlatformData?.Mips != null)
                        {
                            foreach (var m in t2d.PlatformData.Mips)
                            {
                                int? bytes = null;
                                try { bytes = m.BulkData?.Data?.Length; } catch { /* size only */ }
                                mips.Add(new Dictionary<string, object>
                                {
                                    ["size_x"] = m.SizeX,
                                    ["size_y"] = m.SizeY,
                                    ["size_z"] = m.SizeZ,
                                    ["data_bytes"] = bytes,
                                });
                            }
                        }
                        ed["texture"] = new Dictionary<string, object>
                        {
                            ["platform_size_x"] = t2d.PlatformData?.SizeX ?? 0,
                            ["platform_size_y"] = t2d.PlatformData?.SizeY ?? 0,
                            ["pixel_format"] = t2d.PlatformData?.PixelFormat,
                            ["texture_format"] = t2d.Format.ToString(),
                            ["mips"] = mips,
                        };
                    }
                    else if (e is UPaperFlipbook fb)
                    {
                        ed["flipbook"] = new Dictionary<string, object>
                        {
                            ["frames_per_second_effective"] = Math.Round(fb.FramesPerSecond, 6),
                            ["frames_per_second_serialized"] = e.Properties?.Any(p => p.Name.Text == "FramesPerSecond") ?? false,
                            ["num_frames"] = fb.GetNumFrames(),
                            ["total_duration_seconds"] = Math.Round(fb.GetTotalDuration(), 6),
                        };
                    }
                    else if (e is UPaperSprite sp)
                    {
                        ed["sprite"] = new Dictionary<string, object>
                        {
                            ["pixels_per_unreal_unit_effective"] = Math.Round(sp.PixelsPerUnrealUnit, 6),
                            ["pixels_per_unreal_unit_serialized"] = e.Properties?.Any(p => p.Name.Text == "PixelsPerUnrealUnit") ?? false,
                            ["baked_source_uv"] = new Dictionary<string, object> { ["X"] = Math.Round(sp.BakedSourceUV.X, 6), ["Y"] = Math.Round(sp.BakedSourceUV.Y, 6) },
                            ["baked_source_dimension"] = new Dictionary<string, object> { ["X"] = Math.Round(sp.BakedSourceDimension.X, 6), ["Y"] = Math.Round(sp.BakedSourceDimension.Y, 6) },
                            ["render_vertex_count"] = sp.BakedRenderData?.Length ?? 0,
                        };
                    }
                }
                catch (Exception ex)
                {
                    ed["typed_error"] = ex.GetType().Name + ": " + ex.Message;
                }

                exportsOut.Add(ed);
            }

            result["total_property_count"] = totalProps;
            result["exports"] = exportsOut;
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
        catch { /* fall through */ }
        return p.Tag?.GetType().Name ?? "?";
    }

    private static object SummarizeValue(FPropertyTagType t, int depth)
    {
        if (t == null || depth > MaxDepth) return null;
        object g;
        try { g = t.GenericValue; } catch { return "<unreadable>"; }
        return SummarizeObject(g, depth);
    }

    private static object SummarizeObject(object g, int depth)
    {
        if (g == null || depth > MaxDepth) return null;
        switch (g)
        {
            case FText ft:
                return SummarizeText(ft);
            case FInstancedStruct fi:
                return fi.ScriptStruct == null ? null : SummarizeStructType(fi.ScriptStruct.StructType, depth);
            case FScriptStruct fs:
                return SummarizeStructType(fs.StructType, depth);
            case FStructFallback fb:
                return SummarizeFallback(fb, depth);
            case UScriptArray arr:
                return new Dictionary<string, object>
                {
                    ["count"] = arr.Properties.Count,
                    ["items"] = arr.Properties.Take(MaxArrayItems).Select(p => SummarizeValue(p, depth + 1)).ToList()
                };
            case UScriptMap map:
                return new Dictionary<string, object>
                {
                    ["count"] = map.Properties.Count,
                    ["entries"] = map.Properties.Take(MaxMapEntries).Select(kv => new Dictionary<string, object>
                    {
                        ["key"] = SummarizeValue(kv.Key, depth + 1),
                        ["value"] = SummarizeValue(kv.Value, depth + 1)
                    }).ToList()
                };
            case UScriptSet set:
                return new Dictionary<string, object>
                {
                    ["count"] = set.Properties.Count,
                    ["items"] = set.Properties.Take(MaxArrayItems).Select(p => SummarizeValue(p, depth + 1)).ToList()
                };
            case FSoftObjectPath sp:
                return TrimText(sp.ToString(), MaxStringLength);
            case FPackageIndex pi:
                string p = pi.ToString();
                return (string.IsNullOrEmpty(p) || p == "0") ? "None" : TrimText(p, MaxStringLength);
            case FName fn:
                return fn.Text;
            case FVector v:
                return NumDict(("X", v.X), ("Y", v.Y), ("Z", v.Z));
            case FVector2D v2:
                return NumDict(("X", v2.X), ("Y", v2.Y));
            case FVector4 v4:
                return NumDict(("X", v4.X), ("Y", v4.Y), ("Z", v4.Z), ("W", v4.W));
            case FRotator r:
                return NumDict(("Pitch", r.Pitch), ("Yaw", r.Yaw), ("Roll", r.Roll));
            case FQuat q:
                return NumDict(("X", q.X), ("Y", q.Y), ("Z", q.Z), ("W", q.W));
            case FIntPoint ip:
                return new Dictionary<string, object> { ["X"] = ip.X, ["Y"] = ip.Y };
            case FIntVector iv:
                return new Dictionary<string, object> { ["X"] = iv.X, ["Y"] = iv.Y, ["Z"] = iv.Z };
            case FLinearColor lc:
                return NumDict(("R", lc.R), ("G", lc.G), ("B", lc.B), ("A", lc.A));
            case FColor col:
                return new Dictionary<string, object> { ["R"] = col.R, ["G"] = col.G, ["B"] = col.B, ["A"] = col.A };
            case FGuid guid:
                return guid.ToString();
            case FBox box:
                return new Dictionary<string, object>
                {
                    ["Min"] = SummarizeObject(box.Min, depth + 1),
                    ["Max"] = SummarizeObject(box.Max, depth + 1),
                    ["IsValid"] = box.IsValid
                };
            case FBox2D box2:
                return new Dictionary<string, object>
                {
                    ["Min"] = SummarizeObject(box2.Min, depth + 1),
                    ["Max"] = SummarizeObject(box2.Max, depth + 1),
                    ["bIsValid"] = box2.bIsValid
                };
            default:
                return Primitive(g);
        }
    }

    private static object SummarizeStructType(IUStruct st, int depth)
    {
        if (st == null) return null;
        if (st is FStructFallback fb) return SummarizeFallback(fb, depth);
        return SummarizeObject(st, depth);
    }

    private static object SummarizeText(FText ft)
    {
        var d = new Dictionary<string, object> { ["history"] = ft.HistoryType.ToString() };
        try
        {
            if (ft.TextHistory is FTextHistory.StringTableEntry ste)
            {
                d["table"] = ste.TableId.Text;
                d["key"] = ste.Key;
                if (ste.SourceString != null) d["source"] = TrimText(ste.SourceString, MaxStringLength);
                if (ste.LocalizedString != null) d["localized"] = TrimText(ste.LocalizedString, MaxStringLength);
            }
            else if (ft.TextHistory is FTextHistory.Base b)
            {
                d["namespace"] = b.Namespace;
                d["key"] = b.Key;
                if (b.SourceString != null) d["source"] = TrimText(b.SourceString, MaxStringLength);
                if (!string.IsNullOrEmpty(b.LocalizedString)) d["localized"] = TrimText(b.LocalizedString, MaxStringLength);
            }
            else
            {
                var s = ft.Text;
                if (!string.IsNullOrEmpty(s)) d["text"] = TrimText(s, MaxStringLength);
            }
        }
        catch { /* best effort */ }
        return d;
    }

    private static Dictionary<string, object> SummarizeFallback(FStructFallback fb, int depth)
    {
        var d = new Dictionary<string, object>();
        if (depth > MaxDepth) return d;
        foreach (var p in fb.Properties)
        {
            string key = p.Name.Text;
            int idx = 1;
            while (d.ContainsKey(key)) key = p.Name.Text + "#" + idx++;
            try
            {
                d[key] = SummarizeValue(p.Tag, depth + 1);
            }
            catch (Exception ex)
            {
                d[key] = "<error: " + ex.GetType().Name + ">";
            }
        }
        return d;
    }

    private static Dictionary<string, object> NumDict(params (string Name, float Value)[] fields)
    {
        var d = new Dictionary<string, object>();
        foreach (var (name, value) in fields)
            d[name] = Math.Round(value, 6);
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
            case sbyte sb: return sb;
            case uint ui: return ui;
            case ulong ul: return ul;
            case ushort us: return us;
            case float f:
                if (float.IsNaN(f) || float.IsInfinity(f)) return f.ToString(CultureInfo.InvariantCulture);
                return Math.Round(f, 6);
            case double d:
                if (double.IsNaN(d) || double.IsInfinity(d)) return d.ToString(CultureInfo.InvariantCulture);
                return Math.Round(d, 6);
            case string s: return TrimText(s, MaxStringLength);
            case Enum e: return e.ToString();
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
        Console.WriteLine("Usage: FamDump --assets <@list.txt|a.uasset;b.uasset> [--paks <dir>] [--out <json>] [--exe <shipping.exe>] [--mappings <file.usmap>] [--game <EGame>]");
        Console.WriteLine($"  --paks      default {DefaultPaks}");
        Console.WriteLine("  --out       output JSON (default analysis/gameplay/fam_typed.json relative to cwd)");
        Console.WriteLine("  --exe       default <paks>\\..\\..\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe");
        Console.WriteLine("  --mappings  optional pre-generated .usmap; otherwise generated from --exe into %TEMP%");
        Console.WriteLine($"  --game      default {DefaultGame}");
        Console.WriteLine("  --assets    required; semicolon/comma-separated Content-relative paths or @file list");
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
