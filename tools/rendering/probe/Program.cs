// Clean-room rendering-asset probe for task e09.
// Built against CUE4Parse (Apache-2.0) at a pinned commit; see ../build_probe.ps1.
// Reads the mounted IoStore/Pak view of the original Windows build and emits:
//   list    <out.txt>                 mounted virtual paths
//   dumpall <paths.txt> <out.jsonl>   one JSONL record per package (all exports)
//   extract <ext> <outDir>            raw file bytes for one extension (e.g. .ini, .uproject)
//   usmap   <shipping.exe> <out.usmap> generated unversioned-property mappings
// No game data is embedded in this source file.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Versions;
using Serilog;

namespace ProbeE09
{
    public static class Program
    {
        private static string RequireEnv(string name)
        {
            var v = Environment.GetEnvironmentVariable(name);
            if (string.IsNullOrEmpty(v)) throw new InvalidOperationException("Missing required environment variable: " + name);
            return v;
        }

        private static DefaultFileProvider MakeProvider(EGame game)
        {
            var paksDir = RequireEnv("DG_PAKS_DIR");
            Log.Logger = new LoggerConfiguration().MinimumLevel.Error().WriteTo.Console().CreateLogger();
            CUE4ParseLog.UseLogger(Log.Logger);
            var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
            var usmap = Environment.GetEnvironmentVariable("DG_USMAP") ?? "";
            if (usmap.Length > 0 && File.Exists(usmap))
            {
                provider.MappingsContainer = new CUE4Parse.MappingsProvider.Usmap.FileUsmapTypeMappingsProvider(usmap, StringComparer.OrdinalIgnoreCase);
                Console.Error.WriteLine($"mappings loaded: {provider.MappingsForGame?.Types.Count} types");
            }
            provider.Initialize();
            var mounted = provider.Mount();
            Console.Error.WriteLine($"after mount: files={provider.Files.Count} vfs={provider.MountedVfs.Count} newMounts={mounted} unloaded={provider.UnloadedVfs.Count}");
            return provider;
        }

        public static int Main(string[] args)
        {
            var cmd = args.Length > 0 ? args[0] : "list";
            var game = EGame.GAME_UE5_8;
            // Commands accept an optional "5_x" game token (e.g. "5_8") right after the command.
            var rest = args.Skip(1).ToList();
            if (rest.Count > 0 && rest[0].StartsWith("5_"))
            {
                game = Enum.Parse<EGame>("GAME_UE" + rest[0]);
                rest.RemoveAt(0);
            }
            if (cmd == "usmap")
            {
                var exe = rest.Count > 0 ? rest[0] : RequireEnv("DG_GAME_EXE");
                var outp = rest.Count > 1 ? rest[1] : RequireEnv("DG_USMAP");
                Log.Logger = new LoggerConfiguration().MinimumLevel.Error().WriteTo.Console().CreateLogger();
                CUE4ParseLog.UseLogger(Log.Logger);
                var sw = System.Diagnostics.Stopwatch.StartNew();
                var ok = CUE4Parse.MappingsProvider.Usmap.UsmapGenerator.Generate(exe, outp, CUE4Parse.MappingsProvider.Usmap.EUsmapCompressionMethod.None);
                Console.WriteLine($"usmap ok={ok} in {sw.Elapsed.TotalSeconds:F1}s -> {outp}");
                return ok ? 0 : 2;
            }
            try
            {
                var provider = MakeProvider(game);
                Console.Error.WriteLine($"mounted files: {provider.Files.Count}, mounted vfs: {provider.MountedVfs.Count}, required keys: {provider.RequiredKeys.Count}");
                if (cmd == "list")
                {
                    var outPath = rest.Count > 0 ? rest[0] : throw new ArgumentException("list <out.txt>");
                    using var w = new StreamWriter(outPath);
                    foreach (var kv in provider.Files.OrderBy(k => k.Key, StringComparer.Ordinal))
                    {
                        w.WriteLine(kv.Key);
                    }
                    Console.WriteLine($"wrote {provider.Files.Count} paths to {outPath}");
                }
                else if (cmd == "dumpall")
                {
                    var listPath = rest.Count > 0 ? rest[0] : throw new ArgumentException("dumpall <paths.txt> <out.jsonl>");
                    var outPath = rest.Count > 1 ? rest[1] : throw new ArgumentException("dumpall <paths.txt> <out.jsonl>");
                    var paths = File.ReadAllLines(listPath).Where(l => !string.IsNullOrWhiteSpace(l)).ToList();
                    var settings = new Newtonsoft.Json.JsonSerializerSettings
                    {
                        ReferenceLoopHandling = Newtonsoft.Json.ReferenceLoopHandling.Ignore,
                        MaxDepth = 32,
                        Formatting = Newtonsoft.Json.Formatting.None,
                        Converters = { new Newtonsoft.Json.Converters.StringEnumConverter() },
                        Error = (s, e) => { e.ErrorContext.Handled = true; }
                    };
                    var sw = System.Diagnostics.Stopwatch.StartNew();
                    int ok = 0, err = 0;
                    using (var w = new StreamWriter(outPath))
                    {
                        foreach (var p in paths)
                        {
                            try
                            {
                                var pkg = provider.LoadPackage(p);
                                var exps = new List<object>();
                                foreach (var e in pkg.GetExports()) exps.Add(new { n = e.Name, t = e.ExportType, clr = e.GetType().Name, data = e });
                                w.WriteLine(Newtonsoft.Json.JsonConvert.SerializeObject(new { path = p, exports = exps }, settings));
                                ok++;
                            }
                            catch (Exception ex)
                            {
                                w.WriteLine(Newtonsoft.Json.JsonConvert.SerializeObject(new { path = p, error = ex.GetType().Name + ": " + ex.Message }));
                                err++;
                            }
                            if ((ok + err) % 250 == 0) { Console.Error.WriteLine($"  progress {ok + err}/{paths.Count} ok={ok} err={err} {sw.Elapsed.TotalSeconds:F1}s"); w.Flush(); }
                        }
                    }
                    Console.WriteLine($"dumpall ok={ok} err={err} in {sw.Elapsed.TotalSeconds:F1}s -> {outPath}");
                }
                else if (cmd == "extract")
                {
                    var ext = rest.Count > 0 ? rest[0] : throw new ArgumentException("extract <ext> <outDir>");
                    var outDir = rest.Count > 1 ? rest[1] : throw new ArgumentException("extract <ext> <outDir>");
                    Directory.CreateDirectory(outDir);
                    int n = 0;
                    foreach (var p in provider.Files.Keys.Where(k => k.EndsWith(ext, StringComparison.OrdinalIgnoreCase)).OrderBy(k => k, StringComparer.Ordinal).ToList())
                    {
                        try
                        {
                            byte[] bytes;
                            try { bytes = provider.SaveAsset(p); }
                            catch { bytes = provider.Files[p].SafeRead(null) ?? Array.Empty<byte>(); }
                            var dest = Path.Combine(outDir, p.Replace('/', Path.DirectorySeparatorChar));
                            Directory.CreateDirectory(Path.GetDirectoryName(dest)!);
                            File.WriteAllBytes(dest, bytes);
                            n++;
                        }
                        catch (Exception ex) { Console.Error.WriteLine($"ERR {p}: {ex.Message}"); }
                    }
                    Console.WriteLine($"extracted {n} {ext} files to {outDir}");
                }
                else
                {
                    Console.Error.WriteLine("unknown command: " + cmd);
                    return 2;
                }
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine("FATAL: " + ex);
                return 1;
            }
            return 0;
        }
    }
}
