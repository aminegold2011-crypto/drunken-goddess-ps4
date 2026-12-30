#!/usr/bin/env python3
"""Render docs/rev/fam_dossier.md from analysis/rev/fam_functions.json.

Pure standard library and deterministic: running twice on the same JSON emits
byte-identical Markdown. With --check, exits non-zero if the committed doc is
stale instead of rewriting it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

DEFAULT_REPO = Path(__file__).resolve().parents[2]


def esc(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", "<br>")


def fence(text: str, lang: str = "text") -> str:
    return f"```{lang}\n{text}\n```"


def json_compact(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def render(rec: dict, json_sha: str) -> str:
    by_va = {f["va"]: f for f in rec["functions"]}
    lines: list[str] = []
    add = lines.append

    def fn_label(va) -> str:
        if isinstance(va, dict):
            va = va.get("va", "")
        f = by_va.get(va)
        return f"{va} `{f['id']}`" if f else f"{va} (not a p43 function record)"

    def fn_list(vas) -> str:
        return ", ".join(fn_label(v) for v in vas) if vas else "—"

    def table(headers, rows) -> None:
        add("| " + " | ".join(headers) + " |")
        add("|" + "|".join("---" for _ in headers) + "|")
        for row in rows:
            add("| " + " | ".join(esc(c) for c in row) + " |")
        add("")

    def bullets(items) -> None:
        for it in items:
            add(f"- {it}")
        add("")

    exe = rec["original_exe"]
    add("# Fam, skill runtime and cut-in/trick flow dossier (p43)")
    add("")
    add("Static reverse-engineering dossier for the Fam / skill runtime, rule 0010,")
    add("cut-in/trick command flow and the `fam_runtime_manifest.json` / b17 check")
    add("mapping in the Drunken Goddess Reflux UE 5.8.0 shipping executable.")
    add("")
    table(
        ["Field", "Value"],
        [
            ("Task", f"{rec['task']} (agent {rec['agent']})"),
            ("Machine-readable evidence", "`analysis/rev/fam_functions.json`"),
            ("JSON schema", f"`{rec['schema']}`"),
            ("JSON SHA-256", f"`{json_sha}`"),
            ("Generator", f"`{rec['generator']}` v`{rec['generator_version']}`"),
            ("Verifier", f"`{rec.get('verifier', 'tools/rev/fam_runtime_probe.py')}`"),
            ("Doc renderer", "`tools/rev/gen_fam_dossier.py`"),
            ("Original executable", f"`{exe['path_name']}`"),
            ("Exe size / SHA-256", f"{exe['bytes']} bytes / `{exe['sha256']}`"),
            ("PE image base / machine / magic", f"{exe['image_base']} / {exe['machine']} / {exe['optional_magic']}"),
            ("Sections", ", ".join(exe["sections"])),
        ],
    )
    add("## 1. Scope, method and evidence limits")
    add("")
    add(rec["source_policy"])
    add("")
    add("### Evidence scope")
    add("")
    table(["Aspect", "Coverage"], [[k, v] for k, v in rec["evidence_scope"].items() if not isinstance(v, list)])
    for k, v in rec["evidence_scope"].items():
        if isinstance(v, list):
            add(f"**{k}:**")
            add("")
            bullets(v)
    add("### Confidence legend")
    add("")
    table(["Confidence", "Meaning"], [[k, v] for k, v in rec["confidence_legend"].items()])
    add("### Reproduce")
    add("")
    add("```powershell")
    add("python -m pip install capstone==5.0.7 pefile==2024.8.26   # builder only; verifier is pure stdlib")
    add("python tools/rev/fam_kb/build_fam_json.py                  # emits analysis/rev/fam_functions.json")
    add("python tools/rev/fam_runtime_probe.py                      # independent 371-check verifier")
    add("python tools/rev/gen_fam_dossier.py --check                # this document")
    add("```")
    add("")

    # Inventory summary
    add("## 2. Inventory summary")
    add("")
    groups = sorted({f["group"] for f in rec["functions"]})
    conf_counts: dict[str, int] = {}
    for f in rec["functions"]:
        conf_counts[f["confidence"]] = conf_counts.get(f["confidence"], 0) + 1
    table(
        ["Item", "Count"],
        [
            ("Anchored function records", len(rec["functions"])),
            ("Command classes (registration + vtable + thunk)", len(rec["commands"])),
            ("Verified data constants", len(rec["constants"])),
            ("Data layouts", len(rec["data_layouts"])),
            ("Runtime flows", len(rec["runtime_flows"])),
            ("b17 check categories / checks", f"{len(rec['b17_check_mapping'])} / {sum(c['check_count'] for c in rec['b17_check_mapping'])}"),
            ("Manifest flow/trigger mappings", len(rec["manifest_trigger_mapping"])),
            ("Manifest 20-gap cross-references", len(rec["manifest_gap_crossref"])),
            ("p08 corrections", len(rec["p08_corrections"])),
            ("Explicit blockers / partial records", len(rec["blockers"])),
        ],
    )
    table(["Function group", "Records"], [[g, sum(1 for f in rec["functions"] if f["group"] == g)] for g in groups])
    table(["Confidence", "Records"], [[k, v] for k, v in sorted(conf_counts.items())])

    add("## 3. Runtime flows")
    add("")
    for fl in rec["runtime_flows"]:
        add(f"### {fl['title']} (`{fl['id']}`)")
        add("")
        add(f"**Confidence:** `{fl['confidence']}`")
        add("")
        add(fl["summary"])
        add("")
        add("**Entry functions:** " + fn_list(fl["entry_functions"]))
        add("")
        add("**Related functions:** " + fn_list(fl["related_functions"]))
        add("")
        add("**Decoded flow steps:**")
        add("")
        for i, st in enumerate(fl["steps"], 1):
            add(f"{i}. {st}")
        add("")
        if fl.get("vectors"):
            add("**Vectors (derived from decoded pseudocode; not executed in the shipping binary):**")
            add("")
            table(["Input", "Expected", "Basis"], [[v.get("input", ""), v.get("expected", ""), v.get("basis", "")] for v in fl["vectors"]])
        if fl.get("notes"):
            add(f"**Notes:** {fl['notes']}")
            add("")

    add("## 4. Rule 0010, disabled-pool skills and legacy placeholders")
    add("")
    r = rec["rule_0010_and_legacy"]
    r10 = r["rule_0010"]
    add(f"### Rule 0010 — `{r10['asset']}`")
    add("")
    table(["Field", "Value"], [[k, json_compact(v) if isinstance(v, (dict, list)) else v] for k, v in r10["fields"].items()])
    add(f"- **Class:** `{r10['className']}`")
    add(f"- **Main game rule reference:** {r10['main_rule_reference']}")
    add(f"- **Native consequence:** {r10['native_consequence']}")
    add(f"- **Confidence:** {r10['confidence']}")
    add("")
    add("### Other disabled-pool items (bIsEnabled=false)")
    add("")
    table(
        ["Asset", "bIsEnabled", "Serialized in GameLevel pools", "CutInCategory", "Note"],
        [[d["asset"], d["bIsEnabled"], ", ".join(d["present_in_game_levels"]), d.get("cutin_category"), d.get("note", "")] for d in r["disabled_pool_items"]],
    )
    add("### Legacy placeholders")
    add("")
    lp = r["legacy_placeholders"]
    add(f"- Assets: {', '.join('`' + a + '`' for a in lp['assets'])}")
    add(f"- Present in: `{lp['present_in']}`")
    add(f"- Replacement: {lp['replacement']}")
    add(f"- External gameplay refs: `{lp['external_gameplay_refs']}`")
    add(f"- Confidence: {lp['confidence']}")
    add("")
    add("### Dead event reference")
    add("")
    de = r["dead_event_reference"]
    add(f"- Target: `{de['target']}` — {de['status']}")
    add(f"- DemoBuild guard: `{de['demo_build_guard_va']}` — {de['demo_build_guard']}")
    add(f"- Contrast: {de['contrast']}")
    add(f"- Confidence: {de['confidence']}")
    add("")
    add("### Trick assets")
    add("")
    for name, val in r["trick_assets"].items():
        add(f"- `{name}`: {json_compact(val)}")
    add("")

    add("## 5. Command classes, vtables, registrations and thunks")
    add("")
    table(
        ["Class", "Parent", "Registration VA", "Thunk VA", "Constructor VA", "Vtable VA", "Notes"],
        [[c["name"], c.get("parent") or "—", c["registration_va"], c["thunk_va"], c["constructor_va"], c["vtable_va"], c.get("notes", "")] for c in rec["commands"]],
    )
    for c in rec["commands"]:
        add(f"### `{c['name']}`")
        add("")
        add(f"- Registration `{c['registration_va']}` size {c['registration']['size']} sha256 `{c['registration']['anchor_sha256']}` entry `{c['registration']['entry_bytes_hex']}`")
        th = c["thunk"]
        add(f"- Thunk `{th['va']}` bytes `{th['bytes_hex']}` -> constructor `{th['jump_target']}`")
        add(f"- Vtable `{c['vtable_va']}` verified slots:")
        add("")
        table(["Slot", "Target VA", "Function record"], [[s, va, fn_label(va)] for s, va in c["verified_slots"].items()])
    add("")

    add("## 6. Data layouts")
    add("")
    for dl in rec["data_layouts"]:
        add(f"### {dl['struct']}")
        add("")
        if dl.get("stride"):
            add(f"- Stride: `{dl['stride']}`")
        add(f"- Evidence: {dl.get('evidence', '')}")
        add(f"- Confidence: `{dl.get('confidence', 'see fields')}`")
        add("")
        table(["Offset", "Type", "Meaning", "Confidence"], [[f.get("offset", ""), f.get("type", ""), f.get("meaning", ""), f.get("confidence", "")] for f in dl["fields"]])
    add("## 7. Verified constants")
    add("")
    table(
        ["Name", "VA", "Size", "Value", "Bytes hex", "SHA-256", "Role"],
        [[c["name"], c["va"], c["size"], c.get("value", ""), c["bytes_hex"][:64] + ("…" if len(c["bytes_hex"]) > 64 else ""), c["anchor_sha256"], c.get("role", "")] for c in rec["constants"]],
    )

    add("## 8. b17 check mapping (133 checks)")
    add("")
    add("Every check id emitted by `tools/gameplay/fam_b17_probe.py` is assigned to exactly one category below; the verifier reruns the live b17 probe and requires exact coverage of all 133 ids.")
    add("")
    table(
        ["Category", "Checks", "Exe functions"],
        [[c["category"], c["check_count"], fn_list(c.get("exe_functions", []))] for c in rec["b17_check_mapping"]],
    )
    for c in rec["b17_check_mapping"]:
        add(f"### b17 category `{c['category']}` ({c['check_count']} checks)")
        add("")
        add(c["interpretation"])
        add("")
        if c.get("exe_functions"):
            add("**Exe functions:**")
            add("")
            for fn in c["exe_functions"]:
                va = fn.get("va")
                extra = fn.get("role") or fn.get("name") or ""
                add(f"- `{va}` — {extra} ({fn_label(va)})")
            add("")
        if c.get("data_refs"):
            add("**Data references:**")
            add("")
            bullets([f"`{d}`" for d in c["data_refs"]])
        add("**Check ids:**")
        add("")
        bullets([f"`{cid}`" for cid in c["check_ids"]])
    add("")

    add("## 9. `fam_runtime_manifest.json` flow/trigger mapping")
    add("")
    add("`fam_runtime_manifest.json` (`dgps4.fam-runtime.v1`, sha-pinned by the verifier) has no top-level `triggers` key; the table and records below map its actual flow-bearing sections.")
    add("")
    table(
        ["Manifest path", "Status", "Value (compact)", "Exe functions"],
        [[t["manifest_path"], t.get("status", "absent"), json_compact(t["value"]) if "value" in t else "—", fn_list(t.get("exe_functions", []))] for t in rec["manifest_trigger_mapping"]],
    )
    for t in rec["manifest_trigger_mapping"]:
        add(f"### `{t['manifest_path']}`")
        add("")
        if "present" in t:
            add(f"- Present: `{t['present']}` — {t.get('note', '')}")
        if "value" in t:
            add(f"- Value: `{json_compact(t['value'])}`")
        add(f"- Status: `{t.get('status', '')}`")
        add(f"- Exe functions: {fn_list(t.get('exe_functions', []))}")
        add(f"- Interpretation: {t.get('interpretation', '')}")
        add("")

    add("## 10. Manifest 20-gap cross-reference")
    add("")
    table(
        ["#", "p59 classification", "p59 status", "p43 status", "Resolved-by", "Blockers"],
        [[g["index"], g.get("p59_classification", ""), g.get("p59_status", ""), g["p43_status"], len(g["resolved_by"]), ", ".join(g["blockers"]) or "—"] for g in rec["manifest_gap_crossref"]],
    )
    for g in rec["manifest_gap_crossref"]:
        add(f"### Gap {g['index']} — {g['p59_classification']}")
        add("")
        add(f"- **Manifest gap text:** {g['manifest_gap']}")
        add(f"- **Gap SHA-256:** `{g['gap_sha256']}`")
        add(f"- **p59 status:** `{g.get('p59_status', '')}`")
        add(f"- **p43 status:** `{g['p43_status']}`")
        add(f"- **Resolved-by functions:** {fn_list(g['resolved_by'])}")
        add(f"- **Blockers:** {', '.join('`' + b + '`' for b in g['blockers']) if g['blockers'] else '—'}")
        add(f"- **p43 finding:** {g['p43_finding']}")
        add(f"- **Remaining:** {g['remaining']}")
        add("")

    add("## 11. p08 corrections")
    add("")
    add("Independent verification of earlier p08 attributions found the following corrections; each row is anchored in the exe by the verifier.")
    add("")
    for c in rec["p08_corrections"]:
        add(f"### `{c['claimed_va']}`")
        add("")
        add(f"- **Earlier claim:** {c['claimed_role']}")
        add(f"- **Actual role:** {c['actual_role']}")
        add(f"- **Evidence:** {c['evidence']}")
        add("")

    add("## 12. Explicit blockers")
    add("")
    table(
        ["Blocker", "Status", "Scope", "Related functions"],
        [[b["id"], b["status"], b["scope"], fn_list(b.get("related_functions", []))] for b in rec["blockers"]],
    )
    for b in rec["blockers"]:
        add(f"### `{b['id']}` — {b['status']}")
        add("")
        add(f"- **Scope:** {b['scope']}")
        add(f"- **Detail:** {b['detail']}")
        add(f"- **Next probe:** {b['next_probe']}")
        add("")

    add("## 13. Function reference (150 records)")
    add("")
    for grp in groups:
        fns = [f for f in rec["functions"] if f["group"] == grp]
        add(f"### Group `{grp}` ({len(fns)} records)")
        add("")
        for f in fns:
            add(f"#### `{f['id']}` — {f['name']}")
            add("")
            add(f"- **VA:** `{f['va']}`  **Confidence:** `{f['confidence']}`  **Anchor:** `{f['anchor_kind']}` size {f['size']} bytes")
            add(f"- **Anchor SHA-256:** `{f['anchor_sha256']}`  **Entry bytes:** `{f['entry_bytes_hex']}`")
            add(f"- **Role:** {f['role']}")
            add("")
            add("Pseudocode:")
            add("")
            add(fence(f["pseudocode"]))
            add("")
            if f.get("fields"):
                add("Fields / offsets:")
                add("")
                bullets([f"`{x}`" for x in f["fields"]])
            if f.get("call_sites"):
                add("Direct / indirect call sites:")
                add("")
                for cs in f["call_sites"]:
                    if "target" in cs:
                        callee = cs.get("callee", "")
                        add(f"- +{cs['offset']:#x} -> `{cs['target']}`" + (f" (`{callee}`)" if callee else ""))
                    else:
                        add(f"- +{cs['offset']:#x} indirect RIP -> `{cs['indirect_rip']}`")
                add("")
            if f.get("vectors"):
                add("Vectors:")
                add("")
                table(["Input", "Expected", "Basis"], [[v.get("input", ""), v.get("expected", ""), v.get("basis", "")] for v in f["vectors"]])
            if f.get("blockers"):
                add("Record blockers:")
                add("")
                bullets(f["blockers"])
            if f.get("links"):
                add("Related functions: " + fn_list(f["links"]))
                add("")
            if f.get("notes"):
                add(f"Notes: {f['notes']}")
                add("")
    add("## 14. Cross-check with p08 and p57 deliveries")
    add("")
    xc = rec.get("crosscheck", {})
    if xc:
        p8 = xc.get("p08", {})
        add("### p08 - Fam/skill runtime recovery (`agent-23/p08`)")
        add("")
        table(
            ["Field", "Value"],
            [
                ("Branch / commit", f"`{p8.get('branch')}` @ `{p8.get('commit')}`"),
                ("Artifact", f"`{p8.get('artifact')}` ({p8.get('artifact_bytes')} B, SHA-256 `{p8.get('artifact_sha256')}`)"),
                ("Function counts", f"p08 {p8.get('functions_in_p08')} / p43 {len(rec['functions'])}; shared VAs {p8.get('shared_vas_with_p43')}, p43-only {p8.get('p43_only_vas')}"),
                ("Naming", p8.get("naming", "")),
                ("Rule 0010", p8.get("rule_0010_agreement", "")),
                ("Handler resolution", p8.get("command_handler_resolution", "")),
                ("Verification", p8.get("verification", "")),
            ],
        )
        p57 = xc.get("p57", {})
        add("### p57 - 3D/content inventory (`agent-30/p57`)")
        add("")
        table(
            ["Field", "Value"],
            [
                ("Branch / commit", f"`{p57.get('branch')}` @ `{p57.get('commit')}`"),
                ("Artifact", f"`{p57.get('artifact')}`"),
                ("Fam animation data assets", f"{p57.get('fam_animation_data_assets_total')} total ({p57.get('fam_animation_data_assets_kind_counts')})"),
                ("fam_animations.json rows", f"{p57.get('in_fam_animations_json')} ({p57.get('fam_animations_json_backends')}); extra DA_ComicMovie_* = {p57.get('extra_da_comicmovie_not_in_fam_animations_json')}"),
                ("DA_FamTrickCutIn entries", p57.get("fam_trick_cut_in_entries")),
                ("Note", p57.get("note", "")),
            ],
        )
    add("## 15. Verification record")
    add("")
    add("- `python tools/rev/fam_runtime_probe.py` re-reads the original exe (SHA-256 pinned), verifies every function anchor byte hash, call site encoding, vtable slot, thunk rel32 target, registration anchor, data constant, runtime-flow VA reference, b17 133-check coverage, manifest gap text/hash alignment, rule 0010/legacy cooked fields, and runs `tools/gameplay/fam_b17_probe.py` live (133/133).")
    add("- Expected summary: 371 checks, 371 passed, 0 failed.")
    add("- Generator determinism: `tools/rev/fam_kb/build_fam_json.py` run twice emits identical bytes; `tools/rev/gen_fam_dossier.py --check` confirms this document matches the JSON.")
    add("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Render/verify docs/rev/fam_dossier.md from fam_functions.json")
    ap.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--doc", type=Path, default=None)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    jp = args.json or (repo / "analysis/rev/fam_functions.json")
    dp = args.doc or (repo / "docs/rev/fam_dossier.md")
    raw = jp.read_bytes()
    rec = json.loads(raw.decode("utf-8"))
    doc = render(rec, hashlib.sha256(raw).hexdigest())
    if args.check:
        if not dp.exists():
            print(f"MISSING {dp}", file=sys.stderr)
            return 1
        cur = dp.read_text(encoding="utf-8")
        if cur != doc:
            print(f"STALE {dp}", file=sys.stderr)
            return 1
        print(f"OK {dp} matches {jp} sha256={hashlib.sha256(raw).hexdigest()} bytes={len(doc.encode('utf-8'))}")
        return 0
    dp.parent.mkdir(parents=True, exist_ok=True)
    dp.write_text(doc, encoding="utf-8", newline="\n")
    print(f"wrote {dp} bytes={len(doc.encode('utf-8'))} json_sha256={hashlib.sha256(raw).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
