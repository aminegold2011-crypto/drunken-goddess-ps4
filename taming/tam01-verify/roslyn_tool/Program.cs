// Deterministic Roslyn compile-check for the Taming Unity export (tam01-verify).
// Reads source files from --sources and metadata references from --refs dirs,
// prints a JSON summary with error/warning counts per file and per diagnostic id.
// No project/bin output is committed; run with:
//   dotnet run --project taming/tam01-verify/roslyn_tool -c Release -- \
//     --label Assembly-CSharp --sources <dir> --refs <GameAssemblies> \
//     --exclude-ref Assembly-CSharp.dll --out <summary.json> --full-out <full.json>
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

var opts = new Dictionary<string, List<string>>(StringComparer.Ordinal);
for (int i = 0; i < args.Length; i++)
{
    string a = args[i];
    if (!a.StartsWith("--")) continue;
    string value = (i + 1 < args.Length && !args[i + 1].StartsWith("--")) ? args[++i] : "1";
    if (!opts.TryGetValue(a, out var list)) { list = new List<string>(); opts[a] = list; }
    list.Add(value);
}
string One(string key, string fallback = "")
    => opts.TryGetValue(key, out var v) && v.Count > 0 ? v[^1] : fallback;
string[] Many(string key)
    => opts.TryGetValue(key, out var v) ? v.ToArray() : Array.Empty<string>();

string label = One("--label", "Assembly");
string sources = One("--sources");
string[] refDirs = Many("--refs").SelectMany(v => v.Split(';', StringSplitOptions.RemoveEmptyEntries)).ToArray();
var excluded = new HashSet<string>(Many("--exclude-ref").SelectMany(v => v.Split(',', StringSplitOptions.RemoveEmptyEntries)).Select(s => s.Trim()), StringComparer.OrdinalIgnoreCase);
string definesRaw = One("--defines", "");
string outPath = One("--out");
string fullOutPath = One("--full-out");
int maxPerId = int.TryParse(One("--max-per-id", "5"), out int m) ? m : 5;
var detailIds = new HashSet<string>(Many("--detail-id"), StringComparer.Ordinal);

if (string.IsNullOrEmpty(sources) || refDirs.Length == 0 || string.IsNullOrEmpty(outPath))
{
    Console.Error.WriteLine("usage: RoslynCheck --label <name> --sources <dir> --refs <dir[;dir]> --out <json> [--full-out <json>] [--exclude-ref a.dll,b.dll] [--defines A;B]");
    return 2;
}
if (!Directory.Exists(sources)) { Console.Error.WriteLine("sources dir not found: " + sources); return 2; }

var refFiles = new List<string>();
foreach (var dir in refDirs)
{
    if (!Directory.Exists(dir)) { Console.Error.WriteLine("refs dir not found: " + dir); return 2; }
    refFiles.AddRange(Directory.EnumerateFiles(dir, "*.dll", SearchOption.TopDirectoryOnly).OrderBy(p => p, StringComparer.Ordinal));
}
var refs = new List<MetadataReference>();
var skippedRefs = new List<string>();
var usedRefNames = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
foreach (var dll in refFiles)
{
    string name = Path.GetFileName(dll);
    if (excluded.Contains(name)) continue;
    if (!usedRefNames.Add(name)) continue; // first dir wins
    try { refs.Add(MetadataReference.CreateFromFile(dll)); }
    catch (Exception ex) { skippedRefs.Add(name + ": " + ex.Message); }
}

string[] defines = definesRaw.Split(';', StringSplitOptions.RemoveEmptyEntries);
var parseOpts = new CSharpParseOptions(LanguageVersion.Preview, DocumentationMode.None, preprocessorSymbols: defines);
var sourceFiles = Directory.EnumerateFiles(sources, "*.cs", SearchOption.AllDirectories)
    .OrderBy(p => p, StringComparer.Ordinal).ToList();
var trees = new List<SyntaxTree>();
foreach (var f in sourceFiles)
    trees.Add(CSharpSyntaxTree.ParseText(File.ReadAllText(f), parseOpts, path: f));

var compOpts = new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary,
    allowUnsafe: true, nullableContextOptions: NullableContextOptions.Disable,
    optimizationLevel: OptimizationLevel.Debug, warningLevel: 4, deterministic: true);
var comp = CSharpCompilation.Create(label, trees, refs, compOpts);
bool emitSuccess;
using (var ms = new MemoryStream())
{
    var emit = comp.Emit(ms);
    emitSuccess = emit.Success;
}

var diags = comp.GetDiagnostics()
    .OrderBy(d => d.Location.GetMappedLineSpan().Path, StringComparer.Ordinal)
    .ThenBy(d => d.Location.GetMappedLineSpan().StartLinePosition.Line)
    .ThenBy(d => d.Location.GetMappedLineSpan().StartLinePosition.Character)
    .ThenBy(d => d.Id, StringComparer.Ordinal)
    .ToList();

static string RelFile(Diagnostic d, string srcDir)
{
    var span = d.Location.GetMappedLineSpan();
    if (string.IsNullOrEmpty(span.Path)) return "<no-file>";
    return Path.GetRelativePath(srcDir, span.Path).Replace('\\', '/');
}

var errors = diags.Where(d => d.Severity == DiagnosticSeverity.Error).ToList();
var warnings = diags.Where(d => d.Severity == DiagnosticSeverity.Warning).ToList();

var perFile = new SortedDictionary<string, Dictionary<string, object>>(StringComparer.Ordinal);
foreach (var d in errors)
{
    string f = RelFile(d, sources);
    if (!perFile.TryGetValue(f, out var row))
    {
        row = new Dictionary<string, object>();
        perFile[f] = row;
    }
    if (!row.TryGetValue("by_id", out var bid) || bid is not SortedDictionary<string, int> idMap)
    {
        idMap = new SortedDictionary<string, int>(StringComparer.Ordinal);
        row["by_id"] = idMap;
        row["errors"] = 0;
    }
    var map = (SortedDictionary<string, int>)row["by_id"]!;
    map[d.Id] = map.TryGetValue(d.Id, out int c) ? c + 1 : 1;
    row["errors"] = (int)row["errors"]! + 1;
}
var warningsPerFile = new SortedDictionary<string, int>(StringComparer.Ordinal);
foreach (var d in warnings)
{
    string f = RelFile(d, sources);
    warningsPerFile[f] = warningsPerFile.TryGetValue(f, out int c) ? c + 1 : 1;
}

var byId = errors.GroupBy(d => d.Id).OrderByDescending(g => g.Count()).ThenBy(g => g.Key, StringComparer.Ordinal)
    .ToDictionary(g => g.Key, g => g.Count());
var warnById = warnings.GroupBy(d => d.Id).OrderByDescending(g => g.Count()).ThenBy(g => g.Key, StringComparer.Ordinal)
    .ToDictionary(g => g.Key, g => g.Count());
var samples = new SortedDictionary<string, List<object>>(StringComparer.Ordinal);
foreach (var g in errors.GroupBy(d => d.Id).OrderBy(g => g.Key, StringComparer.Ordinal))
{
    var list = new List<object>();
    foreach (var d in g.Take(maxPerId))
    {
        var span = d.Location.GetMappedLineSpan();
        list.Add(new
        {
            file = RelFile(d, sources),
            line = span.StartLinePosition.Line + 1,
            col = span.StartLinePosition.Character + 1,
            message = d.GetMessage(),
        });
    }
    samples[g.Key] = list;
}

var detailMessages = new SortedDictionary<string, List<object>>(StringComparer.Ordinal);
foreach (var id in detailIds)
{
    var list = new List<object>();
    foreach (var d in errors.Where(x => x.Id == id))
    {
        var span = d.Location.GetMappedLineSpan();
        list.Add(new
        {
            file = RelFile(d, sources),
            line = span.StartLinePosition.Line + 1,
            col = span.StartLinePosition.Character + 1,
            message = d.GetMessage(),
        });
    }
    detailMessages[id] = list;
}

var summary = new
{
    label,
    sources_dir = sources,
    refs_dirs = refDirs,
    excluded_refs = excluded.OrderBy(x => x, StringComparer.Ordinal).ToArray(),
    refs = refs.Count,
    skipped_refs = skippedRefs,
    defines = definesRaw,
    lang_version = "Preview",
    files = trees.Count,
    emit_success = emitSuccess,
    errors_total = errors.Count,
    error_files = perFile.Count,
    by_id = byId,
    by_id_samples = samples,
    detail_messages = detailMessages,
    per_file = perFile,
    warnings_total = warnings.Count,
    warnings_by_id = warnById,
    warnings_per_file = warningsPerFile,
};

var jsonOpts = new JsonSerializerOptions { WriteIndented = true };
Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outPath))!);
File.WriteAllText(outPath, JsonSerializer.Serialize(summary, jsonOpts));

if (!string.IsNullOrEmpty(fullOutPath))
{
    var full = errors.Select(d =>
    {
        var span = d.Location.GetMappedLineSpan();
        return new
        {
            id = d.Id,
            file = RelFile(d, sources),
            line = span.StartLinePosition.Line + 1,
            col = span.StartLinePosition.Character + 1,
            message = d.GetMessage(),
        };
    }).ToList();
    Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(fullOutPath))!);
    File.WriteAllText(fullOutPath, JsonSerializer.Serialize(full, jsonOpts));
}

Console.WriteLine($"{label}: files={trees.Count} refs={refs.Count} emit_success={emitSuccess} errors={errors.Count} error_files={perFile.Count} warnings={warnings.Count}");
foreach (var kv in byId.Take(10)) Console.WriteLine($"  {kv.Key} x{kv.Value}");
return 0;
