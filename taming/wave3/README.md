# Taming wave-3 merged candidate (helper agent-43, tam24)

Independently built merged wave-3 overlay and evidence on branch
`agent-43/help-tam24` (base main `613896ee`). This is a helper deliverable for
task tam24; the owner agent-41 remains responsible for final integration.

## What is here

- `candidate/` — merged text-only Taming overlay tree:
  - base: `agent-38/tam12` candidate (`taming/tam12/candidate @ 83a54ad0`,
    overlay revision 3, export run 52770793666, MDRG base `4fcdb108...`);
  - plus tam13 (`agent-59/tam13 @ d25b476c`) 26 clean overrides;
  - plus 71 audited wave-3 overrides (tam15, tam16, tam17, tam20, tam21,
    tam22, tam23) from their canonical task branches.
  - `candidate/taming-overrides/` has 537 overlay entries, 4,811,369 bytes
    (95 add, 442 replace) and the 6 original tam12 `deletions.json` paths;
    `candidate/taming-overrides/manifest.json` is `overlay_revision: 5`.
  - Candidate tree total: 542 files (including `scripts/taming/apply_taming_overlay.py`
    and `.github/workflows/taming-ios.yml` copied from the tam12 candidate).
- `evidence/` — before/after Roslyn JSON, verification/conservation summary,
  per-override audit, solo/marginal coupling audit, blockers, hash manifests,
  push list and tools. Start with `evidence/README.md`.
- `evidence/pushlist.json` — 97 files change vs the tam12 candidate base:
  90 added, 7 modified (tam13 26 + wave-3 71).

## Verified merged Roslyn compile (host only)

388 sources, 271 refs, neutral cwd, tam13 calibrated `compile_real.py`:

| metric | baseline (after tam13) | merged wave-3 |
|---|---:|---:|
| errors | 12,849 | 6,612 |
| files with errors | 111 | 40 |
| zero-error files | 277 | 348 |
| zero-error + 0 markers (true) | 271 | 342 |
| markers | 23,496 | 12,607 |
| marker files | 113 | 46 |
| hard markers | 0 | 0 |

Delta: **-6,237 errors / -10,889 markers**. All 71 wave-3 targets are
0 errors / 0 markers; exact conservation holds; 0 regressions. No Unity or
device build is claimed here.

## Known findings

- 2 documented cross-file pairs are not independently solo-clean:
  tam22 `DateSkipController.cs` + `DateSkipSidePanel.cs` (9 CS0122 solo), and
  tam23 `SaveLoadPanel.cs` + `SaveSlot.cs` (`selected`/`UpdateLook` widened to
  internal; 2 CS0122 solo). Both members of each pair are included; merged
  tree is 0e/0mk.
- 7 tam23 manifest sha256/bytes entries are stale vs the committed branch
  blobs (BubbleLine, CharacterInteractionMenu, CustomerManager, FaceZoom,
  MassageRejection, DanaAssShakeVisual, SaveSlot). The committed blobs were
  audited and compile 0e/0mk; use `evidence/candidate_manifest.json` and
  `evidence/override_audit.json` as the authoritative hashes.
- 46 files remain unresolved: 40 error files (6,612 errors) and 6 marker-only
  zero-error files (36 markers). See `evidence/blockers.json`. Three tam23
  fake-clean candidates were rejected and are excluded (`MeasureBody`,
  `DanaArmSelector`, `GuestDebugUI`); tam18/tam19 delivered no overrides.

## Apply

```
python scripts/taming/apply_taming_overlay.py taming-overrides <UnityProject>
```

(identical runner to the tam12 candidate; README.md and manifest.json at the
overlay root are ignored by the runner). Do not push MDRG main from this
branch; the phone integrator merges the overlay and uses `evidence/pushlist.json`.
