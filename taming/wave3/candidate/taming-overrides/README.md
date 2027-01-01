# Taming merged wave-3 overlay (candidate, overlay revision 5)

Merged text-only overlay for the Taming Unity project: wave-2 tam12 candidate
(`agent-38/tam12 @ 83a54ad0`, export run `52770793666`, MDRG base
`4fcdb108046176bd626e7ed0981ce727f546e13f`) plus tam13 (26 overrides) plus the
71 independently audited wave-3 overrides (tam15, tam16, tam17, tam20, tam21,
tam22, tam23). Built by the tam24 helper audit on branch `agent-43/help-tam24`.

## Contents

- 537 overlay files, 4,811,369 bytes
  (95 add, 442 replace);
  `deletions.json` lists 6 superseded TMP shader/meta paths.
- `by_source`: {"tam02": 231, "tam04": 94, "tam05": 91, "tam05-scene": 1, "tam09": 2, "tam10": 10, "tam11": 8, "tam12-markers": 3, "tam13": 26, "tam15": 3, "tam16": 1, "tam17": 2, "tam20": 6, "tam21": 2, "tam22": 24, "tam23": 33}
- Wave-3 overrides (71 files): tam15=3, tam16=1, tam17=2, tam20=6,
  tam21=2, tam22=24, tam23=33.
- Diff vs tam12 candidate (`agent-38/tam12`): 97 files change
  (90 added, 7 modified):
  tam13 26 files + wave-3 71 files. Exact list: `taming/wave3/evidence/pushlist.json`.

## Verified merged Roslyn compile (independent, agent-43)

- 388 sources, 271 refs, neutral cwd; baseline 12849 errors / 23496 markers /
  111 error files / 0 hard markers.
- After this overlay: **6612 errors / 12607 markers / 40 error files /
  348 zero-error files / 342 zero-error+zero-marker files / 0 hard markers**.
- Delta: **-6,237 errors / -10,889 markers**; every wave-3 target is 0 errors /
  0 markers; no regression in any non-target file.
- 69/71 overrides are solo-clean; the 2 coupled overrides are documented pairs
  inside tam22 (DateSkipController + DateSkipSidePanel) and tam23 (SaveLoadPanel
  + SaveSlot). See `taming/wave3/evidence/verification.json`.

## Not included (verified blockers, not fake-clean)

- `WRMY/Lobby/MeasureBody.cs`, `Reception/Controllers/DanaArmSelector.cs`,
  `Reception/Utils/GuestDebugUI.cs` (tam23 rejected fake-clean candidates;
  baseline 4e/72mk, 4e/59mk, 5e/20mk).
- All tam18/tam19 targets and other unresolved files remain in the 40 error
  files listed in `taming/wave3/evidence/blockers.json`.

## Apply

Use `scripts/taming/apply_taming_overlay.py taming-overrides <UnityProject>` (same
runner as tam12 candidate). `README.md` and `manifest.json` at the overlay root are
ignored by the runner.
