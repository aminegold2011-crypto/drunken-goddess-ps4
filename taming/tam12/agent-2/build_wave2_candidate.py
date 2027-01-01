#!/usr/bin/env python3
"""Build the tam12 MDRG wave-2 candidate tree (overlay revision 3).

Starts from the verified tam07 candidate (tam02 + tam04 + tam05 overlay +
hardened workflow/applier), applies:
  * clean wave-2 Assembly-CSharp overrides from tam09/tam10/tam11
    (later sources win on collisions, nothing taken from wip_partial as clean),
  * the 4 tam12 marker-file overrides (IL-faithful hard-marker fixes on the
    tam02 wip_partial base, explicitly labelled PARTIAL/UNRECOVERED),
  * extra overlay drop-ins such as a52's 2 fixed reconstructed UI shaders,
bumps workflows overlay_revision to 3, and regenerates manifest.json,
deletions.json consistency and README.md with a full SHA-256 record per file.

Usage:
  python build_wave2_candidate.py --tam07-candidate DIR --pristine DIR --out DIR \
      --wave2 tam09=DIR --wave2 tam10=DIR --wave2 tam11=DIR \
      --marker-dir DIR --marker-source tam12-markers-partial \
      --labels labels.json --extra-overlay tam12-shaders=DIR \
      [--source-note NAME=TEXT] [--verification-text FILE] \
      [--overlay-revision 3] [--export-run-id 52770793666]
"""
import argparse
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

TOP_DIRS = ("Assets", "Packages", "ProjectSettings")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_payload(base):
    out = {}
    for top in TOP_DIRS:
        root_dir = os.path.join(base, top)
        if not os.path.isdir(root_dir):
            continue
        for root, dirs, files in os.walk(root_dir):
            dirs.sort()
            for name in sorted(files):
                full = os.path.join(root, name)
                rel = os.path.relpath(full, base).replace(os.sep, "/")
                out[rel] = full
    return out


def parse_kv(value, flag):
    if "=" not in value:
        raise SystemExit("%s must be NAME=VALUE: %r" % (flag, value))
    name, rest = value.split("=", 1)
    if not name.strip() or not rest.strip():
        raise SystemExit("%s must be NAME=VALUE: %r" % (flag, value))
    return name.strip(), rest.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tam07-candidate", required=True)
    ap.add_argument("--pristine", required=True, help="prepared run-export UnityProject (raw base)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--wave2", action="append", default=[], metavar="NAME=ROOT",
                    help="override root with Assets/Scripts/Assembly-CSharp (later wins)")
    ap.add_argument("--extra-overlay", action="append", default=[], metavar="NAME=ROOT",
                    help="arbitrary overlay root with paths relative to taming-overrides")
    ap.add_argument("--marker-dir", default=None,
                    help="override root with Assets/Scripts/Assembly-CSharp marker fixes")
    ap.add_argument("--marker-source", default="tam12-markers-partial")
    ap.add_argument("--marker-note", default=None)
    ap.add_argument("--labels", default=None, help="JSON mapping overlay rel path -> label")
    ap.add_argument("--source-note", action="append", default=[], metavar="NAME=TEXT")
    ap.add_argument("--verification-text", default=None)
    ap.add_argument("--overlay-revision", default="3")
    ap.add_argument("--export-run-id", default="52770793666")
    ap.add_argument("--mdrg-base-commit", default="4fcdb108046176bd626e7ed0981ce727f546e13f")
    ap.add_argument("--task", default="tam12")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    base = Path(args.tam07_candidate).resolve()
    pristine = Path(args.pristine).resolve()
    out = Path(args.out).resolve()
    if not (base / "taming-overrides" / "manifest.json").is_file():
        raise SystemExit("tam07 candidate manifest missing under " + str(base))
    if not pristine.is_dir():
        raise SystemExit("pristine dir missing: " + str(pristine))
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(base, out)
    overlay = out / "taming-overrides"

    base_manifest = json.loads((base / "taming-overrides" / "manifest.json").read_text(encoding="utf-8"))
    records = {}
    for rec in base_manifest["files"]:
        p = base / "taming-overrides" / rec["path"]
        if not p.is_file() or sha256_file(p) != rec["sha256"]:
            raise SystemExit("tam07 base payload mismatch: " + rec["path"])
        records[rec["path"]] = {"source": rec["source"]}

    # 1. Bump overlay_revision in workflow input default and env fallback.
    wf = out / ".github" / "workflows" / "taming-ios.yml"
    text = wf.read_text(encoding="utf-8")
    rev = str(args.overlay_revision)
    new_text, n1 = re.subn(
        r"(overlay_revision:\s*\n(?:[ \t]+.*\n){0,8}?[ \t]+default:\s*)\"[^\"]*\"",
        lambda m: m.group(1) + '"' + rev + '"',
        text,
    )
    new_text, n2 = re.subn(
        r"(inputs\.overlay_revision \|\| ')[^']*(')",
        lambda m: m.group(1) + rev + m.group(2),
        new_text,
    )
    if n1 != 1 or n2 != 1:
        raise SystemExit("overlay_revision default patch failed: input=%d env=%d" % (n1, n2))
    # Keep the workflow export_run_id default in sync with the manifest.
    new_text, n3 = re.subn(
        r"(export_run_id:\s*\n(?:[ \t]+.*\n){0,8}?[ \t]+default:\s*)\"[^\"]*\"",
        lambda m: m.group(1) + '"' + str(args.export_run_id) + '"',
        new_text,
    )
    new_text, n4 = re.subn(
        r"(inputs\.export_run_id \|\| ')[^']*(')",
        lambda m: m.group(1) + str(args.export_run_id) + m.group(2),
        new_text,
    )
    if n3 != 1 or n4 != 1:
        raise SystemExit("export_run_id default patch failed: input=%d env=%d" % (n3, n4))
    wf.write_text(new_text, encoding="utf-8", newline="\n")

    source_counts = {}
    superseded = {}
    wave2_files = []
    for item in args.wave2:
        name, root_s = parse_kv(item, "--wave2")
        root = Path(root_s).resolve()
        cs_root = root / "Assets" / "Scripts" / "Assembly-CSharp"
        if not cs_root.is_dir():
            raise SystemExit("wave2 root has no Assets/Scripts/Assembly-CSharp: " + str(root))
        count = 0
        for p in sorted(cs_root.rglob("*.cs")):
            rel = "Assets/Scripts/Assembly-CSharp/" + p.relative_to(cs_root).as_posix()
            dst = overlay / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst)
            if rel in records and records[rel]["source"] != name:
                superseded[rel] = "%s -> %s" % (records[rel]["source"], name)
            records[rel] = {"source": name}
            wave2_files.append((rel, name))
            count += 1
        if count == 0:
            raise SystemExit("wave2 source has no .cs files: " + name)
        source_counts[name] = source_counts.get(name, 0) + count

    marker_files = []
    if args.marker_dir:
        mroot = Path(args.marker_dir).resolve()
        m_cs = mroot / "Assets" / "Scripts" / "Assembly-CSharp"
        search_root = m_cs if m_cs.is_dir() else mroot
        prefix = "Assets/Scripts/Assembly-CSharp/" if m_cs.is_dir() else ""
        for p in sorted(search_root.rglob("*")):
            if not p.is_file() or p.suffix.lower() != ".cs":
                continue
            rel = prefix + p.relative_to(search_root).as_posix()
            dst = overlay / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst)
            if rel in records and records[rel]["source"] != args.marker_source:
                superseded[rel] = "%s -> %s" % (records[rel]["source"], args.marker_source)
            records[rel] = {"source": args.marker_source}
            marker_files.append(rel)
        if marker_files:
            source_counts[args.marker_source] = len(marker_files)

    extra_files = {}
    for item in args.extra_overlay:
        name, root_s = parse_kv(item, "--extra-overlay")
        root = Path(root_s).resolve()
        if not root.is_dir():
            raise SystemExit("extra overlay root missing: " + str(root))
        count = 0
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if not rel.startswith(TOP_DIRS):
                raise SystemExit("extra overlay file outside Assets/Packages/ProjectSettings: " + rel)
            dst = overlay / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst)
            if rel in records and records[rel]["source"] != name:
                superseded[rel] = "%s -> %s" % (records[rel]["source"], name)
            records[rel] = {"source": name}
            extra_files.setdefault(name, []).append(rel)
            count += 1
        if count == 0:
            raise SystemExit("extra overlay has no files: " + name)
        source_counts[name] = source_counts.get(name, 0) + count

    labels = {}
    if args.labels:
        raw_labels = json.loads(Path(args.labels).read_text(encoding="utf-8"))
        labels = {k: v for k, v in raw_labels.items() if k in records}
        missing_labels = sorted(set(raw_labels) - set(records))
        if missing_labels:
            raise SystemExit("labels reference non-overlay paths: %s" % missing_labels)

    # Recompute every payload record from disk with add/replace vs pristine.
    payload = walk_payload(overlay)
    missing_meta = [r for r in payload if r not in records]
    if missing_meta:
        raise SystemExit("payload files without source attribution: %s" % missing_meta[:5])
    out_records = []
    for rel in sorted(payload):
        full = payload[rel]
        with open(full, "rb") as handle:
            data = handle.read()
        if b"\x00" in data[:8192]:
            raise SystemExit("NUL bytes in overlay file: " + rel)
        action = "replace" if (pristine / rel).exists() else "add"
        out_records.append({
            "path": rel,
            "action": action,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "source": records[rel]["source"],
        })

    deletions_doc = json.loads((overlay / "deletions.json").read_text(encoding="utf-8"))
    deletions = sorted(deletions_doc["delete"])
    overlap = sorted(set(deletions) & set(payload))
    if overlap:
        raise SystemExit("path both deleted and supplied: %s" % overlap)

    by_source = {}
    for rec in out_records:
        key = "tam05" if rec["source"] == "tam05-scene" else rec["source"]
        by_source[key] = by_source.get(key, 0) + 1

    sources = dict(base_manifest.get("sources", {}))
    default_notes = {
        "tam09": "agent-38/tam09 @ 2b340958 (2 clean 0-err/0-marker Assembly-CSharp overrides: TargetManager.cs, Lobby/DateSkip/CalendarGridUI.cs)",
        "tam10": "agent-9/tam10 @ 96667641 (12 clean 0-err/0-marker Assembly-CSharp overrides; OrderMenuBuilder.cs is PARTIAL: 3 IL-lost switch methods + 3 state-dependent entries omitted, labelled in file)",
        "tam11": "agent-18/tam11 @ 5478b0fc (10 clean 0-err/0-marker Assembly-CSharp overrides; VersionLabel.cs and PoseChangeTalk.cs carry labelled HYPOTHESIS/unrecovered details; TowelOffer skipped; supersedes tam02 LockerMiniGame/LockerHotspot.cs)",
        "tam12-shaders": "agent-52/help-tam12 @ 5718cb9d (2 reconstructed UI shaders UI_HeartSaturation.shader + UI_Multiply.shader reworded comment-only to drop literal DummyShaderTextExporter; shader code/property blocks unchanged; preflight dummy_shaders 2->0)",
    }
    for name in source_counts:
        if name in sources:
            continue
        note = default_notes.get(name)
        if name == args.marker_source:
            note = args.marker_note or (
                "tam12 marker-file IL-faithful hard-marker fixes on the tam02 wip_partial base "
                "(4 files, 5 hard markers cleared; labelled PARTIAL/UNRECOVERED, not full 0/0)"
            )
        for kv in args.source_note:
            k, v = parse_kv(kv, "--source-note")
            if k == name:
                note = v
        sources[name] = note or ("%s overrides" % name)

    manifest = {
        "schema": "taming-override-manifest/1",
        "task": args.task,
        "export_run_id": int(args.export_run_id),
        "mdrg_base_commit": args.mdrg_base_commit,
        "overlay_revision": int(args.overlay_revision),
        "generated_by": "taming/tam12/agent-2/build_wave2_candidate.py",
        "sources": sources,
        "summary": {
            "files": len(out_records),
            "bytes": sum(r["bytes"] for r in out_records),
            "add": sum(1 for r in out_records if r["action"] == "add"),
            "replace": sum(1 for r in out_records if r["action"] == "replace"),
            "deletions": len(deletions),
            "by_source": by_source,
        },
        "deletions": deletions,
        "files": out_records,
    }
    if labels:
        manifest["labels"] = labels
    (overlay / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n"
    )

    summary = manifest["summary"]
    lines = []
    lines.append("# Taming repair overlay (tam12 candidate, overlay revision %s)" % rev)
    lines.append("")
    lines.append("Unified text-only overlay for export run `%s` (MDRG main `%s`)." % (
        args.export_run_id, args.mdrg_base_commit[:7]))
    lines.append("Generated deterministically by `taming/tam12/agent-2/build_wave2_candidate.py` in the DG fleet repo.")
    lines.append("")
    lines.append("## Contents (%d files, %d bytes)" % (summary["files"], summary["bytes"]))
    lines.append("")
    lines.append("- **tam02** (`agent-59/tam02` @ `39551715`): wave-1 recovered scripts;")
    lines.append("  excludes `Properties/AssemblyInfo.cs` and `_PrivateImplementationDetails_.cs`.")
    lines.append("- **tam04** (`agent-56/tam04` @ `a794459a`): curated project/settings/plugin-meta/scene-meta fixes.")
    lines.append("- **tam05** (`agent-52/tam05` @ `b4bf4545`): shader/support overlay + pruned `MassageRoom.unity`.")
    for name in source_counts:
        if name in ("tam09", "tam10", "tam11"):
            lines.append("- **%s**: %d clean wave-2 `Assembly-CSharp` override(s): %s" % (
                name, source_counts[name], sources.get(name, "")))
        elif name != args.marker_source:
            lines.append("- **%s**: %d extra overlay file(s): %s" % (
                name, source_counts[name], sources.get(name, "")))
    if marker_files:
        lines.append("- **%s**: %d marker-file override(s) (PARTIAL, see labels below): %s" % (
            args.marker_source, len(marker_files), sources.get(args.marker_source, "")))
    lines.append("- `deletions.json`: %d superseded TMP stub `.shader`/`.shader.meta` paths (unchanged from tam07)." % len(deletions))
    lines.append("")
    lines.append("### Wave-2 integration notes (latest clean override wins)")
    lines.append("")
    if superseded:
        lines.append("Superseded paths in this build:")
        lines.append("")
        for rel in sorted(superseded):
            lines.append("- `%s`: %s" % (rel, superseded[rel]))
        lines.append("")
    lines.append("- tam09/tam10/tam11 sources are 0-error / 0-active-marker files (verified by the tam12")
    lines.append("  full-tree Roslyn run); no `wip_partial` file was promoted as a clean override.")
    lines.append("- tam08 delivered no clean override (DemoShowcase remains WIP/partial and is not included).")
    lines.append("- `Reception/Controllers/OrderMenuBuilder.cs` (tam10) is **PARTIAL**: three IL-lost")
    lines.append("  switch methods (`AddPoseTransitions`, `AddIfAllowed`, `IsPoseAllowed`) and three")
    lines.append("  state-dependent entries are documented losses; the override is 0 errors/0 markers but")
    lines.append("  is not a complete recovery.")
    lines.append("- `WRMY/VersionLabel.cs` and `PoseChangeTalk.cs` (tam11) carry labelled HYPOTHESIS /")
    lines.append("  UNRECOVERED details documented in tam11's report and in-file comments; `TowelOffer`")
    lines.append("  was skipped by tam11.")
    lines.append("- a52's 2 reconstructed UI shaders (`UI_HeartSaturation.shader`, `UI_Multiply.shader`)")
    lines.append("  replace the tam05 copies; only the header comment was reworded to remove the literal")
    lines.append("  `DummyShaderTextExporter` token flagged as a false-positive dummy shader warning.")
    lines.append("")
    lines.append("### Labels (PARTIAL / UNRECOVERED overrides)")
    lines.append("")
    if labels:
        for rel in sorted(labels):
            lines.append("- `%s`: %s" % (rel, labels[rel]))
    else:
        lines.append("- none")
    lines.append("")
    lines.append("## Apply")
    lines.append("")
    lines.append("Requires the patched `scripts/taming/apply_taming_overlay.py` in this candidate")
    lines.append("(root `deletions.json` support; the unpatched main applier rejects the root file):")
    lines.append("")
    lines.append("```sh")
    lines.append("python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject --manifest overlay-manifest.json")
    lines.append("python3 scripts/taming/validate_taming_project.py UnityProject --json-out project-preflight.json")
    lines.append("```")
    lines.append("")
    lines.append("The workflow `.github/workflows/taming-ios.yml` defaults are `export_run_id: %s`" % args.export_run_id)
    lines.append("and `overlay_revision: %s` so the Unity Library cache key is invalidated for this overlay." % rev)
    lines.append("")
    lines.append("## Verification status")
    lines.append("")
    if args.verification_text:
        lines.append(Path(args.verification_text).read_text(encoding="utf-8").rstrip())
    else:
        lines.append("See `reports/helpers/tam12-agent-2.md` and `taming/tam12/agent-2/evidence/`.")
    lines.append("")
    (overlay / "README.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")

    result = {
        "task": args.task,
        "out": str(out),
        "export_run_id": int(args.export_run_id),
        "overlay_revision": int(args.overlay_revision),
        "files": summary["files"],
        "bytes": summary["bytes"],
        "add": summary["add"],
        "replace": summary["replace"],
        "deletions": summary["deletions"],
        "by_source": by_source,
        "superseded": superseded,
        "marker_files": marker_files,
        "extra_files": extra_files,
        "labels_count": len(labels),
        "candidate_tree_sha256": tree_sha256(out),
    }
    text = json.dumps(result, indent=2) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


def tree_sha256(root):
    root = Path(root)
    lines = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            lines.append("%s  %s" % (sha256_file(p), rel))
    return hashlib.sha256(("\n".join(lines) + "\n").encode("utf-8")).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
