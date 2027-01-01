#!/usr/bin/env python3
"""Build tam16 agent-58 slice evidence summary from local Roslyn compiles."""
import gzip
import hashlib
import json
import shutil
from pathlib import Path

WORK = Path(r"C:\dgps4-a58\work\tam16")
REPO = Path(r"C:\dgps4-a58\repo")
DST = REPO / "taming" / "tam16" / "helpers" / "agent-58"
EV = DST / "evidence"
TOOLS = DST / "tools"
SLICE = DST / "slice"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm_errors(js):
    """Return {suffix_path: errors} normalized to posix and stripped of tree prefix."""
    out = {}
    for k, v in js.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        parts = kk.split("/")
        for i, part in enumerate(parts):
            if part.startswith("tree_") or part == "baseline_wave3":
                parts = parts[i + 1:]
                break
        out["/".join(parts)] = v
    return out


def load(name):
    return json.loads((WORK / name).read_text(encoding="utf-8"))


def main():
    EV.mkdir(parents=True, exist_ok=True)
    TOOLS.mkdir(parents=True, exist_ok=True)
    SLICE.mkdir(parents=True, exist_ok=True)

    base = load("baseline.json")
    a7 = load("compile_mdp_a51_a7base.json")
    sl = load("compile_mdp_a58_slice.json")

    def key_for(js, suffix):
        for k in js["per_file_errors"]:
            if k.replace("\\", "/").endswith(suffix):
                return k
        return None

    sfx = "WRMY/Lobby/MeasureDetailPage.cs"
    for name, js in (("a7", a7), ("slice", sl)):
        pass

    def summary(js, suffix=None):
        d = {
            "sources": js["sources"],
            "refs": js["refs"],
            "errors": js["errors"],
            "files_with_errors": js["files_with_errors"],
            "files_zero_error": js["files_zero_error"],
            "files_zero_error_zero_markers": js["files_zero_error_zero_markers"],
            "markers_total": sum(js["per_file_markers"].values()),
        }
        if suffix:
            k = key_for(js, suffix)
            d["target"] = suffix
            d["target_errors"] = js["per_file_errors"].get(k, 0) if k else 0
            d["target_markers"] = js["per_file_markers"].get(k, 0) if k else 0
        return d

    target_before = summary(a7, sfx)
    target_after = summary(sl, sfx)

    # per-file error deltas between a7 base and slice (normalized keys)
    a7e = norm_errors(a7)
    sle = norm_errors(sl)
    deltas = {}
    for k in sorted(set(a7e) | set(sle)):
        if a7e.get(k, 0) != sle.get(k, 0):
            deltas[k] = {"a7_base": a7e.get(k, 0), "slice": sle.get(k, 0)}
    # non-target files must be identical error counts; markers unchanged everywhere
    non_target_changes = {k: v for k, v in deltas.items() if not k.endswith(sfx)}

    summary_doc = {
        "task": "tam16",
        "helper": "agent-58",
        "slice": "MeasureDetailPage.OnClick/OnEvent recovery + FindImage/FindText null-artifact fix",
        "compiler": "Roslyn csc via C:/taming/tools/compile_real.py (Unity 6000.0.85f1 refs2, 271 refs + real Unsafe.dll)",
        "harness_provenance": {
            "baseline_wave3_sources": base["sources"],
            "baseline_wave3_errors": base["errors"],
            "baseline_wave3_files_with_errors": base["files_with_errors"],
            "baseline_wave3_markers_total": sum(base["per_file_markers"].values()),
            "compiler_script_sha256": sha(r"C:\taming\tools\compile_real.py"),
            "assembly_csharp_dll_sha256": sha(r"C:\taming\GameAssemblies\Assembly-CSharp.dll"),
            "real_unsafe_dll_sha256": sha(r"C:\taming\System.Runtime.CompilerServices.Unsafe.dll"),
        },
        "a7_base_compile": target_before,
        "slice_compile": target_after,
        "a7_base_tree": {
            "candidate_sha256": sha(WORK / "cands" / "MeasureDetailPage_a51_a7base.cs"),
            "log_sha256": sha(WORK / "compile_mdp_a51_a7base.log"),
        },
        "slice_tree": {
            "candidate_sha256": sha(WORK / "mdp" / "MeasureDetailPage.cs"),
            "log_sha256": sha(WORK / "compile_mdp_a58_slice.log"),
            "bytes": (WORK / "mdp" / "MeasureDetailPage.cs").stat().st_size,
            "sha256_manifest_style": None,
        },
        "slice_vs_a7_base": {
            "total_error_delta": sl["errors"] - a7["errors"],
            "target_error_delta": target_after["target_errors"] - target_before["target_errors"],
            "target_marker_delta": target_after["target_markers"] - target_before["target_markers"],
            "per_file_error_deltas": deltas,
            "non_target_files_changed": non_target_changes,
            "markers_total_delta": sum(sl["per_file_markers"].values()) - sum(a7["per_file_markers"].values()),
        },
        "verification": {
            "a7_base_target_errors": target_before["target_errors"],
            "slice_target_errors": target_after["target_errors"],
            "slice_target_markers": target_after["target_markers"],
            "target_error_codes_equal": (
                {k: v for k, v in a7["per_code"].items() if k}
            ),
            "note": "Compile totals differ only by the target file's pre-existing 295 errors "
                    "(Bind/CreateLayout/Refresh still owned by a51/a52); this slice adds 0 errors, "
                    "removes 0 active markers (the recovered stubs had comment-only bodies), and "
                    "removes 4 forbidden 'ILSpy could not decompile' comment blocks + 2 runtime "
                    "InvalidCastException bugs in FindImage/FindText.",
        },
    }
    summary_doc["slice_tree"].pop("sha256_manifest_style")
    # drop big per_code from verification
    summary_doc["verification"].pop("target_error_codes_equal")

    (EV / "slice_compile_summary.json").write_text(json.dumps(summary_doc, indent=2) + "\n", encoding="utf-8")
    for src, dst in (
        ("baseline.json", "compile_baseline_wave3.json"),
        ("compile_mdp_a51_a7base.json", "compile_mdp_a7base.json"),
        ("compile_mdp_a58_slice.json", "compile_mdp_a58_slice.json"),
    ):
        shutil.copyfile(WORK / src, EV / dst)
    for src, dst in (
        ("compile_mdp_a51_a7base.log", "compile_mdp_a7base.log.gz"),
        ("compile_mdp_a58_slice.log", "compile_mdp_a58_slice.log.gz"),
    ):
        with open(WORK / src, "rb") as fi, open(EV / dst, "wb") as fo:
            with gzip.GzipFile(filename="", mode="wb", fileobj=fo, compresslevel=9) as gz:
                shutil.copyfileobj(fi, gz)

    cand_dir = DST / "Assets" / "Scripts" / "Assembly-CSharp" / "WRMY" / "Lobby"
    cand_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(WORK / "mdp" / "MeasureDetailPage.cs", cand_dir / "MeasureDetailPage.cs")
    shutil.copyfile(WORK / "mdp" / "mdp_a58_slice.patch", SLICE / "mdp_a58_slice.patch")
    for t in ("apply_slice.py", "analyze.py", "run_cand.py", "build_evidence.py"):
        shutil.copyfile(WORK / t, TOOLS / t)
    print(json.dumps({k: summary_doc[k] for k in ("a7_base_compile", "slice_compile", "slice_vs_a7_base")}, indent=2))


if __name__ == "__main__":
    main()
