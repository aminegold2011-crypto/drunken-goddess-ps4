#!/usr/bin/env python3
"""Overlay override files onto a copy of C:\\taming\\combined, compile with the
local Roslyn harness, and report per-file deltas + markers vs the baseline.

Usage:
  python tools/check.py --name combo --map rel=file [--map rel=file ...]
                        [--base-tree combined] [--base-json out_base.json]
"""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(r"C:\taming")
TAM11_TARGETS = [
    "GambleRoulette.cs",
    "LockerMiniGame/LockerHotspot.cs",
    "LockerMiniGame/LockerCutscene.cs",
    "Reception/Controllers/TouchMenuBuilder.cs",
    "Reception/UI/HeartGauge.cs",
    "Reception/UI/StatusHeartsUI.cs",
    "WRMY/Lobby/HintTooltip.cs",
    "WRMY/Lobby/LobbyEasterEggs.cs",
    "WRMY/VersionLabel.cs",
    "PoseChangeTalk.cs",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--map", action="append", default=[])
    ap.add_argument("--base-tree", default=str(ROOT / "combined"))
    ap.add_argument("--base-json", default=str(ROOT / "out_base.json"))
    ap.add_argument("--show-errors", default="")
    args = ap.parse_args()

    tree = ROOT / "trees" / args.name
    if tree.exists():
        shutil.rmtree(tree)
    shutil.copytree(args.base_tree, tree)
    for m in args.map:
        rel, src = m.split("=", 1)
        dst = tree / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    log = ROOT / f"out_{args.name}.log"
    js = ROOT / f"out_{args.name}.json"
    subprocess.run([sys.executable, str(ROOT / "tools" / "compile_real.py"),
                    "--src", str(tree), "--log", str(log), "--json", str(js)],
                   check=False)
    new = json.loads(js.read_text(encoding="utf-8"))
    base = json.loads(Path(args.base_json).read_text(encoding="utf-8"))
    def norm(d, prefix):
        out = {}
        for k, v in d.items():
            k2 = k.replace("\\", "/")
            if k2.startswith(prefix):
                k2 = k2[len(prefix):]
            out[k2] = v
        return out

    bpre = Path(args.base_tree).name + "/"
    npre = "trees/" + args.name + "/"
    bfe = norm(base["per_file_errors"], bpre)
    nfe = norm(new["per_file_errors"], npre)
    bfm, nfm = base["per_file_markers"], new["per_file_markers"]
    regressions = []
    marker_reg = []
    allf = sorted(set(bfe) | set(nfe) | set(bfm) | set(nfm))
    for f in allf:
        if nfe.get(f, 0) > bfe.get(f, 0):
            regressions.append((f, bfe.get(f, 0), nfe.get(f, 0)))
        if nfm.get(f, 0) > bfm.get(f, 0):
            marker_reg.append((f, bfm.get(f, 0), nfm.get(f, 0)))
    print("BASE:", {k: base[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")})
    print("NEW :", {k: new[k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers")})
    print("regressions:", regressions)
    print("marker_regressions:", marker_reg)
    print(f"{'file':55s} {'err b->a':>12s} {'mk b->a':>12s}")
    for t in TAM11_TARGETS:
        print(f"{t:55s} {bfe.get(t,0):4d}->{nfe.get(t,0):<4d} {bfm.get(t,0):6d}->{nfm.get(t,0):<6d}")
    if args.show_errors:
        logtxt = log.read_text(encoding="utf-8", errors="replace").splitlines()
        for t in args.show_errors.split(","):
            print("---- errors for", t)
            for l in logtxt:
                if t.replace("/", "\\") in l and ": error " in l:
                    print("  ", l[:220])


if __name__ == "__main__":
    main()
