using System.Globalization;
using CUE4Parse.UE4.Assets;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Objects;
using CUE4Parse.UE4.Assets.Objects.Properties;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.Core.Math;
using CUE4Parse.UE4.Objects.Core.Misc;
using CUE4Parse.UE4.Objects.UObject;

namespace UiLayoutExtract;

/// <summary>
/// Extracts normalized widget hierarchy, slot layout data, CDO defaults, static
/// FText references and WidgetAnimations from one WidgetBlueprint package.
/// </summary>
internal sealed class WidgetPackageExtractor
{
    public const string Schema = "dgps4.ui_widget_layout/1";

    private static readonly HashSet<string> StructuralWidgetProps = new(StringComparer.Ordinal)
    {
        "Slot", "Content", "Parent", "Slots"
    };

    private static readonly HashSet<string> ExtractedWidgetProps = new(StringComparer.Ordinal)
    {
        "bIsVariable", "Visibility", "RenderOpacity", "RenderTransform", "RenderTransformPivot", "Text", "Font"
    };

    private readonly Func<string, string> _mappingSuper;
    private readonly RefCollector _collector = new();
    private readonly ValueNormalizer _norm;
    private readonly List<string> _issues = new();
    private readonly HashSet<string> _issueSet = new(StringComparer.Ordinal);
    private string _relPath;
    private List<UObject> _exports;

    public WidgetPackageExtractor(Func<string, string> mappingSuper)
    {
        _mappingSuper = mappingSuper;
        _norm = new ValueNormalizer(_collector);
    }

    private void AddIssue(string issue)
    {
        if (!string.IsNullOrEmpty(issue) && _issueSet.Add(issue)) _issues.Add(issue);
    }

    private static string SafeClass(UObject e)
    {
        try { return e?.Class?.Name.Text ?? e?.ExportType ?? ""; }
        catch { return ""; }
    }

    private int ExportIndexOf(UObject e)
    {
        if (e == null) return -1;
        for (int i = 0; i < _exports.Count; i++)
            if (ReferenceEquals(_exports[i], e)) return i;
        return -1;
    }

    private static object RawGeneric(FPropertyTagType t)
    {
        if (t == null) return null;
        try { return t.GenericValue; }
        catch { return null; }
    }

    private static FPropertyTag FindProp(UObject obj, string name)
    {
        if (obj?.Properties == null) return null;
        foreach (var p in obj.Properties)
            if (p.Name.Text == name) return p;
        return null;
    }

    private static object GetPropValue(UObject obj, string name)
    {
        var p = FindProp(obj, name);
        return p == null ? null : RawGeneric(p.Tag);
    }

    private UObject ResolveExport(FPackageIndex pi)
    {
        if (pi == null) return null;
        bool isExport = false;
        try { isExport = pi.IsExport; } catch { }
        if (!isExport) return null;
        try
        {
            var ro = pi.ResolvedObject;
            if (ro != null && ro.ExportIndex >= 0 && ro.ExportIndex < _exports.Count)
                return _exports[ro.ExportIndex];
        }
        catch { }
        try
        {
            int idx = pi.Index - 1;
            if (idx >= 0 && idx < _exports.Count) return _exports[idx];
        }
        catch { }
        return null;
    }

    private int ResolveExportIndex(FPackageIndex pi)
    {
        var e = ResolveExport(pi);
        return e == null ? -1 : ExportIndexOf(e);
    }

    private List<string> BuildClassChain(ResolvedObject cls)
    {
        var chain = new List<string>();
        var cur = cls;
        int guard = 0;
        while (cur != null && guard++ < 64)
        {
            string name;
            try { name = cur.Name.Text; }
            catch { break; }
            if (string.IsNullOrEmpty(name) || chain.Contains(name)) break;
            chain.Add(name);
            ResolvedObject sup = null;
            try { sup = cur.Super; } catch { }
            if (sup != null) { cur = sup; continue; }
            string mapSuper = null;
            try { mapSuper = _mappingSuper?.Invoke(name); } catch { }
            while (!string.IsNullOrEmpty(mapSuper) && !chain.Contains(mapSuper) && guard++ < 64)
            {
                chain.Add(mapSuper);
                mapSuper = _mappingSuper?.Invoke(mapSuper);
            }
            break;
        }
        return chain;
    }

    private List<string> BuildClassChainByName(string start)
    {
        var chain = new List<string>();
        if (string.IsNullOrEmpty(start)) return chain;
        string cur = start;
        int guard = 0;
        while (!string.IsNullOrEmpty(cur) && !chain.Contains(cur) && guard++ < 64)
        {
            chain.Add(cur);
            string sup = null;
            try { sup = _mappingSuper?.Invoke(cur); } catch { }
            cur = sup;
        }
        return chain;
    }

    private static string GuidString(object g)
    {
        if (g is FScriptStruct fs) g = fs.StructType;
        if (g is FGuid fg) return fg.ToString().ToUpperInvariant();
        return g?.ToString()?.ToUpperInvariant() ?? "";
    }

    // ------------------------------------------------------------------
    // Main package extraction
    // ------------------------------------------------------------------

    public Dictionary<string, object> Extract(string relPath, List<UObject> exports)
    {
        _relPath = relPath;
        _exports = exports;

        var classExport = exports.FirstOrDefault(e =>
            SafeClass(e) == "WidgetBlueprintGeneratedClass" && !e.Name.StartsWith("Default__", StringComparison.Ordinal));
        if (classExport == null)
            throw new InvalidOperationException("no WidgetBlueprintGeneratedClass export found");

        int classExportIndex = ExportIndexOf(classExport);
        var cdo = exports.FirstOrDefault(e => e.Name == "Default__" + classExport.Name)
                  ?? exports.FirstOrDefault(e =>
                      SafeClass(e) == classExport.Name && e.Name.StartsWith("Default__", StringComparison.Ordinal));

        // Class hierarchy: start from the CDO's class (WB_Title_C) and extend through the usmap.
        List<string> classHierarchy = cdo != null
            ? BuildClassChain(cdo.Class)
            : BuildClassChainByName(classExport.Name.Replace("_C", "_C"));
        if (classHierarchy.Count == 0)
            classHierarchy = BuildClassChainByName(classExport.Name);

        // WidgetTree / root widget.
        UObject widgetTree = ResolveExport(GetPropValue(classExport, "WidgetTree") as FPackageIndex)
                             ?? exports.FirstOrDefault(e => SafeClass(e) == "WidgetTree");
        int widgetTreeIndex = ExportIndexOf(widgetTree);
        UObject rootWidget = null;
        bool emptyWidgetTree = false;
        if (widgetTree == null)
        {
            AddIssue("WidgetTree export not found");
        }
        else
        {
            var rootProp = FindProp(widgetTree, "RootWidget");
            if (rootProp != null)
            {
                var rootPi = RawGeneric(rootProp.Tag) as FPackageIndex;
                rootWidget = ResolveExport(rootPi);
                if (rootWidget == null && rootPi != null && !rootPi.IsNull)
                    AddIssue("WidgetTree.RootWidget not resolved");
            }
            // A WidgetTree with no serialized RootWidget is valid for native-rooted
            // widgets (e.g. WB_OverkillBonus_C <- BCS_OverkillBonusWidget).
            if (rootWidget == null) emptyWidgetTree = true;
        }

        // Index slot exports and parent back-references.
        var slotExports = new List<(int Index, UObject Slot)>();
        var slotsByParent = new Dictionary<int, List<(int Index, UObject Slot)>>();
        for (int i = 0; i < exports.Count; i++)
        {
            var e = exports[i];
            if (!SafeClass(e).EndsWith("Slot", StringComparison.Ordinal)) continue;
            slotExports.Add((i, e));
            int parentIdx = ResolveExportIndex(GetPropValue(e, "Parent") as FPackageIndex);
            if (parentIdx >= 0)
            {
                if (!slotsByParent.TryGetValue(parentIdx, out var list))
                {
                    list = new List<(int, UObject)>();
                    slotsByParent[parentIdx] = list;
                }
                list.Add((i, e));
            }
        }
        foreach (var kv in slotsByParent) kv.Value.Sort((a, b) => a.Index.CompareTo(b.Index));

        // Resolve direct children (slot order is authoritative).
        List<(UObject Slot, UObject Child)> GetChildren(UObject widget, int widgetIdx)
        {
            var children = new List<(UObject Slot, UObject Child)>();
            var processedSlotIdx = new HashSet<int>();
            var slotsProp = FindProp(widget, "Slots");
            if (slotsProp != null && RawGeneric(slotsProp.Tag) is UScriptArray arr)
            {
                foreach (var item in arr.Properties)
                {
                    var itemVal = RawGeneric(item);
                    if (itemVal is not FPackageIndex spi)
                    {
                        AddIssue($"widget {widget.Name}: Slots entry is not an object reference");
                        continue;
                    }
                    var slot = ResolveExport(spi);
                    if (slot == null)
                    {
                        AddIssue($"widget {widget.Name}: unresolved slot reference {spi}");
                        continue;
                    }
                    int slotIdx = ExportIndexOf(slot);
                    processedSlotIdx.Add(slotIdx);
                    var contentPi = GetPropValue(slot, "Content") as FPackageIndex;
                    var child = ResolveExport(contentPi);
                    if (child == null)
                    {
                        if (contentPi != null && !contentPi.IsNull)
                            AddIssue($"slot {slot.Name}: Content reference not resolved");
                        continue;
                    }
                    children.Add((slot, child));
                }
            }
            // Supplement with slot exports whose Parent points at this widget but were not listed.
            if (slotsByParent.TryGetValue(widgetIdx, out var byParent))
            {
                foreach (var (slotIdx, slot) in byParent)
                {
                    if (processedSlotIdx.Contains(slotIdx)) continue;
                    var contentPi = GetPropValue(slot, "Content") as FPackageIndex;
                    var child = ResolveExport(contentPi);
                    if (child == null) continue;
                    if (slotsProp != null)
                        AddIssue($"slot {slot.Name} (parent {widget.Name}) missing from Slots array; appended");
                    children.Add((slot, child));
                }
            }
            return children;
        }

        var nodes = new List<Dictionary<string, object>>();
        var visited = new HashSet<int>();
        var visitedPaths = new Dictionary<int, string>();
        var pathSet = new HashSet<string>(StringComparer.Ordinal);
        var orphanPaths = new List<string>();

        string VisitWidget(UObject widget, int widgetIdx, string parentPath, UObject slotExport, int? slotOrder, int depth, bool reachable)
        {
            if (widget == null) return parentPath;
            int effWidgetIdx = widgetIdx >= 0 ? widgetIdx : ExportIndexOf(widget);
            if (!visited.Add(effWidgetIdx))
            {
                AddIssue($"widget cycle/duplicate reference at {widget.Name} (export {effWidgetIdx})");
                return visitedPaths.TryGetValue(effWidgetIdx, out var existing) ? existing : parentPath;
            }

            string basePath = parentPath == null ? widget.Name : parentPath + "/" + widget.Name;
            string path = basePath;
            if (!pathSet.Add(path))
            {
                path = basePath + "#" + effWidgetIdx;
                pathSet.Add(path);
                AddIssue($"duplicate widget path {basePath}; disambiguated as {path}");
            }
            visitedPaths[effWidgetIdx] = path;

            UObject ownSlot = slotExport;
            if (ownSlot == null)
            {
                ownSlot = ResolveExport(GetPropValue(widget, "Slot") as FPackageIndex);
                if (ownSlot != null && parentPath != null)
                    slotOrder ??= 0;
            }

            string cls = SafeClass(widget);
            List<string> clsChain = BuildClassChain(widget.Class);
            if (clsChain.Count == 0) clsChain = BuildClassChainByName(cls);

            Dictionary<string, object> slotNode = null;
            if (ownSlot != null)
            {
                int slotIdx = ExportIndexOf(ownSlot);
                slotNode = NormalizeSlot(ownSlot, slotIdx, slotOrder ?? 0);
            }
            else if (parentPath != null)
            {
                AddIssue($"widget {path} has no slot object");
            }

            bool bIsVariable = false;
            var pVar = FindProp(widget, "bIsVariable");
            if (pVar != null && RawGeneric(pVar.Tag) is bool bv) bIsVariable = bv;

            string visibility = "ESlateVisibility::Visible";
            var pVis = FindProp(widget, "Visibility");
            if (pVis != null)
            {
                var vg = RawGeneric(pVis.Tag);
                visibility = vg switch
                {
                    FName fn => fn.Text,
                    null => visibility,
                    _ => vg.ToString() ?? visibility,
                };
            }

            object renderOpacity = 1.0;
            var pOp = FindProp(widget, "RenderOpacity");
            if (pOp != null)
                renderOpacity = ValueNormalizer.RoundNumber(ValueNormalizer.ToFloat(RawGeneric(pOp.Tag)));

            object renderTransform = null;
            var pRt = FindProp(widget, "RenderTransform");
            if (pRt != null)
                renderTransform = _norm.NormalizeProperty(pRt, $"widget:{path}.RenderTransform");

            object renderTransformPivot = null;
            var pRtp = FindProp(widget, "RenderTransformPivot");
            if (pRtp != null)
                renderTransformPivot = _norm.NormalizeProperty(pRtp, $"widget:{path}.RenderTransformPivot");

            object textNode = null;
            var pText = FindProp(widget, "Text");
            if (pText != null)
                textNode = _norm.NormalizeProperty(pText, $"widget:{path}.Text");

            object fontNode = null;
            var pFont = FindProp(widget, "Font");
            if (pFont != null)
                fontNode = _norm.NormalizeProperty(pFont, $"widget:{path}.Font");

            var props = new Dictionary<string, object>();
            if (widget.Properties != null)
            {
                foreach (var p in widget.Properties)
                {
                    string pn = p.Name.Text;
                    if (StructuralWidgetProps.Contains(pn) || ExtractedWidgetProps.Contains(pn)) continue;
                    props[pn] = _norm.NormalizeProperty(p, $"widget:{path}.{pn}");
                }
            }

            var childPaths = new List<object>();
            var node = new Dictionary<string, object>
            {
                ["path"] = path,
                ["name"] = widget.Name,
                ["export_index"] = effWidgetIdx,
                ["class"] = cls,
                ["class_hierarchy"] = clsChain.Cast<object>().ToList(),
                ["parent"] = parentPath,
                ["depth"] = depth,
                ["reachable_from_root"] = reachable,
                ["slot"] = slotNode,
                ["b_is_variable"] = bIsVariable,
                ["visibility"] = visibility,
                ["render_opacity"] = renderOpacity,
            };
            if (renderTransform != null) node["render_transform"] = renderTransform;
            if (renderTransformPivot != null) node["render_transform_pivot"] = renderTransformPivot;
            if (textNode != null) node["text"] = textNode;
            if (fontNode != null) node["font"] = fontNode;
            node["properties"] = props;
            node["children"] = childPaths;
            node["children_count"] = 0;
            nodes.Add(node);

            var childPairs = GetChildren(widget, effWidgetIdx);
            int order = 0;
            foreach (var (childSlot, childWidget) in childPairs)
            {
                int childIdx = ExportIndexOf(childWidget);
                if (childIdx < 0)
                {
                    AddIssue($"widget {path}: unresolved child export");
                    continue;
                }
                string childPath = VisitWidget(childWidget, childIdx, path, childSlot, order, depth + 1, reachable);
                if (childPath != null) childPaths.Add(childPath);
                order++;
            }
            node["children_count"] = childPaths.Count;
            return path;
        }

        string rootPath = null;
        if (rootWidget != null)
            rootPath = VisitWidget(rootWidget, ExportIndexOf(rootWidget), null, null, null, 0, true);

        // Any widget exports parented to WidgetTree but not reachable from RootWidget.
        if (widgetTreeIndex >= 0)
        {
            for (int i = 0; i < exports.Count; i++)
            {
                if (i == widgetTreeIndex) continue;
                var e = exports[i];
                if (SafeClass(e).EndsWith("Slot", StringComparison.Ordinal)) continue;
                bool outerIsTree = false;
                try { outerIsTree = e.Outer != null && e.Outer.ExportIndex == widgetTreeIndex; } catch { }
                if (!outerIsTree) continue;
                if (visited.Contains(i)) continue;
                string op = VisitWidget(e, i, null, null, null, 0, false);
                if (op != null)
                {
                    orphanPaths.Add(op);
                    AddIssue($"widget export {e.Name} (index {i}) is not reachable from RootWidget");
                }
            }
        }

        // Class export metadata.
        var dynamicBindings = new List<object>();
        var dynProp = FindProp(classExport, "DynamicBindingObjects");
        if (dynProp != null && RawGeneric(dynProp.Tag) is UScriptArray dynArr)
        {
            for (int i = 0; i < dynArr.Properties.Count; i++)
            {
                var val = RawGeneric(dynArr.Properties[i]);
                if (val is not FPackageIndex dpi) continue;
                var dObj = ResolveExport(dpi);
                if (dObj == null)
                {
                    AddIssue($"DynamicBindingObjects[{i}] unresolved ({dpi})");
                    continue;
                }
                var dProps = new Dictionary<string, object>();
                if (dObj.Properties != null)
                {
                    foreach (var p in dObj.Properties)
                        dProps[p.Name.Text] = _norm.NormalizeProperty(p, $"class:{classExport.Name}.DynamicBindingObjects[{i}].{p.Name.Text}");
                }
                dynamicBindings.Add(new Dictionary<string, object>
                {
                    ["export"] = dObj.Name,
                    ["export_index"] = ExportIndexOf(dObj),
                    ["class"] = SafeClass(dObj),
                    ["properties"] = dProps,
                });
            }
        }

        var cookedGuids = new SortedDictionary<string, object>(StringComparer.Ordinal);
        var cgProp = FindProp(classExport, "CookedPropertyGuids");
        if (cgProp != null && RawGeneric(cgProp.Tag) is UScriptMap cgMap)
        {
            foreach (var kv in cgMap.Properties)
            {
                object kg = RawGeneric(kv.Key);
                string key = kg is FName kfn ? kfn.Text : kg?.ToString() ?? "";
                if (key.Length == 0) continue;
                cookedGuids[key] = GuidString(RawGeneric(kv.Value));
            }
        }

        var classExtraProps = new Dictionary<string, object>();
        if (classExport.Properties != null)
        {
            var handledClassProps = new HashSet<string>(StringComparer.Ordinal)
            {
                "WidgetTree", "Animations", "CookedPropertyGuids", "DynamicBindingObjects", "UberGraphFunction", "bClassRequiresNativeTick"
            };
            foreach (var p in classExport.Properties)
            {
                if (handledClassProps.Contains(p.Name.Text)) continue;
                classExtraProps[p.Name.Text] = _norm.NormalizeProperty(p, $"class:{classExport.Name}.{p.Name.Text}");
            }
        }

        object uberGraphRef = null;
        var ugProp = FindProp(classExport, "UberGraphFunction");
        if (ugProp != null)
            uberGraphRef = _norm.NormalizeProperty(ugProp, $"class:{classExport.Name}.UberGraphFunction");

        object bRequiresNativeTick = null;
        var ntProp = FindProp(classExport, "bClassRequiresNativeTick");
        if (ntProp != null && RawGeneric(ntProp.Tag) is bool nt) bRequiresNativeTick = nt;

        var animations = ExtractAnimations(classExport);
        var animationNames = animations
            .Select(a => (string)((Dictionary<string, object>)a)["name"])
            .Cast<object>()
            .ToList();

        // CDO defaults.
        var defaults = new Dictionary<string, object>();
        if (cdo != null && cdo.Properties != null)
        {
            foreach (var p in cdo.Properties)
                defaults[p.Name.Text] = _norm.NormalizeProperty(p, $"default:{cdo.Name}.{p.Name.Text}");
        }
        else
        {
            AddIssue("Default__<class> CDO export not found");
        }

        var widgetBlueprint = new Dictionary<string, object>
        {
            ["class_export"] = classExport.Name,
            ["class_export_index"] = classExportIndex,
            ["parent_class"] = classHierarchy.Count > 1 ? classHierarchy[1] : null,
            ["class_hierarchy"] = classHierarchy.Cast<object>().ToList(),
            ["widget_tree_export"] = widgetTree?.Name,
            ["widget_tree_export_index"] = widgetTreeIndex >= 0 ? widgetTreeIndex : (object)null,
            ["root_widget_export"] = rootWidget?.Name,
            ["animation_names"] = animationNames,
            ["dynamic_binding_objects"] = dynamicBindings,
            ["cooked_property_guids"] = new Dictionary<string, object>(cookedGuids),
            ["default_class_object_export"] = cdo?.Name,
            ["default_class_object_export_index"] = cdo != null ? ExportIndexOf(cdo) : (object)null,
            ["defaults"] = defaults,
        };
        if (bRequiresNativeTick != null) widgetBlueprint["b_class_requires_native_tick"] = bRequiresNativeTick;
        if (uberGraphRef != null) widgetBlueprint["uber_graph_function"] = uberGraphRef;
        if (emptyWidgetTree) widgetBlueprint["widget_tree_is_empty"] = true;
        if (classExtraProps.Count > 0) widgetBlueprint["extra_properties"] = classExtraProps;

        // Texts flattened.
        var textsOut = new List<object>();
        foreach (var tr in _collector.Texts)
        {
            var flat = new Dictionary<string, object> { ["location"] = tr.Location };
            foreach (var kv in tr.Value) flat[kv.Key] = kv.Value;
            textsOut.Add(flat);
        }

        var assetRefs = _collector.GetAssetRefs().Cast<object>().ToList();
        var unresolved = _collector.UnresolvedRefs
            .Select(u => (object)new Dictionary<string, object>
            {
                ["provenance"] = u.Provenance,
                ["raw"] = u.Raw,
            })
            .ToList();

        var issues = new List<object>();
        var issueAll = new HashSet<string>(StringComparer.Ordinal);
        foreach (var s in _issues.Concat(_collector.Errors))
            if (issueAll.Add(s)) issues.Add(s);

        int reachableCount = nodes.Count(n => n["reachable_from_root"] is bool b && b);
        int slotNodeCount = nodes.Count(n => n["slot"] != null);

        var counts = new Dictionary<string, object>
        {
            ["exports"] = exports.Count,
            ["widgets"] = nodes.Count,
            ["widgets_reachable"] = reachableCount,
            ["slot_exports"] = slotExports.Count,
            ["widget_slots"] = slotNodeCount,
            ["texts"] = textsOut.Count,
            ["animations"] = animations.Count,
            ["asset_refs"] = assetRefs.Count,
            ["unresolved_refs"] = unresolved.Count,
            ["issues"] = issues.Count,
        };

        var fileNoExt = relPath.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase)
            ? relPath[..^".uasset".Length]
            : relPath;
        var doc = new Dictionary<string, object>
        {
            ["schema"] = Schema,
            ["package"] = "/Game/" + fileNoExt.Replace('\\', '/'),
            ["file"] = relPath.Replace('\\', '/'),
            ["asset_name"] = System.IO.Path.GetFileNameWithoutExtension(relPath),
            ["counts"] = counts,
            ["class_hierarchy"] = classHierarchy.Cast<object>().ToList(),
            ["widget_blueprint"] = widgetBlueprint,
            ["root_widget"] = rootPath,
            ["widgets"] = nodes.Cast<object>().ToList(),
            ["orphan_widget_paths"] = orphanPaths.Cast<object>().ToList(),
            ["texts"] = textsOut,
            ["animations"] = animations.Cast<object>().ToList(),
            ["asset_refs"] = assetRefs,
            ["unresolved_refs"] = unresolved,
            ["issues"] = issues,
        };
        return doc;
    }

    // ------------------------------------------------------------------
    // Slots
    // ------------------------------------------------------------------

    private static object UnwrapStruct(object g)
    {
        return g is FScriptStruct fs ? fs.StructType : g;
    }

    private static FStructFallback AsFallback(object g)
    {
        return UnwrapStruct(g) as FStructFallback;
    }

    private static object GetFieldValue(FStructFallback fb, string name)
    {
        if (fb?.Properties == null) return null;
        foreach (var p in fb.Properties)
            if (p.Name.Text == name) return RawGeneric(p.Tag);
        return null;
    }

    private static float FloatField(FStructFallback fb, string name, float def = 0f)
    {
        var v = GetFieldValue(fb, name);
        return v == null ? def : ValueNormalizer.ToFloat(v);
    }

    private static (double X, double Y) Vector2DField(FStructFallback fb, string name, double defX = 0, double defY = 0)
    {
        var raw = GetFieldValue(fb, name);
        if (raw == null) return (defX, defY);
        object v = UnwrapStruct(raw);
        if (v is FVector2D v2) return (ValueNormalizer.ToFloat(v2.X), ValueNormalizer.ToFloat(v2.Y));
        if (v is FStructFallback fb2)
            return (ValueNormalizer.ToFloat(GetFieldValue(fb2, "X")), ValueNormalizer.ToFloat(GetFieldValue(fb2, "Y")));
        return (defX, defY);
    }

    private static string EnumProp(UObject obj, string name, string def)
    {
        var v = GetPropValue(obj, name);
        if (v == null) return def;
        if (v is FName fn) return fn.Text;
        if (v is string s) return s;
        return v.ToString() ?? def;
    }

    private static Dictionary<string, object> NormalizeMargin(object g)
    {
        var fb = AsFallback(g);
        return new Dictionary<string, object>
        {
            ["left"] = ValueNormalizer.RoundNumber(FloatField(fb, "Left")),
            ["top"] = ValueNormalizer.RoundNumber(FloatField(fb, "Top")),
            ["right"] = ValueNormalizer.RoundNumber(FloatField(fb, "Right")),
            ["bottom"] = ValueNormalizer.RoundNumber(FloatField(fb, "Bottom")),
        };
    }

    private static Dictionary<string, object> NormalizeCanvasLayoutData(object g)
    {
        var fb = AsFallback(g);
        var anchorsFb = AsFallback(GetFieldValue(fb, "Anchors"));
        var (minX, minY) = Vector2DField(anchorsFb, "Minimum");
        var (maxX, maxY) = Vector2DField(anchorsFb, "Maximum");
        var offsetsFb = AsFallback(GetFieldValue(fb, "Offsets"));
        var (alignX, alignY) = Vector2DField(fb, "Alignment");
        return new Dictionary<string, object>
        {
            ["anchors"] = new Dictionary<string, object>
            {
                ["min"] = new Dictionary<string, object>
                {
                    ["x"] = ValueNormalizer.RoundNumber(minX),
                    ["y"] = ValueNormalizer.RoundNumber(minY),
                },
                ["max"] = new Dictionary<string, object>
                {
                    ["x"] = ValueNormalizer.RoundNumber(maxX),
                    ["y"] = ValueNormalizer.RoundNumber(maxY),
                },
            },
            ["offsets"] = NormalizeMargin(offsetsFb),
            ["alignment"] = new Dictionary<string, object>
            {
                ["x"] = ValueNormalizer.RoundNumber(alignX),
                ["y"] = ValueNormalizer.RoundNumber(alignY),
            },
        };
    }

    private static Dictionary<string, object> NormalizeChildSize(object g)
    {
        var fb = AsFallback(g);
        float value = 1.0f;
        string rule = "ESlateSizeRule::Automatic";
        if (fb != null)
        {
            var v = GetFieldValue(fb, "Value");
            if (v != null) value = ValueNormalizer.ToFloat(v);
            var r = GetFieldValue(fb, "SizeRule");
            if (r is FName fn && !fn.IsNone) rule = fn.Text;
            else if (r != null && r.ToString() != "None") rule = r.ToString();
        }
        return new Dictionary<string, object>
        {
            ["rule"] = rule,
            ["value"] = ValueNormalizer.RoundNumber(value),
        };
    }

    private Dictionary<string, object> NormalizeSlot(UObject slot, int slotIdx, int order)
    {
        string cls = SafeClass(slot);
        string prov = "slot:" + slot.Name;
        var consumed = new HashSet<string>(StringComparer.Ordinal) { "Content", "Parent" };
        var result = new Dictionary<string, object>
        {
            ["export"] = slot.Name,
            ["export_index"] = slotIdx,
            ["class"] = cls,
            ["order"] = order,
        };

        void AddPadding()
        {
            result["padding"] = NormalizeMargin(GetPropValue(slot, "Padding"));
            consumed.Add("Padding");
        }
        void AddAlignments(string hdef = "EHorizontalAlignment::HAlign_Fill", string vdef = "EVerticalAlignment::VAlign_Fill")
        {
            result["horizontal_alignment"] = EnumProp(slot, "HorizontalAlignment", hdef);
            result["vertical_alignment"] = EnumProp(slot, "VerticalAlignment", vdef);
            consumed.Add("HorizontalAlignment");
            consumed.Add("VerticalAlignment");
        }

        switch (cls)
        {
            case "CanvasPanelSlot":
            {
                result["layout_data"] = NormalizeCanvasLayoutData(GetPropValue(slot, "LayoutData"));
                object auto = GetPropValue(slot, "bAutoSize");
                result["auto_size"] = auto is bool ab && ab;
                object z = GetPropValue(slot, "ZOrder");
                result["z_order"] = z == null ? 0 : ValueNormalizer.ToInt(z);
                consumed.Add("LayoutData");
                consumed.Add("bAutoSize");
                consumed.Add("ZOrder");
                break;
            }
            case "HorizontalBoxSlot":
            case "VerticalBoxSlot":
            {
                AddPadding();
                AddAlignments();
                result["size"] = NormalizeChildSize(GetPropValue(slot, "Size"));
                consumed.Add("Size");
                break;
            }
            case "OverlaySlot":
            case "BorderSlot":
            case "GridSlot":
            case "SizeBoxSlot":
            case "WidgetSwitcherSlot":
            {
                AddPadding();
                AddAlignments();
                if (cls == "GridSlot")
                {
                    object row = GetPropValue(slot, "Row");
                    object col = GetPropValue(slot, "Column");
                    object layer = GetPropValue(slot, "Layer");
                    result["row"] = row == null ? 0 : ValueNormalizer.ToInt(row);
                    result["column"] = col == null ? 0 : ValueNormalizer.ToInt(col);
                    result["layer"] = layer == null ? 0 : ValueNormalizer.ToInt(layer);
                    var nudge = GetPropValue(slot, "Nudge");
                    if (nudge != null)
                        result["nudge"] = _norm.NormalizeObject(nudge, prov + ".Nudge", 0);
                    consumed.Add("Row");
                    consumed.Add("Column");
                    consumed.Add("Layer");
                    consumed.Add("Nudge");
                }
                break;
            }
            case "ButtonSlot":
            {
                // UButtonSlot constructor defaults are HAlign_Center / VAlign_Center.
                AddPadding();
                AddAlignments("EHorizontalAlignment::HAlign_Center", "EVerticalAlignment::VAlign_Center");
                break;
            }
            case "ScaleBoxSlot":
            {
                AddAlignments();
                break;
            }
            case "ScrollBoxSlot":
            {
                AddPadding();
                result["horizontal_alignment"] = EnumProp(slot, "HorizontalAlignment", "EHorizontalAlignment::HAlign_Fill");
                consumed.Add("HorizontalAlignment");
                break;
            }
            default:
            {
                var unknown = new Dictionary<string, object>();
                if (slot.Properties != null)
                {
                    foreach (var p in slot.Properties)
                    {
                        if (consumed.Contains(p.Name.Text)) continue;
                        unknown[p.Name.Text] = _norm.NormalizeProperty(p, prov + "." + p.Name.Text);
                    }
                }
                result["properties"] = unknown;
                break;
            }
        }

        var extra = new Dictionary<string, object>();
        if (slot.Properties != null)
        {
            foreach (var p in slot.Properties)
            {
                if (consumed.Contains(p.Name.Text)) continue;
                extra[p.Name.Text] = _norm.NormalizeProperty(p, prov + "." + p.Name.Text);
            }
        }
        if (extra.Count > 0) result["extra"] = extra;
        return result;
    }

    // ------------------------------------------------------------------
    // Animations
    // ------------------------------------------------------------------

    private List<Dictionary<string, object>> ExtractAnimations(UObject classExport)
    {
        var animExports = new List<UObject>();
        var seen = new HashSet<int>();
        var animProp = FindProp(classExport, "Animations");
        if (animProp != null && RawGeneric(animProp.Tag) is UScriptArray arr)
        {
            for (int i = 0; i < arr.Properties.Count; i++)
            {
                var val = RawGeneric(arr.Properties[i]);
                if (val is not FPackageIndex pi) continue;
                var anim = ResolveExport(pi);
                if (anim == null)
                {
                    AddIssue($"Animations[{i}] reference not resolved ({pi})");
                    continue;
                }
                int idx = ExportIndexOf(anim);
                if (idx >= 0 && seen.Add(idx)) animExports.Add(anim);
            }
        }
        for (int i = 0; i < _exports.Count; i++)
        {
            var e = _exports[i];
            if (SafeClass(e) == "WidgetAnimation" && seen.Add(i))
            {
                animExports.Add(e);
                AddIssue($"WidgetAnimation export {e.Name} is not listed in Animations; included");
            }
        }

        var result = new List<Dictionary<string, object>>();
        foreach (var anim in animExports)
            result.Add(ExtractAnimation(anim));
        return result;
    }

    private static FStructFallback ItemFallback(FPropertyTagType item)
    {
        var raw = RawGeneric(item);
        return AsFallback(raw);
    }

    private static FName NameFromValue(object v)
    {
        if (v is FName fn) return fn;
        return default;
    }

    private static string NameText(object v)
    {
        if (v is FName fn) return fn.Text;
        if (v is string s) return s;
        return v?.ToString() ?? "";
    }

    private Dictionary<string, object> ExtractAnimation(UObject anim)
    {
        int animIdx = ExportIndexOf(anim);
        string animProv = "anim:" + anim.Name;
        string displayLabel = GetPropValue(anim, "DisplayLabel") is string dl && dl.Length > 0 ? dl : anim.Name;
        string signature = GuidString(GetPropValue(anim, "Signature"));

        // WidgetAnimationBinding array (WidgetName -> AnimationGuid -> scene binding).
        var animBindings = new List<object>();
        var bindingGuidToWidget = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        var abProp = FindProp(anim, "AnimationBindings");
        if (abProp != null && RawGeneric(abProp.Tag) is UScriptArray abArr)
        {
            for (int i = 0; i < abArr.Properties.Count; i++)
            {
                var fb = ItemFallback(abArr.Properties[i]);
                if (fb == null) continue;
                string widgetName = NameText(GetFieldValue(fb, "WidgetName"));
                string slotWidgetName = NameText(GetFieldValue(fb, "SlotWidgetName"));
                string guid = GuidString(GetFieldValue(fb, "AnimationGuid"));
                bool isRoot = GetFieldValue(fb, "bIsRootWidget") is bool rb && rb;
                object dynRaw = GetFieldValue(fb, "DynamicBinding");
                var dynFb = AsFallback(dynRaw);
                object dynFunction = null;
                object dynFieldPath = null;
                if (dynFb != null)
                {
                    var fnVal = GetFieldValue(dynFb, "Function");
                    if (fnVal is FPackageIndex fnPi && !fnPi.IsNull)
                        dynFunction = _norm.NormalizeObject(fnPi, $"{animProv}.AnimationBindings[{i}].DynamicBinding.Function", 0);
                    var fpVal = GetFieldValue(dynFb, "ResolveParamsProperty");
                    if (fpVal != null)
                    {
                        var fpUnwrapped = UnwrapStruct(fpVal);
                        if (fpUnwrapped is FFieldPath)
                            dynFieldPath = _norm.NormalizeObject(fpUnwrapped, $"{animProv}.AnimationBindings[{i}].DynamicBinding.ResolveParamsProperty", 0);
                        else if (fpUnwrapped != null)
                            dynFieldPath = _norm.NormalizeObject(fpUnwrapped, $"{animProv}.AnimationBindings[{i}].DynamicBinding.ResolveParamsProperty", 0);
                    }
                }
                var item = new Dictionary<string, object>
                {
                    ["widget_name"] = string.IsNullOrEmpty(widgetName) || widgetName == "None" ? null : widgetName,
                    ["slot_widget_name"] = string.IsNullOrEmpty(slotWidgetName) || slotWidgetName == "None" ? null : slotWidgetName,
                    ["animation_guid"] = guid,
                    ["is_root_widget"] = isRoot,
                    ["dynamic_binding"] = new Dictionary<string, object>
                    {
                        ["function"] = dynFunction,
                        ["resolve_params_property"] = dynFieldPath,
                    },
                };
                animBindings.Add(item);
                if (item["widget_name"] != null && guid.Length > 0)
                    bindingGuidToWidget[guid] = (string)item["widget_name"];
            }
        }

        var animOut = new Dictionary<string, object>
        {
            ["name"] = anim.Name,
            ["export_index"] = animIdx,
            ["display_label"] = displayLabel,
            ["signature"] = signature,
        };

        var scene = ResolveExport(GetPropValue(anim, "MovieScene") as FPackageIndex);
        object sceneRef = null;
        var msProp = FindProp(anim, "MovieScene");
        if (msProp != null)
            sceneRef = _norm.NormalizeProperty(msProp, animProv + ".MovieScene");
        animOut["movie_scene"] = sceneRef;
        animOut["animation_bindings"] = animBindings;

        if (scene == null)
        {
            AddIssue($"animation {anim.Name}: MovieScene export not resolved");
            animOut["playback_range"] = null;
            animOut["display_rate"] = null;
            animOut["possessables"] = new List<object>();
            animOut["bindings"] = new List<object>();
            return animOut;
        }

        int sceneIdx = ExportIndexOf(scene);
        string sceneProv = animProv + ".MovieScene";
        var sceneProp = FindProp(anim, "MovieScene");
        if (sceneProp != null)
            animOut["movie_scene"] = new Dictionary<string, object>
            {
                ["export"] = scene.Name,
                ["export_index"] = sceneIdx,
            };

        // Playback range and display rate.
        object rangeRaw = null;
        var prProp = FindProp(scene, "PlaybackRange");
        if (prProp != null) rangeRaw = RawGeneric(prProp.Tag);
        animOut["playback_range"] = rangeRaw == null ? null : ValueNormalizer.FrameRangeToDictionary(rangeRaw);

        int displayNum = 0, displayDen = 1;
        var drFb = AsFallback(GetPropValue(scene, "DisplayRate"));
        if (drFb != null)
        {
            var n = GetFieldValue(drFb, "Numerator");
            var d = GetFieldValue(drFb, "Denominator");
            if (n != null) displayNum = ValueNormalizer.ToInt(n);
            if (d != null) displayDen = ValueNormalizer.ToInt(d);
            if (displayDen == 0) displayDen = 1;
        }
        animOut["display_rate"] = new Dictionary<string, object>
        {
            ["numerator"] = displayNum,
            ["denominator"] = displayDen,
        };

        // Possessables: guid -> widget name.
        var guidToName = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        var possessablesOut = new List<object>();
        var possProp = FindProp(scene, "Possessables");
        if (possProp != null && RawGeneric(possProp.Tag) is UScriptArray possArr)
        {
            for (int i = 0; i < possArr.Properties.Count; i++)
            {
                var fb = ItemFallback(possArr.Properties[i]);
                if (fb == null) continue;
                string name = NameText(GetFieldValue(fb, "Name"));
                string guid = GuidString(GetFieldValue(fb, "Guid"));
                string parentGuid = GuidString(GetFieldValue(fb, "ParentGuid"));
                var tags = new List<object>();
                var tagsVal = GetFieldValue(fb, "Tags");
                if (tagsVal is UScriptArray tagArr)
                    foreach (var t in tagArr.Properties)
                    {
                        var tv = RawGeneric(t);
                        if (tv is FName tfn && !tfn.IsNone) tags.Add(tfn.Text);
                        else if (tv is string ts && ts.Length > 0) tags.Add(ts);
                    }
                possessablesOut.Add(new Dictionary<string, object>
                {
                    ["name"] = name,
                    ["guid"] = guid,
                    ["parent_guid"] = parentGuid,
                    ["tags"] = tags,
                });
                if (!string.IsNullOrEmpty(guid) && guid != "00000000000000000000000000000000" && !string.IsNullOrEmpty(name))
                    guidToName[guid] = name;
            }
        }
        animOut["possessables"] = possessablesOut;

        // Object bindings + tracks + sections + channels.
        var bindingsOut = new List<object>();
        int totalTrackCount = 0;
        var obProp = FindProp(scene, "ObjectBindings");
        if (obProp != null && RawGeneric(obProp.Tag) is UScriptArray obArr)
        {
            for (int b = 0; b < obArr.Properties.Count; b++)
            {
                var fb = ItemFallback(obArr.Properties[b]);
                if (fb == null) continue;
                string objectGuid = GuidString(GetFieldValue(fb, "ObjectGuid"));
                string widgetName = null;
                if (objectGuid.Length > 0)
                {
                    if (bindingGuidToWidget.TryGetValue(objectGuid, out var wn)) widgetName = wn;
                    else if (guidToName.TryGetValue(objectGuid, out var pn)) widgetName = pn;
                }
                var tracksOut = new List<object>();
                var tracksVal = GetFieldValue(fb, "Tracks");
                if (tracksVal is UScriptArray tracksArr)
                {
                    for (int t = 0; t < tracksArr.Properties.Count; t++)
                    {
                        var tval = RawGeneric(tracksArr.Properties[t]);
                        if (tval is not FPackageIndex tpi) continue;
                        var track = ResolveExport(tpi);
                        if (track == null)
                        {
                            AddIssue($"animation {anim.Name}: track reference not resolved ({tpi})");
                            continue;
                        }
                        tracksOut.Add(NormalizeTrack(track, $"{animProv}.bindings[{b}].tracks[{t}]"));
                        totalTrackCount++;
                    }
                }
                bindingsOut.Add(new Dictionary<string, object>
                {
                    ["object_guid"] = objectGuid,
                    ["widget_name"] = widgetName,
                    ["track_count"] = tracksOut.Count,
                    ["tracks"] = tracksOut,
                });
            }
        }
        animOut["bindings"] = bindingsOut;
        animOut["counts"] = new Dictionary<string, object>
        {
            ["animation_bindings"] = animBindings.Count,
            ["possessables"] = possessablesOut.Count,
            ["bindings"] = bindingsOut.Count,
            ["tracks"] = totalTrackCount,
        };
        return animOut;
    }

    private object EasingEndpoint(object easingFb, string fieldName, string prov)
    {
        var fb = AsFallback(easingFb);
        if (fb == null) return null;
        var raw = GetFieldValue(fb, fieldName);
        if (raw == null) return null;
        object unwrapped = UnwrapStruct(raw);
        object piObj = ValueNormalizer.GetMember(unwrapped, "Object");
        if (piObj == null) return null;
        var refDict = _norm.NormalizeObject(piObj, prov + "." + fieldName, 0);
        return refDict;
    }

    private Dictionary<string, object> NormalizeTrack(UObject track, string prov)
    {
        int trackIdx = ExportIndexOf(track);
        string cls = SafeClass(track);
        var binding = new Dictionary<string, object>
        {
            ["property_name"] = null,
            ["property_path"] = null,
            ["use_class_lookup"] = null,
        };
        var pbProp = FindProp(track, "PropertyBinding");
        if (pbProp != null)
        {
            var fb = AsFallback(RawGeneric(pbProp.Tag));
            if (fb != null)
            {
                var pn = GetFieldValue(fb, "PropertyName");
                var pp = GetFieldValue(fb, "PropertyPath");
                var uc = GetFieldValue(fb, "bCanUseClassLookup");
                if (pn is FName pnFn) binding["property_name"] = pnFn.IsNone ? null : pnFn.Text;
                else if (pn != null) binding["property_name"] = NameText(pn);
                if (pp is FName ppFn) binding["property_path"] = ppFn.IsNone ? null : ppFn.Text;
                else if (pp != null) binding["property_path"] = NameText(pp);
                if (uc is bool ucb) binding["use_class_lookup"] = ucb;
            }
        }

        var sectionsOut = new List<object>();
        var sectionsProp = FindProp(track, "Sections");
        if (sectionsProp != null && RawGeneric(sectionsProp.Tag) is UScriptArray secArr)
        {
            for (int s = 0; s < secArr.Properties.Count; s++)
            {
                var sval = RawGeneric(secArr.Properties[s]);
                if (sval is not FPackageIndex spi) continue;
                var sec = ResolveExport(spi);
                if (sec == null)
                {
                    AddIssue($"track {track.Name}: section reference not resolved ({spi})");
                    continue;
                }
                sectionsOut.Add(NormalizeSection(sec, $"{prov}.sections[{s}]"));
            }
        }

        string sig = GuidString(GetPropValue(track, "Signature"));
        var extra = new Dictionary<string, object>();
        if (track.Properties != null)
        {
            var consumed = new HashSet<string>(StringComparer.Ordinal)
            {
                "PropertyBinding", "Sections", "EvaluationField", "EvaluationFieldGuid", "Signature"
            };
            foreach (var p in track.Properties)
            {
                if (consumed.Contains(p.Name.Text)) continue;
                extra[p.Name.Text] = _norm.NormalizeProperty(p, prov + "." + p.Name.Text);
            }
        }

        var d = new Dictionary<string, object>
        {
            ["export"] = track.Name,
            ["export_index"] = trackIdx,
            ["class"] = cls,
            ["property_binding"] = binding,
            ["section_count"] = sectionsOut.Count,
            ["sections"] = sectionsOut,
        };
        if (!string.IsNullOrEmpty(sig) && sig != "00000000000000000000000000000000") d["signature"] = sig;
        if (extra.Count > 0) d["extra"] = extra;
        return d;
    }

    private Dictionary<string, object> NormalizeSection(UObject sec, string prov)
    {
        int secIdx = ExportIndexOf(sec);
        string cls = SafeClass(sec);
        var channels = new Dictionary<string, object>();
        var remaining = new Dictionary<string, object>();
        var consumed = new HashSet<string>(StringComparer.Ordinal) { "SectionRange", "Easing", "Signature" };

        if (sec.Properties != null)
        {
            foreach (var p in sec.Properties)
            {
                string pn = p.Name.Text;
                if (consumed.Contains(pn)) continue;
                var raw = RawGeneric(p.Tag);
                if (ValueNormalizer.IsMovieSceneChannelObject(raw, out var channel))
                {
                    // Static channel arrays (e.g. MovieScene2DTransformSection Translation[2])
                    // serialize as repeated tags with the same property name; keep order.
                    if (!channels.TryGetValue(pn, out var listObj))
                    {
                        listObj = new List<object>();
                        channels[pn] = listObj;
                    }
                    ((List<object>)listObj).Add(_norm.NormalizeMovieSceneChannel(channel));
                    continue;
                }
                remaining[pn] = _norm.NormalizeProperty(p, prov + "." + pn);
            }
        }

        var d = new Dictionary<string, object>
        {
            ["export"] = sec.Name,
            ["export_index"] = secIdx,
            ["class"] = cls,
        };
        var srProp = FindProp(sec, "SectionRange");
        d["range"] = srProp == null ? null : ValueNormalizer.FrameRangeToDictionary(RawGeneric(srProp.Tag));

        var eProp = FindProp(sec, "Easing");
        if (eProp != null)
        {
            var eRaw = RawGeneric(eProp.Tag);
            d["easing"] = new Dictionary<string, object>
            {
                ["ease_in"] = EasingEndpoint(eRaw, "EaseIn", prov + ".Easing"),
                ["ease_out"] = EasingEndpoint(eRaw, "EaseOut", prov + ".Easing"),
            };
        }
        else
        {
            d["easing"] = null;
        }
        d["channels"] = channels;
        d["properties"] = remaining;
        string sig = GuidString(GetPropValue(sec, "Signature"));
        if (!string.IsNullOrEmpty(sig) && sig != "00000000000000000000000000000000") d["signature"] = sig;
        return d;
    }
}
