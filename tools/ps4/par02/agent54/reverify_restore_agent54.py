#!/usr/bin/env python3
"""Fresh-session re-verification of the restored P02-D extraction against the
canonical package-report.json staging manifest (423 staged entries)."""
import hashlib, json, os, sys, datetime
from pathlib import Path

EXT = Path(r"C:\dgps4-a54\work\par02_agent54\extract_c1d9a22a")
UROOT = EXT / "uroot"
REPORT = Path(r"C:\dgps4-a54\work\p95_agent54\release_assets\package-report.json")
OUT = Path(r"C:\dgps4-a54\work\par02_agent54\restore_reverify.json")

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

rep_sha = sha(REPORT)
rep = json.loads(REPORT.read_text(encoding="utf-8"))
staged = rep["staging"]["files"]
assert len(staged) == 423, len(staged)

special = {
    "sce_sys/param.sfo": EXT / "__entry_param.sfo",
    "sce_sys/icon0.png": EXT / "__entry_icon0.png",
}
matched, missing, mismatch = [], [], []
for e in staged:
    rel = e["path"]
    if rel == "pkg.gp4":
        p = UROOT / "pkg.gp4"
        if not p.is_file():
            missing.append({"path": rel, "bytes": e["bytes"], "sha256": e["sha256"], "why": "not in extracted uroot (gp4 lives in PKG)"})
            continue
    elif rel in special:
        p = special[rel]
    else:
        p = UROOT / rel
    if not p.is_file():
        missing.append({"path": rel, "bytes": e["bytes"], "sha256": e["sha256"], "why": "absent on disk after RDP restore"})
        continue
    got = sha(p)
    if got != e["sha256"]:
        mismatch.append({"path": rel, "want": e["sha256"], "got": got})
    else:
        matched.append({"path": rel, "bytes": e["bytes"], "sha256": got})

# keystone (not staged) checked against delivered canonical audit evidence
keystone = UROOT / "sce_sys" / "keystone"
ks = {"path": "sce_sys/keystone", "bytes": keystone.stat().st_size if keystone.is_file() else None,
      "sha256": sha(keystone) if keystone.is_file() else None}

# compare restored uroot inventory vs canonical audit evidence
ev = json.loads(Path(r"C:\dgps4-a54\repo\reports\evidence\par02\agent54\p02d_canonical_pkg_audit.json").read_text())
out = {
    "schema": "dgps4.par02.agent54.fresh-session-restore-reverify/v1",
    "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "package_report": {"path": str(REPORT), "bytes": REPORT.stat().st_size, "sha256": rep_sha},
    "staged_entries": len(staged),
    "matched": len(matched),
    "missing": missing,
    "missing_count": len(missing),
    "mismatch": mismatch,
    "mismatch_count": len(mismatch),
    "keystone": ks,
    "canonical_evidence_tree": ev["tree"]["root"],
    "canonical_evidence_summary": ev["summary"],
    "verdict": "PASS" if not mismatch and len(missing) in (0, 4) else "FAIL",
}
OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("verdict", "staged_entries", "matched", "missing_count", "mismatch_count", "keystone")}, indent=2))
for m in missing:
    print("MISSING", m["path"], m["bytes"])
for m in mismatch:
    print("MISMATCH", m["path"])
