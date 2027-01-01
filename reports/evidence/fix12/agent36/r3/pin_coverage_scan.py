#!/usr/bin/env python3
"""agent-36 independent scan: which 16-hex / count pin literals on the tree are
covered by fix12_pin_consistency_audit.py --refresh and which are not."""
import importlib.util
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
tool = root / "tools/parity/fix12_pin_consistency_audit.py"
spec = importlib.util.spec_from_file_location("pin_tool", tool)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

reg_files = sorted({p[0] for p in mod.PINS})
ref_files = sorted({p[0] for p in mod.REFERENCE_FLOW_PINS})
print("PIN registry files:", len(reg_files), "entries:", len(mod.PINS))
print("REFERENCE_FLOW_PINS files:", len(ref_files), "entries:", len(mod.REFERENCE_FLOW_PINS))

tokens = ["84d8b725fc947348", "e8295db5d337a882", "a079ce1b51189c0b",
          "e11f4bbe26791542", "4417b1ab7c413e49", "d59f5e2cc99778fd"]
scan_dirs = ["tests", "tools", "src", "docs"]
findings = []
for d in scan_dirs:
    for path in sorted((root / d).rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".cpp", ".h", ".hpp", ".py", ".md", ".txt", ".cmake", ".json"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        rel = path.relative_to(root).as_posix()
        for i, line in enumerate(text.splitlines(), 1):
            for tok in tokens:
                if tok in line:
                    findings.append((rel, i, tok, line.strip()[:160], rel in reg_files, rel in ref_files))
print("token occurrences:", len(findings))
uncovered = [f for f in findings if not (f[4] or f[5])]
print("occurrences in files NOT registered by tool:", len(uncovered))
for rel, i, tok, line, in_reg, in_ref in findings:
    if (not in_reg) and (not in_ref):
        print(f"UNCOVERED {rel}:{i} [{tok}] {line}")

# Specific check: a9 saved-progress bridge test and audit tool.
for rel in ["tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp",
            "tools/parity/fix12_agent9_save_load_f2_f7_audit.py"]:
    p = root / rel
    if not p.exists():
        print("MISSING", rel)
        continue
    txt = p.read_text(encoding="utf-8", errors="replace")
    print(rel, "in_PINS=", rel in reg_files, "in_REF=", rel in ref_files,
          "has_84d8=", "84d8b725fc947348" in txt, "has_a079=", "a079ce1b51189c0b" in txt)
out = {
    "pin_registry_files": reg_files,
    "pin_registry_entries": len(mod.PINS),
    "reference_flow_files": ref_files,
    "token_occurrences": len(findings),
    "uncovered_occurrences": len(uncovered),
    "uncovered": [{"file": r, "line": i, "token": t, "text": l} for r, i, t, l, _, _ in uncovered],
}
Path(sys.argv[2]).write_text(json.dumps(out, indent=2), encoding="utf-8")
print("wrote", sys.argv[2])
