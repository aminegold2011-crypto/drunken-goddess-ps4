#!/usr/bin/env python3
"""Build the tam12 MDRG candidate tree (overlay revision 3).

Starts from the verified tam07 candidate (tam02 + tam04 + tam05 overlay + hardened
workflow/applier), applies the clean wave-2 Assembly-CSharp overrides from tam09,
tam10 and tam11 (later sources win on path collisions, always clean 0-error /
0-active-marker files; nothing is taken from wip_partial), optionally applies
tam12 marker-file overrides (with explicit labels), bumps overlay_revision to 3,
and regenerates manifest.json + README.md for every payload file.

Usage:
  python build_candidate.py --tam07-candidate DIR --pristine DIR --out DIR \
      --wave2 tam09=DIR --wave2 tam10=DIR --wave2 tam11=DIR \
      [--marker-dir DIR --marker-source NAME --labels labels.json] \
      [--verification-text FILE] [--overlay-revision 3]
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

TOP_DIRS = ("Assets", "Packages", "ProjectSettings")
IGNORED_ROOT = {"README.md", "manifest.json", "deletions.json"}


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
    return name.strip(), rest.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tam07-candidate", required=True)
    ap.add_argument("--pristine", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--wave2", action="append", default=[], metavar="NAME=ROOT",
                    help="override root containing Assets/Scripts/Assembly-CSharp (later wins)")
    ap.add_argument("--replace-file", action="append", default=[], metavar="RELPATH=SRC",
                    help="replace an existing base overlay payload file (e.g. a52 fixed UI shader)")
    ap.add_argument("--marker-dir", default=None,
                    help="optional override root with Assets/Scripts/Assembly-CSharp marker-file fixes")
    ap.add_argument("--marker-source", default="tam12-markers")
    ap.add_argument("--marker-note", default=None)
    ap.add_argument("--labels", default=None, help="JSON mapping rel path -> status/note label")
    ap.add_argument("--source-note", action="append", default=[], metavar="NAME=TEXT")
    ap.add_argument("--verification-text", default=None, help="markdown file appended as Verification status")
    ap.add_argument("--overlay-revision", default="3")
    ap.add_argument("--export-run-id", default="52770793666")
    ap.add_argument("--mdrg-base-commit", default="4fcdb108046176bd626e7ed0981ce727f546e13f")
    ap.add_argument("--task", default="tam12")
    args = ap.parse_args(argv)

    base = Path(args.tam07_candidate).resolve()
    pristine = Path(args.pristine).resolve()
    out = Path(args.out).resolve()
    if not (base / "taming-overrides" / "manifest.json").is_file():
        raise SystemExit("tam07 candidate manifest missing under " + str(base))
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

    # 1. Bump overlay_revision in workflow defaults and env fallback.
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
    wf.write_text(new_text, encoding="utf-8", newline="\n")

    # 1b. Targeted payload replacements (must already exist in base manifest).
    replaced_files = []
    for item in args.replace_file:
        rel, src_s = parse_kv(item, "--replace-file")
        if rel not in records:
            raise SystemExit("--replace-file path not in base manifest: " + rel)
        src = Path(src_s).resolve()
        if not src.is_file():
            raise SystemExit("--replace-file source missing: " + str(src))
        dst = overlay / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        replaced_files.append(rel)

    # 2. Wave-2 clean overrides (later source wins).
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
        source_counts[name] = count

    # 3. Optional marker-file overrides.
    marker_files = []
    if args.marker_dir:
        mroot = Path(args.marker_dir).resolve()
        m_cs = mroot / "Assets" / "Scripts" / "Assembly-CSharp"
        search_root = m_cs if m_cs.is_dir() else mroot
        prefix = "Assets/Scripts/Assembly-CSharp/" if m_cs.is_dir() else ""
        for p in sorted(search_root.rglob("*")):
            if not p.is_file():
                continue
            if p.suffix.lower() not in (".cs",):
                continue
            rel = prefix + p.relative_to(search_root).as_posix()
            dst = overlay / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst)
            if rel in records and records[rel]["source"] != args.marker_source:
                superseded[rel] = "%s -> %s" % (records[rel]["source"], args.marker_source)
            records[rel] = {"source": args.marker_source}
            marker_files.append(rel)
        source_counts[args.marker_source] = len(marker_files)

    labels = {}
    if args.labels:
        raw_labels = json.loads(Path(args.labels).read_text(encoding="utf-8"))
        labels = {k: v for k, v in raw_labels.items() if k in records}

    # 4. Recompute every payload record from disk with add/replace vs pristine.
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
        src = records[rel]["source"]
        out_records.append({
            "path": rel,
            "action": action,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "source": src,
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
    if replaced_files:
        sources["tam05"] = sources.get("tam05", "tam05") + (
            "; UI shader header comments reworded by agent-52/help-tam12 @5718cb9d "
            "(DummyShaderTextExporter token removed from comments; shader code unchanged): "
            + ", ".join(replaced_files))
    default_notes = {
        "tam09": "agent-38/tam09 @ 2b340958 (2 clean 0-err/0-marker Assembly-CSharp overrides: TargetManager.cs, Lobby/DateSkip/CalendarGridUI.cs)",
        "tam10": "agent-9/tam10 @ 96667641 (12 clean 0-err/0-marker Assembly-CSharp overrides; OrderMenuBuilder.cs is PARTIAL: 3 IL-lost switch methods + 3 state-dependent entries omitted, labelled in file)",
        "tam11": "agent-18/tam11 @ 5478b0fc (10 clean 0-err/0-marker Assembly-CSharp overrides; VersionLabel.cs and PoseChangeTalk.cs carry labelled HYPOTHESIS/unrecovered details; TowelOffer skipped; supersedes tam02 LockerMiniGame/LockerHotspot.cs)",
    }
    for name in source_counts:
        if name in sources:
            continue
        note = default_notes.get(name)
        if name == args.marker_source:
            note = args.marker_note or "tam12 marker-file IL fixes (see labels in manifest/README and reports/taming/tam12.md)"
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
        "generated_by": "taming/tam12/build_candidate.py",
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
    if replaced_files:
        manifest["replacements"] = replaced_files
    if labels:
        manifest["labels"] = labels
    (overlay / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n"
    )

    # 5. README.
    summary = manifest["summary"]
    lines = []
    lines.append("# Taming repair overlay (tam12 candidate, overlay revision %s)" % rev)
    lines.append("")
    lines.append("Unified text-only overlay for export run `%s` (MDRG main `%s`)." % (
        args.export_run_id, args.mdrg_base_commit[:7]))
    lines.append("Generated deterministically by `taming/tam12/build_candidate.py` in the DG fleet repo.")
    lines.append("")
    lines.append("## Contents (%d files, %d bytes)" % (summary["files"], summary["bytes"]))
    lines.append("")
    lines.append("- **tam02** (`agent-59/tam02` @ `39551715`): wave-1 recovered scripts;")
    lines.append("  excludes `Properties/AssemblyInfo.cs` and `_PrivateImplementationDetails_.cs`.")
    lines.append("- **tam04** (`agent-56/tam04` @ `a794459a`): curated project/settings/plugin-meta/scene-meta fixes.")
    lines.append("- **tam05** (`agent-52/tam05` @ `b4bf4545`): shader/support overlay + pruned `MassageRoom.unity`.")
    if replaced_files:
        lines.append("  - preflight shader fixes from `agent-52/help-tam12` @ `5718cb9d` replaced: %s"
                     " (header comment reword only; fixes 2 validator false-positive warnings)." %
                     ", ".join("`%s`" % r for r in replaced_files))
    for name in source_counts:
        if name in ("tam09", "tam10", "tam11"):
            lines.append("- **%s**: %d clean wave-2 `Assembly-CSharp` override(s): %s" % (
                name, source_counts[name], sources.get(name, "")))
    if marker_files:
        lines.append("- **%s**: %d marker-file override(s): see labels below and `manifest.json`." %
                     (args.marker_source, len(marker_files)))
    lines.append("- `deletions.json`: %d superseded TMP stub `.shader`/`.shader.meta` paths (unchanged from tam07)." % len(deletions))
    lines.append("")
    lines.append("### Wave-2 integration notes (latest clean override wins)")
    lines.append("")
    if superseded:
        for rel in sorted(superseded):
            lines.append("- `%s`: %s" % (rel, superseded[rel]))
    lines.append("- tam09/tam10/tam11 sources are 0-error / 0-active-marker files (verified by the tam12")
    lines.append("  full-tree Roslyn run); no `wip_partial` file was promoted. tam08 delivered no clean")
    lines.append("  override (DemoShowcase remains WIP/partial and is not included).")
    lines.append("- `Reception/Controllers/OrderMenuBuilder.cs` (tam10) is **PARTIAL**: three IL-lost")
    lines.append("  switch methods (`AddPoseTransitions`, `AddIfAllowed`, `IsPoseAllowed`) and three")
    lines.append("  state-dependent entries are documented losses; the override is 0 errors/0 markers but")
    lines.append("  is not a complete recovery.")
    lines.append("- `WRMY/VersionLabel.cs` and `PoseChangeTalk.cs` (tam11) carry labelled HYPOTHESIS /")
    lines.append("  UNRECOVERED details documented in tam11's report and in-file comments; `TowelOffer`")
    lines.append("  was skipped by tam11.")
    lines.append("")
    if labels:
        lines.append("### Labels for tam12 marker-file overrides")
        lines.append("")
        for rel in sorted(labels):
            lines.append("- `%s`: %s" % (rel, labels[rel]))
        lines.append("")
    lines.append("## Apply")
    lines.append("")
    lines.append("Requires the patched `scripts/taming/apply_taming_overlay.py` in this candidate")
    lines.append("(optional root `deletions.json` support; old script rejects the root file):")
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
        lines.append("See `reports/taming/tam12.md` and `taming/tam12/evidence/` for exact verification evidence.")
    lines.append("")
    (overlay / "README.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")

    print(json.dumps({
        "task": args.task,
        "out": str(out),
        "overlay_revision": int(args.overlay_revision),
        "files": summary["files"],
        "bytes": summary["bytes"],
        "add": summary["add"],
        "replace": summary["replace"],
        "deletions": summary["deletions"],
        "by_source": by_source,
        "superseded": superseded,
        "replaced_files": replaced_files,
        "marker_files": marker_files,
    }, indent=1))


if __name__ == "__main__":
    main()
