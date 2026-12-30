using System.Diagnostics;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Serilog;

namespace BpDump;

// One-time raw Blueprint/Kismet bytecode dumper for p07 (agent-4 helper slice).
// Dumps UFunction.ScriptBytecode (CUE4Parse 1.2.2.202612) as JSON; no original
// game bytes are committed, only compact summaries derived by p07_agent4_derive.py.
internal static class Program
{
    private static int Main(string[] args)
    {
        string paksDir = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
        string exePath = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe";
        string outPath = null;
        string filters = "";
        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i];
            string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException($"Missing value for {a}");
            switch (a)
            {
                case "--paks": paksDir = Path.GetFullPath(Next()); break;
                case "--exe": exePath = Path.GetFullPath(Next()); break;
                case "--out": outPath = Path.GetFullPath(Next()); break;
                case "--filter": filters = Next(); break;
                default: Console.Error.WriteLine($"Unknown arg {a}"); return 2;
            }
        }
        Log.Logger = new LoggerConfiguration().MinimumLevel.Error().CreateLogger();
        CUE4ParseLog.UseLogger(Log.Logger);
        // Generated once from the shipping exe; cached in %TEMP% across runs.
        string usmap = Path.Combine(Path.GetTempPath(), "dgps4_a07_mappings.usmap");
        if (!File.Exists(usmap))
        {
            var sw = Stopwatch.StartNew();
            bool ok = UsmapGenerator.Generate(exePath, usmap, EUsmapCompressionMethod.None);
            Console.WriteLine($"[bpdump] usmap generated={ok} in {sw.Elapsed.TotalSeconds:F1}s");
            if (!ok) return 3;
        }
        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(EGame.GAME_UE5_8));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(usmap);
        provider.ReadScriptData = true;
        provider.Initialize();
        provider.Mount();
        var filt = filters.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var keys = provider.Files.Keys
            .Where(k => k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase))
            .Where(k => filt.Length == 0 || filt.Any(f => k.Contains(f, StringComparison.OrdinalIgnoreCase)))
            .OrderBy(k => k, StringComparer.Ordinal)
            .ToList();
        var result = new Dictionary<string, object>();
        var errors = new Dictionary<string, string>();
        foreach (var key in keys)
        {
            try
            {
                var pkg = provider.LoadPackage(key);
                var exports = pkg.GetExports().ToList();
                var fns = new Dictionary<string, object>();
                var others = new List<object>();
                foreach (var e in exports)
                {
                    string cls = e.Class?.Name.Text ?? e.ExportType;
                    string outer = e.Outer?.Name.Text ?? "";
                    if (e is UFunction fn)
                    {
                        object bc = null;
                        try
                        {
                            bc = fn.ScriptBytecode == null
                                ? null
                                : JsonConvert.DeserializeObject<Newtonsoft.Json.Linq.JToken>(JsonConvert.SerializeObject(fn.ScriptBytecode));
                        }
                        catch (Exception ex)
                        {
                            bc = new Dictionary<string, object> { ["serialize_error"] = ex.GetType().Name + ": " + ex.Message };
                        }
                        fns[fn.Name] = new Dictionary<string, object>
                        {
                            ["class"] = cls,
                            ["outer"] = outer,
                            ["script_expression_count"] = fn.ScriptBytecode?.Length ?? 0,
                            ["statement_offsets"] = fn.ScriptBytecode?.Select(x => x.StatementIndex).ToArray(),
                            ["script_bytecode"] = bc
                        };
                    }
                    else if (e is UStruct st)
                    {
                        others.Add(new Dictionary<string, object>
                        {
                            ["name"] = e.Name,
                            ["class"] = cls,
                            ["outer"] = outer,
                            ["super"] = st.SuperStruct?.Name,
                            ["script_expression_count"] = st.ScriptBytecode?.Length ?? 0
                        });
                    }
                }
                result[key] = new Dictionary<string, object>
                {
                    ["exports"] = exports.Count,
                    ["functions"] = fns,
                    ["structs"] = others
                };
            }
            catch (Exception ex)
            {
                errors[key] = ex.GetType().Name + ": " + ex.Message;
            }
        }
        var payload = new Dictionary<string, object>
        {
            ["schema"] = "dgps4.p07_agent4_bpdump/1",
            ["filters"] = filt,
            ["matched_keys"] = keys.Count,
            ["packages"] = result,
            ["errors"] = errors
        };
        var json = JsonConvert.SerializeObject(payload, Formatting.Indented);
        if (outPath != null) File.WriteAllText(outPath, json);
        else Console.WriteLine(json);
        Console.WriteLine($"[bpdump] keys={keys.Count} ok={result.Count} err={errors.Count}");
        foreach (var kv in errors) Console.WriteLine($"[bpdump] ERR {kv.Key}: {kv.Value}");
        foreach (var kv in result)
        {
            var d = (Dictionary<string, object>)kv.Value;
            Console.WriteLine($"[bpdump] {kv.Key}: exports={d["exports"]} functions={((Dictionary<string, object>)d["functions"]).Count}");
        }
        return 0;
    }
}
