#!/usr/bin/env python3
"""Extract the inline verify-ipa Python program from taming-ios.yml.

The public Taming iOS workflow embeds its IPA verifier inside the
`Verify unsigned IPA package` step as a bash heredoc:

    python3 - <<'PY' 2>&1 | tee verify-ipa.log
    ...
    PY

This tool locates that step, strips the YAML block indentation the same way
GitHub Actions does, and writes the exact Python source that bash executes.
It exists so the embedded program can be diffed/tested as a normal file and so
patches can replace the heredoc with `python3 scripts/taming/verify_ipa.py`.

Usage:
    extract_inline_verify_ipa.py <taming-ios.yml> <output.py>
Exit codes: 0 extracted, 1 parse error, 2 usage error.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

STEP_NAME = "Verify unsigned IPA package"
HEREDOC_RE = re.compile(r"python3\s+-\s+<<'PY'.*tee\s+verify-ipa\.log")


def _dedent_yaml_block(lines):
    """Replicate YAML literal block scalar indentation stripping."""
    content = [ln for ln in lines if ln.strip()]
    if not content:
        raise ValueError("empty run block")
    indent = min(len(ln) - len(ln.lstrip(" ")) for ln in content)
    out = []
    for ln in lines:
        if ln.strip() == "":
            out.append("")
        elif ln.startswith(" " * indent):
            out.append(ln[indent:])
        else:
            raise ValueError("inconsistent YAML block indentation")
    return out


def extract(workflow_text: str) -> str:
    lines = workflow_text.splitlines()
    step_idx = None
    for i, ln in enumerate(lines):
        if re.match(r"^\s*-\s+name:\s*" + re.escape(STEP_NAME) + r"\s*$", ln):
            step_idx = i
            break
    if step_idx is None:
        raise ValueError("step %r not found" % STEP_NAME)
    # Find `run: |` within this step and collect the block until dedent.
    run_idx = None
    for i in range(step_idx + 1, min(step_idx + 30, len(lines))):
        if re.match(r"^\s*run:\s*\|\s*$", lines[i]):
            run_idx = i
            break
        if re.match(r"^\s*-\s+name:", lines[i]):
            break
    if run_idx is None:
        raise ValueError("run block not found in step %r" % STEP_NAME)
    run_indent = len(lines[run_idx]) - len(lines[run_idx].lstrip(" "))
    block = []
    for i in range(run_idx + 1, len(lines)):
        ln = lines[i]
        if ln.strip() == "":
            block.append(ln)
            continue
        ind = len(ln) - len(ln.lstrip(" "))
        if ind <= run_indent:
            break
        block.append(ln)
    script = _dedent_yaml_block(block)
    start = None
    for i, ln in enumerate(script):
        if HEREDOC_RE.search(ln):
            start = i + 1
            break
    if start is None:
        raise ValueError("verify-ipa heredoc not found in run block")
    body = []
    for ln in script[start:]:
        if ln.rstrip("\r") == "PY":
            return "\n".join(body) + "\n"
        body.append(ln)
    raise ValueError("unterminated verify-ipa heredoc (missing PY)")


def main(argv):
    if len(argv) != 3:
        print("usage: extract_inline_verify_ipa.py <taming-ios.yml> <output.py>", file=sys.stderr)
        return 2
    src = Path(argv[1])
    dst = Path(argv[2])
    try:
        text = src.read_text(encoding="utf-8")
        code = extract(text)
    except (OSError, ValueError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(code, encoding="utf-8", newline="\n")
    print("extracted %d bytes / %d lines -> %s" % (len(code.encode("utf-8")), code.count("\n"), dst))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
