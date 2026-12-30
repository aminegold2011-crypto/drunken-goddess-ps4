# p49 agent-11 helper bundle — search branch (real original-exe WARP capture)

Text-only evidence bundle from helper agent-11 for task p49, slice: seeded
post-round autosave -> title Continue -> exploration -> E Talk search talk ->
Search-mode bar Choose (`157_search_talk_c4.png`) -> bar drink result
(`162_search_bar_choose5.png`, "That's the stuff!") -> post-drink dialogue ->
exploration resume (`142_continue_load3.png`/`149_explore_w3.png`).

- Source run: `run_search5`, original exe
  `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`),
  `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`,
  WARP on a Windows Server 2022 RDP session 2 (1024x768 desktop, 4 vCPU).
- Driver: `tools/rev/capture/p49_agent11_search.py` sha256
  `f789074970979d8919fb4f6c795a7af2589bb8c24da717ee6ffcf3f6b8d8dfb9`.
- Run times (UTC): driver start `2026-12-30T13:07:02.457Z`,
  driver done `2026-12-30T13:22:39.122Z` status `ok`, no `stage_failed`
  events. Trace: 731 records, 142 screenshots, 32 real SendInput inputs
  (`trace.jsonl` sha256
  `d8a59321119ca4b4105805d5f67402d3afc60afa8e2c8bedb9c3099b4346effe`).
- Seeds (real saves from the original exe, never committed): `GameData.sav`
  3983 B sha256
  `7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853`;
  `SystemData.sav` 1866 B sha256
  `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`.
- Golden comparison set (read-only, p02 branch): 32 PNGs and
  `golden_manifest.json` sha256
  `83376820c78163e21629d0cc1ca2f01eb91c244b9dbf2211b32901c494e5841f`
  (copied here for audit; `refs_p02_sig4.json` is the exported 240x135
  4x4 block-luma signature table).

## Contents

- `manifest.json` — 10 curated golden-matched stages, 3 auxiliary observed
  frames, full hashes/dims/luma/scores/trace linkage, seed provenance,
  `search_bar_observed` sequence, all stage states.
- `shots/*.png.b64` + `*.png.sha256` — base64 copies and sha256 sidecars of
  the 13 selected real 960x540 desktop screenshots (10 curated + 3 aux);
  every decoded PNG is <= 1 MiB (max 763,449 B). No raw `.png`, `.sav` or
  `.exe` is committed.
- `trace.jsonl` — p02 interactive agent trace (real SendInput inputs +
  screenshot records); `driver_log.jsonl`, `driver_state.json`, `env.json`.
- `verification.json` — result of the independent bundle verifier.

Auxiliary frames:
- `drink_cutin` `shots/040_search_bar_c2.png` (nearest 157 at 0.5631, luma
  62.725): the long "To you and me," drink cut-in started by click (479,380).
- `result_transition` `shots/059_search_bar_c2_dense_19.png` (nearest 162
  at 0.2972, luma 74.477): transition frame 1.45 s before the result.
- `post_drink_dialogue` `shots/137_search_bar_result_b.png` (nearest 152 at
  0.0106, luma 72.189): post-drink close-up dialogue after 162.

## Reproduce

```powershell
cd C:\dgps4-a11\repo
python tools\rev\capture\p49_agent11_search.py run `
  --out C:\dgps4-a11\work\p49\run_search5\out `
  --ctl C:\dgps4-a11\work\p49\run_search5\ctl `
  --p02-tools C:\dgps4-a11\work\p49\p02\tools `
  --golden C:\dgps4-a11\work\p49\p02\analysis\golden_manifest.json `
  --refs C:\dgps4-a11\work\p49\p02\analysis\shots `
  --seed-game C:\dgps4-a11\work\p49\GameData_postround_a51.sav `
  --seed-system C:\dgps4-a11\work\p49\SystemData_postround_a51.sav `
  --task-name DG_A11_P49_SEARCH5 --launch
```

`publish` (raw run -> text bundle) and `verify`:

```powershell
python tools\rev\capture\p49_agent11_search.py verify --bundle analysis\rev\captures\p49_agent11_search --write
```

The verifier re-decodes every `.png.b64`, checks sha256 sidecars, 960x540
dims, <= 1 MiB, recomputes the 4x4 block-luma signature and nearest golden
ref/score with the stdlib analyzer, checks trace linkage and required
stage/ref coverage, and rejects raw PNG/executable/save files.

See `reports/helpers/p49-agent-11.md` for the full findings, the four earlier
failed capture attempts and timings.
