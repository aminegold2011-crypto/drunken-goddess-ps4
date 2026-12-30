#!/usr/bin/env python3
"""Syntax-check every `run:` shell block in the patched workflow with `bash -n`.

Usage: python check_workflow_bash.py
Uses bash from PATH (or Git Bash on Windows) and PyYAML to parse the workflow.
Exit code 0 only when every run block is valid bash.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
WORKFLOW = HERE.parent / "files" / ".github" / "workflows" / "taming-ios.yml"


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


def main():
    bash = find_bash()
    if not bash:
        print("ERROR: bash not found (set BASH)", file=sys.stderr)
        return 2
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = doc["jobs"]["build"]["steps"]
    checked = 0
    bad = 0
    for index, step in enumerate(steps):
        script = step.get("run")
        if not script:
            continue
        name = step.get("name", "step%d" % index)
        with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False, encoding="utf-8", newline="\n") as handle:
            handle.write(script)
            path = handle.name
        try:
            proc = subprocess.run([bash, "-n", path], capture_output=True, text=True)
            checked += 1
            if proc.returncode != 0:
                bad += 1
                print("FAIL %s: %s" % (name, proc.stderr.strip()[:500]))
        finally:
            os.unlink(path)
    print("workflow=%s steps=%d run_steps_checked=%d bad=%d" % (WORKFLOW.name, len(steps), checked, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
