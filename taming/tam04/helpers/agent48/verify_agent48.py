#!/usr/bin/env python3
"""Build the agent-48 plugin/DLL/meta evidence matrix and verify it.

Scope (tam04 helper slice, disjoint from taming/project/ overlay):
  * plugin DLL inventory in the raw AssetRipper export (run 52768422933)
  * prepared UnityProject after scripts/taming/prepare_project.py
  * prepared UnityProject after applying the owner overlay (agent-56/tam04)
  * duplicate AssemblyInfo / UnityEngine.UnityConsentModule handling
  * scene / asset references to plugin DLL GUIDs and the copy-only overlay
    infeasibility proof for the "delete 19-21 plugin DLLs" proposal.

Modes
-----
Scan mode (needs the extracted projects; writes evidence/project_scan.json):
  python verify_agent48.py --scan \
      --baseline-project C:/taming/new-UnityProject-8a37e22 \
      --post-project C:/taming/new-UnityProject-post-a48 \
      --post-4fcdb10-project C:/taming/new-UnityProject-post-4fcdb10

Verify mode (default; reads evidence/*.json, writes plugin_dll_matrix.{json,md}):
  python verify_agent48.py

Exit code 0 only if every assertion passes.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_EVIDENCE = os.path.join(HERE, "evidence")

SCAN_EXTS = (".unity", ".prefab", ".asset", ".mat", ".controller", ".anim",
             ".overrideController", ".mixer", ".playable", ".spriteatlas",
             ".mask", ".shadervariants", ".renderTexture", ".terrainlayer",
             ".physicMaterial", ".physicsMaterial2D", ".brush", ".guiskin",
             ".fontsettings", ".preset", ".lighting", ".flare", ".cubemap",
             ".signal", ".shadergraph", ".shadersubgraph", ".vfx")

GUID_RE = re.compile(r"^guid: ([0-9a-f]{32})", re.M)
MS_RE = re.compile(r"m_Script: \{[^}]*\}")
MS_GUID_RE = re.compile(r"guid: ([0-9a-f]{32})")

# validate_taming_project.py policy constants (scripts/taming/validate_taming_project.py
# @ 8a37e22 and 4fcdb10): len(plugin_dlls) >= 20 required; Editor disabled forbidden.
MIN_PLUGIN_DLLS = 20


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def guid_from_assembly_name(asm_name):
    # Unity meta guid = .NET Guid(md5(assemblyName)) as 32 lowercase hex chars
    # (byte-swapped first three fields = uuid.UUID(bytes_le=...)).
    return uuid.UUID(bytes_le=hashlib.md5(asm_name.encode("utf-8")).digest()).hex


def scan_project(project):
    """Read-only structural scan of a prepared UnityProject."""
    metas = {}
    dup_metas = []
    assets = os.path.join(project, "Assets")
    for dp, _dn, fn in os.walk(assets):
        for f in fn:
            if not f.endswith(".meta"):
                continue
            p = os.path.join(dp, f)
            text = open(p, encoding="utf-8", errors="replace").read()
            m = GUID_RE.search(text)
            if not m:
                continue
            g = m.group(1)
            rel = os.path.relpath(p, project).replace("\\", "/")
            if g in metas:
                dup_metas.append([g, metas[g], rel])
            metas[g] = rel

    dll_guid = {}
    plugins_dir = os.path.join(assets, "Plugins")
    dlls = []
    if os.path.isdir(plugins_dir):
        for f in sorted(os.listdir(plugins_dir)):
            if f.lower().endswith(".dll"):
                dlls.append(f)
                metap = os.path.join(plugins_dir, f + ".meta")
                if os.path.isfile(metap):
                    m = GUID_RE.search(open(metap, encoding="utf-8", errors="replace").read())
                    if m:
                        dll_guid[m.group(1)] = f

    cs_files = []
    cs_missing_meta = []
    cs_meta_present = 0
    scenes = []
    for dp, _dn, fn in os.walk(assets):
        for f in fn:
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, project).replace("\\", "/")
            if f.endswith(".cs"):
                cs_files.append(rel)
                if os.path.isfile(p + ".meta"):
                    cs_meta_present += 1
                else:
                    cs_missing_meta.append(rel)
            elif f.endswith(".unity"):
                scenes.append(rel)

    cs_metas = [rel for rel in metas.values() if rel.endswith(".cs.meta")]
    orphan_cs_metas = [rel for rel in cs_metas
                       if not os.path.isfile(os.path.join(project, rel[:-5]))]

    refs_ext = collections.defaultdict(lambda: collections.Counter())
    for dp, _dn, fn in os.walk(assets):
        for f in fn:
            if not f.lower().endswith(SCAN_EXTS):
                continue
            p = os.path.join(dp, f)
            ext = os.path.splitext(f)[1].lower()
            text = open(p, encoding="utf-8", errors="replace").read()
            for g, dll in dll_guid.items():
                n = len(re.findall(r"guid: " + re.escape(g) + r"\b", text))
                if n:
                    refs_ext[dll][ext] += n

    m_script_total = 0
    m_script_dll = 0
    m_script_cs = 0
    m_script_other = 0
    m_script_unresolved = 0
    scriptless = 0
    scene_dll_refs = collections.Counter()
    for rel in scenes:
        text = open(os.path.join(project, rel), encoding="utf-8", errors="replace").read()
        for m in MS_RE.finditer(text):
            s = m.group(0)
            m_script_total += 1
            gm = MS_GUID_RE.search(s)
            if not gm:
                scriptless += 1
                m_script_unresolved += 1
                continue
            g = gm.group(1)
            if g not in metas:
                m_script_unresolved += 1
                m_script_other += 1
            elif metas[g].endswith(".cs.meta"):
                m_script_cs += 1
            elif metas[g].endswith(".dll.meta"):
                m_script_dll += 1
                dll = os.path.basename(metas[g])[:-5]
                scene_dll_refs[dll] += 1
            else:
                m_script_other += 1

    refs_by_dll = {}
    for dll in dlls:
        c = refs_ext.get(dll, collections.Counter())
        refs_by_dll[dll] = {
            "total": sum(c.values()),
            "unity": c.get(".unity", 0),
            "prefab": c.get(".prefab", 0),
            "asset": c.get(".asset", 0),
            "other": sum(v for k, v in c.items() if k not in (".unity", ".prefab", ".asset")),
        }

    return {
        "meta_files": len(metas),
        "meta_distinct_guids": len(metas),
        "meta_duplicate_guids": dup_metas,
        "cs_count": len(cs_files),
        "cs_meta_present": cs_meta_present,
        "cs_missing_meta": len(cs_missing_meta),
        "cs_meta_files": len(cs_metas),
        "orphan_cs_metas": orphan_cs_metas,
        "scenes": len(scenes),
        "scene_list": sorted(scenes),
        "m_script_total": m_script_total,
        "m_script_dll": m_script_dll,
        "m_script_cs": m_script_cs,
        "m_script_other": m_script_other,
        "m_script_unresolved": m_script_unresolved,
        "scriptless": scriptless,
        "scene_dll_refs": dict(sorted(scene_dll_refs.items())),
        "refs_by_extension": refs_by_dll,
        "refs_total_all_ext": sum(v["total"] for v in refs_by_dll.values()),
        "refs_total_unity": sum(v["unity"] for v in refs_by_dll.values()),
        "refs_total_prefab": sum(v["prefab"] for v in refs_by_dll.values()),
        "refs_total_asset": sum(v["asset"] for v in refs_by_dll.values()),
        "referenced_dlls_any": sorted(d for d, v in refs_by_dll.items() if v["total"]),
        "referenced_dlls_scene": sorted(d for d, v in refs_by_dll.items() if v["unity"]),
        "dll_list": dlls,
    }


def cmd_scan(args):
    out = {"tool": "verify_agent48.py --scan"}
    if args.baseline_project:
        out["baseline_8a37e22"] = scan_project(args.baseline_project)
    if args.post_project:
        out["post_overlay_a794459_8a37e22"] = scan_project(args.post_project)
    if args.post_4fcdb10_project:
        out["post_overlay_a794459_4fcdb10"] = scan_project(args.post_4fcdb10_project)
    os.makedirs(args.evidence_dir, exist_ok=True)
    dst = os.path.join(args.evidence_dir, "project_scan.json")
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
        fh.write("\n")
    for k, v in out.items():
        if k == "tool":
            continue
        print("%s: metas=%d cs=%d cs_missing_meta=%d cs_meta=%d orphan_cs_meta=%d scenes=%d m_Script=%d (dll=%d cs=%d unresolved=%d scriptless=%d) dll_refs_all=%d unity=%d prefab=%d asset=%d" % (
            k, v["meta_files"], v["cs_count"], v["cs_missing_meta"], v["cs_meta_files"],
            len(v["orphan_cs_metas"]), v["scenes"], v["m_script_total"], v["m_script_dll"],
            v["m_script_cs"], v["m_script_unresolved"], v["scriptless"],
            v["refs_total_all_ext"], v["refs_total_unity"], v["refs_total_prefab"], v["refs_total_asset"]))
    print("wrote", dst)
    return 0


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def build_matrix(raw, pre, post, scan_post, ref_types):
    raw_by = {e["file"]: e for e in raw["dlls"]}
    pre_by = {e["file"]: e for e in pre["dlls"]}
    post_by = {e["file"]: e for e in post["dlls"]}
    rows = []
    order = {"upm_package": 0, "empty_stub": 1, "il2cpp_generated": 2,
             "third_party": 3, "engine_module": 4}
    for name in sorted(pre_by, key=lambda n: (order.get(pre_by[n]["classification"], 9), n)):
        b = pre_by[name]
        a = post_by[name]
        r = raw_by.get(name)
        refs_ext = (scan_post or {}).get("refs_by_extension", {}).get(name, {})
        fileid_types = []
        for fid in b["refs"].get("fileids", []):
            types = ref_types.get(b["guid"], {}).get(str(fid["fileID"]), [])
            fileid_types.append({"fileID": fid["fileID"], "count": fid["count"], "types": types})
        rows.append({
            "file": name,
            "bytes": b["bytes"],
            "sha256": b["sha256"],
            "guid": b["guid"],
            "guid_formula_ok": guid_from_assembly_name(name[:-4]) == b["guid"],
            "classification": b["classification"],
            "recommended_action": b["recommended_action"],
            "package": b.get("package"),
            "package_version": b.get("package_version"),
            "asmdef": b.get("asmdef"),
            "assembly": b.get("assembly"),
            "provider": b.get("provider"),
            "notes": b.get("notes", ""),
            "stub": b.get("stub", {}),
            "raw_export_present": r is not None,
            "raw_meta_editor_enabled": ((r or {}).get("meta") or {}).get("platform_editor_enabled"),
            "raw_meta_any_enabled": ((r or {}).get("meta") or {}).get("platform_any_enabled"),
            "prepared_meta_editor_enabled": (b.get("meta") or {}).get("platform_editor_enabled"),
            "prepared_meta_any_enabled": (b.get("meta") or {}).get("platform_any_enabled"),
            "post_meta_editor_enabled": (a.get("meta") or {}).get("platform_editor_enabled"),
            "post_meta_any_enabled": (a.get("meta") or {}).get("platform_any_enabled"),
            "dll_sha_unchanged_post": a["sha256"] == b["sha256"],
            "guid_unchanged_post": a["guid"] == b["guid"],
            "refs_total": a["refs"]["guid_refs_total"],
            "refs_files": a["refs"]["file_count"],
            "refs_unity": refs_ext.get("unity"),
            "refs_prefab": refs_ext.get("prefab"),
            "refs_asset": refs_ext.get("asset"),
            "refs_by_fileID": fileid_types,
        })
    # dropped engine module from raw export
    dropped = []
    for name, e in raw_by.items():
        if name not in pre_by:
            dropped.append({
                "file": name,
                "bytes": e["bytes"],
                "sha256": e["sha256"],
                "guid": e["guid"],
                "classification": e["classification"],
                "recommended_action": e["recommended_action"],
                "stub": e.get("stub", {}),
                "raw_meta_editor_enabled": (e.get("meta") or {}).get("platform_editor_enabled"),
                "raw_refs_total": e["refs"]["guid_refs_total"],
            })
    return {"tool": "verify_agent48.py", "rows": rows, "raw_only_dropped": dropped}


def matrix_markdown(matrix):
    lines = []
    lines.append("### Plugin DLL matrix - prepared baseline (CI prepare_project@8a37e22) vs owner overlay (agent-56/tam04 a794459)")
    lines.append("")
    lines.append("Source export: `taming-unity-export` artifact `18249570915`, run `52768422933`; raw export has 25 DLLs, prepared project 24 (engine module dropped), overlay 24 (no DLL payloads, 24 `.dll.meta` replacements).")
    lines.append("")
    lines.append("| DLL | Bytes | Meta GUID | Raw Ed | Prep Ed/Any | Post Ed/Any | Class / action | Package | Stub (typedefs/methods, IL, empty, MNF) | Refs total (scene/prefab/asset) | Refs by fileID (types) |")
    lines.append("|---|---:|---|---|---|---|---|---|---|---|---|")
    for r in matrix["rows"]:
        st = r["stub"]
        stub = "%s/%s (IL %s, empty %s, MNF %s)" % (
            st.get("typedefs"), st.get("methods"), st.get("il_methods"),
            st.get("empty_or_ret_only"), st.get("method_not_found_strings"))
        refs = "%d (%s/%s/%s)" % (
            r["refs_total"],
            "-" if r["refs_unity"] is None else r["refs_unity"],
            "-" if r["refs_prefab"] is None else r["refs_prefab"],
            "-" if r["refs_asset"] is None else r["refs_asset"])
        fid_parts = []
        for f in sorted(r["refs_by_fileID"], key=lambda x: -x["count"]):
            fid_parts.append("%s x%s [%s]" % (f["fileID"], f["count"], ", ".join(f["types"]) or "UNMAPPED"))
        fid_txt = "; ".join(fid_parts) if fid_parts else "-"
        if len(fid_txt) > 220:
            fid_txt = fid_txt[:217] + "..."
        pkg = r["package"] or "-"
        if r["package_version"]:
            pkg += " " + r["package_version"]
        lines.append("| `%s` | %d | `%s` | %s | %s/%s | %s/%s | %s / %s | %s | %s | %s | %s |" % (
            r["file"], r["bytes"], r["guid"], r["raw_meta_editor_enabled"],
            r["prepared_meta_editor_enabled"], r["prepared_meta_any_enabled"],
            r["post_meta_editor_enabled"], r["post_meta_any_enabled"],
            r["classification"], r["recommended_action"], pkg, stub, refs, fid_txt))
    lines.append("")
    lines.append("### Dropped from raw export before the overlay (prepare_project.py DROP_FILES)")
    lines.append("")
    lines.append("| DLL | Bytes | Meta GUID | Class | Raw Ed | Raw refs | Stub |")
    lines.append("|---|---:|---|---|---|---:|---|")
    for d in matrix["raw_only_dropped"]:
        st = d["stub"]
        lines.append("| `%s` | %d | `%s` | %s / %s | %s | %d | %s/%s (IL %s, empty %s) |" % (
            d["file"], d["bytes"], d["guid"], d["classification"], d["recommended_action"],
            d["raw_meta_editor_enabled"], d["raw_refs_total"],
            st.get("typedefs"), st.get("methods"), st.get("il_methods"), st.get("empty_or_ret_only")))
    lines.append("")
    return "\n".join(lines)


def run_checks(ev, raw, pre, post, scan, scan_doc, baseline):
    checks = []

    def chk(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})

    # --- raw export ---
    chk("raw.dll_count_25", raw["dll_count"] == 25, raw["dll_count"])
    cat = collections.Counter((e["classification"], e["recommended_action"]) for e in raw["dlls"])
    chk("raw.categories_19_upm_1_empty_1_generated_3_thirdparty_1_engine",
        cat == {("upm_package", "delete"): 19, ("empty_stub", "delete_recommended"): 1,
                ("il2cpp_generated", "delete_recommended"): 1, ("third_party", "keep"): 3,
                ("engine_module", "delete"): 1}, dict(cat))
    chk("raw.metas_single_template_all_editor_0_any_1",
        raw["meta"]["normalized_template_count"] == 1
        and all(e["meta"] and e["meta"]["platform_editor_enabled"] == 0
                and e["meta"]["platform_any_enabled"] == 1 for e in raw["dlls"])
        and raw["meta"]["distinct_guids"] == 25 and not raw["meta"]["dlls_missing_meta"],
        raw["meta"])
    chk("raw.guid_formula_25_of_25",
        all(guid_from_assembly_name(e["file"][:-4]) == e["guid"] for e in raw["dlls"]),
        sum(1 for e in raw["dlls"] if guid_from_assembly_name(e["file"][:-4]) == e["guid"]))
    ai = raw["assembly_info"]
    chk("raw.assemblyinfo_2_identical_files_130B_AssemblyVersion_only",
        len(ai["files"]) == 2
        and all(f["bytes"] == 130 and f["attributes"] == ["AssemblyVersion"]
                and f["sha256"] == "d22a60bf5ec1732d361798e77474f1fe3a190c6d75fbf587c6ca31b6c1bad488"
                for f in ai["files"])
        and ai["files"][0]["sha256"] == ai["files"][1]["sha256"]
        and list(ai["duplicate_attribute_names"]) == ["AssemblyVersion"],
        ai)
    chk("raw.consent_module_present_dll_and_meta",
        raw["consent_module"]["dll_present"] and raw["consent_module"]["meta_present"],
        raw["consent_module"])

    # --- prepared baseline (8a37e22) ---
    chk("prepared.dll_count_24", pre["dll_count"] == 24, pre["dll_count"])
    catp = collections.Counter((e["classification"], e["recommended_action"]) for e in pre["dlls"])
    chk("prepared.categories_19_upm_1_empty_1_generated_3_thirdparty",
        catp == {("upm_package", "delete"): 19, ("empty_stub", "delete_recommended"): 1,
                 ("il2cpp_generated", "delete_recommended"): 1, ("third_party", "keep"): 3},
        dict(catp))
    chk("prepared.assemblyinfo_dropped_0_files_0_attrs",
        len(pre["assembly_info"]["files"]) == 0 and len(pre["assembly_info"]["assembly_attribute_sites"]) == 0,
        (len(pre["assembly_info"]["files"]), len(pre["assembly_info"]["assembly_attribute_sites"])))
    chk("prepared.consent_module_absent",
        not pre["consent_module"]["dll_present"] and not pre["consent_module"]["meta_present"],
        pre["consent_module"])
    chk("prepared.all_24_metas_editor_1_any_1_no_missing",
        all(e["meta"] and e["meta"]["platform_editor_enabled"] == 1
            and e["meta"]["platform_any_enabled"] == 1 for e in pre["dlls"])
        and not pre["meta"]["dlls_missing_meta"] and pre["meta"]["distinct_guids"] == 24,
        pre["meta"])
    chk("prepared.guid_formula_24_of_24",
        all(guid_from_assembly_name(e["file"][:-4]) == e["guid"] for e in pre["dlls"]),
        sum(1 for e in pre["dlls"] if guid_from_assembly_name(e["file"][:-4]) == e["guid"]))
    pre_by = {e["file"]: e for e in pre["dlls"]}
    raw_by = {e["file"]: e for e in raw["dlls"]}
    chk("prepared.equals_raw_minus_consent_bytes_and_guid",
        set(pre_by) == set(raw_by) - {"UnityEngine.UnityConsentModule.dll"}
        and all(pre_by[n]["sha256"] == raw_by[n]["sha256"] and pre_by[n]["guid"] == raw_by[n]["guid"] for n in pre_by),
        len(pre_by))
    chk("prepared.pre_checks_5_of_5",
        len(pre["checks"]) == 5 and all(c["ok"] for c in pre["checks"]),
        [(c["name"], c["ok"]) for c in pre["checks"]])

    # --- post overlay (owner agent-56/tam04 a794459) ---
    post_by = {e["file"]: e for e in post["dlls"]}
    chk("post.dll_count_24_same_set", post["dll_count"] == 24 and set(post_by) == set(pre_by), post["dll_count"])
    chk("post.all_dll_bytes_and_guids_identical_to_prepared",
        all(post_by[n]["sha256"] == pre_by[n]["sha256"] and post_by[n]["guid"] == pre_by[n]["guid"] for n in pre_by),
        sum(1 for n in pre_by if post_by[n]["sha256"] == pre_by[n]["sha256"] and post_by[n]["guid"] == pre_by[n]["guid"]))
    chk("post.all_24_metas_editor_1_any_1_and_same_template",
        all(e["meta"] and e["meta"]["platform_editor_enabled"] == 1
            and e["meta"]["platform_any_enabled"] == 1 for e in post["dlls"])
        and post["meta"]["normalized_template_count"] == 1
        and post["meta"]["template_hashes"] == pre["meta"]["template_hashes"]
        and not post["meta"]["dlls_missing_meta"],
        (post["meta"]["template_hashes"], post["meta"]["normalized_template_count"]))
    chk("post.refs_identical_to_prepared",
        all(post_by[n]["refs"]["guid_refs_total"] == pre_by[n]["refs"]["guid_refs_total"] for n in pre_by),
        sum(e["refs"]["guid_refs_total"] for e in post["dlls"]))
    chk("post.assemblyinfo_and_consent_absent",
        len(post["assembly_info"]["files"]) == 0 and len(post["assembly_info"]["assembly_attribute_sites"]) == 0
        and not post["consent_module"]["dll_present"] and not post["consent_module"]["meta_present"],
        (len(post["assembly_info"]["files"]), post["consent_module"]))
    chk("post.pre_checks_5_of_5",
        len(post["checks"]) == 5 and all(c["ok"] for c in post["checks"]),
        [(c["name"], c["ok"]) for c in post["checks"]])

    # --- reference accounting from audits ---
    total_refs = sum(e["refs"]["guid_refs_total"] for e in post["dlls"])
    upm = [e for e in post["dlls"] if e["classification"] == "upm_package"]
    kept = [e for e in post["dlls"] if e["recommended_action"] == "keep"]
    stubs = [e for e in post["dlls"] if e["classification"] in ("empty_stub", "il2cpp_generated")]
    upm_refs = sum(e["refs"]["guid_refs_total"] for e in upm)
    kept_refs = sum(e["refs"]["guid_refs_total"] for e in kept)
    stub_refs = sum(e["refs"]["guid_refs_total"] for e in stubs)
    chk("refs.total_2902_upm_2846_kept_56_stubs_0",
        (total_refs, upm_refs, kept_refs, stub_refs) == (2902, 2846, 56, 0),
        (total_refs, upm_refs, kept_refs, stub_refs))
    referenced = [e["file"] for e in post["dlls"] if e["refs"]["guid_refs_total"] > 0]
    chk("refs.8_dlls_referenced_projectwide",
        sorted(referenced) == sorted(["DOTween.dll", "Unity.InputSystem.dll", "Unity.RenderPipelines.Core.Runtime.dll",
                                      "Unity.RenderPipelines.Universal.2D.Runtime.dll", "Unity.RenderPipelines.Universal.Runtime.dll",
                                      "Unity.TextMeshPro.dll", "UnityEngine.UI.dll", "spine-unity.dll"]),
        referenced)
    chk("refs.0_unmapped_fileID_types_in_plugin_ref_types",
        not any("UNMAPPED" in t["types"] for e in post["dlls"] for t in e["refs"]["fileids"]),
        sum(len(e["refs"]["fileids"]) for e in post["dlls"]))

    # --- on-disk project scan (if evidence/project_scan.json present) ---
    if scan_doc:
        b = scan_doc.get("baseline_8a37e22")
        p = scan_doc.get("post_overlay_a794459_8a37e22")
        p4 = scan_doc.get("post_overlay_a794459_4fcdb10")
        if b:
            chk("scan.baseline_8a37e22_397cs_3552metas_68_missing_cs_meta",
                (b["cs_count"], b["meta_files"], b["cs_missing_meta"]) == (397, 3552, 68)
                and not b["meta_duplicate_guids"],
                (b["cs_count"], b["meta_files"], b["cs_missing_meta"]))
            chk("scan.baseline_scene_m_script_2687_2178dll_504cs_5unresolved_3scriptless",
                (b["m_script_total"], b["m_script_dll"], b["m_script_cs"], b["m_script_unresolved"], b["scriptless"])
                == (2687, 2178, 504, 5, 3),
                (b["m_script_total"], b["m_script_dll"], b["m_script_cs"], b["m_script_unresolved"], b["scriptless"]))
        if p:
            chk("scan.post_8a37e22_397cs_3620metas_0_missing_0_orphan_meta",
                (p["cs_count"], p["meta_files"], p["cs_missing_meta"]) == (397, 3620, 0)
                and not p["orphan_cs_metas"] and not p["meta_duplicate_guids"],
                (p["cs_count"], p["meta_files"], p["cs_missing_meta"], p["orphan_cs_metas"]))
            chk("scan.post_scene_m_script_2682_2178dll_504cs_0_unresolved",
                (p["m_script_total"], p["m_script_dll"], p["m_script_cs"], p["m_script_unresolved"], p["scriptless"])
                == (2682, 2178, 504, 0, 0),
                (p["m_script_total"], p["m_script_dll"], p["m_script_cs"], p["m_script_unresolved"], p["scriptless"]))
            chk("scan.post_refs_ext_2902_2178_643_81",
                (p["refs_total_all_ext"], p["refs_total_unity"], p["refs_total_prefab"], p["refs_total_asset"])
                == (2902, 2178, 643, 81),
                (p["refs_total_all_ext"], p["refs_total_unity"], p["refs_total_prefab"], p["refs_total_asset"]))
            chk("scan.post_6_dll_guids_referenced_in_scenes",
                sorted(p["referenced_dlls_scene"]) == sorted([
                    "Unity.InputSystem.dll", "Unity.RenderPipelines.Universal.2D.Runtime.dll",
                    "Unity.RenderPipelines.Universal.Runtime.dll", "Unity.TextMeshPro.dll",
                    "UnityEngine.UI.dll", "spine-unity.dll"]),
                p["referenced_dlls_scene"])
            # infeasibility proof using actual scan numbers
            upm_names = {e["file"] for e in upm}
            scene_upm = sum(v for k, v in p["scene_dll_refs"].items() if k in upm_names)
            chk("proof.deleting_5_scene_referenced_upm_dlls_orphans_2149_scene_m_script",
                scene_upm == 2149, scene_upm)
            chk("proof.remaining_plugin_dlls_after_delete_19_is_5_below_min20",
                24 - 19 == 5 and 5 < MIN_PLUGIN_DLLS, (24 - 19, MIN_PLUGIN_DLLS))
            chk("proof.remaining_plugin_dlls_after_delete_19_plus_2_is_3_below_min20",
                24 - 21 == 3 and 3 < MIN_PLUGIN_DLLS, (24 - 21, MIN_PLUGIN_DLLS))
        if p4:
            chk("scan.post_4fcdb10_396cs_orphan_meta_present_ci_drift",
                p4["cs_count"] == 396 and len(p4["orphan_cs_metas"]) == 1
                and p4["orphan_cs_metas"][0] == "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta",
                (p4["cs_count"], p4["orphan_cs_metas"]))
    return checks


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true", help="scan extracted projects and write evidence/project_scan.json")
    ap.add_argument("--baseline-project")
    ap.add_argument("--post-project")
    ap.add_argument("--post-4fcdb10-project")
    ap.add_argument("--evidence-dir", default=DEFAULT_EVIDENCE)
    args = ap.parse_args(argv)
    if args.scan:
        return cmd_scan(args)

    ev = args.evidence_dir
    raw = load_json(os.path.join(ev, "raw_export_audit.json"))["raw_export"]
    pre = load_json(os.path.join(ev, "baseline_prepared_audit.json"))["project"]
    post = load_json(os.path.join(ev, "post_overlay_audit.json"))["project"]
    scan_path = os.path.join(ev, "project_scan.json")
    scan_doc = load_json(scan_path) if os.path.isfile(scan_path) else None
    scan_post = None
    if scan_doc and "post_overlay_a794459_8a37e22" in scan_doc:
        scan_post = scan_doc["post_overlay_a794459_8a37e22"]
    ref_types_path = os.path.join(HERE, "plugin_ref_types.json")
    ref_types = load_json(ref_types_path) if os.path.isfile(ref_types_path) else {}

    matrix = build_matrix(raw, pre, post, scan_post, ref_types)
    mj = os.path.join(ev, "plugin_dll_matrix.json")
    mm = os.path.join(ev, "plugin_dll_matrix.md")
    with open(mj, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(matrix, fh, indent=1, sort_keys=False)
        fh.write("\n")
    with open(mm, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(matrix_markdown(matrix))
        fh.write("\n")

    baseline = {}
    bp = os.path.join(ev, "baseline.json")
    if os.path.isfile(bp):
        baseline = load_json(bp)
    checks = run_checks(ev, raw, pre, post, scan_post, scan_doc, baseline)
    failed = [c for c in checks if not c["ok"]]
    result = {"tool": "verify_agent48.py", "checks_total": len(checks),
              "checks_passed": len(checks) - len(failed), "checks_failed": len(failed),
              "checks": checks}
    with open(os.path.join(ev, "matrix_verify.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, indent=1)
        fh.write("\n")
    for c in checks:
        print("[%s] %s - %s" % ("PASS" if c["ok"] else "FAIL", c["name"], c["detail"]))
    print("matrix verify: %d/%d PASS, %d FAIL" % (len(checks) - len(failed), len(checks), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
