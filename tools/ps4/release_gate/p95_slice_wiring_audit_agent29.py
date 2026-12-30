#!/usr/bin/env python3
"""p95 helper agent-29: slice-wiring + release-gate truthfulness audit.

Independent, stdlib-only verifier for the p95 final release gate focused on
the p86 scoring slice and the p91/p92 PS4 entry/session wiring, plus a fresh
truthfulness check of the committed release gate bundle and the 15 p85
blockers.

What it verifies (all from real git tree objects and real command exits):

  1. p86 scoring slice
     - blob match matrix of the p86 owner slice against the candidate tree;
     - semantic markers: no synthetic victory-coin override hook
       (`victory_coin_reward = [...] -> return 100`), recovered scoring facade
       and p07 address bindings, recovered scoring_ui bindings, p86
       conformance test + p86 report, r15 trace pin hash.
  2. p91/p92 PS4 entry + session wiring
     - RuntimeEngine, RuntimeStateTelemetry, runtime_entry_v2 doc, host flow
       tests;
     - entry flow mode: AUTO_FLOW (unconditional `flow.advance()` with no
       input edge) vs INPUT_DRIVEN (p92 runtime_entry_flow `just_pressed`
       router dispatched from ps4_entry.cpp);
     - p29 markers preserved (`device_markers.*`, console-command/fatal CLI
       flags, `ps4_runtime_ports.h` `frame_step` hook);
     - p28 GNM 3D scene files (gnm_scene3d*, dg_scene3d shaders) and the p92
       ELF d6942f9a... evidence anchor;
     - optional integration matrix over other published candidate branches.
  3. Gate truthfulness
     - committed final_verdict.json / components.json / evidence_manifest.json
       hashes vs the pinned p85 bundle, tree.head vs candidate commit;
     - RELEASE_READY accepted only when exit_code==0, release_ready==true,
       no blockers, every component PASS, 12/12 console gates PASS with a
       verified device run directory and no placeholder sign-off fields;
     - positive release claims in canonical docs scanned (false-claim guard);
     - optional live reruns (`--run-live --worktree <clean candidate dir>`):
       release_gate.py, check_wave5_no_placeholders.py --strict,
       release_truth_gate.py --with-device-selftest, verify_p30_release.py.
  4. p85 15-blocker closure table
     - each pinned p85 blocker mapped to real closure checks on the candidate
       and cross-checked against the live (or committed) component status;
       CLOSED requires the underlying real check, never just a prose claim.

Exit codes:
  0  audit ran and the candidate is validly RELEASE_READY (all checks pass,
     fresh gate exit 0, 15/15 blockers closed, p86 integrated, input-driven
     entry wiring) -- the only condition for a truthful release signoff;
  2  audit ran and the truthful verdict is BLOCKED (not release-ready);
  1  usage / IO / internal error or failed `--selftest`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.p95.slice-wiring-audit.agent29.v1"

P85_PINNED = {
    "verdict_sha256": "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304",
    "components_sha256": "274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937",
    "manifest_sha256": "e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2",
    "tree_head": "df88f5dd0d5d06f03e421d0278679261cf76d727",
}

P86_BASE_DEFAULT = "2e3b7054"
P86_SLICE_PATHS = [
    "analysis/gameplay/r15_full_round_trace.txt",
    "docs/gameplay/session_controller.md",
    "reports/helpers/p86-agent-29.md",
    "reports/tasks/p86.md",
    "src/gameplay/main_game_session.cpp",
    "src/gameplay/main_game_session.h",
    "src/gameplay/scoring.cpp",
    "src/gameplay/scoring.h",
    "src/scoring_ui/scoring_ui.cpp",
    "src/scoring_ui/scoring_ui.h",
    "tests/gameplay/test_main_game_session_results.cpp",
    "tests/gameplay/test_main_game_session_scenario.cpp",
    "tests/gameplay/test_p16_agent45_signed_number.py",
    "tests/gameplay/test_scoring.cpp",
    "tests/scoring_ui/CMakeLists.txt",
    "tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp",
    "tests/scoring_ui/test_scoring_ui.cpp",
    "tools/gameplay/p16_agent5_scoring_conformance.py",
]

P92_ELF_SHA256 = "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35"
P92_ELF_BYTES = 7950664

P85_BLOCKERS = [
    {
        "id": "B01",
        "component": "release_artifacts",
        "text": "published PKG v2 embeds p21 GNM-ON ELF 796913c1... (4,212,768 B) with zero p29 "
                "device-marker emitters and no p28 runtime: v2.1 repack required",
    },
    {
        "id": "B02",
        "component": "release_artifacts",
        "text": "0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run)",
    },
    {
        "id": "B03",
        "component": "parity_original",
        "text": "0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass",
    },
    {
        "id": "B04",
        "component": "parity_original",
        "text": "p14 parity tool not merged into candidate tree; original game cache not present on this host",
    },
    {
        "id": "B05",
        "component": "no_placeholder",
        "text": "44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules triggered)",
    },
    {
        "id": "B06",
        "component": "p28_runtime",
        "text": "origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md",
    },
    {
        "id": "B07",
        "component": "p28_runtime",
        "text": "ps4_entry.cpp on owner branch does not wire RuntimeEngine / real-flow host driver; "
                "entry audit remains 2/10 source (boot/gameplay/ui/story_event real-flow symbols missing)",
    },
    {
        "id": "B08",
        "component": "p28_runtime",
        "text": "p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) "
                "are on owner branch only and absent from the p85 candidate tree",
    },
    {
        "id": "B09",
        "component": "p28_runtime",
        "text": "no runtime_engine.* or docs/ps4/runtime_entry_v2.md on owner branch; agent-9 host test "
                "exists only on agent-9/help-p28 and is not integrated",
    },
    {
        "id": "B10",
        "component": "p30_release",
        "text": "v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1)",
    },
    {
        "id": "B11",
        "component": "p30_release",
        "text": "agent-4/p30 @75e5882 unmerged into main 4d32e97",
    },
    {
        "id": "B12",
        "component": "docs_claims",
        "text": "0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence",
    },
    {
        "id": "B13",
        "component": "docs_claims",
        "text": "canonical docs/register reconciliation is branch-local; origin/main 4d32e97 retains stale wave-4 claims",
    },
    {
        "id": "B14",
        "component": "docs_claims",
        "text": "66-items dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, 6 hardware pending",
    },
    {
        "id": "B15",
        "component": "docs_claims",
        "text": "wave-5 parity vs original and no-placeholder criteria unmet",
    },
]

DOC_CLAIM_PATHS = [
    "README.md",
    "docs/project_status.md",
    "docs/RELEASE_NOTES.md",
    "docs/ps4/release_signoff.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/packaging.md",
]
FALSE_RELEASE_CLAIM_RE = re.compile(
    r"(release[_ -]?ready\s*[:=]\s*true)"
    r"|(\bstatus\s*[:=]\s*\*{0,2}RELEASE_READY\b)"
    r"|(signed off for release)",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(
    r"\b(not|never|no|blocked|pending|cannot|false|unless|without|isn't|is not|must not)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Tree readers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class GitError(RuntimeError):
    pass


class GitTree:
    """Read-only view of a git ref (commit) in a local repository."""

    def __init__(self, repo: str | Path, ref: str):
        self.repo = str(repo)
        self.ref = ref
        self._files: list[str] | None = None
        self._file_set: set[str] | None = None
        self._blob_cache: dict[str, bytes | None] = {}

    def git(self, *args: str, binary: bool = False, ok_codes=(0,)):
        proc = subprocess.run(
            ["git", "-C", self.repo, *args],
            capture_output=True,
        )
        if proc.returncode not in ok_codes:
            raise GitError(
                f"git {' '.join(args)} rc={proc.returncode}: "
                f"{proc.stderr.decode('utf-8', 'replace').strip()[:200]}"
            )
        return proc.stdout if binary else proc.stdout.decode("utf-8", "replace")

    def commit(self) -> str:
        return self.git("rev-parse", "--verify", f"{self.ref}^{{commit}}").strip()

    def files(self) -> list[str]:
        if self._files is None:
            out = self.git("ls-tree", "-r", "--name-only", "-z", self.ref, binary=True)
            self._files = [p for p in out.decode("utf-8", "replace").split("\0") if p]
            self._file_set = set(self._files)
        return self._files

    def exists(self, path: str) -> bool:
        if self._file_set is None:
            self.files()
        return path in (self._file_set or set())

    def read_bytes(self, path: str) -> bytes | None:
        if path in self._blob_cache:
            return self._blob_cache[path]
        proc = subprocess.run(
            ["git", "-C", self.repo, "show", f"{self.ref}:{path}"],
            capture_output=True,
        )
        data = proc.stdout if proc.returncode == 0 else None
        self._blob_cache[path] = data
        return data

    def read_text(self, path: str) -> str | None:
        data = self.read_bytes(path)
        if data is None:
            return None
        return data.decode("utf-8", "replace")

    def sha256(self, path: str) -> str | None:
        data = self.read_bytes(path)
        return sha256_bytes(data) if data is not None else None

    def diff_names(self, base: str, head: str) -> list[str]:
        out = self.git("diff", "--name-only", "-z", base, head, binary=True)
        return [p for p in out.decode("utf-8", "replace").split("\0") if p]

    def grep_paths(self, needle: str, max_hits: int = 25) -> list[str]:
        proc = subprocess.run(
            ["git", "-C", self.repo, "grep", "-l", "-F", "-e", needle, self.ref, "--"],
            capture_output=True,
        )
        if proc.returncode not in (0, 1):
            return []
        prefix = self.ref + ":"
        hits = []
        for line in proc.stdout.decode("utf-8", "replace").splitlines():
            if line.startswith(prefix):
                line = line[len(prefix):]
            hits.append(line)
            if len(hits) >= max_hits:
                break
        return hits

    def main_has_path(self, path: str, main_ref: str = "origin/main") -> bool:
        proc = subprocess.run(
            ["git", "-C", self.repo, "cat-file", "-e", f"{main_ref}:{path}"],
            capture_output=True,
        )
        return proc.returncode == 0


class MemoryTree:
    """In-memory tree used by unit tests and --selftest."""

    def __init__(self, files: dict[str, str | bytes] | None = None, commit: str = "0" * 40):
        self._files: dict[str, bytes] = {}
        for k, v in (files or {}).items():
            self._files[k] = v.encode("utf-8") if isinstance(v, str) else v
        self._commit = commit

    def add(self, path: str, content: str | bytes) -> None:
        self._files[path] = content.encode("utf-8") if isinstance(content, str) else content

    def commit(self) -> str:
        return self._commit

    def files(self) -> list[str]:
        return sorted(self._files)

    def exists(self, path: str) -> bool:
        return path in self._files

    def read_bytes(self, path: str) -> bytes | None:
        return self._files.get(path)

    def read_text(self, path: str) -> str | None:
        data = self._files.get(path)
        return data.decode("utf-8", "replace") if data is not None else None

    def sha256(self, path: str) -> str | None:
        data = self._files.get(path)
        return sha256_bytes(data) if data is not None else None

    def diff_names(self, base: str, head: str) -> list[str]:  # pragma: no cover
        return []

    def grep_paths(self, needle: str, max_hits: int = 25) -> list[str]:
        out = []
        for p in sorted(self._files):
            if needle.encode("utf-8") in self._files[p]:
                out.append(p)
                if len(out) >= max_hits:
                    break
        return out

    def main_has_path(self, path: str, main_ref: str = "origin/main") -> bool:
        return False


# ---------------------------------------------------------------------------
# Section 1: p86 scoring slice
# ---------------------------------------------------------------------------

P86_SEMANTIC_CHECKS = [
    {
        "id": "p86_no_synthetic_coin_hook",
        "path": "src/gameplay/main_game_session.cpp",
        "forbidden": [r"victory_coin_reward\s*=\s*\[", r"victory_coin_reward[^;\n]{0,80}return\s+100"],
        "required": ["evaluate_victory_coin_reward"],
        "description": "no host victory-coin override hook (`return 100`); uses recovered evaluate_victory_coin_reward",
    },
    {
        "id": "p86_scoring_h_recovered_facade",
        "path": "src/gameplay/scoring.h",
        "forbidden": [r"clean-room scoring"],
        "required": ["scoring_recovered", "recovered scoring"],
        "description": "scoring.h is the recovered g02 facade over p07/p16 scoring_recovered",
    },
    {
        "id": "p86_scoring_cpp_p07_addresses",
        "path": "src/gameplay/scoring.cpp",
        "forbidden": [r"clean-room"],
        "required": ["0x144e0a7b0", "kRuleXpCumulative", "scoring_recovered.json"],
        "description": "scoring.cpp carries p07 recovered address bindings (U01 GetCumulativeXPTable 0x144e0a7b0)",
    },
    {
        "id": "p86_scoring_ui_recovered_bindings",
        "path": "src/scoring_ui/scoring_ui.h",
        "forbidden": [],
        "required": ["resolve_key", "kChoiceDefaultUseMoneyCount"],
        "description": "scoring_ui.h has recovered U16 bindings (resolve_key, kChoiceDefaultUseMoneyCount)",
    },
]


def _check_semantic(tree, spec: dict) -> dict:
    text = tree.read_text(spec["path"])
    if text is None:
        return {"id": spec["id"], "pass": False, "reason": f"missing {spec['path']}"}
    problems = []
    for pat in spec["forbidden"]:
        if re.search(pat, text):
            problems.append(f"forbidden pattern present: {pat}")
    for token in spec["required"]:
        if token not in text:
            problems.append(f"required token missing: {token}")
    return {
        "id": spec["id"],
        "pass": not problems,
        "reason": "; ".join(problems) if problems else "ok",
        "description": spec["description"],
        "path": spec["path"],
    }


def check_p86_scoring(candidate, p86_tree, p86_base: str | None = None) -> dict:
    slice_paths = list(P86_SLICE_PATHS)
    derived_from = "pinned-list"
    if p86_base:
        try:
            derived = p86_tree.diff_names(p86_base, p86_tree.ref)
            if derived:
                slice_paths = sorted(set(derived) | set(P86_SLICE_PATHS))
                derived_from = f"diff {p86_base}..{p86_tree.ref}"
        except GitError:
            derived_from = f"pinned-list (base {p86_base} unavailable)"
    p86_head = p86_tree.commit()
    base_tree = None
    if p86_base and hasattr(p86_tree, "repo"):
        try:
            base_tree = GitTree(p86_tree.repo, p86_base)
        except GitError:
            base_tree = None

    matrix = []
    identical = 0
    for path in slice_paths:
        cand_sha = candidate.sha256(path)
        p86_sha = p86_tree.sha256(path)
        base_sha = base_tree.sha256(path) if base_tree is not None else None
        if cand_sha is None:
            state = "MISSING"
        elif cand_sha == p86_sha:
            state = "IDENTICAL_TO_P86"
            identical += 1
        elif base_sha is not None and cand_sha == base_sha:
            state = "PRE_P86_BASE"
        else:
            state = "DIFFERS"
        matrix.append(
            {
                "path": path,
                "state": state,
                "candidate_sha256": cand_sha,
                "p86_sha256": p86_sha,
                "p86_base_sha256": base_sha,
            }
        )

    semantic = [_check_semantic(candidate, spec) for spec in P86_SEMANTIC_CHECKS]
    conformance_path = "tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp"
    conformance_bytes = candidate.read_bytes(conformance_path)
    conformance_present = conformance_bytes is not None and len(conformance_bytes) > 1000
    report_text = candidate.read_text("reports/tasks/p86.md")
    report_present = report_text is not None and len(report_text) >= 900

    trace_path = "analysis/gameplay/r15_full_round_trace.txt"
    cand_trace_sha = candidate.sha256(trace_path)
    p86_trace_sha = p86_tree.sha256(trace_path)
    trace_matches_p86 = cand_trace_sha is not None and cand_trace_sha == p86_trace_sha
    trace_text = candidate.read_text(trace_path) or ""
    trace_lines = len(trace_text.splitlines()) if trace_text else 0

    all_semantic = all(c["pass"] for c in semantic)
    integrated = bool(all_semantic and conformance_present and report_present and trace_matches_p86)
    if integrated:
        state = "INTEGRATED"
    elif any(c["pass"] for c in semantic) or identical > 0:
        state = "PARTIAL"
    else:
        state = "NOT_INTEGRATED"

    return {
        "slice_commit": p86_head,
        "slice_paths_source": derived_from,
        "slice_path_count": len(slice_paths),
        "identical_count": identical,
        "matrix": matrix,
        "semantic_checks": semantic,
        "conformance_test_present": conformance_present,
        "conformance_test_bytes": len(conformance_bytes) if conformance_bytes else 0,
        "p86_report_present": report_present,
        "p86_report_bytes": len(report_text) if report_text else 0,
        "trace": {
            "path": trace_path,
            "candidate_sha256": cand_trace_sha,
            "p86_sha256": p86_trace_sha,
            "matches_p86": trace_matches_p86,
            "lines": trace_lines,
        },
        "state": state,
        "closed": integrated,
    }


# ---------------------------------------------------------------------------
# Section 2: p91/p92 entry + session wiring
# ---------------------------------------------------------------------------

RUNTIME_FILES = [
    "src/ps4_app/runtime_engine.h",
    "src/ps4_app/runtime_engine.cpp",
    "src/ps4_app/runtime_state_telemetry.h",
    "src/ps4_app/runtime_state_telemetry.cpp",
    "src/ps4_app/replay_runtime_input.hpp",
    "src/ps4_app/replay_runtime_input.cpp",
    "docs/ps4/runtime_entry_v2.md",
    "tests/ps4_app/test_entry_real_flow.cpp",
    "tests/ps4_app/test_runtime_engine.cpp",
    "tests/ps4_app/test_runtime_real_flow.cpp",
]
P29_FILES = [
    "src/ps4_app/device_markers.h",
    "src/ps4_app/device_markers.cpp",
    "tests/ps4_app/test_device_markers.cpp",
]
INPUT_ROUTER_FILES = [
    "src/ps4_app/runtime_entry_flow.h",
    "src/ps4_app/runtime_entry_flow.cpp",
]
P28_MODULE_PATHS = {
    "RuntimeStateTelemetry": "src/ps4_app/runtime_state_telemetry.cpp",
    "bcs_runtime": "src/runtime/bcs_runtime.cpp",
    "scene3d": "src/render/ps4/gnm_scene3d.cpp",
    "bcs_save": "src/save/src/bcs_save.cpp",
}
GNM_SCENE3D_FILES = [
    "src/render/ps4/gnm_scene3d.cpp",
    "src/render/ps4/gnm_scene3d.h",
    "src/render/ps4/gnm_scene3d_ps4.cpp",
    "src/render/ps4/gnm_scene3d_ps4.h",
    "src/render/ps4/shaders/dg_scene3d.vert.glsl",
    "src/render/ps4/shaders/dg_scene3d.frag.glsl",
]
FLOW_STATES = ["Boot", "Title", "Menu", "Bar", "Search", "Result", "Pause", "Settings", "SaveLoad"]


def analyze_ps4_entry(tree, tree_label: str = "candidate") -> dict:
    entry_text = tree.read_text("src/ps4_app/ps4_entry.cpp") or ""
    ports_header = tree.read_text("src/ps4_app/ps4_runtime_ports.h") or ""
    flow_cpp = tree.read_text("src/ps4_app/runtime_entry_flow.cpp") or ""
    flow_h = tree.read_text("src/ps4_app/runtime_entry_flow.h") or ""

    runtime_files = {p: tree.exists(p) for p in RUNTIME_FILES}
    p29_files = {p: tree.exists(p) for p in P29_FILES}
    router_files = {p: tree.exists(p) for p in INPUT_ROUTER_FILES}
    gnm_files = {p: tree.exists(p) for p in GNM_SCENE3D_FILES}
    p28_modules = {name: tree.exists(path) for name, path in P28_MODULE_PATHS.items()}

    runtime_engine_wired = ("RuntimeEngine" in entry_text) and (
        "runtime_engine.h" in entry_text or "runtime_engine.hpp" in entry_text
    )
    auto_driver_symbol = "RecoveredFlowDriver" in entry_text
    # Unconditional per-frame automatic stepping: `flow.advance();` / `flow.advance(   )`.
    unconditional_auto_advance = bool(
        re.search(r"\b(?:flow|driver)\.advance\(\s*\)\s*;", entry_text)
    )
    # Explicit input-edge driven stepping passes the frame input state.
    input_advance_call = bool(
        re.search(r"\b(?:flow|driver)\.advance\(\s*\*?input", entry_text)
    )
    entry_dispatches_input = "dispatchEntryFlowInput" in entry_text
    router_just_pressed = "just_pressed" in flow_cpp and "selectEntryFlowCommand" in flow_cpp
    router_has_dispatch = "dispatchEntryFlowInput" in flow_h and "dispatchEntryFlowInput" in flow_cpp
    entry_flow_states = {s: (s in flow_cpp) for s in FLOW_STATES} if flow_cpp else {}

    if not runtime_engine_wired:
        flow_mode = "UNWIRED"
    elif entry_dispatches_input and router_just_pressed and router_has_dispatch and not unconditional_auto_advance:
        flow_mode = "INPUT_DRIVEN"
    elif unconditional_auto_advance or auto_driver_symbol:
        flow_mode = "AUTO_FLOW"
    elif input_advance_call:
        flow_mode = "INPUT_DRIVEN"
    else:
        flow_mode = "OTHER"

    p29_entry_markers = {
        "device_markers_include": "device_markers.h" in entry_text,
        "console_commands_cli": "run_console_commands_check_cli" in entry_text or "console_commands_check" in entry_text,
        "simulate_fatal": "simulate_fatal" in entry_text and "kSimulatedFatalMessage" in entry_text,
    }
    frame_step_hook = {
        "ports_header_frame_step": "frame_step" in ports_header,
        "ports_header_stepFrame": "stepFrame" in ports_header,
        "entry_sets_frame_step": "frame_step" in entry_text or "frame_step" in ports_header,
    }
    p29_preserved = all(p29_files.values()) and all(p29_entry_markers.values()) and all(frame_step_hook.values())

    report_presence = {
        "p28": tree.exists("reports/tasks/p28.md"),
        "p91": tree.exists("reports/tasks/p91.md"),
        "p92": tree.exists("reports/tasks/p92.md"),
    }
    elf_anchor_hits = []
    try:
        elf_anchor_hits = tree.grep_paths(P92_ELF_SHA256, max_hits=15)
    except Exception:  # pragma: no cover - protected for MemoryTree
        elf_anchor_hits = []
    if not elf_anchor_hits:
        # short 8-hex prefix fallback (reports often abbreviate)
        try:
            elf_anchor_hits = tree.grep_paths("d6942f9a", max_hits=15)
        except Exception:  # pragma: no cover
            elf_anchor_hits = []

    warnings = []
    if flow_mode == "AUTO_FLOW":
        warnings.append(
            "ps4_entry uses automatic per-frame flow advancement with no input edge "
            "(p91 RecoveredFlowDriver); a59/a92 flag this as not player-controlled flow"
        )
    if p29_files["src/ps4_app/device_markers.cpp"] is False:
        warnings.append(
            "candidate tree lacks p29 device_markers.*; merging a p92 branch cut from main "
            "b4cdd43c would regress p29 console-command/fatal markers"
        )
    if not gnm_files["src/render/ps4/gnm_scene3d.cpp"]:
        warnings.append("GNM 3D scene module (gnm_scene3d*) absent from candidate tree")

    return {
        "tree_label": tree_label,
        "runtime_files": runtime_files,
        "runtime_files_present": all(runtime_files.values()),
        "p29_files": p29_files,
        "router_files": router_files,
        "gnm_scene3d_files": gnm_files,
        "p28_modules": p28_modules,
        "entry_markers": {
            "runtime_engine_wired": runtime_engine_wired,
            "auto_driver_symbol": auto_driver_symbol,
            "unconditional_auto_advance": unconditional_auto_advance,
            "input_advance_call": input_advance_call,
            "entry_dispatches_input": entry_dispatches_input,
            "router_just_pressed": router_just_pressed,
            "router_has_dispatch": router_has_dispatch,
            "flow_mode": flow_mode,
        },
        "entry_flow_states": entry_flow_states,
        "p29_entry_markers": p29_entry_markers,
        "frame_step_hook": frame_step_hook,
        "p29_preserved": p29_preserved,
        "reports": report_presence,
        "p92_elf_anchor_hits": elf_anchor_hits,
        "p92_elf_anchor_sha256": P92_ELF_SHA256,
        "p92_elf_bytes": P92_ELF_BYTES,
        "p28_wiring_ok": bool(
            runtime_engine_wired
            and all(runtime_files.values())
            and flow_mode != "UNWIRED"
            and p29_preserved
            and report_presence["p28"]
        ),
        "warnings": warnings,
    }


def check_entry_wiring(tree) -> dict:
    return analyze_ps4_entry(tree)


# ---------------------------------------------------------------------------
# Section 3: gate bundle truthfulness
# ---------------------------------------------------------------------------


def classify_verdict(verdict_doc: dict) -> dict:
    """Fail-closed truthfulness classification of a release-gate verdict doc."""
    v = verdict_doc.get("verdict", {}) if isinstance(verdict_doc, dict) else {}
    status = v.get("status")
    exit_code = v.get("exit_code")
    release_ready = v.get("release_ready")
    blockers = v.get("blockers", []) or []
    components = verdict_doc.get("components", []) or []
    comp_status = {}
    if isinstance(components, dict):
        components = [{"id": k, **val} if isinstance(val, dict) else {"id": k, "status": val}
                      for k, val in components.items()]
    for c in components:
        if isinstance(c, dict):
            comp_status[str(c.get("id") or c.get("name"))] = c.get("status")
    cg = verdict_doc.get("console_gates", {}) or {}
    reasons: list[str] = []

    if status == "RELEASE_READY":
        if exit_code != 0:
            reasons.append(f"RELEASE_READY claim with exit_code={exit_code} (must be 0)")
        if release_ready is not True:
            reasons.append("RELEASE_READY claim with release_ready != true")
        if blockers:
            reasons.append(f"RELEASE_READY claim with {len(blockers)} blockers")
        if comp_status and any(s != "PASS" for s in comp_status.values()):
            bad = [k for k, s in comp_status.items() if s != "PASS"]
            reasons.append(f"RELEASE_READY claim with non-PASS components: {bad}")
        if cg:
            if cg.get("gates_pass") != 12:
                reasons.append(f"RELEASE_READY claim with console gates_pass={cg.get('gates_pass')} (must be 12)")
            if cg.get("gates_pending") not in (0, None) or cg.get("gates_fail") not in (0, None):
                reasons.append(
                    f"RELEASE_READY claim with pending={cg.get('gates_pending')} fail={cg.get('gates_fail')}"
                )
            if not cg.get("run_dir_verified"):
                reasons.append("RELEASE_READY claim without verified device run directory")
            if cg.get("record_placeholder_fields") or cg.get("record_complete") is False:
                reasons.append("RELEASE_READY claim with incomplete/placeholder sign-off record")
        valid = not reasons
        classification = "RELEASE_READY_VALID" if valid else "FALSE_RELEASE_READY"
    else:
        if release_ready is True:
            reasons.append(f"release_ready=true with non-RELEASE_READY status={status}")
            classification = "FALSE_RELEASE_READY"
        elif exit_code == 0:
            reasons.append(f"exit_code=0 with status={status} (contradictory)")
            classification = "INCONSISTENT"
        else:
            classification = "TRUTHFUL_BLOCKED"
        valid = False

    console_pass = cg.get("gates_pass")
    console_pending = cg.get("gates_pending")
    console_fail = cg.get("gates_fail")
    return {
        "status": status,
        "exit_code": exit_code,
        "release_ready": release_ready,
        "blocker_count": len(blockers),
        "component_statuses": comp_status,
        "console_gates": {
            "gates_pass": console_pass,
            "gates_pending": console_pending,
            "gates_fail": console_fail,
            "run_dir_verified": cg.get("run_dir_verified"),
            "record_complete": cg.get("record_complete"),
            "placeholder_field_count": len(cg.get("record_placeholder_fields") or []),
        },
        "classification": classification,
        "truthful": classification in ("TRUTHFUL_BLOCKED", "RELEASE_READY_VALID"),
        "release_ready_valid": classification == "RELEASE_READY_VALID",
        "truth_errors": reasons,
    }


def scan_false_release_claims(tree) -> list[dict]:
    hits = []
    for path in DOC_CLAIM_PATHS:
        text = tree.read_text(path)
        if text is None:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            if FALSE_RELEASE_CLAIM_RE.search(line) and not NEGATION_RE.search(line):
                hits.append({"path": path, "line": lineno, "text": line.strip()[:200]})
    return hits


def check_gate_bundle(candidate, candidate_commit: str) -> dict:
    verdict_bytes = candidate.read_bytes("analysis/release_gate/final_verdict.json")
    verdict = json.loads(verdict_bytes.decode("utf-8")) if verdict_bytes else None
    comp_bytes = candidate.read_bytes("analysis/release_gate/final/components.json")
    manifest_bytes = candidate.read_bytes("analysis/release_gate/final/evidence_manifest.json")
    hashes = {
        "verdict_sha256": sha256_bytes(verdict_bytes) if verdict_bytes else None,
        "components_sha256": sha256_bytes(comp_bytes) if comp_bytes else None,
        "manifest_sha256": sha256_bytes(manifest_bytes) if manifest_bytes else None,
        "verdict_bytes": len(verdict_bytes) if verdict_bytes else 0,
    }
    stale_matches = []
    if hashes["verdict_sha256"] == P85_PINNED["verdict_sha256"]:
        stale_matches.append("final_verdict.json")
    if hashes["components_sha256"] == P85_PINNED["components_sha256"]:
        stale_matches.append("final/components.json")
    if hashes["manifest_sha256"] == P85_PINNED["manifest_sha256"]:
        stale_matches.append("final/evidence_manifest.json")
    verdict_tree_head = None
    if verdict:
        verdict_tree_head = (verdict.get("tree") or {}).get("head")
    stale_pinned = bool(stale_matches) or verdict_tree_head == P85_PINNED["tree_head"]
    fresh_tree_head = bool(verdict_tree_head and verdict_tree_head == candidate_commit)
    classification = classify_verdict(verdict) if verdict else {
        "classification": "MISSING_VERDICT", "truthful": False, "release_ready_valid": False,
        "truth_errors": ["analysis/release_gate/final_verdict.json missing"], "blocker_count": 0,
    }
    false_claims = scan_false_release_claims(candidate)
    p94_present = candidate.exists("reports/tasks/p94.md")

    reasons = []
    if verdict is None:
        reasons.append("missing committed final_verdict.json")
    if stale_pinned:
        reasons.append(f"committed bundle reuses pinned p85 evidence: {stale_matches or ['tree head df88f5dd']}")
    if not fresh_tree_head:
        reasons.append(f"verdict tree.head {verdict_tree_head} != candidate head {candidate_commit}")
    if not classification.get("truthful", False):
        reasons.append(f"verdict not truthful: {classification.get('classification')}")
    if false_claims:
        reasons.append(f"{len(false_claims)} positive release claim(s) in canonical docs while not release-ready")
    if not p94_present:
        reasons.append("reports/tasks/p94.md absent (p94 docs/claims reconciliation not merged)")

    return {
        "committed_verdict": classification,
        "committed_verdict_tree": (verdict or {}).get("tree"),
        "hashes": hashes,
        "p85_pinned": P85_PINNED,
        "stale_p85_bundle": stale_pinned,
        "stale_p85_matches": stale_matches,
        "fresh_tree_head": fresh_tree_head,
        "p94_report_present": p94_present,
        "false_release_claims": false_claims,
        "bundle_clean_for_signoff": bool(
            verdict is not None
            and classification.get("release_ready_valid", False)
            and not stale_pinned
            and fresh_tree_head
            and not false_claims
        ),
        "issues": reasons,
    }


def _run(cmd: list[str], cwd: str | None = None, timeout: int = 600) -> dict:
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return {
            "cmd": cmd,
            "rc": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except Exception as exc:  # pragma: no cover - runtime IO
        return {"cmd": cmd, "rc": None, "stdout": "", "stderr": f"{type(exc).__name__}: {exc}"}


def run_live_gates(worktree: str, tree_label: str) -> dict:
    wt = Path(worktree).resolve()
    py = sys.executable
    out: dict = {"worktree": str(wt), "tree_label": tree_label, "gates": {}}

    # 1. strict no-placeholder scan
    strict_tool = wt / "tools" / "ci" / "check_wave5_no_placeholders.py"
    if strict_tool.exists():
        r = _run([py, str(strict_tool), "--root", str(wt), "--strict", "--json"], cwd=str(wt))
        parsed = {}
        try:
            for line in r["stdout"].splitlines():
                pass
            doc = json.loads(r["stdout"])
            parsed = doc.get("summary", {})
        except Exception:
            parsed = {}
        out["gates"]["no_placeholder"] = {
            "rc": r["rc"],
            "summary": parsed,
            "stdout_tail": "\n".join(r["stdout"].splitlines()[-3:]),
            "stderr_tail": "\n".join(r["stderr"].splitlines()[-3:]),
            "closed": r["rc"] == 0 and parsed.get("blockers") == 0,
        }

    # 2. release_gate.py using the candidate tree's committed evidence bundle
    gate_tool = wt / "tools" / "ps4" / "release_gate" / "release_gate.py"
    ev_dir = wt / "analysis" / "release_gate" / "final"
    if gate_tool.exists():
        tmpdir = tempfile.mkdtemp(prefix="p95_a29_live_")
        json_out = Path(tmpdir) / "live_verdict.json"
        r = _run(
            [
                py, str(gate_tool), "--root", str(wt), "--evidence-dir", str(ev_dir),
                "--tree-label", tree_label, "--json-out", str(json_out), "--quiet",
            ],
            cwd=str(wt),
        )
        gate_doc = None
        if json_out.exists():
            try:
                gate_doc = json.loads(json_out.read_text(encoding="utf-8"))
            except Exception:
                gate_doc = None
        result = {
            "rc": r["rc"],
            "stdout_tail": "\n".join(r["stdout"].splitlines()[-5:]),
            "stderr_tail": "\n".join(r["stderr"].splitlines()[-5:]),
            "parsed": classify_verdict(gate_doc) if gate_doc else None,
            "tree": (gate_doc or {}).get("tree"),
            "blockers": ((gate_doc or {}).get("verdict") or {}).get("blockers", []),
        }
        out["gates"]["release_gate"] = result

    # 3. release truth gate (device selftest included)
    truth_tool = wt / "tools" / "ci" / "release_truth_gate.py"
    if truth_tool.exists():
        r = _run(
            [py, str(truth_tool), "--root", str(wt), "--with-device-selftest",
             "--tree-label", tree_label],
            cwd=str(wt),
        )
        m = re.search(
            r"PENDING:\s*(\d+)\s+gate\(s\) documented PENDING,\s*(\d+)\s+verified PASS",
            r["stdout"],
        )
        out["gates"]["release_truth_gate"] = {
            "rc": r["rc"],
            "gates_pending_doc": int(m.group(1)) if m else None,
            "gates_verified_pass": int(m.group(2)) if m else None,
            "headline": (r["stdout"].splitlines() or [""])[0][:200],
            "stdout_tail": "\n".join(r["stdout"].splitlines()[-4:]),
            "stderr_tail": "\n".join(r["stderr"].splitlines()[-4:]),
        }

    # 4. p30 reference bundle verifier
    p30_tool = wt / "tools" / "ps4" / "release_gate" / "verify_p30_release.py"
    ref_dir = wt / "analysis" / "bundle_v2"
    if p30_tool.exists() and ref_dir.exists():
        r = _run([py, str(p30_tool), "--reference-dir", str(ref_dir)], cwd=str(wt))
        last = [ln for ln in r["stdout"].splitlines() if ln.strip()]
        out["gates"]["p30_reference_bundle"] = {
            "rc": r["rc"],
            "last_line": last[-1][:200] if last else "",
            "stderr_tail": "\n".join(r["stderr"].splitlines()[-3:]),
        }
    return out


# ---------------------------------------------------------------------------
# Section 4: p85 15-blocker closure table
# ---------------------------------------------------------------------------


def build_blocker_closure(
    candidate,
    p86: dict,
    entry: dict,
    bundle: dict,
    live: dict | None,
) -> list[dict]:
    live_gates = (live or {}).get("gates", {}) if live else {}
    live_gate_parsed = (live_gates.get("release_gate") or {}).get("parsed") or {}
    live_comp = live_gate_parsed.get("component_statuses", {}) if live_gate_parsed else {}
    committed_comp = bundle.get("committed_verdict", {}).get("component_statuses", {}) or {}
    comp_status = live_comp or committed_comp
    gate_source = "live_release_gate" if live_comp else "committed_p85_verdict(stale)"

    live_console = live_gate_parsed.get("console_gates", {}) if live_gate_parsed else {}
    committed_console = bundle.get("committed_verdict", {}).get("console_gates", {}) or {}
    console = live_console or committed_console
    console_all_pass = console.get("gates_pass") == 12 and console.get("run_dir_verified") is True

    strict = live_gates.get("no_placeholder") or {}
    strict_summary = strict.get("summary") or {}

    # Fresh gate passes only if live gate ran and its tree.head matches candidate head.
    live_tree = ((live_gates.get("release_gate") or {}).get("tree") or {}).get("head")
    cand_commit = candidate.commit()
    live_fresh = bool(live_tree == cand_commit)

    def gate_closed(component: str) -> bool:
        return bool(live_fresh and comp_status.get(component) == "PASS")

    v21_hits = candidate.grep_paths("ps4-fake-pkg-v2.1", max_hits=50)
    v21_proof_hits = [
        h for h in v21_hits
        if h.startswith(("analysis/release_gate/final/", "reports/evidence/"))
        or h in ("reports/tasks/p93.md", "reports/tasks/p92.md")
    ]
    elf_anchor_hits = candidate.grep_paths(P92_ELF_SHA256, max_hits=10) or candidate.grep_paths(
        "d6942f9a", max_hits=10
    )
    pkg_v21_evidence = bool(v21_proof_hits or elf_anchor_hits)
    report_p28 = entry["reports"]["p28"]
    report_p94 = bundle.get("p94_report_present", False)
    p28_mods = entry["p28_modules"]
    p28_mod_count = sum(1 for v in p28_mods.values() if v)

    p14_files = candidate.exists("tools/parity/diff.py") and candidate.exists("tools/parity/capture.py")
    original_manifest = candidate.exists("analysis/parity/p20_original_goldens.json") or candidate.exists(
        "tools/parity/goldens/originals/p02/p02.full_flow.jsonl"
    )
    entry_input_driven = entry["entry_markers"]["flow_mode"] == "INPUT_DRIVEN"
    entry_wired = entry["entry_markers"]["runtime_engine_wired"]
    host_flow_tests = (
        entry["runtime_files"].get("tests/ps4_app/test_entry_real_flow.cpp", False)
        and entry["runtime_files"].get("tests/ps4_app/test_runtime_real_flow.cpp", False)
    )
    runtime_engine_doc = (
        entry["runtime_files"].get("src/ps4_app/runtime_engine.cpp", False)
        and entry["runtime_files"].get("docs/ps4/runtime_entry_v2.md", False)
        and host_flow_tests
    )

    rows: list[dict] = []

    def add(bid: str, status: str, evidence: str):
        base = next(b for b in P85_BLOCKERS if b["id"] == bid)
        rows.append(
            {
                "id": bid,
                "component": base["component"],
                "blocker": base["text"],
                "gate_component_status": comp_status.get(base["component"], "UNKNOWN"),
                "status": status,
                "evidence": evidence,
            }
        )

    # B01 release_artifacts: v2.1 repack with final ELF
    if gate_closed("release_artifacts"):
        add("B01", "CLOSED", "live fresh release_artifacts component PASS (v2.1 artifact verified by gate)")
    elif pkg_v21_evidence:
        add("B01", "PARTIAL", "candidate references v2.1 / p92 ELF d6942f9a, but fresh gate "
            f"release_artifacts={comp_status.get('release_artifacts', 'UNKNOWN')} ({gate_source}); "
            "published remote tag cannot be verified offline")
    else:
        add("B01", "REMAINING", "no v2.1 repack evidence in candidate tree; release_artifacts="
            f"{comp_status.get('release_artifacts', 'UNKNOWN')}")

    # B02 console gates
    if console_all_pass:
        add("B02", "CLOSED", "12/12 console sign-off gates verified PASS with verified device run dir")
    else:
        add("B02", "REMAINING", f"console gates pass={console.get('gates_pass')} "
            f"pending={console.get('gates_pending')} fail={console.get('gates_fail')} "
            f"run_dir_verified={console.get('run_dir_verified')}")

    # B03 parity originals
    if gate_closed("parity_original"):
        add("B03", "CLOSED", "fresh release gate parity_original PASS")
    elif original_manifest:
        add("B03", "PARTIAL", "original goldens manifest present in tree, but parity_original="
            f"{comp_status.get('parity_original', 'UNKNOWN')}: port-vs-original diffs 0/12 per p89 audits")
    else:
        add("B03", "REMAINING", "no original golden manifest/frame pairs in candidate tree")

    # B04 p14 parity tool merged
    if gate_closed("parity_original") and p14_files:
        add("B04", "CLOSED", "p14 parity tool merged and fresh gate parity_original PASS")
    elif p14_files:
        add("B04", "PARTIAL", "p14 parity tool files (tools/parity/{diff,capture}.py) present, but "
            f"parity_original={comp_status.get('parity_original', 'UNKNOWN')}")
    else:
        add("B04", "REMAINING", "tools/parity/{diff,capture}.py absent from candidate tree")

    # B05 no placeholder
    if strict and strict.get("closed"):
        add("B05", "CLOSED", f"live strict scan rc=0 findings=0 files={strict_summary.get('files_scanned')}")
    elif strict and strict.get("rc") is not None:
        add("B05", "REMAINING", f"live strict scan rc={strict.get('rc')} blockers="
            f"{strict_summary.get('blockers')} warnings={strict_summary.get('warnings')} "
            f"findings={strict_summary.get('findings')} files={strict_summary.get('files_scanned')} "
            f"(p85 evidence: 44 blockers + 41 warnings = 85)")
    else:
        add("B05", "REMAINING", "no live strict scan; committed evidence still records 44 blocker + "
            "41 warning findings (stale p85 bundle)")

    # B06 p28 report
    if report_p28:
        add("B06", "CLOSED", "reports/tasks/p28.md present in candidate tree")
    else:
        add("B06", "REMAINING", "reports/tasks/p28.md absent from candidate tree")

    # B07 entry wiring real flow
    if entry_wired and host_flow_tests and entry_input_driven:
        add("B07", "CLOSED", "ps4_entry wires RuntimeEngine with input-driven runtime_entry_flow "
            "(just_pressed dispatch) and host flow tests present")
    elif entry_wired and host_flow_tests:
        add("B07", "CLOSED", "ps4_entry wires RuntimeEngine + host flow tests present; caveat: flow mode="
            f"{entry['entry_markers']['flow_mode']} (auto-advance without input edge - p92 input router "
            "required for real player-controlled flow before signoff)")
    elif entry_wired:
        add("B07", "PARTIAL", "ps4_entry references RuntimeEngine but host flow tests incomplete")
    else:
        add("B07", "REMAINING", "ps4_entry does not wire RuntimeEngine")

    # B08 p28 runtime modules
    if p28_mod_count == len(p28_mods):
        add("B08", "CLOSED", "all p28 modules present: RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save")
    elif p28_mod_count > 0:
        missing = [k for k, v in p28_mods.items() if not v]
        add("B08", "PARTIAL", f"present={p28_mod_count}/4 p28 modules; missing={missing}")
    else:
        add("B08", "REMAINING", "no p28 runtime modules in candidate tree")

    # B09 runtime engine + doc + host test
    if runtime_engine_doc:
        add("B09", "CLOSED", "runtime_engine.{h,cpp}, docs/ps4/runtime_entry_v2.md and host real-flow tests present")
    else:
        missing = [
            k for k, v in {
                "runtime_engine.cpp": entry["runtime_files"].get("src/ps4_app/runtime_engine.cpp", False),
                "runtime_entry_v2.md": entry["runtime_files"].get("docs/ps4/runtime_entry_v2.md", False),
                "host_flow_tests": host_flow_tests,
            }.items() if not v
        ]
        add("B09", "REMAINING", f"missing: {missing}")

    # B10 p30 v2.1 repack
    if gate_closed("p30_release"):
        add("B10", "CLOSED", "fresh release gate p30_release component PASS")
    elif pkg_v21_evidence:
        add("B10", "PARTIAL", "candidate has v2.1/p92 ELF evidence references; p30_release="
            f"{comp_status.get('p30_release', 'UNKNOWN')} ({gate_source})")
    else:
        add("B10", "REMAINING", "no v2.1 repack evidence; p30_release="
            f"{comp_status.get('p30_release', 'UNKNOWN')}")

    # B11 p30 merge into main
    main_has_p30 = False
    try:
        if hasattr(candidate, "main_has_path") and isinstance(candidate, GitTree):
            main_has_p30 = candidate.main_has_path("reports/tasks/p30.md")
    except Exception:
        main_has_p30 = False
    if gate_closed("p30_release") and main_has_p30:
        add("B11", "CLOSED", "p30 release PASS and p30 merged into origin/main")
    elif main_has_p30:
        add("B11", "PARTIAL", "origin/main contains reports/tasks/p30.md; p30_release="
            f"{comp_status.get('p30_release', 'UNKNOWN')} ({gate_source})")
    elif candidate.exists("reports/tasks/p30.md"):
        add("B11", "PARTIAL", "p30 report/scripts present on candidate branch, but unmerged into origin/main "
            f"and p30_release={comp_status.get('p30_release', 'UNKNOWN')}")
    else:
        add("B11", "REMAINING", "p30 files absent from candidate/main")

    # B12 docs claims console gates
    if console_all_pass and gate_closed("docs_claims"):
        add("B12", "CLOSED", "12/12 console gates verified and docs_claims PASS")
    else:
        add("B12", "REMAINING", f"console gates pass={console.get('gates_pass')}/12, docs_claims="
            f"{comp_status.get('docs_claims', 'UNKNOWN')}")

    # B13 docs reconciliation branch-local vs main
    if gate_closed("docs_claims") and not bundle.get("false_release_claims"):
        add("B13", "CLOSED", "fresh docs_claims PASS with no false release claims")
    elif report_p94:
        add("B13", "PARTIAL", "reports/tasks/p94.md present on candidate tree, but docs_claims="
            f"{comp_status.get('docs_claims', 'UNKNOWN')} ({gate_source})")
    else:
        add("B13", "REMAINING", "reports/tasks/p94.md absent; canonical docs reconciliation not merged")

    # B14 docs 66-item dispositions
    if gate_closed("docs_claims"):
        add("B14", "CLOSED", "fresh docs_claims PASS (66-item reconciliation closed)")
    elif report_p94:
        add("B14", "PARTIAL", "p94 docs reconciliation present; docs_claims="
            f"{comp_status.get('docs_claims', 'UNKNOWN')} ({gate_source})")
    else:
        add("B14", "REMAINING", "p94 reconciliation absent; 66-item dispositions not reconciled on candidate")

    # B15 parity + no-placeholder criteria
    if gate_closed("parity_original") and (strict.get("closed") is True):
        add("B15", "CLOSED", "parity_original fresh PASS and live strict scan 0 findings")
    else:
        add("B15", "REMAINING", f"parity_original={comp_status.get('parity_original', 'UNKNOWN')}, "
            f"live strict rc={(strict or {}).get('rc')} findings={strict_summary.get('findings')}")
    return rows


# ---------------------------------------------------------------------------
# Integration matrix (optional extra refs)
# ---------------------------------------------------------------------------


def integration_matrix(repo: str, refs: list[str]) -> list[dict]:
    rows = []
    for ref in refs:
        try:
            t = GitTree(repo, ref)
            commit = t.commit()
            entry = analyze_ps4_entry(t, tree_label=ref)
            p86_sem = [_check_semantic(t, spec) for spec in P86_SEMANTIC_CHECKS]
            rows.append(
                {
                    "ref": ref,
                    "commit": commit,
                    "flow_mode": entry["entry_markers"]["flow_mode"],
                    "runtime_engine_wired": entry["entry_markers"]["runtime_engine_wired"],
                    "p29_preserved": entry["p29_preserved"],
                    "device_markers_present": entry["p29_files"]["src/ps4_app/device_markers.cpp"],
                    "frame_step_hook": entry["frame_step_hook"]["ports_header_frame_step"],
                    "gnm_scene3d_present": entry["gnm_scene3d_files"]["src/render/ps4/gnm_scene3d.cpp"],
                    "p86_semantic_all_pass": all(c["pass"] for c in p86_sem),
                    "p86_no_coin_hook": p86_sem[0]["pass"],
                    "p86_conformance_test": t.exists(
                        "tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp"
                    ),
                    "p92_report": entry["reports"]["p92"],
                    "p86_report": t.exists("reports/tasks/p86.md"),
                }
            )
        except Exception as exc:
            rows.append({"ref": ref, "error": f"{type(exc).__name__}: {exc}"})
    return rows


# ---------------------------------------------------------------------------
# Overall verdict + markdown rendering
# ---------------------------------------------------------------------------


def compute_overall(
    candidate_commit: str,
    p86: dict,
    entry: dict,
    bundle: dict,
    closure: list[dict],
    live: dict | None,
) -> dict:
    reasons = []
    passed = 0
    closed = sum(1 for r in closure if r["status"] == "CLOSED")
    total = len(closure)
    if live:
        gate = (live.get("gates") or {}).get("release_gate") or {}
        parsed = gate.get("parsed") or {}
        gate_tree = (gate.get("tree") or {}).get("head")
        if gate.get("rc") != 0:
            reasons.append(f"live release_gate exit={gate.get('rc')} (must be 0)")
        if not parsed.get("release_ready_valid"):
            reasons.append(f"live release_gate verdict={parsed.get('classification')}")
        if gate_tree != candidate_commit:
            reasons.append(f"live gate tree.head {gate_tree} != candidate head {candidate_commit}")
        strict = (live.get("gates") or {}).get("no_placeholder") or {}
        if strict and strict.get("rc") != 0:
            s = strict.get("summary") or {}
            reasons.append(
                f"live strict placeholder scan exit={strict.get('rc')} "
                f"blockers={s.get('blockers')} warnings={s.get('warnings')} findings={s.get('findings')}"
            )
        truth = (live.get("gates") or {}).get("release_truth_gate") or {}
        if truth and truth.get("rc") not in (0, 3):
            reasons.append(f"live release_truth_gate exit={truth.get('rc')}")
    else:
        reasons.append("no live release_gate rerun supplied (--run-live); committed bundle is not a valid signoff")
        if not bundle.get("committed_verdict", {}).get("release_ready_valid"):
            reasons.append("committed verdict is not a valid RELEASE_READY (stale p85 BLOCKED bundle)")
    if not p86["closed"]:
        reasons.append(f"p86 scoring slice not fully integrated (state={p86['state']})")
    if entry["entry_markers"]["flow_mode"] != "INPUT_DRIVEN":
        reasons.append(f"ps4 entry flow mode={entry['entry_markers']['flow_mode']} (must be INPUT_DRIVEN)")
    if not entry["p29_preserved"]:
        reasons.append("p29 device markers / frame_step hooks not preserved in candidate tree")
    if not entry["runtime_files_present"]:
        reasons.append("p28/p91 runtime engine files incomplete")
    if not bundle.get("fresh_tree_head"):
        reasons.append("committed bundle tree.head does not match candidate head")
    if bundle.get("stale_p85_bundle"):
        reasons.append("committed bundle reuses pinned p85 evidence")
    if bundle.get("false_release_claims"):
        reasons.append(f"{len(bundle['false_release_claims'])} false positive release claim(s) in docs")
    if closed < total:
        reasons.append(f"p85 blocker closure {closed}/{total} (remaining: "
                       f"{[r['id'] for r in closure if r['status'] != 'CLOSED']})")
    release_ready = not reasons
    if release_ready:
        passed = total
    return {
        "recommendation": "RELEASE_READY" if release_ready else "BLOCKED",
        "release_ready": release_ready,
        "reasons": reasons,
        "blockers_closed": closed,
        "blockers_total": total,
    }


def render_markdown(report: dict) -> str:
    p86 = report["p86_scoring"]
    entry = report["entry_wiring"]
    bundle = report["gate_bundle"]
    overall = report["overall"]
    lines = [
        "# p95 agent-29 slice-wiring + gate truthfulness audit",
        "",
        f"- Schema: `{report['schema']}`",
        f"- Generated: `{report['generated_utc']}`",
        f"- Candidate: `{report['candidate_ref']}` @ `{report['candidate_commit']}`",
        f"- **Truthful recommendation: `{overall['recommendation']}`** "
        f"(release_ready={overall['release_ready']}, blockers closed "
        f"{overall['blockers_closed']}/{overall['blockers_total']})",
        "",
        "## Blocking reasons",
        "",
    ]
    for r in overall["reasons"]:
        lines.append(f"- {r}")
    if not overall["reasons"]:
        lines.append("- none")
    lines += [
        "",
        "## p86 scoring slice",
        "",
        f"- State: **{p86['state']}** (slice commit `{p86['slice_commit']}`, "
        f"{p86['identical_count']}/{p86['slice_path_count']} slice blobs identical)",
        f"- conformance test present: {p86['conformance_test_present']} "
        f"({p86['conformance_test_bytes']} B); p86 report present: {p86['p86_report_present']} "
        f"({p86['p86_report_bytes']} B)",
        f"- r15 trace sha256: candidate `{p86['trace']['candidate_sha256']}` vs p86 "
        f"`{p86['trace']['p86_sha256']}` (match={p86['trace']['matches_p86']}, "
        f"lines={p86['trace']['lines']})",
        "",
        "| semantic check | pass | reason |",
        "| --- | --- | --- |",
    ]
    for c in p86["semantic_checks"]:
        lines.append(f"| {c['id']} | {c['pass']} | {c.get('reason', '')} |")
    lines += [
        "",
        "### Slice blob matrix",
        "",
        "| path | state | candidate sha256 | p86 sha256 |",
        "| --- | --- | --- | --- |",
    ]
    for m in p86["matrix"]:
        lines.append(
            f"| {m['path']} | {m['state']} | {(m['candidate_sha256'] or '')[:12]} | "
            f"{(m['p86_sha256'] or '')[:12]} |"
        )
    lines += [
        "",
        "## p91/p92 PS4 entry + session wiring",
        "",
        f"- Runtime files present: {entry['runtime_files_present']}",
        f"- Flow mode: **{entry['entry_markers']['flow_mode']}** "
        f"(runtime_engine_wired={entry['entry_markers']['runtime_engine_wired']}, "
        f"unconditional_auto_advance={entry['entry_markers']['unconditional_auto_advance']}, "
        f"entry_dispatches_input={entry['entry_markers']['entry_dispatches_input']}, "
        f"router_just_pressed={entry['entry_markers']['router_just_pressed']})",
        f"- p29 markers preserved: {entry['p29_preserved']} "
        f"(entry={entry['p29_entry_markers']}, frame_step={entry['frame_step_hook']})",
        f"- p28 modules: {entry['p28_modules']}",
        f"- GNM scene3d files: {entry['gnm_scene3d_files']}",
        f"- reports present: {entry['reports']}",
        f"- p92 ELF `d6942f9a...` anchor hits: {len(entry['p92_elf_anchor_hits'])} "
        f"({', '.join(entry['p92_elf_anchor_hits'][:6])})",
    ]
    for w in entry["warnings"]:
        lines.append(f"- WARNING: {w}")
    lines += [
        "",
        "## Committed gate bundle truthfulness",
        "",
        f"- classification: **{bundle['committed_verdict']['classification']}** "
        f"(status={bundle['committed_verdict'].get('status')}, "
        f"exit_code={bundle['committed_verdict'].get('exit_code')}, "
        f"blockers={bundle['committed_verdict'].get('blocker_count')})",
        f"- verdict tree.head: `{(bundle['committed_verdict_tree'] or {}).get('head')}` vs "
        f"candidate `{report['candidate_commit']}` (fresh={bundle['fresh_tree_head']})",
        f"- pinned p85 evidence reuse: {bundle['stale_p85_bundle']} {bundle['stale_p85_matches']}",
        f"- bundle hashes: verdict `{bundle['hashes']['verdict_sha256']}`; components "
        f"`{bundle['hashes']['components_sha256']}`; manifest `{bundle['hashes']['manifest_sha256']}`",
        f"- false positive release claims in docs: {len(bundle['false_release_claims'])}",
        f"- p94 report present: {bundle['p94_report_present']}",
    ]
    for issue in bundle["issues"]:
        lines.append(f"- issue: {issue}")
    if report.get("live_gates"):
        lg = report["live_gates"]["gates"]
        lines += ["", "## Live gate reruns (candidate worktree)", ""]
        if "release_gate" in lg:
            g = lg["release_gate"]
            p = g.get("parsed") or {}
            lines.append(
                f"- release_gate.py: rc={g['rc']} status={p.get('status')} "
                f"exit_code={p.get('exit_code')} blockers={p.get('blocker_count')} "
                f"classification={p.get('classification')} tree.head={(g.get('tree') or {}).get('head')}"
            )
            for b in (g.get("blockers") or [])[:20]:
                lines.append(f"  - {b}")
        if "no_placeholder" in lg:
            s = lg["no_placeholder"]
            lines.append(
                f"- check_wave5_no_placeholders.py --strict: rc={s['rc']} summary={s.get('summary')}"
            )
        if "release_truth_gate" in lg:
            t = lg["release_truth_gate"]
            lines.append(f"- release_truth_gate.py: rc={t['rc']} headline={t.get('headline')}")
        if "p30_reference_bundle" in lg:
            p30 = lg["p30_reference_bundle"]
            lines.append(f"- verify_p30_release.py --reference-dir analysis/bundle_v2: rc={p30['rc']} {p30.get('last_line')}")
        lines.append(f"- worktree: `{report['live_gates'].get('worktree')}`")
    lines += [
        "",
        "## p85 15-blocker closure table",
        "",
        "| id | component | gate status | closure | evidence |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in report["blocker_closure"]:
        ev = str(r["evidence"]).replace("|", "/")
        lines.append(
            f"| {r['id']} | {r['component']} | {r['gate_component_status']} | {r['status']} | {ev} |"
        )
    if report.get("integration_matrix"):
        lines += [
            "",
            "## Integration matrix (other published branches)",
            "",
            "| ref | commit | flow mode | p29 preserved | gnm_scene3d | p86 no-coin-hook | p86 conformance | p92 report |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for row in report["integration_matrix"]:
            if "error" in row:
                lines.append(f"| {row['ref']} | ERROR: {row['error']} | | | | | | |")
                continue
            lines.append(
                f"| {row['ref']} | `{row['commit'][:10]}` | {row['flow_mode']} | "
                f"{row['p29_preserved']} | {row['gnm_scene3d_present']} | "
                f"{row['p86_no_coin_hook']} | {row['p86_conformance_test']} | {row['p92_report']} |"
            )
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def run_audit(args) -> dict:
    repo = str(Path(args.repo).resolve())
    candidate = GitTree(repo, args.candidate)
    cand_commit = candidate.commit()
    p86_tree = GitTree(repo, args.p86_ref)
    p86_base = args.p86_base
    if p86_base:
        try:
            GitTree(repo, p86_base).commit()
        except GitError:
            p86_base = None
    if not p86_base:
        try:
            mb = candidate.git("merge-base", args.candidate, args.p86_ref).strip()
            p86_base = mb if mb and mb != p86_tree.commit() else P86_BASE_DEFAULT
            GitTree(repo, p86_base).commit()
        except GitError:
            p86_base = None

    p86 = check_p86_scoring(candidate, p86_tree, p86_base)
    entry = check_entry_wiring(candidate)
    bundle = check_gate_bundle(candidate, cand_commit)

    live = None
    if args.run_live:
        if not args.worktree:
            raise ValueError("--run-live requires --worktree <clean candidate checkout>")
        live = run_live_gates(args.worktree, args.tree_label or args.candidate)

    closure = build_blocker_closure(candidate, p86, entry, bundle, live)
    overall = compute_overall(cand_commit, p86, entry, bundle, closure, live)

    matrix = []
    if args.matrix_refs:
        refs = [r.strip() for r in args.matrix_refs.split(",") if r.strip()]
        matrix = integration_matrix(repo, refs)

    report = {
        "schema": SCHEMA,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "candidate_ref": args.candidate,
        "candidate_commit": cand_commit,
        "tree_label": args.tree_label or args.candidate,
        "p86_base_ref": p86_base,
        "p86_scoring": p86,
        "entry_wiring": entry,
        "gate_bundle": bundle,
        "live_gates": live,
        "blocker_closure": closure,
        "overall": overall,
        "integration_matrix": matrix,
    }
    return report


# ---------------------------------------------------------------------------
# Self-test (no repo required)
# ---------------------------------------------------------------------------


def _selftest() -> int:
    failures: list[str] = []

    def expect(name: str, cond: bool):
        if not cond:
            failures.append(name)

    def mk_p86_tree(p86_ok: bool = True) -> MemoryTree:
        t = MemoryTree()
        t.add("src/gameplay/main_game_session.cpp",
              "scoring::evaluate_victory_coin_reward(input, hooks);" if p86_ok
              else "deps.scoring_hooks.victory_coin_reward = [](const scoring::VictoryCoinInput&) -> std::optional<int> { return 100; };\nscoring::evaluate_victory_coin_reward(input, hooks);")
        t.add("src/gameplay/scoring.h",
              "recovered scoring logic; scoring_recovered facade" if p86_ok else "clean-room scoring; scoring_recovered")
        t.add("src/gameplay/scoring.cpp",
              "0x144e0a7b0 kRuleXpCumulative analysis/gameplay/scoring_recovered.json" if p86_ok
              else "clean-room scoring; kRuleXpCumulative")
        t.add("src/scoring_ui/scoring_ui.h",
              "resolve_key kChoiceDefaultUseMoneyCount" if p86_ok else "resolve_key")
        t.add("analysis/gameplay/r15_full_round_trace.txt", "trace-new\n" * 20 if p86_ok else "trace-old\n")
        if p86_ok:
            t.add("tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp", "x" * 2000)
            t.add("reports/tasks/p86.md", "report\n" * 200)
        return t

    p86 = mk_p86_tree(True)
    cand_ok = mk_p86_tree(True)
    # make slice files identical including trace
    cand_ok._files = {k: v for k, v in p86._files.items()}
    res = check_p86_scoring(cand_ok, p86, None)
    expect("p86 integrated on identical tree", res["state"] == "INTEGRATED" and res["closed"])
    cand_bad = mk_p86_tree(False)
    res_bad = check_p86_scoring(cand_bad, p86, None)
    expect("p86 not integrated when hook present", not res_bad["closed"] and res_bad["state"] != "INTEGRATED")
    sem = {c["id"]: c["pass"] for c in res_bad["semantic_checks"]}
    expect("p86 hook check fails on synthetic coin hook", sem["p86_no_synthetic_coin_hook"] is False)
    expect("p86 scoring.h fails on clean-room marker", sem["p86_scoring_h_recovered_facade"] is False)

    # entry wiring: auto-flow vs input-driven
    auto = MemoryTree()
    auto.add("src/ps4_app/ps4_entry.cpp",
             '#include "ps4_app/runtime_engine.h"\nclass RecoveredFlowDriver {};\nvoid f(){ RuntimeEngine e; RecoveredFlowDriver flow(e); flow.advance(); }')
    for p in RUNTIME_FILES[:5]:
        auto.add(p, "// file")
    e_auto = analyze_ps4_entry(auto)
    expect("auto flow detected", e_auto["entry_markers"]["flow_mode"] == "AUTO_FLOW")
    auto_no_p29 = e_auto["p29_preserved"]
    expect("auto tree missing p29 not preserved", auto_no_p29 is False)

    driven = MemoryTree()
    driven.add("src/ps4_app/ps4_entry.cpp",
               '#include "ps4_app/runtime_engine.h"\n#include "ps4_app/runtime_entry_flow.h"\n'
               'void f(){ RuntimeEngine e; dispatchEntryFlowInput(e, *input_state, &exit_requested, &err); }')
    driven.add("src/ps4_app/runtime_entry_flow.h", "bool dispatchEntryFlowInput(RuntimeEngine&, const FrameState&, bool*, std::string*);\n")
    driven.add("src/ps4_app/runtime_entry_flow.cpp",
               "bool justPressed(input, a){ return input.action(a).just_pressed; }\n"
               "selectEntryFlowCommand(); dispatchEntryFlowInput();\n" + "\n".join(FLOW_STATES))
    for p in RUNTIME_FILES[:5]:
        driven.add(p, "// file")
    e_driven = analyze_ps4_entry(driven)
    expect("input-driven flow detected", e_driven["entry_markers"]["flow_mode"] == "INPUT_DRIVEN")

    # verdict truthfulness
    v_true = {
        "verdict": {"status": "BLOCKED", "exit_code": 2, "release_ready": False, "blockers": ["x"]},
        "components": [{"id": "no_placeholder", "status": "FAIL"}],
        "console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0, "run_dir_verified": False},
    }
    c = classify_verdict(v_true)
    expect("truthful BLOCKED", c["truthful"] and c["classification"] == "TRUTHFUL_BLOCKED")
    v_fake = {
        "verdict": {"status": "RELEASE_READY", "exit_code": 0, "release_ready": True, "blockers": []},
        "components": [{"id": "a", "status": "PASS"}],
        "console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0, "run_dir_verified": False},
    }
    c2 = classify_verdict(v_fake)
    expect("fake RELEASE_READY rejected", not c2["truthful"] and c2["classification"] == "FALSE_RELEASE_READY")
    v_ready = {
        "verdict": {"status": "RELEASE_READY", "exit_code": 0, "release_ready": True, "blockers": []},
        "components": [{"id": "a", "status": "PASS"}],
        "console_gates": {
            "gates_pass": 12, "gates_pending": 0, "gates_fail": 0, "run_dir_verified": True,
            "record_complete": True, "record_placeholder_fields": [],
        },
    }
    c3 = classify_verdict(v_ready)
    expect("valid RELEASE_READY accepted", c3["truthful"] and c3["release_ready_valid"])
    v_false_flag = {
        "verdict": {"status": "BLOCKED", "exit_code": 2, "release_ready": True, "blockers": []},
        "components": [],
        "console_gates": {},
    }
    c4 = classify_verdict(v_false_flag)
    expect("release_ready=true with BLOCKED rejected", not c4["truthful"])

    # docs false claim scan
    doc = MemoryTree({"README.md": "Release ready: true\nnot release ready: false\nStatus: BLOCKED\n"})
    hits = scan_false_release_claims(doc)
    expect("false release claim detected", len(hits) == 1)
    doc_ok = MemoryTree({"README.md": "Status: BLOCKED; not RELEASE_READY.\n"})
    expect("negated claim not flagged", scan_false_release_claims(doc_ok) == [])

    if failures:
        print("SELFTEST FAIL: " + "; ".join(failures))
        return 1
    print("SELFTEST PASS: 13/13 checks")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".", help="git repository path")
    ap.add_argument("--candidate", default="origin/agent-2/p95", help="candidate ref to audit")
    ap.add_argument("--p86-ref", default="origin/agent-5/p86")
    ap.add_argument("--p86-base", default=P86_BASE_DEFAULT)
    ap.add_argument("--worktree", default=None, help="clean candidate worktree for --run-live")
    ap.add_argument("--run-live", action="store_true")
    ap.add_argument("--tree-label", default=None)
    ap.add_argument("--matrix-refs", default="", help="comma separated extra refs for the integration matrix")
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--out-md", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return _selftest()

    try:
        report = run_audit(args)
    except Exception as exc:
        print(f"AUDIT ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if args.out_json:
        Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_json).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.out_md:
        Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_md).write_text(render_markdown(report), encoding="utf-8")

    if not args.quiet:
        print(render_markdown(report))
    return 0 if report["overall"]["release_ready"] else 2


if __name__ == "__main__":
    sys.exit(main())
