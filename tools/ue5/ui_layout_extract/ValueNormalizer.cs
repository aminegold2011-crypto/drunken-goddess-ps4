using System.Collections;
using System.Globalization;
using System.Reflection;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.Core.Math;
using CUE4Parse.UE4.Objects.Core.Misc;
using CUE4Parse.UE4.Objects.UObject;
using Newtonsoft.Json;

namespace UiLayoutExtract;

internal sealed record TextRecord(string Location, Dictionary<string, object> Value);

internal sealed record AssetRefRecord(string Kind, string Name, string Class, string Path, SortedSet<string> ReferencedBy);

internal sealed record UnresolvedRefRecord(string Provenance, string Raw);

/// <summary>
/// Collects derived metadata while walking a single widget package. Nothing here
/// retains raw package bytes; only normalized values, FText records and object
/// reference paths are kept.
/// </summary>
internal sealed class RefCollector
{
    public readonly List<TextRecord> Texts = new();
    public readonly List<UnresolvedRefRecord> UnresolvedRefs = new();
    public readonly List<string> Errors = new();

    private readonly Dictionary<string, AssetRefRecord> _assetRefs = new(StringComparer.Ordinal);

    public void AddText(string provenance, Dictionary<string, object> value)
    {
        Texts.Add(new TextRecord(provenance, value));
    }

    public void AddAssetRef(string kind, string name, string cls, string path, string provenance)
    {
        if (string.IsNullOrEmpty(path)) return;
        // Local subobject refs (e.g. "...WB_Title.WB_Title_C:WidgetTree.Root") are not assets.
        if (kind == "object_ref" && path.Contains(':')) return;
        string key = kind + "\u0001" + (cls ?? "") + "\u0001" + name + "\u0001" + path;
        if (!_assetRefs.TryGetValue(key, out var rec))
        {
            rec = new AssetRefRecord(kind, name, cls, path, new SortedSet<string>(StringComparer.Ordinal));
            _assetRefs[key] = rec;
        }
        if (!string.IsNullOrEmpty(provenance)) rec.ReferencedBy.Add(provenance);
    }

    public void AddUnresolved(string provenance, string raw)
    {
        UnresolvedRefs.Add(new UnresolvedRefRecord(provenance, raw ?? ""));
    }

    public List<Dictionary<string, object>> GetAssetRefs()
    {
        return _assetRefs.Values
            .OrderBy(r => r.Path, StringComparer.Ordinal)
            .ThenBy(r => r.Class ?? "", StringComparer.Ordinal)
            .ThenBy(r => r.Name, StringComparer.Ordinal)
            .ThenBy(r => r.Kind, StringComparer.Ordinal)
            .Select(r => new Dictionary<string, object>
            {
                ["name"] = r.Name,
                ["class"] = r.Class,
                ["path"] = r.Path,
                ["kind"] = r.Kind,
                ["referenced_by"] = r.ReferencedBy.Cast<object>().ToList(),
            })
            .ToList();
    }
}

/// <summary>
/// Converts CUE4Parse property values (including cooked FStructFallback structs)
/// into deterministic JSON-friendly dictionaries/lists/primitives.
/// </summary>
internal sealed class ValueNormalizer
{
    private const int MaxDepth = 24;
    private const int MaxArrayItems = 8192;

    private readonly RefCollector _collector;

    public ValueNormalizer(RefCollector collector)
    {
        _collector = collector;
    }

    public RefCollector Collector => _collector;

    public object NormalizeProperty(FPropertyTag tag, string provenance, int depth = 0)
    {
        if (tag == null) return null;
        object g;
        try { g = tag.Tag?.GenericValue; }
        catch (Exception ex)
        {
            _collector.Errors.Add($"{provenance}: {ex.GetType().Name}: {ex.Message}");
            return "<unreadable>";
        }
        return NormalizeObject(g, provenance, depth);
    }

    public Dictionary<string, object> NormalizeStructFallback(FStructFallback fb, string provenance, int depth)
    {
        var d = new Dictionary<string, object>();
        if (fb?.Properties == null) return d;
        foreach (var p in fb.Properties)
        {
            string name = p.Name.Text;
            string prov = string.IsNullOrEmpty(provenance) ? name : provenance + "." + name;
            d[name] = NormalizeProperty(p, prov, depth + 1);
        }
        return d;
    }

    public object NormalizeObject(object g, string provenance, int depth)
    {
        if (g == null) return null;
        if (depth > MaxDepth)
        {
            _collector.Errors.Add($"{provenance}: max normalization depth exceeded");
            return "<depth-limit>";
        }

        if (g is FPropertyTagType nestedTag) return NormalizeObject(nestedTag.GenericValue, provenance, depth + 1);

        switch (g)
        {
            case FText ft:
            {
                var d = NormalizeFText(ft);
                _collector.AddText(provenance, d);
                return d;
            }
            case FName fn:
                return fn.Text;
            case string s:
                return s;
            case bool b:
                return b;
            case int i:
                return i;
            case long l:
                return l;
            case short sh:
                return (int)sh;
            case ushort us:
                return (int)us;
            case byte by:
                return (int)by;
            case sbyte sb:
                return (int)sb;
            case uint ui:
                return ui;
            case ulong ul:
                return ul;
            case float f:
                return RoundNumber(f);
            case double db:
                return RoundNumber(db);
            case decimal dec:
                return dec;
            case Enum e:
                return e.ToString();
            case FPackageIndex pi:
                return NormalizePackageIndex(pi, provenance);
            case FSoftObjectPath sp:
                return NormalizeSoftObjectPath(sp, provenance);
            case FScriptStruct fs:
                return NormalizeObject(fs.StructType, provenance, depth + 1);
            case FStructFallback fb:
                return NormalizeStructFallback(fb, provenance, depth);
            case UScriptArray arr:
                return NormalizeArray(arr, provenance, depth);
            case UScriptMap map:
                return NormalizeMap(map, provenance, depth);
            case UScriptSet set:
                return NormalizeSet(set, provenance, depth);
            case FMulticastScriptDelegate md:
                return NormalizeMulticastDelegate(md, provenance, depth);
            case FScriptDelegate sd:
                return NormalizeDelegate(sd, provenance, depth);
            case FScriptInterface si:
                return new Dictionary<string, object>
                {
                    ["object"] = NormalizeObject(si.Object, provenance + ".Object", depth + 1),
                };
            case FFieldPath fp:
                return NormalizeFieldPath(fp, provenance, depth);
            case FVector2D v2:
                return new Dictionary<string, object>
                {
                    ["x"] = RoundNumber(v2.X),
                    ["y"] = RoundNumber(v2.Y),
                };
            case FVector v:
                return new Dictionary<string, object>
                {
                    ["x"] = RoundNumber(v.X),
                    ["y"] = RoundNumber(v.Y),
                    ["z"] = RoundNumber(v.Z),
                };
            case FVector4 v4:
                return new Dictionary<string, object>
                {
                    ["x"] = RoundNumber(v4.X),
                    ["y"] = RoundNumber(v4.Y),
                    ["z"] = RoundNumber(v4.Z),
                    ["w"] = RoundNumber(v4.W),
                };
            case FLinearColor lc:
                return NormalizeLinearColor(lc);
            case FGuid guid:
                return guid.ToString().ToUpperInvariant();
            case FFrameNumber frame:
                return frame.Value;
        }

        Type type = g.GetType();
        if (IsMovieSceneChannelObject(g, out var channelObj))
            return NormalizeMovieSceneChannel(channelObj);
        if (type.Name.StartsWith("TRangeBound`1", StringComparison.Ordinal))
            return NormalizeRangeBound(g, provenance, depth);
        if (type.Name.StartsWith("TRange`1", StringComparison.Ordinal))
            return NormalizeFrameRangeObject(g);

        if (g is IEnumerable enumerable)
        {
            var list = new List<object>();
            int i = 0;
            foreach (var item in enumerable)
            {
                if (i >= MaxArrayItems)
                {
                    _collector.Errors.Add($"{provenance}: array truncated at {MaxArrayItems}");
                    break;
                }
                list.Add(NormalizeObject(item, provenance + "[" + i + "]", depth + 1));
                i++;
            }
            return list;
        }

        return NormalizeRuntimeObject(g, provenance, depth);
    }

    public static Dictionary<string, object> NormalizeFText(FText ft)
    {
        var d = new Dictionary<string, object>
        {
            ["history_type"] = ft.HistoryType.ToString(),
            ["flags"] = ft.Flags.ToString(),
            ["text"] = ft.Text ?? "",
        };
        switch (ft.TextHistory)
        {
            case FTextHistory.StringTableEntry ste:
            {
                string table = ste.TableId.Text;
                if (!string.IsNullOrEmpty(table) && table != "None") d["table"] = table;
                d["key"] = ste.Key ?? "";
                d["source_string"] = ste.SourceString ?? "";
                d["localized_string"] = ste.LocalizedString ?? "";
                break;
            }
            case FTextHistory.Base b:
                d["key"] = b.Key ?? "";
                d["namespace"] = b.Namespace ?? "";
                d["source_string"] = b.SourceString ?? "";
                d["localized_string"] = b.LocalizedString ?? "";
                break;
            case FTextHistory.None n:
                d["culture_invariant_string"] = n.CultureInvariantString ?? "";
                break;
            case FTextHistory.NamedFormat nf:
                d["source_format"] = NormalizeFText(nf.SourceFmt);
                if (nf.Arguments != null)
                {
                    var args = new Dictionary<string, object>();
                    foreach (var kv in nf.Arguments.OrderBy(k => k.Key, StringComparer.Ordinal))
                        args[kv.Key] = kv.Value?.ToString() ?? "";
                    d["arguments"] = args;
                }
                break;
            case FTextHistory.OrderedFormat of:
                d["source_format"] = NormalizeFText(of.SourceFmt);
                if (of.Arguments != null)
                    d["arguments"] = of.Arguments.Select(a => (object)(a?.ToString() ?? "")).ToList();
                break;
            case FTextHistory.ArgumentFormat af:
                d["source_format"] = NormalizeFText(af.SourceFmt);
                if (af.Arguments != null)
                    d["arguments"] = af.Arguments.Select(a => (object)(a?.ToString() ?? "")).ToList();
                break;
            case FTextHistory.Transform tf:
                d["source_text"] = NormalizeFText(tf.SourceText);
                d["transform_type"] = tf.TransformType.ToString();
                break;
        }
        return d;
    }

    private object NormalizeArray(UScriptArray arr, string provenance, int depth)
    {
        var list = new List<object>();
        if (arr?.Properties == null) return list;
        for (int i = 0; i < arr.Properties.Count; i++)
        {
            if (i >= MaxArrayItems)
            {
                _collector.Errors.Add($"{provenance}: array truncated at {MaxArrayItems}");
                break;
            }
            list.Add(NormalizeObject(arr.Properties[i], provenance + "[" + i + "]", depth + 1));
        }
        return list;
    }

    private object NormalizeSet(UScriptSet set, string provenance, int depth)
    {
        var list = new List<object>();
        if (set?.Properties == null) return list;
        for (int i = 0; i < set.Properties.Count; i++)
            list.Add(NormalizeObject(set.Properties[i], provenance + "[" + i + "]", depth + 1));
        return list;
    }

    private object NormalizeMap(UScriptMap map, string provenance, int depth)
    {
        var entries = new List<(string SortKey, object Key, object Value)>();
        if (map?.Properties == null) return new List<object>();
        int i = 0;
        foreach (var kv in map.Properties)
        {
            string sortKey = StableRawKey(kv.Key) + "\u0001" + StableRawKey(kv.Value);
            object key = NormalizeObject(kv.Key, provenance + "{" + i + "}.key", depth + 1);
            object val = NormalizeObject(kv.Value, provenance + "{" + i + "}.value", depth + 1);
            entries.Add((sortKey, key, val));
            i++;
        }
        return entries
            .OrderBy(e => e.SortKey, StringComparer.Ordinal)
            .Select(e => (object)new Dictionary<string, object>
            {
                ["key"] = e.Key,
                ["value"] = e.Value,
            })
            .ToList();
    }

    private object NormalizeMulticastDelegate(FMulticastScriptDelegate md, string provenance, int depth)
    {
        var list = new List<object>();
        if (md?.InvocationList == null) return list;
        for (int i = 0; i < md.InvocationList.Length; i++)
            list.Add(NormalizeDelegate(md.InvocationList[i], provenance + "[" + i + "]", depth + 1));
        return list;
    }

    private object NormalizeDelegate(FScriptDelegate sd, string provenance, int depth)
    {
        if (sd == null) return null;
        return new Dictionary<string, object>
        {
            ["object"] = NormalizeObject(sd.Object, provenance + ".Object", depth + 1),
            ["function"] = sd.FunctionName.Text,
        };
    }

    private object NormalizeFieldPath(FFieldPath fp, string provenance, int depth)
    {
        var names = new List<object>();
        if (fp?.Path != null)
            foreach (var n in fp.Path) names.Add(n.Text);
        return new Dictionary<string, object>
        {
            ["path"] = names,
            ["resolved_owner"] = NormalizeObject(fp?.ResolvedOwner, provenance + ".ResolvedOwner", depth + 1),
        };
    }

    private object NormalizePackageIndex(FPackageIndex pi, string provenance)
    {
        if (pi == null || pi.IsNull) return null;
        ResolvedObject ro = null;
        try { ro = pi.ResolvedObject; }
        catch (Exception ex)
        {
            _collector.Errors.Add($"{provenance}: resolve {ex.GetType().Name}: {ex.Message}");
        }
        string name = "";
        string cls = null;
        string path = null;
        try { name = ro?.Name.Text ?? pi.Name ?? ""; }
        catch { name = ""; }
        try { cls = ro?.Class?.Name.Text; } catch { }
        try { path = ro?.GetPathName(); } catch { }
        bool isExport = false;
        try { isExport = pi.IsExport; } catch { }
        string raw = null;
        try { raw = pi.ToString(); } catch { }

        if (string.IsNullOrEmpty(path) || ro == null)
        {
            _collector.AddUnresolved(provenance, raw ?? ("package_index=" + pi.Index));
            return new Dictionary<string, object>
            {
                ["name"] = name,
                ["class"] = cls,
                ["path"] = path,
                ["kind"] = isExport ? "export" : "import",
                ["unresolved"] = true,
            };
        }

        var d = new Dictionary<string, object>
        {
            ["name"] = name,
            ["class"] = cls,
            ["path"] = path,
            ["kind"] = isExport ? "export" : "import",
        };
        if (isExport)
        {
            try { d["export_index"] = ro.ExportIndex; } catch { }
        }
        _collector.AddAssetRef("object_ref", name, cls, path, provenance);
        return d;
    }

    private object NormalizeSoftObjectPath(FSoftObjectPath sp, string provenance)
    {
        string path = null;
        try { path = sp.ToString(); } catch { }
        if (string.IsNullOrEmpty(path) || path == "None" || path == "0") return null;
        string name = NameFromPath(path);
        _collector.AddAssetRef("soft_object", name, null, path, provenance);
        var d = new Dictionary<string, object>
        {
            ["path"] = path,
        };
        string assetPath = null;
        try { assetPath = sp.AssetPathName.Text; } catch { }
        if (!string.IsNullOrEmpty(assetPath) && assetPath != path) d["asset_path"] = assetPath;
        try
        {
            if (!string.IsNullOrEmpty(sp.SubPathString)) d["sub_path"] = sp.SubPathString;
        }
        catch { }
        return d;
    }

    public static Dictionary<string, object> NormalizeLinearColor(FLinearColor lc)
    {
        var d = new Dictionary<string, object>
        {
            ["r"] = RoundNumber(lc.R),
            ["g"] = RoundNumber(lc.G),
            ["b"] = RoundNumber(lc.B),
            ["a"] = RoundNumber(lc.A),
        };
        try
        {
            string hex = lc.Hex;
            if (!string.IsNullOrEmpty(hex)) d["hex"] = hex;
        }
        catch { }
        return d;
    }

    private object NormalizeRuntimeObject(object g, string provenance, int depth)
    {
        Type type = g.GetType();
        var fields = type.GetFields(BindingFlags.Public | BindingFlags.Instance)
            .Where(f => f.Name != "Owner" && f.Name != "StructFallback")
            .OrderBy(f => f.Name, StringComparer.Ordinal)
            .ToList();
        if (fields.Count > 0)
        {
            var d = new Dictionary<string, object>();
            foreach (var f in fields)
            {
                object v;
                try { v = f.GetValue(g); }
                catch (Exception ex)
                {
                    _collector.Errors.Add($"{provenance}.{f.Name}: {ex.GetType().Name}: {ex.Message}");
                    continue;
                }
                d[f.Name] = NormalizeObject(v, provenance + "." + f.Name, depth + 1);
            }
            return d;
        }
        var props = type.GetProperties(BindingFlags.Public | BindingFlags.Instance)
            .Where(p => p.CanRead && p.GetIndexParameters().Length == 0)
            .OrderBy(p => p.Name, StringComparer.Ordinal)
            .ToList();
        if (props.Count > 0)
        {
            var d = new Dictionary<string, object>();
            foreach (var p in props)
            {
                object v;
                try { v = p.GetValue(g); }
                catch (Exception ex)
                {
                    _collector.Errors.Add($"{provenance}.{p.Name}: {ex.GetType().Name}: {ex.Message}");
                    continue;
                }
                d[p.Name] = NormalizeObject(v, provenance + "." + p.Name, depth + 1);
            }
            return d;
        }
        return g.ToString();
    }

    // ---- MovieScene helpers shared with animation extraction ----

    public static bool IsMovieSceneChannelObject(object g, out object channel)
    {
        channel = null;
        object v = g;
        if (v is FScriptStruct fs) v = fs.StructType;
        if (v == null) return false;
        string tn = v.GetType().Name;
        if (tn.StartsWith("FMovieSceneChannel", StringComparison.Ordinal))
        {
            channel = v;
            return true;
        }
        if (v is FStructFallback fb &&
            fb.Properties.Any(p => p.Name.Text == "Times") &&
            fb.Properties.Any(p => p.Name.Text == "Values"))
        {
            channel = v;
            return true;
        }
        return false;
    }

    public Dictionary<string, object> NormalizeMovieSceneChannel(object channel)
    {
        if (channel is FStructFallback fbc)
        {
            // Fallback when a mapping describes the channel as a generic struct
            // (e.g. MovieSceneByteSection.ByteCurve in the shipped mappings).
            var fbResult = new Dictionary<string, object>
            {
                ["pre_infinity_extrap"] = "RCCE_Constant",
                ["post_infinity_extrap"] = "RCCE_Constant",
                ["keys"] = new List<object>(),
                ["default_value"] = null,
                ["has_default_value"] = false,
            };
            object timesRaw = null, valuesRaw = null;
            var unknown = new List<KeyValuePair<string, object>>();
            foreach (var p in fbc.Properties)
            {
                string n = p.Name.Text;
                object v = null;
                try { v = p.Tag?.GenericValue; } catch { }
                switch (n)
                {
                    case "Times": timesRaw = v; break;
                    case "Values": valuesRaw = v; break;
                    case "Enum": fbResult["enum"] = NormalizeObject(v, "channel.Enum", 0); break;
                    case "DefaultValue": fbResult["default_value"] = NormalizeScalar(UnwrapStructObject(v)); break;
                    case "bHasDefaultValue": fbResult["has_default_value"] = v is bool fbHb && fbHb; break;
                    case "PreInfinityExtrap": fbResult["pre_infinity_extrap"] = v?.ToString() ?? "RCCE_Constant"; break;
                    case "PostInfinityExtrap": fbResult["post_infinity_extrap"] = v?.ToString() ?? "RCCE_Constant"; break;
                    case "TickResolution":
                    {
                        object tr = UnwrapStructObject(v);
                        object num = GetMember(tr, "Numerator"), den = GetMember(tr, "Denominator");
                        if (num != null || den != null)
                        {
                            fbResult["tick_resolution"] = new Dictionary<string, object>
                            {
                                ["numerator"] = ToInt(num),
                                ["denominator"] = ToInt(den),
                            };
                        }
                        break;
                    }
                    default:
                        unknown.Add(new KeyValuePair<string, object>(ToSnake(n), v));
                        break;
                }
            }
            var fbTimes = ExtractArrayItems(timesRaw);
            var fbValues = ExtractArrayItems(valuesRaw);
            var fbKeys = new List<object>();
            int fbCount = Math.Min(fbTimes.Count, fbValues.Count);
            for (int i = 0; i < fbCount; i++)
            {
                fbKeys.Add(new Dictionary<string, object>
                {
                    ["frame"] = FrameNumberValue(fbTimes[i]),
                    ["value"] = NormalizeScalar(UnwrapStructObject(fbValues[i])),
                });
            }
            fbResult["keys"] = fbKeys;
            foreach (var kv in unknown) fbResult[kv.Key] = NormalizeObject(kv.Value, "channel." + kv.Key, 0);
            return fbResult;
        }

        Type t = channel.GetType();
        object timesObj = GetMember(channel, "Times");
        object valuesObj = GetMember(channel, "Values");
        var times = ToObjectList(timesObj);
        var values = ToObjectList(valuesObj);
        var keys = new List<object>();
        int count = Math.Min(times.Count, values.Count);
        for (int i = 0; i < count; i++)
        {
            int frame = FrameNumberValue(times[i]);
            var key = new Dictionary<string, object> { ["frame"] = frame };
            object mv = values[i];
            object value = GetMember(mv, "Value");
            key["value"] = NormalizeScalar(value);
            object tangent = GetMember(mv, "Tangent");
            if (tangent != null)
            {
                float at = ToFloat(GetMember(tangent, "ArriveTangent"));
                float lt = ToFloat(GetMember(tangent, "LeaveTangent"));
                if (at != 0f) key["arrive_tangent"] = RoundNumber(at);
                if (lt != 0f) key["leave_tangent"] = RoundNumber(lt);
                float aw = ToFloat(GetMember(tangent, "ArriveTangentWeight"));
                float lw = ToFloat(GetMember(tangent, "LeaveTangentWeight"));
                if (aw != 0f) key["arrive_tangent_weight"] = RoundNumber(aw);
                if (lw != 0f) key["leave_tangent_weight"] = RoundNumber(lw);
                object twm = GetMember(tangent, "TangentWeightMode");
                if (twm != null && twm.ToString() != "RCTWM_WeightedNone")
                    key["tangent_weight_mode"] = twm.ToString();
            }
            object interp = GetMember(mv, "InterpMode");
            if (interp != null) key["interp_mode"] = interp.ToString();
            object tmode = GetMember(mv, "TangentMode");
            if (tmode != null) key["tangent_mode"] = tmode.ToString();
            keys.Add(key);
        }

        var d = new Dictionary<string, object>
        {
            ["pre_infinity_extrap"] = GetMember(channel, "PreInfinityExtrap")?.ToString(),
            ["post_infinity_extrap"] = GetMember(channel, "PostInfinityExtrap")?.ToString(),
            ["keys"] = keys,
            ["default_value"] = NormalizeScalar(GetMember(channel, "DefaultValue")),
            ["has_default_value"] = GetMember(channel, "bHasDefaultValue") is bool hb && hb,
        };
        object tickRes = GetMember(channel, "TickResolution");
        if (tickRes != null)
        {
            d["tick_resolution"] = new Dictionary<string, object>
            {
                ["numerator"] = ToInt(GetMember(tickRes, "Numerator")),
                ["denominator"] = ToInt(GetMember(tickRes, "Denominator")),
            };
        }
        return d;
    }

    public static Dictionary<string, object> FrameRangeToDictionary(object value)
    {
        object g = value;
        if (g is FScriptStruct fs) g = fs.StructType;
        if (g == null) return new Dictionary<string, object>();
        if (g.GetType().Name == "FMovieSceneFrameRange")
            g = GetMember(g, "Value");
        return NormalizeFrameRangeObject(g);
    }

    public static Dictionary<string, object> NormalizeFrameRangeObject(object range)
    {
        var d = new Dictionary<string, object>();
        if (range == null) return d;
        object lower = GetMember(range, "LowerBound");
        object upper = GetMember(range, "UpperBound");
        d["start_frame"] = BoundFrameValue(lower);
        d["end_frame"] = BoundFrameValue(upper);
        d["start_bound"] = GetMember(lower, "Type")?.ToString() ?? "";
        d["end_bound"] = GetMember(upper, "Type")?.ToString() ?? "";
        return d;
    }

    private Dictionary<string, object> NormalizeRangeBound(object bound, string provenance, int depth)
    {
        return new Dictionary<string, object>
        {
            ["bound"] = GetMember(bound, "Type")?.ToString(),
            ["value"] = NormalizeObject(GetMember(bound, "Value"), provenance + ".Value", depth + 1),
        };
    }

    public static int FrameNumberValue(object o)
    {
        if (o == null) return 0;
        o = UnwrapStructObject(o);
        if (o is FFrameNumber fn) return fn.Value;
        object v = GetMember(o, "Value");
        return v == null ? 0 : ToInt(v);
    }

    private static object UnwrapStructObject(object o)
    {
        int guard = 0;
        while (o != null && guard++ < 4)
        {
            if (o is FScriptStruct fs) { o = fs.StructType; continue; }
            if (o is FPropertyTagType ptt)
            {
                object g;
                try { g = ptt.GenericValue; }
                catch { break; }
                if (ReferenceEquals(g, o)) break;
                o = g;
                continue;
            }
            break;
        }
        return o;
    }

    private static List<object> ExtractArrayItems(object raw)
    {
        var list = new List<object>();
        object v = UnwrapStructObject(raw);
        if (v is UScriptArray arr)
        {
            foreach (var item in arr.Properties) list.Add(item);
        }
        else if (v is IEnumerable e && v is not string)
        {
            foreach (var item in e) list.Add(item);
        }
        return list;
    }

    private static int BoundFrameValue(object bound)
    {
        if (bound == null) return 0;
        return FrameNumberValue(GetMember(bound, "Value"));
    }

    public static object GetMember(object obj, string name)
    {
        if (obj == null) return null;
        Type t = obj.GetType();
        var f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance);
        if (f != null) return f.GetValue(obj);
        var p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
        if (p != null && p.CanRead && p.GetIndexParameters().Length == 0) return p.GetValue(obj);
        return null;
    }

    private static List<object> ToObjectList(object o)
    {
        var list = new List<object>();
        if (o is IEnumerable e && o is not string)
            foreach (var x in e) list.Add(x);
        return list;
    }

    private static List<int> EnumerableToInts(object o)
    {
        var list = new List<int>();
        if (o is IEnumerable e && o is not string)
            foreach (var x in e) list.Add(FrameNumberValue(x));
        return list;
    }

    private static object SimpleRuntimeValue(object v)
    {
        if (v == null) return null;
        if (v is Enum en) return en.ToString();
        if (v is FName fn) return fn.Text;
        if (v is FFrameNumber ffn) return ffn.Value;
        if (v is float f) return RoundNumber(f);
        if (v is double d) return RoundNumber(d);
        if (v is bool b) return b;
        if (v is byte by) return (int)by;
        if (v is sbyte sb) return (int)sb;
        if (v is short sh) return (int)sh;
        if (v is ushort ush) return (int)ush;
        if (v is int i) return i;
        if (v is uint ui) return ui;
        if (v is long l) return l;
        if (v is ulong ul) return ul;
        if (v is string s) return s;
        return v.ToString();
    }

    private static object NormalizeScalar(object v)
    {
        if (v == null) return null;
        switch (v)
        {
            case bool b: return b;
            case byte by: return (int)by;
            case sbyte sb: return (int)sb;
            case short sh: return (int)sh;
            case ushort us: return (int)us;
            case int i: return i;
            case uint ui: return ui;
            case long l: return l;
            case ulong ul: return ul;
            case float f: return RoundNumber(f);
            case double d: return RoundNumber(d);
            case Enum e: return e.ToString();
            case FFrameNumber fn: return fn.Value;
            case FName name: return name.Text;
            default: return v.ToString();
        }
    }

    public static float ToFloat(object v)
    {
        if (v == null) return 0f;
        try
        {
            return v switch
            {
                float f => f,
                double d => (float)d,
                int i => i,
                uint ui => ui,
                long l => l,
                short s => s,
                byte b => b,
                sbyte sb => sb,
                ushort us => us,
                _ => Convert.ToSingle(v, CultureInfo.InvariantCulture),
            };
        }
        catch { return 0f; }
    }

    public static int ToInt(object v)
    {
        if (v == null) return 0;
        try
        {
            return v switch
            {
                int i => i,
                uint ui => (int)ui,
                long l => (int)l,
                ulong ul => (int)ul,
                short s => s,
                ushort us => us,
                byte b => b,
                sbyte sb => sb,
                float f => (int)Math.Round(f),
                double d => (int)Math.Round(d),
                _ => Convert.ToInt32(v, CultureInfo.InvariantCulture),
            };
        }
        catch { return 0; }
    }

    public static object RoundNumber(double d)
    {
        if (double.IsNaN(d)) return "NaN";
        if (double.IsInfinity(d)) return d > 0 ? "Infinity" : "-Infinity";
        double r = Math.Round(d, 4, MidpointRounding.AwayFromZero);
        if (r == 0) r = 0; // collapse -0
        return r;
    }

    public static string NameFromPath(string path)
    {
        if (string.IsNullOrEmpty(path)) return "";
        int slash = path.LastIndexOf('/');
        string leaf = slash >= 0 ? path[(slash + 1)..] : path;
        int cut = leaf.IndexOfAny(new[] { '.', ':' });
        return cut >= 0 ? leaf[..cut] : leaf;
    }

    private static string StableRawKey(FPropertyTagType t)
    {
        if (t == null) return "";
        try
        {
            object g = t.GenericValue;
            if (g is FName fn) return fn.Text;
            if (g is FText ft) return ft.HistoryType + ":" + (ft.Text ?? "");
            if (g is FPackageIndex pi) return pi.ToString() ?? "";
            if (g is FScriptStruct fs) return fs.StructType?.ToString() ?? "struct";
            if (g is FStructFallback fb) return string.Join(",", fb.Properties.Select(p => p.Name.Text + "=" + StableRawKey(p.Tag)));
            if (g is string s) return s;
            return Convert.ToString(g, CultureInfo.InvariantCulture) ?? "";
        }
        catch { return ""; }
    }

    public static string ToSnake(string name)
    {
        if (string.IsNullOrEmpty(name)) return name;
        var sb = new System.Text.StringBuilder();
        for (int i = 0; i < name.Length; i++)
        {
            char c = name[i];
            if (char.IsUpper(c))
            {
                if (i > 0 && (char.IsLower(name[i - 1]) || (i + 1 < name.Length && char.IsLower(name[i + 1]))))
                    sb.Append('_');
                sb.Append(char.ToLowerInvariant(c));
            }
            else if (c == ' ' || c == '-')
            {
                sb.Append('_');
            }
            else sb.Append(c);
        }
        return sb.ToString();
    }
}
