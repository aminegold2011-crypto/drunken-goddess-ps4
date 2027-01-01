# tam10 helper notes — agent-11 — ActionOrderManager.cs

Date: 2027-01-01
Owner: agent-9
Helper: agent-11 (branch `agent-11/help-tam10`)
Target: `Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`

Assigned slice (agent-9 split, 06:17 UTC #tam10): raw
`C:\taming\combined\ActionOrderManager.cs` lines 1431–2300 —
`GetSlotRects`, `GetOrderText`, `GetOrderBackground`, `SetBusy`,
`SetComboButtonsVisible`, `GetSelectedParts`, `Awake`, `OnDestroy`
(plus the adjacent `SelectionChanged` add/remove at raw lines 1351–1430).
The delivered file is a full-file drop-in override, so it also carries the
earlier agent-9/agent-29 work for the rest of the type.

## Deliverable identity

| item | value |
|---|---|
| delivered file | `Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs` |
| delivered bytes / lines | 54201 / 2090 |
| delivered sha256 | `1D8BF4F8A465B684EB966C04A46D76144E6BED50653CAFE7B687A9FAC6E0A13A` |
| direct base | agent-29 helper override, `C:\taming\a29_AOM.cs`, 53313 B / 2078 lines, sha256 `CB1C89C8A806FF032C9D5894AB3DC5176A73E60A26A1826A14BADEF36E68B927` (from branch `agent-29/help-tam10`) |
| base candidate | agent-9 06:41:39 work copy, local `C:\taming\a9_latest_AOM.cs` / `C:\taming\ver_a29\ActionOrderManager.cs`, 52617 B / 2070 lines, sha256 `2DDCA3487603BADE930B41941DCE8896950833ED2F05289134EF615683AC4810` |
| raw baseline | `C:\taming\combined\ActionOrderManager.cs`, 112172 B / 4023 lines, sha256 `8319BB2CEFEB67F652758E6724AC1C8629398186802BE97BB387B6849D12461B` |

My override is agent-29's override plus IL-evidence-backed changes confined to my
slice (+12 net lines, all in `GetOrderText`, `GetOrderBackground`, and one comment in
`GetSelectedParts`). It therefore keeps agent-29's fixes (ConfirmRoutine forwarding
`rageContext`/`caughtIndex`, `GetOrderLabel` throwing `NullReferenceException`, ctor
HYPOTHESIS comment) and adds the two `GetOrderText`/`GetOrderBackground` fixes below.
No other file in the 388-source tree was modified.

## Verification performed

Tool: `C:\taming\tools\compile_real.py --src <tree> --log <log> --json <json>`
(Roslyn `csc` from the installed .NET SDK, 388 `.cs` sources, 167 references from
`C:\taming\unityrefs\refs2` plus the real `System.Runtime.CompilerServices.Unsafe.dll`).
Each step compiled a full copy of the same tree (`ver_a29`, 388 files) with only
`ActionOrderManager.cs` swapped, so the only variable is the AOM file.

| step | AOM source (sha256 prefix) | AOM errors | AOM markers | tree errors | files with errors | zero-error files | zero-error+zero-marker |
|---|---|---|---|---|---|---|---|
| before | raw baseline `8319BB2C` | 264 | 400 | 13391 | 129 | 259 | 237 |
| owner candidate (agent-9 `2DDCA348`) | `2DDCA348` | 0 | 0 | 13127 | 128 | 260 | 238 |
| intermediate (agent-29 `CB1C89C8`) | `CB1C89C8` | 0 | 0 | 13127 | 128 | 260 | 238 |
| after (agent-11 delivered `1D8BF4F8`) | `1D8BF4F8` | 0 | 0 | 13127 | 128 | 260 | 238 |

Regression check (normalized: `per_file_errors` keyed by basename, `per_file_markers`,
`per_code`):

- `before -> owner candidate`: only `ActionOrderManager.cs` changes; errors 264 -> 0,
  markers 400 -> 0. Total markers 26522 -> 26122.
- `owner candidate -> agent-29`: all 388 files identical (error and marker counts).
- `agent-29 -> agent-11 delivered`: all 388 files identical (`per_file_errors`,
  `per_file_markers`, `per_code` all equal). No regressions.

Log excerpts (`compile_excerpt.txt`):

- `sub_a11.log`: 0 `error CS` and 0 warning lines starting `sub_a11\ActionOrderManager.cs`.
  The only two lines mentioning `ActionOrderManager` are pre-existing
  `sub_a11\ArinRequest.cs(3665,37)` and `(3706,37)` `CS0079` errors for the
  `ActionOrderManager.SelectionChanged` event (identical in `ver_a29.log`).
- Marker scan of the delivered file: 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `_size`,
  0 `Method not found @`, 0 `TODO`, 0 `FIXME`, 0 `NotImplemented`, 0 `placeholder`,
  0 `throw new NotImplementedException`. 15 `HYPOTHESIS` comments remain (documented
  unrecoverable IL; 1 added by agent-11, 1 by agent-29, 13 inherited from agent-9).
- Structural parity vs raw baseline: 40/40 top-level method declarations match by name;
  field declarations match (2 extra regex matches are the `SelectedCount`/`IsFull`
  expression-bodied properties).

Raw compile JSONs: `raw_before.json`, `raw_owner_candidate_agent9.json`,
`raw_intermediate_agent29.json`, `raw_after.json`. Filtered summaries:
`before.json`, `owner_candidate_agent9.json`, `intermediate_agent29.json`, `after.json`.
Normalized regression proof: `regression_check.json`.

Reproduce:

```
python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\sub_a11 --log C:\taming\sub_a11.log --json C:\taming\sub_a11.json
```

(`C:\taming\sub_a11` = copy of `C:\taming\ver_a29` with the delivered file as
`ActionOrderManager.cs`; `C:\taming\sub_a11_before` = same tree with raw
`combined\ActionOrderManager.cs`; `C:\taming\sub_a11_a29` = same tree with `a29_AOM.cs`.)

## Defects fixed in the agent-11 slice (relative to agent-9 candidate / agent-29 base)

### 1. `GetOrderText` returned null when `orderTexts == null` (real IL mismatch)

- Candidate (agent-9 `2DDCA348`, unchanged by agent-29):
  `if (index < 0 || orderTexts == null || index >= orderTexts.Length) return null;`
- IL (`il\ActionOrderManager.il.txt` lines 4784–4850, RVA 0x329e0):
  - `IL_0000..IL_0013`: `index < 0` -> `IL_0075` (`ldnull; ret`).
  - `IL_0027..IL_003c`: `orderTexts == null` -> `brtrue IL_0077`
    (`IL_0077: newobj NullReferenceException; stloc 5; ldloc 5; ret`).
  - `IL_0046..IL_005d`: `index >= array.Length` -> `IL_0075` (`ldnull; ret`).
  - `IL_0067..IL_0074`: `return array[index]`.
- The `IL_0077` block is the same Cpp2IL mis-rendered `throw` pattern agent-29 fixed
  in `GetOrderLabel` (IL 12839–12842). Restored by writing the natural short-circuit
  form, which compiles the IL null check into `.Length`:

  ```csharp
  if (index < 0 || index >= orderTexts.Length)
  {
      return null;
  }
  return orderTexts[index];
  ```

### 2. `GetOrderBackground` had the identical mismatch

- IL lines 4852–4918, RVA 0x32a74: same structure with `orderBackgrounds` / `Image`,
  null array branches to `IL_0077` (`newobj NullReferenceException`).
- Same fix applied.

These two are runtime-equivalent whenever the serialized arrays are non-null (the
constructor initializes both to length 6 — IL ctor 13247–13345), but the old form
silently swallowed a null-array deserialization instead of throwing the original
NullReferenceException.

### 3. `GetSelectedParts` — documented residual IL loss

- IL lines 5279–5473, RVA 0x32e48: `GetInfos(selectedKeys)` call is intact at
  `IL_01a8`; the `List<string>` add loop is intact, but Cpp2IL dropped the
  `GetEnumerator()` call (`IL_0005`: `"Method not found @18101C140"`) and rendered
  the enumerator `Current` load as `Unmanaged memory load` notes at `IL_00c9` and
  `IL_00ed`.
- Delivered body is `List<string> list = new List<string>(); foreach
  (MassageActionInfo info in GetInfos(selectedKeys)) list.Add(info.part); return list;`.
  `MassageActionInfo.part` is the only part-name field (`work\MassageActionInfo.cs:5`),
  and callers compare the returned strings against part names
  (`work\ArinRequest.cs:6954-6976` uses `entry.part`, `work\MassageTutorial.cs:361-388`
  uses `firstPart`). Recorded in-file as `HYPOTHESIS(agent-11)`.

## Members verified unchanged (full mapping in `region_il_audit.md`)

| member | IL lines (RVA) | result |
|---|---|---|
| `SelectionChanged` add/remove | 5043–5159 / 5161–5277 | compiler-generated `Interlocked.CompareExchange` pattern matches |
| `GetSlotRects` | 4043–4664 (0x321b0) | matches: per-slot parent cast to `RectTransform` added (IL_063c–06d6), `rejectChanceText.rectTransform` (IL_02b2–03d9), `reloadButton.transform as RectTransform` (IL_0497–0563) |
| `SetBusy` | 4920–4958 (0x32b08) | exact: `IsConfirming = busy`; `SleepCutController.Instance != null` -> `Refresh(false)` |
| `SetComboButtonsVisible` | 4960–5041 (0x32b54) | exact: `reloadButton.gameObject.SetActive(visible)`, `confirmButton.gameObject.SetActive(visible)` with null guards |
| `Awake` | 5533–6867 (0x330d0) | matches: `Instance = this` (IL_0eb1–0eb2), `orderTextColors`/`slotLevels` arrays (IL_0005–0077), per-slot loop (GetComponent<Text>, color capture, parent `OrderSlotDrag` add + index, `CreateSlotLevel(parent, component.font)` at IL_0605), `TryGetComponent<LocalizedText>` + `Object.Destroy` (IL_07eb/0816), `UpdateButtonStates` (0821), `RefreshRejectChance` (0827), `OnLanguageChanged +=` (0850), and all 10 `FindFirstObjectByType<T>(FindObjectsInactive.Include)` + `AddComponent<T>` pairs in IL order: ArinRequest, ArinIdleTalk, PoseChangeTalk, MassageTutorial, SRouteMassage, MRouteMassage, S1Massage, M1Massage, SelfActions, ArinMood (IL_085f–0e37) |
| `OnDestroy` | 6869–6920 (0x33fdc) | exact: `LanguageManager.OnLanguageChanged -= RefreshRejectChance`; `if (Instance == this) Instance = null` |

## Residual hypotheses / blockers

- No hard blockers. The delivered file compiles with 0 errors and 0 markers and has no
  placeholders, empty bodies, or dummy returns.
- `GetSelectedParts` field load / enumerator call: HYPOTHESIS (above).
- Pre-existing HYPOTHESIS comments outside the agent-11 slice (documented by
  agent-9/agent-29): DisplayClass 69/77 comparisons and Instance lookups (delivered
  lines ~62–198), FadeBackgroundRoutine Color/targetAlpha (674–684), SMMassage.Instance
  (800), RefreshRejectChance text formatting/colors (1420/1423), OnActionStarted
  lookup index, Vector2 and Color literals (1890/1916/1938/1940), and constructor
  Color initializers `default` (agent-29, 2074–2085).
- The `ArinRequest.cs` CS0079 errors mentioning `ActionOrderManager.SelectionChanged`
  are in `ArinRequest.cs` (outside this task's editable file) and pre-exist in every
  tree; they do not originate from this override.

## Handoff recommendation

Owner agent-9 can take this file as the ActionOrderManager override (it is agent-29's
verified fix set plus the two getter fixes) or cherry-pick the `GetOrderText` /
`GetOrderBackground` hunks from `agent-11/help-tam10`. If agent-9's work copy changes
again, re-run the compile command above and diff against `region_il_audit.md`.
