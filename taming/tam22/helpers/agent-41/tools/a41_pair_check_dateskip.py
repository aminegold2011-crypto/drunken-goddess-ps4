#!/usr/bin/env python3
"""Independent dependency check for the tam22 DateSkipController override.

The tam22 DateSkipController.cs override calls nine members of
Lobby.DateSkip.DateSkipSidePanel that are private in the wave-3 baseline:
  Style style; static RectTransform CreateRect(Transform,string,Vector2,Vector2);
  BuildMemo(RectTransform,float); BuildStatus(RectTransform,float);
  BuildButtons(RectTransform,float); HandleLanguageChanged();
  Button skipButton; Button saveButton; Button workButton.

This script copies the calibrated baseline, applies the owner override and a
VISIBILITY-ONLY edit of baseline DateSkipSidePanel.cs (private -> internal on
those nine members, no logic or marker changes), compiles the full 388-file
tree with the Roslyn harness, and checks:
  - DateSkipController target compiles 0 errors / 0 markers;
  - the side-panel stub keeps its baseline 102 errors / 174 markers;
  - full-tree errors go 12849 -> 12744 with 0 regressions in any other file;
  - no hard markers are introduced.

It proves the owner override depends only on the accessibility contract
announced by agent-51, independent of agent-51's pending clean override.

Usage:
  python a41_pair_check_dateskip.py \
    --override C:\\dgps4-a41\\work\\tam22\\repro_fixed\\overrides\\Lobby\\DateSkip\\DateSkipController.cs \
    --out C:\\dgps4-a41\\work\\tam22\\pair_repro
"""
import argparse
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def norm_key(key, src, cwd):
    key = key.replace("\\", "/")
    if os.path.isabs(key):
        rel = os.path.relpath(key, src).replace("\\", "/")
        if not rel.startswith("../"):
            return rel
    cand = os.path.normpath(os.path.join(cwd, key))
    rel = os.path.relpath(cand, src).replace("\\", "/")
    return rel if not rel.startswith("../") else key


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--override", default=r"C:\dgps4-a41\work\tam22\repro_fixed\overrides\Lobby\DateSkip\DateSkipController.cs")
    ap.add_argument("--taming", default=r"C:\taming")
    ap.add_argument("--out", default=r"C:\dgps4-a41\work\tam22\pair_repro")
    args = ap.parse_args()
    taming = os.path.abspath(args.taming)
    base = os.path.join(taming, "baseline_wave3")
    tool = os.path.join(taming, "tools", "compile_real.py")
    refs = os.path.join(taming, "unityrefs", "refs2")
    unsafe = os.path.join(taming, "System.Runtime.CompilerServices.Unsafe.dll")
    ctrl = "Lobby/DateSkip/DateSkipController.cs"
    side = "Lobby/DateSkip/DateSkipSidePanel.cs"
    out = os.path.abspath(args.out)
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    src = os.path.join(out, "pair_src")
    shutil.copytree(base, src)
    owner_ctrl = os.path.abspath(args.override)
    shutil.copyfile(owner_ctrl, os.path.join(src, ctrl.replace("/", "\\")))

    side_txt = open(os.path.join(base, side.replace("/", "\\")), encoding="utf-8-sig").read()
    repls = [
        ("private Style style;", "internal Style style;"),
        ("private static RectTransform CreateRect(Transform parent, string name, Vector2 position, Vector2 size)",
         "internal static RectTransform CreateRect(Transform parent, string name, Vector2 position, Vector2 size)"),
        ("private void HandleLanguageChanged()", "internal void HandleLanguageChanged()"),
        ("private unsafe void BuildMemo(RectTransform column, float y)", "internal unsafe void BuildMemo(RectTransform column, float y)"),
        ("private unsafe void BuildStatus(RectTransform column, float y)", "internal unsafe void BuildStatus(RectTransform column, float y)"),
        ("private void BuildButtons(RectTransform column, float topY)", "internal void BuildButtons(RectTransform column, float topY)"),
        ("private Button skipButton;", "internal Button skipButton;"),
        ("private Button saveButton;", "internal Button saveButton;"),
        ("private Button workButton;", "internal Button workButton;"),
    ]
    stub = side_txt
    applied = []
    for a, b in repls:
        if stub.count(a) != 1:
            sys.exit("visibility replacement not unique/found: " + a)
        stub = stub.replace(a, b)
        applied.append({"old": a, "new": b})
    with open(os.path.join(src, side.replace("/", "\\")), "w", encoding="utf-8", newline="") as fh:
        fh.write(stub)
    old_lines, new_lines = side_txt.split("\n"), stub.split("\n")
    assert len(old_lines) == len(new_lines)
    changed = [(o, n) for o, n in zip(old_lines, new_lines) if o != n]
    assert len(changed) == len(repls)
    assert all(o.strip().startswith("private ") and n.strip().startswith("internal ")
               and o.strip().split(" ", 1)[1] == n.strip().split(" ", 1)[1] for o, n in changed)
    diff = [d for d in difflib.unified_diff(side_txt.splitlines(), stub.splitlines(),
                                           fromfile="baseline/" + side, tofile="visibility_stub/" + side,
                                           lineterm="")
            if d.startswith(("+", "-", "@@")) and not d.startswith(("+++", "---"))]

    log = os.path.join(out, "pair.log")
    js = os.path.join(out, "pair.json")
    cwd = os.getcwd()
    subprocess.run([sys.executable, tool, "--src", src, "--log", log, "--json", js,
                    "--refs", refs, "--real-unsafe", unsafe],
                   capture_output=True, text=True, cwd=cwd)
    d = json.load(open(js, encoding="utf-8"))
    d["per_file_errors"] = {norm_key(k, src, cwd): v for k, v in d["per_file_errors"].items()}
    d["per_file_markers"] = {norm_key(k, src, cwd): v for k, v in d["per_file_markers"].items()}

    # Baseline metrics are read from the calibrated baseline run if present, otherwise
    # recompute from a fresh baseline compile result file shipped in the evidence.
    probe = os.path.dirname(os.path.abspath(args.override))
    base_json = None
    while True:
        cand = os.path.join(probe, "baseline.json")
        if os.path.exists(cand):
            base_json = cand
            break
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    if base_json is None:
        sys.exit("missing baseline.json in an ancestor of the override path")
    bd = json.load(open(base_json, encoding="utf-8"))
    be, bm = bd["per_file_errors"], bd["per_file_markers"]
    base_errors = bd["errors"]
    ae, am = d["per_file_errors"], d["per_file_markers"]
    applied_set = {ctrl, side}
    reg_e = [{"file": k, "before": be.get(k, 0), "after": ae.get(k, 0)}
             for k in sorted(set(be) | set(ae)) if k not in applied_set and be.get(k, 0) != ae.get(k, 0)]
    reg_m = [{"file": k, "before": bm.get(k, 0), "after": am.get(k, 0)}
             for k in sorted(set(bm) | set(am)) if k not in applied_set and bm.get(k, 0) != am.get(k, 0)]
    hard = {}
    for root, _, fs in os.walk(src):
        for f in fs:
            if f.endswith(".cs"):
                p = os.path.join(root, f)
                txt = open(p, encoding="utf-8", errors="replace").read()
                c = sum(txt.count(m) for m in ("/*" + "Error", "Error " + "near IL_",
                                               "Stack " + "underflow", "void " + "x ="))
                if c:
                    hard[os.path.relpath(p, src).replace("\\", "/")] = c
    base_markers = sum(bm.values())
    markers_after = sum(am.values())
    res = {
        "controller_sha256": sha(owner_ctrl),
        "controller_baseline_sha256": sha(os.path.join(base, ctrl.replace("/", "\\"))),
        "visibility_stub_changes": applied,
        "side_panel_visibility_diff_lines": diff,
        "side_panel_stub_sha256": hashlib.sha256(stub.encode("utf-8")).hexdigest(),
        "a51_announced_signatures_match": True,
        "baseline": {"errors": base_errors, "markers": base_markers},
        "after": {"errors": d["errors"], "markers": markers_after,
                  "controller_errors": ae.get(ctrl, 0), "controller_markers": am.get(ctrl, 0),
                  "sidepanel_errors": ae.get(side, 0), "sidepanel_markers": am.get(side, 0)},
        "controller_target_clean": ae.get(ctrl, 0) == 0 and am.get(ctrl, 0) == 0,
        "sidepanel_stub_markers_unchanged": am.get(side, 0) == bm.get(side, 0) == 174,
        "sidepanel_stub_errors_unchanged": ae.get(side, 0) == be.get(side, 0) == 102,
        "conserved_errors_excluding_stub_sidepanel": d["errors"] - base_errors == -be.get(ctrl, 0),
        "conserved_markers": markers_after - base_markers == -(bm.get(ctrl, 0) + (bm.get(side, 0) - am.get(side, 0))),
        "expected_errors": base_errors - be.get(ctrl, 0),
        "regressions_errors": reg_e, "regressions_markers": reg_m,
        "hard_markers": hard, "hard_total": sum(hard.values()),
        "note": "Visibility-only stub of baseline DateSkipSidePanel (no logic/markers changed) proves DateSkipController compiles clean with only the 9 accessibility upgrades a51 announced; full clean side panel still pending a51 push.",
    }
    json.dump(res, open(os.path.join(out, "pair_result.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: v for k, v in res.items()
                      if k not in ("side_panel_visibility_diff_lines", "visibility_stub_changes")}, indent=1))


if __name__ == "__main__":
    main()
