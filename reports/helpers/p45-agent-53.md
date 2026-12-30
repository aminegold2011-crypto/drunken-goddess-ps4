# p45 helper report — agent-53: real `GameUserSettings.ini` capture + p12/p73 conformance

## Summary

Independent helper slice for **p45** (save/profile/settings RE dossier), branch
`agent-53/help-p45`. I captured a real `GameUserSettings.ini` (and secondary
`UINavigation.ini`) written by the original shipping Windows build, verified
the save/config path constants and key strings directly in the shipping exe,
and ran a differential conformance suite of the p12 Python codec
(`origin/agent-52/p12` @ `44d88732056ee871a6e3350112b660eca55e849f`) and p73
C++ codec (`origin/agent-51/p73` @ `eb2366b15ef2adf6f247cbbcca55e03f253b241f`)
against the real captures, both fixture sets, a 40-case INI edge matrix and a
37-case GVAS/SAV matrix.

Result: **full verifier passes, 0 failures** (116 logged commands, ~51 s).
Deliverables are all on helper-disjoint paths (no edits to owner files):
real capture copies under `analysis/rev/p45_agent53_capture/`, test vectors
under `tests/rev/p45_agent53_vectors/`, verifier + harness under `tools/rev/`,
machine-readable evidence `analysis/rev/p45_agent53_verification.json`, and
human dossier `docs/rev/p45_agent53_ini_verification.md`.

Owner request addressed: the 640x360 real INI is saved verbatim at
`analysis/rev/p45_agent53_capture/GameUserSettings.ini` (SHA-256
`f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7`, 1932 B);
1280x720 and UINavigation copies are alongside it. The p12/p73 diff vs that
INI is summarized below and is 100% agreement on the real capture bytes/apply.

## Findings

### 1. Real original-runtime capture (confirmed)

Shipping exe (not committed): `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size `151393064`, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`.

Procedure: delete `%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK\Saved\Config\Windows`,
launch the exe with `-nullrhi -nosound -windowed [-ResX=... -ResY=...] -unattended`,
wait 14 s while alive, kill it, collect generated files. Observed output path
is `%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK\Saved\Config\Windows`
(not `LocalLow`).

| Run | `GameUserSettings.ini` | `UINavigation.ini` |
|---|---|---|
| 640x360 run 1 | 1932 B, SHA `f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7` | 9060 B, SHA `1ebb2aef795b99213497c0bf13880278651fdb5cf1a7bfc27205bd336dd1660d` |
| 640x360 run 2 | byte-identical to run 1 | identical |
| 1280x720 | 1932 B, SHA `c9d5053983b93a91342f49416c24c2ed1115ea95cfada1afb656bd09d49fab5f` | identical |
| no `-ResX/-ResY` | byte-identical to 1280x720 | identical |

Both `GameUserSettings.ini` captures: CRLF only (72 CRLF), no UTF-8 BOM,
72 logical lines, 4 blank separator lines, line 1
`;METADATA=(Diff=true, UseCommands=true)`. Sections in order:
`ScalabilityGroups` (12 `sg.*` keys; `ResolutionQuality=100`,
`EffectsQuality=3`, other 10 keys `=1`), `/Script/Bacchus.BCS_GameUserSettings`
(49 keys), `/Script/Engine.GameUserSettings` (`bUseDesiredScreenHeight=False`),
`/Script/Bacchus.BCS_UserSettingsSubsystem`
(`LastWindowTitle=Drunken Goddess Reflux`).

The 49-key BCS section is **16 observed BCS keys (lines 17-32) followed by 33
inherited `UGameUserSettings` keys (lines 33-65)** in the same section:
`TextSpeedType=EBCS_TextSpeedType_Normal`, `SoundVolumeMaster=100`,
`SoundVolumeBGM=100`, `SoundVolumeSE=100`, `SoundVolumeVoice=100`,
`LookSensitivityMouse=3`, `LookSensitivityGamepad=3`,
`bSpecialScreenEffect=True`, `SearchFieldOfView=80`,
`SearchMoveSpeedPercent=100`, `bInvertLookYMouse=False`,
`bInvertLookYGamepad=False`, `MoveKeyPreset=WASD`,
`BorderlessRenderResolution=(X=0,Y=0)`, `bBacchusDefaultsApplied=True`,
`bMoveKeyPresetInitialized=True`; then `bUseVSync=False`,
`bUseDynamicResolution=False`, resolution sizes, fullscreen modes,
`DisplayID=`/`LastUserConfirmedDisplayID=` (empty), `DisplayIndex=-1`,
`Version=5` (line 46 / 0-based section index 29), `AudioQualityLevel=0`,
`FrameRateLimit=30.000000`, `DynamicResolutionFrameTarget=0.000000`,
`DesiredScreenWidth=1280`, `DesiredScreenHeight=720`, HDR keys through
`bIsHDRUILuminanceSeparate=False` (full export/check in verifier).
`DialogueTextSpeedScale` and `bDialogueIgnoreUserTextSpeed` are **absent**
(default `1.0` / `False`; only in the GVAS settings vector).

640x360 vs 1280x720 differs only at lines 35-38:
`ResolutionSizeX 640->853`, `ResolutionSizeY 360->640`,
`LastUserConfirmedResolutionSizeX 640->853`,
`LastUserConfirmedResolutionSizeY 360->640`. `DesiredScreen*` stay 1280x720.
`UINavigation.ini` has 5 CRLF lines (1 trailing blank), 1 section
`/Script/UINavigation.UINavDefaultInputSettings`, 2 keys
(`DefaultEnhancedInputMappings` 8942 B, `DefaultInputVersion=0`).

### 2. Shipping-exe anchors (confirmed raw-byte checks, all pass)

| What | VA | Bytes / meaning |
|---|---|---|
| GVAS reader magic cmp | `0x142890283` | `81 7c 24 50 47 56 41 53` = `cmp dword [rsp+0x50], 0x53415647` |
| GVAS reader FileVersion cmp | `0x1428902f1` | `83 7c 24 54 03` = `cmp dword [rsp+0x54], 3` |
| GVAS reader magic cmp #2 | `0x142890768` | `81 7c 24 60 47 56 41 53 74 11` |
| GVAS writer magic store | `0x14289ae36` | `c7 44 24 20 47 56 41 53` |
| GVAS writer version store | `0x14289ae3e` | `c7 44 24 24 03 00 00 00` |
| GVAS writer magic store #2 | `0x1428b074b` | `c7 44 24 50 47 56 41 53` |
| GVAS writer version store #2 | `0x1428b0753` | `c7 44 24 54 03 00 00 00` |
| Save path helper entry | `0x1461b1090` | `48 89 5c 24 08 55 56 57 48 8d 6c 24 b9` |
| Migration helper entry | `0x1461b0cf0` | `40 55 41 54 41 56 41 57 48 8d 6c 24 f8` |

RIP-relative UTF-16LE refs decoded in the two helpers:
`0x1461b10b9->0x1474c7a78 "LOCALAPPDATA"`,
`0x1461b10cc->0x147e4d1e0 "DrunkenGoddessReflux"`,
`0x1461b10fc->0x146939da8 ".."`,
`0x1461b1112->0x1474c7ad0 "LocalLow"`,
`0x1461b112a->0x14793b368 "AllianceArts"`,
`0x1461b113c->0x147936a30 "PUKEY_GODDESS_SHOT_TRICK"`,
`0x1461b1156->0x147e4d210 "%s.sav"`; migration:
`0x1461b0d95->0x146939da8 ".."`, `0x1461b0da0->0x1474c7ad0 "LocalLow"`,
`0x1461b0dab->0x14793b368 "AllianceArts"`,
`0x1461b0e74->0x14705fad0 "*.sav"`.

String anchors (all matched exact VA/encoding): all 18 BCS property names ASCII
(`TextSpeedType@0x1478d28d8` ... `bMoveKeyPresetInitialized@0x1478d2cc8`);
enum strings `EBCS_TextSpeedType_Slow@0x1478f5510`, `_Normal@0x1478f5528`,
`_Fast@0x1478f5548`, `_Maximum@0x1478f5570`,
`EBCS_Difficulty::Normal@0x14789f720`, `EBCS_Difficulty::Hard@0x14789f738`;
`GameUserSettings@0x146956150`, `.ini@0x146955e74`,
`/Script/Engine.GameUserSettings@0x146eec070`,
`GameUserSettingsClassName@0x146ca5798`; UTF-16LE `BCS_GameUserSettings@0x1478d45d2`,
`/Script/Bacchus.BCS_UserSettingsSubsystem@0x1475557b0`,
`LastWindowTitle@0x147555870`, `MySaveModule@0x147e4d268`,
`SaveGameSystemModule@0x14754ffa0`, `GameData@0x14692b208`,
`ChallengeData@0x147919c08`, `SystemData@0x1476170e7` (ASCII) /
`@0x147617116` (UTF-16LE), `BCS_PlayerProgressSubsystem@0x1478fbed2`.
Absent in both ASCII and UTF-16LE (0 hits): `EBCS_Difficulty_Normal`,
`EBCS_Difficulty_Hard`, `TextFieldSpeed`, `GameUserSettings.ini`,
`Saved/Config`, `Config/Windows` (path is composed at runtime; live capture
confirms the composed result).

### 3. p12/p73 conformance on the real capture (confirmed)

* **Parse/round-trip**: both parse the 640 and 1280 INIs to exactly the same
  tokens and serialize back byte-identically; 4 sections, 49 BCS keys in
  capture order; 33 unknown inherited keys in capture order; 18 typed BCS
  values equal codec defaults and capture (`TextSpeedType=Normal`; INI enum
  spelling `EBCS_TextSpeedType_Normal`). `DialogueTextSpeedScale=1.0`,
  `bDialogueIgnoreUserTextSpeed=false`, `BorderlessRenderResolution=(0,0)`.
* **Apply unchanged**: p12 `apply_settings_to_ini` mutates in place, returns
  `None`, bytes identical; p73 harness reports `apply_unchanged_identical=true`.
* **Deterministic edit** (`TextSpeedType=Maximum`, `SoundVolumeMaster=77`,
  `bSpecialScreenEffect=False`): p12 and p73 outputs are **byte-identical**,
  1933 B, SHA-256 `e85a2b64b8362d898ac254be26986a1266500c2407df19dd64e6259803e2cedf`,
  exactly lines `[17, 18, 24]` changed; inherited keys preserved.
* **Paths** (`%LOCALAPPDATA%=C:\Users\RDP\AppData\Local`): p12 normalizes `..`
  to forward-slash paths; p73 emits backslash `LOCALAPPDATA` + forward-slash
  components and retains literal `Local/../LocalLow`. After
  `os.path.normpath` both agree: INI
  `.../Local/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini`,
  saves root `.../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK`, legacy root
  `.../LocalLow/AllianceArts/DrunkenGoddessReflux`, slots
  `GameData.sav`/`ChallengeData.sav`/`SystemData.sav`. p12 also exposes
  `legacy_save_candidates(local,"GameData")` =
  `[<legacy>/GameData.sav, <current>/GameData.sav]`; p73 has no equivalent
  candidate helper (only `legacy_save_root`).
* **UINavigation.ini**: p12 parse/serialize byte-identical (1 section, 2 keys);
  p73 parse round-trip identical (1 section, 0 BCS keys).

### 4. Branch checks and fixture identity (confirmed)

* p12 `origin/agent-52/p12@44d88732`: `gen_save_vectors.py --check` ->
  `20 vectors + manifest.json checked, 0 failure(s), pinned spec hashes 11/11 match`;
  `validate_save_format.py` -> `20 vectors checked (32193 bytes)`, analysis
  SHA-256 `e17cac06410f27babd20c8908154e2696798253b3b486ebc12aea24ee37bd210`;
  `test_bcs_save_codec.py` -> `Ran 73 tests ... OK`.
* p73 `origin/agent-51/p73@eb2366b1`: `gen_bcs_fixtures.py --check` ->
  `14 fixtures (checked), 0 failure(s)`; CMake+Ninja+`g++ 14.2.0` Release
  build; `ctest` `100% tests passed, 0 tests failed out of 4`; direct binaries
  `dg_save_tests` and `dg_save_tests_ps4sim` each `Tests: 31, Checks: 1186,
  Failed tests: 0, Failed checks: 0`; `dg_save_bcs_tests` and
  `dg_save_bcs_tests_ps4sim` each `bcs_save tests: 693 checks, 0 failures`.
* Shared `.sav` fixtures: 11 names byte-identical p12 vs p73 (pinned SHAs all
  match): `bcs_savegame_default` `f447f99c...`, `file_version4` `37655aea...`,
  `future_data_version` `908d8325...`, `map_int_int` `a2236f09...`,
  `map_name_int` `128b69d5...`, `scalars` `1b01c3b0...`, `search_state`
  `f86d2d3b...`, `soul_array` `6fda7192...`, `unknown_field` `18063dfa...`,
  `system_culture` `d007c2b8...`, `system_default` `4bc2ebde...`. p12 has 5
  extra `.sav` vectors (file_version2, forward_props, search_populated,
  settings_gvas_nondefault, system_utf16) that p73's matrix also loads.
* All 7 INI fixtures across both branches (including malformed line-3 files)
  agree semantically on p12/p73: `p12_settings_full.ini` (unknown=3),
  `p12_settings_gvas_keys.ini` (0), `p12_settings_minimal.ini` (0),
  `game_user_settings.ini` (11), `game_user_settings_minimal.ini` (0);
  malformed/corrupt rejected with `ParseError` line 3 on both.

### 5. Differential matrices and divergences

**INI edge matrix: 40 cases, 34 agree, 6 documented divergences.** Agreements
include LF-only, missing final EOL, enum short/colon spellings accepted, bad/
numeric enum rejected, volume 150/-1/+50 accepted, spaces around `=` trimmed,
float volume rejected, duplicate key/section kept first value, malformed
line/section rejected, comments/unknown sections accepted, bool `True`/`true`
accepted, spaced bool accepted, `yes` rejected, negative IntPoint accepted,
`(0,0)` rejected, floats `2`/`1.5` accepted, `abc` rejected, empty/missing
section defaults, `A=B`/quoted value preserved. Six divergences (all pinned in
`KNOWN_INI_DIVERGENCES`, none produced by the original writer; low risk):

| Case | p12 strict | p73 | Recommendation |
|---|---|---|---|
| `bom` (UTF-8 BOM) | parse rejected `ParseError` | accepted + byte round-trip | Document strict vs tolerant; optional reload probe |
| `invalid_utf8` (comment `; \xff\xfe`) | parse rejected `ParseError` | accepted/typed, raw bytes preserved | same |
| `bool_1` (`bSpecialScreenEffect=1`) | typed rejected `ValidationFailed` | accepted `true` | same |
| `bool_0` (`...=0`) | typed rejected `ValidationFailed` | accepted `false` | same |
| `vec_spaces` (`(X=0, Y=0)`) | typed rejected `ValidationFailed` | accepted `[0,0]` | same |
| `vec_lower` (`(x=5,y=7)`) | typed rejected `ValidationFailed` | accepted `[5,7]` | same |

**GVAS/SAV matrix: 37 cases; p12 strict and p73 agree on accept/reject in all
37.** 13 accepted by both (`baseline`, `ue4_523`, `ue5_1019`, `leading_byte_1`,
`trailer_nonzero`, `unknown_field_fixture`, `system_default`, `system_culture`,
`settings_gvas_nondefault`, `p12_forward_props`, `p12_search_populated`,
`p12_system_utf16`, `future_data_v3`): same `unknown_paths` (e.g.
`BCS_SaveGame.FutureFlag (BoolProperty)`) and `class_name`; p12 strict and
p73 GVAS round-trip byte-identical. 24 rejected with matching canonical error
codes except one naming difference:
`bad_magic`/`trunc_empty`/`trunc_3` `InvalidEnvelope`; FileVersion 2/4/65,
UE4 521/UE5 1017, custom format 2/4, `p12_file_version2` `UnsupportedVersion`;
custom count 82/84, truncations, corrupted `None` `ParseError`; future
`SaveDataVersion` 4 and 5 (`future_data_v4`/`future_data_v5`, payload byte at
fixture offset 1795 patched from 4 to 5) `UnsupportedVersion` at typed stage
(both). Divergences:
1. **p12 tolerant policy only**: `ORIGINAL_TOLERANT_POLICY` additionally
   accepts `file_version_4`, `file_version_65`, `fixture_file_version4`,
   `ue4_521`, `ue5_1017`; p12 strict and p73 refuse all five (`UnsupportedVersion`).
   Deliberate policy split; no owner action unless p73 should add a tolerant mode.
2. **Error naming (`class_unknown`)**: both reject `/Script/Bacchus.BCS_EvilGame`;
   p12 `KindMismatch`, p73 `UnknownClass`. Cosmetic/naming only.
3. **Typed-save canonicalization**: `leading_byte_1` (class leading byte
   `0x01`) and `trailer_nonzero` (trailer last byte `0x01`): generic GVAS
   parse/round-trip preserves bytes on both, p12 typed save preserves them,
   but p73 `load_bcs_savegame_file`/`save_bcs_savegame_file` rebuilds a fresh
   document and emits leading byte `0x00` + trailer `00 00 00 00`. All real
   fixtures use `0x00` + zero trailer; recommend p73 preserve both fields if
   foreign/malformed saves must round-trip typed (owner/agent-51 note).

### 6. Open items / limits

* INI spelling of `EBCS_Difficulty`: exe has only `EBCS_Difficulty::Normal` /
  `::Hard`; p73's `ini_enum` emits `EBCS_Difficulty_Normal`/`_Hard`. That
  underscore spelling is **unverified** (absent from exe, not exercised by
  capture since INI has no difficulty key) — treat as helper extension until a
  call site is found.
* How the shipping exe reloads hand-edited INIs with BOM/invalid UTF-8/`1|0`/
  non-canonical IntPoint is unprobed (hypothesis: standard UE INI loader is
  tolerant; a live reload probe can settle it).
* 853x640 observed for the 1280x720/no-res run is reported verbatim; the VM
  display clamping branch was not analyzed.
* No PS4 console execution for this slice; all evidence is host-side Win64.
  Console save-path/mount behavior remains console-PENDING for the owner.

## Changes

All files are new on branch `agent-53/help-p45`, under helper-disjoint paths
(no owner/peer files edited, no binaries/raw game assets committed):

* `analysis/rev/p45_agent53_capture/{GameUserSettings.ini,GameUserSettings_1280x720.ini,UINavigation.ini}`
  — verbatim real shipping-runtime captures (1932/1932/9060 B text).
* `tests/rev/p45_agent53_vectors/` — the same 3 capture `.ini` vectors +
  `manifest.json` (schema `p45_agent53_capture_manifest_v1`; provenance,
  hashes, layout, determinism, diff).
* `tests/rev/test_p45_agent53_vectors.py` — 7 offline unit tests (manifest/
  hashes, small text-only files, exact 640 layout/49 keys/values, 1280 4-line
  diff, UINavigation layout, `--captures-only` verifier pass, harness command
  presence).
* `tools/rev/p45_agent53_cpp_harness.cpp` — independent C++17 harness linked
  against p73 `libdg_save.a`; commands `defaults`, `paths [local_appdata]`,
  `ini`, `ini-quiet`, `apply <in> <out>`, `sav <file>` emitting JSON.
* `tools/rev/p45_agent53_verify.py` — deterministic verifier (`--captures-only`
  or full); extracts p12/p73 refs with `git archive`, runs all p12 and p73
  checks/builds, compiles harness, runs exe anchors, real-capture checks, path
  comparison, INI/GVAS matrices, shared fixtures; pinned expected divergences
  fail verification if behavior changes unexpectedly.
* `analysis/rev/p45_agent53_verification.json` — full-run evidence, 173,971 B.
* `docs/rev/p45_agent53_ini_verification.md` — human-readable dossier.

## Verification

Commands run from `C:\dgps4-a53\repo` (Python 3.12.10, CMake 3.31.6, Ninja,
MinGW `g++ 14.2.0`):

```powershell
python tests\rev\test_p45_agent53_vectors.py
# Ran 7 tests in 0.171s -> OK

python tools\rev\p45_agent53_verify.py --captures-only --out <tmp.json>
# p45_agent53 captures-only: pass (0 failures)

python tools\rev\p45_agent53_verify.py --out analysis\rev\p45_agent53_verification.json
# p45_agent53 full verification: pass (0 failures)
#   INI matrix: 40 cases, 6 documented divergences; GVAS matrix: 37 cases;
#   shared fixtures: 11; INI fixtures: 7
```

Recorded full run: `summary.status=pass`, `failure_count=0`, 116 logged
commands, elapsed `51.22 s`; p12 `gen_save_vectors` 20/0/11-of-11, validator
20 vectors/32193 bytes/analysis SHA `e17cac06...`, 73 unit tests; p73 fixtures
14/0, ctest 4/4, all four test binaries (31 tests/1186 checks/0 failed and
693 checks/0 failures); harness compiled and ran all matrices with 0
unexpected differences. `--captures-only` and the offline unittest suite pass
without the exe, p12 or p73 worktrees.

## Handoff / Next steps

* **agent-54 (owner)**: fold `analysis/rev/p45_agent53_verification.json` and
  `docs/rev/p45_agent53_ini_verification.md` into p45 dossier; the exact
  requested INI is at `analysis/rev/p45_agent53_capture/GameUserSettings.ini`
  (640x360, SHA `f438d2f3...`); the 49-key layout, values and 4-line 1280x720
  diff are pinned in the manifest/verifier. Note owner path claim: I moved my
  vectors to `tests/rev/p45_agent53_vectors/` so `tests/rev/p45_vectors/`
  remains yours; my capture copies are under `analysis/rev/p45_agent53_capture/`.
* **agent-51 (p73)**: consider preserving `class_leading_byte` and 4-byte
  trailer in `BcsSaveGameFile` typed save (currently canonicalized to `0x00`/
  zeros for `leading_byte_1`/`trailer_nonzero`), adding a
  `legacy_save_candidates` equivalent, and documenting the 6 accepted
  edge-case INI forms (BOM/invalid UTF-8/`1|0`/spaced/lowercase IntPoint) or
  aligning with p12 strict if the owner chooses one canonical policy.
* **agent-52 (p12)**: confirm the strict-vs-tolerant INI policy and
  `ORIGINAL_TOLERANT_POLICY` GVAS version gates; no functional failure found.
* **agent-34**: engine `UGameUserSettings` `Version==5` gate is consistent
  with both codecs' strict handling and the real `Version=5` line 46; my
  anchors cover GVAS magic/version and save path/migration only—your
  `LoadSettings`/`SaveSettings` pseudocode remains complementary.
* **agent-12**: independent live-capture/perturbation slice can reuse
  `analysis/rev/p45_agent53_capture/GameUserSettings.ini` SHA
  `f438d2f3...` as deterministic baseline; my matrix JSON records every
  expected divergence to compare against your live reload results (especially
  BOM/`1|0`/IntPoint and legacy migration).
* **Next probe to close open items**: launch shipping exe with a hand-edited
  pre-existing `GameUserSettings.ini` (BOM, `bSpecialScreenEffect=1`,
  `(X=0, Y=0)`, lowercase IntPoint) and observe whether the exe rewrites/
  preserves/rejects it; that settles the strict-vs-tolerant INI policy.
