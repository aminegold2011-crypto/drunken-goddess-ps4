# Taming wave-3 merged candidate (agent-48 / tam24 helper)

Complete MDRG `tam12/candidate`-layout overlay bundle:

- `taming-overrides/` - merged overlay (Assets/, Packages/, ProjectSettings/,
  deletions.json, manifest.json, README.md): **540 payload files** (5026495 bytes).
- `scripts/taming/apply_taming_overlay.py` - unchanged from tam12 candidate rev 3.
- `.github/workflows/taming-ios.yml` - overlay_revision default bumped 3 -> 5 (for cache
  invalidation; the MDRG branch is already at rev 4).

Delta vs `agent-38/tam12` candidate snapshot (rev 3): see `../evidence/mdrg_push_list.json`
(exact add/replace list with sha256/bytes). Do not push to MDRG main; push to a candidate
branch and run the workflow `mode=compile` first, then `mode=build` once clean.

Independent verification: 71/71 wave-3 targets 0 errors / 0 markers in the 388-source tree;
merged tree 6,612 errors / 40 error files / 348 zero-error files / 342 zero+0-marker /
12,607 markers / 0 hard markers; 0 regressions. Full evidence: `../evidence/`.
