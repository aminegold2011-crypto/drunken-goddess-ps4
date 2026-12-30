using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Serialization;
using CUE4Parse.Compression;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.AssetRegistry;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Exports.Texture;
using CUE4Parse.UE4.Readers;
using CUE4Parse.UE4.Versions;
using CUE4Parse_Conversion.Options;
using CUE4Parse_Conversion.Textures;

namespace Dgps4.Textures;

/// <summary>
/// Clean-room UE5 IoStore texture extractor for Drunken Goddess Reflux.
/// Mounts the original Windows IoStore containers through CUE4Parse, scans every cooked
/// .uasset package for UTexture exports, decodes mip 0 (and all array layers) and writes
/// standard PNG files plus a deterministic JSON inventory. Game data and downloaded
/// native dependencies stay outside git; only this source, the wrapper and the JSON
/// inventory are committed.
/// </summary>
internal static class Program
{
    private const string Schema = "dgps4.textures.inventory.v1";
    private const string Generator = "tools/textures/TextureExtractor (CUE4Parse 1.2.2.202612)";
    private const string EngineGameEnum = "GAME_UE5_8";
    private const string EngineBuildEvidence = "++UE5+Release-5.8-CL-58900205";
    private const int PngCompressionLevel = 6;
    private const int MaxErrorLength = 500;

    private static int Main(string[] args)
    {
        try
        {
            var opts = ParseArgs(args);
            if (opts.Help)
            {
                PrintUsage();
                return 0;
            }
            if (string.IsNullOrWhiteSpace(opts.Paks) || string.IsNullOrWhiteSpace(opts.Out) || string.IsNullOrWhiteSpace(opts.Oodle))
            {
                PrintUsage();
                Console.Error.WriteLine("ERROR: --paks, --out and --oodle are required.");
                return 2;
            }
            return Run(opts);
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine("FATAL: " + FormatError(ex));
            return 1;
        }
    }

    private static int Run(Options opts)
    {
        var totalWatch = Stopwatch.StartNew();
        var paks = Path.GetFullPath(opts.Paks);
        if (!Directory.Exists(paks))
            throw new DirectoryNotFoundException($"Paks directory not found: {paks}");

        var outRoot = Path.GetFullPath(opts.Out);
        var usmapPath = Path.GetFullPath(opts.Usmap);
        var oodlePath = Path.GetFullPath(opts.Oodle);
        var inventoryPath = Path.GetFullPath(string.IsNullOrWhiteSpace(opts.Inventory)
            ? Path.Combine(outRoot, "texture_inventory.json")
            : opts.Inventory);

        // 1. Type mappings: generate the usmap from the shipping executable when missing.
        if (!File.Exists(usmapPath))
        {
            if (string.IsNullOrWhiteSpace(opts.Exe) || !File.Exists(opts.Exe))
                throw new FileNotFoundException($"Usmap not found ({usmapPath}) and --exe is unavailable for generation.");
            Directory.CreateDirectory(Path.GetDirectoryName(usmapPath)!);
            Console.WriteLine($"usmap missing; generating {usmapPath} from {opts.Exe}");
            var tmp = usmapPath + ".tmp";
            if (File.Exists(tmp)) File.Delete(tmp);
            var usmapWatch = Stopwatch.StartNew();
            if (!UsmapGenerator.Generate(Path.GetFullPath(opts.Exe), tmp, EUsmapCompressionMethod.None))
                throw new InvalidOperationException("UsmapGenerator.Generate returned false");
            File.Move(tmp, usmapPath, overwrite: true);
            Console.WriteLine($"usmap generated: {new FileInfo(usmapPath).Length} bytes in {usmapWatch.Elapsed.TotalSeconds:F1}s");
        }

        // 2. Oodle decompression library and IoStore provider.
        if (!File.Exists(oodlePath))
            throw new FileNotFoundException($"Oodle DLL not found: {oodlePath}. Run extract_textures.py to download/verify it.", oodlePath);
        OodleHelper.Initialize(oodlePath);
        if (OodleHelper.Instance == null)
            throw new InvalidOperationException("OodleHelper initialization failed: " + oodlePath);

        var versions = new VersionContainer(EGame.GAME_UE5_8);
        var provider = new DefaultFileProvider(paks, SearchOption.TopDirectoryOnly, versions, StringComparer.OrdinalIgnoreCase)
        {
            MappingsContainer = new FileUsmapTypeMappingsProvider(usmapPath)
        };
        provider.Initialize();
        provider.Mount();
        Console.WriteLine($"mounted {provider.Files.Count} virtual files from {paks}");

        // 3. AssetRegistry.bin is only used to annotate asset classes / coverage, never to filter.
        var (registryAll, registryTextures) = LoadAssetRegistry(provider, versions, opts.Project);
        Console.WriteLine($"asset registry packages: {registryAll.Count}; texture-registered packages: {registryTextures.Count}");

        // 4. Sort every cooked .uasset by its /Game, /Engine or plugin asset path.
        var packageList = provider.Files.Keys
            .Where(k => k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase))
            .Select(k => (Vfs: k, Asset: PackageFromVfs(k, opts.Project)))
            .OrderBy(t => t.Asset, StringComparer.Ordinal)
            .ThenBy(t => t.Vfs, StringComparer.Ordinal)
            .ToList();
        Console.WriteLine($"candidate packages: {packageList.Count}");

        // 5. Prepare output directory.
        if (opts.Clean && Directory.Exists(outRoot))
            Directory.Delete(outRoot, recursive: true);
        Directory.CreateDirectory(outRoot);
        var outPrefix = outRoot.EndsWith(Path.DirectorySeparatorChar) ? outRoot : outRoot + Path.DirectorySeparatorChar;

        var exportOptions = new ExportOptions(
            textureFormat: ETextureFormat.Png,
            exportHdrTexturesAsHdr: false,
            pngCompressionLevel: PngCompressionLevel);

        var entries = new List<TextureEntry>();
        var usedBases = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var filter = string.IsNullOrWhiteSpace(opts.Filter) ? null : opts.Filter;
        int packagesScanned = 0;

        bool LimitReached() => opts.Limit.HasValue && entries.Count >= opts.Limit.Value;
        bool MatchesFilter(string assetPath) => filter == null || assetPath.Contains(filter, StringComparison.OrdinalIgnoreCase);

        foreach (var (vfs, asset) in packageList)
        {
            if (LimitReached()) break;
            packagesScanned++;

            string? registryTextureClass = registryTextures.TryGetValue(asset, out var rtc) ? rtc : null;
            registryAll.TryGetValue(asset, out var registryAnyClass);
            List<(string ExportName, string ExportClass, UTexture Texture)> textures;
            try
            {
                var pkg = provider.LoadPackage(vfs);
                textures = [];
                foreach (var export in pkg.GetExports())
                {
                    if (export is UTexture texture)
                        textures.Add((export.Name, export.GetType().Name, texture));
                }
            }
            catch (Exception ex)
            {
                if (registryTextureClass != null && MatchesFilter(asset))
                {
                    entries.Add(new TextureEntry
                    {
                        AssetPath = asset,
                        PackagePath = vfs,
                        ExportName = Path.GetFileName(asset),
                        ExportClass = "",
                        AssetClass = registryTextureClass,
                        InAssetRegistry = true,
                        Status = "failed",
                        Error = FormatError(ex),
                    });
                }
                else
                {
                    Console.WriteLine($"WARN package load failed: {vfs}: {FormatError(ex)}");
                }
                continue;
            }

            if (textures.Count == 0) continue;

            foreach (var (exportName, exportClass, texture) in textures)
            {
                if (LimitReached()) break;
                if (!MatchesFilter(asset)) continue;

                bool inRegistry = registryTextureClass != null;
                var assetClass = registryTextureClass ?? (exportClass.StartsWith('U') ? exportClass[1..] : exportClass);
                string? baseNote = inRegistry
                    ? null
                    : registryAnyClass != null
                        ? $"subobject texture export in {registryAnyClass} package; not registered as a standalone texture asset in AssetRegistry.bin"
                        : "not listed in AssetRegistry.bin; discovered by scanning all cooked packages";

                var baseRel = MakeBaseRel(vfs, opts.Project);
                if (textures.Count > 1 || !usedBases.Add(baseRel))
                {
                    baseRel += "__" + SanitizeSegment(exportName);
                    usedBases.Add(baseRel);
                }

                var entry = ExtractOne(
                    vfs, asset, exportName, exportClass, assetClass, inRegistry, baseNote,
                    texture, baseRel, outRoot, outPrefix, exportOptions);
                entries.Add(entry);

                if (entries.Count % 100 == 0)
                    Console.WriteLine($"  ... {entries.Count} texture exports processed ({packagesScanned} packages scanned, {totalWatch.Elapsed.TotalSeconds:F0}s)");
            }
        }

        entries = entries
            .OrderBy(e => e.AssetPath, StringComparer.Ordinal)
            .ThenBy(e => e.ExportName, StringComparer.Ordinal)
            .ToList();

        bool partial = opts.Limit.HasValue || filter != null || packagesScanned < packageList.Count;
        var inventory = BuildInventory(entries, packagesScanned, packageList.Count, outRoot, partial);

        Directory.CreateDirectory(Path.GetDirectoryName(inventoryPath)!);
        var jsonOptions = new JsonSerializerOptions
        {
            WriteIndented = true,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
            Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        };
        File.WriteAllText(inventoryPath, JsonSerializer.Serialize(inventory, jsonOptions) + "\n", new UTF8Encoding(false));

        var s = inventory.Summary;
        Console.WriteLine(
            $"DONE partial={partial.ToString().ToLowerInvariant()} textures={s.TextureAssets} extracted={s.Extracted} skipped={s.Skipped} failed={s.Failed} " +
            $"output_files={s.OutputFiles} output_bytes={s.OutputBytes} elapsed={totalWatch.Elapsed.TotalSeconds:F1}s");
        Console.WriteLine("inventory: " + inventoryPath);
        return 0;
    }

    private static TextureEntry ExtractOne(
        string vfsPath,
        string assetPath,
        string exportName,
        string exportClass,
        string assetClass,
        bool inRegistry,
        string? extraNote,
        UTexture texture,
        string baseRel,
        string outRoot,
        string outPrefix,
        ExportOptions exportOptions)
    {
        var entry = new TextureEntry
        {
            AssetPath = assetPath,
            PackagePath = vfsPath,
            ExportName = exportName,
            ExportClass = exportClass,
            AssetClass = assetClass,
            InAssetRegistry = inRegistry,
        };

        var platformData = texture.PlatformData;
        int mipCount = platformData?.Mips?.Length ?? 0;
        bool hasVt = platformData?.VTData != null;
        bool hasCookedFormat = texture.Format != EPixelFormat.PF_Unknown;
        entry.MipCount = mipCount;
        entry.VirtualTexture = hasVt;
        entry.ContainerFormat = hasCookedFormat ? texture.Format.ToString() : null;

        if (mipCount == 0 && !hasVt)
        {
            entry.Status = "skipped";
            entry.Note = JoinNotes(
                extraNote,
                texture is UMediaTexture
                    ? "runtime media texture has no cooked platform data"
                    : "no cooked platform data (0 mips, no virtual-texture payload)");
            return entry;
        }

        var written = new List<string>();
        try
        {
            var files = new List<ConvertedFile>();
            if (texture is UTexture2DArray arrayTexture)
            {
                var layers = arrayTexture.DecodeTextureArray(exportOptions);
                if (layers == null || layers.Length == 0)
                    throw new InvalidOperationException("DecodeTextureArray returned no layers");

                entry.Width = layers[0].Width;
                entry.Height = layers[0].Height;
                entry.Slices = layers.Length;
                entry.DecodedPixelFormat = layers[0].PixelFormat.ToString();

                var relDir = SanitizeRelativePath(baseRel);
                int digits = Math.Max(3, (layers.Length - 1).ToString().Length);
                for (int i = 0; i < layers.Length; i++)
                {
                    var rel = $"{relDir}/layer_{i.ToString().PadLeft(digits, '0')}.png";
                    files.Add(WriteLayerPng(layers[i], rel, outRoot, outPrefix, exportOptions, written));
                }
            }
            else
            {
                var decoded = texture.Decode(exportOptions);
                if (decoded == null)
                    throw new InvalidOperationException("Decode returned null");

                entry.Width = platformData!.SizeX > 0 ? platformData.SizeX : decoded.Width;
                int slices = 1;
                if (texture is UTextureCube or UVolumeTexture)
                {
                    slices = Math.Max(1, platformData.GetNumSlices());
                    entry.Height = platformData.SizeY > 0 ? platformData.SizeY : decoded.Height / slices;
                }
                else
                {
                    entry.Height = platformData.SizeY > 0 ? platformData.SizeY : decoded.Height;
                }
                entry.Slices = slices;
                entry.DecodedPixelFormat = decoded.PixelFormat.ToString();

                var rel = SanitizeRelativePath(baseRel) + ".png";
                files.Add(WriteLayerPng(decoded, rel, outRoot, outPrefix, exportOptions, written));
            }

            var first = files[0];
            entry.Status = "extracted";
            entry.ConvertedFiles = files;
            entry.ConvertedFilename = first.Filename;
            entry.ConvertedBytes = first.Bytes;
            entry.Sha256 = first.Sha256;
            entry.OutputWidth = first.Width;
            entry.OutputHeight = first.Height;
            entry.SizeCategory = SizeCategory(entry.Width ?? first.Width, entry.Height ?? first.Height);
            entry.Note = extraNote;
            return entry;
        }
        catch (Exception ex)
        {
            foreach (var path in written)
            {
                try { if (File.Exists(path)) File.Delete(path); }
                catch { /* best effort cleanup */ }
            }
            entry.Status = "failed";
            entry.Error = FormatError(ex);
            entry.Note = extraNote;
            return entry;
        }
    }

    private static ConvertedFile WriteLayerPng(
        CTexture bitmap,
        string relPath,
        string outRoot,
        string outPrefix,
        ExportOptions exportOptions,
        List<string> written)
    {
        var png = bitmap.Encode(exportOptions, out var ext);
        if (!string.Equals(ext, "png", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException($"Texture encoder returned unexpected extension '{ext}'");
        if (png.Length == 0)
            throw new InvalidOperationException("Texture encoder returned empty PNG data");

        var fullPath = ResolveOutPath(outRoot, outPrefix, relPath);
        Directory.CreateDirectory(Path.GetDirectoryName(fullPath)!);
        File.WriteAllBytes(fullPath, png);
        written.Add(fullPath);

        return new ConvertedFile
        {
            Filename = relPath,
            Width = bitmap.Width,
            Height = bitmap.Height,
            Bytes = png.Length,
            Sha256 = Sha256Hex(png),
        };
    }

    private static (Dictionary<string, string> All, Dictionary<string, string> Textures) LoadAssetRegistry(
        DefaultFileProvider provider, VersionContainer versions, string project)
    {
        var all = new Dictionary<string, string>(StringComparer.Ordinal);
        var textures = new Dictionary<string, string>(StringComparer.Ordinal);
        string? key = project + "/AssetRegistry.bin";
        if (!provider.Files.ContainsKey(key))
            key = provider.Files.Keys.FirstOrDefault(k => Path.GetFileName(k).Equals("AssetRegistry.bin", StringComparison.OrdinalIgnoreCase));
        if (key == null) return (all, textures);

        try
        {
            var bytes = provider.SaveAsset(provider.Files[key]);
            var state = new FAssetRegistryState(new FByteArchive(key, bytes, versions));
            foreach (var data in state.PreallocatedAssetDataBuffers)
            {
                var packageName = data.PackageName.Text;
                var assetClass = data.AssetClass.Text;
                if (string.IsNullOrEmpty(packageName) || string.IsNullOrEmpty(assetClass)) continue;
                all[packageName] = assetClass;
                if (IsTextureRegistryClass(assetClass))
                    textures[packageName] = assetClass;
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine("WARN failed to parse AssetRegistry.bin (coverage annotation disabled): " + FormatError(ex));
        }
        return (all, textures);
    }

    private static bool IsTextureRegistryClass(string assetClass)
    {
        return assetClass.Contains("Texture", StringComparison.Ordinal) || assetClass == "CurveLinearColorAtlas";
    }

    private static Inventory BuildInventory(
        List<TextureEntry> entries,
        int packagesScanned,
        int packagesTotal,
        string outRoot,
        bool partial)
    {
        var byAssetClass = new SortedDictionary<string, int>(StringComparer.Ordinal);
        var byRoot = new SortedDictionary<string, int>(StringComparer.Ordinal);
        var byContainerFormat = new SortedDictionary<string, int>(StringComparer.Ordinal);
        var byDecodedPixelFormat = new SortedDictionary<string, int>(StringComparer.Ordinal);
        var bySizeCategory = new SortedDictionary<string, int>(StringComparer.Ordinal);
        int extracted = 0, skipped = 0, failed = 0, outputFiles = 0;
        long outputBytes = 0;
        int virtualTextures = 0, multiSlice = 0, notInRegistry = 0;

        static void Bump(SortedDictionary<string, int> dict, string key) => dict[key] = dict.TryGetValue(key, out var n) ? n + 1 : 1;

        foreach (var e in entries)
        {
            Bump(byAssetClass, e.AssetClass);
            var root = e.AssetPath.Split('/', StringSplitOptions.RemoveEmptyEntries).FirstOrDefault() ?? "(unknown)";
            Bump(byRoot, root);
            if (!e.InAssetRegistry) notInRegistry++;
            if (e.VirtualTexture) virtualTextures++;
            if (e.Slices is > 1) multiSlice++;
            switch (e.Status)
            {
                case "extracted":
                    extracted++;
                    if (!string.IsNullOrEmpty(e.ContainerFormat)) Bump(byContainerFormat, e.ContainerFormat);
                    if (!string.IsNullOrEmpty(e.DecodedPixelFormat)) Bump(byDecodedPixelFormat, e.DecodedPixelFormat);
                    if (!string.IsNullOrEmpty(e.SizeCategory)) Bump(bySizeCategory, e.SizeCategory);
                    foreach (var f in e.ConvertedFiles)
                    {
                        outputFiles++;
                        outputBytes += f.Bytes;
                    }
                    break;
                case "skipped": skipped++; break;
                default: failed++; break;
            }
        }

        return new Inventory
        {
            Schema = Schema,
            Generator = Generator,
            Engine = new EngineInfo
            {
                GameEnum = EngineGameEnum,
                BuildEvidence = EngineBuildEvidence,
            },
            Source = new SourceInfo
            {
                PaksDir = "original/PUKEY_GODDESS_SHOT_TRICK/Content/Paks",
                Containers = ["PUKEY_GODDESS_SHOT_TRICK-Windows.utoc/.ucas/.pak", "global.utoc/.ucas"],
                Mappings = "usmap generated at runtime from the shipping executable via CUE4Parse UsmapGenerator",
            },
            OutputRoot = outRoot.Replace('\\', '/').TrimEnd('/'),
            Summary = new InventorySummary
            {
                Partial = partial,
                PackagesTotal = packagesTotal,
                PackagesScanned = packagesScanned,
                TextureAssets = entries.Count,
                Extracted = extracted,
                Skipped = skipped,
                Failed = failed,
                OutputFiles = outputFiles,
                OutputBytes = outputBytes,
                VirtualTextures = virtualTextures,
                MultiSliceTextures = multiSlice,
                NotInAssetRegistry = notInRegistry,
                ByAssetClass = byAssetClass,
                ByRoot = byRoot,
                ByContainerFormat = byContainerFormat,
                ByDecodedPixelFormat = byDecodedPixelFormat,
                BySizeCategory = bySizeCategory,
                SizeCategoryRule = new SizeCategoryRule(),
            },
            Textures = entries,
        };
    }

    private static string PackageFromVfs(string vfsPath, string project)
    {
        var s = vfsPath.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase) ? vfsPath[..^".uasset".Length] : vfsPath;
        var projectPrefix = project + "/Content/";
        if (s.StartsWith(projectPrefix, StringComparison.OrdinalIgnoreCase))
            return "/Game/" + s[projectPrefix.Length..];
        const string enginePrefix = "Engine/Content/";
        if (s.StartsWith(enginePrefix, StringComparison.OrdinalIgnoreCase))
            return "/Engine/" + s[enginePrefix.Length..];

        const string contentMarker = "/Content/";
        var idx = s.IndexOf(contentMarker, StringComparison.OrdinalIgnoreCase);
        if (idx > 0)
        {
            var before = s[..idx];
            var segments = before.Split('/', StringSplitOptions.RemoveEmptyEntries);
            var root = segments.Length > 0 ? segments[^1] : before;
            var rest = s[(idx + contentMarker.Length)..];
            return "/" + root + "/" + rest;
        }
        return "/" + s;
    }

    private static string MakeBaseRel(string vfsPath, string project)
    {
        var s = vfsPath[..^".uasset".Length];
        var prefix = project + "/Content/";
        if (s.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
            s = s[prefix.Length..];
        return SanitizeRelativePath(s);
    }

    private static string SanitizeRelativePath(string rel)
    {
        var parts = rel.Replace('\\', '/').Split('/', StringSplitOptions.RemoveEmptyEntries);
        for (int i = 0; i < parts.Length; i++)
            parts[i] = SanitizeSegment(parts[i]);
        if (parts.Length == 0) throw new InvalidOperationException("Empty relative output path");
        return string.Join('/', parts);
    }

    private static string SanitizeSegment(string value)
    {
        var sb = new StringBuilder(value.Length);
        foreach (var c in value)
        {
            sb.Append(c < 32 || c is '<' or '>' or ':' or '"' or '|' or '?' or '*' ? '_' : c);
        }
        var cleaned = sb.ToString().Trim().TrimEnd('.');
        return cleaned.Length == 0 || cleaned is "." or ".." ? "_" : cleaned;
    }

    private static string ResolveOutPath(string outRoot, string outPrefix, string relPath)
    {
        var full = Path.GetFullPath(Path.Combine(outRoot, relPath.Replace('/', Path.DirectorySeparatorChar)));
        if (!full.StartsWith(outPrefix, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Refusing to write outside output root: " + relPath);
        return full;
    }

    private static string SizeCategory(int width, int height)
    {
        var max = Math.Max(width, height);
        if (max <= 256) return "small";
        if (max <= 1024) return "medium";
        if (max <= 2048) return "large";
        return "xlarge";
    }

    private static string Sha256Hex(byte[] data) => Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant();

    private static string? JoinNotes(params string?[] notes)
    {
        var parts = notes.Where(n => !string.IsNullOrWhiteSpace(n)).ToArray();
        return parts.Length == 0 ? null : string.Join("; ", parts);
    }

    private static string FormatError(Exception ex)
    {
        var message = $"{ex.GetType().Name}: {ex.Message}".Replace('\r', ' ').Replace('\n', ' ');
        return message.Length <= MaxErrorLength ? message : message[..MaxErrorLength];
    }

    private static Options ParseArgs(string[] args)
    {
        var o = new Options();
        for (int i = 0; i < args.Length; i++)
        {
            var arg = args[i];
            string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException($"Missing value for {arg}");
            switch (arg)
            {
                case "--paks": o.Paks = Next(); break;
                case "--out": o.Out = Next(); break;
                case "--oodle": o.Oodle = Next(); break;
                case "--usmap": o.Usmap = Next(); break;
                case "--exe": o.Exe = Next(); break;
                case "--inventory": o.Inventory = Next(); break;
                case "--project": o.Project = Next(); break;
                case "--limit": o.Limit = int.Parse(Next(), System.Globalization.CultureInfo.InvariantCulture); break;
                case "--filter": o.Filter = Next(); break;
                case "--clean": o.Clean = true; break;
                case "--help":
                case "-h": o.Help = true; break;
                default: throw new ArgumentException($"Unknown argument: {arg}");
            }
        }
        if (string.IsNullOrWhiteSpace(o.Usmap)) o.Usmap = "";
        if (o.Limit is <= 0) throw new ArgumentException("--limit must be positive");
        return o;
    }

    private static void PrintUsage()
    {
        Console.WriteLine(
            """
            Usage: TextureExtractor --paks <dir> --out <dir> --oodle <dll> [options]

            Required:
              --paks <dir>      Directory containing the .utoc/.ucas/.pak files
              --out <dir>       Output directory for PNG files (e.g. C:\dgps4-cache\analysis\textures)
              --oodle <dll>     Path to oodle-data-shared.dll (verified by extract_textures.py)

            Options:
              --usmap <file>    CUE4Parse usmap mappings file; generated when missing (requires --exe)
              --exe <file>      Shipping executable used to generate the usmap
              --inventory <f>   Inventory JSON path (default: <out>/texture_inventory.json)
              --project <name>  Unreal project folder name (default: PUKEY_GODDESS_SHOT_TRICK)
              --filter <text>   Only extract texture assets whose path contains text (partial run)
              --limit <n>       Only extract the first n matching texture exports (partial run)
              --clean           Delete the output directory before extracting
              --help            Show this help
            """);
    }

    private sealed class Options
    {
        public string Paks = "";
        public string Out = "";
        public string Oodle = "";
        public string Usmap = "";
        public string Exe = "";
        public string Inventory = "";
        public string Project = "PUKEY_GODDESS_SHOT_TRICK";
        public string? Filter;
        public int? Limit;
        public bool Clean;
        public bool Help;
    }

    // ---- Inventory DTOs (explicit snake_case names for a stable committed format) ----

    private sealed class Inventory
    {
        [JsonPropertyName("schema")] public string Schema { get; set; } = "";
        [JsonPropertyName("generator")] public string Generator { get; set; } = "";
        [JsonPropertyName("engine")] public EngineInfo Engine { get; set; } = new();
        [JsonPropertyName("source")] public SourceInfo Source { get; set; } = new();
        [JsonPropertyName("output_root")] public string OutputRoot { get; set; } = "";
        [JsonPropertyName("summary")] public InventorySummary Summary { get; set; } = new();
        [JsonPropertyName("textures")] public List<TextureEntry> Textures { get; set; } = [];
    }

    private sealed class EngineInfo
    {
        [JsonPropertyName("game_enum")] public string GameEnum { get; set; } = "";
        [JsonPropertyName("build_evidence")] public string BuildEvidence { get; set; } = "";
    }

    private sealed class SourceInfo
    {
        [JsonPropertyName("paks_dir")] public string PaksDir { get; set; } = "";
        [JsonPropertyName("containers")] public string[] Containers { get; set; } = [];
        [JsonPropertyName("mappings")] public string Mappings { get; set; } = "";
    }

    private sealed class InventorySummary
    {
        [JsonPropertyName("partial")] public bool Partial { get; set; }
        [JsonPropertyName("packages_total")] public int PackagesTotal { get; set; }
        [JsonPropertyName("packages_scanned")] public int PackagesScanned { get; set; }
        [JsonPropertyName("texture_assets")] public int TextureAssets { get; set; }
        [JsonPropertyName("extracted")] public int Extracted { get; set; }
        [JsonPropertyName("skipped")] public int Skipped { get; set; }
        [JsonPropertyName("failed")] public int Failed { get; set; }
        [JsonPropertyName("output_files")] public int OutputFiles { get; set; }
        [JsonPropertyName("output_bytes")] public long OutputBytes { get; set; }
        [JsonPropertyName("virtual_textures")] public int VirtualTextures { get; set; }
        [JsonPropertyName("multi_slice_textures")] public int MultiSliceTextures { get; set; }
        [JsonPropertyName("not_in_asset_registry")] public int NotInAssetRegistry { get; set; }
        [JsonPropertyName("by_asset_class")] public SortedDictionary<string, int> ByAssetClass { get; set; } = new(StringComparer.Ordinal);
        [JsonPropertyName("by_root")] public SortedDictionary<string, int> ByRoot { get; set; } = new(StringComparer.Ordinal);
        [JsonPropertyName("by_container_format")] public SortedDictionary<string, int> ByContainerFormat { get; set; } = new(StringComparer.Ordinal);
        [JsonPropertyName("by_decoded_pixel_format")] public SortedDictionary<string, int> ByDecodedPixelFormat { get; set; } = new(StringComparer.Ordinal);
        [JsonPropertyName("by_size_category")] public SortedDictionary<string, int> BySizeCategory { get; set; } = new(StringComparer.Ordinal);
        [JsonPropertyName("size_category_rule")] public SizeCategoryRule SizeCategoryRule { get; set; } = new();
    }

    private sealed class SizeCategoryRule
    {
        [JsonPropertyName("basis")] public string Basis { get; set; } = "max(width, height) of the source mip 0";
        [JsonPropertyName("small")] public string Small { get; set; } = "<= 256";
        [JsonPropertyName("medium")] public string Medium { get; set; } = "257..1024";
        [JsonPropertyName("large")] public string Large { get; set; } = "1025..2048";
        [JsonPropertyName("xlarge")] public string Xlarge { get; set; } = "> 2048";
    }

    private sealed class TextureEntry
    {
        [JsonPropertyName("asset_path")] public string AssetPath { get; set; } = "";
        [JsonPropertyName("package_path")] public string PackagePath { get; set; } = "";
        [JsonPropertyName("export_name")] public string ExportName { get; set; } = "";
        [JsonPropertyName("export_class")] public string ExportClass { get; set; } = "";
        [JsonPropertyName("asset_class")] public string AssetClass { get; set; } = "";
        [JsonPropertyName("in_asset_registry")] public bool InAssetRegistry { get; set; }
        [JsonPropertyName("status")] public string Status { get; set; } = "";
        [JsonPropertyName("width")] public int? Width { get; set; }
        [JsonPropertyName("height")] public int? Height { get; set; }
        [JsonPropertyName("slices")] public int? Slices { get; set; }
        [JsonPropertyName("output_width")] public int? OutputWidth { get; set; }
        [JsonPropertyName("output_height")] public int? OutputHeight { get; set; }
        [JsonPropertyName("container_format")] public string? ContainerFormat { get; set; }
        [JsonPropertyName("decoded_pixel_format")] public string? DecodedPixelFormat { get; set; }
        [JsonPropertyName("mip_count")] public int MipCount { get; set; }
        [JsonPropertyName("virtual_texture")] public bool VirtualTexture { get; set; }
        [JsonPropertyName("converted_filename")] public string? ConvertedFilename { get; set; }
        [JsonPropertyName("converted_bytes")] public long? ConvertedBytes { get; set; }
        [JsonPropertyName("sha256")] public string? Sha256 { get; set; }
        [JsonPropertyName("converted_files")] public List<ConvertedFile> ConvertedFiles { get; set; } = [];
        [JsonPropertyName("size_category")] public string? SizeCategory { get; set; }
        [JsonPropertyName("note")] public string? Note { get; set; }
        [JsonPropertyName("error")] public string? Error { get; set; }
    }

    private sealed class ConvertedFile
    {
        [JsonPropertyName("filename")] public string Filename { get; set; } = "";
        [JsonPropertyName("width")] public int Width { get; set; }
        [JsonPropertyName("height")] public int Height { get; set; }
        [JsonPropertyName("bytes")] public long Bytes { get; set; }
        [JsonPropertyName("sha256")] public string Sha256 { get; set; } = "";
    }
}
