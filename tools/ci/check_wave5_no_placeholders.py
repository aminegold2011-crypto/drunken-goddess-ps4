#!/usr/bin/env python3
"""Wave-5 no-placeholder / no-clean-room-stub compliance gate.

Scans the repository source tree for the specific wave 1-4 placeholder
artifacts that docs/ps4/real_port_plan.md section 0 requires wave 5 to remove:

  * hashed placeholder UI blocks in the screen renderer,
  * the embedded 5x7 bitmap fallback font used by ship UI paths,
  * DG_VIDEO_ENABLE_FFMPEG defaulting OFF,
  * the black-frame service shell in src/main.cpp / src/ps4_app,
  * the PS4 entry not selecting the real GNM backend.

Additional warning rules track remaining host/stub fallbacks (decode stub
class, GNM/Vulkan stub prototypes, window_ps4 boundary stub, placeholder demo
replay scenario, unresolved gameplay rule hooks).

This is a deterministic, offline, source-tree compliance gate. It proves only
that forbidden placeholder source markers are present/absent; it is not
console hardware evidence and does not replace the 12-gate device sign-off.

Exit codes:
  0  PASS  - no blocker findings (warnings allowed unless --strict)
  1  FAIL  - at least one blocker finding (or any warning under --strict)
  2  usage / root error

Usage:
  python tools/ci/check_wave5_no_placeholders.py
  python tools/ci/check_wave5_no_placeholders.py --strict
  python tools/ci/check_wave5_no_placeholders.py --json
  python tools/ci/check_wave5_no_placeholders.py --json-out analysis/ps4/wave5_no_placeholder_gate.json
  python tools/ci/check_wave5_no_placeholders.py --list-rules
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "dgps4.no-placeholder-audit/1"
TOOL = "check_wave5_no_placeholders.py"

DEFAULT_EXCLUDES = ("tests", "test", "demo")


@dataclass(frozen=True)
class RequireRule:
    globs: Tuple[str, ...]
    pattern: str


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str  # "blocker" or "warning"
    remediation: str
    globs: Tuple[str, ...] = ()
    patterns: Tuple[str, ...] = ()
    file_globs: Tuple[str, ...] = ()
    exclude_parts: Tuple[str, ...] = DEFAULT_EXCLUDES
    require: Tuple[RequireRule, ...] = ()


RULES: Tuple[Rule, ...] = (
    Rule(
        id="W5-UI-PLACEHOLDER-BLOCKS",
        title="hashed placeholder UI brush blocks in ship UI renderer",
        severity="blocker",
        remediation=(
            "p18/p22: render decoded UI layouts/textures/atlases through the "
            "real asset/GNM path instead of placeholder blocks"
        ),
        globs=("src/ui/**/*.h", "src/ui/**/*.hpp", "src/ui/**/*.cpp"),
        patterns=(
            r"\bplaceholder_color\b",
            r"\bplaceholder_quads\b",
            r"\bplaceholder_min\b",
            r"\bplaceholder_max\b",
            r"\bplaceholder_alpha\b",
            r"\bwas_placeholder\b",
        ),
    ),
    Rule(
        id="W5-UI-5X7-FALLBACK",
        title="embedded 5x7 bitmap fallback glyphs in ship UI paths",
        severity="blocker",
        remediation=(
            "p18/p22/p35: use the real x13 glyph atlas / font stack on device; "
            "remove the embedded 5x7 fallback from ship UI rendering"
        ),
        globs=("src/ui/**/*.h", "src/ui/**/*.hpp", "src/ui/**/*.cpp"),
        patterns=(
            r"bitmap_fallback_font",
            r"bitmap_fallback_count",
            r"\bvia_bitmap\b",
            r"\b5x7\b",
            r"5\u00d77",
            r"embedded 5x7",
        ),
        file_globs=("src/ui/bitmap_fallback_font.*",),
    ),
    Rule(
        id="W5-VIDEO-FFMPEG-DEFAULT-OFF",
        title="DG_VIDEO_ENABLE_FFMPEG defaults to OFF",
        severity="blocker",
        remediation=(
            "p25/p28: build the real PS4 decode path with DG_VIDEO_ENABLE_FFMPEG "
            "enabled by default for PS4 release builds"
        ),
        globs=(
            "src/video/CMakeLists.txt",
            "src/ps4_app/CMakeLists.txt",
            "CMakeLists.txt",
            "scripts/ps4/ci/build-ps4-runtime.sh",
            "scripts/ps4/ci/build-ps4-full-package.sh",
        ),
        patterns=(
            r"(?s)option\s*\(\s*DG_VIDEO_ENABLE_FFMPEG\s+\"[^\"]*\"\s+OFF\s*\)",
            r"DG_VIDEO_ENABLE_FFMPEG\s*=\s*OFF",
            r"-DDG_VIDEO_ENABLE_FFMPEG=OFF",
        ),
        exclude_parts=(),
    ),
    Rule(
        id="W5-PS4-BLACKFRAME-SHELL",
        title="black-frame service shell on the PS4/host entry path",
        severity="blocker",
        remediation=(
            "p28: replace the service shell with the real boot/title/game-loop "
            "runtime (no black-frame step, no skeleton-only main)"
        ),
        globs=(
            "src/main.cpp",
            "src/ps4_app/**/*.cpp",
            "src/ps4_app/**/*.h",
            "src/ps4_app/**/*.hpp",
        ),
        patterns=(
            r"runtime skeleton ready \(no game content loaded\)",
            r"beginFrame\(\s*dg::render::Color::black\(\)",
        ),
        exclude_parts=DEFAULT_EXCLUDES,
    ),
    Rule(
        id="W5-PS4-GNM-WIRED",
        title="PS4 runtime entry selects the real GNM backend",
        severity="blocker",
        remediation=(
            "p21/p28: select BackendKind::Ps4Gcm (OpenGNM) in the PS4 runtime "
            "ports instead of Software/Null"
        ),
        require=(
            RequireRule(
                globs=("src/ps4_app/ps4_runtime_ports.cpp",),
                pattern=r"BackendKind::Ps4Gcm",
            ),
        ),
    ),
    Rule(
        id="W5-VIDEO-DECODE-STUB-FALLBACK",
        title="PS4 decode hook stub/unavailable backend classes remain",
        severity="warning",
        remediation=(
            "p25/p28: confirm the PS4 release build resolves the real FFmpeg/"
            "VideoOut decode path and keep stubs only for host unit tests"
        ),
        globs=("src/video/**/*.cpp", "src/video/**/*.h", "src/video/**/*.hpp"),
        patterns=(
            r"ps4-decode-hook-stub",
            r"\bPs4DecodeHookStub\b",
            r"ps4-decode-hook-unavailable",
        ),
    ),
    Rule(
        id="W5-RENDER-STUB-PROTOTYPES",
        title="host stub renderer prototypes remain under src/render/ps4",
        severity="warning",
        remediation=(
            "p21: confirm the PS4 build links the real GNM device backend and "
            "stub prototypes are not selected on device"
        ),
        globs=("src/render/ps4/**/*.cpp", "src/render/ps4/**/*.h"),
        patterns=(
            r"\bGnmStubRenderer\b",
            r"\bVulkanStubRenderer\b",
        ),
    ),
    Rule(
        id="W5-PLATFORM-WINDOW-STUB",
        title="window_ps4.cpp boundary stub and TODO markers remain",
        severity="warning",
        remediation=(
            "p27/p28: confirm video pacing and quit/pad events are wired through "
            "the real VideoOut/input path or document the accepted boundary"
        ),
        globs=("src/platform/window_ps4.cpp",),
        patterns=(
            r"intentionally still a boundary stub",
            r"TODO\(c06/d04\)",
            r"TODO\(c07/d07\)",
        ),
        exclude_parts=(),
    ),
    Rule(
        id="W5-REPLAY-PLACEHOLDER-DEMO",
        title="placeholder_demo replay scenario still in replay module/goldens",
        severity="warning",
        remediation=(
            "p20/p14: add real golden input traces for boot/bar/search/result/"
            "save and retire placeholder-only parity evidence"
        ),
        globs=(
            "src/replay/**/*.cpp",
            "src/replay/**/*.h",
            "src/replay/**/*.hpp",
            "tests/replay/**/*.json",
        ),
        patterns=(r"placeholder_demo",),
    ),
    Rule(
        id="W5-GAMEPLAY-UNRESOLVED-HOOKS",
        title="unresolved gameplay mechanics still assigned at runtime",
        severity="warning",
        remediation=(
            "p04/p05/p07/p16: replace unresolved rule hooks with recovered "
            "original-exe logic or record an explicit documented blocker"
        ),
        globs=("src/gameplay/**/*.cpp", "src/gameplay/**/*.h"),
        patterns=(
            r"result\.unresolved_id\s*=",
            r"\*unresolved_id\s*=",
        ),
    ),
)


@dataclass
class Finding:
    rule: str
    severity: str
    path: str
    line: int
    excerpt: str
    pattern: str


@dataclass
class ScanResult:
    root: Path
    findings: List[Finding] = field(default_factory=list)
    files_scanned: int = 0
    per_rule: Dict[str, int] = field(default_factory=dict)

    def by_severity(self, severity: str) -> List[Finding]:
        return [f for f in self.findings if f.severity == severity]


def _is_excluded(rel: Path, exclude_parts: Sequence[str]) -> bool:
    for part in rel.parts[:-1]:
        if part in exclude_parts:
            return True
    name = rel.name.lower()
    if name.endswith("_test.cpp") or name.startswith("test_"):
        return True
    return False


def _iter_glob(root: Path, pattern: str) -> List[Path]:
    seen: Dict[str, Path] = {}
    for path in root.glob(pattern):
        if path.is_file():
            seen[path.relative_to(root).as_posix()] = path
    return [seen[key] for key in sorted(seen)]


def _excerpt(line_text: str, limit: int = 160) -> str:
    text = " ".join(line_text.strip().split())
    if len(text) > limit:
        text = text[: limit - 3] + "..."
    return text


def _line_at(text: str, offset: int) -> Tuple[int, str]:
    line_no = text.count("\n", 0, offset) + 1
    start = text.rfind("\n", 0, offset) + 1
    end = text.find("\n", offset)
    if end < 0:
        end = len(text)
    return line_no, text[start:end]


def scan(root: Path) -> ScanResult:
    result = ScanResult(root=root)
    for rule in RULES:
        result.per_rule[rule.id] = 0
        seen_lines: set[Tuple[str, int]] = set()
        scanned_paths: set[str] = set()
        finding_paths: set[str] = set()

        for glob in rule.globs:
            for path in _iter_glob(root, glob):
                rel = path.relative_to(root)
                if _is_excluded(rel, rule.exclude_parts):
                    continue
                rel_posix = rel.as_posix()
                if rel_posix in scanned_paths:
                    continue
                scanned_paths.add(rel_posix)
                result.files_scanned += 1
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for pattern in rule.patterns:
                    try:
                        regex = re.compile(pattern)
                    except re.error as exc:  # pragma: no cover - rule bug guard
                        raise ValueError(f"{rule.id}: invalid pattern {pattern!r}: {exc}")
                    for match in regex.finditer(text):
                        line_no, line_text = _line_at(text, match.start())
                        key = (rel_posix, line_no)
                        if key in seen_lines:
                            continue
                        seen_lines.add(key)
                        if not line_text:
                            split_lines = text.splitlines()
                            if 1 <= line_no <= len(split_lines):
                                line_text = split_lines[line_no - 1]
                        result.findings.append(
                            Finding(
                                rule=rule.id,
                                severity=rule.severity,
                                path=rel_posix,
                                line=line_no,
                                excerpt=_excerpt(line_text),
                                pattern=pattern,
                            )
                        )
                        result.per_rule[rule.id] += 1
                        finding_paths.add(rel_posix)

        for glob in rule.file_globs:
            for path in _iter_glob(root, glob):
                rel = path.relative_to(root)
                rel_posix = rel.as_posix()
                if rel_posix not in scanned_paths:
                    scanned_paths.add(rel_posix)
                    result.files_scanned += 1
                if rel_posix in finding_paths:
                    continue
                result.findings.append(
                    Finding(
                        rule=rule.id,
                        severity=rule.severity,
                        path=rel_posix,
                        line=1,
                        excerpt="(forbidden placeholder file present)",
                        pattern=f"file:{glob}",
                    )
                )
                result.per_rule[rule.id] += 1
                finding_paths.add(rel_posix)

        for req in rule.require:
            files: List[Path] = []
            for glob in req.globs:
                for path in _iter_glob(root, glob):
                    rel = path.relative_to(root)
                    if not _is_excluded(rel, rule.exclude_parts):
                        files.append(path)
            regex = re.compile(req.pattern)
            found = False
            for path in files:
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if regex.search(text):
                    found = True
                    break
            if not found:
                if files:
                    rel_path = files[0].relative_to(root).as_posix()
                    line_no = 1
                else:
                    rel_path = req.globs[0]
                    line_no = 1
                result.findings.append(
                    Finding(
                        rule=rule.id,
                        severity=rule.severity,
                        path=rel_path,
                        line=line_no,
                        excerpt=f"required wave-5 marker missing: {req.pattern}",
                        pattern=f"require:{req.pattern}",
                    )
                )
                result.per_rule[rule.id] += 1

    order = {rule.id: index for index, rule in enumerate(RULES)}
    result.findings.sort(
        key=lambda f: (order.get(f.rule, 1_000), f.path, f.line, f.pattern)
    )
    return result


def build_report(result: ScanResult, strict: bool = False) -> Dict[str, Any]:
    blockers = len(result.by_severity("blocker"))
    warnings = len(result.by_severity("warning"))
    failed = blockers > 0 or (strict and warnings > 0)
    rules_payload = []
    for rule in RULES:
        rules_payload.append(
            {
                "id": rule.id,
                "title": rule.title,
                "severity": rule.severity,
                "remediation": rule.remediation,
                "finding_count": result.per_rule.get(rule.id, 0),
            }
        )
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "summary": {
            "strict": strict,
            "status": "FAIL" if failed else "PASS",
            "rules": len(RULES),
            "rules_triggered": sum(1 for r in RULES if result.per_rule.get(r.id, 0) > 0),
            "blockers": blockers,
            "warnings": warnings,
            "findings": len(result.findings),
            "files_scanned": result.files_scanned,
        },
        "rules": rules_payload,
        "findings": [
            {
                "rule": f.rule,
                "severity": f.severity,
                "path": f.path,
                "line": f.line,
                "excerpt": f.excerpt,
                "pattern": f.pattern,
            }
            for f in result.findings
        ],
    }


def render_text(report: Dict[str, Any], max_findings: int = 12) -> str:
    lines: List[str] = []
    lines.append(f"Wave-5 no-placeholder gate ({SCHEMA})")
    rules = report["rules"]
    rule_by_id = {r["id"]: r for r in rules}
    findings_by_rule: Dict[str, List[Dict[str, Any]]] = {}
    for finding in report["findings"]:
        findings_by_rule.setdefault(finding["rule"], []).append(finding)
    for rule in rules:
        rid = rule["id"]
        count = rule["finding_count"]
        if count == 0:
            lines.append(f"[OK]   {rid} ({rule['severity']}): 0 findings")
            continue
        lines.append(
            f"[FAIL] {rid} ({rule['severity']}): {count} finding(s) - {rule['title']}"
        )
        lines.append(f"       remediation: {rule['remediation']}")
        for finding in findings_by_rule.get(rid, [])[:max_findings]:
            lines.append(
                f"       - {finding['path']}:{finding['line']}: {finding['excerpt']}"
            )
        remaining = count - max_findings
        if remaining > 0:
            lines.append(f"       ... {remaining} more (use --json for full list)")
    summary = report["summary"]
    lines.append(
        "Summary: status={status} blockers={blockers} warnings={warnings} "
        "findings={findings} rules_triggered={rules_triggered}/{rules} "
        "files_scanned={files_scanned} strict={strict}".format(**summary)
    )
    if summary["status"] == "PASS":
        lines.append("RESULT: PASS (no wave-5 placeholder blockers)")
    else:
        lines.append("RESULT: FAIL (wave-5 placeholder blockers remain)")
    return "\n".join(lines)


def list_rules_text() -> str:
    lines = [f"{rule.id}\t{rule.severity}\t{rule.title}" for rule in RULES]
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root",
        default=None,
        help="repository root (default: two levels above this script)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="treat warning findings as failures",
    )
    parser.add_argument("--json", action="store_true", help="print JSON report to stdout")
    parser.add_argument("--json-out", default=None, help="write JSON report to this path")
    parser.add_argument(
        "--max-findings",
        type=int,
        default=12,
        help="max findings shown per rule in text output (default: 12)",
    )
    parser.add_argument("--list-rules", action="store_true", help="list rules and exit")
    args = parser.parse_args(argv)

    if args.list_rules:
        print(list_rules_text())
        return 0

    root = (
        Path(args.root).resolve()
        if args.root
        else Path(__file__).resolve().parents[2]
    )
    if not root.is_dir():
        print(f"ERROR: root directory does not exist: {root}", file=sys.stderr)
        return 2

    result = scan(root)
    report = build_report(result, strict=args.strict)

    if args.json_out:
        out_path = Path(args.json_out)
        if not out_path.is_absolute():
            out_path = root / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(
            (json.dumps(report, indent=2, sort_keys=False) + "\n").encode("utf-8")
        )

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=False))
    else:
        print(render_text(report, max_findings=max(args.max_findings, 0)))

    return 0 if report["summary"]["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
