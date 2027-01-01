# fix12b — helper agent-21 evidence (F5 F3 F4)

Independent verification evidence produced by agent-21 on `agent-21/help-fix12b`
(base `origin/agent-20/fix12` @ `c73d1677`, merged with `origin/main` @ `3db52d39`
in merge commit `918b62ef`). `agent-13/fix12b` was not on origin when this was
produced; see `reports/helpers/fix12b-agent-21.md`.

## Files

| File | Bytes | SHA-256 | Contents |
| --- | ---: | --- | --- |
| `original_f5_kismet_evidence.json` | 43354 | `ec88cc4bfd269b898bac430cf60f037c789bed45f12c254827039a7dc11e4014` | 67/67 fresh state_probe offset checks on original `GA_MainGameState_GameOver`, `WB_GameOver`, `WB_GameOver_Gauge` (20 GA + 43 WB + 4 gauge entries) |
| `original_f3_f4_bustplayer_kismet_evidence.json` | 25380 | `f54e103bbccf7fa72affb4be9f1c7f5c8e52e04aed3afafa46712c4e1a35c58c` | 41/41 fresh state_probe offset checks on original `GA_MainGameState_BustPlayer` (162 ubergraph statements, 14 function entries) |
| `probe_result_final.json` | 31950 | `69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711` | agent-23 lifecycle probe v2 run against `agent-21/help-fix12b` build: 61/61 checks (F5 8/8, F7 6/6, F1/F7 11/11, F2 18/18 twice) |
| `verification_summary.json` | 5486 | (not self-hashed) | Consolidated counts: ctest 195/201 (6 pre-existing stale-pin targets), session 51/53 tests (12 stale-pin failed checks), full_round 597/153/d4693f732f73531a, seam negative control, base compare |
| `build_f5_evidence.py` | 12308 | — | Regenerates `original_f5_kismet_evidence.json` from raw state_probe JSON |
| `build_f3_f4_evidence.py` | 9518 | — | Regenerates `original_f3_f4_bustplayer_kismet_evidence.json` from raw state_probe JSON |

## Provenance

- Original cache: `C:\dgps4-cache\original` (fetched with `python bin\ps4-fetch.py ensure`).
- Original shipping exe:
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  size 151,393,064 B, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Probe: `repo/tools/gameplay/state_probe` built with dotnet 11.0.101,
  CUE4Parse 1.2.2.202612, engine `GAME_UE5_8`, mappings generated from the
  shipping executable (`usmap_bytes=1651197`,
  `usmap_sha256=d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`).
- Raw probe output (not committed; kept at `work/fix12b/fresh_state_probe.json`,
  668,806 chars):
  SHA-256 `c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed`
  (same 9 assets as agent-23: GA_MainGameState_GameOver, BustBartender, BustBoth,
  BustPlayer, Ending_01, Ending_02, Ending, WB_Ending_Kari, WB_GameOver).
- Gauge probe raw output (`work/fix12b/fresh_gauge_probe.json`, 171,259 chars):
  SHA-256 `d696a9418054827ff7844ea1a79e3f49df556eaca726d8600661dcc5bb719550`.
- agent-23 `extract_original_kismet_evidence.py` run against the fresh raw probe:
  `142 pinned statements, 23 function entries verified` (0 failed assets).

## Reproduce

From `C:\dgps4-a21`:

```powershell
dotnet build repo\tools\gameplay\state_probe\StateProbe.csproj -c Release -o work\fix12b\probe
$paks = 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks'
$assets = 'Bacchus/Gameplay/MainGame/State/GA_MainGameState_GameOver.uasset;Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset;Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset;Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.uasset;Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01.uasset;Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_02.uasset;Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending.uasset;Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.uasset;Bacchus/Art/UI/GameOver/WB_GameOver.uasset'
dotnet work\fix12b\probe\StateProbe.dll --paks $paks --out work\fix12b\fresh_state_probe.json --assets $assets
dotnet work\fix12b\probe\StateProbe.dll --paks $paks --out work\fix12b\fresh_gauge_probe.json --assets 'Bacchus/Art/UI/GameOver/WB_GameOver_Gauge.uasset'
python -X utf8 repo\reports\evidence\fix12b\agent-21\build_f5_evidence.py work\fix12b\fresh_state_probe.json work\fix12b\fresh_gauge_probe.json repo\reports\evidence\fix12b\agent-21\original_f5_kismet_evidence.json
python -X utf8 repo\reports\evidence\fix12b\agent-21\build_f3_f4_evidence.py work\fix12b\fresh_state_probe.json repo\reports\evidence\fix12b\agent-21\original_f3_f4_bustplayer_kismet_evidence.json
```

The F5 builder reads `work/fix12b/fresh_compact_evidence.json` by default (or
an optional fifth argument) only to record the agent-23 compact evidence hash;
both builders require the original exe for its SHA-256.

## Limitations

- These are static direct-uasset Kismet/bytecode facts from the original
  shipping data, not a live capture of the original game on console/PC.
- No PS4 console hardware is available on this RDP; hardware runtime remains
  PENDING/BLOCKED.
- Probe raw JSON files are intentionally not committed (size); only derived
  evidence with hashes is committed.
