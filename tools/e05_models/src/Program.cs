// e05 model probe: inventories and extracts non-texture 3D assets from the
// original UE5.8 game (static meshes, Paper2D flipbooks/sprites, materials and
// BCS_FamAnimationDataAsset payloads). Built against CUE4Parse 1.2.2.202612.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using CUE4Parse;
using CUE4Parse.Compression;
using CUE4Parse.Encryption.Aes;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Exports.Material;
using CUE4Parse.UE4.Assets.Exports.Paper2D;
using CUE4Parse.UE4.Assets.Exports.StaticMesh;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Objects.Core.Misc;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using CUE4Parse_Conversion;
using CUE4Parse_Conversion.Dto;
using CUE4Parse_Conversion.Options;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Serilog;

namespace Dgps4.E05Models;

internal static class Program
{
    private const string GamePrefix = "PUKEY_GODDESS_SHOT_TRICK/";
    private const string EnginePrefix = "Engine/";
    private const string Eg = "GAME_UE5_8";
    private const string Cue4ParseVersion = "1.2.2.202612";
    private const string InventorySchema = "dgps4.model_inventory.v1";
    private const string ManifestSchema = "dgps4.model_extraction_manifest.v1";

    private static readonly string[] AuditClasses =
    {
        "SkeletalMesh", "Skeleton", "SkeletalMeshComponent", "SkeletalMeshActor", "PhysicsAsset",
        "AnimSequence", "AnimMontage", "AnimComposite", "AnimBlueprint", "AnimBlueprintGeneratedClass",
        "BlendSpace", "BlendSpace1D", "BlendSpace2D", "AimOffset", "AimOffset1D", "PoseAsset", "AnimStreamable",
        "AnimBoneCompressionSettings", "AnimBoneCompressionCodec_ACL", "AnimCompress_BitwiseCompressOnly",
        "AnimCurveCompressionSettings", "AnimCurveCompressionCodec_ACL",
        "ControlRig", "ControlRigShapeLibrary", "IKRigDefinition", "NiagaraDataInterfaceSkeletalMesh",
        "PaperSprite", "PaperSpriteComponent", "PaperFlipbook", "PaperFlipbookComponent", "PaperZDAnimationComponent",
        "BCS_FamAnimationDataAsset", "WidgetAnimation"
    };

    private sealed class Options
    {
        public string Paks;
        public string Exe;
        public string Usmap;
        public string Oodle;
        public string OutRoot;
        public string InventoryPath;
        public string ManifestPath;
        public string Mode = "all";
        public bool GenerateUsmap;
        public int Sample;
    }

    private sealed class MeshWork
    {
        public string Path;
        public UStaticMesh Mesh;
    }

    private sealed class FlipbookWork
    {
        public string Path;
        public UPaperFlipbook Flipbook;
    }

    private sealed class MaterialWork
    {
        public string Path;
        public string ClassName;
        public JObject Params;
        public string Error;
        public bool IsFunction;
    }

    private sealed class ScanResult
    {
        public int TotalFiles;
        public int UassetTotal;
        public int PackagesGame;
        public int PackagesEngine;
        public int PackagesOther;
        public int ParseFailures;
        public JArray Errors = new();
        public SortedDictionary<string, int> PrimaryGame = new(StringComparer.Ordinal);
        public SortedDictionary<string, int> PrimaryEngine = new(StringComparer.Ordinal);
        public SortedDictionary<string, int> AuditCounts = new(StringComparer.Ordinal);
        public List<JObject> StaticMeshes = new();
        public List<JObject> Flipbooks = new();
        public List<JObject> Sprites = new();
        public List<JObject> Materials = new();
        public List<JObject> FamAnimations = new();
        public List<MeshWork> MeshWork = new();
        public List<FlipbookWork> FlipbookWork = new();
        public List<MaterialWork> MaterialWork = new();
        public Dictionary<string, string> MetadataErrors = new(StringComparer.Ordinal);
        public Dictionary<string, JObject> MeshConv = new(StringComparer.Ordinal);
        public Dictionary<string, JObject> FlipbookConv = new(StringComparer.Ordinal);
        public Dictionary<string, JObject> MaterialConv = new(StringComparer.Ordinal);
        public List<JObject> Samples = new();
    }

    private static async Task<int> Main(string[] args)
    {
        var opt = ParseArgs(args);
        if (opt == null)
        {
            PrintUsage();
            return 2;
        }
        if (!Directory.Exists(opt.Paks))
        {
            Console.Error.WriteLine("[e05] paks directory not found: " + opt.Paks);
            return 2;
        }
        if (!File.Exists(opt.Exe))
        {
            Console.Error.WriteLine("[e05] game executable not found: " + opt.Exe);
            return 2;
        }
        if (opt.Mode != "all" && opt.Mode != "inventory")
        {
            Console.Error.WriteLine("[e05] --mode must be 'all' or 'inventory'");
            return 2;
        }
        Directory.CreateDirectory(opt.OutRoot);
        if (string.IsNullOrWhiteSpace(Path.GetDirectoryName(Path.GetFullPath(opt.InventoryPath))))
        {
            opt.InventoryPath = Path.GetFullPath(opt.InventoryPath);
        }
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(opt.InventoryPath)));

        var totalSw = Stopwatch.StartNew();
        if (opt.GenerateUsmap || !File.Exists(opt.Usmap))
        {
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(opt.Usmap)));
            Console.WriteLine("[e05] generating usmap from " + Path.GetFileName(opt.Exe));
            bool ok = UsmapGenerator.Generate(opt.Exe, opt.Usmap, EUsmapCompressionMethod.None);
            Console.WriteLine($"[e05] usmap ok={ok} bytes={new FileInfo(opt.Usmap).Length}");
            if (!ok || !File.Exists(opt.Usmap))
            {
                Console.Error.WriteLine("[e05] usmap generation failed");
                return 3;
            }
        }
        if (!File.Exists(opt.Oodle))
        {
            Console.Error.WriteLine("[e05] oodle dll not found: " + opt.Oodle);
            return 2;
        }

        Log.Logger = new LoggerConfiguration().MinimumLevel.Error().WriteTo.Console().CreateLogger();
        CUE4ParseLog.UseLogger(Log.Logger);
        ZlibHelper.Initialize();
        OodleHelper.Initialize(opt.Oodle);

        var provider = new DefaultFileProvider(opt.Paks, SearchOption.TopDirectoryOnly, new VersionContainer(EGame.GAME_UE5_8));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(opt.Usmap);
        provider.Initialize();
        provider.SubmitKey(new FGuid(), new FAesKey("0x" + new string('0', 64)));
        provider.PostMount();
        Console.WriteLine($"[e05] provider files={provider.Files.Count} game={Eg}");

        var scanSw = Stopwatch.StartNew();
        var scan = Scan(provider, out string scanNote);
        Console.WriteLine($"[e05] scan done in {scanSw.Elapsed.TotalSeconds:F1}s: {scanNote}");

        if (opt.Mode == "all")
        {
            await ExtractAll(scan, opt);
            if (opt.Sample > 0)
            {
                Console.WriteLine("[e05] --sample is only meant for smoke runs; inventory still lists full census, conversions reflect the sampled subset");
            }
            WriteManifest(opt, scan, HashFile(opt.Usmap), HashFile(opt.Oodle));
        }
        else
        {
            LoadManifestConversions(opt.ManifestPath, scan);
            foreach (var mw in scan.MaterialWork)
            {
                if (mw.IsFunction)
                    scan.MaterialConv[mw.Path] = Conversion("not_applicable", null, null, 0, null, null);
            }
        }

        var inventory = BuildInventory(scan, HashFile(opt.Usmap), HashFile(opt.Oodle));
        string invText = Serialize(inventory);
        File.WriteAllText(opt.InventoryPath, invText + "\n", new UTF8Encoding(false));
        var inventoryBytes = new FileInfo(opt.InventoryPath).Length;
        Console.WriteLine($"[e05] inventory written: {opt.InventoryPath} ({inventoryBytes} bytes) total={totalSw.Elapsed.TotalSeconds:F1}s");
        PrintConversionSummary(scan);
        return 0;
    }

    private static Options ParseArgs(string[] args)
    {
        var o = new Options();
        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i];
            string Next()
            {
                if (i + 1 >= args.Length) throw new ArgumentException("missing value for " + a);
                return args[++i];
            }
            switch (a)
            {
                case "--paks": o.Paks = Next(); break;
                case "--exe": o.Exe = Next(); break;
                case "--usmap": o.Usmap = Next(); break;
                case "--oodle": o.Oodle = Next(); break;
                case "--out": o.OutRoot = Next(); break;
                case "--inventory": o.InventoryPath = Next(); break;
                case "--manifest": o.ManifestPath = Next(); break;
                case "--mode": o.Mode = Next(); break;
                case "--sample": o.Sample = int.Parse(Next(), CultureInfo.InvariantCulture); break;
                case "--generate-usmap": o.GenerateUsmap = true; break;
                case "--help":
                case "-h":
                    return null;
                default:
                    Console.Error.WriteLine("[e05] unknown argument: " + a);
                    return null;
            }
        }
        if (string.IsNullOrEmpty(o.Paks) || string.IsNullOrEmpty(o.Exe) || string.IsNullOrEmpty(o.Usmap) ||
            string.IsNullOrEmpty(o.Oodle) || string.IsNullOrEmpty(o.OutRoot) || string.IsNullOrEmpty(o.InventoryPath) ||
            string.IsNullOrEmpty(o.ManifestPath))
        {
            return null;
        }
        return o;
    }

    private static void PrintUsage()
    {
        Console.WriteLine("usage: ModelProbe --paks <dir> --exe <exe> --usmap <file> --oodle <dll> --out <cacheDir>");
        Console.WriteLine("                  --inventory <json> --manifest <json> [--mode all|inventory] [--generate-usmap] [--sample N]");
    }

    private static ScanResult Scan(DefaultFileProvider provider, out string note)
    {
        var res = new ScanResult();
        foreach (var a in AuditClasses) res.AuditCounts[a] = 0;
        res.TotalFiles = provider.Files.Count;
        var allKeys = provider.Files.Keys.OrderBy(k => k, StringComparer.Ordinal).ToList();
        var uassets = allKeys.Where(k => k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase)).ToList();
        res.UassetTotal = uassets.Count;
        var paramCache = new ExportSessionCache();
        long metadataTris = 0;
        int metadataVerts = 0;
        int scanCounter = 0;

        foreach (var key in uassets)
        {
            scanCounter++;
            bool isGame = key.StartsWith(GamePrefix, StringComparison.Ordinal);
            bool isEngine = key.StartsWith(EnginePrefix, StringComparison.Ordinal);
            string primaryClass = "(none)";
            string primaryName = "";
            string stem = key.Substring(key.LastIndexOf('/') + 1);
            if (stem.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase)) stem = stem.Substring(0, stem.Length - 7);
            try
            {
                var pkg = provider.LoadPackage(key);
                int n = pkg.ExportMapLength;
                var exps = new List<(string Name, string Cls)>(n);
                int primaryIdx = -1;
                for (int e = 0; e < n; e++)
                {
                    var ro = new FPackageIndex(pkg, e + 1).ResolvedObject;
                    string cn = ro?.Class?.Name.Text ?? "?";
                    if (cn.StartsWith("/Script/", StringComparison.Ordinal)) cn = cn.Substring(8);
                    int slash = cn.LastIndexOf('/');
                    if (slash >= 0) cn = cn.Substring(slash + 1);
                    string en = ro?.Name.Text ?? "?";
                    exps.Add((en, cn));
                    if (res.AuditCounts.ContainsKey(cn)) res.AuditCounts[cn] = res.AuditCounts[cn] + 1;
                    if (string.Equals(en, stem, StringComparison.OrdinalIgnoreCase)) primaryIdx = e;
                }
                int chosen = primaryIdx >= 0 ? primaryIdx : n - 1;
                if (chosen >= 0)
                {
                    primaryClass = exps[chosen].Cls;
                    primaryName = exps[chosen].Name;
                }
                if (isGame)
                {
                    res.PackagesGame++;
                    Inc(res.PrimaryGame, primaryClass);
                }
                else if (isEngine)
                {
                    res.PackagesEngine++;
                    Inc(res.PrimaryEngine, primaryClass);
                }
                else
                {
                    res.PackagesOther++;
                }
                if (!isGame) continue;

                bool target = primaryClass == "StaticMesh" || primaryClass == "PaperFlipbook" || primaryClass == "PaperSprite" ||
                              primaryClass == "Material" || primaryClass == "MaterialInstanceConstant" ||
                              primaryClass == "MaterialFunction" || primaryClass == "BCS_FamAnimationDataAsset";
                if (!target) continue;

                try
                {
                    var loaded = pkg.GetExports().ToList();
                    if (primaryClass == "StaticMesh")
                    {
                        var mesh = loaded.OfType<UStaticMesh>().FirstOrDefault(e => string.Equals(e.Name, primaryName, StringComparison.OrdinalIgnoreCase))
                                   ?? loaded.OfType<UStaticMesh>().FirstOrDefault();
                        if (mesh == null) throw new InvalidOperationException("StaticMesh export not found");
                        var dto = new StaticMeshDto(mesh, new ExportOptions(meshFormat: EMeshFormat.Gltf2));
                        int tris = dto.LODs.Count > 0 ? dto.LODs[0].Indices.Length / 3 : 0;
                        int verts = dto.LODs.Count > 0 ? dto.LODs[0].Vertices.Length : 0;
                        var rawLods = mesh.RenderData?.LODs ?? Array.Empty<FStaticMeshLODResources>();
                        var lodTris = new JArray();
                        foreach (var l in rawLods)
                        {
                            int t = 0;
                            var buf = l?.IndexBuffer?.Buffer;
                            if (buf != null) t = buf.Length / 3;
                            else if (l?.Sections != null) t = l.Sections.Sum(s => s.NumTriangles);
                            lodTris.Add(t);
                        }
                        bool nanite = (mesh.RenderData?.NaniteResources?.PageStreamingStates?.Length ?? 0) > 0;
                        var bounds = dto.Bounds;
                        var mats = new JArray();
                        int slotIdx = 0;
                        foreach (var sm in mesh.StaticMaterials ?? Array.Empty<FStaticMaterial>())
                        {
                            string slot = sm.ImportedMaterialSlotName?.Text;
                            if (string.IsNullOrEmpty(slot)) slot = sm.MaterialSlotName?.Text;
                            if (string.IsNullOrEmpty(slot)) slot = "Slot" + slotIdx;
                            var r = sm.MaterialInterface?.ResolvedObject;
                            mats.Add(O(("slot", slot), ("material", r?.Name.Text), ("class", r?.Class?.Name.Text), ("package", r?.Package?.Name)));
                            slotIdx++;
                        }
                        var entry = O(
                            ("path", key), ("assetPath", pkg.Name), ("name", mesh.Name), ("class", primaryClass),
                            ("triangles", tris), ("vertices", verts), ("rawLods", rawLods.Length), ("lodTriangles", lodTris),
                            ("nanite", nanite),
                            ("bounds", O(("min", Vec3(bounds.Min.X, bounds.Min.Y, bounds.Min.Z)), ("max", Vec3(bounds.Max.X, bounds.Max.Y, bounds.Max.Z)))),
                            ("materials", mats));
                        res.StaticMeshes.Add(entry);
                        res.MeshWork.Add(new MeshWork { Path = key, Mesh = mesh });
                        metadataTris += tris;
                        metadataVerts += verts;
                    }
                    else if (primaryClass == "PaperFlipbook")
                    {
                        var fb = loaded.OfType<UPaperFlipbook>().FirstOrDefault(e => string.Equals(e.Name, primaryName, StringComparison.OrdinalIgnoreCase))
                                 ?? loaded.OfType<UPaperFlipbook>().FirstOrDefault();
                        if (fb == null) throw new InvalidOperationException("PaperFlipbook export not found");
                        var kfs = fb.KeyFrames ?? Array.Empty<FPaperFlipbookKeyFrame>();
                        var sprites = new SortedSet<string>(StringComparer.Ordinal);
                        var frames = new JArray();
                        foreach (var kf in kfs)
                        {
                            var r = kf.Sprite?.ResolvedObject;
                            string sn = r?.Name.Text;
                            if (!string.IsNullOrEmpty(sn)) sprites.Add(sn);
                            frames.Add(O(("sprite", sn), ("frameRun", kf.FrameRun)));
                        }
                        var dmr = fb.DefaultMaterial?.ResolvedObject;
                        var entry = O(
                            ("path", key), ("assetPath", pkg.Name), ("name", fb.Name), ("class", primaryClass),
                            ("fps", Round((double)fb.FramesPerSecond)),
                            ("keyFrameCount", kfs.Length), ("frames", fb.GetNumFrames()),
                            ("durationSeconds", Round((double)fb.GetTotalDuration())),
                            ("spriteCount", sprites.Count), ("sprites", new JArray(sprites.Select(s => new JValue(s)))),
                            ("defaultMaterial", dmr?.Name.Text), ("defaultMaterialClass", dmr?.Class?.Name.Text),
                            ("defaultMaterialPackage", dmr?.Package?.Name),
                            ("keyFrames", frames));
                        res.Flipbooks.Add(entry);
                        res.FlipbookWork.Add(new FlipbookWork { Path = key, Flipbook = fb });
                    }
                    else if (primaryClass == "PaperSprite")
                    {
                        var sp = loaded.OfType<UPaperSprite>().FirstOrDefault(e => string.Equals(e.Name, primaryName, StringComparison.OrdinalIgnoreCase))
                                 ?? loaded.OfType<UPaperSprite>().FirstOrDefault();
                        if (sp == null) throw new InvalidOperationException("PaperSprite export not found");
                        var tr = sp.BakedSourceTexture?.ResolvedObject;
                        var mr = sp.DefaultMaterial?.ResolvedObject;
                        var rv = new JArray();
                        foreach (var v in sp.BakedRenderData ?? Array.Empty<CUE4Parse.UE4.Objects.Core.Math.FVector4>())
                        {
                            rv.Add(new JArray(Round(v.X), Round(v.Y), Round(v.Z), Round(v.W)));
                        }
                        var entry = O(
                            ("path", key), ("assetPath", pkg.Name), ("name", sp.Name), ("class", primaryClass),
                            ("texture", tr?.Name.Text), ("textureClass", tr?.Class?.Name.Text), ("texturePackage", tr?.Package?.Name),
                            ("material", mr?.Name.Text), ("materialPackage", mr?.Package?.Name),
                            ("pixelsPerUnrealUnit", Round(sp.PixelsPerUnrealUnit)),
                            ("sourceUV", Vec2(sp.BakedSourceUV.X, sp.BakedSourceUV.Y)),
                            ("sourceDimension", Vec2(sp.BakedSourceDimension.X, sp.BakedSourceDimension.Y)),
                            ("renderVertexCount", sp.BakedRenderData?.Length ?? 0), ("renderVertices", rv));
                        res.Sprites.Add(entry);
                    }
                    else if (primaryClass == "Material" || primaryClass == "MaterialInstanceConstant")
                    {
                        var mi = loaded.OfType<UMaterialInterface>().FirstOrDefault(e => string.Equals(e.Name, primaryName, StringComparison.OrdinalIgnoreCase) && e.ExportType == primaryClass)
                                 ?? loaded.OfType<UMaterialInterface>().FirstOrDefault(e => e.ExportType == primaryClass);
                        if (mi == null) throw new InvalidOperationException("UMaterialInterface export not found");
                        JObject paramsObj = null;
                        string err = null;
                        try
                        {
                            var prm = paramCache.ReadParameters(mi, EMaterialDepth.TopLayerOnly);
                            string json = JsonConvert.SerializeObject(prm, Formatting.Indented);
                            paramsObj = JObject.Parse(json);
                        }
                        catch (Exception ex)
                        {
                            err = ErrorText(ex);
                        }
                        var entry = O(
                            ("path", key), ("assetPath", pkg.Name), ("name", mi.Name), ("class", primaryClass),
                            ("params", paramsObj));
                        res.Materials.Add(entry);
                        res.MaterialWork.Add(new MaterialWork { Path = key, ClassName = primaryClass, Params = paramsObj, Error = err });
                    }
                    else if (primaryClass == "MaterialFunction")
                    {
                        var entry = O(
                            ("path", key), ("assetPath", pkg.Name), ("name", primaryName), ("class", primaryClass),
                            ("params", (JToken)null));
                        res.Materials.Add(entry);
                        res.MaterialWork.Add(new MaterialWork { Path = key, ClassName = primaryClass, IsFunction = true });
                    }
                    else if (primaryClass == "BCS_FamAnimationDataAsset")
                    {
                        var fam = loaded.FirstOrDefault(e => e != null && e.ExportType == primaryClass && string.Equals(e.Name, primaryName, StringComparison.OrdinalIgnoreCase))
                                  ?? loaded.FirstOrDefault(e => e != null && e.ExportType == primaryClass);
                        if (fam == null) throw new InvalidOperationException("BCS_FamAnimationDataAsset export not found");
                        var famProp = fam.Properties?.FirstOrDefault(p => p.Name.Text == "FamAnimationData");
                        FInstancedStruct inst = null;
                        if (famProp?.Tag?.GenericValue is FScriptStruct fss) inst = fss.StructType as FInstancedStruct;
                        var sfb = inst?.NonConstStruct;
                        string kind = "unknown";
                        var data = new JObject();
                        if (sfb != null)
                        {
                            var props = sfb.Properties;
                            bool hasFlip = props.Any(p => p.Name.Text == "FlipbookFront");
                            bool hasMovie = props.Any(p => p.Name.Text == "MediaSource");
                            if (hasFlip)
                            {
                                kind = "flipbookPair";
                                data["flipbookFront"] = SoftPath(props, "FlipbookFront");
                                data["flipbookBack"] = SoftPath(props, "FlipbookBack");
                                data["looping"] = BoolProp(props, "bLooping");
                                data["keepLoaded"] = BoolProp(props, "bKeepLoaded");
                            }
                            else if (hasMovie)
                            {
                                kind = "comicMovie";
                                var ms = ResolveObj(props, "MediaSource");
                                data["mediaSource"] = ms.name;
                                data["mediaSourceClass"] = ms.cls;
                                data["mediaSourcePackage"] = ms.pkg;
                                data["reopenOnReplay"] = BoolProp(props, "bReopenOnReplay");
                            }
                            data["propertyNames"] = new JArray(props.Select(p => new JValue(p.Name.Text)));
                        }
                        var entry = O(
                            ("path", key), ("assetPath", pkg.Name), ("name", fam.Name), ("class", primaryClass),
                            ("kind", kind), ("data", data));
                        res.FamAnimations.Add(entry);
                    }
                }
                catch (Exception ex)
                {
                    res.MetadataErrors[key] = ErrorText(ex);
                    var entry = O(("path", key), ("name", primaryName), ("class", primaryClass), ("metadataError", ErrorText(ex)));
                    AddMinimal(res, primaryClass, entry);
                }
            }
            catch (Exception ex)
            {
                res.ParseFailures++;
                if (res.Errors.Count < 50) res.Errors.Add(O(("path", key), ("error", ErrorText(ex))));
            }
            if (scanCounter % 500 == 0) Console.WriteLine($"[e05] scan {scanCounter}/{uassets.Count}");
        }

        note = $"files={res.TotalFiles} uassets={res.UassetTotal} game={res.PackagesGame} engine={res.PackagesEngine} other={res.PackagesOther} " +
               $"parseFailures={res.ParseFailures} meshes={res.StaticMeshes.Count} flipbooks={res.Flipbooks.Count} sprites={res.Sprites.Count} " +
               $"materials={res.Materials.Count} famAnim={res.FamAnimations.Count} tris={metadataTris} verts={metadataVerts}";
        return res;
    }

    private static void AddMinimal(ScanResult res, string cls, JObject entry)
    {
        switch (cls)
        {
            case "StaticMesh": res.StaticMeshes.Add(entry); break;
            case "PaperFlipbook": res.Flipbooks.Add(entry); break;
            case "PaperSprite": res.Sprites.Add(entry); break;
            case "Material":
            case "MaterialInstanceConstant":
            case "MaterialFunction": res.Materials.Add(entry); break;
            case "BCS_FamAnimationDataAsset": res.FamAnimations.Add(entry); break;
        }
    }

    private static async Task ExtractAll(ScanResult scan, Options opt)
    {
        string cacheRoot = opt.OutRoot;
        // 1. Static meshes -> GLB (with materials/textures emitted alongside).
        int total = scan.MeshWork.Count;
        int taken = opt.Sample > 0 ? Math.Min(opt.Sample, total) : total;
        var sw = Stopwatch.StartNew();
        for (int i = 0; i < taken; i++)
        {
            var w = scan.MeshWork[i];
            var opts = new ExportOptions(meshFormat: EMeshFormat.Gltf2, exportMaterials: true,
                textureFormat: ETextureFormat.Png, animatedTextureFormat: EAnimatedTextureFormat.Webp);
            var conv = await RunExport(w.Mesh, Path.Combine(cacheRoot, "meshes", "gltf"), opts, ".glb", "gltf2", cacheRoot);
            scan.MeshConv[w.Path] = conv;
            if (!string.Equals((string)conv["status"], "converted", StringComparison.Ordinal))
                Console.WriteLine($"[e05] MESH FAIL {w.Path}: {conv["error"]}");
            if ((i + 1) % 10 == 0 || i + 1 == taken)
                Console.WriteLine($"[e05] meshes {i + 1}/{taken} elapsed={sw.Elapsed.TotalSeconds:F1}s");
        }

        // 2. Paper flipbooks -> animated WebP.
        total = scan.FlipbookWork.Count;
        taken = opt.Sample > 0 ? Math.Min(opt.Sample, total) : total;
        sw.Restart();
        for (int i = 0; i < taken; i++)
        {
            var w = scan.FlipbookWork[i];
            var opts = new ExportOptions(exportMaterials: false, textureFormat: ETextureFormat.Png,
                animatedTextureFormat: EAnimatedTextureFormat.Webp);
            var conv = await RunExport(w.Flipbook, Path.Combine(cacheRoot, "flipbooks"), opts, ".webp", "animated-webp", cacheRoot);
            scan.FlipbookConv[w.Path] = conv;
            if (!string.Equals((string)conv["status"], "converted", StringComparison.Ordinal))
                Console.WriteLine($"[e05] FLIPBOOK FAIL {w.Path}: {conv["error"]}");
            if ((i + 1) % 5 == 0 || i + 1 == taken)
                Console.WriteLine($"[e05] flipbooks {i + 1}/{taken} elapsed={sw.Elapsed.TotalSeconds:F1}s");
        }

        // 3. Materials -> JSON params (Material / MaterialInstanceConstant; MaterialFunction is not applicable).
        sw.Restart();
        int matTaken = opt.Sample > 0 ? Math.Min(opt.Sample, scan.MaterialWork.Count) : scan.MaterialWork.Count;
        for (int i = 0; i < scan.MaterialWork.Count; i++)
        {
            var w = scan.MaterialWork[i];
            if (w.IsFunction)
            {
                scan.MaterialConv[w.Path] = Conversion("not_applicable", null, null, 0, null, null);
                continue;
            }
            if (i >= matTaken) continue;
            scan.MaterialConv[w.Path] = WriteMaterial(w, cacheRoot);
        }
        Console.WriteLine($"[e05] materials written elapsed={sw.Elapsed.TotalSeconds:F1}s");

        // 4. Alternate format samples (USD / ActorX / UEFormat). FBX is not supported by CUE4Parse-Conversion.
        sw.Restart();
        scan.Samples = await ExtractSamples(scan, opt);
        foreach (var s in scan.Samples)
        {
            var c = (JObject)s["conversion"];
            Console.WriteLine($"[e05] sample {s["asset"]} {s["format"]}: {c["status"]} bytes={c["bytes"]} err={c["error"]}");
        }
        Console.WriteLine($"[e05] samples done elapsed={sw.Elapsed.TotalSeconds:F1}s");
    }

    private static async Task<List<JObject>> ExtractSamples(ScanResult scan, Options opt)
    {
        var samples = new List<JObject>();
        var byName = new Dictionary<string, UStaticMesh>(StringComparer.OrdinalIgnoreCase);
        foreach (var w in scan.MeshWork)
        {
            string n = w.Mesh.Name;
            if (!string.IsNullOrEmpty(n) && !byName.ContainsKey(n)) byName[n] = w.Mesh;
        }
        async Task Add(string assetName, EMeshFormat fmt, string subdir, string formatName, string ext, bool mats)
        {
            if (!byName.TryGetValue(assetName, out var mesh))
            {
                samples.Add(O(("asset", assetName), ("format", formatName),
                    ("conversion", Conversion("failed", formatName, null, 0, null, "asset not found during scan"))));
                return;
            }
            var eo = new ExportOptions(meshFormat: fmt, exportMaterials: mats,
                textureFormat: ETextureFormat.Png, animatedTextureFormat: EAnimatedTextureFormat.Webp);
            var conv = await RunExport(mesh, Path.Combine(opt.OutRoot, subdir), eo, ext, formatName, opt.OutRoot);
            samples.Add(O(("asset", assetName), ("format", formatName), ("conversion", conv)));
        }
        await Add("SM_Mirror01", EMeshFormat.USD, "samples/usd", "usd", ".usda", true);
        await Add("SM_Cauldron2", EMeshFormat.USD, "samples/usd", "usd", ".usda", true);
        await Add("SM_Mirror01", EMeshFormat.ActorX, "samples/actorx", "actorx", ".pskx", false);
        await Add("SM_Mirror01", EMeshFormat.UEFormat, "samples/ueformat", "ueformat", ".uemodel", false);
        return samples;
    }

    private static JObject WriteMaterial(MaterialWork w, string cacheRoot)
    {
        if (w.Params == null)
            return Conversion("failed", "material-params-json", null, 0, null, w.Error ?? "parameter extraction returned null");
        string rel = "materials/" + w.Path.Substring(0, w.Path.Length - ".uasset".Length) + ".json";
        string full = Path.Combine(cacheRoot, rel.Replace('/', Path.DirectorySeparatorChar));
        Directory.CreateDirectory(Path.GetDirectoryName(full));
        string text = w.Params.ToString(Formatting.Indented);
        File.WriteAllText(full, text, new UTF8Encoding(false));
        return Conversion("converted", "material-params-json", rel, new FileInfo(full).Length, HashFile(full), null);
    }

    private static async Task<JObject> RunExport(UObject obj, string baseDir, ExportOptions opts, string primaryExt, string formatName, string cacheRoot)
    {
        var files = new List<string>();
        var warnings = new List<string>();
        try
        {
            var session = new ExportSession { MaxDegreeOfParallelism = 1 };
            session.Add(obj);
            var results = await session.RunAsync(baseDir, opts);
            foreach (var r in results)
            {
                if (r.DiskFilePaths != null)
                {
                    foreach (var f in r.DiskFilePaths)
                    {
                        if (!string.IsNullOrEmpty(f) && File.Exists(f)) files.Add(Path.GetFullPath(f));
                    }
                }
                if (!r.Success)
                {
                    string msg = r.Error != null ? ErrorText(r.Error) : "export failed for " + r.ObjectPath;
                    if (!warnings.Contains(msg)) warnings.Add(msg);
                }
            }
        }
        catch (Exception ex)
        {
            warnings.Add(ErrorText(ex));
        }
        files = files.Distinct(StringComparer.OrdinalIgnoreCase).OrderBy(f => f, StringComparer.Ordinal).ToList();
        var candidates = files.Where(f => f.EndsWith(primaryExt, StringComparison.OrdinalIgnoreCase)).ToList();
        string primary = null;
        string objName = null;
        try { objName = obj.Name; } catch { }
        if (!string.IsNullOrEmpty(objName))
        {
            primary = candidates.FirstOrDefault(f =>
                string.Equals(Path.GetFileNameWithoutExtension(f), objName, StringComparison.OrdinalIgnoreCase));
        }
        if (primary == null) primary = candidates.FirstOrDefault();
        bool ok = primary != null && new FileInfo(primary).Length > 0;
        if (!ok && warnings.Count == 0) warnings.Add("expected output missing: *" + primaryExt);
        var aux = new JArray();
        foreach (var f in files)
        {
            if (string.Equals(f, primary, StringComparison.OrdinalIgnoreCase)) continue;
            aux.Add(O(("path", RelPath(cacheRoot, f)), ("bytes", new FileInfo(f).Length), ("sha256", HashFile(f))));
        }
        return O(
            ("status", ok ? "converted" : "failed"),
            ("format", formatName),
            ("output", ok ? RelPath(cacheRoot, primary) : null),
            ("bytes", ok ? new FileInfo(primary).Length : 0L),
            ("sha256", ok ? HashFile(primary) : null),
            ("error", ok ? null : warnings[0]),
            ("auxiliary", aux),
            ("warnings", new JArray(warnings.Select(x => new JValue(x)))));
    }

    private static JObject Conversion(string status, string format, string output, long bytes, string sha256, string error = null)
    {
        return O(
            ("status", status),
            ("format", format),
            ("output", output),
            ("bytes", bytes),
            ("sha256", sha256),
            ("error", error));
    }

    private static JObject CompactConversion(JObject full)
    {
        if (full == null) return Conversion("not_attempted", null, null, 0, null, null);
        var c = Conversion(
            (string)full["status"] ?? "failed",
            (string)full["format"],
            (string)full["output"],
            full["bytes"] != null ? (long)full["bytes"] : 0L,
            (string)full["sha256"],
            (string)full["error"]);
        return c;
    }

    private static JObject ConversionFor(ScanResult scan, Dictionary<string, JObject> map, string path, string defaultFormat)
    {
        if (scan.MetadataErrors.TryGetValue(path, out var metaErr))
            return Conversion("failed", defaultFormat, null, 0, null, metaErr);
        if (map != null && map.TryGetValue(path, out var conv) && conv != null)
            return CompactConversion(conv);
        return Conversion("not_attempted", defaultFormat, null, 0, null, null);
    }

    private static void WriteManifest(Options opt, ScanResult scan, string usmapSha, string oodleSha)
    {
        JArray Entries(List<JObject> assetList, Dictionary<string, JObject> conv, string defaultFormat)
        {
            var arr = new JArray();
            foreach (var a in assetList)
            {
                string path = (string)a["path"];
                JObject c = conv.TryGetValue(path, out var full) && full != null ? full : ConversionFor(scan, null, path, defaultFormat);
                arr.Add(O(("path", path), ("conversion", c)));
            }
            return arr;
        }
        var manifest = O(
            ("schema", ManifestSchema),
            ("generator", GeneratorInfo(opt, usmapSha, oodleSha)),
            ("assets", O(
                ("staticMeshes", Entries(scan.StaticMeshes, scan.MeshConv, "gltf2")),
                ("paperFlipbooks", Entries(scan.Flipbooks, scan.FlipbookConv, "animated-webp")),
                ("materials", Entries(scan.Materials, scan.MaterialConv, "material-params-json")))),
            ("samples", new JArray(scan.Samples)),
            ("fbxSupport", O(
                ("supported", false),
                ("reason", "CUE4Parse-Conversion 1.2.2.202612 EMeshFormat has no FBX writer (only ActorX, Gltf2, Alembic, UEFormat, USD); no Blender/assimp/FBX SDK on host"))));
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(opt.ManifestPath)));
        File.WriteAllText(opt.ManifestPath, Serialize(manifest) + "\n", new UTF8Encoding(false));
        Console.WriteLine($"[e05] manifest written: {opt.ManifestPath} ({new FileInfo(opt.ManifestPath).Length} bytes)");
    }

    private static void LoadManifestConversions(string manifestPath, ScanResult scan)
    {
        if (!File.Exists(manifestPath)) return;
        var m = JObject.Parse(File.ReadAllText(manifestPath));
        void Load(string arrName, Dictionary<string, JObject> dest)
        {
            if (m["assets"]?[arrName] is JArray arr)
            {
                foreach (var it in arr)
                {
                    string p = (string)it["path"];
                    if (!string.IsNullOrEmpty(p) && it["conversion"] is JObject c) dest[p] = c;
                }
            }
        }
        Load("staticMeshes", scan.MeshConv);
        Load("paperFlipbooks", scan.FlipbookConv);
        Load("materials", scan.MaterialConv);
        if (m["samples"] is JArray samples) scan.Samples = samples.Cast<JObject>().ToList();
        Console.WriteLine($"[e05] merged conversion status from manifest: meshes={scan.MeshConv.Count} flipbooks={scan.FlipbookConv.Count} materials={scan.MaterialConv.Count}");
    }

    private static JObject GeneratorInfo(Options opt, string usmapSha, string oodleSha)
    {
        return O(
            ("tool", "tools/e05_models/src/ModelProbe.csproj"),
            ("cue4parse", Cue4ParseVersion),
            ("game", Eg),
            ("usmapSha256", usmapSha),
            ("oodleSha256", oodleSha));
    }

    private static JObject BuildInventory(ScanResult scan, string usmapSha, string oodleSha)
    {
        long totalTris = 0, totalVerts = 0, totalRawLods = 0;
        int naniteMeshes = 0;
        foreach (var e in scan.StaticMeshes)
        {
            totalTris += e.Value<long>("triangles");
            totalVerts += e.Value<long>("vertices");
            totalRawLods += e.Value<long>("rawLods");
            if (e.Value<bool?>("nanite") == true) naniteMeshes++;
        }
        long totalFrames = 0, totalKeyFrames = 0;
        int totalSpritesInFlipbooks = 0;
        var fpsValues = new SortedSet<double>();
        foreach (var e in scan.Flipbooks)
        {
            totalFrames += e.Value<long>("frames");
            totalKeyFrames += e.Value<long>("keyFrameCount");
            totalSpritesInFlipbooks += e.Value<int>("spriteCount");
            double fps = e.Value<double>("fps");
            fpsValues.Add(fps);
        }
        long distinctSpritesUsed = new HashSet<string>(StringComparer.Ordinal).Count;
        var usedSprites = new HashSet<string>(StringComparer.Ordinal);
        foreach (var e in scan.Flipbooks)
        {
            if (e["sprites"] is JArray arr)
                foreach (var s in arr) usedSprites.Add((string)s);
        }
        distinctSpritesUsed = usedSprites.Count;

        int matCount = 0, micCount = 0, matFnCount = 0, matParamsOk = 0;
        foreach (var e in scan.Materials)
        {
            string cls = (string)e["class"];
            if (cls == "Material") matCount++;
            else if (cls == "MaterialInstanceConstant") micCount++;
            else if (cls == "MaterialFunction") matFnCount++;
            if (e["params"] is JObject) matParamsOk++;
        }
        int famFlip = 0, famMovie = 0, famUnknown = 0;
        foreach (var e in scan.FamAnimations)
        {
            string k = (string)e["kind"];
            if (k == "flipbookPair") famFlip++;
            else if (k == "comicMovie") famMovie++;
            else famUnknown++;
        }

        JArray AssetArray(List<JObject> list, string defaultFormat, Dictionary<string, JObject> conv)
        {
            var arr = new JArray();
            foreach (var e in list)
            {
                var copy = (JObject)e.DeepClone();
                string path = (string)copy["path"];
                copy["conversion"] = ConversionFor(scan, conv, path, defaultFormat);
                arr.Add(copy);
            }
            return arr;
        }

        var assets = O(
            ("staticMeshes", AssetArray(scan.StaticMeshes, "gltf2", scan.MeshConv)),
            ("paperFlipbooks", AssetArray(scan.Flipbooks, "animated-webp", scan.FlipbookConv)),
            ("paperSprites", AssetArray(scan.Sprites, null, null)),
            ("materials", AssetArray(scan.Materials, "material-params-json", scan.MaterialConv)),
            ("famAnimationDataAssets", AssetArray(scan.FamAnimations, null, null)));

        // Sprite entries get no conversion object (metadata only, not exported individually).
        foreach (var e in (JArray)assets["paperSprites"]) ((JObject)e).Remove("conversion");
        foreach (var e in (JArray)assets["famAnimationDataAssets"]) ((JObject)e).Remove("conversion");

        var summary = O(
            ("totalIoStoreFiles", scan.TotalFiles),
            ("uassetPackages", scan.UassetTotal),
            ("packagesGame", scan.PackagesGame),
            ("packagesEngine", scan.PackagesEngine),
            ("packagesOther", scan.PackagesOther),
            ("parseFailures", scan.ParseFailures),
            ("errors", scan.Errors),
            ("primaryClassCountsGame", SortedObject(scan.PrimaryGame)),
            ("primaryClassCountsEngine", SortedObject(scan.PrimaryEngine)),
            ("animationClassAuditAllPackages", SortedObject(scan.AuditCounts)),
            ("counts", O(
                ("staticMeshes", scan.StaticMeshes.Count),
                ("paperFlipbooks", scan.Flipbooks.Count),
                ("paperSprites", scan.Sprites.Count),
                ("materials", matCount),
                ("materialInstanceConstants", micCount),
                ("materialFunctions", matFnCount),
                ("materialParamsExtracted", matParamsOk),
                ("famAnimationDataAssets", scan.FamAnimations.Count),
                ("famAnimationFlipbookPairs", famFlip),
                ("famAnimationComicMovies", famMovie),
                ("famAnimationUnknown", famUnknown))),
            ("staticMeshStats", O(
                ("lod0Triangles", totalTris),
                ("lod0Vertices", totalVerts),
                ("rawLods", totalRawLods),
                ("naniteMeshes", naniteMeshes))),
            ("flipbookStats", O(
                ("frames", totalFrames),
                ("keyFrames", totalKeyFrames),
                ("spritesReferencedDistinct", distinctSpritesUsed),
                ("spriteReferencesTotal", totalSpritesInFlipbooks),
                ("fpsValues", new JArray(fpsValues.Select(v => (object)v))))),
            ("conversion", O(
                ("meshes", ConvStats(scan.StaticMeshes, scan.MeshConv, "gltf2")),
                ("flipbooks", ConvStats(scan.Flipbooks, scan.FlipbookConv, "animated-webp")),
                ("materials", ConvStats(scan.Materials, scan.MaterialConv, "material-params-json")))));

        return O(
            ("schema", InventorySchema),
            ("generator", GeneratorInfo(null, usmapSha, oodleSha)),
            ("summary", summary),
            ("assets", assets));
    }

    private static JObject ConvStats(List<JObject> entries, Dictionary<string, JObject> conv, string defaultFormat)
    {
        int converted = 0, failed = 0, notApplicable = 0, notAttempted = 0;
        long bytes = 0;
        foreach (var e in entries)
        {
            string path = (string)e["path"];
            string status;
            if (conv != null && conv.TryGetValue(path, out var full) && full != null)
            {
                status = (string)full["status"] ?? "failed";
                if (status == "converted") bytes += full.Value<long?>("bytes") ?? 0;
            }
            else
            {
                status = "not_attempted";
            }
            switch (status)
            {
                case "converted": converted++; break;
                case "failed": failed++; break;
                case "not_applicable": notApplicable++; break;
                default: notAttempted++; break;
            }
        }
        return O(
            ("total", entries.Count),
            ("converted", converted),
            ("failed", failed),
            ("notApplicable", notApplicable),
            ("notAttempted", notAttempted),
            ("totalOutputBytes", bytes));
    }

    private static void PrintConversionSummary(ScanResult scan)
    {
        Console.WriteLine($"[e05] conversions: meshes={scan.MeshConv.Count} flipbooks={scan.FlipbookConv.Count} materials={scan.MaterialConv.Count} samples={scan.Samples.Count}");
        int meshOk = scan.MeshConv.Values.Count(c => (string)c["status"] == "converted");
        int fbOk = scan.FlipbookConv.Values.Count(c => (string)c["status"] == "converted");
        int matOk = scan.MaterialConv.Values.Count(c => (string)c["status"] == "converted");
        Console.WriteLine($"[e05] converted: meshes={meshOk} flipbooks={fbOk} materials={matOk}");
    }

    private static JObject SortedObject(SortedDictionary<string, int> d)
    {
        var o = new JObject();
        foreach (var kv in d) o[kv.Key] = kv.Value;
        return o;
    }

    private static JToken SoftPath(List<FPropertyTag> props, string name)
    {
        var p = props.FirstOrDefault(x => x.Name.Text == name);
        var v = p?.Tag?.GenericValue;
        if (v is FSoftObjectPath sp) return new JValue(sp.AssetPathName.Text + (string.IsNullOrEmpty(sp.SubPathString) ? "" : ":" + sp.SubPathString));
        if (v is string s) return new JValue(s);
        return JValue.CreateNull();
    }

    private static JToken BoolProp(List<FPropertyTag> props, string name)
    {
        var p = props.FirstOrDefault(x => x.Name.Text == name);
        if (p?.Tag?.GenericValue is bool b) return new JValue(b);
        return JValue.CreateNull();
    }

    private static (string name, string cls, string pkg) ResolveObj(List<FPropertyTag> props, string name)
    {
        var p = props.FirstOrDefault(x => x.Name.Text == name);
        if (p?.Tag?.GenericValue is FPackageIndex pi)
        {
            var ro = pi.ResolvedObject;
            return (ro?.Name.Text, ro?.Class?.Name.Text, ro?.Package?.Name);
        }
        return (null, null, null);
    }

    private static void Inc(SortedDictionary<string, int> d, string key)
    {
        d.TryGetValue(key, out int v);
        d[key] = v + 1;
    }

    private static string Serialize(JToken token)
    {
        return token.ToString(Formatting.Indented);
    }

    private static JObject O(params (string Key, object Value)[] props)
    {
        var o = new JObject();
        foreach (var (k, v) in props)
        {
            o[k] = v == null ? JValue.CreateNull() : (v is JToken t ? t : JToken.FromObject(v));
        }
        return o;
    }

    private static string RelPath(string root, string full)
    {
        return Path.GetRelativePath(root, full).Replace('\\', '/');
    }

    private static double Round(double v)
    {
        return Math.Round(v, 4);
    }

    private static JArray Vec2(double x, double y)
    {
        return new JArray(Round(x), Round(y));
    }

    private static JArray Vec3(double x, double y, double z)
    {
        return new JArray(Round(x), Round(y), Round(z));
    }

    private static string FirstLine(string s)
    {
        if (string.IsNullOrEmpty(s)) return "";
        int i = s.IndexOfAny(new[] { '\r', '\n' });
        if (i >= 0) s = s.Substring(0, i);
        if (s.Length > 300) s = s.Substring(0, 300);
        return s.Trim();
    }

    private static string ErrorText(Exception ex)
    {
        return ex.GetType().Name + ": " + FirstLine(ex.Message);
    }

    private static string HashFile(string path)
    {
        using var sha = SHA256.Create();
        using var fs = File.OpenRead(path);
        byte[] hash = sha.ComputeHash(fs);
        var sb = new StringBuilder(hash.Length * 2);
        foreach (byte b in hash) sb.Append(b.ToString("x2", CultureInfo.InvariantCulture));
        return sb.ToString();
    }
}
