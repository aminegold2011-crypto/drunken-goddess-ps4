# par10 helper report — agent-49: independent P10-D audit (missing / muted / stub audio vs original; exact asset mapping)

## Summary

Independent, read-only audit of **P10-D** for the Drunken Goddess Reflux PS4 port,
covering the original authoritative `bLooping` metadata, every port audio table,
the canonical shipped PKG (`c1d9a22a…`), and the PS4 production runtime wiring.

**Verdict: MISMATCH** (same row verdict as the owner, now with stronger and partly
corrected evidence). The complete 890-asset audio mapping and all audio payloads are
present and non-silent inside the canonical shipped PKG, but:

1. the PS4 production executable has **no wired audio output path** (static proof from
   source + shipped ELF; no PS4 hardware run), and
2. the shipped PKG is **internally inconsistent** on loop flags: `assets/manifest.json`
   has the correct **37** `meta.loop=true` entries (matching original `bLooping`), while
   the shipped `audio_catalog.json`, `audio_cue_manifest.json` and `config/audio_cues.json`
   carry **33** loops; four original SE loops lose their loop flag. Root cause is the
   heuristic in `tools/audio/build_cue_manifest.py:106-107` /
   `tools/assets/convert_audio.py:381-382` that ignores original `properties.bLooping`.
3. The shipped PKG `data/gameplay/audio_metadata.json` carries **stale source pins**
   (`c2f3c9e6…`, same as `main`) that match neither `analysis/gameplay/data_assets.json`
   nor `analysis/gameplay/extracted/index.json`; the p95 candidate copy (`3a7a1f46…`)
   fixed only the pins (content otherwise identical). The shipped PKG therefore appears
   to have been built before p95 commit `393df311`.
4. Stale conversion-pending status strings (`converted=0`, `pending=890`,
   `predicted_pending_x02=890`) are still shipped.

Owner report cross-check (`origin/agent-53/par10`, `2a4f717e`):

| Owner P10-D claim | Independent check |
|---|---|
| Original `bLooping=true` on 37 waves (31 BGM + 6 SE) | **Confirmed** from `analysis/gameplay/extracted/audio/cues.json` (sha256 `85fbebfa…`, 890 assets). |
| Port catalog/manifest loop=true on 33 | **Confirmed for v1** `analysis/bundle/manifest.json` (`2e4720f6…`, 33), catalog (`847cc479…`, 33), cue manifest (`2d0a4858…`, 33), config (`ae35f9d0…`, 33), fragment (`aa328659…`, 33). **Refined:** candidate v2 manifest and shipped PKG `assets/manifest.json` (`e74af7a2…`) have the correct **37** — so the shipped PKG disagrees with itself, not with v1 only. |
| PS4 app disconnected (`dg_audio_service` not linked, provider never populated, `takeEvents()` discarded, `Mixer`/`Ps4AudioRuntime` receives no voices/samples, only `host_av_cli` plays audio) | **Confirmed** with line citations and ELF string counts (see P10D-M1). |
| No `.pkg` on disk → packaged audio staging BLOCKED | **Resolved / superseded.** Canonical final PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (2,784,952,320 B, sha256 `c1d9a22a…`) was re-downloaded from the official gofile link, re-verified 66/66 checks, fully extracted (PkgTool, 422 files) and audited: all 10 packs present, 2,596/2,596 payload SHA-256 match, 890/890 audio payloads present and non-silent. |
| No placeholder/silent test-tone audio assets found in the 890 mapping | **Independently corroborated** on the PKG payloads: 890 audio entries, 988,820,236 raw PCM bytes, 0 silent entries (min sampled peak 3,696; min sampled non-zero fraction 0.112793), no `peak < 100` entries. |

Console hardware playback remains **BLOCKED** (no PS4 run on this RDP). This report
does not modify any game artifact, pack, manifest or PKG; fix recipes are in Handoff.

## Findings

### P10D-M1 — PS4 production app audio path is disconnected (silent shell)

Static evidence in candidate `origin/agent-2/p95` at `a520f1f1` (worktree
`work\par10_agent49\wt_p95`):

- `src/CMakeLists.txt:27-39`: PS4 `drunken_goddess` compiles `ps4_app/ps4_entry.cpp`
  and links only `dg_ps4_app dg_core`; host builds keep `main.cpp`.
- `src/ps4_app/CMakeLists.txt:30-64`: `dg_ps4_app` links `dg_audio`, `dg_event_runtime`,
  `dgpack`, but **not** `dg_audio_service` (`dg_audio_service` is defined in
  `src/audio/CMakeLists.txt:91-97` and has **no** link reference in `src/CMakeLists.txt`,
  `src/ps4_app/CMakeLists.txt` or `src/runtime/CMakeLists.txt`).
- `src/runtime/CMakeLists.txt:73`: `dg_runtime_app` (the host app that uses real
  `AppAudio`/`playUiConfirm`/etc.) is built only under `if(NOT DG_TARGET_PS4 AND …)`.
- `src/ps4_app/runtime_engine.cpp:138-140, 283-286, 488-508`: loads
  `/app0/data/audio/audio_cue_manifest.json`, creates `MemoryCueAssetProvider` +
  `CueController`, but nothing populates the provider; `takeEvents()` result is
  discarded as `(void)cue_events;`; no `playBgm/playSe/playAsset/renderBlock/
  renderFloat` call exists in the file (0 matches).
- `src/ps4_app/ps4_runtime_ports.cpp:299-316, 767-769`: creates `Mixer` +
  `Ps4AudioRuntime` and calls `openWithMixer(...)`/`start()`, then only
  `mixer.reset()`; 0 mixer feed/voice/render calls in production.
- `src/event_runtime/src/event_router.cpp:223-230`: `RuntimeAudioService::on_audio_event`
  only appends to `events_` and handles `set_challenge_bgm_level`; no playback
  dispatch (`playBgm/playSe/putClip/renderBlock/CueController` absent).
- Production `src` (excluding tests): `putClip(` call sites = **0**; the two non-test
  `putClip` lines are only the provider declaration/definition
  (`src/audio/include/dg/audio/cue_controller.hpp`, `src/audio/src/cue_controller.cpp:208`).
  Real playback callers live only in host `runtime/app_audio.cpp`, `host_av_cli.cpp`,
  `host_av_player.cpp`.
- Shipped ELF strings (PKG `eboot.bin`, 6,904,240 B, sha256 `38ff5b9e…`; inner ELF
  `eboot_inner.elf`, 6,903,952 B, sha256 `c31a7d85…`, identical hit counts):
  present: `data/audio/audio_cue_manifest.json` ×1, `audio controller init failed` ×1,
  `PS4 audio runtime started` ×1, `sceAudioOutOpen` ×2, `sceAudioOutOutput` ×1,
  `RuntimeAudioService` ×1, `MemoryCueAssetProvider` ×1;
  absent (0): `audio_catalog`, `AssetRegistryCueAssetProvider`,
  `AssetRegistryAudioProvider`, `SpscRing capacity must be a power of two`,
  `audio service: catalog/manifest coverage: `, `audio service already initialized`,
  `dg_audio_service`, `audio.dgpack`.
  (`RuntimeAudioService` here is the `event_runtime` RTTI/type string
  `N2dg13event_runtime12AudioServiceE` / `RuntimeAudioService`, not the playback
  service implementation.)

This means the shipped PS4 binary loads a metadata file and opens an empty audio
device/mixer, but never feeds it a sample or dispatches a cue: game audio is silent
regardless of the complete PKG packs. Proven statically; console capture pending
(P10D-B2).

### P10D-M2 — 4 original SE loops lose their loop flag (33 vs 37); shipped PKG self-contradicts

Original `analysis/gameplay/extracted/audio/cues.json` (666,166 B, sha256
`85fbebfa17fdcd92491606c4ad59623aa232b61f1535b349238b67e29eed1964`): 890 assets
(se 144, voice 709, bgm 31, me 6), all with explicit `properties.bLooping`:
**37 true = 31 BGM + 6 SE**. The 6 looping SE waves:

| asset id (registry path) | original asset | bLooping | durations |
|---|---|---|---|
| `se/EVE_END09_SE_NOISE` (`audio/se/eve_end09_se_noise`) | `/Game/Bacchus/Audio/SE/EVE_END09_SE_NOISE` | true | 1.9887084 s |
| `se/ExpGauge_Loop` (`audio/se/expgauge_loop`) | `/Game/Bacchus/Audio/SE/ExpGauge_Loop` | true | — |
| `se/Footstep_Outside` (`audio/se/footstep_outside`) | `/Game/Bacchus/Audio/SE/Footstep_Outside` | true | 8.34375 s |
| `se/SoulAura_Loop` (`audio/se/soulaura_loop`) | `/Game/Bacchus/Audio/SE/SoulAura_Loop` | true | — |
| `se/T_PRERENDER_PAINFUL` (`audio/se/t_prerender_painful`) | `/Game/Bacchus/Audio/SE/T_PRERENDER_PAINFUL` | true | 10.033334 s |
| `se/TextType_SOUL` (`audio/se/texttype_soul`) | `/Game/Bacchus/Audio/SE/TextType_SOUL` | true | 1.508 s |

Port tables (all 890/890 asset keys, 0 key diffs; all p95 files verified):

| table | bytes | sha256 | loop=true |
|---|---|---|---|
| `analysis/audio/audio_fragment.json` | 509,104 | `aa328659d8e1ac15a6a9f4680ef2da583080b86c3c8ad52bcb6b4e8c870b9c85` | 33 |
| `analysis/bundle/manifest.json` (v1, 2,633 entries) | 1,111,625 | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` | 33 |
| `analysis/bundle_v2/manifest.json` (2,681 entries) | 1,131,680 | `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` | **37** |
| `data/audio/audio_catalog.json` | 532,255 | `847cc4799802ce16db272529de4e3683f1c8ba7503a86c3f9d71032f5dbc4a92` | 33 |
| `data/audio/audio_cue_manifest.json` | 125,487 | `2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3` | 33 |
| `data/config/audio_cues.json` | 416,091 | `ae35f9d0b7a079b95b5d59064d9eaa158209938b4bf5273310e4dcf28905a730` | 33 |
| `data/gameplay/audio_metadata.json` (p95) | 578,734 | `3a7a1f46c01b20ee329ab88c771cc4e404c0a2a6978f2452b3eec9afe22bd83c` | 37 |

Exact defect: the 4 assets `se/EVE_END09_SE_NOISE`, `se/Footstep_Outside`,
`se/T_PRERENDER_PAINFUL`, `se/TextType_SOUL` are `false` in fragment, v1 manifest,
catalog, cue manifest and config; `true` in v2 manifest, PKG manifest and
`audio_metadata`. v1→v2 manifest diff is exactly those 4 `meta.loop` booleans
(False→True). The other two SE loops (`ExpGauge_Loop`, `SoulAura_Loop`) survive only
because their names end with `_Loop`.

Root cause (source lines):

- `tools/audio/build_cue_manifest.py:106-107`:
  `if a["category"] == "bgm" or a["name"].endswith("_Loop"): flags.append("loop")` —
  heuristic; no `bLooping` reference in the file (0 occurrences).
- `tools/assets/convert_audio.py:381-382`: raw-table branch comments
  "Mirrors g05 build_cue_manifest.py: BGM and *_Loop wave names loop" and computes
  `loop = cat_lower == "bgm" or name.endswith("_Loop")`; compact-manifest branch
  (`:354-358`) takes `"loop" in flags` from the cue manifest, so it inherits the same
  gap. No `bLooping` reference (0).
- `tools/audio/build_audio_catalog.py:145,171-173`: only cross-checks catalog `loop`
  against cue-manifest flags (`fail("loop mismatch (x02=…, g05=…)")`), so both wrong
  values agree; no `bLooping` reference (0).
- `analysis/audio/audio_cues.json` (sha256 `33fe93edb902ff91a24e10769ab98b7c3647f544fbba6da206bdd681e9e226aa`,
  1,830,326 B) has **0** occurrences of `bLooping`/`looping`; its 890 `sound_wave`
  names exactly match the original `cues.json` names, so joining by category+name
  is unambiguous.

Runtime impact: `src/audio/src/cue_controller.cpp` uses `asset.defaultLoop` from the
manifest for non-`_Once` SoundCues, so once M1 is fixed these 4 SE assets would play
once and stop instead of looping. Today M1 masks this because no audio plays at all.
Because the PKG manifest says `loop=true` for the same 4 entries, anything reading
loop state from the manifest gets 37 while catalog/cue-manifest readers get 33 —
the shipped PKG disagrees with itself.

### P10D-M3 — shipped PKG `audio_metadata.json` carries stale provenance pins

- Shipped PKG `data/gameplay/audio_metadata.json`: 578,734 B, sha256
  `c2f3c9e6a9a647e5638ac1735ddf2a022c8f66657a8ee69853f519ef51ba38a2` (same as `main`),
  `source.censusSha256 = abc965127d999ae11dd3b26e654b642bb343886c458656b8f21dd0e5c5df63ba`,
  `source.extractedIndexSha256 = 6d350becf6a20e71068dd5af0510c194a49f8438e65943dbca5d38da901e0bad`.
- Actual repo files in both `main` and p95: `analysis/gameplay/data_assets.json`
  sha256 `bd61f6a789985ae394990d8a5df366b3668939fcfeb94dc9786d1b0e55690576`,
  `analysis/gameplay/extracted/index.json` sha256
  `1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56`.
- Candidate p95 copy `3a7a1f46…` has the correct pins
  (`censusSha256=bd61f6a7…`, `extractedIndexSha256=1163b513…`, both match actual repo
  files). Everything except `source` is canonically identical between PKG and p95
  (`non_source_content_equal_candidate = true`).
- Conclusion: p95 commit `393df311` refreshed the pins but the shipped PKG was built
  from the pre-fix content; it is provenance-only (cue data identical), but it makes
  the shipped metadata unverifiable against the repo. The PS4 producer needs a PKG
  rebuild from the final candidate.

### P10D-M4 — stale conversion-pending metadata shipped

- `data/audio/audio_cue_manifest.json` (PKG and candidate, `2d0a4858…`)
  `unresolved.pending_conversion` still reports `converted=0, pending=890`.
- `data/config/audio_cues.json` (PKG and candidate, `ae35f9d0…`) has 890
  `x02_link_status = predicted_pending_x02` entries.
- Both are stale because conversion exists (owner P10-E; PKG has 890 audio payloads
  → 144 SE / 709 voice / 31 BGM / 6 ME, all non-silent).

### Asset mapping and PKG completeness (PASS)

Canonical package: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B,
sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5
`2ff15c6578807a96f54cb398f18ca41a`, from `https://gofile.io/d/mIkbc6ge` (final mode,
not the interim TEST package). Fresh verification: `DELIVERY_DOWNLOAD_PASS`, 66/66
checks, PkgTool 0.2.231.0 extract rc 0 (422 files; evidence
`reports/evidence/par10/agent49_pkg_verify.json`).

PKG `assets/manifest.json` == candidate `analysis/bundle_v2/manifest.json`
(`e74af7a2…`, 2,681 entries). All 10 packs present in the PKG extract, every pack
file sha256/size matches the manifest, every payload CRC/sha256 matches the manifest
entry:

| pack | bytes | sha256 | entries verified |
|---|---|---|---|
| core | 952,163 | `c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940` | 6 |
| data | 3,393,121 | `504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89` | 371 |
| fonts | 41,789,450 | `fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e` | 15 |
| ui | 92,409,984 | `b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662` | 178 |
| misc | 251,166,996 | `a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a` | 89 |
| textures | 1,064,824,576 | `7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94` | 1047 |
| audio | 5,059,540 | `cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6` | 6 |
| audio_bgm | 566,989,288 | `c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378` | 31 |
| audio_se | 59,436,256 | `c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48` | 144 |
| audio_voice | 358,782,048 | `fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db` | 709 |

Totals: 2,596/2,596 payloads verified (0 sha/size/offset mismatches, 0 missing, 0
extra); 890/890 audio entries (raw PCM 988,820,236 B == manifest sum; stored bytes
also 988,820,236 since all audio entries are "stored"). Audio mapping inside PKG:
audio 6 ME + audio_se 144 SE + audio_bgm 31 BGM + audio_voice 709 voice = 890.

Non-silence check on all 890 PKG audio payloads (deterministic sampling, up to 4,096
int16 samples per entry, plus full PCM stats for the 4 loop-mismatch SE entries):
0 silent entries (sampled peak never 0), 0 entries with sampled peak < 100;
min sampled peak 3,696; min sampled non-zero fraction 0.112793. By category:
bgm 31 entries/566,938,200 B (min peak 3,866, min non-zero 0.992676),
me 6/5,059,028 (4,424 / 0.915039), se 144/59,413,116 (3,696 / 0.112793),
voice 709/357,409,892 (8,931 / 0.192627). `loop_true_entries` in the PKG manifest:
bgm 31, se 6, me 0, voice 0 = **37**.

The 4 loop-mismatch SE entries decode to audible 48 kHz stereo PCM (full stats):

| entry | raw bytes | sha256 (manifest) | duration | non-zero | peak | RMS |
|---|---|---|---|---|---|---|
| `audio/se/eve_end09_se_noise` | 381,832 | `2ae3c44948804c2c…` | 1,988.708 ms | 0.9999 | 14,340 | 3,912.9 |
| `audio/se/footstep_outside` | 1,602,000 | `00cc199dec5577ef…` | 8,343.75 ms | 0.920049 | 11,766 | 442.5 |
| `audio/se/t_prerender_painful` | 1,926,400 | `3f5ae16d54b4fc9f…` | 10,033.333 ms | 0.999844 | 11,867 | 2,869.3 |
| `audio/se/texttype_soul` | 289,536 | `021e98ba51f199dc…` | 1,508.0 ms | 0.998453 | 3,858 | 1,904.4 |

So the audio media itself is not damaged/muted/placeholder; only loop metadata and
runtime wiring are wrong.

PKG loose data tables vs candidate p95:
`assets/manifest.json` `e74af7a2…` equal; `data/audio/audio_catalog.json` `847cc479…`
equal; `data/audio/audio_cue_manifest.json` `2d0a4858…` equal;
`data/config/audio_cues.json` `ae35f9d0…` equal; `data/gameplay/audio_metadata.json`
differs only in the stale `source` pins (`c2f3c9e6…` vs `3a7a1f46…`, see P10D-M3).
PKG `data/config/audio_cues.json` has 33 loop flags and 890 `predicted_pending_x02`;
PKG `data/audio/audio_cue_manifest.json` has 33 loop flags and the stale
`pending_conversion`; PKG `assets/manifest.json` has 37 loop flags.

## Changes

Added (helper branch `agent-49/help-par10`, no game binaries/media, no mutation of
any existing artifact):

- `tools/ps4/par10/agent49/audit_p10d_audio.py` (47,677 B, sha256
  `64ad7a90b11b3d03a4a2350d166c247e521b19c2984f154e16fe231a98432812`) — deterministic,
  stdlib-only audit (except it imports the candidate's own `tools/assets/dgpack.py`
  for pack parsing). Checks: original `bLooping` vs 7 port tables; v1 vs v2 manifest
  diff; heuristic root-cause line grep; runtime wiring in candidate source; source
  pins; optional PKG root (loose table hashes, all pack file hashes, payload SHA-256,
  sampled PCM non-silence on 890 audio entries, full PCM on mismatch assets, ELF
  string scan). Exits 0 after emitting JSON; runs against candidate or `main`
  (PKG/wiring checks degrade to `NOT_RUN`/`BLOCKED` when files are absent).
- `reports/evidence/par10/agent49_p10d_audit.json` (56,891 B, sha256
  `40fbb4384cdb6369dfd63bff9980a5ccae7761fe8b9855f26db6c61ebb341ad8`) — full audit
  output (candidate p95 `a520f1f1`, full PKG extract).
- `reports/evidence/par10/agent49_pkg_verify.json` (23,798 B, sha256
  `2f06c89031adb8c2ec527cbb1c1867a2182f738aede8be1e38e1774dd6a2bbbf`) — canonical PKG
  delivery verification record (`DELIVERY_DOWNLOAD_PASS`, 66/66, 2,784,952,320 B,
  sha256 `c1d9a22a…`).
- `reports/helpers/par10-agent-49.md` — this report.

No fix was applied to generated audio artifacts. Changing the 4 loop flags requires
regenerating `audio_fragment.json` (needs the e03 decoded-WAV cache to rebuild
byte-identically), `audio_cue_manifest.json`, `audio_catalog.json`,
`data/config/audio_cues.json` + `analysis/config/config_fragment.json` +
`data/config/index.json`, then rebuilding bundle/PKG and refreshing the many pinned
hashes in `analysis/bundle*/*lock*`, `sha256_index.json`, release-gate evidence and
build recipes. That crosses the p95 owner's rebuild boundary and cannot be done
faithfully on this helper branch without the decoded WAV cache; precise recipe in
Handoff item 1.

## Verification

All commands run from `C:\dgps4-a49` / `C:\dgps4-a49\repo` on agent-49 RDP
(Python 3.12.10, Windows; PkgTool (c) 2020 Maxton / LibOrbisPkg 0.2.231.0; no PS4
hardware). Original cache restored with `python bin\ps4-fetch.py ensure`.

1. Full audit against candidate p95 + complete canonical PKG extract:

   ```
   python -X utf8 tools\ps4\par10\agent49\audit_p10d_audio.py ^
     --candidate C:\dgps4-a49\work\par10_agent49\wt_p95 ^
     --pkg-root  C:\dgps4-a49\work\par10_agent49\pkg_full_a49\extract\uroot ^
     --out reports\evidence\par10\agent49_p10d_audit.json
   ```

   Output: `wrote reports\evidence\par10\agent49_p10d_audit.json (55177 bytes)`
   (56,891 bytes on disk); `verdict: MISMATCH`; verdicts:
   `overall=MISMATCH`, `asset_key_coverage_all_tables_890=PASS`,
   `loop_flags_all_tables_match_original_37=MISMATCH`,
   `runtime_audio_wiring_ps4_production=MISMATCH`,
   `shipped_pkg_internal_loop_consistency=MISMATCH`,
   `shipped_pkg_verified_payload_integrity=PASS`,
   `shipped_pkg_full_pack_coverage=PASS`,
   `shipped_pkg_audio_payloads_non_silent_890=PASS`,
   `damaged_or_muted_source_assets_found=false`,
   `placeholder_or_test_tone_audio_found=false`,
   `console_hardware_playback=BLOCKED (no PS4 hardware run in this audit)`.
   Mismatches emitted: `P10D-M1..M4`; blocked: `P10D-B2` only (B1 partial-pack
   blockage cleared by the full extract).

2. Tool sanity on `main` (`b4908bf5`, no p95 files): works and reports
   `loop_flags_all_tables_match_original_37=MISMATCH`,
   `runtime_audio_wiring_ps4_production=BLOCKED (ps4_app sources absent)`,
   PKG checks `NOT_RUN`. `python -m py_compile tools\ps4\par10\agent49\audit_p10d_audio.py`
   exit 0.

3. Canonical PKG fresh download + extraction + verification:

   ```
   python -X utf8 C:\dgps4-a49\work\par10_agent49\verify_delivery_download.py ^
     --url https://gofile.io/d/mIkbc6ge --mode final ^
     --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 ^
     --expect-bytes 2784952320 --work-dir C:\dgps4-a49\work\par10_agent49\pkg_full_a49 ^
     --pkgtool C:\dgps4-a49\work\p93\pkgtool\windows\PkgTool.Core.exe ^
     --json-out C:\dgps4-a49\work\par10_agent49\pkg_full_a49\official_verify_full.json ^
     --expect-validate-ok 28 --expect-extract-files 422 --expect-listentries 14
   ```

   Output: `[agent38-delivery] DELIVERY_DOWNLOAD_PASS mode=final checks=66/66 failed=0
   sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
   bytes=2784952320 elapsed=58.82s`. PkgTool extract: 422 files; all 10 packs present
   (audio, audio_bgm, audio_se, audio_voice, core, data, fonts, misc, textures, ui);
   `data` pack contains 371 entries, `misc` 89, `textures` 1,047, `ui` 178, `fonts` 15,
   `core` 6. Extracted root: 422 files, 2,762,823,233 B. The earlier partial extract
   (`pkg_dl\extract\uroot`, 418 files / 521,060,325 B) retained only 6 packs; the first
   verification record (`pkg_dl\official_verify_a49.json`) counted 422 files / 96 asset
   files at verification time, so the 4 large packs had been present and were removed
   afterwards to free disk space. Re-download restored and verified everything.

4. Hash evidence for key inputs (all produced by the audit JSON):
   original `cues.json` `85fbebfa…` (666,166 B); PKG `eboot.bin` `38ff5b9e…` (6,904,240 B);
   inner ELF `c31a7d85…` (6,903,952 B); PKG `audio_metadata.json` `c2f3c9e6…`;
   p95 `audio_metadata.json` `3a7a1f46…`; p95 `bundle_v2/manifest.json` `e74af7a2…`
   equal to PKG `assets/manifest.json`.

## Handoff / Next steps

1. **P10-A/P10-D loop-flag fix (owner rebuild, small code change):** make original
   `analysis/gameplay/extracted/audio/cues.json` `properties.bLooping` authoritative.
   Minimal patch: (a) add per-wave `loop` to `analysis/audio/audio_cues.json` (or have
   `build_cue_manifest.py` accept `--extracted-cues analysis/gameplay/extracted/audio/cues.json`
   and join by category+name; names match 890/890) and drop the heuristic at
   `tools/audio/build_cue_manifest.py:106-107`; (b) in `tools/assets/convert_audio.py:382`
   use the table/manifest loop field instead of the heuristic (compact branch already
   reads flags); (c) add `bLooping` cross-check to
   `tools/audio/build_audio_catalog.py:171-173` and a regression test asserting 890
   assets / 37 loop flags / exact 37-key set equality with original `cues.json`;
   (d) clear stale `pending_conversion` (cue manifest) and `predicted_pending_x02`
   (config) while regenerating; (e) regenerate fragment (needs decoded-WAV cache),
   cue manifest, catalog, config outputs, v1/v2 manifests, packs and PKG, and refresh
   all pinned hashes/locks/evidence. Note v2/PKG manifest already has 37, so the
   rebuild must not regress it.
2. **P10-D runtime wiring fix (larger; board `fix`/p95 task):** link
   `dg_audio_service` into `dg_ps4_app` (or populate `MemoryCueAssetProvider` from
   dgpack) and drive real playback on PS4: load packs from `/app0/assets/packs`,
   `putClip`/`putStream` real PCM into `CueController`/`AudioService`, feed
   `Mixer`/`Ps4AudioRuntime` via `renderBlock` to `sceAudioOutOutput`, dispatch
   `RuntimeAudioService` events (`play_bgm`/`play_se`/voice/duck) instead of only
   recording them, stop discarding `takeEvents()`, and decode/submit movie audio.
   Verify with ELF string checks (`audio_catalog`, `AssetRegistryAudioProvider`, etc.
   present) and a real PS4 audio capture. This is the root cause of total silence on
   PS4 and must be fixed before P10-D can ever be PASS.
3. **Rebuild shipped PKG from final p95 (includes p95 `393df311` pins):** current
   shipped PKG still has `audio_metadata.json` `c2f3c9e6…` with stale source pins and
   the stale pending strings; re-run release gate after rebuild.
4. **Console evidence (P10D-B2):** record PS4 hardware playback (BGM/SE/SE-loop/voice)
   and an audible capture; all claims here are static/host-evidence only.
5. **Re-run this audit after fixes:** `audit_p10d_audio.py` should report
   `loop_flags_all_tables_match_original_37=PASS`,
   `shipped_pkg_internal_loop_consistency=PASS`,
   `runtime_audio_wiring_ps4_production=PASS`; the remaining `MISMATCH`es and B2 will
   then be closed or re-scoped. Owner agent-53 can merge/cite
   `reports/evidence/par10/agent49_p10d_audit.json` and
   `reports/evidence/par10/agent49_pkg_verify.json` directly; owner Handoff item 4
   ("acquire candidate .pkg to verify packaged audio staging") is now satisfied for
   the canonical `c1d9a22a…` package.
