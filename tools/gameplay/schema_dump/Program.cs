using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using CUE4Parse.MappingsProvider;
using CUE4Parse.MappingsProvider.Usmap;
using Newtonsoft.Json;

namespace SchemaDump;

/// <summary>
/// Dumps gameplay-relevant class / struct / enum schemas from a CUE4Parse .usmap
/// generated from the original shipping executable. Derived metadata only; no
/// executable bytes, package bytes, or the .usmap itself are written to the output.
/// </summary>
internal static class Program
{
    private const string Schema = "dgps4.gameplay_schema/1";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string DefaultExe = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe";
    private const string DefaultOut = @"analysis\gameplay\dataasset_schema.json";
    // All native gameplay classes / structs / enums share the BCS_ prefix family.
    private const string DefaultTypePattern = "^(BCS_|EBCS_|FBCS_|UBCS_|ABCS_)";

    private static int Main(string[] args)
    {
        if (args.Any(a => a is "-h" or "--help"))
        {
            PrintUsage();
            return 0;
        }

        string exePath = DefaultExe;
        string outPath = Path.GetFullPath(DefaultOut);
        string mappingsPath = null;
        string typePattern = DefaultTypePattern;
        var extraTypes = new List<string>();
        var extraEnums = new List<string>();

        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i];
            string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException($"Missing value for {a}");
            switch (a)
            {
                case "--exe": exePath = Path.GetFullPath(Next()); break;
                case "--out": outPath = Path.GetFullPath(Next()); break;
                case "--mappings": mappingsPath = Path.GetFullPath(Next()); break;
                case "--type-pattern": typePattern = Next(); break;
                case "--extra-types":
                    extraTypes.AddRange(Next().Split(new[] { ',', ';' }, StringSplitOptions.RemoveEmptyEntries).Select(s => s.Trim()));
                    break;
                case "--extra-enums":
                    extraEnums.AddRange(Next().Split(new[] { ',', ';' }, StringSplitOptions.RemoveEmptyEntries).Select(s => s.Trim()));
                    break;
                default:
                    Console.Error.WriteLine($"Unknown argument: {a}");
                    PrintUsage();
                    return 2;
            }
        }

        string mappingSource;
        string mappingFile;
        if (mappingsPath != null)
        {
            if (!File.Exists(mappingsPath))
            {
                Console.Error.WriteLine($"Mapping file not found: {mappingsPath}");
                return 2;
            }
            mappingFile = mappingsPath;
            mappingSource = "provided";
        }
        else
        {
            if (!File.Exists(exePath))
            {
                Console.Error.WriteLine($"Shipping executable not found: {exePath}");
                Console.Error.WriteLine("Pass --exe <exe> or --mappings <file.usmap>.");
                return 2;
            }
            mappingFile = Path.Combine(Path.GetTempPath(), "dgps4_p58_schema_dump.usmap");
            if (!File.Exists(mappingFile))
            {
                var sw = System.Diagnostics.Stopwatch.StartNew();
                bool generated = UsmapGenerator.Generate(exePath, mappingFile, EUsmapCompressionMethod.None);
                sw.Stop();
                if (!generated || !File.Exists(mappingFile))
                {
                    Console.Error.WriteLine("UsmapGenerator.Generate failed; pass --mappings <file.usmap>.");
                    return 3;
                }
                Console.WriteLine($"[schema-dump] generated usmap from {Path.GetFileName(exePath)} in {sw.Elapsed.TotalSeconds:F1}s");
            }
            mappingSource = "generated_from_shipping_executable";
        }

        var mappingBytes = File.ReadAllBytes(mappingFile);
        var mappingSha = Sha256Hex(mappingBytes);
        var provider = new FileUsmapTypeMappingsProvider(mappingFile, StringComparer.Ordinal);
        var tm = provider.MappingsForGame;
        if (tm == null || tm.Types.Count == 0)
        {
            Console.Error.WriteLine("Mappings failed to load from usmap; aborting.");
            return 3;
        }

        var typeRegex = new Regex(typePattern, RegexOptions.CultureInvariant);
        var seedTypes = new HashSet<string>(StringComparer.Ordinal);
        foreach (var name in tm.Types.Keys.OrderBy(k => k, StringComparer.Ordinal))
        {
            if (typeRegex.IsMatch(name)) seedTypes.Add(name);
        }
        foreach (var name in extraTypes) seedTypes.Add(name);

        var seedEnums = new HashSet<string>(StringComparer.Ordinal);
        foreach (var name in tm.Enums.Keys.OrderBy(k => k, StringComparer.Ordinal))
        {
            if (typeRegex.IsMatch(name)) seedEnums.Add(name);
        }
        foreach (var name in extraEnums) seedEnums.Add(name);

        // Closure over struct / enum references reachable from the seed set.
        var selectedTypes = new HashSet<string>(seedTypes, StringComparer.Ordinal);
        var selectedEnums = new HashSet<string>(seedEnums, StringComparer.Ordinal);
        var queue = new Queue<string>(seedTypes.OrderBy(k => k, StringComparer.Ordinal));
        var missingRefs = new SortedSet<string>(StringComparer.Ordinal);
        while (queue.Count > 0)
        {
            string name = queue.Dequeue();
            if (!tm.Types.TryGetValue(name, out var st)) continue;
            foreach (var pi in st.Properties.Values)
            {
                CollectTypeRefs(pi.MappingType, tm, selectedTypes, selectedEnums, missingRefs, queue);
            }
            // Follow the super chain only to bind inherited properties for our
            // own structs; engine base structs (e.g. DataAsset) are not emitted
            // unless seeded or reachable by a property reference.
        }
        // Also include enum entries referenced by names that do not exist in the
        // mapping as enums (e.g. engine enums) in missingRefs for provenance.
        foreach (var en in seedEnums)
        {
            if (!tm.Enums.ContainsKey(en)) missingRefs.Add(en);
        }

        var typesOut = new SortedDictionary<string, object>(StringComparer.Ordinal);
        foreach (var name in selectedTypes.OrderBy(k => k, StringComparer.Ordinal))
        {
            if (!tm.Types.TryGetValue(name, out var st)) continue;
            var props = new List<Dictionary<string, object>>();
            var chain = new List<object>();
            var seen = new HashSet<string>(StringComparer.Ordinal);
            var cur = st;
            while (cur != null && seen.Add(cur.Name))
            {
                chain.Add(new Dictionary<string, object>
                {
                    ["name"] = cur.Name,
                    ["own_property_count"] = cur.Properties.Count,
                    ["property_count_including_super"] = cur.CountProperties(true),
                });
                if (string.IsNullOrEmpty(cur.SuperType)) break;
                if (!tm.Types.TryGetValue(cur.SuperType, out var sup)) break;
                cur = sup;
            }
            // Emit own properties of this struct; inherited properties are
            // resolved separately either from emitted super structs or the chain.
            foreach (var kv in st.Properties.OrderBy(k => k.Key))
            {
                var pi = kv.Value;
                props.Add(new Dictionary<string, object>
                {
                    ["index"] = kv.Key,
                    ["name"] = pi.Name,
                    ["type"] = TypeToObject(pi.MappingType),
                    ["array_size"] = pi.ArraySize,
                });
            }
            typesOut[name] = new Dictionary<string, object>
            {
                ["name"] = st.Name,
                ["super"] = string.IsNullOrEmpty(st.SuperType) ? null : st.SuperType,
                ["is_seed"] = seedTypes.Contains(name),
                ["own_property_count"] = st.Properties.Count,
                ["property_count_including_super"] = st.CountProperties(true),
                ["super_chain"] = chain,
                ["properties"] = props,
            };
        }

        var enumsOut = new SortedDictionary<string, object>(StringComparer.Ordinal);
        foreach (var name in selectedEnums.OrderBy(k => k, StringComparer.Ordinal))
        {
            if (!tm.Enums.TryGetValue(name, out var entries)) continue;
            var list = entries.OrderBy(kv => kv.Key).ThenBy(kv => kv.Value, StringComparer.Ordinal)
                .Select(kv => new Dictionary<string, object>
                {
                    ["name"] = kv.Value,
                    ["value"] = kv.Key,
                }).ToList();
            enumsOut[name] = new Dictionary<string, object>
            {
                ["name"] = name,
                ["is_seed"] = seedEnums.Contains(name),
                ["entry_count"] = list.Count,
                ["entries"] = list,
            };
        }

        var manifest = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["tool"] = "tools/gameplay/schema_dump",
            ["cue4parse_version"] = Cue4ParseVersion,
            ["generated_from"] = "shipping-executable-usmap",
            ["mappings"] = new Dictionary<string, object>
            {
                ["source"] = mappingSource,
                ["usmap_bytes"] = mappingBytes.Length,
                ["usmap_sha256"] = mappingSha,
                ["total_types"] = tm.Types.Count,
                ["total_enums"] = tm.Enums.Count,
            },
            ["selection"] = new Dictionary<string, object>
            {
                ["type_pattern"] = typePattern,
                ["extra_types"] = extraTypes,
                ["extra_enums"] = extraEnums,
                ["seed_type_count"] = seedTypes.Count,
                ["seed_enum_count"] = seedEnums.Count,
                ["emitted_type_count"] = typesOut.Count,
                ["emitted_enum_count"] = enumsOut.Count,
                ["missing_type_refs"] = missingRefs.Where(r => !tm.Types.ContainsKey(r)).ToList(),
                ["missing_enum_refs"] = missingRefs.Where(r => tm.Types.ContainsKey(r)).ToList(),
            },
            ["types"] = typesOut,
            ["enums"] = enumsOut,
        };

        var json = JsonConvert.SerializeObject(manifest, Formatting.Indented);
        var outDir = Path.GetDirectoryName(outPath);
        if (!string.IsNullOrEmpty(outDir)) Directory.CreateDirectory(outDir);
        File.WriteAllText(outPath, json, new UTF8Encoding(false));
        Console.WriteLine($"[schema-dump] types={typesOut.Count} (seeds {seedTypes.Count}) enums={enumsOut.Count} (seeds {seedEnums.Count}) wrote {outPath} ({json.Length} chars, sha256={Sha256Hex(Encoding.UTF8.GetBytes(json))})");
        return 0;
    }

    private static void CollectTypeRefs(PropertyType pt, TypeMappings tm, HashSet<string> types, HashSet<string> enums, SortedSet<string> missing, Queue<string> queue)
    {
        if (pt == null) return;
        if (!string.IsNullOrEmpty(pt.StructType))
        {
            if (tm.Types.ContainsKey(pt.StructType))
            {
                if (types.Add(pt.StructType)) queue.Enqueue(pt.StructType);
            }
            else
            {
                missing.Add(pt.StructType);
            }
        }
        if (!string.IsNullOrEmpty(pt.EnumName))
        {
            if (tm.Enums.ContainsKey(pt.EnumName)) enums.Add(pt.EnumName);
            else missing.Add(pt.EnumName);
        }
        CollectTypeRefs(pt.InnerType, tm, types, enums, missing, queue);
        CollectTypeRefs(pt.ValueType, tm, types, enums, missing, queue);
    }

    private static object TypeToObject(PropertyType pt)
    {
        if (pt == null) return null;
        var d = new Dictionary<string, object> { ["type"] = pt.Type };
        if (!string.IsNullOrEmpty(pt.StructType)) d["struct"] = pt.StructType;
        if (!string.IsNullOrEmpty(pt.EnumName)) d["enum"] = pt.EnumName;
        if (pt.IsEnumAsByte.HasValue) d["is_enum_as_byte"] = pt.IsEnumAsByte.Value;
        if (pt.Bool.HasValue) d["bool"] = pt.Bool.Value;
        if (pt.InnerType != null) d["inner"] = TypeToObject(pt.InnerType);
        if (pt.ValueType != null) d["value"] = TypeToObject(pt.ValueType);
        return d;
    }

    private static string Sha256Hex(byte[] data)
    {
        using var sha = SHA256.Create();
        return Convert.ToHexString(sha.ComputeHash(data)).ToLowerInvariant();
    }

    private static void PrintUsage()
    {
        Console.WriteLine("Usage: SchemaDump [--exe <shipping.exe>] [--mappings <file.usmap>] [--out <json>] [--type-pattern <regex>] [--extra-types a,b] [--extra-enums a,b]");
        Console.WriteLine($"  --exe            default {DefaultExe}");
        Console.WriteLine("  --mappings       optional pre-generated .usmap; otherwise generated from --exe into %TEMP%");
        Console.WriteLine($"  --out            default {DefaultOut} (relative to cwd)");
        Console.WriteLine($"  --type-pattern   regex of seed type names (default {DefaultTypePattern})");
        Console.WriteLine("  --extra-types    comma/semicolon-separated extra seed class/struct names");
        Console.WriteLine("  --extra-enums    comma/semicolon-separated extra seed enum names");
    }
}
