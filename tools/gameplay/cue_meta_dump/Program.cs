using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;
using System.Text.Json;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4.Versions;
using CUE4Parse.MappingsProvider;
using CUE4Parse.UE4.IO;
using CUE4Parse.UE4.Assets;
using Serilog;

class EmptyMappings : ITypeMappingsProvider {
  private readonly TypeMappings _m = new TypeMappings();
  public TypeMappings MappingsForGame => _m;
  public void Load(string path, StringComparer comparer = null) {}
  public void Load(byte[] bytes, StringComparer comparer = null) {}
  public void Reload() {}
}

class Program {
  static string Fld(object o, string name) {
    if (o == null) return null;
    var t = o.GetType();
    var f = t.GetField(name, BindingFlags.Public|BindingFlags.Instance);
    if (f != null) { var v = f.GetValue(o); return v?.ToString(); }
    var p = t.GetProperty(name, BindingFlags.Public|BindingFlags.Instance);
    if (p != null) { var v = p.GetValue(o); return v?.ToString(); }
    return null;
  }
  static object Resolve(IoPackage io, object idx) {
    try {
      var m = typeof(IoPackage).GetMethod("ResolveObjectIndex", new[]{ idx.GetType() });
      return m.Invoke(io, new[]{ idx });
    } catch (Exception e) { return "ERR:" + e.InnerException?.Message; }
  }
  static Dictionary<string,object> Info(object ro) {
    var d = new Dictionary<string,object>();
    if (ro == null) { d["kind"] = "null"; return d; }
    if (ro is string s) { d["kind"] = "err"; d["error"] = s; return d; }
    d["kind"] = ro.GetType().Name;
    foreach (var f in new[]{"Name","Package","Class","Outer","Super","ExportIndex","Object"}) {
      var v = Fld(ro, f);
      if (v != null) d[f.ToLowerInvariant()] = v;
    }
    return d;
  }
  static void Main(string[] args) {
    Log.Logger = new LoggerConfiguration().MinimumLevel.Fatal().CreateLogger();
    var provider = new DefaultFileProvider(args[0], SearchOption.TopDirectoryOnly, new VersionContainer(EGame.GAME_UE5_6), StringComparer.OrdinalIgnoreCase);
    provider.MappingsContainer = new EmptyMappings();
    provider.Initialize(); provider.Mount();
    var outPath = args[1];
    var patterns = File.ReadAllLines(args[2]).Select(l=>l.Trim()).Where(l=>l.Length>0).ToList();
    var results = new List<Dictionary<string,object>>();
    foreach (var key in provider.Files.Keys.OrderBy(k=>k)) {
      var baseName = Path.GetFileNameWithoutExtension(key);
      if (!patterns.Contains(baseName)) continue;
      var rec = new Dictionary<string,object>();
      rec["key"] = key;
      try {
        var pkg = provider.LoadPackage(key);
        var io = pkg as IoPackage;
        rec["package"] = pkg.Name;
        rec["flags"] = (uint)pkg.Summary.PackageFlags;
        rec["names"] = pkg.NameMap.Select(n=>n.Name).ToList();
        var imports = new List<Dictionary<string,object>>();
        if (io != null) {
          for (int i=0;i<io.ImportMap.Length;i++) {
            var imp = io.ImportMap[i];
            var ro = Resolve(io, imp);
            var d = Info(ro);
            d["index"] = i;
            d["type"] = imp.Type.ToString();
            d["value"] = "0x" + imp.Value.ToString("X16");
            imports.Add(d);
          }
        }
        rec["imports"] = imports;
        var exports = new List<Dictionary<string,object>>();
        if (io != null) {
          for (int i=0;i<io.ExportMap.Length;i++) {
            var ex = io.ExportMap[i];
            var d = new Dictionary<string,object>();
            d["index"] = i;
            d["name_index"] = ex.ObjectName.NameIndex;
            d["serial_offset"] = ex.CookedSerialOffset;
            d["serial_size"] = ex.CookedSerialSize;
            d["flags"] = (uint)ex.ObjectFlags;
            d["public_export_hash"] = "0x" + ex.PublicExportHash.ToString("X16");
            d["class_index"] = "0x" + ex.ClassIndex.TypeAndId.ToString("X16");
            d["outer_index"] = "0x" + ex.OuterIndex.TypeAndId.ToString("X16");
            d["super_index"] = "0x" + ex.SuperIndex.TypeAndId.ToString("X16");
            d["template_index"] = "0x" + ex.TemplateIndex.TypeAndId.ToString("X16");
            d["class"] = Info(Resolve(io, ex.ClassIndex));
            d["outer"] = Info(Resolve(io, ex.OuterIndex));
            d["super"] = Info(Resolve(io, ex.SuperIndex));
            d["template"] = Info(Resolve(io, ex.TemplateIndex));
            exports.Add(d);
          }
        }
        rec["exports"] = exports;
      } catch (Exception e) {
        rec["error"] = e.GetType().Name + ": " + e.Message;
      }
      results.Add(rec);
    }
    File.WriteAllText(outPath, JsonSerializer.Serialize(results, new JsonSerializerOptions{WriteIndented=true}));
    Console.WriteLine("packages=" + results.Count + " errors=" + results.Count(r=>r.ContainsKey("error")));
  }
}
