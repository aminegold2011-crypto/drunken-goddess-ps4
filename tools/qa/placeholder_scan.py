#!/usr/bin/env python3
"""Static placeholder/stub/hypothesis scanner and no-placeholder CI gate.

Wave 5 of the Drunken Goddess Reflux PS4 port replaces the clean-room prototype
with recovered original game logic and real assets.  This tool scans the host /
PS4 runtime, UI and renderer source trees for the placeholder patterns the
wave-5 plan forbids (``docs/ps4/real_port_plan.md`` section 1.3):

* placeholder image blocks derived from hashed resource paths,
* the embedded 5x7 bitmap fallback font path,
* clean-room placeholder state sequences and placeholder UI/data markers,
* host-build stubs (decode hook, renderer backends, black-frame runtime shell,
  PS4 build scripts that pin GNM off),
* clean-room ``RuleHooks`` / ``ScoringHooks`` / unresolved mechanics,
* hypothesis-marked rules and ``Confidence::Low/Blocked`` data,
* "diagnostic + continue" defaults for missing/unknown runtime data,
* TODO/FIXME/XXX/HACK markers,
* unchecked/unproven/assumed claims.

Genuine placeholder hits are reported with ``path:line`` and grouped in a
deterministic JSON baseline (``analysis/placeholder_scan.json``).  Benign uses
of the same words (localization ``{0}`` format tokens, WAV header placeholder
sizes, movie filename ``{index}`` tokens, original disabled legacy skill
entries, comments about OpenOrbis stub libraries) are matched by explicit,
documented allowlist entries and recorded under ``suppressed`` instead of
``findings`` so the distinction is auditable.

The scanner is standard-library only (Python 3.8+) and deterministic: output
contains no timestamps and is sorted by path, line and rule id.

Usage
-----
    python tools/qa/placeholder_scan.py
    python tools/qa/placeholder_scan.py --json
    python tools/qa/placeholder_scan.py --json-out build/placeholder_scan.json
    python tools/qa/placeholder_scan.py --list-rules
    python tools/qa/placeholder_scan.py --write-baseline analysis/placeholder_scan.json
    python tools/qa/placeholder_scan.py --gate
    python tools/qa/placeholder_scan.py --gate --strict-stale
    python tools/qa/placeholder_scan.py --gate --baseline analysis/placeholder_scan.json

Gate semantics
--------------
``--gate`` compares a fresh scan against the committed baseline:

* every current genuine finding must be accounted for in the baseline; new
  findings fail the gate (exit 1) with ``NEW [rule] path:line`` output;
* the baseline's ``config_sha256`` (rule catalog + allowlist + scope digest)
  must match the current scanner; otherwise the baseline is stale and fails;
* stale baseline entries (findings that no longer exist) are reported as a
  warning by default and fail only with ``--strict-stale`` (the unified CI
  check uses ``--strict-stale`` so the baseline always matches the tree);
* ``--fail-on-any`` additionally fails whenever any genuine finding remains,
  even if it is baselined (for final sign-off once the baseline is empty).

Exit codes: 0 = pass / scan ok, 1 = gate failure (new findings, stale baseline
with ``--strict-stale``, ``--fail-on-any`` hits, config mismatch), 2 = usage or
baseline I/O / schema error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "dgps4.placeholder-scan.v1"
SCANNER_VERSION = "1.0.0"
DEFAULT_BASELINE = "analysis/placeholder_scan.json"

# Directories walked for source markers.  Only files with SCAN_EXTENSIONS (or
# CMakeLists.txt) are read; rule include patterns decide which path a rule
# applies to.  Tests, third_party code and build output are excluded.
SCAN_ROOTS: Tuple[str, ...] = ("src", "scripts/ps4")
SCAN_EXTENSIONS: Tuple[str, ...] = (
    ".c",
    ".cc",
    ".cpp",
    ".cxx",
    ".h",
    ".hh",
    ".hpp",
    ".hxx",
    ".inc",
    ".inl",
    ".cmake",
    ".sh",
    ".py",
    ".ps1",
)
SPECIAL_FILENAMES = ("CMakeLists.txt",)
EXCLUDED_DIR_SEGMENTS = {
    ".git",
    ".hg",
    ".svn",
    ".agent",
    ".venv",
    "venv",
    "build",
    "out",
    "dist",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "tests",
    "third_party",
}
MAX_TEXT_LEN = 240
MAX_MATCH_LEN = 120


# ---------------------------------------------------------------------------
# Rule catalog
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    category: str
    severity: str  # blocker | high | medium | low
    pattern: str
    include: Tuple[str, ...]
    exclude: Tuple[str, ...] = ()
    gaps: Tuple[str, ...] = ()
    description: str = ""
    catch_all: bool = False  # skipped when a more specific rule matches same line
    flags: int = re.IGNORECASE


@dataclass(frozen=True)
class Allowlist:
    id: str
    rule: str  # rule id or "*"
    path: str  # regex on repo-relative posix path
    pattern: str  # regex on the source line
    reason: str


def build_rules() -> Tuple[Rule, ...]:
    """Return the rule catalog (order is stable; IDs are gating identifiers)."""
    return (
        Rule(
            id="PH-HASHED-BLOCK",
            title="Hash-derived placeholder image block",
            category="hashed-placeholder-block",
            severity="high",
            # The FNV-1a hash colors placeholder blocks in ScreenRenderer; the
            # other alternatives catch the option/stat identifiers and prose.
            pattern=(
                r"placeholder_(?:color|min|max|alpha|quads)\b"
                r"|placeholder blocks?\b"
                r"|hash of the (?:resource|image)\b"
                r"|hash-derived placeholder\b"
                r"|\bfnv1a64\b"
            ),
            include=(
                r"^src/ui/runtime/ui_screen_renderer\.(?:cpp|h)$",
                r"^src/ui/demo/screen_demo\.cpp$",
            ),
            gaps=("LOC-04", "UI-01"),
            description=(
                "ScreenRenderer draws missing image resources as FNV-1a hashed "
                "placeholder color blocks (placeholder_quads/placeholder_* "
                "options). Wave 5 requires real textures/atlases."
            ),
        ),
        Rule(
            id="PH-5X7-FALLBACK-GLYPH",
            title="Embedded 5x7 bitmap fallback font path",
            category="fallback-glyph",
            severity="high",
            pattern=(
                r"5\s*[x\xd7]\s*7"
                r"|bitmap_fallback"
                r"|bitmap_font::"
                r"|\bvia_bitmap\b"
                r"|bitmap_fallback_count"
                r"|kGlyphWidth\s*=\s*5"
                r"|kGlyphHeight\s*=\s*7"
            ),
            include=(r"^src/ui/",),
            gaps=("LOC-04", "UI-01"),
            description=(
                "The UI text path still ships the embedded 5x7 bitmap fallback "
                "font and records via_bitmap/bitmap_fallback_count. Wave 5 "
                "requires real font faces/glyph atlases, no 5x7 fallback."
            ),
        ),
        Rule(
            id="PH-PLACEHOLDER-STATE",
            title="Clean-room d08 placeholder state sequence",
            category="placeholder-flow",
            severity="blocker",
            pattern=(
                r"placeholder_states"
                r"|core::placeholder\b"
                r"|placeholder::"
                r"|placeholder_(?:ctx|score|config|demo|boot|title|gameplay)\b"
                r"|placeholder (?:state|states|boot|title|gameplay|menu|lifecycle|score|config)\b"
                r"|Placeholder(?:Context|Config)\b"
                r"|install_placeholder_boot"
                r"|default_placeholder_script"
                r"|record_placeholder_demo"
                r"|replay_placeholder_demo"
                r"|run_placeholder_replay_data"
                r"|kPlaceholderDemoScenario"
            ),
            include=(r"^src/",),
            gaps=("BOOT-01", "INPUT-01", "UI-01"),
            description=(
                "Clean-room d08 Boot/Title/Gameplay placeholder state machine "
                "and the placeholder replay demo harness. Wave 5 replaces these "
                "with the recovered boot/title/game loop."
            ),
        ),
        Rule(
            id="PH-GENERIC-PLACEHOLDER",
            title="Placeholder marker in runtime/UI/renderer code",
            category="placeholder",
            severity="medium",
            pattern=r"placeholder",
            include=(r"^src/",),
            gaps=(),
            description=(
                "Catch-all for remaining 'placeholder' markers in src/ runtime "
                "paths (e.g. cleared '+28' deck bonus, runtime-supplied button "
                "label fallbacks, unresolved Base FText tokens). Suppressed by "
                "the benign allowlist where the term is not a port placeholder."
            ),
            catch_all=True,
        ),
        Rule(
            id="STUB-DECODE-HOOK",
            title="PS4 video decode hook host stub / unproven decoder",
            category="decode-stub",
            severity="blocker",
            pattern=(
                r"\bstub\w*"
                r"|Ps4DecodeHookStub"
                r"|ps4-decode-hook-(?:stub|unavailable)"
            ),
            include=(r"^src/video/",),
            gaps=("VID-01",),
            description=(
                "Host-build Ps4DecodeHookStub, unavailable diagnostic hook and "
                "comments recording that OpenOrbis AvPlayer/Videodec2 headers "
                "contain only empty void stubs (no real video decode)."
            ),
        ),
        Rule(
            id="STUB-VIDEO-FFMPEG-DEFAULT-OFF",
            title="FFmpeg software decode disabled by default",
            category="decode-stub",
            severity="high",
            pattern=(
                r"option\(DG_VIDEO_ENABLE_FFMPEG"
                r'|FFmpeg software video decode hook"\s+OFF'
                r"|DG_VIDEO_ENABLE_FFMPEG[^\n]*\bOFF\b"
            ),
            include=(r"^src/video/CMakeLists\.txt$", r"^scripts/ps4/"),
            gaps=("VID-01",),
            description=(
                "src/video/CMakeLists.txt defaults DG_VIDEO_ENABLE_FFMPEG=OFF, "
                "leaving the host build on the diagnostic decode stub."
            ),
        ),
        Rule(
            id="STUB-RENDER-BACKEND",
            title="PS4 renderer/platform backend stub or nullptr hook",
            category="renderer-stub",
            severity="high",
            pattern=(
                r"\b[A-Za-z_]*[Ss]tub[A-Za-z_]*\b"
                r"|TODO\(ps4-"
                r"|\bnot implemented\b"
                r"|backend placeholder"
            ),
            include=(r"^src/(?:render|platform)/",),
            exclude=(),
            gaps=("REND-01", "REND-02", "REND-03", "INPUT-03"),
            description=(
                "Host-build GNM/Vulkan stub renderers, nullptr GCM/Vulkan hooks, "
                "PS4 window/platform boundary stubs and 'not implemented' "
                "backend placeholders."
            ),
        ),
        Rule(
            id="STUB-TODO-MARKER",
            title="TODO/FIXME/XXX/HACK placeholder marker",
            category="todo-placeholder",
            severity="medium",
            pattern=r"\b(?:TODO|FIXME|XXX|HACK)\b(?:\s*\([^)]*\))?",
            include=(r"^src/",),
            gaps=(),
            description=(
                "Catch-all for TODO/FIXME/XXX/HACK markers left in runtime "
                "source (e.g. ps4 window/video-output TODOs not already "
                "classified by a more specific stub rule)."
            ),
            catch_all=True,
            flags=0,
        ),
        Rule(
            id="STUB-BLACK-FRAME-SHELL",
            title="RuntimeFacade/Ps4RuntimePorts black-frame service shell",
            category="runtime-shell-stub",
            severity="blocker",
            pattern=(
                r"beginFrame\(dg::render::Color::black\(\)"
                r"|\bruntime shell\b"
                r"|\bshell backend\b"
                r"|service shell"
                r"|\bblack frame\b"
            ),
            include=(r"^src/ps4_app/",),
            gaps=("BOOT-01",),
            description=(
                "PS4 ELF runs the RuntimeFacade/Ps4RuntimePorts service shell "
                "that only clears a black frame (and defaults to the Software/"
                "Null shell backend); the game flow is not wired on PS4."
            ),
        ),
        Rule(
            id="STUB-PS4-BUILD-GNM-OFF",
            title="PS4 build scripts pin DG_RENDER_PS4_GNM=OFF",
            category="renderer-stub",
            severity="high",
            pattern=(
                r"-DDG_RENDER_PS4_GNM=OFF"
                r'|RENDER_GNM="\$\{PS4_RENDER_PS4_GNM:-OFF\}"'
                r"|nullptr GCM hook"
                r"|stub for this runtime"
                r"|DG_RENDER_PS4_GNM value \(default OFF\)"
            ),
            include=(r"^scripts/ps4/",),
            gaps=("REND-02", "PKG-05"),
            description=(
                "PS4 CI packaging scripts keep the nullptr GCM hook stub by "
                "defaulting/pinning DG_RENDER_PS4_GNM=OFF instead of building "
                "the real OpenGNM backend."
            ),
        ),
        Rule(
            id="GAME-RULEHOOK",
            title="Clean-room RuleHooks/ScoringHooks and unresolved mechanics",
            category="clean-room-rulehook",
            severity="high",
            pattern=(
                r"\bRuleHooks\b"
                r"|\bScoringHooks\b"
                r"|\bUnresolvedMechanic\b"
                r"|\bunresolved_mechanics\b"
                r"|\bfind_unresolved\b"
                r"|\bHypothesisRef\b"
                r"|\bfind_hypothesis\b"
                r"|\bSessionPolicies\b"
            ),
            include=(r"^src/",),
            gaps=("GAME-01", "GAME-02", "SEARCH-01", "SCORE-01", "SEARCH-03"),
            description=(
                "Clean-room gameplay rules isolate untraced mechanics behind "
                "RuleHooks/ScoringHooks, UnresolvedMechanic lists and "
                "SessionPolicies. Wave 5 requires recovered original logic."
            ),
        ),
        Rule(
            id="GAME-HYPOTHESIS",
            title="Clean-room hypothesis / Low-Blocked confidence rule",
            category="hypothesis",
            severity="high",
            pattern=(
                r"\bhypothes(?:is|es|ized?|ised?)\b"
                r"|\[hypothesis[^\]]*\]"
                r"|Confidence::(?:Low|Blocked)\b"
                r"|TransitionConfidence::(?:Hypothesized|ConfirmedCallHypothesizedCondition)\b"
            ),
            include=(r"^src/(?:gameplay|event_runtime|scoring_ui)/",),
            gaps=("GAME-01", "GAME-02", "SCORE-01", "EVT-03"),
            description=(
                "Clean-room rules/transitions explicitly marked hypothesis or "
                "Confidence::Low/Blocked (U/H/Q entries in bar/search/scoring "
                "rule tables and session transitions)."
            ),
        ),
        Rule(
            id="GAME-CLEANROOM-MARKER",
            title="Clean-room reimplementation marker in gameplay logic",
            category="clean-room-reimplementation",
            severity="high",
            pattern=r"\bclean-room\b|\bclean room\b",
            include=(r"^src/gameplay/",),
            gaps=("GAME-01", "GAME-02", "GAME-03"),
            description=(
                "Gameplay sources still declare themselves a clean-room "
                "reimplementation (bar/search/scoring/boot rules)."
            ),
        ),
        Rule(
            id="GAME-DIAGNOSTIC-CONTINUE",
            title="Diagnostic + continue default for unknown/missing runtime data",
            category="diagnostic-continue",
            severity="high",
            pattern=(
                r'add_diagnostic\("'
                r"|return handle_generic\("
                r"|Flow ScriptVm::handle_generic\("
                r"|handle_generic\(const Export"
                r"|generic_unknown"
                r"|generic_command_events"
                r"|unrouted_events"
                r"|unclassified_events"
                r"|unhandled_kinds"
                r"|mark_unrouted\("
                r'|"command",\s*"unknown"'
                r"|\b4 generic unknown\b"
                r"|if \(category == RouteCategory::Unknown\)"
            ),
            include=(r"^src/(?:story|event_runtime)/",),
            gaps=("EVT-01", "EVT-02", "EVT-03"),
            description=(
                "EventScript VM records a diagnostic and continues for missing "
                "exports/conditions, missing RunScript/Jump targets, empty "
                "WaitChoice/Random, and dispatches 4 generic-unknown commands "
                "as generic 'command' events; EventRouter counts unknown/"
                "unrouted events instead of failing."
            ),
        ),
        Rule(
            id="CLAIM-UNVERIFIED",
            title="Unchecked/unproven/assumed claim marker",
            category="unchecked-claim",
            severity="medium",
            pattern=(
                r"\[ASSUMED\]"
                r"|\[unproven\]"
                r"|\[unverified\]"
                r"|\bunproven\b"
                r"|\bunverified\b"
                r"|(?<!\bnot )(?<!\bnever )\bassumed\b"
            ),
            include=(r"^src/",),
            gaps=(),
            description=(
                "Source comments/strings explicitly marked [ASSUMED], unproven, "
                "unverified or 'assumed' (e.g. [ASSUMED] telemetry budgets, "
                "unverified hardware double-init behaviour, assumed 0 bust "
                "constant). Negated forms such as 'never assumed zero' do not "
                "match."
            ),
        ),
    )


def build_allowlist() -> Tuple[Allowlist, ...]:
    """Explicit benign-string allowlist; every entry carries a justification."""
    return (
        Allowlist(
            id="AL-01",
            rule="PH-GENERIC-PLACEHOLDER",
            path=r"^src/(?:text/loc_(?:formatter|validation|runtime)|loc_ui/loc_ui_(?:report|runtime))\.(?:cpp|h)$",
            pattern=r"placeholder",
            reason=(
                "Localization format-string placeholder syntax ({0}/{name}) and "
                "its audit/reporting code; not a UI placeholder artifact."
            ),
        ),
        Allowlist(
            id="AL-02",
            rule="PH-GENERIC-PLACEHOLDER",
            path=r"^src/audio/include/dg/audio/wav_io\.hpp$",
            pattern=r"placeholder sizes and patched on finish",
            reason=(
                "WAV RIFF header sizes are written with placeholder values and "
                "patched on finish(); file-format detail, not a runtime stub."
            ),
        ),
        Allowlist(
            id="AL-03",
            rule="PH-GENERIC-PLACEHOLDER",
            path=r"^src/runtime/video_manifest\.cpp$",
            pattern=r"placeholder",
            reason=(
                "Movie filename template parsing uses an {index} format "
                "placeholder token; benign filename syntax."
            ),
        ),
        Allowlist(
            id="AL-04",
            rule="PH-GENERIC-PLACEHOLDER",
            path=r"^src/gameplay/data/model\.(?:cpp|h)$",
            pattern=r"DisabledPlaceholder|disabled legacy placeholders",
            reason=(
                "Models the original game's disabled legacy DA_SkillItem_0006.."
                "0008 skill entries (data-faithful naming; rule-0010 block is "
                "tracked separately as GAME-03), not a port placeholder."
            ),
        ),
        Allowlist(
            id="AL-05",
            rule="PH-GENERIC-PLACEHOLDER",
            path=r"^src/gameplay/data/loader\.cpp$",
            pattern=r"Legacy disabled placeholders intentionally reuse numeric IDs",
            reason=(
                "Comment describing original disabled legacy skill IDs 6-8 "
                "(data-faithful model), not a port placeholder."
            ),
        ),
        Allowlist(
            id="AL-06",
            rule="PH-PLACEHOLDER-STATE",
            path=r"^src/gameplay/boot_sequence\.h$",
            pattern=r"d08's placeholder boot",
            reason=(
                "Comment in the recovered g06 boot state machine comparing its "
                "timing to the old d08 placeholder boot; not a placeholder "
                "implementation."
            ),
        ),
        Allowlist(
            id="AL-07",
            rule="STUB-RENDER-BACKEND",
            path=r"^src/platform/paths_ps4\.cpp$",
            pattern=r"ENOSYS stub in OpenOrbis",
            reason=(
                "Notes that the PS4 kernel/libc getcwd() is an ENOSYS stub in "
                "OpenOrbis; external SDK detail, not a port stub."
            ),
        ),
        Allowlist(
            id="AL-08",
            rule="PH-GENERIC-PLACEHOLDER",
            path=r"^src/ui/screens/ui_bindings\.cpp$",
            pattern=r"layout literal|placeholder literals",
            reason=(
                "UI binding evidence metadata describing the original game's "
                "WB_Choise layout placeholder literals ('XXXXXXXX', 'aaaa...') "
                "that are overridden at runtime; not a port placeholder."
            ),
        ),
        Allowlist(
            id="AL-09",
            rule="PH-GENERIC-PLACEHOLDER",
            path=r"^src/render/ps4/scripts/compile_shaders\.py$",
            pattern=r"placeholder tool names",
            reason=(
                "Comment in --print-only dry-run path: placeholder compiler "
                "tool names are used when no local toolchain is installed; "
                "not a rendering placeholder."
            ),
        ),
        Allowlist(
            id="AL-10",
            rule="STUB-DECODE-HOOK",
            path=r"^src/video/CMakeLists\.txt$",
            pattern=r"OpenOrbis stub libraries",
            reason=(
                "Comment noting OpenOrbis ships stub import libraries for "
                "PS4 system modules; external SDK detail, not a port stub."
            ),
        ),
    )


# ---------------------------------------------------------------------------
# Scanning
# ---------------------------------------------------------------------------


def _compile_rule(rule: Rule) -> Tuple[Rule, re.Pattern, Tuple[re.Pattern, ...], Tuple[re.Pattern, ...]]:
    return (
        rule,
        re.compile(rule.pattern, rule.flags),
        tuple(re.compile(p) for p in rule.include),
        tuple(re.compile(p) for p in rule.exclude),
    )


def _compile_allowlist(entry: Allowlist) -> Tuple[Allowlist, re.Pattern, re.Pattern]:
    return entry, re.compile(entry.path), re.compile(entry.pattern, re.IGNORECASE)


def rules_digest(rules: Sequence[Rule], allowlist: Sequence[Allowlist]) -> str:
    payload = {
        "rules": [
            {
                "id": r.id,
                "title": r.title,
                "category": r.category,
                "severity": r.severity,
                "pattern": r.pattern,
                "include": list(r.include),
                "exclude": list(r.exclude),
                "gaps": list(r.gaps),
                "description": r.description,
                "catch_all": r.catch_all,
                "flags": r.flags,
            }
            for r in rules
        ],
        "allowlist": [
            {
                "id": a.id,
                "rule": a.rule,
                "path": a.path,
                "pattern": a.pattern,
                "reason": a.reason,
            }
            for a in allowlist
        ],
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def iter_scan_files(root: Path) -> List[str]:
    """Return repo-relative POSIX paths of scannable source files, sorted."""
    found: List[str] = []
    for rel_root in SCAN_ROOTS:
        base = root / rel_root
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(str(base)):
            dirnames[:] = sorted(
                d
                for d in dirnames
                if d not in EXCLUDED_DIR_SEGMENTS and not d.startswith(".")
            )
            for name in sorted(filenames):
                if name.startswith("test_") or name.endswith("_test.cpp") or name.endswith("_test.py"):
                    continue
                if name not in SPECIAL_FILENAMES and Path(name).suffix.lower() not in SCAN_EXTENSIONS:
                    continue
                full = Path(dirpath) / name
                found.append(full.relative_to(root).as_posix())
    return sorted(set(found))


def _normalize_line(raw: str) -> str:
    return " ".join(raw.split())


def _clip_text(text: str, limit: int = MAX_TEXT_LEN) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def _line_hash(normalized: str) -> str:
    return hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:16]


def scan_repository(root: Path) -> Dict[str, object]:
    """Scan *root* and return the deterministic JSON-serialisable report."""
    root = Path(root)
    rules = build_rules()
    allowlist = build_allowlist()
    compiled_rules = [_compile_rule(r) for r in rules]
    compiled_allow = [_compile_allowlist(a) for a in allowlist]

    findings: List[Dict[str, object]] = []
    suppressed: List[Dict[str, object]] = []
    files = iter_scan_files(root)

    for rel in files:
        path_obj = root / rel
        try:
            text = path_obj.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = text.splitlines()

        # Pre-filter rules by path include/exclude for this file.
        applicable = []
        for rule, pattern_rx, include_rxs, exclude_rxs in compiled_rules:
            if include_rxs and not any(rx.search(rel) for rx in include_rxs):
                continue
            if exclude_rxs and any(rx.search(rel) for rx in exclude_rxs):
                continue
            applicable.append((rule, pattern_rx))

        allow_for_rule: Dict[str, List[Tuple[Allowlist, re.Pattern]]] = {}
        for entry, path_rx, pat_rx in compiled_allow:
            if path_rx.search(rel):
                allow_for_rule.setdefault(entry.rule, []).append((entry, pat_rx))

        for lineno, raw in enumerate(lines, 1):
            if not raw.strip():
                continue
            specific_matched = False
            specific_entries: List[Tuple[Rule, str, Optional[Allowlist]]] = []
            catchall_entries: List[Tuple[Rule, str, Optional[Allowlist]]] = []

            for rule, pattern_rx in applicable:
                m = pattern_rx.search(raw)
                if m is None:
                    continue
                match_text = m.group(0)
                allow_hit: Optional[Allowlist] = None
                for entry, pat_rx in allow_for_rule.get(rule.id, []):
                    if entry.rule in (rule.id, "*") and pat_rx.search(raw):
                        allow_hit = entry
                        break
                bucket = catchall_entries if rule.catch_all else specific_entries
                bucket.append((rule, match_text, allow_hit))
                if not rule.catch_all:
                    specific_matched = True

            chosen = list(specific_entries)
            if not specific_matched:
                chosen.extend(catchall_entries)

            if not chosen:
                continue

            normalized = _normalize_line(raw)
            line_hash = _line_hash(normalized)
            text_out = _clip_text(normalized)

            for rule, match_text, allow_hit in chosen:
                if allow_hit is not None:
                    suppressed.append(
                        {
                            "rule": rule.id,
                            "path": rel,
                            "line": lineno,
                            "match": _clip_text(match_text, MAX_MATCH_LEN),
                            "text": text_out,
                            "line_hash": line_hash,
                            "allowlist": allow_hit.id,
                            "reason": allow_hit.reason,
                        }
                    )
                else:
                    findings.append(
                        {
                            "rule": rule.id,
                            "category": rule.category,
                            "severity": rule.severity,
                            "path": rel,
                            "line": lineno,
                            "match": _clip_text(match_text, MAX_MATCH_LEN),
                            "text": text_out,
                            "line_hash": line_hash,
                            "gaps": list(rule.gaps),
                        }
                    )

    findings.sort(key=lambda e: (str(e["path"]), int(e["line"]), str(e["rule"])))
    suppressed.sort(key=lambda e: (str(e["path"]), int(e["line"]), str(e["rule"])))

    by_rule: Dict[str, int] = {}
    by_category: Dict[str, int] = {}
    by_severity: Dict[str, int] = {}
    suppressed_by_rule: Dict[str, int] = {}
    suppressed_by_allowlist: Dict[str, int] = {}
    for f in findings:
        by_rule[str(f["rule"])] = by_rule.get(str(f["rule"]), 0) + 1
        by_category[str(f["category"])] = by_category.get(str(f["category"]), 0) + 1
        by_severity[str(f["severity"])] = by_severity.get(str(f["severity"]), 0) + 1
    for s in suppressed:
        suppressed_by_rule[str(s["rule"])] = suppressed_by_rule.get(str(s["rule"]), 0) + 1
        suppressed_by_allowlist[str(s["allowlist"])] = (
            suppressed_by_allowlist.get(str(s["allowlist"]), 0) + 1
        )

    return {
        "schema": SCHEMA,
        "tool": "tools/qa/placeholder_scan.py",
        "scanner_version": SCANNER_VERSION,
        "config_sha256": rules_digest(rules, allowlist),
        "scan_scope": {
            "roots": list(SCAN_ROOTS),
            "extensions": list(SCAN_EXTENSIONS),
            "special_filenames": list(SPECIAL_FILENAMES),
            "excluded_dir_segments": sorted(EXCLUDED_DIR_SEGMENTS),
            "excluded_file_prefixes": ["test_"],
            "note": (
                "Source-only scan of wave-5 runtime/UI/renderer paths; tests, "
                "third_party code, docs and build output are out of scope."
            ),
        },
        "summary": {
            "files_scanned": len(files),
            "rules": len(rules),
            "allowlist_entries": len(allowlist),
            "findings": len(findings),
            "suppressed_benign": len(suppressed),
            "by_rule": dict(sorted(by_rule.items())),
            "by_category": dict(sorted(by_category.items())),
            "by_severity": dict(sorted(by_severity.items())),
            "suppressed_by_rule": dict(sorted(suppressed_by_rule.items())),
            "suppressed_by_allowlist": dict(sorted(suppressed_by_allowlist.items())),
        },
        "findings": findings,
        "suppressed": suppressed,
    }


# ---------------------------------------------------------------------------
# Gate evaluation
# ---------------------------------------------------------------------------


def _finding_key(entry: Dict[str, object]) -> Tuple[str, str, str]:
    return (str(entry.get("rule", "")), str(entry.get("path", "")), str(entry.get("line_hash", "")))


def write_json_file(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    with open(str(path), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(data)


def evaluate_gate(
    current: Dict[str, object], baseline: Dict[str, object]
) -> Dict[str, object]:
    """Compare *current* scan to *baseline* and return gate diff information."""
    current_findings = list(current.get("findings", []))  # type: ignore[arg-type]
    baseline_findings = list(baseline.get("findings", []))  # type: ignore[arg-type]

    cur_by_key: Dict[Tuple[str, str, str], List[Dict[str, object]]] = {}
    base_by_key: Dict[Tuple[str, str, str], List[Dict[str, object]]] = {}
    for f in current_findings:
        cur_by_key.setdefault(_finding_key(f), []).append(f)
    for f in baseline_findings:
        base_by_key.setdefault(_finding_key(f), []).append(f)

    new_findings: List[Dict[str, object]] = []
    for key, items in cur_by_key.items():
        base_count = len(base_by_key.get(key, []))
        if len(items) > base_count:
            excess = len(items) - base_count
            new_findings.extend(items[-excess:])

    stale_findings: List[Dict[str, object]] = []
    for key, items in base_by_key.items():
        cur_count = len(cur_by_key.get(key, []))
        if len(items) > cur_count:
            deficit = len(items) - cur_count
            stale_findings.extend(items[-deficit:])

    new_findings.sort(key=lambda e: (str(e.get("path", "")), int(e.get("line", 0)), str(e.get("rule", ""))))
    stale_findings.sort(key=lambda e: (str(e.get("path", "")), int(e.get("line", 0)), str(e.get("rule", ""))))

    current_config = str(current.get("config_sha256", ""))
    baseline_config = str(baseline.get("config_sha256", ""))
    return {
        "baseline_findings": len(baseline_findings),
        "current_findings": len(current_findings),
        "new": new_findings,
        "stale": stale_findings,
        "new_count": len(new_findings),
        "stale_count": len(stale_findings),
        "config_match": current_config == baseline_config,
        "current_config_sha256": current_config,
        "baseline_config_sha256": baseline_config,
        "baseline_schema": baseline.get("schema"),
        "baseline_scanner_version": baseline.get("scanner_version"),
    }


def _format_finding_line(f: Dict[str, object]) -> str:
    gaps = ",".join(str(g) for g in f.get("gaps", []) or [])  # type: ignore[union-attr]
    gap_suffix = f" [{gaps}]" if gaps else ""
    match = str(f.get("match", ""))
    text = str(f.get("text", ""))
    return (
        f"  {f.get('path')}:{f.get('line')} {f.get('rule')}"
        f"{gap_suffix} match={match!r} | {text}"
    )


def format_scan_text(report: Dict[str, object], show_suppressed: bool = False) -> str:
    summary = report["summary"]  # type: ignore[index]
    rules = build_rules()
    rules_by_id = {r.id: r for r in rules}
    lines: List[str] = []
    lines.append(
        "placeholder scan: {files} files, {rules} rules, {findings} genuine findings, "
        "{suppressed} suppressed benign".format(
            files=summary["files_scanned"],  # type: ignore[index]
            rules=summary["rules"],  # type: ignore[index]
            findings=summary["findings"],  # type: ignore[index]
            suppressed=summary["suppressed_benign"],  # type: ignore[index]
        )
    )
    lines.append("config_sha256: {}".format(report["config_sha256"]))
    severity = summary["by_severity"]  # type: ignore[index]
    lines.append(
        "by severity: "
        + ", ".join(f"{k}={v}" for k, v in sorted(severity.items()))
    )
    lines.append("findings by rule:")
    by_rule: Dict[str, int] = summary["by_rule"]  # type: ignore[assignment]
    for rule in rules:
        count = by_rule.get(rule.id, 0)
        lines.append(
            f"  {rule.id:34s} {count:4d}  {rule.severity:8s} gaps={','.join(rule.gaps) or '-'}  {rule.title}"
        )

    findings: List[Dict[str, object]] = report["findings"]  # type: ignore[assignment]
    grouped: Dict[str, List[Dict[str, object]]] = {}
    for f in findings:
        grouped.setdefault(str(f["rule"]), []).append(f)
    for rule in rules:
        items = grouped.get(rule.id, [])
        if not items:
            continue
        lines.append("")
        lines.append(f"== {rule.id} ({len(items)}): {rule.title}")
        lines.append(f"   {rule.description}")
        for f in items:
            lines.append(_format_finding_line(f))

    suppressed: List[Dict[str, object]] = report["suppressed"]  # type: ignore[assignment]
    if suppressed:
        lines.append("")
        lines.append(f"== Suppressed benign matches ({len(suppressed)})")
        allow_by_id = {a.id: a for a in build_allowlist()}
        grouped_sup: Dict[str, List[Dict[str, object]]] = {}
        for s in suppressed:
            grouped_sup.setdefault(str(s["allowlist"]), []).append(s)
        for aid in sorted(grouped_sup):
            items = grouped_sup[aid]
            entry = allow_by_id.get(aid)
            reason = entry.reason if entry else items[0].get("reason", "")
            lines.append(f"  {aid} ({len(items)}): {reason}")
            if show_suppressed:
                for s in items:
                    lines.append(
                        f"    {s['path']}:{s['line']} rule={s['rule']} | {s['text']}"
                    )
        if not show_suppressed:
            lines.append("  (pass --show-suppressed to list every benign match)")

    lines.append("")
    lines.append(
        "placeholder scan: {} genuine findings, {} suppressed benign".format(
            summary["findings"], summary["suppressed_benign"]  # type: ignore[index]
        )
    )
    return "\n".join(lines)


def format_gate_text(
    result: Dict[str, object],
    report: Dict[str, object],
    baseline_path: str,
    baseline_sha256: str,
    strict_stale: bool,
    fail_on_any: bool,
    passed: bool,
) -> str:
    lines: List[str] = []
    lines.append(f"placeholder gate: {'PASS' if passed else 'FAIL'}")
    lines.append(
        f"  baseline: {baseline_path} (sha256 {baseline_sha256[:16]}..., "
        f"{result['baseline_findings']} findings)"
    )
    files_scanned = report["summary"]["files_scanned"]  # type: ignore[index]
    lines.append(
        f"  current:  {result['current_findings']} findings across {files_scanned} files"
    )
    lines.append(f"  new:      {result['new_count']}")
    lines.append(f"  stale:    {result['stale_count']}")
    lines.append(
        "  config:   {} (baseline {}..., current {}...)".format(
            "matched" if result["config_match"] else "MISMATCH",
            str(result["baseline_config_sha256"])[:16],
            str(result["current_config_sha256"])[:16],
        )
    )
    suppressed = report["summary"]["suppressed_benign"]  # type: ignore[index]
    lines.append(f"  suppressed benign: {suppressed}")

    if not result["config_match"]:
        lines.append(
            "  ERROR: baseline config_sha256 does not match the current rule "
            "catalog/allowlist; regenerate the baseline with "
            "--write-baseline analysis/placeholder_scan.json"
        )
    new_findings: List[Dict[str, object]] = result["new"]  # type: ignore[assignment]
    if new_findings:
        lines.append("  NEW findings not present in baseline:")
        for f in new_findings:
            line = _format_finding_line(f).lstrip()
            lines.append(f"  NEW [{f['rule']}] {line.split(' ', 1)[1] if ' ' in line else line}")
    stale: List[Dict[str, object]] = result["stale"]  # type: ignore[assignment]
    if stale:
        lines.append("  stale baseline entries no longer present:")
        for f in stale:
            line = _format_finding_line(f).lstrip()
            lines.append(f"  STALE [{f['rule']}] {line.split(' ', 1)[1] if ' ' in line else line}")
        if strict_stale:
            lines.append("  ERROR: --strict-stale is set; refresh the baseline")
        else:
            lines.append("  note: run --write-baseline to ratchet the baseline down")
    if fail_on_any and int(result["current_findings"]) > 0:
        lines.append(
            "  ERROR: --fail-on-any is set and genuine findings remain"
        )
    lines.append(f"placeholder gate: {'PASS' if passed else 'FAIL'}")
    return "\n".join(lines)


def format_rules_text() -> str:
    lines: List[str] = []
    for rule in build_rules():
        lines.append(f"{rule.id} [{rule.category}/{rule.severity}] gaps={','.join(rule.gaps) or '-'}")
        lines.append(f"  title: {rule.title}")
        lines.append(f"  pattern: {rule.pattern}")
        lines.append(f"  include: {', '.join(rule.include) or '*'}")
        if rule.exclude:
            lines.append(f"  exclude: {', '.join(rule.exclude)}")
        lines.append(f"  catch_all: {rule.catch_all}")
        lines.append(f"  description: {rule.description}")
        lines.append("")
    lines.append("Allowlist (benign strings excluded from findings):")
    for entry in build_allowlist():
        lines.append(f"{entry.id} rule={entry.rule} path={entry.path}")
        lines.append(f"  line pattern: {entry.pattern}")
        lines.append(f"  reason: {entry.reason}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main(argv: Optional[Sequence[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass

    default_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--root",
        default=None,
        help="repository root (default: two levels above this script)",
    )
    parser.add_argument("--json", action="store_true", help="print scan JSON to stdout")
    parser.add_argument("--json-out", default=None, help="write scan JSON (or gate JSON) to this path")
    parser.add_argument(
        "--write-baseline",
        default=None,
        metavar="PATH",
        help="write the deterministic scan report to PATH as the new baseline",
    )
    parser.add_argument(
        "--gate",
        action="store_true",
        help="compare the current scan with the baseline and gate on new findings",
    )
    parser.add_argument(
        "--baseline",
        default=None,
        help=f"baseline JSON path for --gate (default: <root>/{DEFAULT_BASELINE})",
    )
    parser.add_argument(
        "--strict-stale",
        action="store_true",
        help="with --gate: fail when baseline entries no longer exist in the tree",
    )
    parser.add_argument(
        "--fail-on-any",
        action="store_true",
        help="with --gate: fail when any genuine finding remains (even if baselined)",
    )
    parser.add_argument(
        "--show-suppressed",
        action="store_true",
        help="list every allowlisted benign match in text output",
    )
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="text output: omit individual finding lines",
    )
    parser.add_argument("--list-rules", action="store_true", help="print the rule catalog and allowlist")
    args = parser.parse_args(argv)

    if args.list_rules:
        print(format_rules_text())
        return 0

    root = Path(args.root).resolve() if args.root else default_root
    if not root.is_dir():
        print(f"placeholder scan: error: root directory not found: {root}", file=sys.stderr)
        return 2

    report = scan_repository(root)

    if args.write_baseline:
        out_path = Path(args.write_baseline)
        if not out_path.is_absolute():
            out_path = root / out_path
        write_json_file(out_path, report)
        print(
            "placeholder baseline written: {} ({} findings, {} suppressed benign, "
            "config_sha256 {})".format(
                out_path,
                report["summary"]["findings"],  # type: ignore[index]
                report["summary"]["suppressed_benign"],  # type: ignore[index]
                report["config_sha256"],
            )
        )
        return 0

    gate_payload: Optional[Dict[str, object]] = None
    exit_code = 0

    if args.gate:
        baseline_arg = args.baseline or DEFAULT_BASELINE
        baseline_path = Path(baseline_arg)
        if not baseline_path.is_absolute():
            baseline_path = root / baseline_path
        if not baseline_path.is_file():
            print(
                f"placeholder gate: FAIL\n  ERROR: baseline not found: {baseline_path} "
                "(create it with --write-baseline analysis/placeholder_scan.json)",
                file=sys.stderr,
            )
            return 2
        raw = baseline_path.read_bytes()
        baseline_sha = _sha256_bytes(raw)
        try:
            baseline = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(
                f"placeholder gate: FAIL\n  ERROR: baseline is not valid JSON: {baseline_path}: {exc}",
                file=sys.stderr,
            )
            return 2
        if not isinstance(baseline, dict) or baseline.get("schema") != SCHEMA:
            print(
                "placeholder gate: FAIL\n  ERROR: unsupported baseline schema in "
                f"{baseline_path}: {baseline.get('schema') if isinstance(baseline, dict) else type(baseline).__name__}"
                f" (expected {SCHEMA})",
                file=sys.stderr,
            )
            return 2
        if not isinstance(baseline.get("findings"), list):
            print(
                f"placeholder gate: FAIL\n  ERROR: baseline has no findings array: {baseline_path}",
                file=sys.stderr,
            )
            return 2

        result = evaluate_gate(report, baseline)
        failed = (
            bool(result["new_count"])
            or not bool(result["config_match"])
            or (args.strict_stale and bool(result["stale_count"]))
            or (args.fail_on_any and bool(result["current_findings"]))
        )
        exit_code = 1 if failed else 0
        text = format_gate_text(
            result,
            report,
            baseline_arg,
            baseline_sha,
            args.strict_stale,
            args.fail_on_any,
            not failed,
        )
        gate_payload = {
            "passed": not failed,
            "exit_code": exit_code,
            "strict_stale": args.strict_stale,
            "fail_on_any": args.fail_on_any,
            "baseline_path": baseline_arg,
            "baseline_sha256": baseline_sha,
            **result,
        }
        if not args.json:
            print(text)
    else:
        if args.json:
            # JSON goes to stdout only.
            pass
        else:
            if args.summary_only:
                report_for_text = dict(report)
                report_for_text["findings"] = []
                print(format_scan_text(report_for_text, args.show_suppressed))
            else:
                print(format_scan_text(report, args.show_suppressed))

    payload_to_write: object = report
    if gate_payload is not None:
        combined = dict(report)
        combined["gate"] = gate_payload
        payload_to_write = combined

    if args.json_out:
        out_path = Path(args.json_out)
        if not out_path.is_absolute():
            out_path = root / out_path
        write_json_file(out_path, payload_to_write)

    if args.json:
        print(json.dumps(payload_to_write, indent=2, ensure_ascii=False))

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
