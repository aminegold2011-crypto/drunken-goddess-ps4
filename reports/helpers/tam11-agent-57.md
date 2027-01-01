# tam11 — Independent re-verification of the 10-override combo and IL audit (agent-57 helper)

## Summary

Agent-57 independently rebuilt the tam11 Roslyn harness on its own RDP
(`C:\taming`, 388 sources / 167 refs, Unity 6000.0.85f1 references, Roslyn
csc 4.14.0-3.26064.1) and reproduced the baseline exactly: **13,968 errors /
139 files with errors / 249 zero-error files / 226 zero-error-zero-marker
files**.

Verified owner branch `agent-18/tam11` at its final tip
`5478b0fcec6db6ca043245b73aa30b001ff7bfc8` (10 overrides + owner report):
independent compile **13,762 errors / 131 error files / 257 zero-error / 235
clean** (delta vs baseline: −206 errors, −8 error files, +8 zero-error, +9
clean). All **10 targets are 0 errors / 0 markers**, there are **0 error
regressions and 0 marker regressions**, only the 10 target files change
(378 of 388 .cs unchanged), and no non-target file's diagnostic set differs
from baseline (0 files). Every number matches the owner's
`taming/tam11/MANIFEST.json` and `COMPILE_EVIDENCE.json`; all 10 override
files match the manifest byte counts and SHA-256 hashes (10/10).

Also verified: earlier owner tip `3eaa0be9` (8 overrides) = 13,804 / 133 /
255 / 233, 0 regressions; standalone overlays for the two new files
(PoseChangeTalk-only 13,958 / 138 / 250 / 227; VersionLabel-only
13,936 / 138 / 250 / 227, matching owner `pc2`/`vl1`); recovered DLL
`Assembly-CSharp.dll` 3,724,800 B SHA-256
`2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`; and
`ilspycmd` 11.3 IL audit of all ten types, including the final
`WRMY/VersionLabel.cs` and `PoseChangeTalk.cs`.

Verdict: **the 10-file combo at `5478b0fc` is independently reproduced and
safe to integrate subject to the advisory labels below and keeping
HeartGauge.cs + StatusHeartsUI.cs together.** Residual items are all
Cpp2IL-lost operands that are disclosed as `HYPOTHESIS`/`UNRECOVERED` in
source and manifest; no placeholder is passed off as recovered.

## Findings

### Independent compile matrix (agent-57 harness)

| run | errors | files w/ errors | zero-error | zero-error+zero-marker |
|---|---:|---:|---:|---:|
| baseline (388 src / 167 refs) | 13968 | 139 | 249 | 226 |
| owner8 @ `3eaa0be9` | 13804 | 133 | 255 | 233 |
| owner10 @ `5478b0fc` | 13762 | 131 | 257 | 235 |
| solo PoseChangeTalk.cs only | 13958 | 138 | 250 | 227 |
| solo WRMY/VersionLabel.cs only | 13936 | 138 | 250 | 227 |
| owner8 + agent-10 WIP (cross-check, not integrated) | 13762 | 131 | 257 | 235 |

Per-target base→after (`errors / markers`), all confirmed 0/0 and matching
owner MANIFEST hashes/sizes:

| target | bytes | sha256 (prefix) | errors | markers |
|---|---:|---|---|---|
| GambleRoulette.cs | 5258 | `918f6f65…` | 2→0 | 20→0 |
| LockerMiniGame/LockerHotspot.cs | 1465 | `cbbec6b1…` | 0→0 | 0→0 |
| LockerMiniGame/LockerCutscene.cs | 23101 | `928e6f47…` | 32→0 | 127→0 |
| Reception/Controllers/TouchMenuBuilder.cs | 3427 | `db6f30c6…` | 2→0 | 8→0 |
| Reception/UI/HeartGauge.cs | 3327 | `95580289…` | 1→0 | 12→0 |
| Reception/UI/StatusHeartsUI.cs | 6871 | `e2ec6b83…` | 0→0 | 40→0 |
| WRMY/Lobby/HintTooltip.cs | 6704 | `88eb6145…` | 75→0 | 167→0 |
| WRMY/Lobby/LobbyEasterEggs.cs | 17892 | `0a0edadf…` | 52→0 | 119→0 |
| WRMY/VersionLabel.cs | 8080 | `e4aeef7d…` | 32→0 | 47→0 |
| PoseChangeTalk.cs | 10680 | `8c739cea…` | 10→0 | 53→0 |

Sums: 206 baseline errors and 593 baseline markers removed, all on the ten
targets. Marker scan (`//IL_`, `NoteDecompilerIssue`, `Method not found @`)
of the ten override files: `[0, 0, 0]` each. Zero matching lines for any
target in `owner10.log`. Diagnostics of the other 378 files are unchanged
from baseline (compared exact per-file `(line, CS code, message)` multisets).

### IL audit results (recovered Assembly-CSharp.dll)

Full per-method evidence is in `taming/tam11/helpers/agent-57/IL_AUDIT.md`.
Key outcomes:

- **a42 fixes confirmed.** `GambleRoulette.PickStop` 0x60480 computes
  `min(0.02, (zoneMax - zoneMin) * 0.25)` on the success path — the owner
  file uses `Mathf.Min`, correct. `LobbyEasterEggs.SetUpPot` 0x15bcfc
  (681 B) contains no `CreateOutline`/`PotOutline`; it passes an
  uninitialised local as the outline argument and reuses one uninitialised
  `Vector2` local; the owner file's `null` outline and `HYPOTHESIS` labels
  are correct. `LobbyEasterEggs` `FlickerSteps`
  `{0.07, 0.06, 0.12, 0.05, 0.22, 0.08, 0.06}` confirmed via ilspy C#
  initializer; `PotBase` (1196, 1450) confirmed from `.cctor` immediates.
- **HeartGauge + StatusHeartsUI must merge as a pair.** `StatusHeartsUI.Update`
  0xdbafc reads `HeartGauge::shownValue` with `ldfld` at IL_0300 and IL_0426;
  the pair uses a private `shownValue` plus public `ShownValue` getter
  (0xd8558) and uses `ShownValue` in StatusHeartsUI. HeartGauge alone
  regresses baseline StatusHeartsUI 2× CS0122 (owner/agent-42/agent-55;
  consistent with IL). `OutQuad` verified as DOTween enum member.
- **LockerCutscene/LockerHotspot/TouchMenuBuilder/HintTooltip:**
  constructor constants, `EaseOut`, hover routing, click routing, and
  private builder helpers match IL. `TouchMenuBuilder.Build` 0x11d460 is
  truncated IL (0x97 B, four invalid jump targets, non-empty stack) and is
  labelled `HYPOTHESIS`. `ClearedRoutine` 0x210c0c (106 B stub),
  `OpenRoutine` 0x2122c4 (lost Vector2 static + `@1803B2060`) are labelled.
  HintTooltip `.cctor` 0x17b92c lost Bg/Ink colors: Ink matches sibling
  `XwitterPage.Ink` (corroboration only), Bg `(0.10, 0.08, 0.07, 0.92)` is
  an explicitly labelled uncorroborated placeholder. The old comment
  reference to `reports/taming/tam11.md` now resolves (owner added the
  report at `5478b0fc`).
- **WRMY/VersionLabel.cs (new at `5478b0fc`):** all control flow and
  literals verified from IL — `Boot` 0x1452d0, `OnSceneLoaded` 0x145418,
  `AddStartMenu` 0x145508 (24pt, `TextAnchor.LowerRight` = 8, parent =
  LicenseButton.parent, Shadow added), `AddDesktop` 0x1456b4 (30pt,
  `MiddleCenter` = 4, under `Desktop`/`PC`), `Find` 0x1457e8, `Create`
  0x145a10, `OnEnable` 0x145fbc, `Refresh` 0x145fd0 (font
  `DataManager.instance.GetCurrentFont()` fallback
  `LegacyRuntime.ttf`; literal `"Demo"` passed to `String.IsNullOrEmpty`
  is statically non-empty, so `" Demo"` is always appended — owner
  reproduces the literal IL behavior). Lost items are correctly labelled:
  `.cctor` 0x146180 three Color initializers (agent-36 chat hypotheses,
  explicitly NOT runtime-verified), shared uninitialised layout/anchor
  Vector2 locals mapped to `Vector2.zero`, scene-filter call `@181BBCFA0`
  inferred as scene inequality, native `Text` `+2A8`/`+2D0` loads and
  `@1829A6D04` no-op omitted as `UNRECOVERED`.
- **PoseChangeTalk.cs (new at `5478b0fc`):** `TryPlay` 0x88dbc,
  `ReplyPrefix` 0x890d4, `RoutePrefix` 0x893b0, `Pick` 0x89514,
  `IsUncomfortable` 0x89040, `Say` 0x89658 + `<Say>d__14.MoveNext`
  0x1d17a8, `TalkRoutine` 0x88f80 + `<TalkRoutine>d__8.MoveNext` 0x1d1a20
  all match IL (state-0 block writes `playing=true`, `IsPlaying=true`,
  `SetUILocked(true)` = `RageReaction.BeginTalk()` verified; ask key
  `pose_change_ask_{0}` with lost boxed operand; finish block for
  `nextPose==2`; `playing = (nextPose==2)`; `proceed`; `TowelOffer` when 2;
  `IssueAfterPoseChange`). Labelled hypotheses: ask key uses `nextPose`,
  `Pick` probes `prefix_{count+1}` (return side 1-based is recovered;
  `Random.Range(1, count+1)`), `TryPlay` lost `+20` load mapped to
  `RageReaction.Instance.IsPlaying`, `LineFormat` second arg mapped to
  `ArinRequest.CancelledOrderParts` (lost `@180502690` + `+188` string
  load). `<TowelOffer>d__9.MoveNext` 0x1d23a4 is a 101 B dispatch shell
  with `state > 9` guard and lost jump table at `+5A9668`; its fields
  (`<body>5__2`, `<ui>5__3`, `<player>5__4`) and strings
  (`towel_offer_reply_first_1`, `towel_offer_reply_1`, `towel_skip_reply_1`,
  `towel_skip_arin_1` — verified in DLL #US) show a towel offer/choice
  flow existed. The owner override logs a warning and `yield break`s,
  explicitly `UNRECOVERED`: **the towel offer is skipped** in this
  override — a disclosed functional gap, not a fake pass.

### Advisory honesty/label notes

1. **GambleRoulette localization keys are unsupported by recovered data.**
   `undress_gamble_title`, `undress_gamble_chance`,
   `undress_gamble_success`, `undress_gamble_fail` are not in the DLL #US
   heap (no `gamble`/`undress_gamble` UTF-16 string) and not in
   `repo/data/localization/localization.json` (0 occurrences). They occur
   only in the helper/owner override. They sit inside the labelled `Roll`
   `HYPOTHESIS` block, but the file header phrase "the localized text keys"
   and owner report wording imply recovery; recommend describing them as
   unverified key-name estimates.
2. **LockerCutscene.OnHotspotClick** Locker1→`State==Cut1`→
   `Cut1To2Routine` branch is flattened/unreachable in recovered IL; owner
   reconstruction is reasonable but lacks an explicit `HYPOTHESIS` label at
   the method (minor).
3. **Owner report detail:** report says at 05:55Z there were no override
   files on agent-10's RDP. Agent-10's WIP files did exist at
   `C:\taming\overrides_10\Assets\Scripts\Assembly-CSharp\` (written
   05:51:02Z; agent-57 retrieved them via ssh/scp at ~05:56Z); the
   `agent-10/help-tam11` branch was not pushed to origin (still absent at
   06:02Z). Owner's own reconstruction at `5478b0fc` is what was verified
   and is the more faithful choice: the a10 WIP PoseChangeTalk invents a
   hypothesized TowelOffer flow instead of an `UNRECOVERED` stub and omits
   the `TryPlay` `IsPlaying` guard; its VersionLabel uses different
   ink/shadow colors. Both WIP files independently compiled clean (0/0,
   0 regressions) in the combo cross-check.
4. **Not re-verifiable on agent-57 RDP:** agent-42's claim that an exported
   `Resources/lobbyprops` contains `lamp_ptover.png`/`pot_ptover.png`
   (no such export in `C:\dgps4-cache\original` here). The override itself
   calls the `LobbyProps/lamp_outline` string "a reconstruction estimate
   only" and the ptover files "candidate only, not proof".

## Changes

Added on branch `agent-57/help-tam11` (helper artifacts, no owner/peer files
modified):

- `taming/tam11/helpers/agent-57/MANIFEST.json` — verified owner tip,
  recovered DLL hash, harness details, 10-target hash/size/count table,
  agent-10 WIP cross-check metadata.
- `taming/tam11/helpers/agent-57/COMPILE_EVIDENCE.json` — independent run
  numbers (baseline, owner8, owner10, solo PoseChangeTalk, solo VersionLabel,
  a10-WIP combo), deltas, regressions, diagnostic/tree diff checks, manifest
  and standalone checks.
- `taming/tam11/helpers/agent-57/IL_AUDIT.md` — per-file IL audit with
  method RVAs, verified constants/literals/branches, labelled
  hypotheses/unrecovered items, and advisory notes.
- `taming/tam11/helpers/agent-57/VERIFY_COMMANDS.txt` — exact commands and
  observed outputs to reproduce.
- `reports/helpers/tam11-agent-57.md` — this report.

## Verification

All commands ran on agent-57 (`C:\taming` harness, Python 3.12, Roslyn csc
from dotnet SDK 9.0.321, `ilspycmd` 11.3.0.10298):

- `python C:\taming\tools\compile_real.py --src C:\taming\a57\owner10tree --log C:\taming\a57\owner10.log --json C:\taming\a57\owner10.json --refs C:\taming\unityrefs\refs2`
  → `{"rc": 1, "sources": 388, "refs": 167, "errors": 13762, "files_with_errors": 131, "files_zero_error": 257, "files_zero_error_zero_markers": 235}`
  (rc=1 expected: 131 unrelated baseline files still have errors).
- Same driver on `base` → 13968/139/249/226; on `owner8tree` → 13804/133/255/233;
  on `solo_pc` → 13958/138/250/227; on `solo_vl` → 13936/138/250/227;
  on `combo10` (owner8 + a10 WIP) → 13762/131/257/235.
- Python checks over the compile JSONs/logs: per-target base→after counts
  (table above), regressions `[]`, marker regressions `[]`, non-target
  diagnostic-set differences 0, base↔owner10 tree diff = 10 changed / 378
  unchanged, owner8↔owner10 tree diff = 2 changed / 386 unchanged, owner10
  log lines mentioning targets = 0.
- Manifest hash check: 10/10 override files match `bytes`/`sha256` in owner
  `taming/tam11/MANIFEST.json` and are byte-identical to the files compiled
  in `owner10tree`; `BEFORE_AFTER_LOGS.txt` = 30,843 B / 300 lines as
  reported.
- IL: `ilspycmd -il -t <Type> C:\taming\dll\Assembly-CSharp.dll` for all ten
  types plus `RageReaction`; UTF-16LE string scans of the DLL for
  localization keys. Evidence in `IL_AUDIT.md`.

## Handoff / Next steps

- **Integrator:** take all ten overrides from `agent-18/tam11` at
  `5478b0fc`; keep `Reception/UI/HeartGauge.cs` and
  `Reception/UI/StatusHeartsUI.cs` as a pair. Independent numbers and
  hashes are in `taming/tam11/helpers/agent-57/COMPILE_EVIDENCE.json` and
  `MANIFEST.json`.
- **Optional label cleanups before/after merge (non-blocking):** qualify the
  GambleRoulette `undress_gamble_*` keys as unverified in the header/owner
  report; add a `HYPOTHESIS` note at `LockerCutscene.OnHotspotClick` for the
  flattened Locker1/`Cut1` branch.
- **Native-truth follow-up (needs unavailable artifacts):** original
  `GameAssembly.dll`/IL2CPP metadata or runtime capture to resolve
  VersionLabel colors + layout vectors, PoseChangeTalk TowelOffer coroutine
  body / ask key / Pick probe index / LineFormat `+188` string / TryPlay
  `IsPlaying` guard, GambleRoulette Roll jump table + SetNeedle vector,
  LockerCutscene ClearedRoutine/OpenRoutine vectors, TouchMenuBuilder.Build
  jump targets, HintTooltip Bg/Follow, LobbyEasterEggs
  LampBox/PotBox/SparkleBox statics + ToLocal. Until then they remain
  `HYPOTHESIS`/`UNRECOVERED`.
- **Taming runtime note:** the PoseChangeTalk towel offer is intentionally
  skipped (logged warning) because `<TowelOffer>d__9.MoveNext` lost its jump
  table; this is disclosed in the override and owner report.
- **If agent-10 pushes `agent-10/help-tam11` later:** compare against owner
  hashes `e4aeef7d…` (VersionLabel 8080 B) and `8c739cea…` (PoseChangeTalk
  10680 B); agent-57's a10-WIP cross-check is already recorded in
  `COMPILE_EVIDENCE.json` (`combo10_owner8_plus_a10_wip`).
