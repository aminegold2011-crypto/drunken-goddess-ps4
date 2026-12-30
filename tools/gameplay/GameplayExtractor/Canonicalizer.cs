using Newtonsoft.Json.Linq;

namespace GameplayExtractor;

/// <summary>
/// Converts CUE4Parse raw JSON token shapes into the portable schema documented in
/// analysis/gameplay/README.md:
///   FText  -> {table, key} | {literal} | {text} | null
///   object -> {$ref: "#"} / {$ref: "#/objects/N"} / {asset, export?, class?, name?, subobject?, nativeModule?}
///   soft object path -> {asset, name?, subobject?, subPath?} | null
///   GameplayTag -> "Tag.Sub.Tag" | null
/// All other values are copied through recursively. External package paths are recorded in
/// allReferences so the extractor can emit a reference-resolution report.
/// </summary>
internal sealed class Canonicalizer
{
    private const int MaxDepth = 96;

    private readonly string _assetPath;
    private readonly int _rootIdx;
    private readonly HashSet<string> _allReferences;

    public Canonicalizer(string assetPath, int rootIdx, HashSet<string> allReferences)
    {
        _assetPath = assetPath;
        _rootIdx = rootIdx;
        _allReferences = allReferences;
    }

    public JToken? Canonicalize(JToken? token) => Walk(token, 0);

    private JToken? Walk(JToken? token, int depth)
    {
        if (token == null) return null;
        if (depth > MaxDepth) return token.DeepClone();

        switch (token.Type)
        {
            case JTokenType.Null:
            case JTokenType.Undefined:
                return null;

            case JTokenType.Object:
            {
                var obj = (JObject)token;
                if (TrySpecial(obj, out var special)) return special;
                var result = new JObject();
                foreach (var prop in obj.Properties())
                {
                    var value = Walk(prop.Value, depth + 1);
                    result[prop.Name] = value ?? JValue.CreateNull();
                }
                return result;
            }

            case JTokenType.Array:
            {
                var arr = (JArray)token;
                var result = new JArray();
                foreach (var item in arr)
                {
                    var value = Walk(item, depth + 1);
                    result.Add(value ?? JValue.CreateNull());
                }
                return result;
            }

            default:
                return token.DeepClone();
        }
    }

    private bool TrySpecial(JObject obj, out JToken? result)
    {
        result = null;
        var names = new List<string>(obj.Count);
        foreach (var prop in obj.Properties()) names.Add(prop.Name);

        if (TryFText(obj, names, out result)) return true;

        // Object reference: {ObjectName: "Texture2D'Foo'", ObjectPath: "/Game/..../Foo.0"}
        if (obj.TryGetValue("ObjectName", StringComparison.Ordinal, out var objectNameToken)
            && objectNameToken.Type == JTokenType.String
            && obj.TryGetValue("ObjectPath", StringComparison.Ordinal, out var objectPathToken)
            && objectPathToken.Type is JTokenType.String or JTokenType.Null)
        {
            result = CanonicalizeObjectRef((string?)objectNameToken ?? "", (string?)objectPathToken);
            return true;
        }

        // Soft object path: {AssetPathName, SubPathString}
        if (names.Count == 2 && names.Contains("AssetPathName") && names.Contains("SubPathString"))
        {
            result = CanonicalizeSoftObjectPath(AsString(obj["AssetPathName"]), AsString(obj["SubPathString"]));
            return true;
        }

        // Gameplay tag: {TagName: "Bacchus.X.Y"}
        if (names.Count == 1 && names[0] == "TagName")
        {
            var tag = AsString(obj["TagName"]);
            result = string.IsNullOrEmpty(tag) || tag == "None" ? null : new JValue(tag);
            return true;
        }

        return false;
    }

    private static bool TryFText(JObject obj, List<string> names, out JToken? result)
    {
        result = null;

        // Culture-invariant string history: { CultureInvariantString: "..." | null }
        if (names.Count == 1 && names[0] == "CultureInvariantString")
        {
            var civ = AsString(obj["CultureInvariantString"]);
            result = string.IsNullOrEmpty(civ) ? null : new JObject { ["text"] = civ };
            return true;
        }

        // String table entry history: { TableId, Key, SourceString, LocalizedString }
        if (names.Count is >= 2 and <= 4 && names.Contains("TableId") && names.Contains("Key")
            && names.All(n => n is "TableId" or "Key" or "SourceString" or "LocalizedString"))
        {
            result = BuildText(
                AsString(obj["TableId"]),
                AsString(obj["Key"]),
                AsString(obj["LocalizedString"]),
                AsString(obj["SourceString"]));
            return true;
        }

        // Base history: { Namespace, Key, SourceString, LocalizedString }
        if (names.Count is >= 3 and <= 4 && names.Contains("Namespace") && names.Contains("Key")
            && names.All(n => n is "Namespace" or "Key" or "SourceString" or "LocalizedString"))
        {
            result = BuildText(
                AsString(obj["Namespace"]),
                AsString(obj["Key"]),
                AsString(obj["LocalizedString"]),
                AsString(obj["SourceString"]));
            return true;
        }

        return false;
    }

    private static JToken? BuildText(string? tableOrNamespace, string? key, string? localized, string? source)
    {
        var tableReal = !string.IsNullOrEmpty(tableOrNamespace) && tableOrNamespace != "None";
        var keyReal = !string.IsNullOrEmpty(key) && key != "None";
        if (tableReal && keyReal)
        {
            return new JObject
            {
                ["table"] = tableOrNamespace,
                ["key"] = key,
            };
        }

        var literal = !string.IsNullOrEmpty(localized) ? localized : source;
        if (string.IsNullOrEmpty(literal)) return null;
        return new JObject { ["literal"] = literal };
    }

    private JToken? CanonicalizeObjectRef(string objectName, string? objectPath)
    {
        var inner = objectName.Trim();
        string? typeName = null;
        var quote = inner.IndexOf('\'');
        if (quote > 0 && inner.EndsWith('\''))
        {
            typeName = inner[..quote];
            inner = inner[(quote + 1)..^1];
        }

        if (inner.Length == 0 || inner == "None") return null;

        var path = (objectPath ?? string.Empty).Trim();
        if (path.Length == 0 || path.Equals("None", StringComparison.OrdinalIgnoreCase)) return null;

        var packagePath = path;
        var exportIndex = -1;
        var dot = path.LastIndexOf('.');
        if (dot > path.LastIndexOf('/'))
        {
            var suffix = path[(dot + 1)..];
            if (int.TryParse(suffix, out var idx) && idx >= 0)
            {
                packagePath = path[..dot];
                exportIndex = idx;
            }
        }

        // Same-package export reference -> local JSON pointer.
        if (string.Equals(packagePath, _assetPath, StringComparison.Ordinal))
        {
            if (exportIndex == _rootIdx) return new JObject { ["$ref"] = "#" };
            if (exportIndex >= 0) return new JObject { ["$ref"] = $"#/objects/{exportIndex}" };
            return new JObject { ["$ref"] = "#" };
        }

        // Native / script class reference (e.g. /Script/Bacchus + Class'BCS_PlayerLevelTableRow').
        if (packagePath.StartsWith("/Script/", StringComparison.OrdinalIgnoreCase))
        {
            var native = new JObject();
            if (!string.IsNullOrEmpty(typeName)) native["class"] = typeName;
            native["nativeModule"] = packagePath;
            if (inner.Length > 0 && inner != "None") native["name"] = inner;
            return native;
        }

        _allReferences.Add(packagePath);
        var stem = packagePath[(packagePath.LastIndexOf('/') + 1)..];

        var objPart = inner;
        string? subPart = null;
        var colon = inner.IndexOf(':');
        if (colon >= 0)
        {
            objPart = inner[..colon];
            subPart = inner[(colon + 1)..];
        }

        var nameMatchesStem = string.Equals(objPart, stem, StringComparison.OrdinalIgnoreCase);
        if (subPart == null && nameMatchesStem && exportIndex <= 0)
        {
            return new JObject { ["asset"] = packagePath };
        }

        var res = new JObject { ["asset"] = packagePath };
        if (!string.IsNullOrEmpty(typeName)) res["class"] = typeName;
        if (subPart != null)
        {
            res["subobject"] = subPart;
        }
        else if (!nameMatchesStem)
        {
            res["name"] = objPart;
        }
        if (exportIndex > 0) res["export"] = exportIndex;
        return res;
    }

    private JToken? CanonicalizeSoftObjectPath(string? assetPathName, string? subPathString)
    {
        var apn = (assetPathName ?? string.Empty).Trim();
        if (apn.Length == 0 || apn.Equals("None", StringComparison.OrdinalIgnoreCase)) return null;

        var subPath = (subPathString ?? string.Empty).Trim();
        var pkg = apn;
        var obj = string.Empty;
        var dot = apn.LastIndexOf('.');
        if (dot > apn.LastIndexOf('/'))
        {
            pkg = apn[..dot];
            obj = apn[(dot + 1)..];
        }

        _allReferences.Add(pkg);
        var stem = pkg[(pkg.LastIndexOf('/') + 1)..];
        string? subObject = null;
        var colon = obj.IndexOf(':');
        if (colon >= 0)
        {
            subObject = obj[(colon + 1)..];
            obj = obj[..colon];
        }

        var res = new JObject { ["asset"] = pkg };
        if (obj.Length > 0 && !string.Equals(obj, stem, StringComparison.OrdinalIgnoreCase))
        {
            res["name"] = obj;
        }
        if (!string.IsNullOrEmpty(subObject)) res["subobject"] = subObject;
        if (subPath.Length > 0) res["subPath"] = subPath;
        return res;
    }

    private static string? AsString(JToken? token)
    {
        if (token == null) return null;
        return token.Type switch
        {
            JTokenType.Null or JTokenType.Undefined => null,
            JTokenType.String => (string?)token,
            _ => token.ToString(),
        };
    }
}
