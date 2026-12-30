using System.Globalization;
using System.Text;
using System.Text.Json;
using CUE4Parse;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Kismet;
using CUE4Parse.UE4.Objects.Engine;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse.UE4.Versions;
using Serilog;

namespace UiKismetDump;

// Derived, deterministic cooked-Blueprint Kismet bytecode dumper for the
// UI/UMG dossier (task p44). Reads the original Windows cooked packages with
// CUE4Parse 1.2.2.202612 and emits human-readable pseudo-code per UFunction.
// No original game bytes are written into the repository.
internal static class Program
{
    private const string DefaultPaks = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks";
    private const string DefaultExe = @"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe";

    private static int Main(string[] args)
    {
        string paksDir = DefaultPaks;
        string exePath = DefaultExe;
        string mappingsPath = null;
        string outPath = Path.Combine("analysis", "rev", "ui_kismet_dump.json");
        var filters = new List<string>();
        string gameName = "GAME_UE5_8";
        bool allPackages = false;
        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i];
            string Next() => i + 1 < args.Length ? args[++i] : throw new ArgumentException($"Missing value for {a}");
            switch (a)
            {
                case "--paks": paksDir = Path.GetFullPath(Next()); break;
                case "--exe": exePath = Path.GetFullPath(Next()); break;
                case "--mappings": mappingsPath = Path.GetFullPath(Next()); break;
                case "--out": outPath = Path.GetFullPath(Next()); break;
                case "--game": gameName = Next(); break;
                case "--filter": filters.Add(Next()); break;
                case "--filter-file": filters.AddRange(File.ReadAllLines(Next()).Select(l => l.Trim()).Where(l => l.Length > 0 && !l.StartsWith("#"))); break;
                case "--all": allPackages = true; break;
                default: Console.Error.WriteLine($"Unknown argument: {a}"); return 2;
            }
        }
        if (!Enum.TryParse<EGame>(gameName, true, out var game))
        {
            Console.Error.WriteLine($"Unknown --game '{gameName}'");
            return 2;
        }
        if (!Directory.Exists(paksDir)) { Console.Error.WriteLine($"Paks directory not found: {paksDir}"); return 2; }
        Log.Logger = new LoggerConfiguration().MinimumLevel.Error().CreateLogger();
        CUE4ParseLog.UseLogger(Log.Logger);

        if (mappingsPath == null)
        {
            if (!File.Exists(exePath)) { Console.Error.WriteLine($"Shipping executable not found: {exePath}"); return 2; }
            mappingsPath = Path.Combine(Path.GetTempPath(), "dgps4_p44_ui_kismet.usmap");
            if (!UsmapGenerator.Generate(exePath, mappingsPath, EUsmapCompressionMethod.None) || !File.Exists(mappingsPath))
            {
                Console.Error.WriteLine("UsmapGenerator.Generate failed"); return 3;
            }
        }
        var provider = new DefaultFileProvider(paksDir, SearchOption.TopDirectoryOnly, new VersionContainer(game));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(mappingsPath);
        provider.ReadScriptData = true;
        provider.Initialize();
        provider.Mount();

        var keys = provider.Files.Keys
            .Where(k => { var e = Path.GetExtension(k).ToLowerInvariant(); return e == ".uasset" || e == ".umap"; })
            .OrderBy(k => k, StringComparer.Ordinal)
            .ToList();

        static string RelPath(string key)
        {
            const string cp = "PUKEY_GODDESS_SHOT_TRICK/Content/";
            const string pp = "PUKEY_GODDESS_SHOT_TRICK/";
            if (key.StartsWith(cp, StringComparison.Ordinal)) return key.Substring(cp.Length);
            if (key.StartsWith(pp, StringComparison.Ordinal)) return key.Substring(pp.Length);
            return key;
        }
        static string PackagePathFromRel(string rel)
        {
            var noExt = rel.EndsWith(".umap", StringComparison.OrdinalIgnoreCase) ? rel[..^5] : rel[..^7];
            var segs = noExt.Split('/');
            if (segs.Length >= 1 && (segs[0] == "Bacchus" || segs[0] == "_Fab")) return "/Game/" + noExt;
            if (segs.Length >= 2 && segs[0] == "Engine" && segs[1] == "Content") return "/Engine/" + string.Join('/', segs.Skip(2));
            return "/" + noExt;
        }
        static bool Matches(string rel, List<string> filters, bool all)
        {
            if (all) return true;
            if (filters.Count == 0) return rel.StartsWith("Bacchus/Art/UI/", StringComparison.Ordinal) || rel.Contains("/WB_");
            foreach (var f in filters)
            {
                if (f.StartsWith("re:", StringComparison.Ordinal)) { if (System.Text.RegularExpressions.Regex.IsMatch(rel, f[3..])) return true; }
                else if (rel.Contains(f, StringComparison.OrdinalIgnoreCase)) return true;
            }
            return false;
        }

        var packagesOut = new List<Dictionary<string, object>>();
        int scanned = 0, matched = 0, failed = 0, functionsTotal = 0, bytecodeFunctions = 0;
        foreach (var key in keys)
        {
            scanned++;
            var rel = RelPath(key);
            if (!Matches(rel, filters, allPackages)) continue;
            matched++;
            try
            {
                var pkg = provider.LoadPackage(key);
                var exports = pkg.GetExports().ToList();
                var functions = new List<Dictionary<string, object>>();
                var emptyFunctions = new List<string>();
                string generatedClass = null;
                foreach (var e in exports)
                {
                    if (e is UWidgetBlueprintGeneratedClass wc) generatedClass ??= wc.Name;
                }
                if (generatedClass == null)
                {
                    foreach (var e in exports)
                    {
                        var cn = e.Class?.Name.Text ?? e.ExportType;
                        if (cn == "WidgetBlueprintGeneratedClass" || cn == "BlueprintGeneratedClass") { generatedClass = e.Name; break; }
                    }
                }
                int exportIndex = 0;
                foreach (var e in exports)
                {
                    if (e is UFunction fn)
                    {
                        var bc = fn.ScriptBytecode;
                        if (bc == null || bc.Length == 0)
                        {
                            emptyFunctions.Add(e.Name);
                            exportIndex++;
                            continue;
                        }
                        var pseudo = new List<string>();
                        var calls = new List<string>();
                        var r = new RenderCtx();
                        for (int i = 0; i < bc.Length; i++)
                        {
                            var ex = bc[i];
                            if (ex == null) continue;
                            string s;
                            try { s = Render(ex, r); }
                            catch (Exception rex) { s = $"<render-error {ex.GetType().Name}: {rex.Message}>"; }
                            pseudo.Add("@" + ex.StatementIndex.ToString(CultureInfo.InvariantCulture) + ": " + s);
                        }
                        calls.AddRange(r.Calls);
                        calls.Sort(StringComparer.Ordinal);
                        var callsUnique = calls.Distinct(StringComparer.Ordinal).ToList();
                        string egf = null;
                        try { if (fn.EventGraphFunction != null && !fn.EventGraphFunction.IsNull) egf = fn.EventGraphFunction.Name; } catch { }
                        functions.Add(new Dictionary<string, object>
                        {
                            ["name"] = e.Name,
                            ["export_index"] = exportIndex,
                            ["flags"] = fn.FunctionFlags.ToString(),
                            ["event_graph_function"] = egf,
                            ["event_graph_call_offset"] = fn.EventGraphCallOffset,
                            ["bytecode_count"] = bc.Length,
                            ["calls"] = callsUnique,
                            ["pseudo"] = pseudo,
                        });
                        functionsTotal++;
                        bytecodeFunctions++;
                    }
                    exportIndex++;
                }
                if (functions.Count == 0 && emptyFunctions.Count == 0) continue;
                packagesOut.Add(new Dictionary<string, object>
                {
                    ["package"] = PackagePathFromRel(rel),
                    ["file"] = rel,
                    ["generated_class"] = generatedClass,
                    ["function_count"] = functions.Count,
                    ["empty_bytecode_functions"] = emptyFunctions,
                    ["functions"] = functions,
                });
            }
            catch (Exception ex)
            {
                failed++;
                Console.Error.WriteLine($"[ui-kismet] failed {rel}: {ex.Message}");
            }
        }
        packagesOut = packagesOut.OrderBy(p => (string)p["file"], StringComparer.Ordinal).ToList();
        var doc = new Dictionary<string, object>
        {
            ["schema"] = "dgps4.ui_kismet_dump/1",
            ["tool"] = "tools/rev/ui_kismet_dump",
            ["cue4parse_version"] = "1.2.2.202612",
            ["engine"] = "GAME_UE5_8",
            ["packages_scanned"] = scanned,
            ["packages_matched"] = matched,
            ["packages_with_functions"] = packagesOut.Count,
            ["packages_failed"] = failed,
            ["functions_with_bytecode"] = bytecodeFunctions,
            ["packages"] = packagesOut,
        };
        Directory.CreateDirectory(Path.GetDirectoryName(outPath) ?? ".");
        var json = JsonSerializer.Serialize(doc, new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping });
        json = json.Replace("\r\n", "\n");
        File.WriteAllText(outPath, json + "\n", new UTF8Encoding(false));
        Console.WriteLine($"[ui-kismet] scanned={scanned} matched={matched} packages_with_functions={packagesOut.Count} functions={bytecodeFunctions} failed={failed} -> {outPath}");
        return 0;
    }

    private sealed class RenderCtx
    {
        public List<string> Calls = new();
    }

    private static string Q(string s) => "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", "\\n").Replace("\r", "") + "\"";

    private static string PropName(FKismetPropertyPointer p)
    {
        if (p == null) return "?";
        try
        {
            if (p.New != null && p.New.Path != null && p.New.Path.Length > 0)
                return string.Join(".", p.New.Path.Select(n => n.Text));
        }
        catch { }
        try { if (p.Old != null && !p.Old.IsNull) return p.Old.Name; } catch { }
        return "?";
    }

    private static string PkgName(FPackageIndex p)
    {
        if (p == null || p.IsNull) return "None";
        try { return p.Name ?? p.ToString(); } catch { return "Unresolved"; }
    }

    private static string Render(KismetExpression ex, RenderCtx r)
    {
        if (ex == null) return "null";
        switch (ex)
        {
            case EX_Self: return "self";
            case EX_True: return "true";
            case EX_False: return "false";
            case EX_Nothing: return "nothing";
            case EX_IntZero: return "0";
            case EX_IntOne: return "1";
            case EX_EndOfScript: return "return;";
            case EX_EndFunctionParms: return "";
            case EX_PopExecutionFlow: return "pop-flow;";
            case EX_Tracepoint: return "tracepoint;";
            case EX_Breakpoint: return "breakpoint;";
            case EX_Let l:
                return "Let " + Render(l.Variable, r) + " = " + Render(l.Assignment, r);
            case EX_LetBase lb:
                return "Let " + Render(lb.Variable, r) + " = " + Render(lb.Assignment, r);
            case EX_LetValueOnPersistentFrame lv:
                return "LetPersistent " + PropName(lv.DestinationProperty) + " = " + Render(lv.AssignmentExpression, r);
            case EX_LocalVirtualFunction lvf:
            {
                var args = lvf.Parameters == null ? "" : string.Join(", ", lvf.Parameters.Select(p => Render(p, r)));
                var nm = lvf.VirtualFunctionName.Text;
                r.Calls.Add(nm);
                return "CallLocalVirtual " + nm + "(" + args + ")";
            }
            case EX_VirtualFunction vf:
            {
                var args = vf.Parameters == null ? "" : string.Join(", ", vf.Parameters.Select(p => Render(p, r)));
                var nm = vf.VirtualFunctionName.Text;
                r.Calls.Add(nm);
                return "CallVirtual " + nm + "(" + args + ")";
            }
            case EX_LocalFinalFunction lff:
            {
                var args = lff.Parameters == null ? "" : string.Join(", ", lff.Parameters.Select(p => Render(p, r)));
                var nm = PkgName(lff.StackNode);
                r.Calls.Add(nm);
                return "CallLocalFinal " + nm + "(" + args + ")";
            }
            case EX_CallMath cm:
            {
                var args = cm.Parameters == null ? "" : string.Join(", ", cm.Parameters.Select(p => Render(p, r)));
                var nm = PkgName(cm.StackNode);
                r.Calls.Add(nm);
                return "CallMath " + nm + "(" + args + ")";
            }
            case EX_FinalFunction ff:
            {
                var args = ff.Parameters == null ? "" : string.Join(", ", ff.Parameters.Select(p => Render(p, r)));
                var nm = PkgName(ff.StackNode);
                r.Calls.Add(nm);
                return "CallFinal " + nm + "(" + args + ")";
            }
            case EX_LocalVariable lv2:
                return "local:" + PropName(lv2.Variable);
            case EX_LocalOutVariable lov:
                return "out:" + PropName(lov.Variable);
            case EX_InstanceVariable iv:
                return "var:" + PropName(iv.Variable);
            case EX_DefaultVariable dv:
                return "default:" + PropName(dv.Variable);
            case EX_ClassSparseDataVariable cs:
                return "sparse:" + PropName(cs.Variable);
            case EX_ClassContext cc:
            {
                var obj = Render(cc.ObjectExpression, r);
                var prop = PropName(cc.RValuePointer);
                var inner = Render(cc.ContextExpression, r);
                return "ClassContext(" + obj + " |prop=" + prop + "| " + inner + ")";
            }
            case EX_Context ctx:
            {
                var obj = Render(ctx.ObjectExpression, r);
                var prop = PropName(ctx.RValuePointer);
                var inner = Render(ctx.ContextExpression, r);
                return "Context(" + obj + " |prop=" + prop + "| " + inner + ")";
            }
            case EX_InterfaceContext ic:
                return "InterfaceContext(" + Render(ic.InterfaceValue, r) + ")";
            case EX_StructMemberContext sm:
                return "(" + Render(sm.StructExpression, r) + ")." + PropName(sm.Property);
            case EX_TextConst tc:
            {
                var v = tc.Value as FScriptText;
                if (v == null) return "TextConst(null)";
                string Src(KismetExpression e) => e == null ? "null" : Render(e, r);
                return $"TextConst[type={v.TextLiteralType}]{{source={Src(v.SourceString)}, key={Src(v.KeyString)}, ns={Src(v.Namespace)}, table={PkgName(v.StringTableAsset)}, tableId={Src(v.TableIdString)}}}";
            }
            case EX_StringConst sc: return Q(sc.Value);
            case EX_UnicodeStringConst us: return Q(us.Value);
            case EX_NameConst nc: return "'" + (nc.Value is FName fnm ? fnm.Text : Convert.ToString(nc.Value, CultureInfo.InvariantCulture)) + "'";
            case EX_IntConst ic: return Convert.ToString(ic.Value, CultureInfo.InvariantCulture);
            case EX_IntConstByte ib: return Convert.ToString(ib.Value, CultureInfo.InvariantCulture);
            case EX_Int64Const i64: return Convert.ToString(i64.Value, CultureInfo.InvariantCulture) + "L";
            case EX_ByteConst bc: return Convert.ToString(bc.Value, CultureInfo.InvariantCulture);
            case EX_FloatConst fc: return Convert.ToSingle(fc.Value, CultureInfo.InvariantCulture).ToString("R", CultureInfo.InvariantCulture) + "f";
            case EX_DoubleConst dc: return Convert.ToDouble(dc.Value, CultureInfo.InvariantCulture).ToString("R", CultureInfo.InvariantCulture);
            case EX_ObjectConst oc: return "Object<" + PkgName(oc.Value) + ">";
            case EX_NoObject: return "NoObject";
            case EX_NoInterface: return "NoInterface";
            case EX_JumpIfNot jn: return "if (!(" + Render(jn.BooleanExpression, r) + ")) goto @" + jn.CodeOffset.ToString(CultureInfo.InvariantCulture);
            case EX_Skip sk: return "skip(" + Render(sk.SkipExpression, r) + ") -> @" + sk.CodeOffset.ToString(CultureInfo.InvariantCulture);
            case EX_Jump j: return "goto @" + j.CodeOffset.ToString(CultureInfo.InvariantCulture);
            case EX_ComputedJump cj: return "goto " + Render(cj.CodeOffsetExpression, r);
            case EX_PushExecutionFlow pf: return "push @" + pf.PushingAddress.ToString(CultureInfo.InvariantCulture);
            case EX_PopExecutionFlowIfNot pfn: return "if (!(" + Render(pfn.BooleanExpression, r) + ")) pop-flow";
            case EX_Return ret: return "return " + (ret.ReturnExpression == null ? "nothing" : Render(ret.ReturnExpression, r));
            case EX_StructConst st:
            {
                var fields = st.Properties == null ? "" : string.Join(", ", st.Properties.Select(p => Render(p, r)));
                return "Struct " + PkgName(st.Struct) + " { " + fields + " }";
            }
            case EX_ArrayConst ac:
            {
                var elems = ac.Elements == null ? "" : string.Join(", ", ac.Elements.Select(p => Render(p, r)));
                return "Array[" + PropName(ac.InnerProperty) + "](" + elems + ")";
            }
            case EX_SetArray sa:
            {
                var elems = sa.Elements == null ? "" : string.Join(", ", sa.Elements.Select(p => Render(p, r)));
                return "SetArray " + Render(sa.AssigningProperty, r) + " = [" + elems + "]";
            }
            case EX_ArrayGetByRef ag:
                return Render(ag.ArrayVariable, r) + "[" + Render(ag.ArrayIndex, r) + "]";
            case EX_CastBase cb:
                return ex.GetType().Name.Replace("EX_", "") + "<" + PkgName(cb.ClassPtr) + ">(" + Render(cb.Target, r) + ")";
            case EX_PropertyConst pc: return "prop:" + PropName(pc.Property);
            case EX_InstanceDelegate id: return "delegate '" + id.FunctionName.Text + "'";
            case EX_BindDelegate bd: return "BindDelegate '" + bd.FunctionName.Text + "'(" + Render(bd.ObjectTerm, r) + ", " + Render(bd.Delegate, r) + ")";
            case EX_AddMulticastDelegate am: return "AddDelegate(" + Render(am.Delegate, r) + ", " + Render(am.DelegateToAdd, r) + ")";
            case EX_RemoveMulticastDelegate rm: return "RemoveDelegate(" + Render(rm.Delegate, r) + ", " + Render(rm.DelegateToAdd, r) + ")";
            case EX_ClearMulticastDelegate cm2: return "ClearDelegate(" + Render(cm2.DelegateToClear, r) + ")";
            case EX_CallMulticastDelegate cmd:
            {
                var args = cmd.Parameters == null ? "" : string.Join(", ", cmd.Parameters.Select(p => Render(p, r)));
                return "CallDelegate(" + Render(cmd.Delegate, r) + ")(" + args + ")";
            }
            case EX_SwitchValue sv:
            {
                var cases = sv.Cases == null ? new List<string>() : sv.Cases.Select(c => Render(c.CaseIndexValueTerm, r) + " => " + Render(c.CaseTerm, r)).ToList();
                return "Switch(" + Render(sv.IndexTerm, r) + ") { " + string.Join("; ", cases) + "; default => " + Render(sv.DefaultTerm, r) + " }";
            }
            case EX_Assert asr:
                return "Assert " + Render(asr.AssertExpression, r);
            case EX_InstrumentationEvent ie:
                return "Instrumentation(" + ie.EventType + ")";
            case EX_SoftObjectConst soc:
                return "SoftObject(" + Render(soc.Value, r) + ")";
            case EX_FieldPathConst fpc:
                return "FieldPath(" + Render(fpc.Value, r) + ")";
            default:
            {
                // Generic fallback: print simple public fields
                var t = ex.GetType();
                var sb = new StringBuilder(t.Name);
                var valField = t.GetField("Value");
                if (valField != null)
                {
                    try { sb.Append(" Value=").Append(Convert.ToString(valField.GetValue(ex), CultureInfo.InvariantCulture)); } catch { }
                }
                sb.Append("(").Append(ex.Token).Append(")");
                return sb.ToString();
            }
        }
    }
}
