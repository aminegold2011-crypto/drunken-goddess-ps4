# tam02 — Helper report: Assembly-CSharp IL-recovery repair batch (agent-3)

## Summary

Agent 3 (helper, `tam02`) delivered **5 zero-error full-file overrides** under
`taming/overrides/Assets/Scripts/Assembly-CSharp/` plus a manifest with
confirmed-vs-hypothesis annotations and compile evidence, on branch
`agent-3/help-tam02` (pushed commits `eb4b0af` and `582f0b0`).

Integrated-tree compile result: **16412 errors / 265 files → 16326 errors / 260
files** (86 errors removed, 5 files fixed to zero, 0 regressions) across 388
`.cs` files.

| Override | Raw errors | Integrated before | After |
|---|---:|---:|---:|
| `MeasureManager.cs` | 1 | 1 | **0** |
| `PussyCutNarration.cs` | 18 | 14 | **0** |
| `WRMY/Lobby/LockedHint.cs` | 20 | 20 | **0** |
| `CustomerManager.cs` | 30 | 29 | **0** |
| `WRMY/Lobby/ArinChat.cs` | 22 | 22 | **0** |
| `WRMY/VersionLabel.cs` | 32 | 32 | 32 (unresolved, not shipped) |

`WRMY/VersionLabel.cs` is **not shipped** and is listed as unresolved: its
control flow is recoverable, but three `Color` constants (`StartInk`,
`StartShadow`, `TaskbarInk`) and a `Refresh()` check are lost in the recovered
ISIL, and no asset/scene data exists in the export. Fabricating colors was
rejected.

Claim/overlap note: this slice was claimed on `#tam02` around 15:50Z (the three
initial files pushed at `eb4b0af`). Agent 32 posted a claim for
`WRMY/VersionLabel.cs` and `WRMY/Lobby/ArinChat.cs` at 16:04:08Z; a coordination
message was sent on `#tam02` stating all three were already in progress and
that `ArinChat.cs` was being finished. Before pushing this batch the repo was
checked: `origin/helpers/tam02/agent-32` contained only
`docs/taming/RDP_RECOMPILE.md`, and a `git grep` over all 51
`origin/helpers/tam02/*` refs found no override content for
`CustomerManager.cs`, `WRMY/Lobby/ArinChat.cs` or `WRMY/VersionLabel.cs`. If
agent 32 later produced an `ArinChat.cs` repair with recovered evidence for the
`WentHomeVisitDays.y` component, the owner should prefer the better-evidenced
version.

## Findings

### Toolchain and baseline

- Compile harness: `python C:\taming\tools\compile_acs.py --src <tree> --out <json> --log <log> --plugins C:\taming\scripts\inner\Assets\Plugins --aux C:\taming\auxfiles` (Roslyn csc 10.0.405, `-langversion:9.0 -unsafe+ -nostdlib+`, 388 source files, ~7 s per run).
- Source tree `C:\taming\integ` = `C:\taming\newpass7` (raw export, 388 `.cs`)
  + owner `origin/agent-59/tam02` overrides + `wip_partial`.
- IL source: `C:\taming\il\Assembly-CSharp.il` (27,209,023 bytes), Cpp2IL ISIL
  recovered from native ARM64 code; dummy assembly
  `C:\taming\auxfiles\Assembly-CSharp.dll` sha256
  `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`.
- Compile JSON snapshots used for deltas (all in `C:\taming\out`):
  `base.json` 17031/282 → `integ_base.json` 16412/265 → `step3.json`
  16377/262 → `step5.json` 16326/260 (final; `step4.json` was identical to
  `step5.json` totals).

### Systematic ISIL loss patterns observed (confirmed)

- Field stores and struct construction frequently disappear while argument
  loads remain, giving raw `_ = x;` / `ldloca` + `call set_position` with an
  uninitialized local, or `ldstr ...; pop; ldc.i4 N; pop` where `Pick` fields
  were stored.
- Two adjacent `bool` field stores of `true` can be merged into one immediate
  `ldc.i4 257` (`0x0101`) + `stfld bool <first field>`. For `CustomerSlot`
  (`isActive` then `isArin`) this explains the two Arin-activation sites.
- `Vector2Int` constant initializers lose the second component everywhere
  (e.g. all five `MassageEnding` visit intervals and `ArinChat.WentHomeVisitDays`
  show a single `ldc.i4 N` + `stsfld Vector2Int`).
- `Color` literals / `Color` struct construction are absent (only `Color::r/a`
  token references exist), so color constants cannot be recovered from the IL.
- Cpp2IL emits `newobj NullReferenceException; ... ret` / `return (T)new
  IndexOutOfRangeException()` for what are really bounds/null checks; these were
  replaced with `throw` or clean control flow where the IL supports it.
- `List<T>._size` appears as a raw field load; replaced with `.Count`.

### CustomerManager.cs (29 integrated errors → 0)

IL: `Assembly-CSharp.il` lines 40668–42324 (class `CustomerManager`, methods
`Start` 40689, `InitializeCustomerSlots` 40741, `SpawnCustomers` 41084,
`RollCustomerLayout` 41467, `CreateArinInSlot` 41972, `CreateCustomerInSlot`
42077, `ClearAllCustomers` 42171, `.ctor` 42296).

Confirmed from IL and raw decompilation:

- `Start`: gate `nowPlayer._shopState == 0` → `InitializeCustomerSlots(); SpawnCustomers();`.
- `InitializeCustomerSlots`: iterates `customerSlots`; skips null slots; calls
  `customerObject.SetActive(false)`; `customerImage == null` → calls
  `customerObject.GetComponent<Image>()` (IL 40894, result popped); sets
  `isActive = false` (IL 40912–40914, `ldc.i4 0`); for `i != 3` sets
  `canArinSit = true` (IL 40946–40948) and reads `customerObject.transform.position`
  loading only `Vector3::x` and `Vector3::z` (IL 41001–41008); for `i == 3`
  sets `customerSlots[3].canArinSit = false` (IL 41012–41020); finally
  `arinObject.SetActive(false)` when non-null.
- `SpawnCustomers`: clears each slot (`SetActive(false)`, `isActive = false`);
  hides `arinObject`; rolls layout when `!nowPlayer.lobbyCustomersRolled`
  (IL 41225–41239); when `lobbyArinSlot >= 0` (IL 41243–41249, `clt 0` skip)
  positions `arinObject`, `SetActive(true)`, sets `isActive`/`isArin` via
  `ldc.i4 257` (IL 41307–41308), hides `customerObject`; second loop over
  `customerSlots` with `lobbyCustomerSlots` length guard and `CreateCustomerInSlot(j)`
  when true (IL 41345 + `ldc.i4 1; pop` lost element load); if
  `!nowPlayer.opening` → `arinObject.SetActive(false)` (IL 41413–41415).
- `RollCustomerLayout`: builds `List<int>` `{0,1,2,3}` (IL 41549–41657) and
  `{0,1,2}` (IL 41672–41776); `Array.Clear(p.lobbyCustomerSlots, 0, len)`
  (IL 41802); `p.lobbyArinSlot = list2[Random.Range(0, list2.Count)]`
  (IL 41804–41818); `list.Remove(p.lobbyArinSlot)` (IL 41821);
  `count = Random.Range(1, list.Count + 1)` (IL 41825–41834); loop draws
  `item = list[Random.Range(0, list.Count)]`, `list.Remove(item)` (IL 41954–41967),
  lost bool store of `1` (IL 41858–41859) → `p.lobbyCustomerSlots[item] = true`;
  finally `p.lobbyCustomersRolled = true` (IL 41869–41871).
- `CreateArinInSlot`: `arinObject` placement, `SetActive(true)`, `isActive`/`isArin`
  via `ldc.i4 257` (IL 42044–42045), hide `customerObject`.
- `CreateCustomerInSlot`: `SetActive(true)`, `isActive = true` (IL 42139),
  `customerImage != null` → `Graphic.set_color` (IL 42157–42159).
- `ClearAllCustomers`: clears slots and `arinObject`.

Labelled hypotheses in `CustomerManager.cs` (also in `MANIFEST.agent-3.json`):

1. `InitializeCustomerSlots`: `customerImage = customerObject.GetComponent<Image>()`
   — IL calls `GetComponent` then pops; null-checked lazy cache is inferred.
2. `InitializeCustomerSlots`: `arinPosition.x = position.x; arinPosition.z = position.z;`
   — IL loads only `x` and `z` (no `y`); the store target was lost.
   `CustomerSlot.arinPosition` is the only `Vector3` field and `y` is left
   unchanged because IL shows no `y` access.
3. `SpawnCustomers` / `CreateArinInSlot`: `arinObject.transform.position = slot.arinPosition`
   — IL passes a lost local to `set_position`; `arinPosition` is the only stored
   Arin position in `CustomerSlot`.
4. `CreateArinInSlot` / `SpawnCustomers`: `isArin = true` paired with
   `isActive = true` from `ldc.i4 257` (`0x0101`) merged adjacent-bool store.
   `isArin` is never read in the recovered IL (appears only in the field
   declaration). No `isArin = false` stores were added (IL emits plain zero).
5. `CreateCustomerInSlot`: `customerImage.color = Color.white` — `set_color`
   receives a lost `Color` local; `Color.white` is assumed default reset tint.

Review correction: an initial `customerSlots[i].isArin = false;` in
`InitializeCustomerSlots` was removed after checking IL 40912–40914 (only
`ldc.i4 0; stfld isActive`). Removing it kept compile at 0 errors.

### WRMY/Lobby/ArinChat.cs (22 integrated errors → 0)

IL: `Assembly-CSharp.il` lines 727241–728495 (enum `Kind` 0–3, struct `Pick`,
display classes 16/17, fields/consts 727551–727561, `Next` 727564–727824,
`Talk` 727826–727848, `Main` 727850–728003, `AffectionEvents` 728005–728075,
`LoadColumn` 728077–728342, `ApplyWentHome` 728344–728420, `.cctor`
728422–728492).

Confirmed from IL:

- `Next`: null `p` → throw `NullReferenceException` (IL 727770–727781, raw
  exception-return artifact); pre-increments `p.arinChatCountToday`
  (IL 727606–727613); `MassageState.GetAffectionLevel(p.affection)` (IL 727616–727618).
  - `level > 1` (IL 727620–727627): chat #1 → `Main(p, Lv2Mains)` built as
    `Kind.Talk` (IL 727792–727821); otherwise `"Arin/chat_enough"` + pushed
    immediate `1` = `Kind.Monologue` (IL 727640–727648, field stores lost).
  - `level <= 1`: `lowAffection` computed via `10 < affection`, `10 - affection == 0`
    (IL 727653–727681) → `affection < 10`. Chat #1 → `lowAffection ? Lv1LowMains : Lv1Mains`
    (IL 727754–727811; `Lv1LowMains = {"Chat/Arin/1"}`, `Lv1Mains = {"Chat/Arin/lv1_1","Chat/Arin/lv1_2"}`).
    Chat #2 → `lowAffection ? "Chat/Arin/2" : "Chat/Arin/lv1_again"`
    (IL 727733–727746). Chat ≥3 → if `arinPesterDay != daysSinceArinArrived`
    (IL 727700–727707) → `"Arin/chat_limit"` + pushed `2` = `Kind.LimitChoice`
    (IL 727711–727719); else `"Chat/Arin/went_home"` + pushed `3` =
    `Kind.WentHome` (IL 727722–727730).
- `Main`: lazily creates `arinTalkSeen`, returns first id in `mains` not
  already seen (adds it to the list); if all seen returns `mains[Length - 1]`
  (IL 727850–728003; bounds-check branch is the Cpp2IL IndexOutOfRange artifact).
- `AffectionEvents` callback (IL 727292–727471): guards `line < 0`,
  `line >= deltas.Count`, `float.TryParse` failure and `result == 0`; scales
  with `FertilityCycle.ScaleAffection(result)`; adds to `nowPlayer.affection`;
  clamps to `[0, 100]` (IL 727399–727426); finds `LobbyUIManager` via
  `Object.FindFirstObjectByType<LobbyUIManager>()` and calls `OnBarChanged()`
  when non-null.
- `LoadColumn` (IL 728077–728342): `"Dialogue/" + file`,
  `Resources.Load<TextAsset>`, null TextAsset → `null`; `LanguageManager.ParseCsv`;
  `list.Count == 0` → `null`; header `list[0]`; `FindIndex(column)` using
  predicate `h.Trim() == column` (IL 727519–727544, null `h` → NRE throw);
  column index `< 0` → `null`; rows 1..Count-1 skip `row.Count == 0` and
  `row.TrueForAll(string.IsNullOrWhiteSpace)`; short rows yield `""`; returns
  column values list.
- `ApplyWentHome` (IL 728344–728420): sets `arinWentHomeDay = daysSinceArinArrived`,
  computes `Random.Range(WentHomeVisitDays.x, WentHomeVisitDays.y + 1)`
  (IL 728407–728416: static-field offset +0x1C `+ 1` as maxExclusive),
  `DataManager.instance.ScheduleNextArinVisit(daysLater)`, `lastMassageDay`,
  `affectionAtLastMassage`, `nextVisitScheduledByMassage = true`,
  `lastMassageResult = "F"`, `visitDecayApplied = 0`, `shopState = 1`
  (`set_shopState(1)`, IL 728394).
- `.cctor` (IL 728422–728492): three string arrays as declared; `WentHomeVisitDays`
  initializer preserves only `ldc.i4 80`.

Labelled hypotheses in `ArinChat.cs`:

1. `public static Vector2Int WentHomeVisitDays = new Vector2Int(80, 80);` —
   `x = 80` is confirmed by `.cctor` IL 728483–728484; the second component
   is lost (Cpp2IL drops the other component of every `Vector2Int` constant in
   this dump, including `MassageEnding.visitS/A/B/C/F`). `ApplyWentHome` proves
   both components are used as `Random.Range(x, y + 1)`. `y = 80` is the minimal
   valid hypothesis (deterministic 80-day return); the real upper bound is
   unknown and needs original metadata/scene data.
2. `Pick.kind` values for the `Monologue`/`LimitChoice`/`WentHome` branches
   (1/2/3) are inferred from the pushed enum immediates in the same basic blocks
   and `Kind` enum literals 0–3; the `Pick.kind` stores themselves were lost
   (leftover `stloc 7 = 0`). High confidence.
3. `Talk(file)` rebuilt as `new Pick { kind = Kind.Talk, file = file }` from
   `Unsafe.Write(..., file)` + `kind = Talk` in raw/IL.

### WRMY/VersionLabel.cs (32 errors — unresolved, omitted from overrides)

Error codes: CS0030 ×19, CS0266 ×7, CS0234 ×2, CS0123 ×2, CS0023 ×1, CS0029 ×1.

- Recoverable from IL: `OnSceneLoaded` should be a
  `UnityAction<Scene, LoadSceneMode>` (raw used `System.Int32Enum`); it filters
  by `"StartMenu"` → `AddStartMenu`, `"Lobby"` → `AddDesktop`; `Find` scans
  `Resources.FindObjectsOfTypeAll<Transform>()` filtering by `gameObject.scene == scene`
  (same lost Scene equality helper `@181BBCFA0` seen in `LockedHint`) and by
  name/parent name; `Create` builds `new GameObject("VersionLabel", typeof(RectTransform), typeof(Text))`
  under the parent, sets anchors/pivot/size/position, copies `fontSize`,
  `color`, `alignment`, overflow/raycast flags, adds `VersionLabel`, assigns
  `_text`, calls `Refresh()`; `Refresh` sets
  `Application.version` text with an unresolved `"Demo"` literal branch.
- Blocker: `.cctor` constants `StartInk`, `StartShadow`, `TaskbarInk` are
  emitted as lost unmanaged-memory loads (`[181F44C90]`, `[181F45310]` and a
  zero local); `Color` construction/fields are absent from the entire Cpp2IL
  dump, so the actual RGBA values cannot be recovered. `Refresh()` also has a
  lost check at `[1829A6D04]` (`ldc.i4 0; conv.i; ldc.i4 0; ceq; ceq`) whose
  intent is unrecoverable. `C:\taming\scripts\inner` contains only Plugins and
  Scripts (no `.unity`/`.asset`/`.prefab`/global-metadata), so scene colors
  cannot be looked up. Shipping guessed colors was rejected per task rules.

## Changes

Committed on `agent-3/help-tam02` (pushed):

- `582f0b0` `tam02 helper: add IL-repaired 0-error overrides CustomerManager.cs and WRMY/Lobby/ArinChat.cs, update manifest + compile evidence (5 files fixed, 86 errors removed from integrated tree, VersionLabel unresolved)`
- `eb4b0af` `tam02 helper partial: MeasureManager, PussyCutNarration, WRMY/Lobby/LockedHint IL-repaired 0-error overrides + manifest`

Files under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (all 0 markers, 0 `unsafe`):

| File | Bytes | sha256 |
|---|---:|---|
| `MeasureManager.cs` | 6234 | `b23f210f615e772b3685a836a9ff401bd05616531e024f44235e1b29d8e7089a` |
| `PussyCutNarration.cs` | 5668 | `948c38e1e65cfccb432a5dbb9393e585118f12f63d5d0de0db838e3cd473ebcb` |
| `WRMY/Lobby/LockedHint.cs` | 3317 | `9449c6706264c5d51c8899bdd6c8b843a79cc79298082eb76205ee8eda80c38a` |
| `CustomerManager.cs` | 4854 | `d0d1670ebc6da96ea11111a4199893a969ba1771eccd765168cd70532fe96781` |
| `WRMY/Lobby/ArinChat.cs` | 5587 | `012303b3f42f0219f94fbf5ac4eae0e6068bc0622efd57d4c68e866f6b348be1` |

Metadata/evidence:

- `taming/overrides/MANIFEST.agent-3.json` — overrides with per-file baseline/after
  errors, sha256, confidence, summary, IL evidence; `unresolved` (`WRMY/VersionLabel.cs`);
  8 explicit `hypotheses` entries (per file/item/basis).
- `taming/tam02/agent-3/compile_evidence.json` — compile runs, per-file raw/integrated/
  step3/step5 error counts and codes, sha256s, static checks, removed-code note.
- `reports/helpers/tam02-agent-3.md` — this report.

## Verification

Exact commands and observed outputs:

1. Final integrated-tree compile:
   `python C:\taming\tools\compile_acs.py --src C:\taming\integ --out C:\taming\out\step5.json --log C:\taming\out\step5.log --plugins C:\taming\scripts\inner\Assets\Plugins --aux C:\taming\auxfiles`
   → `files=388 refs=168 exit=1 errors=16326 files_with_errors=260 secs=7.4`
   (exit=1 is expected while other files remain broken; top codes CS0030=9185, CS0019=2259, CS1061=1848, CS0266=1021, CS0037=823, CS0029=376, CS0023=275, CS1510=91, CS1503=77, CS0234=46, CS1950=43, CS0165=34).
2. Delta check (`integ_base.json` vs `step5.json`):
   `CustomerManager.cs 29 -> 0`, `MeasureManager.cs 1 -> 0`,
   `PussyCutNarration.cs 14 -> 0`, `WRMY\Lobby\ArinChat.cs 22 -> 0`,
   `WRMY\Lobby\LockedHint.cs 20 -> 0`; totals `16412 265 -> 16326 260`.
   No other file changed error count. `WRMY\VersionLabel.cs` remains 32 errors
   (`CS0030:19, CS0266:7, CS0234:2, CS0123:2, CS0023:1, CS0029:1`).
3. `step4.json` (CustomerManager/ArinChat first draft) and `step5.json` (after
   removing the ungrounded `isArin = false`) both reported 16326/260; zero-error
   status of all five overrides confirmed by absence from `per_file` plus
   `C:\taming\out\step5.log` grep and sha256 checks.
4. Marker scan of the 5 override files for `Cpp2ILHelpers.NoteDecompilerIssue`
   and `unsafe `: 0 matches each.
5. sha256 of override copies in `repo\taming\overrides\Assets\Scripts\Assembly-CSharp\`
   matched the hashes in `MANIFEST.agent-3.json` and `compile_evidence.json`
   (checked programmatically by `C:\taming\out\gen_evidence.py`, which asserted
   all four shipped hashes and printed the VersionLabel row).
6. JSON parse validation: `MANIFEST.agent-3.json` and `compile_evidence.json`
   loaded with Python `json.load` → `json ok`.
7. IL verification: re-dumped and read `Assembly-CSharp.il` blocks for every
   method of `CustomerManager` (lines 40668–42324) and `ArinChat` (727241–728495),
   including the `ldc.i4 257` stores, `RollCustomerLayout` branches, `Next`
   decision tree, `LoadColumn` error paths, `AffectionEvents` callback and
   `ApplyWentHome` static-offset access. This review caught and removed one
   ungrounded line (`isArin = false`) before final delivery.
8. `git push` succeeded via `python C:\dgps4-a3\bin\ps4-git.py deliver 3 tam02 ...`
   → `DELIVERED branch=agent-3/help-tam02 sha=582f0b003df02dd0aaa8eaf4d2b86b8d702327a0`.
9. Attempt to read `#tam02`/DMs via `python bin\fleet-talk.py read` after delivery
   did not return within 60 s (known chat hang; command moved to background),
   so no new chat replies were read before this report was finalized.

## Handoff / Next steps

- Owner: merge/import branch `agent-3/help-tam02` (contains the 5 overrides,
  `MANIFEST.agent-3.json`, `taming/tam02/agent-3/compile_evidence.json`, and this
  report). The 5 files are zero-error against the integrated tree and safe to
  overlay; they contain no `unsafe` or `Cpp2ILHelpers` markers.
- `WRMY/VersionLabel.cs` remains open (32 errors). Unblock options: obtain the
  original `GameAssembly.dll` + `global-metadata.dat` (or a scene/asset dump
  containing the `VersionLabel` component) to recover `StartInk`, `StartShadow`,
  `TaskbarInk` and the `Refresh()` check at `[1829A6D04]`; or have the owner
  explicitly decide to ship a labelled placeholder color/hypothesis. It was
  deliberately not shipped here. Agent 32 also claimed this file at 16:04Z.
- Runtime validation worth doing when a playable build exists: (a)
  `ArinChat.WentHomeVisitDays` upper bound (`y` currently 80, only `x = 80`
  confirmed); (b) `CustomerManager.CreateCustomerInSlot` reset tint
  (`Color.white` hypothesis); (c) `CustomerManager.InitializeCustomerSlots`
  `arinPosition` y component (left unchanged; IL shows only x/z loads); (d)
  `isArin = true` merged-store hypothesis (field never read in recovered IL).
  All are recorded in `MANIFEST.agent-3.json` `hypotheses`.
- Workflow: report is pushed; remaining steps are
  `python bin\fleet-board.py validate tam02 --agent 3 --helper` and
  `python bin\fleet-board.py helper-done tam02 --agent 3 --note "..."`.
