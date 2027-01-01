# tam10 helper agent-20 — `Reception/Controllers/DanaController.cs` reconstruction notes

Target: `Reception/Controllers/DanaController.cs` (relative to the Assembly-CSharp root in
`C:\taming\work`). Delivered override in this directory:
`Assets/Scripts/Assembly-CSharp/Reception/Controllers/DanaController.cs`.

## Ground truth and result

- Recovered IL: `C:\taming\il\DanaController.il.txt` (6653 lines) — cited below as `il:LINE`.
- ILSpy C# decompilation used as a structural cross-check only: `C:\taming\decomp\DanaController.ilspy.cs`.
- Baseline (`C:\taming\work`, 388 sources, local copy with owner OrderMenuBuilder fix):
  `DanaController.cs` = **45 errors / 57 markers**; tree = 13,872 errors / 134 files /
  zero_error 254 / zero_error_zero_markers 231, total markers 27,345.
- After (private copy `C:\taming\sub_a20` with ONLY `DanaController.cs` replaced):
  `DanaController.cs` = **0 errors / 0 active markers**; tree = 13,827 errors / 133 files /
  zero_error 255 / zero_error_zero_markers 232, total markers 27,288.
- Differential: only `DanaController.cs` changed (errors 45→0, markers 57→0); the other
  387 files have identical per-file error and marker counts. Only that one source file
  differs byte-wise between `work` and `sub_a20`.
- Delivered file: 25,651 bytes, 1,114 lines, UTF-8 no BOM, LF line endings, tabs
  (same formatting convention as baseline).
- sha256 baseline `4c9be1b3663490265b64dea2c3d15dd792b7b97276fe5d23bec974e3daa3061e`
  (44,599 bytes); sha256 delivered `81e47c5b500000e7e3b0cf9817e3b39da8980b4e4e4ea319cf89a0b776c1a23f`.

The original `Assembly-CSharp.dll` binary is not present on this RDP (only the recovered
IL dump and ILSpy decompilation), so every point where the IL itself lost an operand is
marked **INFERENCE** below. The original baseline source was consulted for preserved
names/literals/constants; damaged expressions were rebuilt from the IL control flow.

## What was removed (57 markers / 45 errors)

- All `//IL_xxxx` Cpp2IL comments, `Cpp2ILHelpers.NoteDecompilerIssue("...")` calls and
  `Method not found @...` placeholder expressions.
- Cpp2IL garbage expressions involving `Unmanaged.SubtractByteOffset` / pointer stack
  slots, `(nint)0 == 0`-style conditions, `_size/_items/_version` raw `List<T>` field
  accesses in `EnableAutoBlinking` (params iteration) and `CollectPoseNames` (string.Join),
  and `psrldq xmm1/xmm2,8` / vector-shift damage in `ApplyTokens`.
- `NotImplementedException`/marker strings are absent from the delivered file
  (`//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0, `Cpp2IL` 0,
  `NotImplementedException` 0).

## Method-by-method mapping to IL

All offsets below are `.method` declaration lines in `C:\taming\il\DanaController.il.txt`.

### Nested compiler-generated state machines

- `_003COutfitFadeRoutine_003Ed__59` nested class (`il:6-464`), `MoveNext` at `il:67-367`.
  Rebuilt as a real `IEnumerator<object>` state machine: state 0 computes `from` from
  `renderers[0].color.a` when `renderers.Length != 0 && renderers[0] != null` else `1f`
  (`il:104-191`), sets `t=0`, then loops `while (t < 0.25f)` (`0.25f` = `OutfitFadeDuration`,
  `il:355-365`), adding `Time.deltaTime`, `k = Mathf.Clamp01(t * 4f)` (constant `4f`,
  `il:210-255`), calling `SetOutfitFadeAlpha(renderers, (to-from)*k + from)` and yielding
  `null` (`il:257-293`). On completion: `SetOutfitFadeAlpha(renderers, to)`,
  `outfitFadeRoutines.Remove(go)`, and when `deactivateAtEnd` is true `go.SetActive(false)`
  then `SetOutfitFadeAlpha(renderers, 1f)` (`il:294-332`).
- `_003CTemporaryExpressionCoroutine_003Ed__44` nested class (`il:466-813`),
  `MoveNext` at `il:523-692`. State 0 (`il:554-590`): sets `IsTemporaryExpressionActive = true`,
  calls `ApplyTokens(tokens)`, stores `new WaitForSeconds(duration)` as `Current`,
  sets state 1 and returns true. State 1 (`il:604-664`): sets
  `IsTemporaryExpressionActive = false`, clears `temporaryExpressionCoroutine = null`,
  then if `GameStateManager.Instance != null && .State != null` calls
  `ExpressionResolver.ResolveCurrent(State)`, and if `HasValue` calls `ApplyTokens(value)`.
  The Cpp2IL `New NullReferenceException` blocks correspond to stripped `<>4__this`
  null-check artifacts (`il:661-664`) and were not reproduced.

### Controller fields, ctor and pose discovery

- Class fields `il:790-815`: constants `PoseBouncePx = 8f` (`il:811`),
  `PoseBounceDuration = 0.35f` (`il:812`), `OutfitFadeDuration = 0.25f` (`il:814`);
  properties `State` (`il:818`, backing `<State>k__BackingField`) and
  `IsTemporaryExpressionActive` (`il:3706`/`3725`, backing
  `<IsTemporaryExpressionActive>k__BackingField`).
- `.ctor` (`il:6593-6653`): field initializers `autoBlinkName="Close"`,
  `autoMinInterval=3f`, `autoMaxInterval=5f`, `autoBlinkDuration=0.12f` (`il:6636-6647`),
  then `autoBlinkSuppressOn = new HashSet<string>()`,
  `poseNames = new List<string>()`,
  `outfitFadeRoutines = new Dictionary<GameObject, Coroutine>()` (`il:6609-6631`),
  matching C# field-initializer + constructor emission order.
- `Awake` (`il:860-875`): calls `CollectPoseNames()`.
- `CollectPoseNames` (`il:876-1087`): clears `poseNames`, iterates direct children of
  `transform` adding `transform.GetChild(i).name`, then logs the count and joined names
  (`il:1061-1070`). The IL preserved the Japanese format literal
  `"[DanaController] {0}個のポーズ登録: {1}"` but lost the `{0}` boxed operand
  (`il2cpp_value_box` at `il:1061`). **INFERENCE**: `{0}` is `poseNames.Count` (baseline
  source used the damaged `{arg2}` placeholder for the count and `{arg}` for the joined
  string); `{1}` is `string.Join(", ", poseNames)` (literal `", "` at `il:1071`).
  Delivered as `UnityEngine.Debug.Log($"[DanaController] {poseNames.Count}個のポーズ登録: {string.Join(", ", poseNames)}")`.
- `GetPoseNames` (`il:1088-1110`): returns `new List<string>(poseNames)`.
- `SetPose` (`il:1111-1283`): stops `blinkLoop` if present (`il:1141-1143`), finds direct
  child `poseName` via `GameObjectUtils.FindDirectChild`; on hit calls
  `ActivateOnlyChild(transform, poseName)`, `State = AnalyzePose(poseName, pose)`, detects
  current arm/outfit/head slots (`headSlot.DetectCurrent()` + `AnalyzeCurrentHead()`), then
  `ApplyAutoBlinking()`; on miss logs warning `"[DanaController] Pose '" + poseName + "' not found"`
  (two baseline literals preserved).
- `AnalyzePose` (`il:1284-1707`): creates `DanaPoseState`, sets `poseName`/`poseRoot`,
  resolves direct children in order: `Arm` (if it has children → `armIsSingle=false`,
  `armSlot = new SingleSlot(arm.transform)`; else `armIsSingle=true`, `armSingle=arm`),
  `Sperm_on_dress` → `MultiToggle`, `Outfit` → child `Outfit1` → `SingleSlot(..., allowEmpty: true)`,
  `Attachments` → `MultiToggle`, `Body` → `GameObject`, `Head` → `SingleSlot`.
- `DetectCurrentSlotStates` (`il:1708-1800`): when `State != null`, calls `DetectCurrent`
  on arm/outfit/head slots; head also calls `AnalyzeCurrentHead()`.
- `AnalyzeCurrentHead` (`il:1801-2247`): clears eyebrow/eye/mouth/blush slots; requires
  `State.headSlot != null`, non-empty `CurrentName`, and a direct child of `parent`
  starting with `CurrentName`. If a `Face` child exists, resolves `Eyebrow`, `Eye`,
  `Mouth`, `Blush` direct children under `Face`, creating `SingleSlot`s and calling
  `DetectCurrent` for the first three; returns early if `Blush` is missing; otherwise it
  uses a direct `Blush` child of the head as a `SingleSlot(..., allowEmpty: true)`.
  The Face `Blush` slot is created with `.WithExclude("D")` (baseline literal `"D"` and
  `SingleSlot` API; raw IL `il:1801-2247`). Finally `State.blushSlot.DetectCurrent()`.

### Auto blinking

- `EnableAutoBlinking` (`il:2248-2349`): sets `autoBlinkEnabled = true`, assigns name,
  min+max intervals, clears/repopulates `autoBlinkSuppressOn` from `params string[] suppressOn`,
  then `ApplyAutoBlinking()`. The IL lost the `autoBlinkDuration` store (local-slot damage;
  `blinkDuration` parameter exists in signature `il:2248+`).
  **INFERENCE**: `autoBlinkDuration = blinkDuration` (matching the parameter name/default
  `0.12f` in baseline and `BlinkLoop.Start(..., autoBlinkDuration)` call).
- `DisableAutoBlinking` (`il:2350-2382`): `autoBlinkEnabled = false`, then stops
  `blinkLoop` if non-null.
- `ApplyAutoBlinking` (`il:2383-2601`): returns when disabled; if
  `State != null && State.eyeSlot != null && !string.IsNullOrEmpty(State.eyeSlot.CurrentName)`,
  lazily creates `blinkLoop = new BlinkLoop(this)`, copies `autoBlinkSuppressOn` into
  `blinkLoop.SuppressOn`, calls
  `blinkLoop.Start(State.eyeSlot, State.eyeSlot.CurrentName, autoBlinkName, autoMinInterval, autoMaxInterval, autoBlinkDuration)`
  and returns; otherwise stops an existing loop. The IL `Unmanaged memory load` lines
  (`il:2302`, `il:2336`) are Cpp2IL lost assignments for the interval/duration fields
  (restored from the IL field names/order and the baseline field names, corroborated by
  `BlinkLoop.Start` signature in `Reception/Utils/BlinkLoop.cs`).

### Simple accessors and toggles

- `SetArm` (`il:2602-2657`): `State?.armSlot.Set(name)` else warning
  `"[DanaController] No Arms slot for current pose.(single image)"` (`il:2639`).
- `SetOutfit` (`il:2658-2706`), `ToggleSperm` (`il:2707-2758`, `spermOnDress.Set(name, active)`),
  `ToggleAttachment` (`il:2759-2810`, `attachments.Set(name, active)`),
  `SetEyebrow` (`il:3271-3319`), `SetMouth` (`il:3409-3457`), `SetBlush` (`il:3458-3506`),
  `ClearBlush` (`il:3507-3551`, calls `State.blushSlot.Clear()`).
- `SetEye` (`il:3320-3408`): sets `State.eyeSlot.Set(name)` when present and, if
  `blinkLoop != null && blinkLoop.IsRunning`, updates `blinkLoop.NormalName = name`.
- `SetD` (`il:3552-3705`): resolves `parent = State?.blushSlot?.parent`; if null returns;
  scans direct children of `parent`, finds the first child whose name matches
  `SingleSlot.NameMatches(child.name, "D")`, calls `SetActive(active)` and breaks
  (raw IL branches to `ret` right after `SetActive`, `il:3552-3705`).

### Head / expression logic

- `SetHead` (`il:2811-3132`): requires `State?.headSlot != null`; resolves name:
  keep empty/null name unchanged, otherwise if `!HeadSlotHas(name)` substitute `"Head3"`
  (baseline literal + IL check against `GetAllNames()`/`SingleSlot.NameMatches`).
  Captures the previous `State.headSlot` reference; stops blink loop
  (`StopAndRestoreNormal(State.eyeSlot)` when `IsRunning && State.eyeSlot != null`, else
  `Stop()`); calls `headSlot.Set(resolved)` then `AnalyzeCurrentHead()`. If previous head
  name was non-empty and changed, and `GameStateManager.Instance?.State != null` and
  `State.blushSlot != null`: when `!isAfterOrgasm` call `ApplyBlushForCurrentOrgasm(orgasm)`,
  else set blush `"2"`. Finally calls `ApplyAutoBlinking()`.
- `HeadSlotHas` (`il:3133-3247`) and `HasHead` (`il:3248-3270`): iterate
  `State.headSlot.GetAllNames()`, return true when `SingleSlot.NameMatches(actual, name)`.
- `ApplyTokens` (`il:3748-3944`): calls in order `SetHead(tokens.head)` when non-empty,
  `State.eyebrowSlot.Set(tokens.eyebrow)` when non-empty and slot exists,
  `SetEye(tokens.eye)` when non-empty, `State.mouthSlot.Set(tokens.mouth)` when non-empty
  and slot exists, `State.blushSlot.Set(tokens.blush)` when non-empty and slot exists,
  then `SetD(!string.IsNullOrEmpty(tokens.despise))`. Conditions correctly load
  `tokens.head` (`il:3779`), `tokens.eyebrow` (`il:3794`), `tokens.eye` (`il:3835`),
  `tokens.mouth` (`il:3850`), `tokens.blush` (`il:3891`) and `tokens.despise` (`il:3930`),
  but the setter operands were damaged: `il:3825/3881` carry
  `Not implemented instruction: "psrldq xmm2/xmm1,8"` marker calls and `il:3830`/`il:3886`
  load `ExpressionTokens::head` / `::eye` (Cpp2IL lost the 16-byte struct field offsets).
  **INFERENCE**: the eyebrow setter argument is `tokens.eyebrow` (slot is `eyebrowSlot`,
  guard tested `tokens.eyebrow`) and the mouth setter argument is `tokens.mouth` (slot is
  `mouthSlot`, guard tested `tokens.mouth`); both match `ExpressionTokens` field names
  and baseline call sequence.
- `SetTemporaryExpression` (`il:3945-4090`): returns immediately when
  `GameStateManager.Instance != null && manager.State != null && (manager.State.isAfterOrgasm || manager.State.vibeMeltdown)`;
  stops existing `temporaryExpressionCoroutine` if non-null; stores
  `currentTemporaryTokens = tokens` (whole struct copy); starts
  `temporaryExpressionCoroutine = StartCoroutine(TemporaryExpressionCoroutine(tokens, duration))`.
- `ClearTemporaryExpression` (`il:4091-4129`): if coroutine non-null, stops it and sets
  `temporaryExpressionCoroutine = null`; sets `IsTemporaryExpressionActive = false`; calls
  `ApplyResolvedExpression()`.
- `TemporaryExpressionCoroutine` (`il:4130-4185`): factory method returning the nested
  state machine (see above).
- `ApplyResolvedExpression` (`il:4186-4323`): returns if `IsTemporaryExpressionActive`
  or `GameStateManager.Instance?.State == null`; resolves
  `ExpressionResolver.ResolveCurrent(state)` and applies when `HasValue`; if
  `!state.isAfterOrgasm` calls `ApplyBlushForCurrentOrgasm(state.orgasm)` and returns;
  otherwise sets `State.blushSlot.Set("2")` when `blushSlot != null`.
- `ApplyBlushForCurrentOrgasm` (`il:4324-4486`): thresholds and names are IL-backed:
  `30f`, `55f`, `85f` compares at `il:4366/4377/4388`; when `!(30f < orgasm)` it calls
  `State.blushSlot.Clear()` (`il:4452`); otherwise an int local is set to `1`
  (`il:4407`), `2` (`il:4403`) or `3` (`il:4399`), converted with
  `Int32::ToString()` (`il:4470-4472`) into `name`, then
  `State.blushSlot.Set(name)` (`il:4424`). Delivered:
  `if (!(30f < orgasm)) Clear(); else name = (!(55f < orgasm) ? 1 : (!(85f < orgasm) ? 2 : 3)).ToString(); Set(name);`

### Pose reset / bounce / outfit fade / attachments

- `SetPoseClean` (`il:4487-4881`): `SetPose(poseName)`; return if `State == null`;
  `attachments?.SetAll(false)`, `spermOnDress?.SetAll(false)`; head selection from
  `headSlot.GetAllNames()`: first match `"Head1"`, then `"Head2"`, then `"Head3"`, else
  `allNames[0]` when `Count > 0`; `SetHead(head)` if found. If `blushSlot != null`:
  `Clear()` then `SetD(false)`. Then if `GameStateManager.Instance?.State != null`:
  when `!IsTemporaryExpressionActive` → `ApplyResolvedExpression()`, else
  `ApplyTokens(currentTemporaryTokens)`, and return. Fallback when manager/state null:
  eyebrow `"1"`, `SetEye("1-1")`, mouth first match `"1a"` else `"1"` then
  `mouthSlot.Set(mouth)`. `Count > 0` guard comes from raw IL check of `_size` before
  indexing `_items[0]` (Cpp2IL `List<T>` internals damage in baseline).
- `FindFirstMatch` (`il:4882-4952`): iterates names and returns `target` when
  `SingleSlot.NameMatches(actual, target)`; else null.
- `PlayPoseBounceEffect` (`il:4953-5004`): kills existing `poseBounceTween` with
  `Kill(true)`; assigns `poseBounceTween = transform.DOPunchPosition(new Vector3(0f, PoseBouncePx, 0f), PoseBounceDuration, 2, 1f, false)`.
  Raw IL: vector `(0, 8, 0)` built via `ldloca 6` at `il:4990` (PoseBouncePx=8),
  `DOPunchPosition` at `il:4995`, duration `PoseBounceDuration=0.35`, vibrato `2`,
  elasticity `1f`, snapping `false`.
  **INFERENCE**: the `new Vector3(0f, PoseBouncePx, 0f)` component order (baseline
  preserved the same operand values `PoseBouncePx`, `2`, `1f`, `false`).
- `SetOutfitFaded` (`il:5005-5408`): when `State?.outfitSlot?.parent != null`, snapshots
  active direct children (`activeSelf`) into a list; sets (`!IsNullOrEmpty(name)`) or
  clears `outfitSlot`; scans children again: newly active ones get `BeginOutfitFadeIn`
  and set `anyFadeIn=true`; iterates the snapshot: for previously active children that
  are now inactive, calls `SetActive(true)`, and if `string.IsNullOrEmpty(name) || anyFadeIn`
  calls `BeginOutfitFadeOutThenDeactivate`. Returns; otherwise falls back to
  `outfitSlot.Set(name)` / `Clear()` when `State?.outfitSlot != null`.
- `BeginOutfitFadeIn` (`il:5409-5482`): if `go != null`, `CancelOutfitFade(go)`,
  `renderers = go.GetComponentsInChildren<SpriteRenderer>(true)` (IL `ldc.i4 1` at `il:5445`),
  `SetOutfitFadeAlpha(renderers, 0f)`, stores coroutine from
  `OutfitFadeRoutine(go, renderers, 1f, deactivateAtEnd)` in `outfitFadeRoutines[go]`.
- `BeginOutfitFadeOutThenDeactivate` (`il:5483-5552`): same setup, calls
  `OutfitFadeRoutine(go, renderers, 0f, deactivateAtEnd)` and stores coroutine.
  **INFERENCE**: raw IL loads local `bool [6]` at `il:5458` and `il:5526` without an
  initialized store (Cpp2IL lost the constant operands). The ILSpy C# and baseline source
  show the damaged parameter name `deactivateAtEnd` in both call sites. Semantics require
  fade-in to pass `false` (keep object active after fading in) and fade-out to pass
  `true` (the state machine's `go.SetActive(false)` branch is the whole point of
  `BeginOutfitFadeOutThenDeactivate`). Delivered: `false` / `true`.
- `CancelOutfitFade` (`il:5553-5612`): if `outfitFadeRoutines.TryGetValue(go, out routine)`,
  stops non-null routine and removes the key.
- `OutfitFadeRoutine` (`il:5613-5673`): allocates and initializes the nested state
  machine with `go`, `renderers`, `to`, `deactivateAtEnd`.
- `SetOutfitFadeAlpha` (`il:5674-5751`): for each non-null renderer, reads `color`,
  sets `color.a = a`, writes `color` back (`il:5725-5731` `get_color`/`set_color`,
  `ldloca 6` at `il:5730`). **INFERENCE**: field `Color.a` selector (`color.a = a`) from
  the baseline preserved `a` assignment and `get_color`/`set_color` pair; RGB channels are
  left untouched.
- `SetPoseKeepAttachments` (`il:5752-6202`): `SetPose(poseName)`; return if `State == null`;
  same head selection block; if `blushSlot != null` `Clear()` + `SetD(false)`; manager/state
  branch applies expression/temporary tokens (else fallback eyebrow `"1"`, `SetEye("1-1")`,
  mouth `"1a"`/`"1"`); then `attachments?.SetAll(false)`, `spermOnDress?.SetAll(false)`,
  `ApplyAttachmentsFromGameState()`, `ReceptionSfxManager.Instance?.PlayPoseChangeChair()`
  (`il:6150` area), then kills `poseBounceTween` and calls `DOPunchPosition` inline
  (`il:6155` — duplicated, not a call to `PlayPoseBounceEffect`).
- `ApplyAttachmentsFromGameState` (`il:6203-6592`): requires
  `GameStateManager.Instance?.State != null && State != null`. Attachments:
  `dildoAttached` → `"Dildo0"` when `currentDanaPose == DanaPose.B2` else `"Dildo"`;
  `vibeAttached` → `"Vibe"` when `currentDanaPose != DanaPose.B2` else `"Vibe0"`;
  `spermOnBack` → `"Sperm_back"`, `spermOnAss` → `"Sperm_ass"`,
  `spermInManko` → `"Sperm_manko"`, `weltsLevel1` → `"Welts1"`, `weltsLevel2` → `"Welts2"`,
  `currentDanaPose == DanaPose.B2` → `"Anal_big"`. Sperm-on-dress toggles only when
  `currentOutfit != OutfitState.Off`: `spermOnBackOnDress` → `"Sperm_back"`,
  `spermOnAssOnDress` → `"Sperm_ass"`. Raw IL `Unmanaged memory load` at `il:6248` is
  the damaged `gameState` local read at method start (restored from `manager.State`).

## Baseline API compatibility (deliberate, required by sibling file)

`Reception/Controllers/CommandExecutor.cs` lines 9892-9909 directly reference:

- `DanaController.temporaryExpressionCoroutine` (field),
- `DanaController.currentTemporaryTokens` (field),
- nested class `DanaController._003CTemporaryExpressionCoroutine_003Ed__44` with ctor
  `(int _003C_003E1__state)` and fields `_003C_003E1__state`, `_003C_003E4__this`,
  `tokens`, `duration`.

The raw IL declares these fields private and the nested class `nested private`, but the
baseline corpus exposes them publicly (mangled names), and `CommandExecutor.cs` compiles
against that baseline API. They are therefore kept **public** here, and the nested class
is implemented as the real state machine used by `TemporaryExpressionCoroutine(...)`.
Removing them or making them private produced 6 new `CS0122`/`CS0426` errors in
`CommandExecutor.cs` in an intermediate compile (13,833 total errors); with this
compatibility preserved, `CommandExecutor.cs` remains at its baseline 408 errors and the
tree total is exactly 13,827. `_003COutfitFadeRoutine_003Ed__59` has no external
references in the tree and is kept `private sealed` like the baseline.

## Known unresolved / honesty notes

- No binary original DLL was available on this RDP to diff the C# against the compiled
  method bodies beyond the recovered IL dump; all Cpp2IL-lost operands are listed as
  INFERENCE above (Japanese log `{0}` = `poseNames.Count`;
  `autoBlinkDuration = blinkDuration`; `ExpressionTokens.eyebrow`/`mouth` setter
  selectors; fade-in `false` / fade-out `true` deactivate flags; `Color.a` assignment;
  bounce vector component layout). Everything else (including blush `"1"/"2"/"3"`)
  comes directly from preserved IL operands/literals.
- Compile `rc=1` from `compile_real.py` is expected because 133 untouched files still
  carry 13,827 baseline compiler errors; the target file itself has 0 errors and 0 markers.
