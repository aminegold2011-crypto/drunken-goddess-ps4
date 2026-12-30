#!/usr/bin/env python3
"""Verify AssetRipper/Cpp2IL/ILSpy recovered scripts for the Taming export.

Usage:
    python3 scripts/taming/verify_recovered_scripts.py [scripts_dir]

Default scripts_dir: output/taming/ExportedProject/Assets/Scripts

This replaces the old inline guard that only counted `throw null;` and trusted
`grep 'methods successfully decompiled'` (a line Cpp2IL never writes). It
detects the exact failure modes observed in CI run 52746669712:

  * whole-assembly ILSpy abort -> 'Dummy class' placeholders and empty files
    (old output: 295 Dummy + 2 empty out of 331 scripts);
  * ILSpy per-method error recovery comments
    ('// ILSpy could not decompile this member: Error decompiling @...');
  * Cpp2IL 1.0.9 static-field-with-constant-sibling mix-up on Letterbox16x9.cs
    ('TargetAspect = (float)...' / '(Letterbox16x9)TargetAspect');
  * key scripts missing, empty, or Dummy;
  * Cpp2IL IL-quality counters (ILSpy //IL_ warnings, 'Method not found @',
    'Unmanaged memory load:' placeholders) are reported for tracking.

Exit status is 0 only when every hard invariant passes.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DUMMY_MARKER = "Dummy class"
DECOMPILE_ERROR_RE = re.compile(
    r"// ILSpy could not decompile this member: Error decompiling @([0-9A-Fa-f]+) ([^\r\n]+?): ([^\r\n]+)"
)

# Scripts that must always exist as real recovered code (suffix match on the
# POSIX-style path relative to the Scripts root).
KEY_SCRIPTS = [
    "Hstatus1Manager.cs",
    "Hstatus2Manager.cs",
    "DemoShowcase.cs",
    "Letterbox16x9.cs",
    "WRMY/Lobby/ChoiceOverlay.cs",
    "WRMY/Lobby/MeasureDatabasePage.cs",
    "WRMY/Lobby/MeasureDetailPage.cs",
    "ArinController.cs",
    "DialogueManager.cs",
    "PlayerData.cs",
]

# Cpp2IL 1.0.9 static-field resolution canary. Boot() in the original game
# assigns the singleton field, not the const TargetAspect.
CANARY_PATTERNS = [
    (re.compile(r"TargetAspect\s*=\s*\(float\)"), "TargetAspect = (float)..."),
    (re.compile(r"\(Letterbox16x9\)\s*TargetAspect"), "(Letterbox16x9)TargetAspect"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "scripts_dir",
        nargs="?",
        default="output/taming/ExportedProject/Assets/Scripts",
        help="ExportedProject/Assets/Scripts directory",
    )
    parser.add_argument("--min-total", type=int, default=300)
    parser.add_argument("--max-dummy", type=int, default=0)
    parser.add_argument("--max-empty", type=int, default=0)
    parser.add_argument("--max-decompile-errors", type=int, default=10)
    args = parser.parse_args()

    root = Path(args.scripts_dir)
    if not root.is_dir():
        print(f"ERROR: scripts directory not found: {root}", file=sys.stderr)
        return 2

    files = sorted(root.rglob("*.cs"))
    texts: dict[Path, str] = {}
    for path in files:
        try:
            texts[path] = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"ERROR: cannot read {path}: {exc}", file=sys.stderr)
            return 2

    dummy = [p for p, t in texts.items() if DUMMY_MARKER in t]
    empty = [p for p, t in texts.items() if not t.strip()]
    throw_null = [p for p, t in texts.items() if "throw null;" in t]
    il_warn = {p: len(re.findall(r"//\s*IL_[0-9A-Fa-f]+:", t)) for p, t in texts.items()}
    il_warn = {p: n for p, n in il_warn.items() if n}
    method_missing = {p: t.count("Method not found @") for p, t in texts.items()}
    method_missing = {p: n for p, n in method_missing.items() if n}
    unmanaged_load = {p: t.count("Unmanaged memory load:") for p, t in texts.items()}
    unmanaged_load = {p: n for p, n in unmanaged_load.items() if n}
    indirect_jump = {p: t.count("Indirect jump:") for p, t in texts.items()}
    indirect_jump = {p: n for p, n in indirect_jump.items() if n}

    decompile_errors = []
    for path, text in texts.items():
        for match in DECOMPILE_ERROR_RE.finditer(text):
            decompile_errors.append(
                (
                    path.relative_to(root).as_posix(),
                    match.group(1),
                    match.group(2).strip(),
                    match.group(3).strip(),
                )
            )

    total = len(files)
    real = total - len(dummy) - len(empty)

    print(
        "IL recovery script check: "
        f"total={total} real={real} dummy={len(dummy)} empty={len(empty)} "
        f"throw_null={len(throw_null)} "
        f"il_warn_files={len(il_warn)} il_warn_lines={sum(il_warn.values())} "
        f"method_missing_files={len(method_missing)} method_missing_lines={sum(method_missing.values())} "
        f"unmanaged_load_files={len(unmanaged_load)} unmanaged_load_lines={sum(unmanaged_load.values())} "
        f"indirect_jump_files={len(indirect_jump)} "
        f"decompile_errors={len(decompile_errors)}"
    )
    print("dummy sample:", [p.relative_to(root).as_posix() for p in dummy[:12]])
    print("empty:", [p.relative_to(root).as_posix() for p in empty[:12]])
    if decompile_errors:
        print("decompile error methods:")
        for rel, token, method, message in decompile_errors[:20]:
            print(f"  {rel}: @{token} {method}: {message}")
        if len(decompile_errors) > 20:
            print(f"  ... and {len(decompile_errors) - 20} more")

    failures: list[str] = []
    if total < args.min_total:
        failures.append(f"expected >={args.min_total} scripts, found {total}")
    if len(dummy) > args.max_dummy:
        failures.append(
            f"whole-assembly decompile fallback detected: {len(dummy)} Dummy class files (max {args.max_dummy})"
        )
    if len(empty) > args.max_empty:
        failures.append(f"{len(empty)} empty script files (max {args.max_empty})")
    if real < args.min_total:
        failures.append(f"only {real} real scripts (need >={args.min_total})")
    if len(decompile_errors) > args.max_decompile_errors:
        failures.append(
            f"{len(decompile_errors)} ILSpy per-method decompile errors (max {args.max_decompile_errors})"
        )

    # Key scripts must exist and be real code.
    by_suffix = {p.relative_to(root).as_posix(): p for p in files}
    for key in KEY_SCRIPTS:
        matches = [p for rel, p in by_suffix.items() if rel == key or rel.endswith("/" + key)]
        if not matches:
            failures.append(f"missing key script: {key}")
            continue
        path = matches[0]
        text = texts[path]
        if DUMMY_MARKER in text:
            failures.append(f"key script is Dummy class fallback: {key}")
        elif not text.strip():
            failures.append(f"key script is empty: {key}")
        else:
            print(f"key script OK: {key} bytes={len(text.encode('utf-8'))}")

    # Cpp2IL static-field canary.
    letterbox = next(
        (p for p in files if p.name == "Letterbox16x9.cs"),
        None,
    )
    canary_hits: list[str] = []
    if letterbox is not None:
        lb_text = texts[letterbox]
        for pattern, label in CANARY_PATTERNS:
            count = len(pattern.findall(lb_text))
            if count:
                canary_hits.append(f"{label} x{count}")
    if canary_hits:
        failures.append(
            "Cpp2IL static-field canary present in Letterbox16x9.cs: " + ", ".join(canary_hits)
        )
    else:
        print("Cpp2IL Letterbox16x9 static-field canary: absent")

    if failures:
        print("VERDICT: FAIL")
        for failure in failures:
            print("  - " + failure)
        return 1

    print("VERDICT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
