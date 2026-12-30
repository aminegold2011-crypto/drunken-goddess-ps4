#!/usr/bin/env python3
"""Independent overlay verifier for Taming tam05 (agent-54 helper).

Compares a patched Unity project against the NEW-export baseline manifest
(produced by build_baseline.py) and emits a machine-readable PASS/FAIL/WARN
report. Standard library only; read-only.

Checks:
  shaders_replaced        59/59 baseline stubs replaced, meta GUID preserved,
                          declared Shader name preserved (for .shader), real
                          ShaderGraph JSON valid (for .shadergraph)
  properties_superset     replacement .shader Properties cover stub contract
  logical_shader_count    exactly 59 shader assets remain, no dummy bodies,
                          no leftover stub file beside a .shadergraph
  materials_resolve       54/54 mats resolve; m_Shader guid unchanged; fileID
                          matches target kind (4800000 shader, -6465566751694194690 graph)
  srp_materials_shadergraph  the 6 TMP SRP mats point at .shadergraph assets
  metallic_keyword        OUTLINE_ON moved valid->invalid, keywords otherwise same
  material_changes_limited only the 6 SRP mats + Metalic Green changed
  guid_refs_resolved      0 unresolved non-builtin GUID refs
  duplicate_guids         0 duplicate .meta GUIDs
  old_guid_leak           no changed non-script meta uses an old-export GUID
  unwanted_changes        file diff only within allowed overlay paths
  massageroom_pruned      debug MB docs 1108/1388 pruned (or WARN if optional)
  tmp_font_guids_fixed    7 dynamic TMP source GUIDs fixed (or WARN if optional)
  includes                local includes resolve; package includes reported
  shader_name_unique      no duplicate declared Shader names
  shader_find             literal Shader.Find names: no regressions vs baseline
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_snapshot import INCLUDE_RE, read_text, scan_project, sha256_file  # noqa: E402

SHADER_FILEID = 4800000
SHADERGRAPH_FILEID = -6465566751694194690
SRP_SHADER_NAMES = {
    "TextMeshPro/SRP/TMP_SDF-URP Lit",
    "TextMeshPro/SRP/TMP_SDF-HDRP UNLIT",
    "TextMeshPro/SRP/TMP_SDF-HDRP LIT",
}
METALIC_MAT = "Assets/Resources/fonts & materials/LiberationSans SDF - Metalic Green.mat"


class Report:
    def __init__(self):
        self.checks = []

    def add(self, cid, status, message, detail=None):
        self.checks.append({
            "id": cid, "status": status, "message": message,
            "detail": detail if detail is not None else {},
        })

    def summary(self):
        c = {"PASS": 0, "WARN": 0, "FAIL": 0}
        for ch in self.checks:
            c[ch["status"]] += 1
        return c


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def prop_category(type_name):
    """Stub Property types are lossy (Color->Vector, Int/Range->Float, and some
    TMP shaders spell `vector` lowercase), so compare properties by name +
    semantic category, not raw type string."""
    t = (type_name or "").strip()
    tl = t.lower()
    if tl in ("2d", "3d", "cube", "2darray", "3darray"):
        return tl
    if tl in ("float", "int", "integer") or tl.startswith("range"):
        return "float"
    if tl in ("color", "vector"):
        return "color/vector"
    return tl


# Unity built-in include files (shipped inside the Unity editor's
# CGIncludes folder, not exported into the project). Local project includes
# must resolve to files; these names are resolved by the Unity compiler.
UNITY_BUILTIN_INCLUDES = {
    "UnityCG.cginc", "UnityUI.cginc", "UnityShaderVariables.cginc",
    "UnityShaderUtilities.cginc", "HLSLSupport.cginc", "UnityInstancing.cginc",
    "UnityStandardConfig.cginc", "UnityStandardCore.cginc",
    "UnityStandardCoreForward.cginc", "UnityStandardCoreForwardSimple.cginc",
    "UnityStandardInput.cginc", "UnityStandardShadow.cginc",
    "UnityStandardBRDF.cginc", "UnityPBSLighting.cginc",
    "UnityLightingCommon.cginc", "UnityGlobalIllumination.cginc",
    "UnityImageBasedLighting.cginc", "UnityDeferredLibrary.cginc",
    "UnityGBuffer.cginc", "UnityMetaPass.cginc", "UnityReflection.cginc",
    "UnityGC.cginc", "Tessellation.cginc", "AutoLight.cginc", "Lighting.cginc",
    "UnityShaderVariables.cginc", "UnityStandardShadow.cginc",
}


def guid_map_from_snapshot(snap):
    return {v["guid"]: k for k, v in snap.get("shaders", {}).items() if v.get("guid")}


def patched_guid_index(patched):
    idx = {}
    for kind, key in (("shader", "shaders"), ("shadergraph", "shadergraphs")):
        for rel, ent in patched.get(key, {}).items():
            g = ent.get("guid")
            if g:
                idx[g] = (kind, rel, ent)
    return idx


def match_baseline_shaders(baseline, patched):
    """Map each baseline stub -> (patched_kind, patched_rel, patched_entry) or None."""
    by_guid = patched_guid_index(patched)
    p_sh = patched.get("shaders", {})
    p_sg = patched.get("shadergraphs", {})
    out = {}
    for rel, b in sorted(baseline["shaders"].items()):
        guid = b.get("guid")
        hit = by_guid.get(guid)
        if hit:
            out[rel] = hit
            continue
        if rel in p_sh:
            out[rel] = ("shader", rel, p_sh[rel])
            continue
        stem = rel[:-len(".shader")]
        g_rel = stem + ".shadergraph"
        if g_rel in p_sg:
            out[rel] = ("shadergraph", g_rel, p_sg[g_rel])
            continue
        out[rel] = None
    return out


def allowed_change_rules(baseline, patched, srp_mats_rel, allow_manifest=False):
    """Return dict of allowed modified/added/removed path predicates + sets."""
    base_files = set(baseline.get("_file_hashes", {}))
    stub_rels = set(baseline["shaders"].keys())
    allowed_modified = set(stub_rels) | set(srp_mats_rel) | {METALIC_MAT, "Assets/Scenes/MassageRoom.unity"}
    # metas of modified shaders (guid must stay) are allowed to change formatting only
    for r in list(stub_rels):
        allowed_modified.add(r + ".meta")
    if allow_manifest:
        allowed_modified.add("Packages/manifest.json")

    def is_allowed_modified(rel):
        if rel in allowed_modified:
            return True
        # .shadergraph.meta replacing .shader.meta is handled as add+remove
        if rel.startswith("Assets/Shader/") and rel.endswith(".meta"):
            target = rel[:-5]
            if target not in base_files and (target.endswith(".shader") or target.endswith(".hlsl")
                                             or target.endswith(".cginc") or target.endswith(".json")):
                return True  # meta for added include/shadergraph handled in added
            if target in stub_rels:
                return True
        return False

    def is_allowed_added(rel):
        if rel.startswith("Assets/Shader/"):
            return True
        if allow_manifest and rel == "Packages/manifest.json":
            return True
        return False

    return is_allowed_modified, is_allowed_added


def check_shaders(baseline, patched, rep):
    matches = match_baseline_shaders(baseline, patched)
    missing, dummy, name_bad, guid_bad, graph_bad, prop_missing, prop_type_bad = [], [], [], [], [], [], []
    prop_added = {}
    prop_raw_type_changes = {}
    for rel, b in sorted(baseline["shaders"].items()):
        hit = matches.get(rel)
        if hit is None:
            missing.append({"rel": rel, "expected_guid": b.get("guid")})
            continue
        kind, prel, p = hit
        if kind == "shader" and p.get("dummy"):
            dummy.append(prel)
        if b.get("guid") and p.get("guid") != b.get("guid"):
            guid_bad.append({"baseline": rel, "baseline_guid": b["guid"], "patched": prel,
                             "patched_guid": p.get("guid")})
        if kind == "shader":
            if (p.get("name") or "") != (b.get("name") or ""):
                name_bad.append({"rel": prel, "expected": b.get("name"), "actual": p.get("name")})
            b_props = {x[0]: x[1] for x in b.get("properties", [])}
            p_props = {x[0]: x[1] for x in p.get("properties", [])}
            miss = sorted(set(b_props) - set(p_props))
            if miss:
                prop_missing.append({"rel": prel,
                                     "missing": [[n, b_props[n]] for n in miss]})
            mismatch = []
            raw_changes = {}
            for name in sorted(set(b_props) & set(p_props)):
                bc, pc = prop_category(b_props[name]), prop_category(p_props[name])
                if bc != pc:
                    mismatch.append({"name": name, "stub_type": b_props[name],
                                     "replacement_type": p_props[name],
                                     "stub_category": bc, "replacement_category": pc})
                elif b_props[name] != p_props[name]:
                    raw_changes[name] = [b_props[name], p_props[name]]
            if mismatch:
                prop_type_bad.append({"rel": prel, "mismatch": mismatch})
            if raw_changes:
                prop_raw_type_changes[prel] = raw_changes
            extra = sorted(n for n in set(p_props) - set(b_props))
            if extra:
                prop_added[prel] = extra
        else:
            if not p.get("json_valid"):
                graph_bad.append(prel)
    detail = {
        "matches": {rel: (hit[0] + ":" + hit[1]) if hit else None for rel, hit in matches.items()},
        "missing": missing,
        "dummy": dummy,
        "declared_name_mismatch": name_bad,
        "guid_mismatch": guid_bad,
        "invalid_shadergraph_json": graph_bad,
        "properties_missing": prop_missing,
        "properties_type_mismatch": prop_type_bad,
        "properties_type_lossy_stub_equivalent": prop_raw_type_changes,
        "properties_added_count": sum(len(v) for v in prop_added.values()),
        "shadergraphs": sorted(hit[1] for hit in matches.values() if hit and hit[0] == "shadergraph"),
        "shadergraph_objects": {rel: ent.get("json_objects") for rel, ent in sorted(patched.get("shadergraphs", {}).items())},
        "shadergraph_parse_errors": {rel: ent.get("parse_error") for rel, ent in sorted(patched.get("shadergraphs", {}).items()) if ent.get("parse_error")},
    }
    rep.add("shaders_replaced", "PASS" if not (missing or dummy or name_bad or guid_bad or graph_bad) else "FAIL",
            "59 baseline stubs matched; missing=%d dummy=%d name_mismatch=%d guid_mismatch=%d graph_bad=%d" % (
                len(missing), len(dummy), len(name_bad), len(guid_bad), len(graph_bad)), detail)
    ok_props = not (prop_missing or prop_type_bad)
    rep.add("properties_superset", "PASS" if ok_props else "FAIL",
            "stub Properties missing=%d type-mismatch=%d; %d extra upstream properties total" % (
                len(prop_missing), len(prop_type_bad), detail["properties_added_count"]),
            {"missing": prop_missing[:10], "type_mismatch": prop_type_bad[:10],
             "lossy_type_equivalent_files": len(prop_raw_type_changes),
             "added_sample": dict(list(prop_added.items())[:5])})

    # leftover stub file beside converted shadergraph
    leftover = []
    for rel, hit in matches.items():
        if hit and hit[0] == "shadergraph" and rel in patched.get("shaders", {}):
            leftover.append(rel)
    rep.add("no_leftover_stub_beside_graph", "PASS" if not leftover else "FAIL",
            "old stub .shader files remaining beside .shadergraph: %d" % len(leftover),
            {"leftover": leftover})

    # total shader assets
    total = len(patched.get("shaders", {})) + len(patched.get("shadergraphs", {}))
    dummy_total = sum(1 for v in patched.get("shaders", {}).values() if v.get("dummy"))
    ok = (total == len(baseline["shaders"])) and dummy_total == 0
    rep.add("logical_shader_count", "PASS" if ok else "FAIL",
            "patched shader assets=%d (expected %d), dummy bodies=%d" % (
                total, len(baseline["shaders"]), dummy_total),
            {"shader_files": len(patched.get("shaders", {})),
             "shadergraph_files": len(patched.get("shadergraphs", {}))})


def check_materials(baseline, patched, rep):
    by_guid = patched_guid_index(patched)
    base_m = baseline["materials"]
    pm = patched["materials"]
    base_name_by_shader_guid = {sh.get("guid"): sh.get("name") for sh in baseline["shaders"].values()}
    unresolved, fileid_bad, guid_changed, srp_ok, srp_bad = [], [], [], [], []
    changed_other = []
    changed_allowed = []
    for rel, b in sorted(base_m.items()):
        p = pm.get(rel)
        if p is None:
            unresolved.append({"rel": rel, "reason": "missing material"})
            continue
        if b.get("shader_guid") != p.get("shader_guid"):
            guid_changed.append({"rel": rel, "before": b.get("shader_guid"), "after": p.get("shader_guid")})
        hit = by_guid.get(p.get("shader_guid"))
        if hit is None:
            unresolved.append({"rel": rel, "guid": p.get("shader_guid")})
            continue
        kind, target_rel, target = hit
        expected_fid = SHADERGRAPH_FILEID if kind == "shadergraph" else SHADER_FILEID
        fid_ok = (p.get("shader_fileid") == expected_fid)
        if not fid_ok:
            fileid_bad.append({"rel": rel, "shader_kind": kind, "actual": p.get("shader_fileid"),
                               "expected": expected_fid, "target": target_rel})
        is_srp = base_name_by_shader_guid.get(b.get("shader_guid")) in SRP_SHADER_NAMES
        if is_srp:
            if kind == "shadergraph" and fid_ok:
                srp_ok.append(rel)
            else:
                srp_bad.append({"rel": rel, "kind": kind, "fileid": p.get("shader_fileid"),
                                "target": target_rel})
        # compare fields
        diff_fields = []
        for f in ("name", "shader_guid", "shader_fileid", "valid_keywords", "invalid_keywords", "sha256"):
            if b.get(f) != p.get(f):
                diff_fields.append(f)
        if diff_fields:
            if rel == METALIC_MAT:
                changed_allowed.append({"rel": rel, "fields": diff_fields})
            elif is_srp and set(diff_fields) <= {"shader_fileid", "sha256"}:
                changed_allowed.append({"rel": rel, "fields": diff_fields})
            else:
                changed_other.append({"rel": rel, "fields": diff_fields,
                                      "before": {f: b.get(f) for f in diff_fields},
                                      "after": {f: p.get(f) for f in diff_fields}})
    rep.add("materials_resolve", "PASS" if not (unresolved or fileid_bad or guid_changed) else "FAIL",
            "materials=%d unresolved=%d fileid_bad=%d shader_guid_changed=%d" % (
                len(pm), len(unresolved), len(fileid_bad), len(guid_changed)),
            {"unresolved": unresolved[:10], "fileid_bad": fileid_bad[:10],
             "shader_guid_changed": guid_changed[:10]})
    rep.add("srp_materials_shadergraph", "PASS" if not srp_bad else "FAIL",
            "SRP mats on ShaderGraph with main-shader fileID: %d/%d" % (
                len(srp_ok), len(srp_ok) + len(srp_bad)),
            {"ok": sorted(srp_ok), "bad": srp_bad})
    # Metalic Green keyword check (only when the baseline carries this material)
    if METALIC_MAT in base_m:
        b = base_m.get(METALIC_MAT)
        p = pm.get(METALIC_MAT)
        ok = False
        detail = {}
        if b and p:
            bv, bi = set(b.get("valid_keywords") or []), set(b.get("invalid_keywords") or [])
            pv, pi = set(p.get("valid_keywords") or []), set(p.get("invalid_keywords") or [])
            ok = ("OUTLINE_ON" in bv and "OUTLINE_ON" in pi and "OUTLINE_ON" not in pv
                  and pv == (bv - {"OUTLINE_ON"})
                  and pi == (bi | {"OUTLINE_ON"}))
            detail = {"before_valid": sorted(bv), "before_invalid": sorted(bi),
                      "after_valid": sorted(pv), "after_invalid": sorted(pi),
                      "before_sha256": b.get("sha256"), "after_sha256": p.get("sha256")}
        rep.add("metalic_keyword", "PASS" if ok else "FAIL",
                "OUTLINE_ON moved valid->invalid on LiberationSans SDF - Metalic Green.mat" if ok
                else "OUTLINE_ON keyword fix not applied or unexpected keyword change", detail)
    rep.add("material_changes_limited", "PASS" if not changed_other else "FAIL",
            "allowed material changes=%d, unexpected material changes=%d" % (
                len(changed_allowed), len(changed_other)),
            {"allowed": changed_allowed, "unexpected": changed_other[:10]})


def check_guid_integrity(baseline, patched, rep, old_leak_guids, known_unresolved):
    # unresolved refs
    unresolved = patched.get("unresolved_refs", [])
    known_hits = [u for u in unresolved if (u["file"], u["guid"]) in known_unresolved]
    other = [u for u in unresolved if (u["file"], u["guid"]) not in known_unresolved]
    if not unresolved:
        rep.add("guid_refs_resolved", "PASS", "0 unresolved non-builtin GUID references", {})
    elif other:
        rep.add("guid_refs_resolved", "FAIL",
                "unresolved GUID refs=%d (%d unexpected, %d known MassageRoom debug)" % (
                    len(unresolved), len(other), len(known_hits)),
                {"unexpected": other[:10], "known": known_hits})
    else:
        rep.add("guid_refs_resolved", "WARN",
                "%d unresolved refs, all are the 2 known MassageRoom debug scripts (prune pending/optional)" % len(unresolved),
                {"known": known_hits})
    dup = patched.get("duplicate_guids", [])
    rep.add("duplicate_guids", "PASS" if not dup else "FAIL",
            "duplicate meta GUID count=%d" % len(dup), {"duplicates": dup[:10]})
    # old GUID leak: scan patched metas for old changed guids
    leaks = []
    if old_leak_guids:
        for g in old_leak_guids:
            if g in patched.get("_guid_to_rel", {}):
                leaks.append({"guid": g, "rel": patched["_guid_to_rel"][g]})
    rep.add("old_guid_leak", "PASS" if not leaks else "FAIL",
            "old-export changed-GUID leaks in patched project: %d" % len(leaks),
            {"leaks": leaks[:20]})


def check_file_diff(baseline, patched, rep, allow_manifest=False, allow_tmp_fix=False,
                    allowed_added_prefixes=("Assets/Shader/",)):
    bh = baseline.get("_file_hashes", {})
    ph = patched.get("file_hashes", {})
    added = sorted(set(ph) - set(bh))
    removed = sorted(set(bh) - set(ph))
    modified = sorted(k for k in set(bh) & set(ph) if bh[k] != ph[k])
    stub_rels = set(baseline["shaders"].keys())
    allowed_mat_rels = {METALIC_MAT} | set(SRP_MAT_RELS)
    allowed_tmp_rels = {f["rel"] for f in baseline.get("tmp_fonts", []) if f.get("mode") == 1}
    unexpected_modified = []
    for rel in modified:
        if rel in stub_rels:
            continue
        if rel in allowed_mat_rels:
            continue
        if rel == "Assets/Scenes/MassageRoom.unity":
            continue
        if allow_tmp_fix and rel in allowed_tmp_rels:
            continue
        if rel.endswith(".meta") and rel[:-5] in stub_rels:
            # shader meta content may only change if GUID preserved; verified elsewhere
            continue
        if allow_manifest and rel == "Packages/manifest.json":
            continue
        unexpected_modified.append(rel)
    unexpected_added = []
    for rel in added:
        if any(rel.startswith(p) for p in allowed_added_prefixes):
            continue
        if allow_manifest and rel == "Packages/manifest.json":
            continue
        unexpected_added.append(rel)
    unexpected_removed = []
    converted_stems = set()
    for rel in stub_rels:
        stem = rel[:-len(".shader")]
        if (stem + ".shadergraph") in ph:
            converted_stems.add(stem)
    for rel in removed:
        if rel in stub_rels and rel[:-len(".shader")] in converted_stems:
            continue
        if rel.endswith(".shader.meta") and rel[:-len(".shader.meta")] in converted_stems:
            continue
        unexpected_removed.append(rel)
    detail = {
        "added_count": len(added), "removed_count": len(removed), "modified_count": len(modified),
        "added": added, "removed": removed, "modified": modified,
        "unexpected_added": unexpected_added, "unexpected_removed": unexpected_removed,
        "unexpected_modified": unexpected_modified,
    }
    ok = not (unexpected_added or unexpected_removed or unexpected_modified)
    rep.add("unexpected_changes", "PASS" if ok else "FAIL",
            "file diff: modified=%d added=%d removed=%d unexpected=%d" % (
                len(modified), len(added), len(removed),
                len(unexpected_added) + len(unexpected_removed) + len(unexpected_modified)), detail)
    return {"added": added, "removed": removed, "modified": modified}


SRP_MAT_RELS = set()


def check_massageroom(baseline, patched, rep, require_prune, expected_sha=None):
    bmr = baseline.get("massageroom", {})
    pmr = patched.get("massageroom", {})
    before_docs = sorted(d.get("doc") for d in bmr.get("unresolved_script_docs", [])) if bmr else []
    after_docs = sorted(d.get("doc") for d in pmr.get("unresolved_script_docs", []))
    after_scriptless = sorted(d.get("doc") for d in pmr.get("scriptless_docs", []))
    pruned = (after_docs == [] and before_docs == [1108, 1388])
    sha_match = None
    if expected_sha:
        sha_match = (pmr.get("sha256") == expected_sha)
    detail = {
        "baseline_sha256": bmr.get("sha256"), "patched_sha256": pmr.get("sha256"),
        "baseline_unresolved_docs": before_docs, "patched_unresolved_docs": after_docs,
        "patched_scriptless_docs": after_scriptless,
        "expected_sha256": expected_sha, "expected_sha_match": sha_match,
    }
    if pruned and (sha_match is not False):
        status = "PASS"
        msg = "MassageRoom debug MB docs 1108/1388 pruned; scriptless docs preserved=%s" % after_scriptless
    else:
        status = "FAIL" if require_prune else "WARN"
        msg = "MassageRoom prune not fully applied (unresolved docs=%s, expected_sha_match=%s)" % (
            after_docs, sha_match)
    rep.add("massageroom_pruned", status, msg, detail)


def check_tmp_fonts(patched, rep, require_fix):
    dyn = [f for f in patched.get("tmp_fonts", []) if f.get("mode") == 1]
    mismatch = [f for f in dyn if f.get("mismatch") or f.get("creation_mismatch")]
    detail = {"dynamic_count": len(dyn), "mismatch": [
        {"rel": f["rel"], "ref_guid": f.get("ref_guid"), "stored_guid": f.get("stored_guid"),
         "creation_guid": f.get("creation_guid")} for f in mismatch]}
    if not mismatch and len(dyn) == 7:
        rep.add("tmp_font_guids_fixed", "PASS", "7/7 dynamic TMP font source GUIDs match resolved refs", detail)
    else:
        rep.add("tmp_font_guids_fixed", "FAIL" if require_fix else "WARN",
                "dynamic TMP font stored-guid mismatches=%d/%d (separate D1 patch scope)" % (
                    len(mismatch), len(dyn)), detail)


def collect_includes(patched, project):
    """Return list of (from_rel, include) for shaders and added HLSL/CGINC files."""
    pairs = []
    for rel, sh in patched.get("shaders", {}).items():
        for inc in sh.get("includes", []):
            pairs.append((rel, inc))
    for rel, _ in sorted(patched.get("file_hashes", {}).items()):
        low = rel.lower()
        if low.endswith((".hlsl", ".cginc", ".h", ".shader")):
            if low.endswith(".shader"):
                continue
            p = os.path.join(project, *rel.split("/"))
            try:
                txt = read_text(p)
            except OSError:
                continue
            for inc in INCLUDE_RE.findall(txt):
                pairs.append((rel, inc))
    return pairs


def check_includes(patched, project, manifest_deps, rep, require_packages):
    pairs = collect_includes(patched, project)
    local_total = local_unresolved = builtin_total = 0
    unresolved = []
    builtin_names = {}
    pkg_counter = {}
    for from_rel, inc in pairs:
        if inc.startswith("Packages/"):
            parts = inc.split("/")
            pkg = parts[1] if len(parts) > 1 else inc
            pkg_counter[pkg] = pkg_counter.get(pkg, 0) + 1
            continue
        # Builtin Unity include names (no slash) are resolved by the Unity
        # compiler from the editor's CGIncludes folder, not from the project.
        if "/" not in inc and inc in UNITY_BUILTIN_INCLUDES:
            builtin_total += 1
            builtin_names[inc] = builtin_names.get(inc, 0) + 1
            continue
        local_total += 1
        cands = [
            os.path.join(os.path.dirname(from_rel).replace("\\", "/"), inc),
            inc,
            "Assets/Shader/" + inc,
            "Assets/Shader/Includes/" + inc,
        ]
        found = False
        for c in cands:
            c = os.path.normpath(c).replace(os.sep, "/")
            if c in patched["file_hashes"] or os.path.isfile(os.path.join(project, *c.split("/"))):
                found = True
                break
        if not found:
            local_unresolved += 1
            unresolved.append({"from": from_rel, "include": inc})
    pkg_missing = sorted(p for p in pkg_counter if p not in manifest_deps)
    pkg_present = sorted(p for p in pkg_counter if p in manifest_deps)
    local_status = "PASS" if local_unresolved == 0 else "FAIL"
    rep.add("includes_local", local_status,
            "relative #include directives=%d unresolved=%d; Unity-builtin includes=%d (%s)" % (
                local_total, local_unresolved, builtin_total,
                ", ".join("%s x%d" % (k, v) for k, v in sorted(builtin_names.items())) or "none"),
            {"unresolved": unresolved[:20], "relative_total": local_total,
             "builtin_directives": builtin_total, "builtin_names": builtin_names})
    if not pkg_counter:
        pkg_status = "PASS"
    elif pkg_missing and require_packages:
        pkg_status = "FAIL"
    elif pkg_missing:
        pkg_status = "WARN"
    else:
        pkg_status = "PASS"
    rep.add("includes_packages", pkg_status,
            "Packages/ includes: %d directives across %d packages; missing from manifest: %s" % (
                sum(pkg_counter.values()), len(pkg_counter), ", ".join(pkg_missing) or "none"),
            {"package_include_counts": pkg_counter, "missing_from_manifest": pkg_missing,
             "present_in_manifest": pkg_present})


def check_shader_names(patched, baseline, rep):
    by_name = {}
    for rel, sh in patched.get("shaders", {}).items():
        nm = sh.get("name")
        by_name.setdefault(nm, []).append(rel)
    dups = {k: v for k, v in by_name.items() if len(v) > 1}
    rep.add("shader_name_unique", "PASS" if not dups else "FAIL",
            "duplicate declared Shader names: %d" % len(dups), {"duplicates": dups})
    base_names = {sh.get("name") for sh in baseline["shaders"].values()}
    patched_names = set(by_name)
    # graphs have no ShaderLab name; exclude baseline names that became shadergraphs
    matches = match_baseline_shaders(baseline, patched)
    became_graph = {baseline["shaders"][rel]["name"] for rel, hit in matches.items()
                    if hit and hit[0] == "shadergraph"}
    missing_names = sorted(base_names - patched_names - became_graph)
    extra_names = sorted(patched_names - base_names)
    rep.add("shader_names_preserved", "PASS" if not missing_names else "FAIL",
            "missing declared names=%d extra=%d (graphs converted=%d)" % (
                len(missing_names), len(extra_names), len(became_graph)),
            {"missing": missing_names, "extra": extra_names, "became_graph": sorted(became_graph)})
    # Shader.Find literals
    sf = patched.get("shader_find_literals", {})
    regress = sorted(k for k in sf if k in base_names and k not in patched_names and k not in became_graph)
    unknown = sorted(k for k in sf if k not in base_names and k not in patched_names)
    status = "FAIL" if regress else "WARN" if unknown else "PASS"
    rep.add("shader_find", status,
            "Shader.Find literals=%d regressions=%d pre-existing-unknown=%s" % (
                len(sf), len(regress), unknown),
            {"regressions": regress, "pre_existing_unknown": unknown,
             "literal_files": sf})


def verify(baseline, file_hashes, patched, project, old_leak_guids=None,
           require_prune=False, require_tmp_fix=False, require_packages=False,
           allow_manifest=False, expected_massageroom_sha=None, baseline_files=None,
           allowed_added_prefixes=("Assets/Shader/",)):
    baseline = dict(baseline)
    baseline["_file_hashes"] = file_hashes
    patched = dict(patched)
    patched["_guid_to_rel"] = {v["guid"]: k for k, v in patched.get("shaders", {}).items() if v.get("guid")}
    for k, v in patched.get("shadergraphs", {}).items():
        if v.get("guid"):
            patched["_guid_to_rel"][v["guid"]] = k

    # srp mats rels from baseline metadata
    repl = Report()
    global SRP_MAT_RELS
    base_name_by_shader_guid = {sh.get("guid"): sh.get("name") for sh in baseline["shaders"].values()}
    SRP_MAT_RELS = {rel for rel, m in baseline["materials"].items()
                    if base_name_by_shader_guid.get(m.get("shader_guid")) in SRP_SHADER_NAMES}
    check_shaders(baseline, patched, repl)
    check_materials(baseline, patched, repl)
    known_unresolved = set()
    for d in baseline.get("massageroom", {}).get("unresolved_script_docs", []):
        known_unresolved.add(("Assets/Scenes/MassageRoom.unity", d["guid"]))
    check_guid_integrity(baseline, patched, repl, old_leak_guids or set(), known_unresolved)
    diff = check_file_diff(baseline, patched, repl, allow_manifest=allow_manifest,
                           allow_tmp_fix=require_tmp_fix,
                           allowed_added_prefixes=allowed_added_prefixes)
    check_massageroom(baseline, patched, repl, require_prune, expected_massageroom_sha)
    check_tmp_fonts(patched, repl, require_tmp_fix)
    manifest_deps = set()
    mpath = os.path.join(project, "Packages", "manifest.json")
    if os.path.isfile(mpath):
        try:
            manifest_deps = set(load_json(mpath).get("dependencies", {}))
        except Exception:
            manifest_deps = set()
    check_includes(patched, project, manifest_deps, repl, require_packages)
    check_shader_names(patched, baseline, repl)
    summary = repl.summary()
    return {
        "schema": "agent54-tam05-overlay-verification/1",
        "project": project,
        "options": {
            "require_prune": require_prune, "require_tmp_fix": require_tmp_fix,
            "require_packages": require_packages, "allow_manifest": allow_manifest,
            "expected_massageroom_sha256": expected_massageroom_sha,
        },
        "summary": summary,
        "exit_code": 0 if summary["FAIL"] == 0 else 1,
        "file_diff": diff,
        "checks": repl.checks,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Verify a tam05 shader/material/GUID overlay")
    ap.add_argument("--baseline", required=True, help="baseline_new_export.json")
    ap.add_argument("--baseline-files", required=True, help="baseline_files_sha256.json")
    ap.add_argument("--project", required=True, help="patched prepared project dir")
    ap.add_argument("--old-deltas", help="old_vs_new_guid_deltas.json for old-GUID leak check")
    ap.add_argument("--out", required=True)
    ap.add_argument("--require-prune", action="store_true")
    ap.add_argument("--require-tmp-fix", action="store_true")
    ap.add_argument("--require-packages", action="store_true")
    ap.add_argument("--allow-manifest", action="store_true")
    ap.add_argument("--expected-massageroom-sha256", default=None)
    ap.add_argument("--allow-added-prefix", action="append", default=None,
                    help="extra allowed added-file prefix (repeatable; Assets/Shader/ always allowed)")
    args = ap.parse_args(argv)
    added_prefixes = tuple(sorted(set(["Assets/Shader/"] + (args.allow_added_prefix or []))))
    baseline = load_json(args.baseline)
    file_hashes = load_json(args.baseline_files)["files"]
    patched = scan_project(args.project, hash_all_files=True)
    old_leaks = set()
    if args.old_deltas:
        od = load_json(args.old_deltas)
        for row in od.get("shader_rows", []):
            if row.get("old_guid") and row.get("new_guid") and row["old_guid"] != row["new_guid"]:
                old_leaks.add(row["old_guid"])
        for row in od.get("material_rows", []):
            if row.get("old_guid") and row.get("new_guid") and row["old_guid"] != row["new_guid"]:
                old_leaks.add(row["old_guid"])
    report = verify(
        baseline, file_hashes, patched, os.path.abspath(args.project),
        old_leak_guids=old_leaks, require_prune=args.require_prune,
        require_tmp_fix=args.require_tmp_fix, require_packages=args.require_packages,
        allow_manifest=args.allow_manifest,
        expected_massageroom_sha=args.expected_massageroom_sha256,
        allowed_added_prefixes=added_prefixes,
    )
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, indent=1, sort_keys=True)
        fh.write("\n")
    for ch in report["checks"]:
        print("%-4s %-28s %s" % (ch["status"], ch["id"], ch["message"]))
    print("SUMMARY", json.dumps(report["summary"], sort_keys=True), "exit", report["exit_code"])
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
