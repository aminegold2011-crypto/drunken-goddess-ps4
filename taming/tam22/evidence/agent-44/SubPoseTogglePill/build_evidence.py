#!/usr/bin/env python3
r"""Build tam22 round-2 evidence for SubPoseTogglePill.cs (agent-44).

Reads the fresh full-tree Roslyn compiles produced by C:\taming\tools\compile_real.py
(baseline_w3 and runs/agent44_subpose), verifies exact conservation, and writes
manifest/verification/evidence files into the repo canonical + helper mirror dirs.
"""
import collections
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(r"C:\dgps4-a44")
W = ROOT / "work" / "tam22"
BASE = W / "baseline_w3"
RUN = W / "runs" / "agent44_subpose"
OUT = W / "out"
REPO = ROOT / "repo"
TARGET = "SubPoseTogglePill.cs"
OVERRIDE = REPO / "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs"
EV_CANON = REPO / "taming/tam22/evidence/agent-44/SubPoseTogglePill"
EV_MIRROR = REPO / "taming/tam22/helpers/agent-44/evidence/SubPoseTogglePill"
BASE_PREFIX = "work/tam22/baseline_w3"
RUN_PREFIX = "work/tam22/runs/agent44_subpose"
HARD = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
ACTIVE = ("//IL_", "NoteDecompilerIssue", "Method not found @")
RX = re.compile(r"^(.*?)\((\d+),(\d+)\): error (CS\d+): (.*?)(?: \[.*\])?$")


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm(d, prefix):
    out = {}
    for k, v in d.items():
        k = k.replace("\\", "/")
        if k.startswith(prefix + "/"):
            k = k[len(prefix) + 1:]
        out[k] = v
    return out


def count_markers(p):
    t = Path(p).read_text(encoding="utf-8", errors="replace")
    return (sum(t.count(x) for x in ACTIVE), sum(t.count(x) for x in HARD))


def scan_tree(root):
    active = {}
    hard = {}
    for p in sorted(root.rglob("*.cs")):
        rel = str(p.relative_to(root)).replace("\\", "/")
        a, h = count_markers(p)
        if a:
            active[rel] = a
        if h:
            hard[rel] = h
    return active, hard


def parse_codes(log_path, target_line=None):
    txt = Path(log_path).read_text(encoding="utf-8", errors="replace")
    lines = [l for l in txt.splitlines() if ": error CS" in l]
    if target_line is not None:
        lines = [l for l in lines if target_line in l]
    c = collections.Counter()
    for l in lines:
        m = RX.match(l)
        if m:
            c[m.group(4)] += 1
    return lines, dict(c.most_common())


def main():
    b = json.loads((OUT / "baseline.json").read_text())
    a = json.loads((OUT / "after_subpose.json").read_text())
    be = norm(b["per_file_errors"], BASE_PREFIX)
    ae = norm(a["per_file_errors"], RUN_PREFIX)
    bm = norm(b["per_file_markers"], BASE_PREFIX)
    am = norm(a["per_file_markers"], RUN_PREFIX)

    t_before_e, t_after_e = be.get(TARGET, 0), ae.get(TARGET, 0)
    t_before_m, t_after_m = bm.get(TARGET, 0), am.get(TARGET, 0)
    assert t_after_e == 0 and t_after_m == 0, (t_after_e, t_after_m)

    b_lines, b_codes = parse_codes(OUT / "baseline.log", TARGET + "(")
    a_lines_all, a_codes = parse_codes(OUT / "after_subpose.log")
    assert len(b_lines) == t_before_e, (len(b_lines), t_before_e)
    assert len(a_lines_all) == a["errors"], (len(a_lines_all), a["errors"])
    after_target_lines = [l for l in a_lines_all if TARGET + "(" in l]
    assert not after_target_lines
    a_lines = [l for l in a_lines_all if "runs\\agent44_subpose\\" in l or "runs/agent44_subpose/" in l]
    assert len(a_lines) == a["errors"]

    regs, imps = [], []
    for f in sorted(set(be) | set(ae) | set(bm) | set(am)):
        if f == TARGET:
            continue
        if ae.get(f, 0) > be.get(f, 0) or am.get(f, 0) > bm.get(f, 0):
            regs.append({"path": f, "before_errors": be.get(f, 0), "after_errors": ae.get(f, 0),
                         "before_markers": bm.get(f, 0), "after_markers": am.get(f, 0)})
        elif ae.get(f, 0) < be.get(f, 0) or am.get(f, 0) < bm.get(f, 0):
            imps.append({"path": f, "before_errors": be.get(f, 0), "after_errors": ae.get(f, 0),
                         "before_markers": bm.get(f, 0), "after_markers": am.get(f, 0)})

    other_diff = []
    other_total = 0
    for p in sorted(BASE.rglob("*.cs")):
        rel = p.relative_to(BASE)
        if str(rel).replace("\\", "/") == TARGET:
            continue
        other_total += 1
        q = RUN / rel
        if not q.exists() or sha256(p) != sha256(q):
            other_diff.append(str(rel).replace("\\", "/"))
    assert other_total == 387 and not other_diff

    _, b_hard = scan_tree(BASE)
    _, a_hard = scan_tree(RUN)
    assert not b_hard and not a_hard, (b_hard, a_hard)

    ov = OVERRIDE
    ov_sha = sha256(ov)
    base_sha = sha256(BASE / TARGET)
    ov_bytes = ov.stat().st_size
    ov_lines = len(ov.read_text(encoding="utf-8").splitlines())
    base_bytes = (BASE / TARGET).stat().st_size
    base_lines = len((BASE / TARGET).read_text(encoding="utf-8", errors="replace").splitlines())
    ov_active, ov_hard = count_markers(ov)
    assert ov_active == 0 and ov_hard == 0
    assert sha256(RUN / TARGET) == ov_sha

    b_total_m = sum(bm.values())
    a_total_m = sum(am.values())
    assembly = Path(r"C:\taming\GameAssemblies\Assembly-CSharp.dll")
    il_dump = W / "il" / "SubPoseTogglePill.il"
    ilspy_file = Path(r"C:\taming\ilspy_all\SubPoseTogglePill.cs")

    method_rvas = {
        "get_ToLower": "0xa72ac", "get_OwnerVisible": "0xa7304", "Attach": "0xa73b4",
        "Build": "0xa74f8", "NewChild": "0xa84d0", "Refresh": "0xa86c0",
        "OnRectTransformDimensionsChange": "0xa8794", "Relayout": "0xa87a8",
        "FitRadius": "0xa8924", "SetOffset": "0xa8a78", "OnDestroy": "0xa8b00",
        "get_Chevron": "0xa8b48", "SegmentDistance": "0xa8d9c", ".ctor": "0xa8fa4",
        ".cctor": "0xa8fb8",
    }
    hypotheses = [
        ".cctor: all four static Colors are stored from uninitialized local 0 in the lift (ldloc 0); no Color constructor operands or constants survive. HYPOTHESIS palette from sibling UI classes / serialized MassageRoom.unity fields (not IL-recovered): FillColor=FaceController.toggleColor (0.16470589,0.12156863,0.10980392,0.8509804); BorderColor=ModeRuleHint.borderColor/SelfActions.panelBorderColor (0.3529412,0.24313726,0.16862746,1); TextColor=FaceController.toggleTextColor (0.95686275,0.85490197,0.72156864,1); ArrowRed=TargetManager.painColor (1,0.3019608,0.36862746,1).",
        "get_OwnerVisible: owner == null -> true, else owner.gameObject.activeInHierarchy; trailing NullReferenceException return path taken as a lifted null-guard artifact.",
        "get_Chevron: pixel position construction dropped (x/y loop counters used); segment x constants 6/24/40 survive, y coordinates lost -> reconstructed (6,24),(24,6),(40,24); white RGB + clamped alpha color reconstructed from one surviving 1.0f component; Sprite.Create Rect (0,0,48,30) and pivot (0.5,0.5) reconstructed.",
        "Build: transform -> RectTransform cast normalized from lifted GetType/null-guard blocks; reparent localScale (lost Vector3 components) = Vector3.one; leftEdge = anchoredPosition.x - pivot.x*sizeDelta.x and centerY = anchoredPosition.y + (0.5f - pivot.y)*sizeDelta.y (component reads lost); pivot reset = Vector2.zero; fill rect anchorMin/anchorMax/offsetMin/offsetMax = Vector2.zero; RectOffset 4th arg (bottom) = 0; mirrored icon scale = (-1,1,1) (z lost, kept 1).",
        "Relayout: first FitRadius radius drops its rect field load -> rect.height * 0.5f (matches pill border and the inner fill radius height*0.5f - BorderWidth); anchoredPosition operands dropped (uninitialized Vector2 local) -> (leftEdge + offset.x, centerY - rect.height*0.5f + offset.y), using all three fields and the third rect fetch before the store.",
        "FitRadius: IL reads private Image::m_Sprite directly; public image.sprite getter returns the same field.",
        "SetOffset: Vector2 component loads for value - offset lost (unmanaged-memory note); reconstructed as Vector2 subtraction and sqrMagnitude; update when !(9.9999994e-11f > sum), exact float constant 0x2EDBE6FE (float 1e-5f * 1e-5f).",
        "SegmentDistance: Vector2 component subtract/multiply loads typed object and dropped; reconstructed as standard point-to-segment projection/clamp/lerp and (float)Math.Sqrt(dx*dx + dy*dy), whose control flow and Math.Sqrt call survive in IL.",
        "Attach: List<T>.Add inlined in lift (version/_items/_size/AddWithResize) -> All.Add(pill).",
        "NewChild: unresolved native-call notes around params Type[] -> new GameObject(name, typeof(RectTransform)); SetParent(..., false) confirmed.",
        "ToLower: bogus unmanaged-load marker and tautology dropped; labelKey == \"subpose_to_lower\" confirmed.",
    ]

    ev_files = ["compile_before.json", "compile_after.json", "verification.json", "manifest.json",
                "compile_run.txt", "baseline_SubPoseTogglePill_errors.txt", "build_evidence.py",
                "verify_subpose.py", "palette_hypothesis.json"]

    palette_hypothesis = {
        "status": "HYPOTHESIS (not IL-recovered)",
        "reason": "SubPoseTogglePill .cctor IL stores all four static readonly Color fields from uninitialized local 0 (ldloc 0, RVA 0xa8fb8); no Color constructor operands or constants survive in the lift.",
        "scene_provenance": {
            "path": "taming/project/Assets/Scenes/MassageRoom.unity (git commit 259a48ce, tam04 Unity project overlay from original export run 52768422933)",
            "git_blob_sha1": "876f8756829a751fa227d463870d7dd71e8a98eb",
            "bytes": 873642,
            "sha256": "21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c",
            "extraction": "MonoBehaviour docs mapped to baseline_w3/*.cs.meta guids; scene contains no serialized SubPoseTogglePill component (pill is built at runtime), so sibling UI fields are used only as palette evidence.",
        },
        "assignments": {
            "FillColor": {
                "color": [0.16470589, 0.12156863, 0.10980392, 0.8509804],
                "sibling_class": "FaceController", "sibling_field": "toggleColor",
                "scene_doc": "114 &1199",
                "rationale": "same Face/Body toggle UI cluster; dark brown translucent pill/button fill",
            },
            "BorderColor": {
                "color": [0.3529412, 0.24313726, 0.16862746, 1.0],
                "sibling_class": "ModeRuleHint / SelfActions / ArinMood", "sibling_field": "borderColor / panelBorderColor",
                "scene_doc": "114 &1070, &1262, &1109, &1110",
                "rationale": "shared warm brown UI border across recovered original panels",
            },
            "TextColor": {
                "color": [0.95686275, 0.85490197, 0.72156864, 1.0],
                "sibling_class": "FaceController", "sibling_field": "toggleTextColor",
                "scene_doc": "114 &1199",
                "rationale": "same toggle control text cream; also ResultPanel.valueColor and order UI safe color",
            },
            "ArrowRed": {
                "color": [1.0, 0.3019608, 0.36862746, 1.0],
                "sibling_class": "TargetManager", "sibling_field": "painColor",
                "scene_doc": "114 &1439-&1455",
                "rationale": "HUD red accent for red chevron; alternatives in siblings: SelfActions.detectDangerColor / ResultPanel.lossColor (0.8980392,0.3372549,0.3882353,1) and ActionListPanel.footerButtonColor (0.94509804,0.32156864,0.38431373,1)",
            },
        },
    }

    manifest = {
        "schema": "tam22-agent-44-manifest/2",
        "task": "tam22",
        "helper": "agent-44",
        "branch": "agent-44/help-tam22",
        "round": 2,
        "override": {
            "unity_relpath": "Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs",
            "canonical_path": "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs",
            "helper_drop_path": "taming/tam22/helpers/agent-44/Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs",
            "sha256": ov_sha, "bytes": ov_bytes, "lines": ov_lines,
            "baseline_sha256": base_sha, "baseline_bytes": base_bytes, "baseline_lines": base_lines,
            "hypothesis_count": ov.read_text(encoding="utf-8").count("HYPOTHESIS"),
        },
        "il_evidence": {
            "assembly": "Assembly-CSharp.dll (Cpp2IL-recovered IL2CPP assembly, host-only, not committed)",
            "assembly_sha256": sha256(assembly), "assembly_bytes": assembly.stat().st_size,
            "ilspycmd_version": "11.3.0.10298",
            "il_dump": str(il_dump), "il_dump_sha256": sha256(il_dump),
            "il_dump_bytes": il_dump.stat().st_size,
            "il_dump_lines": len(il_dump.read_text(encoding="utf-8", errors="replace").splitlines()),
            "fresh_ilspy_csharp": str(ilspy_file), "fresh_ilspy_bytes": ilspy_file.stat().st_size,
            "fresh_ilspy_lines": len(ilspy_file.read_text(encoding="utf-8", errors="replace").splitlines()),
            "method_rvas": method_rvas,
            "sources": [
                "work/tam22/baseline_w3/SubPoseTogglePill.cs (wave-3 stripped baseline, %d B, %d lines, sha256 %s)" % (base_bytes, base_lines, base_sha),
                "C:\\taming\\ilspy_all\\SubPoseTogglePill.cs (fresh ILSpy 11 decompile)",
                "C:\\dgps4-a44\\work\\tam22\\il\\SubPoseTogglePill.il (ilspycmd -il -t SubPoseTogglePill full class IL dump)",
            ],
        },
        "hypotheses": hypotheses,
        "color_palette_hypothesis": palette_hypothesis,
        "il_loss_blocks": [],
        "evidence_files": ev_files,
    }

    verification = {
        "schema": "tam22-agent-44-roslyn-verification/2",
        "task": "tam22",
        "helper": "agent-44",
        "branch": "agent-44/help-tam22",
        "round": 2,
        "date_utc": "2027-01-01",
        "harness": {
            "compile_script": "C:\\taming\\tools\\compile_real.py",
            "refs_count": 271,
            "baseline_tree": "work/tam22/baseline_w3 (wave-3 merged 388-source tree)",
            "compile_command_base": "python C:\\taming\\tools\\compile_real.py --src C:\\dgps4-a44\\work\\tam22\\baseline_w3 --log ...\\baseline.log --json ...\\baseline.json",
            "compile_command_after": "python C:\\taming\\tools\\compile_real.py --src C:\\dgps4-a44\\work\\tam22\\runs\\agent44_subpose --log ...\\after_subpose.log --json ...\\after_subpose.json",
            "baseline_reproduced_exact": {
                "sources": b["sources"], "refs": b["refs"], "errors": b["errors"],
                "files_with_errors": b["files_with_errors"], "files_zero_error": b["files_zero_error"],
                "files_zero_error_zero_markers": b["files_zero_error_zero_markers"],
            },
        },
        "before": {
            "rc": b["rc"], "sources": b["sources"], "refs": b["refs"], "errors": b["errors"],
            "files_with_errors": b["files_with_errors"], "files_zero_error": b["files_zero_error"],
            "files_zero_error_zero_markers": b["files_zero_error_zero_markers"],
            "markers_total": b_total_m, "hard_markers_total": 0,
            "per_code": b["per_code"],
        },
        "after": {
            "rc": a["rc"], "sources": a["sources"], "refs": a["refs"], "errors": a["errors"],
            "files_with_errors": a["files_with_errors"], "files_zero_error": a["files_zero_error"],
            "files_zero_error_zero_markers": a["files_zero_error_zero_markers"],
            "markers_total": a_total_m, "hard_markers_total": 0,
            "per_code": a["per_code"],
        },
        "target": {
            "file": TARGET,
            "baseline_sha256": base_sha, "override_sha256": ov_sha,
            "bytes": ov_bytes, "lines": ov_lines,
            "before_errors": t_before_e, "after_errors": t_after_e,
            "before_active_markers": t_before_m, "after_active_markers": t_after_m,
            "before_hard_markers": 0, "after_hard_markers": 0,
            "baseline_error_codes": b_codes,
            "baseline_error_lines": b_lines,
            "after_error_lines": after_target_lines,
            "errors_delta": t_after_e - t_before_e,
            "markers_delta": t_after_m - t_before_m,
            "clean": True,
        },
        "conservation": {
            "total_errors_delta": a["errors"] - b["errors"],
            "target_errors_delta": t_after_e - t_before_e,
            "errors_delta_match": (a["errors"] - b["errors"]) == (t_after_e - t_before_e),
            "total_markers_delta": a_total_m - b_total_m,
            "target_markers_delta": t_after_m - t_before_m,
            "markers_delta_match": (a_total_m - b_total_m) == (t_after_m - t_before_m),
            "regressions": regs,
            "non_target_improvements": imps,
            "other_sources_byte_identical_count": other_total,
            "other_sources_different": other_diff,
            "all_targets_clean": True,
            "hard_markers_before": 0,
            "hard_markers_after": 0,
        },
    }
    assert verification["conservation"]["errors_delta_match"]
    assert verification["conservation"]["markers_delta_match"]
    assert not regs and not imps and not other_diff

    run_txt = f"""# tam22 agent-44 SubPoseTogglePill Roslyn verification (fresh, 2027-01-01)

## Commands
python C:\\dgps4-a44\\work\\tam22\\verify_subpose.py
# (copies baseline_w3 -> runs/agent44_subpose, replaces root SubPoseTogglePill.cs,
#  then runs the two compile_real.py commands below)
python C:\\taming\\tools\\compile_real.py --src C:\\dgps4-a44\\work\\tam22\\baseline_w3 --log C:\\dgps4-a44\\work\\tam22\\out\\baseline.log --json C:\\dgps4-a44\\work\\tam22\\out\\baseline.json
python C:\\taming\\tools\\compile_real.py --src C:\\dgps4-a44\\work\\tam22\\runs\\agent44_subpose --log C:\\dgps4-a44\\work\\tam22\\out\\after_subpose.log --json C:\\dgps4-a44\\work\\tam22\\out\\after_subpose.json
python C:\\dgps4-a44\\work\\tam22\\build_evidence_round2.py

## Fresh baseline compile (wave-3 baseline_w3, 388 sources, 271 refs)
rc={b['rc']} sources={b['sources']} refs={b['refs']} errors={b['errors']} files_with_errors={b['files_with_errors']} files_zero_error={b['files_zero_error']} files_zero_error_zero_markers={b['files_zero_error_zero_markers']} markers_total={b_total_m}
SubPoseTogglePill.cs baseline: errors={t_before_e} markers={t_before_m} sha256={base_sha} bytes={base_bytes} lines={base_lines}

## After override compile (388 sources, 271 refs)
rc={a['rc']} sources={a['sources']} refs={a['refs']} errors={a['errors']} files_with_errors={a['files_with_errors']} files_zero_error={a['files_zero_error']} files_zero_error_zero_markers={a['files_zero_error_zero_markers']} markers_total={a_total_m}
TARGET SubPoseTogglePill.cs err {t_before_e} -> {t_after_e} mk {t_before_m} -> {t_after_m} clean=True sha256={ov_sha} bytes={ov_bytes} lines={ov_lines}
regressions={len(regs)} improvements={len(imps)} hard_markers=0 all_clean=True
.cctor static Color palette = HYPOTHESIS (not IL-recovered; see palette_hypothesis.json and header ledger)

## Conservation
errors: {b['errors']} -> {a['errors']} (delta {a['errors'] - b['errors']}, target delta {t_after_e - t_before_e})
markers: {b_total_m} -> {a_total_m} (delta {a_total_m - b_total_m}, target delta {t_after_m - t_before_m})
files_with_errors: {b['files_with_errors']} -> {a['files_with_errors']}; files_zero_error: {b['files_zero_error']} -> {a['files_zero_error']}; zero_error_zero_markers: {b['files_zero_error_zero_markers']} -> {a['files_zero_error_zero_markers']}
other {other_total} .cs files byte-identical: True

## Baseline SubPoseTogglePill.cs error-code histogram
""" + "".join(f"{k}: {v}\n" for k, v in b_codes.items())

    for d in (EV_CANON, EV_MIRROR):
        d.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(OUT / "baseline.json", d / "compile_before.json")
        shutil.copyfile(OUT / "after_subpose.json", d / "compile_after.json")
        (d / "baseline_SubPoseTogglePill_errors.txt").write_text("\n".join(b_lines) + "\n", encoding="utf-8")
        (d / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
        (d / "palette_hypothesis.json").write_text(json.dumps(palette_hypothesis, indent=1) + "\n", encoding="utf-8")
        (d / "verification.json").write_text(json.dumps(verification, indent=1) + "\n", encoding="utf-8")
        (d / "compile_run.txt").write_text(run_txt, encoding="utf-8")
        shutil.copyfile(Path(__file__), d / "build_evidence.py")
        shutil.copyfile(W / "verify_subpose.py", d / "verify_subpose.py")
    # helper drop override mirror
    drop = REPO / "taming/tam22/helpers/agent-44/Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs"
    drop.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ov, drop)
    assert sha256(drop) == ov_sha
    print(json.dumps({
        "override_sha256": ov_sha, "bytes": ov_bytes, "lines": ov_lines,
        "target_before": [t_before_e, t_before_m], "target_after": [t_after_e, t_after_m],
        "totals_before": [b["errors"], b_total_m], "totals_after": [a["errors"], a_total_m],
        "files_with_errors": [b["files_with_errors"], a["files_with_errors"]],
        "files_zero_error": [b["files_zero_error"], a["files_zero_error"]],
        "files_zero_error_zero_markers": [b["files_zero_error_zero_markers"], a["files_zero_error_zero_markers"]],
        "regressions": len(regs), "improvements": len(imps), "other_identical": other_total,
    }, indent=1))


if __name__ == "__main__":
    main()
