#!/usr/bin/env python3
"""Deterministic verifier for the Taming Massage Parlor IL2CPP decompile pipeline.

Dependency-free (Python 3.8+ stdlib). Inspects:
  * exported C# scripts: Dummy fallback / empty / throw-null / invalid-IL /
    ILSpy per-method error comments / key scripts / Letterbox16x9 canary,
  * AssetRipper/Cpp2IL export.log: recovery lines + ILSpy per-method crashes,
  * the taming-decompile workflow + override apply script: pins, guard bug,
    ILSpy 11.3 overlay, and fetch retry/fallback,
  * the workflow guard itself: either the c0f9f1e inline PY_CHECK block or the
    tam03 external scripts/taming/verify_recovered_scripts.py guard, executed
    verbatim against the scripts tree.

It is offline: never downloads game files and never prints script bodies.

Commands:
  audit --export-root <dir> [--log <export.log>] [--strict] [--json-out <file>]
  check-workflow --ci-repo <dir> [--require-overlay] [--require-fetch-retry]
  guard-sim --workflow <taming-decompile.yml> --scripts-root <dir> [--guard-script <py>]
  self-test [--old-scripts-root <dir>] [--old-log <log>] [--json-out <file>]

Exit codes: 0 = pass, 1 = verification failed, 2 = usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

# ---------------------------------------------------------------- constants --
# c0f9f1e inline guard thresholds (kept for regression reporting).
GUARD_MIN_SCRIPTS = 300
GUARD_MIN_REAL = 150
GUARD_MAX_DUMMY = 40
# tam03 owner overlay (ILSpy 11.3) guard defaults: zero Dummy/empty, >=300 real.
FINAL_MIN_TOTAL = 300
FINAL_MAX_DECOMPILE_ERRORS = 10
OLD_GUARD_GREP = "grep -q 'methods successfully decompiled'"
OLD_GUARD_LINE = "if ! grep -q 'methods successfully decompiled' export.log; then"

# Key scripts enforced by the owner's scripts/taming/verify_recovered_scripts.py.
FINAL_KEY_SCRIPTS = [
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
# Extra sample scripts printed by the c0f9f1e inline guard.
C0F9F1E_SAMPLE_SCRIPTS = ["InteractionOptionButton.cs", "PoseChangeTalk.cs"]

# Windows run 52746669712 (Cpp2IL 1.0.9 + stale ILSpy 11.0 fork + old AssetRipper path).
OLD_RUN_EXPECTED = {
    "total_scripts": 331,
    "real_scripts": 34,
    "dummy_scripts": 295,
    "empty_scripts": 2,
    "il_warn_files": 24,
    "throw_null_scripts": 0,
    "method_missing_files": 16,
    "unmanaged_memory_files": 20,
    "ilspy_member_error_comments": 0,
}

IL_WARN_RE = re.compile(r"//\s*IL_[0-9A-Fa-f]+:")
ERROR_NEAR_RE = re.compile(r"/\*Error(?:\s+near\s+IL_[0-9A-Fa-f]+)?")
ERROR_DECOMPILING_RE = re.compile(r"Error decompiling (@[0-9A-Fa-f]+ [^\s)]+)")
ILSPY_MEMBER_ERROR_RE = re.compile(
    r"// ILSpy could not decompile this member: Error decompiling (@[0-9A-Fa-f]+ [^\r\n]+)"
)
CANARY_PATTERNS = [
    re.compile(r"TargetAspect\s*=\s*\(float\)"),
    re.compile(r"\(Letterbox16x9\)\s*TargetAspect"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


# --------------------------------------------------------------- path logic --
def resolve_scripts_root(path: Path) -> Path:
    """Accept a scripts dir, an ExportedProject dir, an export dir or a repo root."""
    candidates = [
        path,
        path / "Assets" / "Scripts",
        path / "ExportedProject" / "Assets" / "Scripts",
        path / "taming" / "ExportedProject" / "Assets" / "Scripts",
        path / "output" / "taming" / "ExportedProject" / "Assets" / "Scripts",
    ]
    for cand in candidates:
        if cand.is_dir() and any(cand.rglob("*.cs")):
            return cand
    if path.is_dir():
        return path
    raise FileNotFoundError(f"scripts root not found: {path}")


# ------------------------------------------------------------- script audit --
def scan_scripts(scripts_root: Path) -> dict:
    scripts_root = resolve_scripts_root(scripts_root)
    files = sorted(scripts_root.rglob("*.cs"))
    rows = []
    digest = hashlib.sha256()
    for p in files:
        raw = p.read_bytes()
        rel = p.relative_to(scripts_root).as_posix()
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha256_bytes(raw).encode("ascii"))
        digest.update(b"\n")
        t = raw.decode("utf-8", errors="replace")
        rows.append(
            {
                "rel": rel,
                "name": p.name,
                "text": t,
                "dummy": "Dummy class" in t,
                "empty": not t.strip(),
                "throw_null": "throw null;" in t,
                "il_warn": bool(IL_WARN_RE.search(t)),
                "il_warn_count": len(IL_WARN_RE.findall(t)),
                "error_marker": "/*Error" in t,
                "error_marker_count": len(ERROR_NEAR_RE.findall(t)),
                "method_missing": "Method not found @" in t,
                "unmanaged_memory": "Unmanaged memory load" in t,
                "indirect_call": "Indirect call" in t,
                "constructor_missing": "Constructor not found" in t,
                "ilspy_member_errors": len(ILSPY_MEMBER_ERROR_RE.findall(t)),
            }
        )

    def names(flag: str) -> list[str]:
        return [r["rel"] for r in rows if r[flag]]

    dummy = names("dummy")
    empty = names("empty")
    real_rows = [r for r in rows if not r["dummy"] and not r["empty"]]
    il_warn = names("il_warn")
    error_marker = names("error_marker")
    throw_null = names("throw_null")
    method_missing = names("method_missing")
    unmanaged = names("unmanaged_memory")
    indirect = names("indirect_call")
    ctor_missing = names("constructor_missing")
    real_clean_rows = [
        r
        for r in real_rows
        if not r["il_warn"]
        and not r["error_marker"]
        and not r["method_missing"]
        and not r["unmanaged_memory"]
        and not r["indirect_call"]
        and not r["constructor_missing"]
        and r["ilspy_member_errors"] == 0
    ]
    total = len(rows)
    real = len(real_rows)
    ilspy_member_errors = sum(r["ilspy_member_errors"] for r in rows)

    # Final overlay guard checks (scripts/taming/verify_recovered_scripts.py).
    key_status = {}
    for key in FINAL_KEY_SCRIPTS:
        matches = [r for r in rows if r["rel"] == key or r["rel"].endswith("/" + key)]
        if not matches:
            key_status[key] = "missing"
        else:
            r = matches[0]
            key_status[key] = "dummy" if r["dummy"] else ("empty" if r["empty"] else "ok")

    canary_hits = []
    letterbox = next((r for r in rows if r["name"] == "Letterbox16x9.cs"), None)
    if letterbox is not None:
        for pat in CANARY_PATTERNS:
            n = len(pat.findall(letterbox["text"]))
            if n:
                canary_hits.append(f"{pat.pattern} x{n}")

    metrics = {
        "scripts_root": str(scripts_root),
        "project_digest_sha256": digest.hexdigest(),
        "total_scripts": total,
        "real_scripts": real,
        "dummy_scripts": len(dummy),
        "empty_scripts": len(empty),
        "throw_null_scripts": len(throw_null),
        "il_warn_files": len(il_warn),
        "il_warn_occurrences": sum(r["il_warn_count"] for r in rows),
        "error_marker_files": len(error_marker),
        "error_marker_occurrences": sum(r["error_marker_count"] for r in rows),
        "method_missing_files": len(method_missing),
        "unmanaged_memory_files": len(unmanaged),
        "indirect_call_files": len(indirect),
        "constructor_missing_files": len(ctor_missing),
        "ilspy_member_error_comments": ilspy_member_errors,
        "real_clean_scripts": len(real_clean_rows),
        "real_with_il_warnings": len([r for r in real_rows if r["il_warn"] or r["error_marker"]]),
        "dummy_ratio_pct": round(100.0 * len(dummy) / total, 2) if total else 0.0,
        "canary_hits": canary_hits,
        "key_scripts": key_status,
    }
    samples = {
        "dummy": dummy[:12],
        "empty": empty[:12],
        "il_warn": il_warn[:30],
        "error_marker": error_marker[:12],
        "method_missing": method_missing[:12],
    }

    # c0f9f1e inline guard thresholds.
    c0f9f1e_checks = {
        "min_total_300": total >= GUARD_MIN_SCRIPTS,
        "min_real_150": real >= GUARD_MIN_REAL,
        "max_dummy_40": len(dummy) <= GUARD_MAX_DUMMY,
    }
    # Owner overlay guard (ILSpy 11.3 + verify_recovered_scripts.py).
    final_checks = {
        "min_total_300": total >= FINAL_MIN_TOTAL,
        "dummy_zero": len(dummy) == 0,
        "empty_zero": len(empty) == 0,
        "min_real_300": real >= FINAL_MIN_TOTAL,
        "key_scripts_ok": all(v == "ok" for v in key_status.values()),
        "canary_absent": not canary_hits,
        "decompile_errors_le_10": ilspy_member_errors <= FINAL_MAX_DECOMPILE_ERRORS,
    }
    strict_checks = {
        "no_throw_null": len(throw_null) == 0,
        "no_error_markers": len(error_marker) == 0,
        "no_method_missing": len(method_missing) == 0,
        "no_invalid_il_warnings": len(il_warn) == 0,
        "no_ilspy_member_errors": ilspy_member_errors == 0,
    }
    return {
        "metrics": metrics,
        "samples": samples,
        "c0f9f1e_guard_checks": c0f9f1e_checks,
        "c0f9f1e_guard_pass": all(c0f9f1e_checks.values()) and not canary_hits,
        # Backwards-compatible alias.
        "workflow_guard_checks": c0f9f1e_checks,
        "workflow_guard_pass": all(c0f9f1e_checks.values()) and not canary_hits,
        "final_guard_checks": final_checks,
        "final_guard_pass": all(final_checks.values()),
        "strict_checks": strict_checks,
        "strict_pass": all(final_checks.values()) and all(strict_checks.values()),
    }


# ------------------------------------------------------------------ log audit --
def audit_log(log_path: Path) -> dict:
    text = read_text(log_path)
    error_methods = list(dict.fromkeys(ERROR_DECOMPILING_RE.findall(text)))
    metrics = {
        "log_path": str(log_path),
        "log_sha256": sha256_file(log_path),
        "bytes": len(text.encode("utf-8", errors="replace")),
        "decompiling_assembly_csharp": len(re.findall(r"Decompiling Assembly-CSharp\b", text)),
        "error_decompiling_occurrences": text.count("Error decompiling @"),
        "error_decompiling_count": len(error_methods),
        "aggregate_exception_count": text.count("AggregateException"),
        "methods_successfully_decompiled_lines": text.count("methods successfully decompiled"),
        "key_function_addresses_found_lines": text.count("Key function addresses found"),
        "skipping_lines": len(re.findall(r"^\S*\s*Skipping .*$", text, re.M)),
        "cpp2il_metadata_initialized": "Initializing Metadata" in text,
        "export_finished": "Finished exporting assets" in text,
        "old_guard_marker_present": "methods successfully decompiled" in text,
    }
    checks = {
        "no_aggregate_exception": metrics["aggregate_exception_count"] == 0,
        "no_error_decompiling": metrics["error_decompiling_count"] == 0,
    }
    return {
        "metrics": metrics,
        "error_methods": error_methods[:12],
        "checks": checks,
        "pass": all(checks.values()),
    }


# --------------------------------------------------------- guard extraction --
def extract_heredoc(workflow_text: str, marker: str) -> str:
    """Extract and dedent a `python3 - <<'MARKER' ... MARKER` heredoc block."""
    pat = re.compile(
        r"python3\s+-\s+<<'?" + re.escape(marker) + r"'?\s*\n(.*?)\n[ \t]*" + re.escape(marker) + r"\b",
        re.S,
    )
    m = pat.search(workflow_text)
    if not m:
        raise ValueError(f"heredoc {marker!r} not found in workflow")
    return textwrap.dedent(m.group(1)) + "\n"


def resolve_guard(workflow_path: Path, guard_script: Path | None = None) -> dict:
    """Return {'kind': 'heredoc'|'script', ...} for the guard used by the workflow."""
    text = read_text(workflow_path)
    if "<<'PY_CHECK'" in text:
        return {"kind": "heredoc", "code": extract_heredoc(text, "PY_CHECK")}
    m = re.search(r"(scripts/taming/verify_recovered_scripts\.py)", text)
    if m:
        candidate = None
        if guard_script is not None:
            candidate = guard_script
        else:
            # workflow lives at <repo>/.github/workflows/taming-decompile.yml
            parents = workflow_path.resolve().parents
            if len(parents) >= 3 and parents[1].name == ".github":
                candidate = parents[2] / m.group(1)
        if candidate is None or not candidate.is_file():
            raise FileNotFoundError(
                f"workflow invokes {m.group(1)} but guard script not found; pass --guard-script"
            )
        return {"kind": "script", "script": str(candidate), "source": read_text(candidate)}
    if "PY_CHECK" in text:
        return {"kind": "heredoc", "code": extract_heredoc(text, "PY_CHECK")}
    raise ValueError("no guard found in workflow")


def run_guard(workflow_path: Path, scripts_root: Path, guard_script: Path | None = None) -> dict:
    """Execute the workflow's guard verbatim against a scripts tree."""
    guard = resolve_guard(workflow_path, guard_script)
    scripts_root = resolve_scripts_root(scripts_root)
    if guard["kind"] == "heredoc":
        with tempfile.TemporaryDirectory(prefix="taming_guard_") as td:
            stage = Path(td) / "output" / "taming" / "ExportedProject" / "Assets" / "Scripts"
            shutil.copytree(scripts_root, stage)
            cmd = [sys.executable, "-c", guard["code"]]
            proc = subprocess.run(cmd, cwd=td, capture_output=True, text=True, timeout=180)
    else:
        proc = subprocess.run(
            [sys.executable, guard["script"], str(scripts_root)],
            capture_output=True,
            text=True,
            timeout=180,
        )
    return {
        "kind": guard["kind"],
        "guard": guard.get("script") or "inline PY_CHECK heredoc",
        "returncode": proc.returncode,
        "pass": proc.returncode == 0,
        "stdout_tail": proc.stdout[-2000:],
        "stderr_tail": proc.stderr[-2000:],
    }


def old_guard_passes(log_text: str) -> bool:
    """Exact predicate of the pre-c0f9f1e workflow guard (grep -q)."""
    return "methods successfully decompiled" in log_text


# -------------------------------------------------------------- workflow check --
def _join_continuations(text: str) -> str:
    return re.sub(r"\\\r?\n[ \t]*", " ", text)


def check_workflow(
    ci_repo: Path,
    require_overlay: bool = False,
    require_fetch_retry: bool = False,
) -> dict:
    wf_path = ci_repo / ".github" / "workflows" / "taming-decompile.yml"
    apply_path = ci_repo / "scripts" / "taming" / "apply_assetripper_overrides.py"
    overrides = ci_repo / "scripts" / "taming" / "assetripper_overrides"
    wf = read_text(wf_path)
    wf_joined = _join_continuations(wf)
    apply_text = read_text(apply_path)
    guard = resolve_guard(wf_path)
    guard_text = guard.get("source") or guard.get("code") or ""
    il2cpp_override = overrides / "AssetRipper.Import" / "Structure" / "Assembly" / "Managers" / "IL2CppManager.cs"
    script_override = overrides / "AssetRipper.Export.PrimaryContent" / "Scripts" / "ScriptExportCollection.cs"

    overlay_apply_script = 'ICSharpCode.Decompiler" Version="11.3' in apply_text
    checks = {
        "workflow_exists": wf_path.is_file(),
        "old_guard_removed": OLD_GUARD_GREP not in wf and OLD_GUARD_LINE not in wf,
        "guard_detected": guard["kind"] in ("heredoc", "script"),
        "new_guard_present": ("Dummy class" in guard_text) and ("IL_" in guard_text)
        and (
            (guard["kind"] == "heredoc" and "real < 150 or len(dummy) > 40" in guard_text)
            or (guard["kind"] == "script" and "verify_recovered_scripts.py" in wf)
        ),
        "guard_rejects_static_field_canary": "TargetAspect" in guard_text,
        "guard_zero_dummy": bool(re.search(r"max[-_]dummy[^\n]*default\s*=\s*0", guard_text))
        if guard["kind"] == "script"
        else False,
        "upstream_commit_pinned": 'ASSETRIPPER_UPSTREAM_COMMIT: "39e7088af8d6078a3a0280f50b15a09fe1a1428a"' in wf,
        "apply_overrides_invoked": "apply_assetripper_overrides.py" in wf,
        "cpp2il_1_0_11_pinned": 'AssetRipper.Cpp2IL.Core" Version="1.0.11"' in apply_text,
        "cil_1_3_2_pinned": 'AssetRipper.CIL" Version="1.3.2"' in apply_text,
        "armv8_override_updated": il2cpp_override.is_file()
        and "NewArmV8InstructionSet" in read_text(il2cpp_override),
        "script_export_override_present": script_override.is_file(),
        "ilspy_11_3_pinned": overlay_apply_script
        and "ILSpyAssemblyResolver.cs" in apply_text
        and "ProjectFileWriter.cs" in apply_text
        and "stale AssetRipper.ICSharpCode.Decompiler package pin remains" in wf,
        "upstream_archive_retry_all_errors": bool(
            re.search(r"curl[^\n]*--retry-all-errors[^\n]*arsrc\.tar\.gz", wf_joined)
            or re.search(r"curl[^\n]*--retry-all-errors[^\n]*codeload\.github\.com/ds5678/AssetRipper", wf_joined)
        ),
        "cli_fetch_retry_with_codeload_fallback": bool(
            re.search(r"for\s+\w+\s+in\s+1\s+2\s+3\s+4\s+5", wf)
            and "codeload.github.com/MeikoMei16/AssetRipper-CLI" in wf
        ),
    }
    overlay_keys = ["guard_zero_dummy", "ilspy_11_3_pinned"]
    fetch_retry_keys = ["upstream_archive_retry_all_errors", "cli_fetch_retry_with_codeload_fallback"]
    optional_keys = overlay_keys + fetch_retry_keys
    required = [k for k in checks if k not in optional_keys]
    if require_overlay:
        required += overlay_keys
    if require_fetch_retry:
        required += fetch_retry_keys
    passed = all(checks[k] for k in required)
    return {
        "ci_repo": str(ci_repo),
        "workflow_path": str(wf_path),
        "workflow_sha256": sha256_file(wf_path) if wf_path.is_file() else None,
        "apply_script_sha256": sha256_file(apply_path) if apply_path.is_file() else None,
        "guard_kind": guard["kind"],
        "guard": guard.get("script") or "inline PY_CHECK heredoc",
        "require_overlay": require_overlay,
        "require_fetch_retry": require_fetch_retry,
        "checks": checks,
        "required": required,
        "optional": [k for k in optional_keys if k not in required],
        "pass": passed,
        "guard_sha256": sha256_bytes(guard_text.encode("utf-8")),
    }


# ------------------------------------------------------------------ self-test --
SPECIAL_FILES = {
    "InteractionOptionButton.cs": "public class InteractionOptionButton : UnityEngine.MonoBehaviour { public void OnClick() { UnityEngine.Debug.Log(1); } }\n",
    "PoseChangeTalk.cs": "public class PoseChangeTalk : UnityEngine.MonoBehaviour { public int pose; }\n",
    "Hstatus1Manager.cs": "public class Hstatus1Manager : UnityEngine.MonoBehaviour { public int value; }\n",
    "Hstatus2Manager.cs": "public class Hstatus2Manager : UnityEngine.MonoBehaviour { public int rows; }\n",
    "DemoShowcase.cs": "public class DemoShowcase : UnityEngine.MonoBehaviour { public void Show() { } }\n",
    "ArinController.cs": "public class ArinController : UnityEngine.MonoBehaviour { public int mood; }\n",
    "DialogueManager.cs": "public class DialogueManager : UnityEngine.MonoBehaviour { public int line; }\n",
    "PlayerData.cs": "public class PlayerData { public int money; }\n",
    "WRMY/Lobby/ChoiceOverlay.cs": "namespace WRMY.Lobby { public class ChoiceOverlay : UnityEngine.MonoBehaviour { } }\n",
    "WRMY/Lobby/MeasureDatabasePage.cs": "namespace WRMY.Lobby { public class MeasureDatabasePage : UnityEngine.MonoBehaviour { } }\n",
    "WRMY/Lobby/MeasureDetailPage.cs": "namespace WRMY.Lobby { public class MeasureDetailPage : UnityEngine.MonoBehaviour { } }\n",
}
LETTERBOX_OK = (
    "public class Letterbox16x9 : UnityEngine.MonoBehaviour { public float TargetAspect = 1f; "
    "public void Boot() { Letterbox16x9 target = this; } }\n"
)
LETTERBOX_CANARY = (
    "public class Letterbox16x9 : UnityEngine.MonoBehaviour { public float TargetAspect = (float)Screen.width; }\n"
)
DUMMY_BODY = (
    "using UnityEngine;\n\npublic class Dummy : MonoBehaviour\n{\n\t/*\n\tDummy class. "
    "This could have happened for several reasons:\n\t*/\n}\n"
)
BAD_IL_BODY = (
    "public class BadIL {\n\t//IL_0010: Expected O, but got F4\n"
    "\tprivate void M() { void x = /*Error near IL_0012: Stack underflow*/; }\n}\n"
)


def _write_fixture(
    root: Path,
    total: int,
    dummy: int,
    empty: int = 0,
    il_warn: int = 0,
    target_aspect: bool = False,
    drop_key: str | None = None,
) -> Path:
    scripts_root = root / "output" / "taming" / "ExportedProject" / "Assets" / "Scripts"
    specials = dict(SPECIAL_FILES)
    specials["Letterbox16x9.cs"] = LETTERBOX_CANARY if target_aspect else LETTERBOX_OK
    if drop_key:
        specials.pop(drop_key, None)
    real = total - dummy - empty
    entries = []
    for rel, body in specials.items():
        entries.append((rel, body))
    idx = 0
    n_specials = len(entries)
    while len(entries) < real + empty + dummy:
        idx += 1
        rel = f"FixtureScript{idx:04d}.cs"
        pos = len(entries)
        if pos >= real + empty:
            body = DUMMY_BODY
        elif pos >= real:
            body = ""
        elif pos - n_specials < il_warn:
            body = BAD_IL_BODY
        else:
            body = f"public class FixtureScript{idx:04d} {{ public int Value = {idx}; }}\n"
        entries.append((rel, body))
    for rel, body in entries:
        dst = scripts_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(body, encoding="utf-8")
    return scripts_root


def self_test(old_scripts: Path | None = None, old_log: Path | None = None) -> dict:
    results = []
    with tempfile.TemporaryDirectory(prefix="taming_selftest_") as td:
        base = Path(td)
        # 1. Synthetic fixed export (ILSpy 11.3 overlay expectation): 0 dummy, 0 empty.
        fixed = _write_fixture(base / "fixed", total=331, dummy=0)
        s_fixed = scan_scripts(fixed)
        results.append(("synthetic_fixed_final_guard_pass", s_fixed["final_guard_pass"] and s_fixed["strict_pass"], s_fixed["metrics"]))
        results.append(("synthetic_fixed_c0f9f1e_guard_pass", s_fixed["c0f9f1e_guard_pass"], s_fixed["c0f9f1e_guard_checks"]))

        # 2. A single Dummy file passes c0f9f1e thresholds but fails the final guard.
        d10 = _write_fixture(base / "dummy10", total=331, dummy=10)
        s_d10 = scan_scripts(d10)
        results.append(("dummy10_passes_c0f9f1e", s_d10["c0f9f1e_guard_pass"], s_d10["c0f9f1e_guard_checks"]))
        results.append(("dummy10_fails_final_guard", not s_d10["final_guard_pass"], s_d10["final_guard_checks"]))

        # 3. Boundary fixtures.
        b299 = _write_fixture(base / "total299", total=299, dummy=0)
        s299 = scan_scripts(b299)
        results.append(("total_299_fails", not s299["final_guard_checks"]["min_total_300"] and not s299["c0f9f1e_guard_checks"]["min_total_300"], s299["metrics"]))
        b149 = _write_fixture(base / "real149", total=331, dummy=0, empty=182)
        s149 = scan_scripts(b149)
        results.append(("real_149_fails", not s149["c0f9f1e_guard_checks"]["min_real_150"] and not s149["final_guard_checks"]["min_real_300"], s149["metrics"]))
        b41 = _write_fixture(base / "dummy41", total=331, dummy=41)
        s41 = scan_scripts(b41)
        results.append(("dummy_41_fails_c0f9f1e", not s41["c0f9f1e_guard_checks"]["max_dummy_40"], s41["c0f9f1e_guard_checks"]))
        bdrop = _write_fixture(base / "dropkey", total=331, dummy=0, drop_key="WRMY/Lobby/ChoiceOverlay.cs")
        sdrop = scan_scripts(bdrop)
        results.append(("missing_key_script_fails", not sdrop["final_guard_pass"] and sdrop["metrics"]["key_scripts"]["WRMY/Lobby/ChoiceOverlay.cs"] == "missing", sdrop["metrics"]["key_scripts"]))
        bcan = _write_fixture(base / "canary", total=331, dummy=0, target_aspect=True)
        scan_ = scan_scripts(bcan)
        results.append(("canary_fails", not scan_["final_guard_pass"] and not scan_["c0f9f1e_guard_pass"], scan_["metrics"]["canary_hits"]))
        bil = _write_fixture(base / "ilwarn", total=331, dummy=0, il_warn=3)
        sil = scan_scripts(bil)
        results.append(("il_warnings_fail_strict_only", not sil["strict_pass"] and sil["final_guard_pass"], sil["metrics"]))

        # 4. Old guard bug predicate.
        results.append(("old_guard_rejects_1_0_9_log", old_guard_passes("Cpp2IL : Initialized Metadata in 900ms\n") is False, {}))
        results.append(("old_guard_rejects_1_0_11_build_log", old_guard_passes("Cpp2IL : Finding key function addresses...\n") is False, {}))
        results.append(("old_guard_accepts_dooutput_line_only", old_guard_passes("Cpp2IL : methods successfully decompiled\n") is True, {}))

        # 5. Log audit fixtures.
        clean_log = base / "clean.log"
        clean_log.write_text(
            "Cpp2IL : Initializing Metadata...\n"
            "Cpp2IL : Key function addresses found: 0x181F9F350 in 123ms\n"
            "Export : Decompiling Assembly-CSharp\n"
            "Export : Finished exporting assets\n",
            encoding="utf-8",
        )
        lit = audit_log(clean_log)
        results.append(("clean_log_passes", lit["pass"] and lit["metrics"]["key_function_addresses_found_lines"] == 1, lit["metrics"]))
        bad_log = base / "bad.log"
        bad_log.write_text(
            "Export : Decompiling Assembly-CSharp\n"
            "System.AggregateException: One or more errors occurred.\n"
            "Error decompiling @06000171 Hstatus2Manager.CollectRows\n",
            encoding="utf-8",
        )
        bit = audit_log(bad_log)
        results.append(("crash_log_fails", not bit["pass"] and bit["metrics"]["error_decompiling_count"] == 1, bit["metrics"]))

        # 6. Real old artifact regression (run 52746669712).
        if old_scripts is not None:
            old_scan = scan_scripts(old_scripts)
            ok = all(old_scan["metrics"][k] == v for k, v in OLD_RUN_EXPECTED.items())
            results.append(("old_artifact_52746669712_counts_match", ok, old_scan["metrics"]))
            results.append(("old_artifact_fails_c0f9f1e_and_final_guard", not old_scan["c0f9f1e_guard_pass"] and not old_scan["final_guard_pass"], old_scan["c0f9f1e_guard_checks"]))
            results.append(("old_artifact_canary_present", len(old_scan["metrics"]["canary_hits"]) >= 1, old_scan["metrics"]["canary_hits"]))
        if old_log is not None:
            old_log_audit = audit_log(old_log)
            ok = (
                old_log_audit["metrics"]["error_decompiling_count"] == 2
                and old_log_audit["metrics"]["error_decompiling_occurrences"] == 4
                and old_log_audit["metrics"]["aggregate_exception_count"] == 1
                and old_log_audit["metrics"]["methods_successfully_decompiled_lines"] == 0
                and old_log_audit["metrics"]["key_function_addresses_found_lines"] == 0
                and old_guard_passes(read_text(old_log)) is False
            )
            results.append(("old_artifact_log_matches_root_cause", ok, old_log_audit["metrics"]))

    failed = [name for name, ok, _ in results if not ok]
    return {
        "results": [{"name": n, "pass": bool(ok), "detail": d} for n, ok, d in results],
        "failed": failed,
        "pass": not failed,
    }


# ---------------------------------------------------------------------- main --
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_audit = sub.add_parser("audit", help="audit an exported Scripts tree and optional export.log")
    p_audit.add_argument("--export-root", required=True, type=Path)
    p_audit.add_argument("--log", type=Path)
    p_audit.add_argument("--strict", action="store_true")
    p_audit.add_argument("--legacy-thresholds", action="store_true", help="use c0f9f1e thresholds (dummy<=40 real>=150)")
    p_audit.add_argument("--require-kfa", action="store_true")
    p_audit.add_argument("--json-out", type=Path)

    p_wf = sub.add_parser("check-workflow", help="validate workflow + override pins/guard/fetch robustness")
    p_wf.add_argument("--ci-repo", required=True, type=Path)
    p_wf.add_argument("--require-overlay", action="store_true", help="require ILSpy 11.3 overlay + zero-Dummy guard")
    p_wf.add_argument("--require-fetch-retry", action="store_true")
    p_wf.add_argument("--json-out", type=Path)

    p_gs = sub.add_parser("guard-sim", help="run the workflow guard verbatim")
    p_gs.add_argument("--workflow", required=True, type=Path)
    p_gs.add_argument("--scripts-root", required=True, type=Path)
    p_gs.add_argument("--guard-script", type=Path)
    p_gs.add_argument("--json-out", type=Path)

    p_st = sub.add_parser("self-test", help="run synthetic fixture self-tests (+ optional real old artifact)")
    p_st.add_argument("--old-scripts-root", type=Path)
    p_st.add_argument("--old-log", type=Path)
    p_st.add_argument("--json-out", type=Path)

    args = ap.parse_args(argv)
    try:
        if args.cmd == "audit":
            out = {"scripts": scan_scripts(args.export_root)}
            if args.legacy_thresholds:
                passed = out["scripts"]["c0f9f1e_guard_pass"]
            elif args.strict:
                passed = out["scripts"]["strict_pass"]
            else:
                passed = out["scripts"]["final_guard_pass"]
            if args.log is not None:
                out["log"] = audit_log(args.log)
                passed = passed and out["log"]["pass"]
                if args.require_kfa and out["log"]["metrics"]["key_function_addresses_found_lines"] == 0:
                    out["log"]["checks"]["key_function_addresses_present"] = False
                    out["log"]["pass"] = False
                    passed = False
            out["strict"] = bool(args.strict)
            out["legacy_thresholds"] = bool(args.legacy_thresholds)
            out["pass"] = bool(passed)
            if args.json_out:
                args.json_out.parent.mkdir(parents=True, exist_ok=True)
                args.json_out.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            m = out["scripts"]["metrics"]
            print(
                f"scripts: total={m['total_scripts']} real={m['real_scripts']} dummy={m['dummy_scripts']} "
                f"empty={m['empty_scripts']} il_warn={m['il_warn_files']} throw_null={m['throw_null_scripts']} "
                f"error_markers={m['error_marker_files']} ilspy_member_errors={m['ilspy_member_error_comments']} "
                f"clean={m['real_clean_scripts']}"
            )
            print(
                f"c0f9f1e_guard={'PASS' if out['scripts']['c0f9f1e_guard_pass'] else 'FAIL'} "
                f"final_guard={'PASS' if out['scripts']['final_guard_pass'] else 'FAIL'} "
                f"strict={'PASS' if out['scripts']['strict_pass'] else 'FAIL'}"
            )
            if "log" in out:
                lm = out["log"]["metrics"]
                print(
                    f"log: errors={lm['error_decompiling_count']} aggregate={lm['aggregate_exception_count']} "
                    f"kfa={lm['key_function_addresses_found_lines']} "
                    f"methods_successfully_decompiled={lm['methods_successfully_decompiled_lines']} "
                    f"log_pass={'PASS' if out['log']['pass'] else 'FAIL'}"
                )
            print(f"RESULT: {'PASS' if out['pass'] else 'FAIL'}")
            return 0 if out["pass"] else 1

        if args.cmd == "check-workflow":
            out = check_workflow(
                args.ci_repo,
                require_overlay=args.require_overlay,
                require_fetch_retry=args.require_fetch_retry,
            )
            if args.json_out:
                args.json_out.parent.mkdir(parents=True, exist_ok=True)
                args.json_out.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            for k, v in out["checks"].items():
                tag = "PASS" if v else ("FAIL" if k in out["required"] else "optional-FAIL")
                print(f"{tag} {k}")
            print(f"RESULT: {'PASS' if out['pass'] else 'FAIL'}")
            return 0 if out["pass"] else 1

        if args.cmd == "guard-sim":
            out = run_guard(args.workflow, args.scripts_root, args.guard_script)
            if args.json_out:
                args.json_out.parent.mkdir(parents=True, exist_ok=True)
                args.json_out.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            if out["kind"] == "heredoc":
                stdout_tail = out["stdout_tail"].rstrip()
                if stdout_tail:
                    print(stdout_tail[-600:])
            else:
                lines = out["stdout_tail"].rstrip().splitlines()
                print("\n".join(lines[-14:]))
            if out["stderr_tail"].strip():
                print(out["stderr_tail"].rstrip(), file=sys.stderr)
            print(f"RESULT: {'PASS' if out['pass'] else 'FAIL'} (kind={out['kind']} rc={out['returncode']})")
            return 0 if out["pass"] else 1

        if args.cmd == "self-test":
            out = self_test(args.old_scripts_root, args.old_log)
            if args.json_out:
                args.json_out.parent.mkdir(parents=True, exist_ok=True)
                args.json_out.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            for r in out["results"]:
                print(f"{'PASS' if r['pass'] else 'FAIL'} {r['name']}")
            print(f"RESULT: {'PASS' if out['pass'] else 'FAIL'} ({len(out['results'])} checks)")
            return 0 if out["pass"] else 1
    except (FileNotFoundError, ValueError, subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
