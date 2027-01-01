// p17 helper (agent-2): deterministic usmap schema dumper for the EventScript
// command/condition class hierarchy. Regenerates the .usmap from the shipping
// executable with CUE4Parse's UsmapGenerator (or reuses a matching usmap) and
// emits derived property metadata only (names/types/order). No raw game bytes
// or assets are emitted.
using System.Collections;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using CUE4Parse.MappingsProvider;
using CUE4Parse.MappingsProvider.Usmap;

namespace P17SchemaDump;

internal static class Program
{
    private const string ExpectedUsmapSha256 = "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de";
    private const string ClassRegex = "^(BCS_ChobiCommand($|_)|BCS_ChobiCondition($|_)|CBS_Command($|_)|CBS_Condition($|_))";

    private static int Main(string[] args)
    {
        string exePath = null, mappingsPath = null, outPath = null, filter = ClassRegex;
        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i];
            string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException($"Missing value for {a}");
            switch (a)
            {
                case "--exe": exePath = Path.GetFullPath(Next()); break;
                case "--mappings": mappingsPath = Path.GetFullPath(Next()); break;
                case "--out": outPath = Path.GetFullPath(Next()); break;
                case "--filter": filter = Next(); break;
                default: Console.Error.WriteLine($"Unknown argument: {a}"); return 2;
            }
        }
        if (outPath == null) { Console.Error.WriteLine("--out is required"); return 2; }
        if (exePath == null)
            exePath = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe";
        if (!File.Exists(exePath)) { Console.Error.WriteLine($"Shipping exe not found: {exePath}"); return 2; }

        string source;
        if (mappingsPath == null)
        {
            string tmp = Path.Combine(Path.GetTempPath(), "p17_agent2_" + Guid.NewGuid().ToString("N") + ".usmap");
            var sw = System.Diagnostics.Stopwatch.StartNew();
            bool ok = UsmapGenerator.Generate(exePath, tmp, EUsmapCompressionMethod.None);
            sw.Stop();
            if (!ok || !File.Exists(tmp)) { Console.Error.WriteLine("UsmapGenerator.Generate failed"); return 3; }
            mappingsPath = tmp;
            source = "generated_from_shipping_executable";
            Console.Error.WriteLine($"[p17-schema-dump] generated usmap in {sw.Elapsed.TotalSeconds:F1}s");
        }
        else
        {
            if (!File.Exists(mappingsPath)) { Console.Error.WriteLine($"usmap not found: {mappingsPath}"); return 2; }
            source = "provided";
        }

        var usmapBytes = File.ReadAllBytes(mappingsPath);
        var usmapSha = Convert.ToHexString(SHA256.HashData(usmapBytes)).ToLowerInvariant();
        var parser = new UsmapParser(usmapBytes, Path.GetFileName(mappingsPath), StringComparer.Ordinal);
        var mappings = parser.Mappings;

        var rx = new System.Text.RegularExpressions.Regex(filter, System.Text.RegularExpressions.RegexOptions.CultureInvariant);
        var types = mappings.Types.Where(kv => rx.IsMatch(kv.Key)).OrderBy(kv => kv.Key, StringComparer.Ordinal).ToList();

        var classes = new SortedDictionary<string, object>(StringComparer.Ordinal);
        var enumNames = new SortedSet<string>(StringComparer.Ordinal);

        foreach (var kv in types)
        {
            var st = kv.Value;
            var chain = new List<string>();
            var cur = st;
            var guard = 0;
            while (cur != null && guard++ < 32)
            {
                chain.Add(cur.Name);
                if (string.IsNullOrEmpty(cur.SuperType)) break;
                if (!mappings.Types.TryGetValue(cur.SuperType, out var sup)) { chain.Add(cur.SuperType); break; }
                cur = sup;
            }
            // CUE4Parse's UsmapParser stores properties in usmap file order (declaration
            // order); PropertyInfo.Index is not populated by the parser (always 0), so
            // the ordinal within the file order is the only faithful property index.
            var ownList = new List<object>();
            var allList = new List<object>();
            int allIndex = 0;
            foreach (var name in chain)
            {
                bool inherited = name != st.Name;
                if (!mappings.Types.TryGetValue(name, out var cls)) break;
                int ownIndex = 0;
                foreach (var p in cls.Properties.Values)
                {
                    var t = ConvertType(p.MappingType, enumNames);
                    var entry = new Dictionary<string, object>
                    {
                        ["name"] = p.Name,
                        ["type"] = t,
                    };
                    if (p.ArraySize != null) entry["array_size"] = p.ArraySize.Value;
                    var allEntry = new Dictionary<string, object>(entry) { ["index"] = allIndex++, ["inherited"] = inherited };
                    allList.Add(allEntry);
                    if (!inherited)
                    {
                        var ownEntry = new Dictionary<string, object>(entry) { ["index"] = ownIndex++ };
                        ownList.Add(ownEntry);
                    }
                }
            }
            classes[kv.Key] = new Dictionary<string, object>
            {
                ["name"] = kv.Key,
                ["mapped"] = true,
                ["super_type"] = st.SuperType,
                ["own_property_count"] = ownList.Count,
                ["total_property_count"] = allList.Count,
                ["own_properties"] = ownList,
                ["properties"] = allList,
                ["mapping_chain"] = chain,
            };
        }

        var enums = new SortedDictionary<string, object>(StringComparer.Ordinal);
        foreach (var en in enumNames)
        {
            if (!mappings.Enums.TryGetValue(en, out var enVal)) continue;
            var entries = new List<Dictionary<string, object>>();
            foreach (var (name, value) in ExtractEnum(enVal))
                entries.Add(new Dictionary<string, object> { ["value"] = value, ["name"] = name });
            entries.Sort((x, y) => Convert.ToInt64(x["value"]).CompareTo(Convert.ToInt64(y["value"])));
            enums[en] = new Dictionary<string, object> { ["entries"] = entries };
        }

        var exeBytes = File.ReadAllBytes(exePath);
        var root = new Dictionary<string, object>
        {
            ["schema"] = "dgps4.p17_agent2_usmap_dump/1",
            ["generator"] = "tools/gameplay/p17_agent2_schema_dump",
            ["cue4parse_version"] = "1.2.2.202612",
            ["exe"] = new Dictionary<string, object>
            {
                ["file"] = Path.GetFileName(exePath),
                ["bytes"] = exeBytes.Length,
                ["sha256"] = Convert.ToHexString(SHA256.HashData(exeBytes)).ToLowerInvariant(),
            },
            ["usmap"] = new Dictionary<string, object>
            {
                ["source"] = source,
                ["bytes"] = usmapBytes.Length,
                ["sha256"] = usmapSha,
                ["expected_sha256"] = ExpectedUsmapSha256,
                ["matches_expected"] = usmapSha == ExpectedUsmapSha256,
                ["format_version"] = (int)parser.Version,
                ["has_versioning"] = parser.HasVersioning,
                ["engine_version"] = parser.EngineVersion?.ToString(),
                ["types_total"] = mappings.Types.Count,
                ["enums_total"] = mappings.Enums.Count,
            },
            ["filter"] = filter,
            ["class_count"] = classes.Count,
            ["classes"] = classes,
            ["enum_count"] = enums.Count,
            ["enums"] = enums,
        };
        var opts = new JsonSerializerOptions { WriteIndented = false, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
        File.WriteAllText(outPath, JsonSerializer.Serialize(root, opts) + "\n", new UTF8Encoding(false));
        if (mappingsPath != null && source == "generated_from_shipping_executable") { try { File.Delete(mappingsPath); } catch { } }
        Console.Error.WriteLine($"[p17-schema-dump] classes={classes.Count} enums={enums.Count} usmap={usmapSha} out={outPath}");
        return 0;
    }

    private static Dictionary<string, object> ConvertType(PropertyType t, ISet<string> enumNames)
    {
        var d = new Dictionary<string, object> { ["kind"] = t.Type };
        if (!string.IsNullOrEmpty(t.StructType)) d["struct"] = t.StructType;
        if (!string.IsNullOrEmpty(t.EnumName)) { d["enum"] = t.EnumName; enumNames.Add(t.EnumName); }
        if (t.InnerType != null) d["inner"] = ConvertType(t.InnerType, enumNames);
        if (t.ValueType != null) d["value"] = ConvertType(t.ValueType, enumNames);
        if (t.IsEnumAsByte != null) d["is_enum_as_byte"] = t.IsEnumAsByte.Value;
        if (t.Bool != null) d["bool"] = t.Bool.Value;
        return d;
    }

    private static IEnumerable<(string name, long value)> ExtractEnum(object enVal)
    {
        var list = new List<(string, long)>();
        if (enVal is IDictionary dict)
        {
            foreach (DictionaryEntry de in dict)
            {
                if (de.Key is string ks && de.Value != null && IsIntegral(de.Value)) list.Add((ks, Convert.ToInt64(de.Value)));
                else if (de.Value is string vs && IsIntegral(de.Key)) list.Add((vs, Convert.ToInt64(de.Key)));
            }
            return list;
        }
        foreach (var f in enVal.GetType().GetFields(BindingFlags.Public | BindingFlags.Instance))
        {
            var v = f.GetValue(enVal);
            if (v == null) continue;
            if (IsIntegral(v)) list.Add((f.Name, Convert.ToInt64(v)));
            else if (v is IDictionary d2)
            {
                foreach (DictionaryEntry de in d2)
                    if (de.Key is string ks && de.Value != null && IsIntegral(de.Value)) list.Add((ks, Convert.ToInt64(de.Value)));
            }
            else if (v is IEnumerable e2 && v is not string)
            {
                foreach (var item in e2)
                {
                    if (item == null) continue;
                    var kp = item.GetType().GetProperty("Key"); var vp = item.GetType().GetProperty("Value");
                    if (kp != null && vp != null)
                    {
                        var kk = kp.GetValue(item); var vv = vp.GetValue(item);
                        if (kk is string k2 && vv != null && IsIntegral(vv)) list.Add((k2, Convert.ToInt64(vv)));
                    }
                }
            }
        }
        return list;
    }

    private static bool IsIntegral(object o) => o is byte or sbyte or short or ushort or int or uint or long or ulong;
}
