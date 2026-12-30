#!/usr/bin/env python3
"""Validate a taming-ios.yml patch against a baseline workflow file.

Applies the unified diff in a temporary directory, parses the resulting YAML,
runs `bash -n` on every `run:` block and asserts the H1/H3 hardening markers
are present.

Usage:
  verify_workflow_patch.py --repo C:/taming/ci-repo \
      --patch taming/ci/taming-ios-workflow.diff --json-out result.json

  # Owner-branch addendum (baseline is an extracted owner workflow file):
  verify_workflow_patch.py --base-file owner-taming-ios.yml \
      --patch taming/ci/taming-ios-owner-addendum.diff

Exit codes: 0 all checks pass, 1 patch/assertion/syntax failure, 2 setup error.
Requires PyYAML (`pip install pyyaml`) and bash (Git Bash on Windows).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def find_bash():
    candidates = [
        os.environ.get("BASH"),
        shutil.which("bash"),
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files\Git\usr\bin\bash.exe",
        "/bin/bash",
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=os.environ.get("TAMING_CI_REPO", "C:/taming/ci-repo"),
                        help="public CI repo checkout containing .github/workflows/taming-ios.yml")
    parser.add_argument("--base-file", default="",
                        help="use this workflow file as the patch baseline instead of --repo")
    parser.add_argument("--patch", default=str(HERE / "taming-ios-workflow.diff"),
                        help="unified diff to apply")
    parser.add_argument("--json-out", default="", help="write JSON result to this path")
    args = parser.parse_args(argv)

    try:
        import yaml
    except ImportError:
        print("ERROR: PyYAML is required (pip install pyyaml)", file=sys.stderr)
        return 2
    bash = find_bash()
    if not bash:
        print("ERROR: bash not found (set BASH)", file=sys.stderr)
        return 2
    patch = Path(args.patch).resolve()
    if not patch.is_file():
        print("ERROR: patch not found: %s" % patch, file=sys.stderr)
        return 2
    if args.base_file:
        base = Path(args.base_file)
    else:
        base = Path(args.repo) / ".github/workflows/taming-ios.yml"
    if not base.is_file():
        print("ERROR: baseline workflow not found: %s" % base, file=sys.stderr)
        return 2

    tmp = Path(tempfile.mkdtemp(prefix="taming-wf-patch-"))
    try:
        wf = tmp / ".github/workflows/taming-ios.yml"
        wf.parent.mkdir(parents=True)
        wf.write_bytes(base.read_bytes())
        applied = subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch)],
                                 cwd=tmp, capture_output=True, text=True)
        result = {
            "patch": str(patch),
            "patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
            "baseline": str(base),
            "baseline_sha256": hashlib.sha256(base.read_bytes()).hexdigest(),
            "git_apply_rc": applied.returncode,
            "git_apply_stderr": applied.stderr.strip(),
        }
        if applied.returncode != 0:
            print("ERROR: git apply failed: " + applied.stderr.strip(), file=sys.stderr)
            print(json.dumps(result, indent=2, sort_keys=True))
            return 1
        text = wf.read_text(encoding="utf-8")
        result["patched_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        doc = yaml.safe_load(text)
        steps = doc["jobs"]["build"]["steps"]
        env = doc["jobs"]["build"]["env"]
        by_name = {s.get("name"): s for s in steps}

        checked = 0
        syntax_errors = []
        for index, step in enumerate(steps):
            script = step.get("run")
            if not script:
                continue
            checked += 1
            sh = tmp / ("step-%02d.sh" % index)
            sh.write_text(script, encoding="utf-8", newline="\n")
            proc = subprocess.run([bash, "-n", str(sh)], capture_output=True, text=True)
            if proc.returncode != 0:
                syntax_errors.append({"step": step.get("name", index), "stderr": proc.stderr.strip()})
        result["steps"] = len(steps)
        result["run_steps_checked"] = checked
        result["bash_syntax_errors"] = syntax_errors

        plist_run = by_name["Add Info.plist metadata"]["run"]
        import_run = by_name["Unity import project and compile scripts"]["run"]
        build_run = by_name["Unity build iOS player (IL2CPP + shaders)"]["run"]
        pkg_run = by_name["Package unsigned IPA"]["run"]
        verify_run = by_name["Verify unsigned IPA package"]["run"]
        xcode_run = by_name["Select Xcode"]["run"]
        prepare_run = by_name["Prepare Unity project from AssetRipper export"]["run"]
        checks = {
            "env_expect_scene_levels_9": str(env.get("IOS_EXPECT_SCENE_LEVELS")) == "9",
            "xcode_fallback_warning": "::warning" in xcode_run and "/Applications/Xcode*.app" in xcode_run,
            "prepare_selftest": "--selftest" in prepare_run,
            "plist_typed_python_helper": "apply_plist_metadata.py" in plist_run and "set_bool" not in plist_run and "expect_bool" not in plist_run,
            "package_min_os_normalized": "GOT_MIN_OS_MM" in pkg_run and "WANT_MIN_OS_MM" in pkg_run,
            "verify_ipa_standalone": "scripts/taming/verify_ipa.py" in verify_run and "python3 - <<'PY'" not in verify_run,
            "import_compile_error_gate": "error CS" in import_run,
            "build_compile_error_gate": "error CS" in build_run,
        }
        result["checks"] = checks
        ok = (not syntax_errors) and all(checks.values())
        result["ok"] = ok
        print("patch=%s baseline=%s steps=%d run_steps=%d syntax_errors=%d checks=%d/%d ok=%s" % (
            patch.name, base.name, len(steps), checked, len(syntax_errors),
            sum(1 for v in checks.values() if v), len(checks), ok))
        for name, passed in checks.items():
            if not passed:
                print("FAILED CHECK: " + name)
        if args.json_out:
            Path(args.json_out).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                                           encoding="utf-8", newline="\n")
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
