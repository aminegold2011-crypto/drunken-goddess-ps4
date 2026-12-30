#!/usr/bin/env python3
"""Render docs/rev/ue_runtime_anchors.md from analysis/rev/ue_runtime_anchors.json.

The document is deterministic: no timestamps or host-specific paths are written,
so `--check` verifies the committed Markdown matches a fresh render byte-for-byte.

Usage (from the repo root):
    python -X utf8 tools/rev/p37_build_anchor_doc.py
    python -X utf8 tools/rev/p37_build_anchor_doc.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_JSON = REPO_ROOT / "analysis" / "rev" / "ue_runtime_anchors.json"
DEFAULT_PINS = REPO_ROOT / "tools" / "rev" / "p37_tool_pins.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "rev" / "ue_runtime_anchors.md"
EXPECTED_SCHEMA = "dgps4.ue-runtime-anchors.v1"
EXPECTED_ANCHORS = 13


def md_cell(value) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def code_span(value) -> str:
    text = "" if value is None else str(value)
    return "`" + text.replace("`", "'") + "`"


def render(doc: dict, pins: dict, json_bytes: bytes) -> str:
    if doc.get("schema") != EXPECTED_SCHEMA:
        raise SystemExit(f"unexpected anchor schema: {doc.get('schema')!r}")
    anchors = doc.get("anchors")
    if not isinstance(anchors, list) or len(anchors) != EXPECTED_ANCHORS:
        raise SystemExit(f"expected {EXPECTED_ANCHORS} anchors")
    summary = doc["summary"]
    binary = doc["binary"]
    lines: list[str] = []
    add = lines.append

    add("# UE5.8 runtime and reflection anchor map (task p37)")
    add("")
    add(
        "Deterministic, byte-verified anchor map of the UE5.8 runtime and reflection entry points "
        "in the original Windows shipping executable of *Drunken Goddess Reflux*. Every address "
        "below is checked against the shipping PE bytes by "
        "`tools/rev/ue_runtime_anchors.py` (pefile + capstone) and is accompanied by short "
        "Ghidra 12.2 decompilation excerpts regenerated from the original executable."
    )
    add("")
    add("| Field | Value |")
    add("| --- | --- |")
    add(f"| Task / agent | {md_cell(doc.get('task'))} / {md_cell(doc.get('agent'))} |")
    add(f"| JSON schema | {code_span(doc.get('schema'))} |")
    add(f"| Generator | {code_span(doc.get('generated_by'))} |")
    add(f"| Document generator | `tools/rev/p37_build_anchor_doc.py` |")
    add(f"| Original executable | `{md_cell(binary['name'])}` ({binary['size']:,} bytes) |")
    add(f"| Executable SHA-256 | `{binary['sha256']}` |")
    add(
        f"| Image base / entry RVA / entry VA | `{binary['image_base']}` / "
        f"`{binary['entry_rva']}` / `{binary['entry_va']}` |"
    )
    add(
        f"| PE TimeDateStamp / .pdata entries | `{binary['time_date_stamp']}` / "
        f"{binary['pdata_entries']:,} |"
    )
    add(
        f"| JSON payload | {len(json_bytes):,} bytes, sha256 `"
        f"{hashlib.sha256(json_bytes).hexdigest()}` |"
    )
    add(f"| Excerpts source sha256 | `{doc['excerpts_source']['sha256']}` |")
    add(
        f"| Anchors | {summary['anchor_count']} "
        f"({summary['anchor_confidence_counts']}) |"
    )
    add(
        f"| Claims / functions / excerpts / checks | {summary['claim_count']} / "
        f"{summary['function_count']} / {summary['excerpt_count']} / "
        f"{summary['checks_passed']:,} |"
    )
    add("")
    add("## Summary")
    add("")
    add(
        "The map contains "
        f"**{summary['anchor_count']} anchors** covering the full UE5.8 startup and reflection "
        "chain needed by the wave-5 port: PE entry → CRT main → WinMain → GuardedMain → "
        "`FEngineLoop` lifecycle (`PreInit`, `Init`, `Tick`, `Exit`); `UObject::ProcessEvent`, "
        "`UFunction::Invoke`, `FFrame` construction and the `GNatives` script-VM dispatch table; "
        "`FName` construction plus the `FNamePool` lookup/insert path and the UnrealNames "
        "hardcoded-name table; `UObject` deleting destructor, `NewObject`/`StaticConstructObject` "
        "allocation and `StaticFindObjectFast`; UClass registration, native function "
        "registration/table binding; and the `/Script/UMG` base classes (`UUserWidget`, "
        "`UWidget`, `UPanelWidget`, `UWidgetTree`, `UWidgetBlueprintGeneratedClass`, "
        "`UWidgetBlueprintLibrary`, `UCanvasPanelSlot`) with their registration stubs, native "
        "init callbacks and native function tables."
    )
    add("")
    add(
        "Confidence is split into 12 `confirmed` anchors and 1 `probable` anchor "
        "(`gnatives_script_vm`): the VM loop, on-disk GNatives table, default handler and 91 "
        "registration stubs are observed directly, but the post-static-initialization handler "
        "table was not runtime-traced. All evidence is static binary evidence; no runtime "
        "execution of the original executable is claimed."
    )
    add("")
    add("## Anchor index")
    add("")
    add("| # | Anchor id | Title | Category | Address | RVA | Confidence | Functions | Claims | Checks |")
    add("| ---: | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: |")
    for i, a in enumerate(anchors, 1):
        add(
            f"| {i} | `{a['id']}` | {md_cell(a['title'])} | {md_cell(a['category'])} | "
            f"`{a['address']}` | `{a['rva']}` | {a['confidence']} | {len(a['functions'])} | "
            f"{len(a['claims'])} | {a['checks_passed']:,} |"
        )
    add("")

    add("## Anchors")
    add("")
    for i, a in enumerate(anchors, 1):
        add(f"### {i}. {a['title']} (`{a['id']}`)")
        add("")
        add(f"- **Category:** {a['category']}")
        add(f"- **Primary address:** `{a['address']}` (RVA `{a['rva']}`)")
        add(f"- **Confidence:** `{a['confidence']}` — {a['confidence_rationale']}")
        add(f"- **Verified checks:** {a['checks_passed']:,}")
        fb = a.get("function_bounds")
        if fb:
            add(
                f"- **Function bounds (.pdata):** `{fb['start']}`–`{fb['end']}` "
                f"({fb['size']:,} bytes, {fb['fragments']} fragment(s), source: {fb['source']})"
            )
        add("")
        add(a["summary"])
        add("")
        add("#### Functions")
        add("")
        add("| Name | Role | Start | End | Size (bytes) | Fragments | Source |")
        add("| --- | --- | --- | --- | ---: | ---: | --- |")
        for f in a["functions"]:
            add(
                f"| {md_cell(f['name'])} | {md_cell(f.get('role'))} | `{f['start']}` | "
                f"`{f['end']}` | {f['size']:,} | {f['fragments']} | {md_cell(f['source'])} |"
            )
        add("")
        add(
            "`Fragments` counts merged `.pdata` fragments; `0` marks a linear-decoded "
            "function with no `.pdata` entry (see `Source`)."
        )
        add("")
        add("#### Claims")
        add("")
        add("| Claim id | Confidence | Status | Statement | Evidence | Notes / next probe |")
        add("| --- | --- | --- | --- | --- | --- |")
        for cl in a["claims"]:
            evd = ", ".join(f"`{e}`" for e in cl.get("evidence", []))
            extra = []
            if cl.get("notes"):
                extra.append(cl["notes"])
            if cl.get("next_probe"):
                extra.append("Next probe: " + cl["next_probe"])
            add(
                f"| `{cl['id']}` | {cl['confidence']} | {md_cell(cl.get('status'))} | "
                f"{md_cell(cl['statement'])} | {evd} | {md_cell(' '.join(extra))} |"
            )
        add("")
        add("#### Instruction / table evidence")
        add("")
        add("| Kind | Address | Detail |")
        add("| --- | --- | --- |")
        for ev in a["evidence"]:
            addr = ev.get("address")
            addr_s = f"`{addr}`" if addr else "—"
            add(f"| {md_cell(ev['kind'])} | {addr_s} | {md_cell(ev['detail'])} |")
        add("")
        details = a.get("details")
        if details:
            add("#### Structured details")
            add("")
            add("```json")
            add(json.dumps(details, indent=2, sort_keys=True, ensure_ascii=False))
            add("```")
            add("")
        add("#### Ghidra pseudocode excerpts")
        add("")
        for ex in a["pseudocode_excerpts"]:
            add(
                f"**`{ex['id']}`** — target `{ex['target_key']}` at `{ex['function']}`. "
                f"{ex['description']} _Origin: {ex['origin']}._"
            )
            add("")
            code = ex["code"]
            if "```" in code:
                raise SystemExit(f"code fence collision in excerpt {ex['id']}")
            add("```c")
            add(code)
            add("```")
            add("")

    add("## Reproducing from the original executable")
    add("")
    add(
        "The original executable is never committed. Fetch it into the fleet cache with "
        "`python bin\\ps4-fetch.py ensure` (workspace root, outside `repo/`); the extracted path "
        "is `C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\"
        "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` "
        f"({binary['size']:,} bytes, sha256 `{binary['sha256']}`)."
    )
    add("")
    add("### Pinned toolchain")
    add("")
    add("| Tool | Version | Size (bytes) | SHA-256 | Source |")
    add("| --- | --- | ---: | --- | --- |")
    add(
        f"| Python | {pins['python']['version']} | — | — | system interpreter |"
    )
    add(
        f"| capstone (pip) | {pins['pip_packages']['capstone']} | — | — | PyPI |"
    )
    add(
        f"| pefile (pip) | {pins['pip_packages']['pefile']} | — | — | PyPI |"
    )
    for d in pins["downloads"]:
        add(
            f"| {md_cell(d['name'])} | {md_cell(d['version'])} | {d['size']:,} | "
            f"`{d['sha256']}` | {md_cell(d['url'])} |"
        )
    add("")
    add(
        "REA / radare2 are not required by this map: the reproducible extraction path is "
        "Ghidra 12.2 headless (`DecompileAnchors.java`) plus pefile/capstone byte-level "
        "assertions, so no REA or r2 invocation is claimed as run for p37."
    )
    add("")
    add("Install the Python packages and (once) the pinned Java/Ghidra archives:")
    add("")
    add("```powershell")
    add("python -m pip install capstone==5.0.7 pefile==2024.8.26")
    add("```")
    add("")
    add("### One-command reproduction")
    add("")
    add(
        "From the repository root on Windows, `tools/rev/p37_reproduce.ps1` downloads and "
        "SHA-256-verifies the pinned JDK/Ghidra archives into `C:\\dgps4-cache\\rev-tools` "
        "(if absent), imports the shipping executable into a temporary Ghidra project with "
        "`-noanalysis`, runs `DecompileAnchors.java` over all 58 targets in "
        "`tools/rev/ghidra_targets.tsv`, regenerates `tools/rev/pseudocode_excerpts.json`, "
        "regenerates/checks `analysis/rev/ue_runtime_anchors.json`, and regenerates/checks this "
        "document:"
    )
    add("")
    add("```powershell")
    add("powershell -NoProfile -ExecutionPolicy Bypass -File tools\\rev\\p37_reproduce.ps1")
    add("```")
    add("")
    add("### Exact individual commands (tested on the p37 owner RDP)")
    add("")
    add("```powershell")
    add("$env:JAVA_HOME = 'C:\\dgps4-cache\\rev-tools\\jdk-25.0.5.1+2'")
    add("$env:GHIDRA_HEADLESS_MAXMEM = '8G'")
    add("$work = 'C:\\dgps4-cache\\rev-work\\p37'")
    add("New-Item -ItemType Directory -Force \"$work\\ghidra_proj\",\"$work\\ghidra_out\" | Out-Null")
    add("")
    add(
        "& 'C:\\dgps4-cache\\rev-tools\\ghidra_12.2_PUBLIC\\support\\analyzeHeadless.bat' "
        "\"$work\\ghidra_proj\" dg_p37 `"
    )
    add(
        "    -import 'C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\"
        "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe' `"
    )
    add("    -noanalysis `")
    add("    -scriptPath \"$PWD\\tools\\rev\\p37_ghidra\" `")
    add("    -postScript DecompileAnchors.java \"$PWD\\tools\\rev\\ghidra_targets.tsv\" \"$work\\ghidra_out\" `")
    add("    -deleteProject")
    add("")
    add(
        "python -X utf8 tools\\rev\\p37_extract_pseudocode_excerpts.py "
        "--ghidra-dir \"$work\\ghidra_out\" --out tools\\rev\\pseudocode_excerpts.json"
    )
    add("python -X utf8 tools\\rev\\ue_runtime_anchors.py")
    add("python -X utf8 tools\\rev\\ue_runtime_anchors.py --check")
    add("python -X utf8 tools\\rev\\p37_build_anchor_doc.py")
    add("python -X utf8 tools\\rev\\p37_build_anchor_doc.py --check")
    add("```")
    add("")
    add("Observed results of that reproduction on 2026-12-30:")
    add("")
    add("- `DecompileAnchors.java` reported `DecompileAnchors done: 58`; all 58 manifest rows are `ok`.")
    add(
        "- `p37_extract_pseudocode_excerpts.py` wrote 31 excerpts from 58 decompile files; "
        "the regenerated `tools/rev/pseudocode_excerpts.json` is byte-identical to the committed "
        f"file (sha256 `{doc['excerpts_source']['sha256']}`)."
    )
    add(
        f"- `ue_runtime_anchors.py` wrote {len(json_bytes):,} bytes (sha256 "
        f"`{hashlib.sha256(json_bytes).hexdigest()}`) with anchors={summary['anchor_count']} "
        f"functions={summary['function_count']} claims={summary['claim_count']} "
        f"excerpts={summary['excerpt_count']} checks={summary['checks_passed']}; `--check` "
        "reported the committed JSON byte-identical."
    )
    add("- No original executable, decompile dump, or Ghidra project is committed to git.")
    add("")
    add("## Confidence and limitations")
    add("")
    add(
        "- **Confirmed** anchors are backed by direct PE byte/instruction/table checks and "
        "matching Ghidra 12.2 pseudocode. **Probable** (`gnatives_script_vm`) additionally "
        "requires runtime confirmation that the static-initializer stubs populate the GNatives "
        "table; the exact next probe is recorded in the claim "
        "`p37.gnatives_script_vm.effective-handler-map`."
    )
    add(
        "- Evidence is static only. Runtime behavior (calling convention details, actual handler "
        "slots after startup, UMG construction order) is not executed here and must be validated "
        "by the consuming tasks (p09/p38 EventScript VM, p10/p44 UI/UMG, p01 index)."
    )
    add(
        "- `ProcessEvent` 0x1414cf160 and `UFunction::Invoke` 0x1413ee620 were independently "
        "cross-checked by p01 (agent-5) against the same shipping executable."
    )
    add(
        "- The UnrealNames range 0x141304920–0x141307e36 is hardcoded FName registration "
        "(`UnrealNames.cpp`, `FNamePool.DuplicateHardcodedName`, `ExecuteUbergraph` at "
        "0x146963e80), not Blueprint dispatch; this corrects earlier tentative labeling."
    )
    add(
        "- The original executable path string embedded in `docs` is the canonical fleet cache "
        "path only; `analysis/rev/ue_runtime_anchors.json` contains no host paths."
    )
    add("")
    add("## Handoff notes")
    add("")
    add(
        "- **p01 / agent-5 (decompile index):** consume `analysis/rev/ue_runtime_anchors.json` "
        "anchors and `tools/rev/ue_runtime_anchors.py` checks; ProcessEvent/Invoke cross-check "
        "already reconciled."
    )
    add(
        "- **p09 / p38 (EventScript VM):** `gnatives_script_vm` contains the GNatives table at "
        "0x148650550, default handler 0x1414bfa10 and the decoded opcode→handler map (with the "
        "probable effective-table caveat); `fframe_construction`/`ufunction_invoke` cover FFrame "
        "layout and script/native dispatch."
    )
    add(
        "- **p10 / p44 (UI/UMG):** `umg_widget_base_classes` lists the seven `/Script/UMG` base "
        "registration stubs, sizes/flags and the five native function tables (67/57/10/54/18 rows)."
    )
    add(
        "- **p76 / agent-60 (evidence ledger):** top-level schema is "
        "`dgps4.ue-runtime-anchors.v1`; each anchor has `id`, `category`, `address`, `rva`, "
        "`confidence`, `evidence[]` `{kind,address,detail}` and `claims[]` "
        "`{id,statement,confidence,status,evidence[],notes?,next_probe?}`; per-anchor `claims` "
        "list evidence as hex address strings and attach pseudocode excerpts by id."
    )
    add("")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", default=str(DEFAULT_JSON))
    ap.add_argument("--pins", default=str(DEFAULT_PINS))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--check", action="store_true",
                    help="verify the existing document matches a fresh render byte-for-byte")
    args = ap.parse_args(argv)
    json_path = Path(args.json)
    json_bytes = json_path.read_bytes()
    doc = json.loads(json_bytes.decode("utf-8"))
    pins = json.loads(Path(args.pins).read_text(encoding="utf-8"))
    text = render(doc, pins, json_bytes).encode("utf-8")
    out_path = Path(args.out)
    if args.check:
        if not out_path.is_file():
            print(f"CHECK FAILED: missing document {out_path}", file=sys.stderr)
            return 2
        if out_path.read_bytes() != text:
            cur = out_path.read_bytes()
            print(
                f"CHECK FAILED: {out_path} differs from fresh render "
                f"(existing {len(cur)} bytes, new {len(text)} bytes)",
                file=sys.stderr,
            )
            return 2
        print(
            f"OK: {out_path.name} is byte-identical ({len(text)} bytes, "
            f"sha256 {hashlib.sha256(text).hexdigest()})"
        )
        return 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(text)
    print(
        f"wrote {out_path} ({len(text)} bytes, sha256 {hashlib.sha256(text).hexdigest()})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
