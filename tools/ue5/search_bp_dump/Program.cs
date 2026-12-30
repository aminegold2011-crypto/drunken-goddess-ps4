using System.Globalization;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.Core.Math;
using CUE4Parse.UE4.Objects.Core.Misc;
using CUE4Parse.UE4.Objects.GameplayTags;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json.Linq;
using Serilog;
using Serilog.Core;
using Serilog.Events;

namespace SearchBpDump;

/// <summary>
/// r02 companion dumper: decodes the typed properties of the 126 cooked
/// CBS_ScriptAsset EventScript packages with CUE4Parse + a .usmap mapping
/// generated from the shipping executable. Outputs derived metadata only
/// (class/struct/enum schemas and typed property values; no raw package bytes).
/// </summary>
internal static class Program
{
    private const string Schema = "dgps4.event_script_schema_dump/2";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string ContentPrefix = "PUKEY_GODDESS_SHOT_TRICK/Content/";
    private const string ProjectPrefix = "PUKEY_GODDESS_SHOT_TRICK/";

    private static readonly JsonSerializerOptions JsonOpts = new()
    {
        WriteIndented = true,
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };

    private static readonly HashSet<string> BuiltinStructs = new(StringComparer.Ordinal)
    {
        "Vector", "Vector2D", "Vector3f", "Vector3d", "Vector4", "Rotator",
        "Color", "LinearColor", "Guid", "GUID", "SoftObjectPath",
        "InstancedStruct", "DateTime", "Timespan", "IntPoint", "IntVector",
    };

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help"))
        {
            PrintUsage();
            return 0;
        }

        string paksDir = DefaultPaks;
        string inventoryPath = Path.Combine("analysis", "gameplay", "event_scripts.json");
        string outPath = Path.Combine("analysis", "gameplay", "event_script_dump.json");
        string schemaOutPath = Path.Combine(Path.GetTempPath(), "event_command_schema.json");
        string exePath = null;
        string mappingsPath = null;
        string gameName = DefaultGame;
        string onlyAsset = null;
        string bpOutPath = null;
        var filters = new List<string>();
        bool bpOnly = false;
        bool listOnly = false;

        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i];
            string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException($"Missing value for {a}");
            switch (a)
            {
                case "--paks": paksDir = Path.GetFullPath(Next()); break;
                case "--inventory": inventoryPath = Path.GetFullPath(Next()); break;
                case "--out": outPath = Path.GetFullPath(Next()); break;
                case "--schema-out": schemaOutPath = Path.GetFullPath(Next()); break;
                case "--exe": exePath = Path.GetFullPath(Next()); break;
                case "--mappings": mappingsPath = Path.GetFullPath(Next()); break;
                case "--game": gameName = Next(); break;
                case "--asset": onlyAsset = Next(); break;
                case "--filter": filters.Add(Next()); break;
                case "--bp-out": bpOutPath = Path.GetFullPath(Next()); break;
                case "--bp-only": bpOnly = true; break;
                case "--list-only": listOnly = true; break;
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
            mappingInfoPath = Path.Combine(Path.GetTempPath(), "dgps4_r02_event_schema_dump.usmap");
            if (!File.Exists(mappingInfoPath))
            {
                var msw = System.Diagnostics.Stopwatch.StartNew();
                bool generated = UsmapGenerator.Generate(exePath, mappingInfoPath, EUsmapCompressionMethod.None);
                msw.Stop();
                if (!generated || !File.Exists(mappingInfoPath))
                {
                    Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                    return 3;
                }
                Console.WriteLine($"[dump] generated usmap from {Path.GetFileName(exePath)} in {msw.Elapsed.TotalSeconds:F1}s");
            }
            mappingSource = "generated_from_shipping_executable";
        }

        var mappingBytes = File.ReadAllBytes(mappingInfoPath);
        var mappingSha = Sha256Hex(mappingBytes);

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingInfoPath);
        provider.ReadScriptData = true;
        provider.Initialize();
        provider.Mount();

        var mappings = provider.MappingsForGame;
        if (mappings == null || mappings.Types.Count == 0)
        {
            Console.Error.WriteLine("Mappings failed to load from usmap; aborting.");
            return 3;
        }

        if (listOnly)
        {
            var matched = provider.Files.Keys
                .Where(k => k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase))
                .Where(k => filters.Count == 0 || filters.Any(f => k.Contains(f, StringComparison.OrdinalIgnoreCase)))
                .OrderBy(k => k, StringComparer.Ordinal)
                .ToList();
            foreach (var k in matched) Console.WriteLine(k);
            Console.Error.WriteLine($"[list] {matched.Count} keys matched {filters.Count} filter(s)");
            return 0;
        }
        if (bpOnly)
        {
            if (bpOutPath == null)
            {
                Console.Error.WriteLine("--bp-only requires --bp-out <json>");
                return 2;
            }
            DumpBpCommandBytecode(provider, bpOutPath, game, mappingSource, mappingSha, filters);
            return 0;
        }

        // Read the 126 event script asset paths from b04's inventory.
        using var invDoc = JsonDocument.Parse(File.ReadAllText(inventoryPath));
        var assetPaths = new List<string>();
        foreach (var a in invDoc.RootElement.GetProperty("assets").EnumerateArray())
        {
            if (!a.TryGetProperty("kind", out var kind) || kind.GetString() != "event_script") continue;
            var ap = a.GetProperty("asset_path").GetString();
            if (onlyAsset != null && !ap.Contains(onlyAsset, StringComparison.Ordinal)) continue;
            assetPaths.Add(ap);
        }
        assetPaths.Sort(StringComparer.Ordinal);

        var relToKey = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var key in provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal))
        {
            string rel = RelPath(key);
            relToKey.TryAdd(rel, key);
        }

        if (bpOutPath != null)
        {
            DumpBpCommandBytecode(provider, bpOutPath, game, mappingSource, mappingSha, filters);
        }

        var classSchemas = new SortedDictionary<string, Dictionary<string, object>>(StringComparer.Ordinal);
        var structCandidates = new SortedSet<string>(StringComparer.Ordinal);
        var importTypeNames = new SortedSet<string>(StringComparer.Ordinal);
        var assetImports = new SortedDictionary<string, object>(StringComparer.Ordinal);
        var assetsOut = new List<Dictionary<string, object>>();
        int loadErrors = 0;
        int totalExports = 0;
        int totalProps = 0;

        foreach (var assetPath in assetPaths)
        {
            string rel = assetPath.StartsWith("/Game/", StringComparison.Ordinal)
                ? assetPath.Substring("/Game/".Length) + ".uasset"
                : assetPath;
            if (!relToKey.TryGetValue(rel, out var key))
            {
                loadErrors++;
                Console.Error.WriteLine($"[dump] NOT FOUND {assetPath}");
                continue;
            }
            Dictionary<string, object> entry;
            try
            {
                var pkg = provider.LoadPackage(key);
                var importsOut = new List<Dictionary<string, object>>();
                for (int imp = 0; imp < pkg.ImportMapLength; imp++)
                {
                    int pkgIndex = -(imp + 1);
                    ResolvedObject ro = null;
                    try { ro = pkg.ResolvePackageIndex(new FPackageIndex(pkg, pkgIndex)); } catch { }
                    string cls = "";
                    try { cls = ro?.Class?.Name.Text ?? ""; } catch { }
                    string nm = "";
                    try { nm = ro?.Name.Text ?? ""; } catch { }
                    string full = "";
                    try { full = ro?.GetFullName() ?? ""; } catch { }
                    string outerName = "";
                    try { outerName = ro?.Outer?.Name.Text ?? ""; } catch { }
                    importsOut.Add(new Dictionary<string, object>
                    {
                        ["index"] = pkgIndex,
                        ["name"] = nm,
                        ["class_name"] = cls,
                        ["outer_name"] = outerName,
                    });
                    if (nm.Length > 0 && mappings.Types.ContainsKey(nm)) importTypeNames.Add(nm);
                }

                var exports = pkg.GetExports().ToList();
                var exportsOut = new List<Dictionary<string, object>>();
                for (int i = 0; i < exports.Count; i++)
                {
                    var e = exports[i];
                    var clsName = e.Class?.Name.Text ?? e.ExportType;
                    var hierarchy = ClassHierarchy(e);
                    if (clsName != null && !classSchemas.ContainsKey(clsName))
                        classSchemas[clsName] = BuildSchema(mappings, clsName, structCandidates);

                    var props = new List<Dictionary<string, object>>();
                    if (e.Properties != null)
                    {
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
                    }
                    totalProps += props.Count;
                    exportsOut.Add(new Dictionary<string, object>
                    {
                        ["export_index"] = i,
                        ["name"] = e.Name,
                        ["class_name"] = clsName,
                        ["class_hierarchy"] = hierarchy,
                        ["outer_export_index"] = e.Outer == null || e.Outer.ExportIndex < 0 ? (int?)null : e.Outer.ExportIndex,
                        ["property_count"] = props.Count,
                        ["properties"] = props,
                    });
                }
                totalExports += exportsOut.Count;
                assetImports[assetPath] = importsOut.Select(im => new Dictionary<string, object>
                {
                    ["index"] = im["index"],
                    ["name"] = im["name"],
                    ["class_name"] = im["class_name"],
                }).ToList();
                entry = new Dictionary<string, object>
                {
                    ["asset_path"] = assetPath,
                    ["export_count"] = exportsOut.Count,
                    ["imports"] = importsOut,
                    ["exports"] = exportsOut,
                };
            }
            catch (Exception ex)
            {
                loadErrors++;
                entry = new Dictionary<string, object>
                {
                    ["asset_path"] = assetPath,
                    ["error"] = ex.GetType().Name + ": " + ex.Message,
                };
                Console.Error.WriteLine($"[dump] ERROR {assetPath}: {entry["error"]}");
            }
            assetsOut.Add(entry);
        }

        // Expand nested struct dependencies and build the derived schema catalog.
        foreach (var n in importTypeNames)
        {
            if (classSchemas.ContainsKey(n)) continue;
            if (n.StartsWith("Default__", StringComparison.Ordinal)) continue;
            structCandidates.Add(n);
        }

        var structSchemas = new SortedDictionary<string, Dictionary<string, object>>(StringComparer.Ordinal);
        var enumNames = new SortedSet<string>(StringComparer.Ordinal);
        bool added;
        do
        {
            added = false;
            foreach (var cn in classSchemas.Keys.ToList())
            {
                CollectTypeNames(mappings, cn, structCandidates, enumNames);
            }
            foreach (var sn in structCandidates.ToList())
            {
                if (structSchemas.ContainsKey(sn)) continue;
                if (!mappings.Types.TryGetValue(sn, out _)) continue;
                structSchemas[sn] = BuildSchema(mappings, sn, structCandidates);
                added = true;
            }
            foreach (var sn in structCandidates.ToList())
            {
                if (structSchemas.ContainsKey(sn)) CollectTypeNames(mappings, sn, structCandidates, enumNames);
            }
        } while (added);

        var enumsOut = new SortedDictionary<string, object>(StringComparer.Ordinal);
        foreach (var en in enumNames)
        {
            if (!mappings.Enums.TryGetValue(en, out var entries)) continue;
            var list = entries.OrderBy(kv => kv.Key).Select(kv => new Dictionary<string, object>
            {
                ["value"] = kv.Key,
                ["name"] = kv.Value,
            }).ToList();
            enumsOut[en] = new Dictionary<string, object>
            {
                ["entries"] = list,
            };
        }

        var totalSchemaProps = 0;
        foreach (var s in classSchemas.Values) totalSchemaProps += ((System.Collections.ICollection)s["properties"]).Count;
        foreach (var s in structSchemas.Values) totalSchemaProps += ((System.Collections.ICollection)s["properties"]).Count;

        var schemaDoc = new Dictionary<string, object>
        {
            ["schema"] = "dgps4.event_command_schema/1",
            ["source"] = "CUE4Parse mappings generated from the original shipping executable",
            ["mappings"] = new Dictionary<string, object>
            {
                ["source"] = mappingSource,
                ["usmap_bytes"] = mappingBytes.Length,
                ["usmap_sha256"] = mappingSha,
                ["struct_types"] = mappings.Types.Count,
                ["enum_types"] = mappings.Enums.Count,
            },
            ["counts"] = new Dictionary<string, object>
            {
                ["classes"] = classSchemas.Count,
                ["structs"] = structSchemas.Count,
                ["enums"] = enumsOut.Count,
                ["properties"] = totalSchemaProps,
            },
            ["classes"] = classSchemas,
            ["structs"] = structSchemas,
            ["enums"] = enumsOut,
            ["asset_imports"] = assetImports,
        };
        var schemaJson = JsonSerializer.Serialize(schemaDoc, JsonOpts);
        var schemaDir = Path.GetDirectoryName(schemaOutPath);
        if (!string.IsNullOrEmpty(schemaDir)) Directory.CreateDirectory(schemaDir);
        File.WriteAllText(schemaOutPath, schemaJson, new UTF8Encoding(false));

        var classesOut = new SortedDictionary<string, object>(StringComparer.Ordinal);
        foreach (var kv in classSchemas) classesOut[kv.Key] = kv.Value;

        var manifest = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["tool"] = "tools/ue5/event_schema_dump",
            ["cue4parse_version"] = Cue4ParseVersion,
            ["engine"] = new Dictionary<string, object>
            {
                ["egame"] = game.ToString(),
                ["note"] = "Cooked packages are unversioned (PKG_UnversionedProperties); property decoding uses a .usmap generated from the shipping executable.",
            },
            ["mappings"] = new Dictionary<string, object>
            {
                ["source"] = mappingSource,
                ["usmap_bytes"] = mappingBytes.Length,
                ["usmap_sha256"] = mappingSha,
                ["struct_types"] = mappings.Types.Count,
                ["enum_types"] = mappings.Enums.Count,
                ["committed"] = false,
            },
            ["inventory"] = Path.GetFileName(inventoryPath),
            ["requested_assets"] = assetPaths.Count,
            ["loaded_assets"] = assetsOut.Count(a => !a.ContainsKey("error")),
            ["failed_assets"] = loadErrors,
            ["total_exports"] = totalExports,
            ["total_decoded_properties"] = totalProps,
            ["classes"] = classesOut,
            ["assets"] = assetsOut,
        };

        var json = JsonSerializer.Serialize(manifest, JsonOpts);
        var outDir = Path.GetDirectoryName(outPath);
        if (!string.IsNullOrEmpty(outDir)) Directory.CreateDirectory(outDir);
        File.WriteAllText(outPath, json, new UTF8Encoding(false));

        totalSw.Stop();
        Console.WriteLine($"[dump] assets={assetsOut.Count - loadErrors}/{assetPaths.Count} failed={loadErrors} classes={classSchemas.Count} structs={structSchemas.Count} enums={enumsOut.Count} exports={totalExports} decoded_props={totalProps} elapsed={totalSw.Elapsed.TotalSeconds:F1}s");
        Console.WriteLine($"[dump] schema wrote {schemaOutPath} ({schemaJson.Length} chars, sha256={Sha256Hex(Encoding.UTF8.GetBytes(schemaJson))})");
        Console.WriteLine($"[dump] values wrote {outPath} ({json.Length} chars, sha256={Sha256Hex(Encoding.UTF8.GetBytes(json))})");
        if (logs.Count > 0)
        {
            Console.WriteLine($"[dump] parser warnings={logs.Count}");
            foreach (var line in logs.Take(10)) Console.WriteLine("[warn] " + line);
        }
        return loadErrors == 0 ? 0 : 1;
    }

    private static void CollectTypeNames(TypeMappings mappings, string typeName, SortedSet<string> structs, SortedSet<string> enums)
    {
        if (!mappings.Types.TryGetValue(typeName, out var st)) return;
        int total = st.CountProperties(true);
        for (int i = 0; i < total; i++)
        {
            if (!st.TryGetValue(i, out var pi) || pi == null) continue;
            CollectTypeNames(mappings, pi.MappingType, structs, enums);
        }
    }

    private static void CollectTypeNames(TypeMappings mappings, PropertyType mt, SortedSet<string> structs, SortedSet<string> enums)
    {
        if (mt == null) return;
        if (!string.IsNullOrEmpty(mt.EnumName)) enums.Add(mt.EnumName);
        if (mt.Type == "StructProperty" && !string.IsNullOrEmpty(mt.StructType) && !BuiltinStructs.Contains(mt.StructType))
        {
            if (mappings.Types.ContainsKey(mt.StructType)) structs.Add(mt.StructType);
        }
        if (mt.InnerType != null) CollectTypeNames(mappings, mt.InnerType, structs, enums);
        if (mt.ValueType != null) CollectTypeNames(mappings, mt.ValueType, structs, enums);
    }

    private static Dictionary<string, object> BuildSchema(TypeMappings mappings, string typeName, SortedSet<string> structCandidates)
    {
        var result = new Dictionary<string, object>
        {
            ["name"] = typeName,
        };
        if (!mappings.Types.TryGetValue(typeName, out var st))
        {
            result["mapped"] = false;
            result["properties"] = new List<object>();
            return result;
        }
        result["mapped"] = true;
        result["super_type"] = st.SuperType;
        result["own_property_count"] = st.PropertyCount;
        int total = st.CountProperties(true);
        result["total_property_count"] = total;
        var props = new List<Dictionary<string, object>>();
        for (int i = 0; i < total; i++)
        {
            if (!st.TryGetValue(i, out var pi) || pi == null) continue;
            var pd = new Dictionary<string, object>
            {
                ["index"] = i,
                ["name"] = pi.Name,
            };
            if (pi.MappingType != null)
            {
                pd["type"] = DescribeType(pi.MappingType);
                CollectTypeNames(mappings, pi.MappingType, structCandidates, new SortedSet<string>(StringComparer.Ordinal));
            }
            props.Add(pd);
        }
        result["properties"] = props;
        var chain = new List<string>();
        var cur = st;
        int guard = 0;
        while (cur != null && guard++ < 32)
        {
            chain.Add(cur.Name);
            cur = cur.Super?.Value;
        }
        result["mapping_chain"] = chain;
        return result;
    }

    private static Dictionary<string, object> DescribeType(PropertyType mt)
    {
        var d = new Dictionary<string, object>
        {
            ["kind"] = mt.Type ?? "?",
        };
        if (!string.IsNullOrEmpty(mt.StructType)) d["struct"] = mt.StructType;
        if (!string.IsNullOrEmpty(mt.EnumName)) d["enum"] = mt.EnumName;
        if (mt.InnerType != null) d["inner"] = DescribeType(mt.InnerType);
        if (mt.ValueType != null) d["value"] = DescribeType(mt.ValueType);
        if (mt.Bool.HasValue) d["default_bool"] = mt.Bool.Value;
        if (mt.IsEnumAsByte.HasValue) d["enum_as_byte"] = mt.IsEnumAsByte.Value;
        return d;
    }

    private static List<string> ClassHierarchy(UObject e)
    {
        var chain = new List<string>();
        var cls = e.Class;
        int guard = 0;
        while (cls != null && guard++ < 32)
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
        catch { }
        return p.Tag?.GetType().Name ?? "?";
    }

    private static object SummarizeValue(FPropertyTagType t, int depth)
    {
        if (t == null || depth > 16) return null;
        object g;
        try { g = t.GenericValue; } catch { return "<unreadable>"; }
        return NormalizeValue(g, depth);
    }

    private static object NormalizeValue(object g, int depth)
    {
        if (g == null) return null;
        switch (g)
        {
            case FText ft:
            {
                var fd = new Dictionary<string, object>
                {
                    ["flags"] = Convert.ToUInt32(ft.Flags),
                    ["history_type"] = ft.HistoryType.ToString(),
                };
                if (ft.TextHistory is FTextHistory.StringTableEntry ste)
                {
                    fd["table_id"] = ste.TableId.Text;
                    fd["key"] = ste.Key ?? "";
                    fd["source_string"] = ste.SourceString ?? "";
                    fd["localized_string"] = ste.LocalizedString ?? "";
                }
                else if (ft.TextHistory is FTextHistory.Base bas)
                {
                    fd["namespace"] = bas.Namespace ?? "";
                    fd["key"] = bas.Key ?? "";
                    fd["source_string"] = bas.SourceString ?? "";
                    fd["localized_string"] = bas.LocalizedString ?? "";
                }
                else
                {
                    fd["text"] = ft.Text ?? "";
                }
                return fd;
            }
            case FInstancedStruct inst:
            {
                var id = new Dictionary<string, object>();
                var ss = inst.ScriptStruct;
                if (ss?.StructType is FStructFallback ifb)
                {
                    id["properties"] = SummarizeStruct(ifb, depth);
                }
                else if (ss?.StructType != null)
                {
                    id["value"] = NormalizeValue(ss.StructType, depth + 1);
                }
                return new Dictionary<string, object> { ["instanced_struct"] = id };
            }
            case FScriptStruct fs:
                if (fs.StructType is FStructFallback fb) return SummarizeStruct(fb, depth);
                if (fs.StructType is FInstancedStruct inst2) return NormalizeValue(inst2, depth);
                return NormalizeValue(fs.StructType, depth + 1);
            case FStructFallback fb2:
                return SummarizeStruct(fb2, depth);
            case UScriptArray arr:
                return arr.Properties.Select(p => SummarizeValue(p, depth + 1)).ToList();
            case UScriptMap map:
                return map.Properties.Select(kv => new Dictionary<string, object>
                {
                    ["key"] = SummarizeValue(kv.Key, depth + 1),
                    ["value"] = SummarizeValue(kv.Value, depth + 1),
                }).ToList();
            case FPackageIndex pi:
                return new Dictionary<string, object>
                {
                    ["package_index"] = pi.Index,
                    ["name"] = SafeResolvedName(pi),
                };
            case FSoftObjectPath sp:
                return sp.ToString();
            case FGameplayTag tag:
                return tag.ToString();
            case FName fn:
                return fn.Text;
            case string s:
                return s;
            case bool b:
                return b;
            case sbyte sb:
                return sb;
            case byte by:
                return by;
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
                if (float.IsNaN(f) || float.IsInfinity(f)) return f.ToString(CultureInfo.InvariantCulture);
                return (double)f;
            case double d:
                if (double.IsNaN(d) || double.IsInfinity(d)) return d.ToString(CultureInfo.InvariantCulture);
                return d;
            case FVector v:
                return new Dictionary<string, object> { ["x"] = (double)v.X, ["y"] = (double)v.Y, ["z"] = (double)v.Z };
            case FVector2D v2:
                return new Dictionary<string, object> { ["x"] = (double)v2.X, ["y"] = (double)v2.Y };
            case FRotator r:
                return new Dictionary<string, object> { ["pitch"] = (double)r.Pitch, ["yaw"] = (double)r.Yaw, ["roll"] = (double)r.Roll };
            case FGuid guid:
                return guid.ToString();
            case FLinearColor c:
                return new Dictionary<string, object> { ["r"] = (double)c.R, ["g"] = (double)c.G, ["b"] = (double)c.B, ["a"] = (double)c.A };
            case FColor c2:
                return new Dictionary<string, object> { ["r"] = c2.R, ["g"] = c2.G, ["b"] = c2.B, ["a"] = c2.A };
            default:
                return g.ToString() ?? "";
        }
    }

    private static string SafeResolvedName(FPackageIndex pi)
    {
        try
        {
            var ro = pi.ResolvedObject;
            if (ro != null) return ro.Name.Text ?? "";
            return pi.ToString() ?? "";
        }
        catch { return ""; }
    }

    private static Dictionary<string, object> SummarizeStruct(FStructFallback fb, int depth)
    {
        var d = new Dictionary<string, object>();
        foreach (var p in fb.Properties)
            d[p.Name.Text] = SummarizeValue(p.Tag, depth + 1);
        return d;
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

    // Optional probe (--bp-out): dumps the 6 cooked EventScript/Command/BP_ChobiCommand_*
    // BlueprintGeneratedClass packages, including each UFunction's K2 script bytecode.
    // These packages carry the four unmapped BP_ChobiCommand_*_C command classes
    // instantiated by the 126 scripts plus the unused Hide/ShowLetterBox commands.
    private static void DumpBpCommandBytecode(
        DefaultFileProvider provider,
        string outputPath,
        EGame game,
        string mappingSource,
        string mappingSha,
        List<string> filters)
    {
        if (filters.Count == 0) filters.Add("EventScript/Command/BP_ChobiCommand_");
        var keys = provider.Files.Keys
            .Where(k => filters.Any(f => k.Contains(f, StringComparison.OrdinalIgnoreCase))
                        && k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase))
            .OrderBy(k => k, StringComparer.Ordinal)
            .ToList();
        var packages = new List<Dictionary<string, object>>();
        var errors = new List<Dictionary<string, object>>();
        int functionCount = 0;
        int bytecodeCount = 0;
        foreach (var key in keys)
        {
            IPackage pkg;
            try { pkg = provider.LoadPackage(key); }
            catch (Exception ex)
            {
                errors.Add(new Dictionary<string, object> { ["file"] = key, ["error"] = ex.GetType().Name + ": " + ex.Message });
                Console.Error.WriteLine($"[bp] ERROR {key}: {ex.GetType().Name}: {ex.Message}");
                continue;
            }
            var exportsOut = new List<Dictionary<string, object>>();
            int exportIndex = 0;
            foreach (var e in pkg.GetExports())
            {
                var ed = new Dictionary<string, object>
                {
                    ["index"] = exportIndex,
                    ["name"] = e.Name,
                    ["type"] = e.ExportType,
                    ["class"] = e.Class?.Name.Text,
                    ["outer_index"] = e.Outer == null || e.Outer.ExportIndex < 0 ? (int?)null : e.Outer.ExportIndex,
                };
                var props = new List<Dictionary<string, object>>();
                foreach (var p in e.Properties)
                {
                    props.Add(new Dictionary<string, object>
                    {
                        ["name"] = p.Name.Text,
                        ["tag_type"] = p.Tag?.GetType().Name,
                        ["value"] = SafeString(p.Tag?.GenericValue),
                    });
                }
                ed["properties"] = props;
                if (e is UStruct st && !(e is UFunction))
                {
                    // UClass/UStruct native fields (e.g. the parent class of a BlueprintGeneratedClass).
                    var sf = new SortedDictionary<string, object>(StringComparer.Ordinal);
                    sf["UStruct.SuperStruct"] = PackageIndexRef(st.SuperStruct);
                    if (st is UClass uc) sf["UClass.ClassDefaultObject"] = PackageIndexRef(uc.ClassDefaultObject);
                    ed["struct_fields"] = sf;
                }
                if (e is UFunction f)
                {
                    functionCount++;
                    ed["function_fields"] = FunctionFields(f);
                    var stmtArray = JArray.FromObject(f.ScriptBytecode ?? Array.Empty<CUE4Parse.UE4.Kismet.KismetExpression>());
                    if (f.ScriptBytecode != null)
                    {
                        // KismetExpression.StatementIndex is the byte offset of the statement in the
                        // serialized K2 bytecode; jump targets and K2Node entry points use these offsets.
                        for (int si = 0; si < f.ScriptBytecode.Length && si < stmtArray.Count; si++)
                        {
                            if (stmtArray[si] is JObject stmtObj)
                            {
                                stmtObj["StatementIndex"] = f.ScriptBytecode[si].StatementIndex;
                            }
                        }
                    }
                    using var parsed = JsonDocument.Parse(stmtArray.ToString(Newtonsoft.Json.Formatting.None));
                    ed["bytecode_count"] = f.ScriptBytecode?.Length ?? 0;
                    ed["bytecode"] = parsed.RootElement.Clone();
                    bytecodeCount += f.ScriptBytecode?.Length ?? 0;
                }
                exportsOut.Add(ed);
                exportIndex++;
            }
            packages.Add(new Dictionary<string, object>
            {
                ["file"] = key,
                ["exports"] = exportsOut,
            });
        }
        var doc = new Dictionary<string, object>
        {
            ["schema"] = "dgps4.search_bp_bytecode/2",
            ["tool"] = "tools/ue5/search_bp_dump --bp-out",
            ["cue4parse_version"] = Cue4ParseVersion,
            ["egame"] = game.ToString(),
            ["mapping_source"] = mappingSource,
            ["usmap_sha256"] = mappingSha,
            ["filters"] = filters,
            ["package_count"] = packages.Count,
            ["error_count"] = errors.Count,
            ["function_count"] = functionCount,
            ["bytecode_expression_count"] = bytecodeCount,
            ["errors"] = errors,
            ["packages"] = packages,
        };
        // Normalize to LF so the committed derived JSON has the same bytes on every platform.
        var json = JsonSerializer.Serialize(doc, JsonOpts).Replace("\r\n", "\n");
        var outDir = Path.GetDirectoryName(outputPath);
        if (!string.IsNullOrEmpty(outDir)) Directory.CreateDirectory(outDir);
        File.WriteAllText(outputPath, json, new UTF8Encoding(false));
        Console.WriteLine($"[bp] packages={packages.Count} functions={functionCount} bytecode_exprs={bytecodeCount} wrote {outputPath} ({json.Length} chars, sha256={Sha256Hex(Encoding.UTF8.GetBytes(json))})");
    }

    private static readonly HashSet<string> BpFunctionFieldAllowlist = new(StringComparer.Ordinal)
    {
        "UFunction.FunctionFlags",
        "UFunction.EventGraphFunction",
        "UFunction.EventGraphCallOffset",
        "UStruct.SuperStruct",
        "UStruct.Children",
        "UStruct.ChildProperties",
        "UObject.Outer",
    };

    private static Dictionary<string, object> FunctionFields(UFunction f)
    {
        var fields = new SortedDictionary<string, object>(StringComparer.Ordinal);
        Type bt = f.GetType();
        while (bt != null && bt != typeof(object))
        {
            foreach (var fi in bt.GetFields(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.DeclaredOnly)
                                   .OrderBy(x => x.Name, StringComparer.Ordinal))
            {
                string key = bt.Name + "." + fi.Name;
                if (!BpFunctionFieldAllowlist.Contains(key)) continue;
                object v;
                try { v = fi.GetValue(f); } catch (Exception ex) { v = "ERR:" + ex.Message; }
                var summarized = SafeString(v);
                if (summarized != null) fields[key] = summarized;
            }
            bt = bt.BaseType;
        }
        return new Dictionary<string, object>(fields);
    }

    private static object PackageIndexRef(FPackageIndex pi)
    {
        if (pi == null || pi.IsNull) return null;
        try
        {
            var r = pi.ResolvedObject;
            if (r == null) return new Dictionary<string, object> { ["index"] = pi.Index, ["unresolved"] = true };
            return new Dictionary<string, object>
            {
                ["index"] = pi.Index,
                ["name"] = r.Name.Text,
                ["path"] = r.GetPathName(),
                ["full_name"] = r.GetFullName(),
                ["class"] = r.Class?.Name.Text,
            };
        }
        catch (Exception ex)
        {
            return new Dictionary<string, object> { ["index"] = pi.Index, ["error"] = ex.GetType().Name + ": " + ex.Message };
        }
    }

    private static object SafeString(object v)
    {
        if (v == null) return null;
        if (v is string s) return s;
        if (v is byte[] b) return new Dictionary<string, object> { ["bytes"] = b.Length, ["hex"] = Convert.ToHexString(b) };
        if (v is System.Collections.IEnumerable en)
        {
            var items = new List<object>();
            foreach (var x in en)
            {
                items.Add(x is byte bx ? (object)bx : SafeString(x));
                if (items.Count >= 32) break;
            }
            return new Dictionary<string, object> { ["count"] = items.Count, ["items"] = items };
        }
        var vt = v.GetType();
        if (vt.IsPrimitive || v is decimal || vt.IsEnum) return v.ToString();
        return v.ToString();
    }

    private static void PrintUsage()
    {
        Console.WriteLine("Usage: EventSchemaDump [--paks <dir>] [--inventory <event_scripts.json>] [--out <json>] [--schema-out <json>] [--exe <shipping.exe>] [--mappings <file.usmap>] [--game <EGame>] [--asset <substring>] [--bp-out <bp_bytecode.json>]");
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
