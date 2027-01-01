import json, pathlib

E = pathlib.Path(r"C:\dgps4-a45\work\tam24_m45\evidence")
j = json.loads((E / "solo_M1Massage_a42fix.json").read_text(encoding="utf-8"))
marker = "/trees/solo_M1Massage_a42fix/"
fixed = {}
for k, v in j["per_file_errors"].items():
    kk = k.replace("\\", "/")
    kk = kk.split(marker, 1)[1] if marker in kk else kk
    fixed[kk] = v
fz = sum(1 for k in j["per_file_markers"] if fixed.get(k, 0) == 0 and j["per_file_markers"][k] == 0)
mtones = sorted(k for k in j["per_file_markers"] if fixed.get(k, 0) == 0 and j["per_file_markers"][k] > 0)
print("normalized: errors", j["errors"], "files_with_errors", len(fixed), "zero_error", j["sources"] - len(fixed),
      "true zero+0mk", fz, "markers", sum(j["per_file_markers"].values()), "marker-only", len(mtones), mtones)
rec = json.loads((E / "m1massage_fix_variants.json").read_text(encoding="utf-8"))
rec["a42_style_explicit_ctor_fix"]["solo_compile_normalized"] = {
    "sources": j["sources"], "refs": j["refs"], "errors": j["errors"], "files_with_errors": len(fixed),
    "files_zero_error": j["sources"] - len(fixed), "files_zero_error_zero_markers_true": fz,
    "markers_total": sum(j["per_file_markers"].values()), "hard_markers_total": 0,
    "marker_only_zero_error_files": len(mtones),
}
rec["a42_style_explicit_ctor_fix"]["note"] = ("solo_compile.file_zero_error_zero_markers in raw compile_real JSON is inflated "
                                               "by the nested-key artifact; normalized true value is %d." % fz)
(E / "m1massage_fix_variants.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
print("updated")
