#!/usr/bin/env python3
"""Wave-5 host/RE CI gate runner (standard library only; PyYAML optional).

One deterministic entry point for the wave-5 CI gates wired into
``.github/workflows/validate-repo.yml`` (job ``wave5-gates``) and
``.github/workflows/build-host.yml`` (step ``--profile host``).  It complements
``tools/ci/validate_repo.py`` and ``tools/ci/audit_repo.py`` instead of
duplicating them:

``evidence``
    Wave-5 evidence contract.  When the p76 validator exists
    (``tools/rev/validate_evidence.py``) it is executed (``check``) and its
    exit status / JSON summary is enforced.  Until then a built-in fallback
    validates ``dgps4.evidence-ledger.v1`` ledgers, wave-5 task report
    evidence sections and ``[ev:...]`` citation markers.

``placeholder-scan``
    Runs the p77 no-placeholder scanner when it is present in the tree
    (presence-guarded, see ``PLACEHOLDER_SCANNER_CANDIDATES``).  Reports
    ``SKIP`` with an explicit reason while the scanner has not landed yet.

``deterministic-probes``
    Runs registered, offline, deterministic wave-5 probe scripts when present
    (p14 parity gate, p39 bar-rule vectors, p70 EventScript trace harness, ...).
    ``SKIP`` when none of the registered tools exist yet.

``host-modules``
    Verifies that every ``src/*/CMakeLists.txt`` and ``tests/*/CMakeLists.txt``
    module is reachable from the root ``CMakeLists.txt`` through
    ``add_subdirectory`` (host tests for new wave-5 modules must be wired into
    the root build) and that ``tools/ci/host_test_inventory.py`` loads with its
    required module/CTest inventory intact.

``artifact-budget``
    Compact-artifact check: bounds the committed ``analysis/`` tree (file
    count, total bytes, max file) and enforces a tighter 2 MiB per-file limit
    plus text/UTF-8/LF-only rules on wave-5 artifact directories
    (``analysis/evidence|rev|qa|parity|ci``).

``workflow-policy``
    Validates ``.github/workflows/*.yml`` (YAML parse + bounded job timeouts)
    and enforces read-only permissions, pinned actions, no ``secrets.*`` /
    credential references and the presence of the wave-5 gate wiring in
    ``validate-repo.yml`` and ``build-host.yml``.

Usage::

    python tools/ci/wave5_gates.py list [--json]
    python tools/ci/wave5_gates.py run [--profile full|host|rev]
                                       [--gate NAME ...]
                                       [--json-out FILE] [--summary-out FILE]
                                       [--verbose]
    python tools/ci/wave5_gates.py selftest

Exit codes: 0 = no gate failed (SKIP allowed), 1 = at least one FAIL,
2 = usage/root error.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "dgps4.wave5-ci.v1"
TOOL_VERSION = "1.0.0"

WAVE5_TASK_MIN = 37
WAVE5_TASK_MAX = 84

WAVE5_ARTIFACT_DIRS: Tuple[str, ...] = (
    "analysis/evidence",
    "analysis/rev",
    "analysis/qa",
    "analysis/parity",
    "analysis/ci",
)
WAVE5_ARTIFACT_MAX_BYTES = 2 * 1024 * 1024  # 2 MiB per committed wave-5 artifact
WAVE5_ARTIFACT_SUFFIXES = frozenset({".json", ".jsonl", ".md", ".txt"})

ANALYSIS_MAX_FILES = 400
ANALYSIS_MAX_TOTAL_BYTES = 120 * 1024 * 1024  # 120 MiB
ANALYSIS_MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MiB (audit_repo.py hard cap)

EVIDENCE_SCHEMA_ID = "dgps4.evidence-ledger.v1"
EVIDENCE_CONFIDENCE = frozenset({"confirmed", "probable", "hypothesis", "unresolved"})
EVIDENCE_SOURCE_TYPES = frozenset(
    {"address", "pseudocode", "xref", "data_asset", "field", "runtime_trace"}
)
EVIDENCE_VALIDATOR_REL = "tools/rev/validate_evidence.py"
EVIDENCE_DIRECTIVE_RE = re.compile(r"<!--\s*evidence-ledger:\s*([^\s>]+)\s*-->")
CITATION_RE = re.compile(r"\[ev:([^\]\s]+)\]")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

PLACEHOLDER_SCANNER_CANDIDATES: Tuple[str, ...] = (
    "tools/qa/scan_placeholders.py",
    "tools/qa/placeholder_scan.py",
    "tools/qa/placeholder_scanner.py",
    "tools/qa/scan_placeholder.py",
    "tools/qa/no_placeholder_gate.py",
    "tools/ci/scan_placeholders.py",
    "tools/ci/placeholder_scan.py",
    "tools/rev/scan_placeholders.py",
    "tools/rev/placeholder_scan.py",
)
PLACEHOLDER_SCANNER_ENV = "DG_WAVE5_PLACEHOLDER_SCANNER"
PLACEHOLDER_SCANNER_ARGS_ENV = "DG_WAVE5_PLACEHOLDER_SCANNER_ARGS"
# p77 shipped its scanner as tools/qa/placeholder_scan.py with a committed
# baseline (analysis/placeholder_scan.json); its gate invocation is
# `--gate --strict-stale --baseline analysis/placeholder_scan.json`.
P77_SCANNER_REL = "tools/qa/placeholder_scan.py"
P77_BASELINE_REL = "analysis/placeholder_scan.json"
P77_GATE_ARGS: Tuple[str, ...] = (
    "--gate",
    "--strict-stale",
    "--baseline",
    P77_BASELINE_REL,
)

# Registered deterministic, offline wave-5 probe scripts.  Each entry is
# (probe_id, script_rel_path, argv_after_script, timeout_seconds).  Probes are
# only executed when the script exists in the tree; a probe that exists must
# exit 0 to pass the gate.
DETERMINISTIC_PROBES: Tuple[Tuple[str, str, Tuple[str, ...], int], ...] = (
    (
        "p14-parity-gate",
        "tools/parity/run_parity.py",
        ("gate", "--manifest", "tools/parity/goldens/manifest.json"),
        180,
    ),
    (
        "p39-bar-rules-vectors",
        "tools/rev/check_bar_rules_vectors.py",
        (),
        120,
    ),
    (
        "b20-token-evidence",
        "tools/gameplay/verify_b20_token_evidence.py",
        ("--skip-artifacts",),
        150,
    ),
)

WORKFLOW_DIR_REL = ".github/workflows"
PINNED_ACTIONS = {
    "actions/checkout": "11d5960a326750d5838078e36cf38b85af677262",  # v4.4.0
    "actions/upload-artifact": "ea165f8d65b6e75b540449e92b4886f43607fa02",  # v4.6.2
    "actions/cache": "0057852bfaa89a56745cba8c7296529d2fc39830",
    "actions/cache/restore": "0057852bfaa89a56745cba8c7296529d2fc39830",  # v4.3.0
    "actions/cache/save": "0057852bfaa89a56745cba8c7296529d2fc39830",  # v4.3.0
}
CORE_POLICY_WORKFLOWS = (
    ".github/workflows/validate-repo.yml",
    ".github/workflows/build-host.yml",
)
FORBIDDEN_WORKFLOW_TOKENS = ("secrets.", "PROJECT_TOKEN", "TAILSCALE_", "FLEET_SSH")
ALLOWED_RUNNERS = ("ubuntu-latest", "ubuntu-24.04", "windows-latest", "windows-2022")

# Modules whose tests are compiled directly from the root CMakeLists /
# src/CMakeLists rather than from a dedicated src/<m> or tests/<m> directory.
ROOT_BUILT_TEST_MODULES = frozenset({"core", "boot"})

GATE_ORDER: Tuple[str, ...] = (
    "evidence",
    "placeholder-scan",
    "deterministic-probes",
    "host-modules",
    "artifact-budget",
    "workflow-policy",
)
PROFILES: Dict[str, Tuple[str, ...]] = {
    "full": GATE_ORDER,
    "host": ("host-modules", "artifact-budget"),
    "rev": ("evidence", "placeholder-scan", "deterministic-probes"),
}

GATE_DESCRIPTIONS: Dict[str, str] = {
    "evidence": "wave-5 evidence validator / report evidence contract",
    "placeholder-scan": "p77 no-placeholder scanner (when present)",
    "deterministic-probes": "registered deterministic wave-5 probe scripts (when present)",
    "host-modules": "CMake module/test reachability + host test inventory",
    "artifact-budget": "compact committed analysis/wave-5 artifact budgets",
    "workflow-policy": "workflow YAML, bounded timeouts, read-only permissions, pinned actions",
}


class GateContext:
    """Resolved repository root plus lazily-created scratch directory."""

    def __init__(self, root: Path, verbose: bool = False) -> None:
        self.root = root.resolve()
        self.verbose = verbose
        self._tmpdir: Optional[Path] = None

    def scratch(self, name: str) -> Path:
        if self._tmpdir is None:
            self._tmpdir = Path(tempfile.mkdtemp(prefix="wave5-gates-"))
        return self._tmpdir / name

    def cleanup(self) -> None:
        if self._tmpdir is not None:
            import shutil

            shutil.rmtree(self._tmpdir, ignore_errors=True)
            self._tmpdir = None


@dataclass
class GateResult:
    id: str
    status: str  # PASS | FAIL | SKIP
    detail: str
    problems: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        payload: Dict[str, object] = {
            "id": self.id,
            "status": self.status,
            "detail": self.detail,
        }
        if self.problems:
            payload["problems"] = list(self.problems)
        return payload


def _rel(ctx: GateContext, path: Path) -> str:
    try:
        return path.resolve().relative_to(ctx.root).as_posix()
    except ValueError:
        return path.as_posix()


def _run(
    cmd: Sequence[str],
    *,
    cwd: Path,
    timeout: int,
) -> Tuple[int, str]:
    try:
        proc = subprocess.run(
            list(cmd),
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout or ""
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return 124, f"timeout after {timeout}s\n{out}"
    except OSError as exc:
        return 127, f"failed to execute {cmd[0]}: {exc}"


def _tail(text: str, limit: int = 12) -> str:
    lines = [ln.rstrip() for ln in text.strip().splitlines() if ln.strip()]
    if len(lines) <= limit:
        return "\n".join(lines)
    return "\n".join(["..."] + lines[-limit:])


# --------------------------------------------------------------------------
# Gate: evidence
# --------------------------------------------------------------------------

ALLOWED_VERIFICATION_SHA_KEYS = ("sha256", "source_sha256", "artifact_sha256")


def _validate_ledger_basic(data: object, rel: str) -> Tuple[List[str], int]:
    """Fallback validator for dgps4.evidence-ledger.v1 ledgers.

    Mirrors the core p76 schema rules needed to keep CI honest before the full
    validator lands: top-level id + non-empty claims, unique claim ids, valid
    confidence/source types, verification command + sha256, next_probe for
    hypothesis/unresolved claims.
    """
    problems: List[str] = []
    if not isinstance(data, dict):
        return [f"{rel}: ledger root is not an object"], 0
    if data.get("schema") != EVIDENCE_SCHEMA_ID:
        problems.append(f"{rel}: schema is not {EVIDENCE_SCHEMA_ID}")
    if not isinstance(data.get("ledger_id"), str) or not data["ledger_id"].strip():
        problems.append(f"{rel}: missing/empty ledger_id")
    claims = data.get("claims")
    if not isinstance(claims, list) or not claims:
        problems.append(f"{rel}: claims must be a non-empty array")
        return problems, 0
    seen: set = set()
    for idx, claim in enumerate(claims):
        where = f"{rel}#claims[{idx}]"
        if not isinstance(claim, dict):
            problems.append(f"{where}: claim is not an object")
            continue
        cid = claim.get("id")
        if not isinstance(cid, str) or not cid.strip():
            problems.append(f"{where}: missing/empty id")
        else:
            where = f"{rel}#{cid}"
            if cid in seen:
                problems.append(f"{where}: duplicate claim id")
            seen.add(cid)
        statement = claim.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            problems.append(f"{where}: missing/empty statement")
        confidence = claim.get("confidence")
        if confidence not in EVIDENCE_CONFIDENCE:
            problems.append(f"{where}: invalid confidence {confidence!r}")
        sources = claim.get("sources")
        if not isinstance(sources, list) or not sources:
            problems.append(f"{where}: sources must be a non-empty array")
        else:
            for sidx, src in enumerate(sources):
                if not isinstance(src, dict):
                    problems.append(f"{where}: sources[{sidx}] is not an object")
                    continue
                stype = src.get("type")
                if stype not in EVIDENCE_SOURCE_TYPES:
                    problems.append(f"{where}: sources[{sidx}] invalid type {stype!r}")
        verification = claim.get("verification")
        if not isinstance(verification, dict):
            problems.append(f"{where}: missing verification object")
        else:
            command = verification.get("command")
            if not isinstance(command, str) or not command.strip():
                problems.append(f"{where}: verification.command missing/empty")
            sha_ok = False
            for key in ALLOWED_VERIFICATION_SHA_KEYS:
                value = verification.get(key)
                if isinstance(value, str) and SHA256_RE.match(value):
                    sha_ok = True
            if not sha_ok:
                problems.append(
                    f"{where}: verification requires a lowercase sha256 hex field"
                )
        if confidence in ("hypothesis", "unresolved"):
            probe = claim.get("next_probe")
            if not isinstance(probe, str) or not probe.strip():
                problems.append(f"{where}: {confidence} claim requires next_probe")
    return problems, len(claims)


def _discover_fallback_ledgers(ctx: GateContext) -> List[Path]:
    found: List[Path] = []
    analysis = ctx.root / "analysis"
    if not analysis.is_dir():
        return found
    seen: set = set()
    for path in sorted(analysis.rglob("*.evidence.json")):
        if path.is_file() and path not in seen:
            seen.add(path)
            found.append(path)
    evidence_dir = analysis / "evidence"
    if evidence_dir.is_dir():
        for path in sorted(evidence_dir.rglob("*.json")):
            if path.is_file() and path not in seen:
                seen.add(path)
                found.append(path)
    return found


def _load_fallback_ledgers(
    ctx: GateContext,
) -> Tuple[List[str], int, Dict[str, set], Dict[str, set], Dict[str, str]]:
    problems: List[str] = []
    claim_counts = 0
    ledger_by_id: Dict[str, set] = {}
    ledger_by_path: Dict[str, set] = {}
    ledger_path_to_id: Dict[str, str] = {}
    for path in _discover_fallback_ledgers(ctx):
        rel = _rel(ctx, path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            problems.append(f"{rel}: invalid JSON ({exc})")
            continue
        ledger_problems, count = _validate_ledger_basic(data, rel)
        problems.extend(ledger_problems)
        claim_counts += count
        if isinstance(data, dict):
            lid = data.get("ledger_id")
            if isinstance(lid, str) and lid.strip():
                ledger_path_to_id[rel] = lid
            claims = data.get("claims")
            ids: set = set()
            if isinstance(claims, list):
                for claim in claims:
                    if isinstance(claim, dict) and isinstance(claim.get("id"), str):
                        ids.add(claim["id"])
            if isinstance(lid, str) and lid.strip():
                ledger_by_id.setdefault(lid, set()).update(ids)
            ledger_by_path[rel] = ids
    return problems, claim_counts, ledger_by_id, ledger_by_path, ledger_path_to_id


def _wave5_report_paths(ctx: GateContext) -> List[Path]:
    reports: List[Path] = []
    tasks_dir = ctx.root / "reports" / "tasks"
    if tasks_dir.is_dir():
        for path in sorted(tasks_dir.glob("p*.md")):
            m = re.match(r"^p(\d+)(?:-|\.)", path.name)
            if not m:
                continue
            num = int(m.group(1))
            if num >= WAVE5_TASK_MIN:
                reports.append(path)
    helpers_dir = ctx.root / "reports" / "helpers"
    if helpers_dir.is_dir():
        for path in sorted(helpers_dir.glob("p*-agent-*.md")):
            m = re.match(r"^p(\d+)-agent-\d+\.md$", path.name)
            if not m:
                continue
            num = int(m.group(1))
            if num >= WAVE5_TASK_MIN:
                reports.append(path)
    return reports


_EVIDENCE_MARKERS = (
    re.compile(r"0x14[0-9a-fA-F]{6,}"),
    re.compile(r"[0-9a-f]{40,64}"),
    re.compile(r"```"),
    re.compile(
        r"(?im)^\s*[-*]?\s*(?:python3?|cmake|ctest|git|pwsh|powershell|bash|sh|ninja|gh)\s+"
    ),
    re.compile(r"\b(?:PASS|FAIL|OK)\b"),
    re.compile(r"(?i)\b(?:run[ _-]?id|workflow_dispatch|dispatch(?:ed)?)\b"),
    re.compile(r"[\w./-]+\.(?:py|cpp|hpp|h|json|jsonl|md|yml|yaml|cmake|txt|sh|ps1):\d+"),
    re.compile(r"\b(?:sha256|md5)\b", re.IGNORECASE),
)
_UNCERTAINTY_MARKER_RE = re.compile(
    r"(?i)\b(?:blocker|blocked|hypothes\w*|unresolved|not run|not available|"
    r"unavailable|pending|cannot|could not|skipped|no original)\b"
)


def _resolve_citation(
    token: str,
    directive_ledger: Optional[str],
    report_rel: str,
    ledger_by_id: Dict[str, set],
    ledger_by_path: Dict[str, set],
    ledger_path_to_id: Dict[str, str],
) -> Optional[str]:
    if "#" in token:
        left, claim_id = token.split("#", 1)
        norm = left.lstrip("./")
        candidates: List[set] = []
        if left in ledger_by_id:
            candidates.append(ledger_by_id[left])
        if norm in ledger_by_path:
            candidates.append(ledger_by_path[norm])
        for rel, ids in ledger_by_path.items():
            if rel.endswith("/" + norm):
                candidates.append(ids)
        if not candidates:
            return f"{report_rel}: citation [ev:{token}] references unknown ledger {left!r}"
        if not any(claim_id in ids for ids in candidates):
            return f"{report_rel}: citation [ev:{token}] references unknown claim {claim_id!r}"
        return None
    if directive_ledger:
        norm = directive_ledger.lstrip("./")
        ids: Optional[set] = None
        if norm in ledger_by_path:
            ids = ledger_by_path[norm]
        elif directive_ledger in ledger_by_id:
            ids = ledger_by_id[directive_ledger]
        else:
            for rel, rel_ids in ledger_by_path.items():
                if rel.endswith("/" + norm):
                    ids = rel_ids
                    break
        if ids is None:
            return f"{report_rel}: directive ledger {directive_ledger!r} not found"
        if token not in ids:
            return f"{report_rel}: citation [ev:{token}] not found in {directive_ledger!r}"
        return None
    for ids in ledger_by_path.values():
        if token in ids:
            return None
    return f"{report_rel}: shorthand citation [ev:{token}] has no matching ledger/directive"


def _validate_wave5_report_fallback(
    ctx: GateContext,
    report: Path,
    ledger_by_id: Dict[str, set],
    ledger_by_path: Dict[str, set],
    ledger_path_to_id: Dict[str, str],
) -> Tuple[List[str], int]:
    rel = _rel(ctx, report)
    problems: List[str] = []
    try:
        text = report.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [f"{rel}: unreadable report ({exc})"], 0
    citations = 0

    sections: Dict[str, List[str]] = {}
    current = None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            current = m.group(1).strip().lower()
            sections.setdefault(current, [])
        elif current is not None:
            sections[current].append(line)
    verification = "\n".join(sections.get("verification", [])).strip()
    if not verification:
        problems.append(f"{rel}: missing or empty '## Verification' section")
    elif not any(rx.search(verification) for rx in _EVIDENCE_MARKERS) and not _UNCERTAINTY_MARKER_RE.search(
        verification
    ):
        problems.append(
            f"{rel}: Verification section has no concrete evidence (command/output/hash/address)"
        )
    if not any(rx.search(text) for rx in _EVIDENCE_MARKERS) and not _UNCERTAINTY_MARKER_RE.search(
        text
    ):
        problems.append(f"{rel}: no evidence markers or explicit blocker/hypothesis notes")

    directive_match = EVIDENCE_DIRECTIVE_RE.search(text)
    directive = directive_match.group(1) if directive_match else None
    for m in CITATION_RE.finditer(text):
        citations += 1
        issue = _resolve_citation(
            m.group(1), directive, rel, ledger_by_id, ledger_by_path, ledger_path_to_id
        )
        if issue:
            problems.append(issue)
    return problems, citations


def gate_evidence(ctx: GateContext) -> GateResult:
    tool = ctx.root / EVIDENCE_VALIDATOR_REL
    if tool.is_file():
        out_path = ctx.scratch("evidence-check.json")
        cmd = [
            sys.executable,
            str(tool),
            "check",
            "--root",
            str(ctx.root),
            "--json-out",
            str(out_path),
            "--quiet",
        ]
        rc, output = _run(cmd, cwd=ctx.root, timeout=180)
        summary = ""
        if out_path.is_file():
            try:
                payload = json.loads(out_path.read_text(encoding="utf-8"))
                s = payload.get("summary", {})
                summary = (
                    f"ledgers={s.get('ledgers')} claims={s.get('claims')} "
                    f"reports={s.get('reports_scanned', s.get('reports'))} "
                    f"errors={s.get('errors')} warnings={s.get('warnings')}"
                )
            except (OSError, json.JSONDecodeError, AttributeError):
                summary = ""
        if not summary:
            for line in output.splitlines():
                if line.startswith("EVIDENCE-VALIDATOR:"):
                    summary = line.strip()
        if rc == 0:
            return GateResult(
                "evidence",
                "PASS",
                f"{EVIDENCE_VALIDATOR_REL} check: {summary or 'ok'}",
            )
        problems = _tail(output, limit=10).splitlines()
        return GateResult(
            "evidence",
            "FAIL",
            f"{EVIDENCE_VALIDATOR_REL} check exited {rc}: {summary or 'failed'}",
            problems,
        )

    # Fallback contract until the p76 validator lands.
    ledger_problems, claims, by_id, by_path, path_to_id = _load_fallback_ledgers(ctx)
    problems = list(ledger_problems)
    reports = _wave5_report_paths(ctx)
    total_citations = 0
    for report in reports:
        rproblems, citations = _validate_wave5_report_fallback(
            ctx, report, by_id, by_path, path_to_id
        )
        problems.extend(rproblems)
        total_citations += citations
    ledgers = len(by_path)
    if problems:
        return GateResult(
            "evidence",
            "FAIL",
            f"fallback evidence contract: ledgers={ledgers} claims={claims} "
            f"reports={len(reports)} citations={total_citations} problems={len(problems)}",
            problems[:20],
        )
    return GateResult(
        "evidence",
        "PASS",
        f"fallback evidence contract: ledgers={ledgers} claims={claims} "
        f"reports={len(reports)} citations={total_citations} problems=0 "
        f"({EVIDENCE_VALIDATOR_REL} not present yet)",
    )


# --------------------------------------------------------------------------
# Gate: placeholder-scan
# --------------------------------------------------------------------------


def _find_placeholder_scanner(ctx: GateContext) -> Optional[Path]:
    override = os.environ.get(PLACEHOLDER_SCANNER_ENV, "").strip()
    if override:
        candidate = Path(override)
        if not candidate.is_absolute():
            candidate = ctx.root / override
        return candidate if candidate.is_file() else None
    for rel in PLACEHOLDER_SCANNER_CANDIDATES:
        candidate = ctx.root / rel
        if candidate.is_file():
            return candidate
    # Deterministic glob fallback: any tool named *placeholder*.py under
    # tools/<squad>/ (excluding unit tests) counts as a candidate.
    tools_dir = ctx.root / "tools"
    if tools_dir.is_dir():
        for candidate in sorted(tools_dir.glob("*/*placeholder*.py")):
            if candidate.is_file() and not candidate.name.startswith("test_"):
                return candidate
    return None


def _placeholder_scan_result(rel: str, rc: int, output: str) -> GateResult:
    summary = ""
    for line in reversed(output.strip().splitlines()):
        if line.strip():
            summary = line.strip()
            break
    if rc == 0:
        return GateResult("placeholder-scan", "PASS", f"{rel}: {summary or 'PASS'}")
    if rc == 2 and "unrecognized arguments" in output:
        return GateResult(
            "placeholder-scan",
            "FAIL",
            f"{rel}: scanner CLI contract not recognised (expected --gate/--root or no args; "
            f"set {PLACEHOLDER_SCANNER_ARGS_ENV} to pin argv)",
            _tail(output, 6).splitlines(),
        )
    return GateResult(
        "placeholder-scan",
        "FAIL",
        f"{rel} exited {rc}: {summary or 'failed'}",
        _tail(output, 12).splitlines(),
    )


def gate_placeholder_scan(ctx: GateContext) -> GateResult:
    scanner = _find_placeholder_scanner(ctx)
    if scanner is None:
        return GateResult(
            "placeholder-scan",
            "SKIP",
            "placeholder scanner not present yet (p77 pending); gate activates when "
            "a *placeholder*.py tool exists under tools/<squad>/",
        )
    rel = _rel(ctx, scanner)
    # Try the conventional gate flag first; --help probing is intentionally
    # avoided (must stay deterministic).  Scanners in this repo standardise on
    # `--gate` with an optional `--root`; if a scanner rejects that flag we
    # retry once with no arguments.  DG_WAVE5_PLACEHOLDER_SCANNER_ARGS lets the
    # integrator pin an exact argv (e.g. "check --root .") without a code
    # change if p77 chooses a different CLI shape.
    override_args = os.environ.get(PLACEHOLDER_SCANNER_ARGS_ENV, "").strip()
    if override_args:
        cmd = [sys.executable, str(scanner), *override_args.split()]
        rc, output = _run(cmd, cwd=ctx.root, timeout=180)
        return _placeholder_scan_result(rel, rc, output)
    if rel == P77_SCANNER_REL:
        baseline = ctx.root / P77_BASELINE_REL
        if not baseline.is_file():
            return GateResult(
                "placeholder-scan",
                "FAIL",
                f"{rel} present but committed baseline {P77_BASELINE_REL} is missing "
                "(the p77 gate requires the baseline; do not silently pass)",
                [f"{P77_BASELINE_REL}: missing"],
            )
        cmd = [sys.executable, str(scanner), *P77_GATE_ARGS]
        rc, output = _run(cmd, cwd=ctx.root, timeout=180)
        return _placeholder_scan_result(rel, rc, output)
    attempts = [
        [sys.executable, str(scanner), "--gate", "--root", str(ctx.root)],
        [sys.executable, str(scanner), "--gate"],
        [sys.executable, str(scanner)],
    ]
    last_rc = 0
    last_output = ""
    for cmd in attempts:
        rc, output = _run(cmd, cwd=ctx.root, timeout=180)
        last_rc, last_output = rc, output
        if rc == 2 and "unrecognized arguments" in output:
            continue
        break
    return _placeholder_scan_result(rel, last_rc, last_output)


# --------------------------------------------------------------------------
# Gate: deterministic-probes
# --------------------------------------------------------------------------


def _probe_summary(output: str) -> str:
    lines = [ln.strip() for ln in output.strip().splitlines() if ln.strip()]
    # Prefer an aggregate counts line (e.g. "entries: total=6 ...") so the
    # report shows the whole sweep rather than only the final per-entry line.
    for line in reversed(lines):
        if "total=" in line:
            return line
    return lines[-1] if lines else ""


def gate_deterministic_probes(ctx: GateContext) -> GateResult:
    present = [
        entry for entry in DETERMINISTIC_PROBES if (ctx.root / entry[1]).is_file()
    ]
    if not present:
        pending = ", ".join(f"{pid} ({rel})" for pid, rel, _, _ in DETERMINISTIC_PROBES)
        return GateResult(
            "deterministic-probes",
            "SKIP",
            f"no registered wave-5 probe script present yet; registered: {pending}",
        )
    failures: List[str] = []
    passed: List[str] = []
    for pid, rel, args, timeout in present:
        cmd = [sys.executable, str(ctx.root / rel), *args]
        rc, output = _run(cmd, cwd=ctx.root, timeout=timeout)
        if rc == 0:
            summary = _probe_summary(output)
            passed.append(f"{pid}={summary or 'ok'}" if summary else f"{pid}=ok")
        else:
            failures.append(f"{pid} ({rel}) exited {rc}")
            failures.extend(_tail(output, 6).splitlines())
    if failures:
        return GateResult(
            "deterministic-probes",
            "FAIL",
            f"{len(passed)}/{len(present)} probes passed; failures: "
            + "; ".join(f for f in failures if "exited" in f)[:400],
            failures[:20],
        )
    return GateResult(
        "deterministic-probes",
        "PASS",
        f"{len(present)} probe(s) passed: " + "; ".join(passed)[:500],
    )


# --------------------------------------------------------------------------
# Gate: host-modules
# --------------------------------------------------------------------------

_ADD_SUBDIRECTORY_RE = re.compile(r"add_subdirectory\s*\(\s*([^\s\)]+)", re.IGNORECASE)


def _strip_cmake_comments(text: str) -> str:
    out_lines: List[str] = []
    for line in text.splitlines():
        buf: List[str] = []
        quote: Optional[str] = None
        for ch in line:
            if quote:
                buf.append(ch)
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
                buf.append(ch)
            elif ch == "#":
                break
            else:
                buf.append(ch)
        out_lines.append("".join(buf))
    return "\n".join(out_lines)


def _parse_add_subdirectories(cmake_dir: Path, root: Path) -> List[Path]:
    cmake_file = cmake_dir / "CMakeLists.txt"
    if not cmake_file.is_file():
        return []
    text = cmake_file.read_text(encoding="utf-8", errors="replace")
    text = re.sub(r"\\\r?\n", " ", text)
    text = _strip_cmake_comments(text)
    result: List[Path] = []
    for m in _ADD_SUBDIRECTORY_RE.finditer(text):
        raw = m.group(1).strip().strip('"')
        raw = (
            raw.replace("${CMAKE_CURRENT_SOURCE_DIR}", str(cmake_dir))
            .replace("${CMAKE_SOURCE_DIR}", str(root))
            .replace("${PROJECT_SOURCE_DIR}", str(root))
        )
        if "${" in raw or "$<" in raw:
            continue
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = cmake_dir / candidate
        try:
            candidate = candidate.resolve()
            candidate.relative_to(root)
        except (OSError, ValueError):
            continue
        result.append(candidate)
    return result


def _reachable_cmake_dirs(root: Path) -> set:
    reachable: set = set()
    queue: List[Path] = [root.resolve()]
    while queue:
        current = queue.pop()
        if current in reachable:
            continue
        if not (current / "CMakeLists.txt").is_file():
            continue
        reachable.add(current)
        for sub in _parse_add_subdirectories(current, root):
            if sub not in reachable:
                queue.append(sub)
    return reachable


def _load_host_test_inventory(root: Path):
    path = root / "tools" / "ci" / "host_test_inventory.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("dg_host_test_inventory", str(path))
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def gate_host_modules(ctx: GateContext) -> GateResult:
    root = ctx.root
    problems: List[str] = []
    reachable = _reachable_cmake_dirs(root)
    src_mods = sorted((p.parent for p in (root / "src").glob("*/CMakeLists.txt")))
    test_mods = sorted((p.parent for p in (root / "tests").glob("*/CMakeLists.txt")))
    missing_src = [m for m in src_mods if m.resolve() not in reachable]
    missing_test = [m for m in test_mods if m.resolve() not in reachable]
    for m in missing_src:
        problems.append(
            f"{_rel(ctx, m)}/CMakeLists.txt is not reachable from root CMakeLists.txt "
            "(add add_subdirectory so host tests build)"
        )
    for m in missing_test:
        problems.append(
            f"{_rel(ctx, m)}/CMakeLists.txt is not reachable from root CMakeLists.txt "
            "(host tests for this module are never built)"
        )

    inventory = _load_host_test_inventory(root)
    inv_detail = "inventory=n/a"
    if inventory is None:
        problems.append("tools/ci/host_test_inventory.py missing or not loadable")
    else:
        required_modules = getattr(inventory, "REQUIRED_MODULE_TESTS", None)
        required_tests = getattr(inventory, "REQUIRED_CTEST_TESTS", None)
        if not isinstance(required_modules, dict) or not required_modules:
            problems.append("host_test_inventory.REQUIRED_MODULE_TESTS missing/empty")
        else:
            if len(required_modules) < 20:
                problems.append(
                    f"host_test_inventory declares only {len(required_modules)} modules "
                    "(expected >= 20 wave2/wave3/wave5 host modules)"
                )
            src_names = {p.name for p in src_mods}
            test_names = {p.name for p in test_mods}
            covered = src_names | test_names | set(ROOT_BUILT_TEST_MODULES)
            for module, names in sorted(required_modules.items()):
                if module not in covered:
                    problems.append(
                        f"host_test_inventory module {module!r} has no src/ or tests/ module dir"
                    )
                if not isinstance(names, (tuple, list)) or not names:
                    problems.append(
                        f"host_test_inventory module {module!r} declares no required tests"
                    )
        if not isinstance(required_tests, (tuple, list)) or len(required_tests) < 100:
            count = len(required_tests) if isinstance(required_tests, (tuple, list)) else 0
            problems.append(
                f"host_test_inventory has {count} required CTests (expected >= 100)"
            )
        elif required_modules:
            inv_detail = (
                f"inventory={len(required_modules)} modules/{len(required_tests)} tests"
            )

    detail = (
        f"reachable CMakeLists dirs={len(reachable)}; "
        f"src modules wired={len(src_mods) - len(missing_src)}/{len(src_mods)}; "
        f"tests modules wired={len(test_mods) - len(missing_test)}/{len(test_mods)}; "
        f"{inv_detail}"
    )
    if problems:
        return GateResult("host-modules", "FAIL", detail, problems[:20])
    return GateResult("host-modules", "PASS", detail)


# --------------------------------------------------------------------------
# Gate: artifact-budget
# --------------------------------------------------------------------------


def gate_artifact_budget(ctx: GateContext) -> GateResult:
    root = ctx.root
    problems: List[str] = []
    analysis = root / "analysis"
    files: List[Path] = []
    if analysis.is_dir():
        for path in analysis.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                files.append(path)
    total_bytes = 0
    max_bytes = 0
    max_rel = "-"
    for path in files:
        try:
            size = path.stat().st_size
        except OSError as exc:
            problems.append(f"{_rel(ctx, path)}: stat failed ({exc})")
            continue
        total_bytes += size
        if size > max_bytes:
            max_bytes = size
            max_rel = _rel(ctx, path)
        if size > ANALYSIS_MAX_FILE_BYTES:
            problems.append(
                f"{_rel(ctx, path)}: {size} B exceeds analysis per-file budget "
                f"{ANALYSIS_MAX_FILE_BYTES} B (5 MiB)"
            )
    if len(files) > ANALYSIS_MAX_FILES:
        problems.append(
            f"analysis/ has {len(files)} files, exceeding budget {ANALYSIS_MAX_FILES}"
        )
    if total_bytes > ANALYSIS_MAX_TOTAL_BYTES:
        problems.append(
            f"analysis/ totals {total_bytes} B, exceeding budget {ANALYSIS_MAX_TOTAL_BYTES} B"
        )

    wave5_files = 0
    wave5_bytes = 0
    wave5_max = 0
    for rel_dir in WAVE5_ARTIFACT_DIRS:
        dir_path = root / rel_dir
        if not dir_path.is_dir():
            continue
        for path in sorted(dir_path.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            rel = _rel(ctx, path)
            wave5_files += 1
            try:
                data = path.read_bytes()
            except OSError as exc:
                problems.append(f"{rel}: unreadable ({exc})")
                continue
            size = len(data)
            wave5_bytes += size
            wave5_max = max(wave5_max, size)
            if size > WAVE5_ARTIFACT_MAX_BYTES:
                problems.append(
                    f"{rel}: {size} B exceeds wave-5 artifact per-file budget "
                    f"{WAVE5_ARTIFACT_MAX_BYTES} B (2 MiB)"
                )
            suffix = path.suffix.lower()
            if suffix not in WAVE5_ARTIFACT_SUFFIXES:
                problems.append(f"{rel}: non-compact/unsupported wave-5 artifact suffix {suffix!r}")
            if b"\r" in data:
                problems.append(f"{rel}: CR byte found (wave-5 artifacts must be LF-only)")
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError as exc:
                problems.append(f"{rel}: not valid UTF-8 ({exc})")
                continue
            if suffix == ".json":
                try:
                    json.loads(text)
                except json.JSONDecodeError as exc:
                    problems.append(f"{rel}: invalid JSON ({exc})")
            elif suffix == ".jsonl":
                for i, line in enumerate(text.splitlines(), 1):
                    if not line.strip():
                        continue
                    try:
                        json.loads(line)
                    except json.JSONDecodeError as exc:
                        problems.append(f"{rel}:{i}: invalid JSONL ({exc})")
                        break

    detail = (
        f"analysis: {len(files)} files, {total_bytes / (1024 * 1024):.2f} MiB total, "
        f"max {max_bytes / (1024 * 1024):.2f} MiB ({max_rel}) within "
        f"{ANALYSIS_MAX_FILES} files/{ANALYSIS_MAX_TOTAL_BYTES // (1024 * 1024)} MiB/"
        f"{ANALYSIS_MAX_FILE_BYTES // (1024 * 1024)} MiB; wave5 artifacts: "
        f"{wave5_files} files, {wave5_bytes} B, max {wave5_max} B within "
        f"{WAVE5_ARTIFACT_MAX_BYTES // (1024 * 1024)} MiB/file"
    )
    if problems:
        return GateResult("artifact-budget", "FAIL", detail, problems[:20])
    return GateResult("artifact-budget", "PASS", detail)


# --------------------------------------------------------------------------
# Gate: workflow-policy
# --------------------------------------------------------------------------

_USES_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?([^\s'\"#]+)", re.MULTILINE)


def _load_yaml():
    try:
        import yaml  # type: ignore

        return yaml
    except ImportError:
        return None


def _as_trigger_map(workflow: dict) -> dict:
    if "on" in workflow:
        return workflow["on"] if isinstance(workflow["on"], dict) else {}
    if True in workflow:  # PyYAML resolves unquoted `on:` to boolean True
        val = workflow[True]
        return val if isinstance(val, dict) else {}
    return {}


def gate_workflow_policy(ctx: GateContext) -> GateResult:
    yaml = _load_yaml()
    if yaml is None:
        return GateResult(
            "workflow-policy",
            "SKIP",
            "PyYAML not installed (CI installs pyyaml==6.0.2 in the wave5 job); "
            "cannot parse workflow YAML",
        )
    root = ctx.root
    problems: List[str] = []
    wf_dir = root / WORKFLOW_DIR_REL
    paths = sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml")))
    if not paths:
        return GateResult("workflow-policy", "FAIL", "no workflows found", [f"{WORKFLOW_DIR_REL}/*.yml missing"])
    parsed: Dict[str, dict] = {}
    for path in paths:
        rel = _rel(ctx, path)
        raw = path.read_text(encoding="utf-8")
        try:
            data = yaml.safe_load(raw)
        except Exception as exc:  # noqa: BLE001 - yaml.YAMLError and scanner errors
            problems.append(f"{rel}: YAML parse error: {exc}")
            continue
        if not isinstance(data, dict):
            problems.append(f"{rel}: workflow root is not a mapping")
            continue
        parsed[rel] = data
        jobs = data.get("jobs")
        if not isinstance(jobs, dict) or not jobs:
            problems.append(f"{rel}: missing/empty jobs mapping")
            continue
        for job_id, job in jobs.items():
            if not isinstance(job, dict):
                problems.append(f"{rel}: job {job_id!r} is not a mapping")
                continue
            if not job.get("runs-on"):
                problems.append(f"{rel}: job {job_id!r} missing runs-on")
            timeout = job.get("timeout-minutes")
            if not isinstance(timeout, (int, float)) or timeout <= 0:
                problems.append(f"{rel}: job {job_id!r} missing/invalid timeout-minutes")
            if "pull_request_target" in _as_trigger_map(data):
                problems.append(f"{rel}: pull_request_target trigger is forbidden")
        if "pull_request_target" in _as_trigger_map(data):
            problems.append(f"{rel}: pull_request_target trigger is forbidden")

    for rel in CORE_POLICY_WORKFLOWS:
        if rel not in parsed:
            problems.append(f"{rel}: required wave-5 workflow missing or unparseable")
            continue
        data = parsed[rel]
        raw = (root / rel).read_text(encoding="utf-8")
        if data.get("permissions") != {"contents": "read"}:
            problems.append(f"{rel}: permissions must be exactly {{'contents': 'read'}}")
        for token in FORBIDDEN_WORKFLOW_TOKENS:
            if token in raw:
                problems.append(f"{rel}: forbidden secret/credential reference {token!r}")
        triggers = _as_trigger_map(data)
        for expected in ("workflow_dispatch", "pull_request", "push"):
            if expected not in triggers:
                problems.append(f"{rel}: missing trigger {expected!r}")
        for m in _USES_RE.finditer(raw):
            value = m.group(1)
            if value.startswith("./"):
                continue
            if "@" not in value:
                problems.append(f"{rel}: action {value!r} is not pinned to a SHA")
                continue
            action, ref = value.rsplit("@", 1)
            pinned = PINNED_ACTIONS.get(action)
            if pinned is None:
                problems.append(f"{rel}: action {action!r} is not in the reviewed pin allowlist")
            elif ref != pinned:
                problems.append(
                    f"{rel}: action {action!r} ref {ref!r} is not the reviewed pin {pinned!r}"
                )
        jobs = data.get("jobs") or {}
        for job_id, job in jobs.items():
            if not isinstance(job, dict):
                continue
            timeout = job.get("timeout-minutes")
            if isinstance(timeout, (int, float)) and timeout > 30:
                problems.append(f"{rel}: job {job_id!r} timeout {timeout} exceeds 30 min budget")

    # Wave-5 wiring must remain present.
    validate_raw = (root / ".github/workflows/validate-repo.yml").read_text(encoding="utf-8") if (
        root / ".github/workflows/validate-repo.yml"
    ).is_file() else ""
    if "tools/ci/wave5_gates.py run" not in validate_raw or "wave5-gates:" not in validate_raw:
        problems.append(
            ".github/workflows/validate-repo.yml: wave5-gates job calling "
            "tools/ci/wave5_gates.py run is missing"
        )
    build_host_path = root / ".github/workflows/build-host.yml"
    build_raw = build_host_path.read_text(encoding="utf-8") if build_host_path.is_file() else ""
    if "tools/ci/wave5_gates.py run --profile host" not in build_raw:
        problems.append(
            ".github/workflows/build-host.yml: wave-5 host gate step "
            "(tools/ci/wave5_gates.py run --profile host) is missing"
        )

    detail = (
        f"{len(paths)} workflow file(s) parsed; core policy workflows="
        f"{len(CORE_POLICY_WORKFLOWS)}; wave5 wiring present; problems={len(problems)}"
    )
    if problems:
        return GateResult("workflow-policy", "FAIL", detail, problems[:20])
    return GateResult("workflow-policy", "PASS", detail)


# --------------------------------------------------------------------------
# Runner / CLI
# --------------------------------------------------------------------------

GATES: Dict[str, Callable[[GateContext], GateResult]] = {
    "evidence": gate_evidence,
    "placeholder-scan": gate_placeholder_scan,
    "deterministic-probes": gate_deterministic_probes,
    "host-modules": gate_host_modules,
    "artifact-budget": gate_artifact_budget,
    "workflow-policy": gate_workflow_policy,
}

def run_gates(
    root: Path,
    gate_ids: Sequence[str],
    *,
    profile: str,
    verbose: bool = False,
) -> Tuple[List[GateResult], Dict[str, object]]:
    ctx = GateContext(root, verbose=verbose)
    results: List[GateResult] = []
    try:
        for gate_id in gate_ids:
            fn = GATES[gate_id]
            try:
                result = fn(ctx)
            except Exception as exc:  # noqa: BLE001 - a crashing gate must fail cleanly
                result = GateResult(
                    gate_id,
                    "FAIL",
                    f"gate raised {type(exc).__name__}: {exc}",
                    [f"{type(exc).__name__}: {exc}"],
                )
            results.append(result)
            if verbose:
                print(f"  ({result.id}: {result.status}: {result.detail})")
    finally:
        ctx.cleanup()
    summary = {
        "total": len(results),
        "passed": sum(1 for r in results if r.status == "PASS"),
        "failed": sum(1 for r in results if r.status == "FAIL"),
        "skipped": sum(1 for r in results if r.status == "SKIP"),
    }
    payload: Dict[str, object] = {
        "schema": SCHEMA,
        "tool": "tools/ci/wave5_gates.py",
        "tool_version": TOOL_VERSION,
        "profile": profile,
        "status": "fail" if summary["failed"] else "pass",
        "summary": summary,
        "gates": [r.to_dict() for r in results],
    }
    return results, payload


def _markdown_summary(payload: Dict[str, object]) -> str:
    s = payload["summary"]
    assert isinstance(s, dict)
    lines = [
        "### Wave-5 CI gates",
        "",
        f"**WAVE5-CI: {str(payload['status']).upper()}** "
        f"profile=`{payload['profile']}` gates={s['total']} passed={s['passed']} "
        f"failed={s['failed']} skipped={s['skipped']}",
        "",
        "| Gate | Status | Detail |",
        "| --- | --- | --- |",
    ]
    gates = payload["gates"]
    assert isinstance(gates, list)
    for gate in gates:
        detail = str(gate.get("detail", "")).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| `{gate['id']}` | {gate['status']} | {detail} |")
    problems = []
    for gate in gates:
        for prob in gate.get("problems", []) or []:
            problems.append(f"- `{gate['id']}`: {prob}")
    if problems:
        lines.extend(["", "**Problems**", ""] + problems[:30])
    lines.append("")
    return "\n".join(lines)


def _cmd_list(as_json: bool) -> int:
    entries = [
        {"id": gid, "description": GATE_DESCRIPTIONS[gid], "profiles": sorted(
            name for name, members in PROFILES.items() if gid in members
        )}
        for gid in GATE_ORDER
    ]
    if as_json:
        print(json.dumps({"schema": "dgps4.wave5-gates-list.v1", "gates": entries}, indent=2, sort_keys=True))
    else:
        for e in entries:
            print(f"{e['id']:22s} {e['description']}")
        for name, members in PROFILES.items():
            print(f"profile {name}: {', '.join(members)}")
    return 0


def _resolve_selection(args: argparse.Namespace) -> List[str]:
    if args.gate:
        unknown = [g for g in args.gate if g not in GATES]
        if unknown:
            raise ValueError(f"unknown gate(s): {', '.join(unknown)}")
        # Preserve canonical order, de-duplicate.
        selected = [g for g in GATE_ORDER if g in set(args.gate)]
        return selected
    return list(PROFILES[args.profile])


def _cmd_run(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[2]
    if not root.is_dir():
        print(f"error: repository root not found: {root}", file=sys.stderr)
        return 2
    try:
        selected = _resolve_selection(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    results, payload = run_gates(
        root, selected, profile=args.profile if not args.gate else "custom", verbose=args.verbose
    )
    for r in results:
        print(f"[{r.status}] {r.id:22s} {r.detail}")
        if r.status == "FAIL" and not args.verbose:
            for prob in r.problems[:10]:
                print(f"    - {prob}")
    s = payload["summary"]
    assert isinstance(s, dict)
    print(
        f"WAVE5-CI: {'FAIL' if s['failed'] else 'PASS'} gates={s['total']} "
        f"passed={s['passed']} failed={s['failed']} skipped={s['skipped']}"
    )
    if args.json_out:
        out = Path(args.json_out)
        if out.parent and not out.parent.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.summary_out:
        summary_path = Path(args.summary_out)
        existing = ""
        if summary_path.is_file():
            try:
                existing = summary_path.read_text(encoding="utf-8")
            except OSError:
                existing = ""
        separator = "" if (not existing or existing.endswith("\n")) else "\n"
        with summary_path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(separator + _markdown_summary(payload))
    return 1 if s["failed"] else 0


def selftest() -> int:
    """Tiny built-in smoke test (full suite lives in test_wave5_gates.py)."""
    checks = 0
    failures: List[str] = []
    # Ledger validation smoke.
    good = {
        "schema": EVIDENCE_SCHEMA_ID,
        "ledger_id": "selftest",
        "claims": [
            {
                "id": "C1",
                "statement": "selftest claim",
                "confidence": "confirmed",
                "sources": [{"type": "address", "value": "0x140000000"}],
                "verification": {"command": "true", "sha256": "0" * 64},
            }
        ],
    }
    problems, count = _validate_ledger_basic(good, "selftest.json")
    checks += 1
    if problems or count != 1:
        failures.append(f"valid ledger rejected: {problems}")
    bad = json.loads(json.dumps(good))
    bad["claims"][0]["confidence"] = "guess"
    bad["claims"][0]["sources"] = []
    problems, _ = _validate_ledger_basic(bad, "bad.json")
    checks += 1
    if len(problems) < 2:
        failures.append(f"invalid ledger not rejected enough: {problems}")
    checks += 1
    if list(PROFILES) != ["full", "host", "rev"]:
        failures.append("profiles changed unexpectedly")
    checks += 1
    if any(g not in GATES for g in GATE_ORDER):
        failures.append("GATE_ORDER references unknown gate")
    # Citation resolution smoke.
    checks += 1
    issue = _resolve_citation(
        "s#C1", None, "r.md", {"s": {"C1"}}, {"analysis/evidence/a.evidence.json": {"C1"}}, {}
    )
    if issue:
        failures.append(f"valid qualified citation rejected: {issue}")
    for i, failure in enumerate(failures, 1):
        print(f"FAIL {i}: {failure}")
    print(f"WAVE5-GATES-SELFTEST {checks - len(failures)}/{checks} checks passed")
    return 0 if not failures else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    sp_list = sub.add_parser("list", help="list gates and profiles")
    sp_list.add_argument("--json", action="store_true", help="emit JSON")

    sp_run = sub.add_parser("run", help="run wave-5 gates")
    sp_run.add_argument("--root", default=None, help="repository root (default: two levels above tool)")
    sp_run.add_argument("--profile", default="full", choices=sorted(PROFILES), help="gate profile")
    sp_run.add_argument("--gate", action="append", default=[], help="run only this gate (repeatable)")
    sp_run.add_argument("--json-out", default=None, help="write dgps4.wave5-ci.v1 JSON report")
    sp_run.add_argument("--summary-out", default=None, help="append Markdown summary (e.g. $GITHUB_STEP_SUMMARY)")
    sp_run.add_argument("--verbose", action="store_true", help="verbose progress lines")

    sub.add_parser("selftest", help="run built-in smoke checks")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if not raw:
        raw = ["run"]
    parser = build_parser()
    args = parser.parse_args(raw)
    if args.command == "list":
        return _cmd_list(args.json)
    if args.command == "selftest":
        return selftest()
    if args.command == "run":
        return _cmd_run(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
