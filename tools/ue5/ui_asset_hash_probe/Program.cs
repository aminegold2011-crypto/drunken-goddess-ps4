// Task p53 companion probe: hash the original cooked UI packages mounted through
// the shipping IoStore/Pak containers.
//
// For every requested package path it resolves the package's pak_path from the
// committed IoStore package index (analysis/iostore/packages.jsonl), reads the
// decompressed .uasset payload through CUE4Parse and reports its SHA-256 and
// length.  It also records the container/chunk provenance from the index so the
// resulting manifest can be checked by tools/ue5/build_recovered_ui.py --check.
//
// Only derived metadata (paths, hashes, sizes, chunk ids) is emitted; no raw
// package bytes are written.
using System.Security.Cryptography;
using System.Text;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace UiAssetHashProbe;

internal static class Program
{
    private const string Schema = "dgps4.ui_asset_hashes/1";
    private const string Tool = "tools/ue5/ui_asset_hash_probe";
    private const string DefaultGame = "GAME_UE5_8";
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";

    private static int Usage()
    {
        Console.WriteLine("Usage: UiAssetHashProbe --iostore-packages <packages.jsonl> --packages <list.txt|@list.txt> --out <out.json> [--paks <dir>] [--game GAME_UE5_8]");
        Console.WriteLine("  --iostore-packages  committed analysis/iostore/packages.jsonl (package_path -> pak_path/chunks)");
        Console.WriteLine($"  --packages          newline-separated package paths (e.g. /Game/Bacchus/Art/UI/Common/WB_Coin); @ prefix accepted");
        Console.WriteLine($"  --paks              default {DefaultPaks}");
        return 2;
    }

    public static int Main(string[] args)
    {
        string paksDir = DefaultPaks;
        string iostorePath = null;
        string packagesPath = null;
        string outPath = null;
        string gameName = DefaultGame;

        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i];
            string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException("missing value for " + a);
            switch (a)
            {
                case "--paks": paksDir = Path.GetFullPath(Next()); break;
                case "--iostore-packages": iostorePath = Path.GetFullPath(Next()); break;
                case "--packages": packagesPath = Path.GetFullPath(Next().TrimStart('@')); break;
                case "--out": outPath = Path.GetFullPath(Next()); break;
                case "--game": gameName = Next(); break;
                case "-h":
                case "--help": return Usage();
                default:
                    Console.Error.WriteLine("unknown argument: " + a);
                    return Usage();
            }
        }

        if (string.IsNullOrEmpty(iostorePath) || string.IsNullOrEmpty(packagesPath) || string.IsNullOrEmpty(outPath))
            return Usage();
        if (!File.Exists(iostorePath)) { Console.Error.WriteLine("missing --iostore-packages: " + iostorePath); return 3; }
        if (!File.Exists(packagesPath)) { Console.Error.WriteLine("missing --packages: " + packagesPath); return 3; }
        if (!Directory.Exists(paksDir)) { Console.Error.WriteLine("missing paks directory: " + paksDir); return 3; }
        if (!Enum.TryParse<EGame>(gameName, ignoreCase: true, out var game))
        {
            Console.Error.WriteLine("unknown game token: " + gameName);
            return 3;
        }

        // Load the iostore package index.
        var index = new Dictionary<string, JObject>(StringComparer.Ordinal);
        foreach (string line in File.ReadLines(iostorePath))
        {
            if (string.IsNullOrWhiteSpace(line)) continue;
            var obj = JObject.Parse(line);
            string pkg = (string)obj["package_path"];
            if (string.IsNullOrEmpty(pkg)) continue;
            index[pkg] = obj;
        }

        var requested = new List<string>();
        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (string raw in File.ReadLines(packagesPath))
        {
            string line = raw.Trim();
            if (line.Length == 0 || line.StartsWith("#", StringComparison.Ordinal)) continue;
            if (seen.Add(line)) requested.Add(line);
        }

        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.ReadScriptData = false;
        provider.Initialize();
        provider.Mount();
        Console.WriteLine($"[hash-probe] mounted files={provider.Files.Count} vfs={provider.MountedVfs.Count}; iostore records={index.Count}; requested={requested.Count}");

        var assets = new List<Dictionary<string, object>>();
        var missingInIndex = new List<string>();
        var missingInProvider = new List<string>();
        var failed = new List<Dictionary<string, string>>();
        var byPakPath = new Dictionary<string, string>(StringComparer.Ordinal);
        int hashed = 0;
        long totalBytes = 0;

        foreach (string pkg in requested)
        {
            if (!index.TryGetValue(pkg, out var rec))
            {
                missingInIndex.Add(pkg);
                continue;
            }
            string pakPath = (string)rec["pak_path"];
            byPakPath[pakPath] = pkg;
            if (!provider.Files.TryGetValue(pakPath, out var entry))
            {
                // Some containers expose keys without the top-level content prefix.
                string alt = pakPath;
                int slash = pakPath.IndexOf('/');
                if (slash > 0 && pakPath.IndexOf("/Content/", StringComparison.Ordinal) > slash)
                {
                    string shortKey = pakPath.Substring(pakPath.IndexOf("/Content/", StringComparison.Ordinal) + "/Content/".Length);
                    if (provider.Files.TryGetValue(shortKey, out var altEntry)) { entry = altEntry; }
                }
                if (entry == null)
                {
                    missingInProvider.Add(pkg);
                    continue;
                }
            }

            try
            {
                byte[] bytes = entry.Read();
                if (bytes == null || bytes.Length == 0)
                {
                    var saved = provider.SaveAsset(pakPath);
                    if (saved != null && saved.Length > 0) bytes = saved;
                }
                if (bytes == null) bytes = Array.Empty<byte>();
                string sha = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
                var chunks = new List<Dictionary<string, object>>();
                if (rec["chunks"] is JArray arr)
                {
                    foreach (var c in arr)
                    {
                        chunks.Add(new Dictionary<string, object>
                        {
                            ["id"] = (string)c["id"],
                            ["type"] = (string)c["type"],
                            ["type_id"] = c["type_id"]?.Value<int>() ?? 0,
                            ["chunk_index"] = c["chunk_index"]?.Value<int>() ?? 0,
                            ["offset"] = c["offset"]?.Value<long>() ?? 0,
                            ["length"] = c["length"]?.Value<long>() ?? 0,
                            ["compressed"] = c["compressed"]?.Value<bool>() ?? false,
                        });
                    }
                }
                assets.Add(new Dictionary<string, object>
                {
                    ["package"] = pkg,
                    ["pak_path"] = pakPath,
                    ["size"] = bytes.Length,
                    ["sha256"] = sha,
                    ["container_file"] = (string)rec["container_file"],
                    ["container_id"] = (string)rec["container_id"],
                    ["package_id"] = (string)rec["package_id"],
                    ["package_type"] = (string)rec["package_type"],
                    ["chunk_count"] = chunks.Count,
                    ["chunks"] = chunks,
                });
                hashed++;
                totalBytes += bytes.Length;
            }
            catch (Exception ex)
            {
                failed.Add(new Dictionary<string, string> { ["package"] = pkg, ["error"] = ex.GetType().Name + ": " + ex.Message });
            }
        }

        assets.Sort((a, b) => string.CompareOrdinal((string)a["package"], (string)b["package"]));
        missingInIndex.Sort(StringComparer.Ordinal);
        missingInProvider.Sort(StringComparer.Ordinal);

        var doc = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["tool"] = Tool,
            ["cue4parse_version"] = "1.2.2.202612",
            ["engine"] = new Dictionary<string, object> { ["egame"] = gameName },
            ["hash_method"] = "CUE4Parse DefaultFileProvider.Mount() -> Files[pak_path].Read() (decompressed cooked .uasset payload) -> SHA-256",
            ["inputs"] = new Dictionary<string, object>
            {
                ["iostore_packages"] = new Dictionary<string, object>
                {
                    ["path"] = "analysis/iostore/packages.jsonl",
                    ["sha256"] = Sha256File(iostorePath),
                    ["records"] = index.Count,
                },
                ["packages_list"] = new Dictionary<string, object>
                {
                    ["path"] = Path.GetFileName(packagesPath),
                    ["sha256"] = Sha256File(packagesPath),
                    ["requested"] = requested.Count,
                },
            },
            ["summary"] = new Dictionary<string, object>
            {
                ["requested"] = requested.Count,
                ["hashed"] = hashed,
                ["total_payload_bytes"] = totalBytes,
                ["missing_in_iostore_index"] = missingInIndex.Count,
                ["missing_in_provider"] = missingInProvider.Count,
                ["failed"] = failed.Count,
            },
            ["missing_in_iostore_index"] = missingInIndex,
            ["missing_in_provider"] = missingInProvider,
            ["failed"] = failed,
            ["assets"] = assets,
        };

        Directory.CreateDirectory(Path.GetDirectoryName(outPath)!);
        File.WriteAllText(outPath, JsonConvert.SerializeObject(doc, Formatting.Indented) + "\n", new UTF8Encoding(false));
        Console.WriteLine($"[hash-probe] hashed={hashed}/{requested.Count} total_bytes={totalBytes} missing_index={missingInIndex.Count} missing_provider={missingInProvider.Count} failed={failed.Count} -> {outPath}");
        if (missingInIndex.Count > 0) Console.WriteLine("  missing_in_iostore_index: " + string.Join(", ", missingInIndex.Take(10)) + (missingInIndex.Count > 10 ? " ..." : ""));
        if (missingInProvider.Count > 0) Console.WriteLine("  missing_in_provider: " + string.Join(", ", missingInProvider.Take(10)) + (missingInProvider.Count > 10 ? " ..." : ""));
        if (failed.Count > 0) Console.WriteLine("  failed: " + string.Join(", ", failed.Take(5).Select(f => f["package"] + " => " + f["error"])));
        return failed.Count == 0 ? 0 : 1;
    }

    private static string Sha256File(string path)
    {
        using var fs = File.OpenRead(path);
        return Convert.ToHexString(SHA256.HashData(fs)).ToLowerInvariant();
    }
}
