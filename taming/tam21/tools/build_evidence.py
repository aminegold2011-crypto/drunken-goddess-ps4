#!/usr/bin/env python3
"""tam21 evidence/blocker ledger builder.

Reads:
  * wave-3 baseline tree (--baseline-dir, default C:\\taming\\baseline_wave3)
  * fresh ILSpy decompile of recovered Assembly-CSharp.dll (--ilspy-dir,
    default C:\\taming\\ilspy_all) used as the per-file IL-loss reference
  * repo evidence/roslyn/compile_before.json + compile_after.json +
    verification.json produced by verify_tam21.py
  * clean override sources under taming/tam21/overrides/Assets/Scripts/Assembly-CSharp

Writes:
  evidence/blockers.json   per-target IL-loss audit, override status, deltas
  evidence/blockers.md     human-readable table
  evidence/hypothesis_ledger.json  HYPOTHESIS-labelled items in delivered overrides

All counts are deterministic functions of the input files.
"""
import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

TARGETS = [
    "Reception/Controllers/GuestController.cs",
    "SelfActions.cs",
    "FaceController.cs",
    "SRouteMassage.cs",
    "WRMY/Lobby/LobbyToast.cs",
    "WRMY/Lobby/SensitivityPage.cs",
    "MassageEnding.cs",
    "WRMY/Lobby/XwitterFeed.cs",
    "WRMY/Lobby/MeasureDatabasePage.cs",
    "WRMY/Lobby/FertilityCycle.cs",
    "WRMY/Lobby/EEPRoomTooltip.cs",
    "ActionEntryButton.cs",
    "DialogueTrigger.cs",
    "PartCondition.cs",
    "WRMY/Lobby/LobbyCuts.cs",
]
BOILERPLATE_MNF = {"18032B9C0", "18032C370", "18032B9E0", "18032C750"}
MARKER_TOKENS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
NOTE_RX = re.compile(r'NoteDecompilerIssue\("([^"]*)"\)')
SIG_RX = re.compile(
    r"^\s*(?:public|private|protected|internal|static|virtual|override|sealed|new|unsafe|extern|abstract)\b[^;=]*\)\s*$")
CTRL = {"if", "for", "foreach", "while", "switch", "using", "lock", "fixed", "catch"}


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    return sha256_bytes(Path(p).read_bytes())


def classify_notes(text):
    notes = NOTE_RX.findall(text)
    cats = collections.Counter()
    real_mnf = collections.Counter()
    unmanaged_sites = []
    indirect_sites = []
    other_sites = []
    for n in notes:
        m = re.match(r"Method not found @([0-9A-Fa-f]+)", n)
        if m:
            addr = m.group(1).upper()
            if addr in BOILERPLATE_MNF:
                cats["method_not_found_boilerplate_type_or_ctor"] += 1
            else:
                real_mnf[addr] += 1
                cats["method_not_found_real"] += 1
        elif n.startswith("Unmanaged memory load"):
            cats["unmanaged_memory_load"] += 1
            unmanaged_sites.append(n)
        elif n.startswith("Indirect call") or n.startswith("Indirect jump"):
            cats["indirect_call_or_jump"] += 1
            indirect_sites.append(n)
        elif "Not implemented instruction" in n or "Invalid instruction" in n:
            cats["invalid_or_unimplemented_instruction"] += 1
            other_sites.append(n)
        else:
            cats["other"] += 1
            other_sites.append(n)
    return {
        "note_sites": len(notes),
        "by_category": dict(sorted(cats.items())),
        "real_method_not_found_addresses": {k: v for k, v in sorted(real_mnf.items())},
        "unmanaged_load_sites": sorted(set(unmanaged_sites)),
        "indirect_sites": sorted(set(indirect_sites)),
        "other_sites": sorted(set(other_sites)),
    }


def artifact_counts(text):
    return {
        "ilspy_il_offset_comments": len(re.findall(r"^[ \t]*//IL_", text, re.M)),
        "note_decompiler_issue_calls": text.count("NoteDecompilerIssue"),
        "nint_zero_casts": len(re.findall(r"\(nint\)0", text)),
        "bogus_value_casts": len(re.findall(r"\((?:object|string|[A-Z][A-Za-z0-9_.<>]*)\)0\b", text)),
        "new_nullref_exception": len(re.findall(r"new NullReferenceException", text)),
        "goto_il_labels": len(re.findall(r"\bgoto IL_", text)),
        "il_labels": len(re.findall(r"^\s*IL_[0-9a-f]+:", text, re.M)),
        "default_initialized_locals": len(re.findall(r"= default;", text)),
        "decompile_error_placeholders": text.count("ILSpy could not decompile"),
    }


def ilspy_file_for(ilspy_dir, rel):
    ilspy_dir = Path(ilspy_dir)
    name = Path(rel).name
    par = Path(rel).parent.as_posix()
    all_cs = list(ilspy_dir.rglob("*.cs"))
    if par == ".":
        cands = [p for p in all_cs if p.name == name and p.parent == ilspy_dir]
    else:
        dotted = par.replace("/", ".")
        cands = [p for p in all_cs if p.name == name and p.parent.name == dotted]
    if len(cands) == 1:
        return cands[0]
    # flat layout fallback
    cands = [p for p in all_cs if p.as_posix().endswith(rel)]
    return cands[0] if len(cands) == 1 else None


def per_method_note_counts(ilspy_text):
    """Heuristic: attribute NoteDecompilerIssue lines to nearest preceding
    single-line method signature whose body opens with '{' on the next line."""
    lines = ilspy_text.splitlines()
    cur = "?"
    counts = collections.Counter()
    for i, l in enumerate(lines):
        if SIG_RX.match(l) and i + 1 < len(lines) and lines[i + 1].strip() == "{":
            m = re.search(r"(\w+)\s*\([^()]*\)\s*$", l)
            if m and m.group(1) not in CTRL:
                cur = m.group(1)
        if "NoteDecompilerIssue" in l:
            counts[cur] += 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def py_gets(js, key):
    return js.get(key, {})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[3]))
    ap.add_argument("--baseline-dir", default=r"C:\taming\baseline_wave3")
    ap.add_argument("--ilspy-dir", default=r"C:\taming\ilspy_all")
    args = ap.parse_args()
    repo = Path(args.repo)
    base = Path(args.baseline_dir)
    ev = repo / "taming" / "tam21" / "evidence"
    ros = ev / "roslyn"
    before = json.loads((ros / "compile_before.json").read_text(encoding="utf-8"))
    after = json.loads((ros / "compile_after.json").read_text(encoding="utf-8"))
    ver = json.loads((ros / "verification.json").read_text(encoding="utf-8"))
    ovr_root = repo / "taming" / "tam21" / "overrides" / "Assets" / "Scripts" / "Assembly-CSharp"

    ledger = {
        "schema": "tam21-blocker-ledger/1",
        "sources": {
            "baseline_dir": str(args.baseline_dir),
            "ilspy_dir": str(args.ilspy_dir),
            "compile_before_summary": {k: before[k] for k in (
                "sources", "refs", "errors", "files_with_errors", "files_zero_error",
                "files_zero_error_zero_markers")},
            "compile_after_summary": {k: after[k] for k in (
                "sources", "refs", "errors", "files_with_errors", "files_zero_error",
                "files_zero_error_zero_markers")},
            "markers_before_total": sum(before["per_file_markers"].values()),
            "markers_after_total": sum(after["per_file_markers"].values()),
        },
        "targets": {},
    }
    hyp = {}
    md_rows = []
    n_clean = 0
    n_blocked = 0
    for rel in TARGETS:
        bpath = base / rel
        btxt = bpath.read_text(encoding="utf-8", errors="replace")
        bbytes = bpath.read_bytes()
        bnotes = classify_notes(btxt)
        ip = ilspy_file_for(args.ilspy_dir, rel)
        if ip:
            itxt = ip.read_text(encoding="utf-8", errors="replace")
            inotes = classify_notes(itxt)
            iart = artifact_counts(itxt)
            imethods = per_method_note_counts(itxt)
            iref = {
                "path": ip.name,
                "sha256": sha256_file(ip),
                "bytes": ip.stat().st_size,
                "lines": itxt.count("\n") + (0 if itxt.endswith("\n") else 1),
                "notes": inotes,
                "artifacts": iart,
                "notes_by_method_heuristic": imethods,
            }
        else:
            iref = {"path": None, "error": "not found in ilspy_dir"}
        ovr_path = ovr_root / rel
        tgt = {
            "baseline": {
                "sha256": sha256_bytes(bbytes),
                "bytes": len(bbytes),
                "lines": btxt.count("\n") + (0 if btxt.endswith("\n") else 1),
                "errors": before["per_file_errors"].get(rel, 0),
                "markers": before["per_file_markers"].get(rel, 0),
                "hard_markers": before.get("per_file_hard_markers", {}).get(rel, 0),
                "note_sites": bnotes["note_sites"],
                "notes": bnotes,
                "artifacts": artifact_counts(btxt),
            },
            "after": {
                "errors": after["per_file_errors"].get(rel, 0),
                "markers": after["per_file_markers"].get(rel, 0),
                "hard_markers": after.get("per_file_hard_markers", {}).get(rel, 0),
            },
            "ilspy_reference": iref,
            "override": None,
            "verdict": None,
        }
        if ovr_path.is_file():
            otxt = ovr_path.read_text(encoding="utf-8", errors="replace")
            hyp_lines = []
            for i, l in enumerate(otxt.splitlines(), 1):
                if "HYPOTHESIS" in l:
                    hyp_lines.append({"line": i, "text": l.strip()})
            hyp[rel] = hyp_lines
            ov = {
                "path": ovr_path.relative_to(repo).as_posix(),
                "sha256": sha256_file(ovr_path),
                "bytes": ovr_path.stat().st_size,
                "lines": otxt.count("\n") + (0 if otxt.endswith("\n") else 1),
                "hypothesis_label_lines": len(hyp_lines),
                "clean": tgt["after"]["errors"] == 0 and tgt["after"]["markers"] == 0
                and tgt["after"]["hard_markers"] == 0,
            }
            tgt["override"] = ov
            if ov["clean"]:
                tgt["verdict"] = "clean_override"
                n_clean += 1
            else:
                tgt["verdict"] = "override_not_clean"
                n_blocked += 1
        else:
            tgt["verdict"] = "blocked_il_loss"
            n_blocked += 1
            ic = (iref.get("notes") or {}).get("by_category", {})
            tgt["blocker_reason"] = (
                "No clean full-file override delivered in this wave. Recovered Assembly-CSharp.dll IL "
                "retains %d NoteDecompilerIssue loss sites (%d real unresolved method addresses, %d "
                "unmanaged loads, %d indirect call/jump sites, %d Type/ctor boilerplate) plus %d wave-3 "
                "compile errors / %d marker occurrences; reconstructing the lost instruction semantics "
                "would require guessing absent logic beyond admissible HYPOTHESIS labelling."
                % (
                    bnotes["note_sites"],
                    len(bnotes["real_method_not_found_addresses"]),
                    bnotes["by_category"].get("unmanaged_memory_load", 0),
                    bnotes["by_category"].get("indirect_call_or_jump", 0),
                    bnotes["by_category"].get("method_not_found_boilerplate_type_or_ctor", 0),
                    tgt["baseline"]["errors"], tgt["baseline"]["markers"],
                )
            )
        ledger["targets"][rel] = tgt
        md_rows.append(tgt)

    ledger["summary"] = {
        "targets": len(TARGETS),
        "clean_overrides": n_clean,
        "blocked_or_not_clean": n_blocked,
        "baseline_errors_in_targets": sum(t["baseline"]["errors"] for t in ledger["targets"].values()),
        "baseline_markers_in_targets": sum(t["baseline"]["markers"] for t in ledger["targets"].values()),
        "after_errors_in_targets": sum(t["after"]["errors"] for t in ledger["targets"].values()),
        "after_markers_in_targets": sum(t["after"]["markers"] for t in ledger["targets"].values()),
        "non_target_error_delta": sum(
            after["per_file_errors"].get(k, 0) - before["per_file_errors"].get(k, 0)
            for k in set(before["per_file_errors"]) | set(after["per_file_errors"])
            if k not in set(TARGETS)),
        "non_target_marker_delta": sum(
            after["per_file_markers"].get(k, 0) - before["per_file_markers"].get(k, 0)
            for k in set(before["per_file_markers"]) | set(after["per_file_markers"])
            if k not in set(TARGETS)),
        "conservation_all_deltas_conserved_with_0_regressions":
            ver["conservation"]["all_deltas_conserved_with_0_regressions"],
    }
    (ev / "blockers.json").write_text(json.dumps(ledger, indent=1) + "\n", encoding="utf-8")
    (ev / "hypothesis_ledger.json").write_text(
        json.dumps({"schema": "tam21-hypothesis-ledger/1", "overrides": hyp}, indent=1) + "\n",
        encoding="utf-8")
    md = ["# tam21 cluster G - per-file IL-loss audit and override status", "",
          "Generated by `taming/tam21/tools/build_evidence.py` from the wave-3 baseline tree,",
          "the fresh ILSpy decompile of recovered `Assembly-CSharp.dll`, and the fresh Roslyn",
          "compile evidence under `evidence/roslyn/`.", "",
          "| file | baseline err | baseline mk | after err | after mk | notes | real MNF addrs | unmanaged | indirect | verdict |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for t in md_rows:
        rel = next(k for k, v in ledger["targets"].items() if v is t)
        n = t["baseline"]["notes"]
        md.append("| `%s` | %d | %d | %d | %d | %d | %d | %d | %d | %s |" % (
            rel, t["baseline"]["errors"], t["baseline"]["markers"],
            t["after"]["errors"], t["after"]["markers"], n["note_sites"],
            len(n["real_method_not_found_addresses"]),
            n["by_category"].get("unmanaged_memory_load", 0),
            n["by_category"].get("indirect_call_or_jump", 0), t["verdict"]))
    md += ["", "Summary: %d clean overrides, %d blocked/not-clean; baseline target errors %d -> after %d; "
           "baseline target markers %d -> after %d; non-target error delta %d, non-target marker delta %d." % (
               n_clean, n_blocked,
               ledger["summary"]["baseline_errors_in_targets"], ledger["summary"]["after_errors_in_targets"],
               ledger["summary"]["baseline_markers_in_targets"], ledger["summary"]["after_markers_in_targets"],
               ledger["summary"]["non_target_error_delta"], ledger["summary"]["non_target_marker_delta"]), ""]
    (ev / "blockers.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(ledger["summary"], indent=1))


if __name__ == "__main__":
    main()
