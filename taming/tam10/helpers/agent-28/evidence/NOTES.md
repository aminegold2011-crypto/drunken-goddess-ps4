# tam10 — agent-28 helper notes (environment, reproduction, handoff)

Task: `tam10` helper. Owner: agent-9 (`origin/agent-9/tam10` @ `9666764192ece8a4a756bc25f46fcdb88ac0b04e`).
Agent-28 worked on branch `agent-28/help-tam10` (created from `origin/main` @ `c51e2131`), edited no source files,
and delivered two independent checks that no earlier helper had performed on the owner's final branch:

1. **Full independent IL audit of `Reception/Controllers/DanaController.cs`** (author agent-20). Agent-51's
   `IL_REVIEW.md` explicitly excluded `DanaController.cs`, and the automated scanner flagged 18 facts in it.
   Result: **PASS — 0 confirmed behavioral mismatches**; all 18 automated flags adjudicated benign; all Cpp2IL
   damage sites listed with resolution + confidence. Detail in `DANA_IL_REVIEW.md`, raw scanner output in
   `audit_dana.txt`.
2. **Independent hash/compile reproduction of the owner's final branch**: all 12 overrides extracted from
   `origin/agent-9/tam10`, sha256/bytes/lines compared parent-by-parent against the branch blobs, the owner
   `taming/tam10/MANIFEST.json` and the owner `evidence/verify.json` compile totals, plus a fresh from-scratch
   compile of (a) the raw pass5 tree and (b) the raw tree overlaid with the 12 branch overrides. Result:
   **12/12 manifest hashes/bytes/lines match**, **baseline and final compile totals reproduce the owner's
   numbers exactly**, **0 regressions in the 376 non-target files**. Detail in `manifest_verify.json` and
   `compile_repro.json`.

## Environment / toolchain

| Item | Value |
|---|---|
| OS | Windows, agent-28 RDP (`C:\dgps4-a28`) |
| Python | 3.12.10 (`C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe`) |
| Compiler | Roslyn `csc.dll` from `C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll` (selected by `compile_real.py`'s reverse-sorted glob; also present: 8.x, 10.x, 11.0.101) |
| Unity reference assemblies | `C:\taming\unityrefs\refs2` (166 DLLs) + real `System.Runtime.CompilerServices.Unsafe.dll` sha256 `b8a7092b51965f522349ab3415f42020380165ffd7e898aa4cecfd22de24680f` (167 refs total) |
| `compile_real.py` | sha256 `101a38303a8f81ca349fdee1a0266b06362cbecda771893ddf6b567691f378f7` (copy in `tools/`) |
| Recovered IL (DanaController) | `C:\taming\il\DanaController.il.txt`, 213,727 bytes, 6,667 lines, 57 `.method` entries |
| Recovered IL origin | Cpp2IL pass over recovered `Assembly-CSharp.dll` sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d` (not committed), as recorded in owner `taming/tam10/HYPOTHESES.md` |
| Owner override analyzed | `DanaController.cs` sha256 `81e47c5b500000e7e3b0cf9817e3b39da8980b4e4e4ea319cf89a0b776c1a23f`, 25,651 B, 1,114 lines |

## Reproduction commands

All commands run from `C:\dgps4-a28\repo` unless noted. Original Game files are never copied into the repo.

### 1. Manifest / branch hash + compile-total verification

```powershell
python C:\dgps4-a28\repo\taming\tam10\helpers\agent-28\tools\a28_verify.py <out.json>
```

- Fetches/reads `origin/agent-9/tam10` blobs via `git show` (read-only; does not require a checkout).
- Compares every one of the 12 `MANIFEST.json` overrides' sha256, byte size and line count against the branch
  blob, the manifest record, and the local overlay tree fetched by `compile_real.py --fetch` at
  `C:\taming\final`.
- Loads the two independent compile JSONs at `C:\taming\logs\base.json` and `C:\taming\logs\final.json`,
  compares them to `origin/agent-9/tam10:taming/tam10/evidence/verify.json` baseline/after totals, and diffs
  every non-target file's error and marker counts between base and final.
- Script expects `C:\taming\logs\{base,final}.json` and `C:\taming\final` to exist (produced by step 2 and 3).

### 2. Independent baseline compile (raw pass5, 388 sources, no overrides)

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\base --log C:\taming\logs\base.log --json C:\taming\logs\base.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
```

### 3. Independent final compile (raw pass5 + 12 overrides from `origin/agent-9/tam10`)

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\final --log C:\taming\logs\final.log --json C:\taming\logs\final.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
```

`C:\taming\base` is the raw combined Cpp2IL tree; `C:\taming\final` is the same tree with the 12 owner
overrides from `git show origin/agent-9/tam10:<path>` extracted over it (all 12 local hashes matched the branch
blobs — see `local_final_match: true` in `manifest_verify.json`). Exact per-file and per-target totals of both
compile logs plus the log sha256s are in `compile_repro.json`.

### 4. Automated IL-vs-C# fact scan of DanaController.cs

```powershell
python C:\taming\tools\a28_ilaudit.py DanaController > audit_dana.txt   # flagged facts only (18 methods)
python C:\taming\tools\a28_methods.py                                   # method -> IL line index for DanaController.il.txt
python C:\taming\tools\a28_ilrange.py <start> <end>                     # IL excerpt for manual reading
```

(The scripts in `tools/` are the exact copies used; `a28_ilaudit.py` reads `C:\taming\il\*.il.txt` and the
override directory extracted from `origin/agent-9/tam10`.)

## Results (exact numbers)

| Tree | rc | Sources | Refs | Errors | Files with errors | Zero-error files | Zero-error+0-marker files | Markers total |
|---|---|---|---|---|---|---|---|---|
| Base raw pass5 (`C:\taming\base`) | 1 | 388 | 167 | 13968 | 139 | 249 | 226 | 27540 |
| Final raw + 12 overrides (`C:\taming\final`) | 1 | 388 | 167 | 13127 | 128 | 260 | 238 | 26122 |
| Owner `evidence/verify.json` | — | 388 | 167 | 13968→13127 | 139→128 | 249→260 | 226→238 | 27540→26122 |

- `matches_owner: true`; `targets_zero_after: true`; `other_file_diffs: 0` across the other 376 compiled files.
- Per-target before→after (errors/markers) reproduced from my own logs:
  ArinIdleTalk 5/34→0/0; ConfirmWindowManager 8/6→0/0; DanaVoiceManager 9/23→0/0;
  CharacterInteractionMenu 71/103→0/0; MTimingBar 278/357→0/0; CommandRegistry 46/186→0/0;
  WomenRoomGate 42/77→0/0; DanaController 45/57→0/0; OrderMenuBuilder 3/29→0/0; CommandBox 70/144→0/0;
  CommandDefinition 0/2→0/0;
  ActionOrderManager 264/400→0/0 (owner final has the a29 `CB1C89C8…` fix).
- All 12 override blobs on `origin/agent-9/tam10` match `MANIFEST.json` sha256, bytes and lines; there are no
  extra files under `taming/overrides/Assets/Scripts/Assembly-CSharp/` on the branch.

## DanaController IL audit summary

- All 57 IL entries (including auto-property accessors and compiler-generated iterator methods) cross-checked;
  both state-machine `MoveNext` bodies read line-by-line, as were all substantive methods including
  `SetPose`, `AnalyzePose`, `AnalyzeCurrentHead`, `EnableAutoBlinking`/`ApplyAutoBlinking`, `SetHead`,
  `HeadSlotHas`, `SetD`, `ApplyTokens`, `SetTemporaryExpression`/`ClearTemporaryExpression`,
  `ApplyResolvedExpression`, `ApplyBlushForCurrentOrgasm`, `SetPoseClean`, `FindFirstMatch`,
  `PlayPoseBounceEffect`, `SetOutfitFaded`, `BeginOutfitFadeIn`/`BeginOutfitFadeOutThenDeactivate`,
  `CancelOutfitFade`, `OutfitFadeRoutine` factory, `SetOutfitFadeAlpha`, `SetPoseKeepAttachments`,
  `ApplyAttachmentsFromGameState`, `.ctor`, and the single-slot/toggle wrappers.
- Automated scanner (55 methods matched against the override) flagged 18 methods; all 18 are decompiler
  artifacts (inlined `List<T>` internals, string `+`→`String.Concat`/`Format`, struct-copy
  `ldfld head + pop`, named constants, ctor field initializers, `foreach` over null). None indicates dropped
  logic. See `DANA_IL_REVIEW.md` and `audit_dana.txt`.
- Enum values cross-checked in recovered sources: `DanaPose.B2 = 4`, `OutfitState.Off = 6` — matching the IL
  `ldc.i4 4` / `ldc.i4 6` in `ApplyAttachmentsFromGameState`.
- `SetPoseKeepAttachments` and `ApplyAttachmentsFromGameState` both carry Cpp2IL "ends with non empty stack"
  / "Unmanaged memory load" damage; the surviving CIL still fixes the complete call order, all string
  literals (`Head1/2/3`, `1`, `1-1`, `1a`, `Dildo0/Dildo`, `Vibe/Vibe0`, `Sperm_back/ass/manko`,
  `Welts1/2`, `Anal_big`), the `B2`/`Off` enum tests, the `attachments`/`spermOnDress` null guards, and the
  `0.35f`/`2` bounce arguments. The trailing damaged blocks (`IL_044e`, `IL_04d2`, `IL_04f9`, `IL_04ae`) are
  CFG reorder tails that branch back into the real body, not lost alternate paths.
- Remaining uncertainty is explicitly runtime-pending: Cpp2IL-damaged operand/constant sites in
  `SetHead` prologue, `ApplyTokens` eyebrow/mouth (`psrldq`), `CollectPoseNames` Japanese glyphs,
  `EnableAutoBlinking` suppress loop / duration source, and the fade helper bool flag must be verified in
  Unity PlayMode / on PS4. They are listed with confidence in `DANA_IL_REVIEW.md`; the owner's
  `HYPOTHESES.md` already records each of them.

## Files in this directory

- `../evidence/DANA_IL_REVIEW.md` — per-method IL audit ledger + Cpp2IL damage resolution table.
- `../evidence/audit_dana.txt` — automated IL-vs-C# fact scan output (DanaController rows).
- `../evidence/manifest_verify.json` — machine-readable branch hash/compile verification (`a28_verify.py`).
- `../evidence/compile_repro.json` — compact base/final compile totals + log sha256s + csc/unsafe identity.
- `../tools/a28_verify.py`, `../tools/a28_ilaudit.py`, `../tools/a28_methods.py`, `../tools/a28_ilrange.py`,
  `../tools/compile_real.py` — exact scripts used (paths inside them are RDP-local, as in all tam10 evidence).

## Handoff

- No source changes requested for `DanaController.cs`; no owner action needed from this audit.
- Open cross-task items previously raised by other helpers (not duplicated here): agent-2's OMB jump-table /
  omitted-entry work, agent-11's AOM null-array NRE fixes (optional), agent-53's `CommandBox.IsInputLocked`
  extra guard (optional), and CommandDefinition ctor (fixed in owner final `c54af5b7…`).
- Runtime behavioural validation remains blocked on this Windows RDP (no Unity PlayMode / PS4 hardware);
  all inferences remain runtime-pending and should be checked against the original game on device.
