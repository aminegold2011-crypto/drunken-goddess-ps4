# Wave-5 release-gap reconciliation (p85 S4, agent-11)

> Generated deterministically by `tools/ps4/release_gate/reconcile_release_gaps_agent11.py`
> from `analysis/release_gaps.json`, `docs/RELEASE_GAPS.md`, `docs/ps4/release_signoff.md` and
> `analysis/release_gate/release_gaps_wave5_evidence_agent11.json` (snapshot `2026-12-30T14:53:49Z`).
> Do not edit by hand: update the evidence map and re-run the tool with `--write`.

## 1. Scope, baseline and honesty rules

- **Baseline:** the historical wave-4 (`q08`) register on `main` @ `b4cdd43c996259a14821763893b747446bc8d85f`:
  15 subsystems, 66 placeholder/unknown items, 8 top blockers, 12 hardware sign-off gates all `PENDING`.
  `analysis/release_gaps.json` and `docs/RELEASE_GAPS.md` are **not modified** by this slice; the canonical
  wave-5 register rewrite belongs to p32 and the historical banner / docs reconciliation to p33.
- **Wave-5 evidence:** 79 board-done task branches with pinned reports (bytes + SHA-256) and
  6 claimed/in-progress tasks pinned at snapshot. **0 wave-5 branches are merged to `main`.**
- **Disposition rule:** `resolved_on_branch` means a task branch implements or recovers the mechanism; it does
  NOT mean merged, integrated into the PS4 ELF, built for PS4, or verified on console. `PENDING` is not a pass.
- **Verdict:** this reconciliation is an input to the final p85 release gate (`docs_claims` component) and to the
  p32 register rewrite. It is **not** a release sign-off: `release_ready=false`, 0/12 hardware gates PASS.

## 2. Snapshot, baseline pins and hardware truth

- Snapshot: `2026-12-30T14:53:49Z`; prepared on `agent-11/help-p85` from base main `b4cdd43c996259a14821763893b747446bc8d85f`.
- Hardware: console reachable = `false`; sign-off gates = **0 PASS / 12 PENDING / 0 FAIL** of 12; sign-off record complete = `false`.
- Source for hardware truth: p31 (`agent-7/p31` @ `58e74e5`) 32,744 connection attempts / 0 endpoints; p36 recheck 0;
  p68 emulator attempts are host-only and never hardware evidence; p82 froze the 12-gate/48-marker contract.

| Baseline file | Bytes | SHA-256 | Pin status |
| --- | ---: | --- | --- |
| `analysis/release_gaps.json` | 74360 | `d49d1d5cb1fc39daf3bca180ff1723c3e09a84a91dcee4295702af4cc7494b03` | match |
| `docs/RELEASE_GAPS.md` | 150047 | `8cbd26f20f9066984e4cd973c3a0e569d8ccaf71b757ef3415d5d20abee4af06` | match |
| `docs/ps4/release_signoff.md` | 14962 | `51a2934c25967dd5d8858ea5f0f61b80b8ccaa29b22cb0fa0ecf0a0124816b15` | match |
| `tools/ci/check_release_gaps.py` | 26350 | `cbbb2ad82ec223aeb8dd988b1b0a84177bc22d21433eb690ebc594bfde2edf49` | match |

## 3. Disposition vocabulary and counts

| Disposition | Meaning | Items | Top blockers |
| --- | --- | ---: | ---: |
| `resolved_on_branch` | Wave-5 task branch implements or recovers the mechanism that the wave-4 gap described; the branch is NOT merged to main and NOT console-verified. | 9 | 0 |
| `partially_addressed_on_branch` | Wave-5 branch work narrows or replaces part of the gap; explicit residual defects, unknowns or integration work remain. | 37 | 6 |
| `verified_documented_limitation` | Wave-5 evidence proves the property is a characteristic of the shipped original data/scope (dead ref, disabled placeholder, unused feature, intentional migration exclusion), so no port placeholder must be invented. | 7 | 0 |
| `hardware_pending` | Host/branch implementation or measurement exists, but acceptance requires a physical PS4 console run that has never happened; 12/12 gates PENDING. | 6 | 1 |
| `still_open` | No wave-5 branch closes the gap; the wave-4 defect remains on the tree (for example PS4 ELF entry wiring, whose p28 branch is still WIP). | 7 | 1 |
| **total** | 15 subsystems / 66 items / 8 blockers | **66** | **8** |

Items by disposition (IDs):

- `resolved_on_branch` (9): `LOC-04`, `VID-01`, `VID-05`, `UI-01`, `FAM-02`, `EVT-01`, `SAVE-01`, `INPUT-03`, `REND-02`
- `partially_addressed_on_branch` (37): `BOOT-02`, `BOOT-03`, `BOOT-04`, `LOC-02`, `AUD-03`, `AUD-04`, `VID-03`, `VID-04`, `UI-02`, `UI-03`, `UI-04`, `UI-05`, `GAME-01`, `GAME-02`, `SEARCH-01`, `SEARCH-03`, `SCORE-01`, `SCORE-02`, `SCORE-03`, `SCORE-04`, `FAM-01`, `FAM-03`, `FAM-04`, `EVT-03`, `SAVE-02`, `SAVE-04`, `SAVE-05`, `INPUT-01`, `REND-01`, `REND-03`, `REND-04`, `PKG-01`, `PKG-02`, `PKG-04`, `PKG-05`, `TELE-02`, `TELE-05`
- `verified_documented_limitation` (7): `LOC-01`, `GAME-03`, `SEARCH-02`, `EVT-02`, `SAVE-03`, `INPUT-04`, `PKG-03`
- `hardware_pending` (6): `LOC-03`, `AUD-01`, `VID-02`, `INPUT-02`, `TELE-01`, `TELE-03`
- `still_open` (7): `BOOT-01`, `BOOT-05`, `AUD-02`, `GAME-04`, `SEARCH-04`, `EVT-04`, `TELE-04`

Evidence task citations: 66 of 79 done task reports are cited; not cited (13): `p01`, `p02`, `p14`, `p39`, `p49`, `p50`, `p52`, `p58`, `p76`, `p78`, `p79`, `p80`, `p83`.

| Subsystem | Items | resolved_on_branch | partial | documented limitation | hardware_pending | still_open |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `boot_title` | 5 | 0 | 3 | 0 | 0 | 2 |
| `localization_fonts` | 4 | 1 | 1 | 1 | 1 | 0 |
| `audio` | 4 | 0 | 2 | 0 | 1 | 1 |
| `video` | 5 | 2 | 2 | 0 | 1 | 0 |
| `ui_screens` | 5 | 1 | 4 | 0 | 0 | 0 |
| `gameplay_rules` | 4 | 0 | 2 | 1 | 0 | 1 |
| `search` | 4 | 0 | 2 | 1 | 0 | 1 |
| `scoring_result` | 4 | 0 | 4 | 0 | 0 | 0 |
| `fam_tricks` | 4 | 1 | 3 | 0 | 0 | 0 |
| `eventscript_flows` | 4 | 1 | 1 | 1 | 0 | 1 |
| `saves_settings` | 5 | 1 | 3 | 1 | 0 | 0 |
| `input` | 4 | 1 | 1 | 1 | 1 | 0 |
| `renderer` | 4 | 1 | 3 | 0 | 0 | 0 |
| `packaging` | 5 | 0 | 4 | 1 | 0 | 0 |
| `telemetry` | 5 | 0 | 2 | 0 | 2 | 1 |

## 4. Release publication snapshot (p30) - not console evidence

- GitHub release `ps4-fake-pkg-v2.0` (published `2026-12-30T14:24:03Z`, target `744040a649`): 7/7 assets, 2574936406 B (two PKG parts + five metadata files). Publication complete at snapshot: `true`.
- GitHub release `bundle-uniform720-v2` (published `2026-12-30T14:44:14Z`): 102/102 expected assets listed, missing none. Total bytes listed 2564463802; expected 2564463802 (payload + metadata). Publication complete at snapshot: `true`.
- Bundle upload progression observed via the GitHub API: `2026-12-30T14:45:06Z` 2 assets (release published 14:44:14Z; 2 assets listed in embedded release object); `2026-12-30T14:49:29Z` 101 assets (101/102 listed via assets_url pagination; packs/ui.dgpack (92,409,984 B) still missing); `2026-12-30T14:53:49Z` 102 assets (all 102/102 expected assets listed; total bytes match reference+metadata exactly; embedded release.assets also showed 102).
- Arithmetic: 2,564,463,802 listed bytes = 2,563,189,791 payload (reference.json totals.total_bytes) + 1,274,011 metadata bytes, matching 10 packs (2,444,803,422 B) + 85 loose movies (118,386,369 B) + 7 metadata files exactly; packs/ui.dgpack (92,409,984 B) appeared between 14:49:29Z and 14:53:49Z (observed 101/102 at 14:49:29Z, 102/102 at 14:53:49Z).
- The GitHub release object's embedded `assets` array lagged/was capped at 100 entries during upload;
  authoritative asset enumeration used `assets_url` pagination (`per_page=100&page=1..2`).
- p30 owner-reported local final full-mode PKG: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 2574843904 B, sha256 `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866`
  (2 parts: part-aa 1992294400 B `56a2f7d0763aee9d23638ea67e7a0f578b08d30b49daef9b38709e74d1685a74`, part-ab 582549504 B `350c8e502de3b97ac7fa7afdcfa03963dc60fd993e03d5a49d05733a715f1aa7`).
- Checks reported: 28 OK / 0 FAIL; extract 106/106; verify_p30_release PASS 161/161. Source verified by agent-11: `false` - remote release assets were not re-downloaded/hash-verified here; local hashes are owner/branch-reported.
- Bundle-v2 metadata pins from `agent-4/p30` @ `744040a` (metadata totals: 2,681 entries, 10 packs, 85 loose entries;
  reference payload 2,563,189,791 B within 2,684,354,560 B budget):

| Metadata file | Bytes | SHA-256 |
| --- | ---: | --- |
| `analysis/bundle_v2/SHA256SUMS` | 8165 | `294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8` |
| `analysis/bundle_v2/bundle_lock.json` | 21630 | `f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43` |
| `analysis/bundle_v2/manifest.json` | 1131680 | `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` |
| `analysis/bundle_v2/reference.json` | 1259 | `11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c` |
| `analysis/bundle_v2/sha256_index.json` | 15061 | `aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6` |

## 5. Hardware truth and top blockers

Top blockers from the wave-4 register with wave-5 dispositions:

| Blocker | Disposition | Evidence tasks | Rationale |
| --- | --- | --- | --- |
| `BLK-HW-01` | `hardware_pending` | `p31`, `p36`, `p68` | No PS4 console reachable (p31: 32,744 connect attempts, 0 endpoints; p36 recheck 0); 0 PASS / 12 PENDING gates; no on-console evidence exists. |
| `BLK-ARCH-02` | `still_open` | `p28` | PS4 entry on main is still the RuntimePorts/RuntimeFacade service shell; p28 WIP branch 20ad5406 has not delivered the final RuntimeEngine/ps4_entry wiring and is unmerged. |
| `BLK-REND-03` | `partially_addressed_on_branch` | `p21`, `p22`, `p23`, `p24`, `p67` | p21 produces 5 validated GNM .sb with GNM ON default; p22/p23/p24 add real 2D/3D/texture paths; no console frame presented, lighting/postprocess/particles and full runtime wiring remain pending. |
| `BLK-VID-04` | `partially_addressed_on_branch` | `p25`, `p63`, `p74` | p25 implements real H.264/MP4 decode and builds dg_ps4_video_smoke; p74 verifies host playback; real Orbis VideoOut decode/presentation is still console-PENDING. |
| `BLK-PKG-05` | `partially_addressed_on_branch` | `p30`, `p66`, `p84`, `p37` | p30 built and verified the local full-mode PKG v2 + bundle v2 and published GitHub ps4-fake-pkg-v2.0 (7/7 assets, 2,574,936,406 B) and bundle-uniform720-v2 (102/102 assets, 2,564,463,802 B at 14:53:49Z); p30 is still claimed/unmerged with no report on branch, remote asset hashes were not re-downloaded by agent-11, and hosted build-ps4.yml jobs were not observed. |
| `BLK-GAME-06` | `partially_addressed_on_branch` | `p04`, `p06`, `p07`, `p15`, `p71`, `p72`, `p16`, `p77` | p04/p06/p07 recovered rules and p15/p71/p72 removed hooks for proven items; unresolved mechanics, partial handlers and p16 WIP integration remain; no PS4 entry wiring. p77 baseline still records 245 GAME-RULEHOOK and 102 GAME-HYPOTHESIS lines across the source tree. |
| `BLK-UI-07` | `partially_addressed_on_branch` | `p10`, `p18`, `p22`, `p35`, `p69`, `p77` | p18/p22/p35/p69 render real layouts/textures/atlas with placeholders=0 on host; p10 resolves the r17 widget placeholders; remaining unknowns, no PS4 UI wiring/marker PASS and no console frame. p77 source-scanner baseline still records 716 genuine findings across the source tree (137 blocker / 525 high / 54 medium) as a ratchet, not zero. |
| `BLK-DEV-08` | `partially_addressed_on_branch` | `p82`, `p36`, `p29`, `p31` | p82 frozen marker contract and p36 hardened scripts; p29 branch wires canonical markers into ps4_entry but is unmerged; device_testing.md is stale on main; budgets/save paths remain unvalidated on hardware. |

## 6. Still-open items (no wave-5 branch closes them)

| ID | Subsystem | Evidence tasks | Rationale |
| --- | --- | --- | --- |
| `BOOT-01` | `boot_title` | `p75`, `p28` | Origin main still runs the RuntimePorts/RuntimeFacade service shell. p75 is a host-only harness; p28 WIP branch 20ad5406 is explicitly not final and RuntimeEngine/ps4_entry wiring is not pushed. PS4 black-frame shell removal is not delivered. |
| `BOOT-05` | `boot_title` | `p82`, `p33`, `p29` | docs/ps4/device_testing.md is not updated on main or on p33; p82 lists the stale wave-4 expectations (STALE-01..16). p29 branch fixes docs/ps4/device_testing.md (+201/-87 lines) and is unmerged, so the drift remains on the tree. |
| `AUD-02` | `audio` | `p13`, `p56`, `p26` | data/audio/audio_cue_manifest.json (sha256 2d0a4858e2355180...) is unchanged on main and on wave-5 branches p13/p26/p56: unresolved.pending_conversion still states converted=0, pending=890, 'No audio conversion pipeline output exists yet'. p13/p56 recover authoritative AV cue data separately and p26/p74 play the real audio packs, but the manifest drift itself is not fixed on a branch. |
| `GAME-04` | `gameplay_rules` | `p15`, `p71`, `p28` | Gameplay rules/session are still not driven by the PS4 ELF: p28 is a WIP branch without final RuntimeEngine/ps4_entry wiring, and the b16 follow-up has no wave-5 report. |
| `SEARCH-04` | `search` | `p28`, `p06` | Search runtime is not wired into the PS4 ELF; p28 is WIP and unmerged, so the PS4 entry cannot yet run search. |
| `EVT-04` | `eventscript_flows` | `p17`, `p28` | EventScript VM/router is still not wired into the PS4 ELF entry; p28 is a WIP branch and p29 only adds markers, so the PS4 entry cannot run EventScript yet. |
| `TELE-04` | `telemetry` | `p82`, `p36`, `p33`, `p29` | docs/ps4/device_testing.md still describes the stale 3-milestone shell on main and is untouched by p33; p82 recorded STALE-01..16 and p29's branch fixes are unmerged, so the drift remains on the tree. |

## 7. Hardware-pending items (host/branch work exists, console evidence required)

| ID | Subsystem | Evidence tasks | Rationale |
| --- | --- | --- | --- |
| `LOC-03` | `localization_fonts` | `p22`, `p24`, `p35` | p22 implements real GNM 2D texture/atlas upload and glyph rendering (PS4 target links dg_ps4_ui2d/real-UI demo) and p24 completes texture upload planning; on-console atlas upload/glyph rendering is explicitly console-PENDING. |
| `AUD-01` | `audio` | `p26`, `p64` | p26 implements the session/mixer/marker path and reports console-PENDING for sceAudioOutOutput blocking cadence, drain/underrun semantics and hardware volume; p64 is the lower-level smoke only. |
| `VID-02` | `video` | `p25`, `p63` | p25 explicitly reports on-console decode/VideoOut/color-range/triple-buffer behavior as PENDING; no PS4 hardware is available and p63 remains a harness. |
| `INPUT-02` | `input` | `p11`, `p27`, `p82`, `p29` | p11 recovered concrete DS4 mapping/navigation/repeat defaults and p27 wires real input polling; physical DS4 deadzone/repeat verification and the pad marker require console hardware (p29 branch wires the marker). |
| `TELE-01` | `telemetry` | `p81`, `p34` | p81 provides host perf/memory baselines and p34 measures host speedups/memory budgets (PS4 build path confirmed), but the startup budget values and 2,496 MiB video memory hard cap remain planning assumptions until measured on console. |
| `TELE-03` | `telemetry` | `p31`, `p68`, `p36` | p31 attempted hardware validation: 8,186 hosts x 4 ports = 32,744 attempts, 0 open endpoints, 0 PASS / 12 PENDING / 0 FAIL; p36 recheck also 0 endpoints; p68 emulator attempts are host-only and explicitly not hardware evidence. |

## 8. Per-subsystem reconciliation (all 66 items)

### `boot_title` - Boot / title

Wave-5 recovered the boot/title model (p03) and built a host boot/title harness (p75); the PS4 entry wiring (p28) is still a WIP branch and the device-marker/docs slice was delivered on branch p29. No console run exists.

Evidence tasks: `p03`, `p48`, `p75`, `p28`, `p29`. Counts: `resolved_on_branch`=0, `partially_addressed_on_branch`=3, `verified_documented_limitation`=0, `hardware_pending`=0, `still_open`=2.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `BOOT-01` | `unwired` | `still_open` | `p75`, `p28` | Origin main still runs the RuntimePorts/RuntimeFacade service shell. p75 is a host-only harness; p28 WIP branch 20ad5406 is explicitly not final and RuntimeEngine/ps4_entry wiring is not pushed. PS4 black-frame shell removal is not delivered. |
| `BOOT-02` | `unknown` | `partially_addressed_on_branch` | `p03`, `p48`, `p75` | p03 recovered the boot-flow model (17 states/38 transitions/9 open items) and p48 dossier facts; notice hold timing conflict (0.75 s config vs 4.5 s timeline vs 5.0 s CDO) remains open and p75 marks timings synthetic. CDO floats are not closed. |
| `BOOT-03` | `unknown` | `partially_addressed_on_branch` | `p12`, `p73`, `p03` | p12 recovered the GVAS/INI save format and p73 implements typed codecs including BCS_SystemSaveGame; boot-flow persisted keys (NoLanguageSelect / SkipBootFlow / system slot details) remain listed as open probes in p03. |
| `BOOT-04` | `assumption` | `partially_addressed_on_branch` | `p03`, `p48` | p03 recovered conditional branches and explicitly warns not to assume BootNoticeAutoAdvance=true; resolving UserSettings defaults and culture-switch/second-run edges remains open in p03 next probes. |
| `BOOT-05` | `drift` | `still_open` | `p82`, `p33`, `p29` | docs/ps4/device_testing.md is not updated on main or on p33; p82 lists the stale wave-4 expectations (STALE-01..16). p29 branch fixes docs/ps4/device_testing.md (+201/-87 lines) and is unmerged, so the drift remains on the tree. |

### `localization_fonts` - Localization / fonts

p55/p35 recovered localization/text parity and removed the 5x7 fallback; p18/p22/p69 render real layouts with the 47-page atlas on host and cross-compile the GNM 2D path; original font wiring and console validation remain open.

Evidence tasks: `p35`, `p55`, `p18`, `p22`, `p69`. Counts: `resolved_on_branch`=1, `partially_addressed_on_branch`=1, `verified_documented_limitation`=1, `hardware_pending`=1, `still_open`=0.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `LOC-01` | `limitation` | `verified_documented_limitation` | `p55`, `p35` | p55 recovered 15 locales / 17 tables / 1,447 keys and confirms shipped data uses only positional {0}-style placeholders; the named-placeholder limitation is a verified property of the shipped dataset, not a port defect. |
| `LOC-02` | `limitation` | `partially_addressed_on_branch` | `p35`, `p55`, `p18`, `p22` | p18/p22 render the prebaked 47-page R8 atlas (92,157 glyph records, 0 missing glyphs in 28 scenarios) and p35 removed fallback fonts, but p35 still lists original fonts/atlas not wired into the runtime and p55/p35 retain unbaked-face gaps. |
| `LOC-03` | `unwired` | `hardware_pending` | `p22`, `p24`, `p35` | p22 implements real GNM 2D texture/atlas upload and glyph rendering (PS4 target links dg_ps4_ui2d/real-UI demo) and p24 completes texture upload planning; on-console atlas upload/glyph rendering is explicitly console-PENDING. |
| `LOC-04` | `placeholder` | `resolved_on_branch` | `p35`, `p18`, `p69` | p35 removed the clean-room 5x7 bitmap fallback font completely (src/ui/bitmap_fallback_font.*, test_bitmap_font.cpp); p18 real-asset flow and p69 host UI harness report placeholders=0 with real atlas glyphs. |

### `audio` - Audio cues / mix

p26 added dg_audio_session over the real audio packs and Ps4AudioRuntime path with host tests and smoke logs; p74 added real host A/V playback; p13/p56 recovered AV cue semantics. Console execution and full app-ELF marker wiring are not final.

Evidence tasks: `p26`, `p74`, `p13`, `p56`, `p64`, `p29`. Counts: `resolved_on_branch`=0, `partially_addressed_on_branch`=2, `verified_documented_limitation`=0, `hardware_pending`=1, `still_open`=1.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `AUD-01` | `unknown` | `hardware_pending` | `p26`, `p64` | p26 implements the session/mixer/marker path and reports console-PENDING for sceAudioOutOutput blocking cadence, drain/underrun semantics and hardware volume; p64 is the lower-level smoke only. |
| `AUD-02` | `drift` | `still_open` | `p13`, `p56`, `p26` | data/audio/audio_cue_manifest.json (sha256 2d0a4858e2355180...) is unchanged on main and on wave-5 branches p13/p26/p56: unresolved.pending_conversion still states converted=0, pending=890, 'No audio conversion pipeline output exists yet'. p13/p56 recover authoritative AV cue data separately and p26/p74 play the real audio packs, but the manifest drift itself is not fixed on a branch. |
| `AUD-03` | `unknown` | `partially_addressed_on_branch` | `p13`, `p56`, `p47` | p13 recovered 42 AV commands / 126 scripts / 1,782 cue events / 769 audio waves / 663-key voice map and p56 inventoried 1,057 AV assets with explicit unresolved probes; 100 unmapped waves and remaining semantic blockers are not fully closed. |
| `AUD-04` | `unwired` | `partially_addressed_on_branch` | `p26`, `p64`, `p82`, `p29` | p26 adds canonical device_run audio markers to the host/smoke session path; p29 branch wires audio marker emission into ps4_entry/ports; the app-ELF change is unmerged and no console run exists. |

### `video` - Video

p25 replaced the stub decoder with a real software H.264 decode + MP4 demux path verified on all 85 movies (host) and built/inspected the PS4 video smoke; p74 verified real host playback; console VideoOut and app integration remain pending.

Evidence tasks: `p25`, `p63`, `p74`, `p13`, `p29`. Counts: `resolved_on_branch`=2, `partially_addressed_on_branch`=2, `verified_documented_limitation`=0, `hardware_pending`=1, `still_open`=0.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `VID-01` | `placeholder` | `resolved_on_branch` | `p25`, `p74` | p25 replaced the stub decode hook with a real pinned OpenH264 v2.6.0 subset + ISO-BMFF MP4 demuxer wired to VideoPlayer/Presenter/AudioOut clock; p74 separately verifies real host MP4 decode with 326 checks. |
| `VID-02` | `unknown` | `hardware_pending` | `p25`, `p63` | p25 explicitly reports on-console decode/VideoOut/color-range/triple-buffer behavior as PENDING; no PS4 hardware is available and p63 remains a harness. |
| `VID-03` | `unwired` | `partially_addressed_on_branch` | `p25`, `p63`, `p82`, `p29` | p25 built and inspected the dg_ps4_video_smoke ELF/OELF/eboot/fake PKG (DGOD00004); p29 branch wires canonical video: markers into the app ELF; smoke execution on console never happened and the branch is unmerged. |
| `VID-04` | `unknown` | `partially_addressed_on_branch` | `p25`, `p84`, `p30` | p84/p30 bundle v2 includes the 85 prepared uniform720 movies and p25 wires the prepared-movie path, but the real /app0 app-service path and VideoOut upload remain unproven on console and p30 publication was still uploading at snapshot. |
| `VID-05` | `placeholder` | `resolved_on_branch` | `p25`, `p74` | p25 host-verified all 85 prepared uniform720 movies (8,811 frames, 0 failures) and p74 replaced synthetic-clip-only tests with real converted H.264/AAC decode tests (326 checks, 0 failures). |

### `ui_screens` - UI screens

p18 rebuilds the host UI flow with real layouts/textures/atlas (28 scenarios, placeholders=0), p22 adds the GNM 2D real-asset renderer, p35 removes 5x7 fallback and p10/p44/p53 supply recovered UI data. Result composition conventions and console rendering/markers remain open.

Evidence tasks: `p18`, `p22`, `p35`, `p10`, `p44`, `p53`, `p69`. Counts: `resolved_on_branch`=1, `partially_addressed_on_branch`=4, `verified_documented_limitation`=0, `hardware_pending`=0, `still_open`=0.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `UI-01` | `placeholder` | `resolved_on_branch` | `p18`, `p35`, `p69`, `p77` | p18 renders 101 decoded layout documents with 204 resolved Texture2D brush occurrences through the real 47-page atlas (92,157 glyph records) and reports placeholders=0 / unresolved=0 across 28 scenarios; p35 removes the 5x7 bitmap fallback font; p69 delivers the host UI harness. Caveat: p77 source-scanner baseline (agent-9/p77) still records 716 genuine placeholder/stub/hypothesis lines in src/ and scripts/ps4/ (137 blocker / 525 high / 54 medium; gate is a no-new-findings ratchet, --fail-on-any reserved for zero), so placeholder-free is scoped to the rendered scenarios, not the whole source tree. |
| `UI-02` | `unknown` | `partially_addressed_on_branch` | `p10`, `p18`, `p44`, `p53` | p10 resolves the r17 WB_Choise/HandCheckButton placeholder to the real cooked package and records 7 partial unknowns; p18 implements 14 navigation rules, and p44/p53 dossiers narrow widget behavior, but remaining unknown widgets/skipped defaults are still documented. |
| `UI-03` | `placeholder` | `partially_addressed_on_branch` | `p18`, `p10`, `p53`, `p59` | p10/p18 (with agent-45 slice) implement the native WB_OverkillBonus 4-node layout with a real texture quad and p53 confirms the empty cooked tree is native-rooted; p59 still lists deck gaps (4/16 blocked) and the '+28' placeholder handling is not fully closed. |
| `UI-04` | `unknown` | `partially_addressed_on_branch` | `p44`, `p10`, `p18`, `p20` | p44/p10 recover widget/adapter conventions and p18 renders the recovered screens; result-screen composition and end-to-end host playthrough (p20 WIP branch 486a7c4) are not closed. |
| `UI-05` | `unwired` | `partially_addressed_on_branch` | `p22`, `p82`, `p29` | p22 implements the GNM 2D real-UI renderer and cross-compiles PS4 demos; p29 branch wires the canonical ui_2d marker into ps4_entry; no console frame/marker PASS exists and the branch is unmerged. |

### `gameplay_rules` - Gameplay rules

p04/p05 recovered the rules/state machine; p15/p71 refactored host bar rules and removed hooks for proven items while keeping an explicit blocker register; p16 WIP branch carries search/scoring/Fam integration. No PS4 ELF wiring is final.

Evidence tasks: `p15`, `p71`, `p04`, `p05`, `p72`, `p16`, `p28`. Counts: `resolved_on_branch`=0, `partially_addressed_on_branch`=2, `verified_documented_limitation`=1, `hardware_pending`=0, `still_open`=1.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `GAME-01` | `unknown` | `partially_addressed_on_branch` | `p04`, `p15`, `p71`, `p72` | p04 classifies U01-U24 (6 resolved, 14 partial); p15 promotes U02/U10 and keeps 16 explicit unresolved entries; p71 removes proven RuleHooks and keeps a 22-entry blocker register with 159 vectors. Unresolved mechanics remain behind hooks. |
| `GAME-02` | `unknown` | `partially_addressed_on_branch` | `p05`, `p15`, `p40` | p05 recovered 22 states / 42 transitions / 8 answered Qs / 4 explicit blockers; p15 session controller consumes recovered transitions instead of hypotheses; four blockers (T29/orphan entry callers) remain documented. |
| `GAME-03` | `placeholder` | `verified_documented_limitation` | `p59`, `p08` | p59 proves Fam rule 0010 is a disabled content-less placeholder with no localization anywhere and legacy DA_SkillItem_0006..0008 are disabled placeholders replaced by real DA_KeyItem assets; handling is to exclude them without inventing keys (no port placeholder remains as a target defect). |
| `GAME-04` | `unwired` | `still_open` | `p15`, `p71`, `p28` | Gameplay rules/session are still not driven by the PS4 ELF: p28 is a WIP branch without final RuntimeEngine/ps4_entry wiring, and the b16 follow-up has no wave-5 report. |

### `search` - Search

p06 recovered search rules U01-U21 from the exe; p59 classified the missing-asset gaps; p72/p16 carry host integration work. Search remains behind hooks partly and is not wired into the PS4 ELF.

Evidence tasks: `p06`, `p59`, `p72`, `p41`, `p16`, `p28`. Counts: `resolved_on_branch`=0, `partially_addressed_on_branch`=2, `verified_documented_limitation`=1, `hardware_pending`=0, `still_open`=1.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `SEARCH-01` | `unknown` | `partially_addressed_on_branch` | `p06`, `p72`, `p41`, `p16` | p06 recovers U01-U21 formulas/vectors (U07 remains data-driven pending); p72 reports search rules still behind existing RuleHooks at delivery and p16 WIP branch integrates further search work; unresolved Base FText placeholders remain. |
| `SEARCH-02` | `missing` | `verified_documented_limitation` | `p59`, `p06` | p59 proves CS_EVENT_060_00 is an unreachable dead reference and T_SRS_G_NoGradient is a real shipped texture; p06 confirms no alias/invention and requires binding the real texture. The 'missing' classification is corrected rather than patched with invented content. |
| `SEARCH-03` | `unknown` | `partially_addressed_on_branch` | `p06`, `p41`, `p16` | p06 recovers assignment-generation rules and vectors with explicit remaining probes (U04/U07 etc.); p41 dossier and p16 WIP branch add evidence; native policies are still not claimed fully verified. |
| `SEARCH-04` | `unwired` | `still_open` | `p28`, `p06` | Search runtime is not wired into the PS4 ELF; p28 is WIP and unmerged, so the PS4 entry cannot yet run search. |

### `scoring_result` - Scoring / result

p07 recovered scoring/difficulty/result logic (15 resolved, 15 partial, 408 vectors); p72 implemented proven scoring U01/U02; p16 WIP integrates the remaining modules; result composition and PS4 wiring stay open.

Evidence tasks: `p07`, `p72`, `p42`, `p16`, `p18`. Counts: `resolved_on_branch`=0, `partially_addressed_on_branch`=4, `verified_documented_limitation`=0, `hardware_pending`=0, `still_open`=0.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `SCORE-01` | `unknown` | `partially_addressed_on_branch` | `p07`, `p72`, `p42`, `p16` | p07 classifies H1-H10/U01-U20 (15 resolved, 15 partial) and p72 implements proven U01/U02 with a 49-entry rule contract while leaving remaining Scoring U03-U20 behind ScoringHooks; p16 WIP continues integration. |
| `SCORE-02` | `placeholder` | `partially_addressed_on_branch` | `p18`, `p42`, `p59` | p18/agent-45 implement the native WB_OverkillBonus 4-node renderer using a real texture and p42 narrows H9, but p59 still records deck gaps (4/16 blocked) and the '+28' placeholder/Layout closure is not fully evidenced. |
| `SCORE-03` | `placeholder` | `partially_addressed_on_branch` | `p10`, `p42` | p10 resolves WB_Choise/HandCheckButton to the real cooked package and p42 locates native HandCheckButton handlers; adapter conventions/result composition remain partly unconfirmed. |
| `SCORE-04` | `unknown` | `partially_addressed_on_branch` | `p07`, `p42`, `p20` | p07 recovers result-screen logic and p42 supplies the dossier; p20 full host playthrough is a WIP branch (486a7c4) without a final report, and console verification is absent. |

### `fam_tricks` - Fam / tricks

p08 recovered the Fam runtime/cut-in model, p59 classified all 20 manifest gaps, p72 implemented proven Fam cut-in rules, and p23 adds a real-asset 3D flipbook/cut-in renderer on host with PS4 driver. Runtime wiring and console validation remain open.

Evidence tasks: `p08`, `p59`, `p43`, `p72`, `p23`, `p57`, `p24`. Counts: `resolved_on_branch`=1, `partially_addressed_on_branch`=3, `verified_documented_limitation`=0, `hardware_pending`=0, `still_open`=0.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `FAM-01` | `unknown` | `partially_addressed_on_branch` | `p59`, `p43`, `p08` | p59 classifies all 20 fam_runtime_manifest gaps individually with handling/probes and p43/p08 add recovered evidence; BP bytecode gaps and engine/plugin runtime parity remain open. |
| `FAM-02` | `unknown` | `resolved_on_branch` | `p08`, `p59`, `p72`, `p43` | p08 recovered the FamTrickCutIn entry condition (serialized entry condition FamTrickCutIn == None); p59 confirms the ctor default [rbx+0x38]=0 Equal/None polarity; p72 implements the recovered condition mapping. |
| `FAM-03` | `assumption` | `partially_addressed_on_branch` | `p59`, `p43`, `p08` | p59/p43 classify the loop distribution (MediaPlayer enabled 36, UseMediaPlayerSetting 23 default loop=false with per-play override, Disabled 3; flipbook true/false 4/6); the media_player_setting_unresolved runtime default remains documented, not resolved. |
| `FAM-04` | `missing` | `partially_addressed_on_branch` | `p23`, `p57`, `p24`, `p61` | p23 implements a real-asset 3D path (GLB loader, material library, flipbook resolver, CPU reference rasterizer, GNM 3D sink + PS4 driver) with p61/p57 supporting evidence and p24 texture upload; full runtime integration and console execution remain pending. |

### `eventscript_flows` - EventScript flows

p09/p17 recovered and implemented the EventScript VM (173 command classes, 53 conditions, 4 BP programs) and execute all 126 decoded scripts on host; p59 resolves the missing target semantics. PS4 ELF wiring is not delivered.

Evidence tasks: `p09`, `p17`, `p59`, `p54`, `p70`, `p28`. Counts: `resolved_on_branch`=1, `partially_addressed_on_branch`=1, `verified_documented_limitation`=1, `hardware_pending`=0, `still_open`=1.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `EVT-01` | `unknown` | `resolved_on_branch` | `p09`, `p17`, `p54` | p09 recovered the 173 EventScript command classes (12 CBS, 157 BCS, 4 BP) and p17 dispatches all 173 classes including the four previously generic Blueprint command classes decoded from cooked Kismet bytecode (4 BP programs), executing all 126 decoded scripts on host. Residual: 4 stale generic BP catalog rows remain as a non-failing p17 gate WARN, not a dispatch fallback. |
| `EVT-02` | `missing` | `verified_documented_limitation` | `p59`, `p09`, `p17` | p59 proves CS_EVENT_060_00 is an unreachable dead reference; p09/p17 keep it unresolved without alias, honor the DemoBuild false short-circuit, and remove the default diagnostic+continue assumption for this path. |
| `EVT-03` | `assumption` | `partially_addressed_on_branch` | `p09`, `p17`, `p38` | p09/p17 recover Jump label/index handling and condition evaluation; p17 still lists residual stale generic BP catalog rows and catalog-only classes as follow-ups, so generic routing is not fully proven for every class. |
| `EVT-04` | `unwired` | `still_open` | `p17`, `p28` | EventScript VM/router is still not wired into the PS4 ELF entry; p28 is a WIP branch and p29 only adds markers, so the PS4 entry cannot run EventScript yet. |

### `saves_settings` - Saves / settings

p12/p45/p73 recovered and implemented the real GVAS/BCS save and INI settings codecs with typed defaults; p27 fixed the PS4 save root and atomic Orbis I/O. Console save validation and device markers remain pending.

Evidence tasks: `p12`, `p73`, `p27`, `p45`, `p19`, `p65`, `p29`. Counts: `resolved_on_branch`=1, `partially_addressed_on_branch`=3, `verified_documented_limitation`=1, `hardware_pending`=0, `still_open`=0.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `SAVE-01` | `assumption` | `resolved_on_branch` | `p12`, `p73`, `p45` | p12 recovered the six typed BCS schemas with CDO-verified defaults (PlayerLevel=1, Difficulty Normal, etc.) and INI key/value forms; p73 implements typed codecs for BCS_GameUserSettings (18 props) and BCS_SaveGame (46 props), replacing clean-room guesses and string-token save types on the branch. |
| `SAVE-02` | `unknown` | `partially_addressed_on_branch` | `p73`, `p12`, `p45` | p73 implements typed BCS_SystemSaveGame (2 props) and full GVAS tagged-property grammar; AchievementPending_EOS.sav and keyMappings/keySwaps semantics are not shown recovered in wave-5 reports and remain open. |
| `SAVE-03` | `limitation` | `verified_documented_limitation` | `p73`, `p12`, `p27` | Wave-5 p12/p73 implement the real native GVAS/INI save format layer (typed BCS_SaveGame 46 props, BCS_SearchSaveState 12, BCS_SystemSaveGame 2, BCS_GameUserSettings 18; 20 pinned GVAS vectors; 73 tests), replacing the clean-room JSON slot format; no wave-5 report defines migration of obsolete clean-room host slots as a shipped-game requirement, so this is a clean-room-format artifact rather than a port defect (old wave-4 host saves are not migrated). |
| `SAVE-04` | `unknown` | `partially_addressed_on_branch` | `p27`, `p65`, `p82`, `p29` | p27 fixes the canonical save root to /data/DrunkenGoddessReflux (removing the doubled save/save level), adds Orbis sceKernel* I/O with atomic .tmp+fsync+rename, and p29 branch wires saves markers; console verification and branch integration are still pending. |
| `SAVE-05` | `unknown` | `partially_addressed_on_branch` | `p73`, `p12`, `p45` | p73 implements typed codecs for BCS_SaveGame (46), BCS_SearchSaveState (12), BCS_SystemSaveGame (2) and BCS_GameUserSettings (18) with recovered defaults, plus p45/p12 dossiers; residual probe-level schema questions remain documented. |

### `input` - Input

p11 recovered input mapping/navigation/replay; p27 adds ReplayRuntimeInput and replaces the window_ps4 stub; p19 adopts recovered navigation timing; p51 adds the replay runner. Captured corpus and hardware validation remain pending.

Evidence tasks: `p11`, `p27`, `p51`, `p19`, `p65`, `p29`. Counts: `resolved_on_branch`=1, `partially_addressed_on_branch`=1, `verified_documented_limitation`=1, `hardware_pending`=1, `still_open`=0.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `INPUT-01` | `placeholder` | `partially_addressed_on_branch` | `p51`, `p19`, `p27`, `p11` | p51 delivers the host replay runner/JSONL emitter, p19 wires DGRP v1 record/replay and p27 adds ReplayRuntimeInput --replay; a real captured game-input corpus is still not evidenced (only placeholder_demo/synthetic fixtures). |
| `INPUT-02` | `unknown` | `hardware_pending` | `p11`, `p27`, `p82`, `p29` | p11 recovered concrete DS4 mapping/navigation/repeat defaults and p27 wires real input polling; physical DS4 deadzone/repeat verification and the pad marker require console hardware (p29 branch wires the marker). |
| `INPUT-03` | `placeholder` | `resolved_on_branch` | `p27` | p27 replaced the src/platform/window_ps4.cpp boundary stub with a real PS4 window backend. |
| `INPUT-04` | `limitation` | `verified_documented_limitation` | `p11`, `p46` | Vibration, light bar, multi-pad, touchpad gestures, gyro and PS button remain explicitly out of scope in p11/p46; no wave-5 branch claims them. |

### `renderer` - Renderer

p21 enabled GNM ON by default with 5 validated .sb shaders; p22/p23/p24 deliver real-asset 2D, 3D and texture-upload paths; p27 replaces the window stub. No console frame has been presented and lighting/postprocess/particles remain open.

Evidence tasks: `p21`, `p22`, `p23`, `p24`, `p27`, `p67`, `p60`, `p61`. Counts: `resolved_on_branch`=1, `partially_addressed_on_branch`=3, `verified_documented_limitation`=0, `hardware_pending`=0, `still_open`=0.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `REND-01` | `missing` | `partially_addressed_on_branch` | `p23`, `p24`, `p62`, `p61` | p23 adds a real-asset 3D pipeline (meshes/materials/flipbooks/GNM 3D sink) and p24 implements compressed BCn texture upload planning/backend; lighting/postprocess/particles and full runtime integration remain open and console validation is pending. |
| `REND-02` | `placeholder` | `resolved_on_branch` | `p21`, `p67`, `p30` | p21 built and validated 5 real GNM .sb shaders (validate_sb 5/5, manifest 604c4ca8...) and switched runtime/full-package scripts to DG_RENDER_PS4_GNM=ON default; p67 extends the shader bank and p30 build-info records render_ps4_gnm=ON. |
| `REND-03` | `placeholder` | `partially_addressed_on_branch` | `p27`, `p22`, `p60`, `p61`, `p30` | p27 replaced the window_ps4.cpp stub; p22/p23/p60/p61 build GNM PS4 targets (demo ELFs, 3D driver) and p30 packages a GNM-ON ELF, but no on-console frame has ever been presented. |
| `REND-04` | `unknown` | `partially_addressed_on_branch` | `p21`, `p22`, `p67`, `p25` | p21 locally built/validated the .sb binaries and GNM ELFs/PKGs (no hosted CI re-run observed on Windows agents); console execution of firstlight/2D/3D demos remains unexecuted. |

### `packaging` - Packaging

p21/p66/p84/p30 built the GNM-ON full-mode wave-5 toolchain and final local PKG v2/bundle-v2 metadata (2,681 entries, 2,574,843,904 B PKG verified 161/161). GitHub v2 releases were still uploading at snapshot and p30 is not merged/done.

Evidence tasks: `p30`, `p66`, `p84`, `p21`, `p37`, `p63`. Counts: `resolved_on_branch`=0, `partially_addressed_on_branch`=4, `verified_documented_limitation`=1, `hardware_pending`=0, `still_open`=0.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `PKG-01` | `unknown` | `partially_addressed_on_branch` | `p30`, `p66`, `p84`, `p37` | p30 reports final local full-mode PKG v2 (2,574,843,904 B, sha256 9fa31ab5..., 2 parts, pkg_validate 28/0, extract 106/106, verifier 161/161) and bundle v2 metadata on 744040a; at 14:53:49Z GitHub ps4-fake-pkg-v2.0 listed 7/7 assets (2,574,936,406 B) and bundle-uniform720-v2 listed 102/102 expected assets (2,564,463,802 B, exact payload+metadata arithmetic), but remote hashes were not re-downloaded by agent-11 and p30 is claimed/unmerged with no report on branch. |
| `PKG-02` | `drift` | `partially_addressed_on_branch` | `p84`, `p30`, `p37`, `p66` | p84 plan and p30 branch commit bundle-v2 metadata (lock 21,630 B f5ca5af2..., manifest e74af7a2..., index aa97b981..., SHA256SUMS 294a0307...; reference totals 2,563,189,791 B) independently reproduced by agent-37; old analysis/bundle lock/budget drift files are not rewritten by p30 and excluded asset classes remain per p84. |
| `PKG-03` | `limitation` | `verified_documented_limitation` | `p84`, `p30` | p84/p30 bundle v2 uniform720 totals 2,563,189,791 B within the 2,684,354,560 B budget (headroom 121,164,769 B); the action video variant remains over budget by design (117,301,867 B over), so only uniform720 is packaged. |
| `PKG-04` | `unknown` | `partially_addressed_on_branch` | `p21`, `p25`, `p63`, `p33` | p21/p25/p63 locally built GNM apps and the dg_ps4_video_smoke ELF/PKG; hosted build-ps4.yml jobs/artifacts were still not observed by Windows agents (p21 handoff), and s15 probe build is not evidenced in wave-5 reports. |
| `PKG-05` | `placeholder` | `partially_addressed_on_branch` | `p21`, `p30`, `p25`, `p33` | p21 switched build scripts to GNM ON default and p30's build-info records render_ps4_gnm=ON with 5 staged .sb; package icon0 for the runtime v2 PKG is not evidenced as derived from real original art (p25 only generated a procedural 512x512 icon0 for the video smoke). |

### `telemetry` - Telemetry

p82 froze the 12-gate/48-marker contract, p36 hardened device scripts (selftest 116/116), p29 branch wires canonical markers into ps4_entry, p31 attempted hardware validation (0 consoles, 0 PASS/12 PENDING). No console evidence exists.

Evidence tasks: `p82`, `p36`, `p31`, `p29`, `p68`, `p81`, `p34`. Counts: `resolved_on_branch`=0, `partially_addressed_on_branch`=2, `verified_documented_limitation`=0, `hardware_pending`=2, `still_open`=1.

| ID | Register kind | Disposition | Wave-5 evidence | Rationale |
| --- | --- | --- | --- | --- |
| `TELE-01` | `assumption` | `hardware_pending` | `p81`, `p34` | p81 provides host perf/memory baselines and p34 measures host speedups/memory budgets (PS4 build path confirmed), but the startup budget values and 2,496 MiB video memory hard cap remain planning assumptions until measured on console. |
| `TELE-02` | `unwired` | `partially_addressed_on_branch` | `p82`, `p36`, `p26`, `p29` | p82 froze 12 gates/48 markers and stale expectations; p36 hardened manifest/capture/signoff checks (selftest 116/116); p29 branch adds canonical emitters (audio/pad/video/saves/console_commands/cleanup/MEMORY/fatal) in ps4_entry/ports, but p29 is unmerged and no console run exists. |
| `TELE-03` | `unknown` | `hardware_pending` | `p31`, `p68`, `p36` | p31 attempted hardware validation: 8,186 hosts x 4 ports = 32,744 attempts, 0 open endpoints, 0 PASS / 12 PENDING / 0 FAIL; p36 recheck also 0 endpoints; p68 emulator attempts are host-only and explicitly not hardware evidence. |
| `TELE-04` | `drift` | `still_open` | `p82`, `p36`, `p33`, `p29` | docs/ps4/device_testing.md still describes the stale 3-milestone shell on main and is untouched by p33; p82 recorded STALE-01..16 and p29's branch fixes are unmerged, so the drift remains on the tree. |
| `TELE-05` | `unknown` | `partially_addressed_on_branch` | `p27`, `p65`, `p31` | p27 implements atomic save I/O with fsync+rename and the canonical PS4 save root; telemetry single-writer append and no-fsync flush assumptions remain unvalidated on hardware (p31 blocked). |

## 9. Release-gate inputs (`docs_claims` component)

- Component-shaped evidence: `analysis/release_gate/docs_claims_agent11.json` (`schema dgps4.p85.docs-claims-component.v1`).
- Recommended/honest component status: **`BLOCKED`**.
- `release_ready`: `false`; `hardware_signed_off`: `false`; console gates 0 PASS / 12 PENDING / 0 FAIL.
- Expected `release_gate.py` result if the owner assembles `components.json` with this component unchanged:
  **`BLOCKED`** exit `2`. PENDING_CONSOLE (exit 3) requires every required host-side component to be PASS with verified evidence hashes; docs_claims is BLOCKED because the wave-5 docs/register updates are unmerged and p30 is claimed/unmerged with no report on branch, so the fail-closed gate must return BLOCKED (exit 2).
- Blockers attached to the component:
  - 0 wave-5 task branches are merged to origin/main @ b4cdd43c996259a14821763893b747446bc8d85f; all 79 done task branches and 6 claimed tasks cited here exist only on unmerged branches.
  - Canonical wave-5 docs/register updates are not on main: p33 docs reconciliation (agent-30/p33 @ b1cedfce), p29 docs fix (agent-18/p29 @ 719e5cba) and the p32 register rewrite (claimed, no owner branch at snapshot) are unmerged; docs/RELEASE_GAPS.md + analysis/release_gaps.json remain the historical wave-4 q08 register and main docs retain stale claims (agent-8 audit: 19 stale claims).
  - Hardware truth: 0/12 sign-off gates PASS, 12/12 PENDING, 0 FAIL; console_reachable=false; no verified device run dir exists (p31: 32,744 connection attempts / 0 endpoints; p36 recheck 0).
  - 66 register items reconcile to 9 resolved_on_branch (branch-only), 37 partially_addressed_on_branch, 7 verified_documented_limitation, 6 hardware_pending, 7 still_open; 8 top blockers: 6 partially addressed, 1 hardware_pending, 1 still_open, 0 resolved.
  - p30 release is published at snapshot but not finalized in git: both GitHub v2 releases listed all expected assets at snapshot (ps4-fake-pkg-v2.0 7/7 assets, 2574936406 B; bundle-uniform720-v2 102/102 assets, 2564463802 B, exact payload+metadata arithmetic); p30 is still claimed/unmerged with no reports/tasks/p30.md on branch; remote asset hashes were not re-downloaded by agent-11; hosted build-ps4.yml jobs were not observed.
- Component evidence hashes:
  - `release_gaps_wave5_evidence_agent11.json` sha256 `14f3d48b5fb05301df209e29d2462052ece111df60245fe7e4c9134935e0ddf0`
  - `release_gaps_wave5_agent11.json` sha256 `9ed09ed0a632800cd71fa7f87c76e40281a31b0726d6c4744af1995a0a6657a4`
- Owner assembly: copy `id`/`status`/`summary`/`blockers`/`evidence`/`details` from
  `analysis/release_gate/docs_claims_agent11.json` into `analysis/release_gate/final/components.json`, place the three JSON files
  (`release_gaps_wave5_evidence_agent11.json`, `release_gaps_wave5_agent11.json`, `docs_claims_agent11.json`)
  in the evidence dir and anchor their exact bytes + SHA-256 in `evidence_manifest.json` and/or
  `components.json.evidence_files`. Do not upgrade the status without re-running the tool on the merged tree.

## 10. Reproduce / verify

```powershell
python tools/ps4/release_gate/reconcile_release_gaps_agent11.py --check
python tools/ps4/release_gate/reconcile_release_gaps_agent11.py --verify-git --check
python tools/ps4/release_gate/test_reconcile_release_gaps_agent11.py
python tools/ci/check_release_gaps.py --root .
```

Next steps: p32 folds these dispositions into `analysis/release_gaps_wave5.json` and the canonical
`docs/RELEASE_GAPS.md`; agent-2 assembles `analysis/release_gate/final/components.json`; after branches are
merged (and rebuilt/re-tested) refresh `release_gaps_wave5_evidence_agent11.json` (new snapshot, baseline pins
and task heads) and re-run `--write --check --verify-git`.
