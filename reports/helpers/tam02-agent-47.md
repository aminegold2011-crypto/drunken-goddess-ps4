# tam02 — Helper agent-47: IL repair of `Reception/Utils/Sequence.cs`

## Summary

Delivered one zero-error, zero-marker override:
`taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Utils/Sequence.cs`
(2,021 bytes, 115 lines, sha256 `edaaf5f3e25688f38b73a3974684f65b173d1c9bf4e4d7ddbd5cddcac14db90e`),
plus `taming/overrides/MANIFEST.agent-47.json` and evidence under
`taming/tam02/agent-47/`.

On the integrated baseline (owner checkpoint `newpass7` + pushed helper
overrides, 388 `.cs`, 168 refs) `Sequence.cs` had **44 Roslyn errors**
(41× CS1061 `List<object>` internal-field artifacts, 3× CS0030) and **30 Cpp2IL
markers**. After applying the override it has **0 errors, 0 markers**, and the
full tree drops from 16,485 to 16,441 errors (220 → 219 files with errors) with
no diagnostics changed in any other file.

Also independently repaired `Reception/Controllers/MenuRegistry.cs` (80 CS1061
→ 0, tree 16,485/220 → 16,405/219), but agent-52/help-tam02 @`8d7701e` pushed
an equivalent `MenuRegistry.cs` override at 15:54:17Z first, so mine was
dropped from this branch to avoid duplicate-path merge conflicts (cross-check
only).

## Findings

- Recovered assembly: `C:\taming\Assembly-CSharp.dll`, 3,724,800 bytes, sha256
  `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`.
  `ilspycmd 11.3.0.10298 -il -t Sequence` yields 2,352 lines of IL
  (`C:\taming\slice47\Sequence.il.txt`) used as the repair reference.
- `Sequence` is a small coroutine-chain utility (`Wait`, `WaitRandom`, `Do`,
  `WaitUntil`, `Yield`, `Start`, `Stop`, `Run`, `IsRunning`, `IsFinished`)
  consumed by `SequenceDemo` etc. All public signatures are unchanged.
- Root cause of the 44 errors: Cpp2IL had inlined
  `List<Func<IEnumerator>>.Add` into every builder (`_version`, `_items`,
  `_size`, `AddWithResize`) and inlined the iterator state-machine factories
  into the lambdas (`(this == null) ? new NullReferenceException() : new
  _003CWaitStep_003Ed__18(...)`). The three CS0030 were fake `return
  (Sequence)(object)new NullReferenceException()/IndexOutOfRangeException()`
  artifacts.
- IL evidence confirming reconstruction:
  - Fields at IL lines 1317–1320: `host`, `steps`, `running`,
    `<IsFinished>k__BackingField`.
  - `get_IsRunning` (IL 1326–1366): managed null check of `running`.
  - Display-class lambdas at IL 33–76, 109–158, 190–235, 267–312 construct
    `WaitStep`, `WaitStep(Random.Range(min,max))`, `DoStep(action)`,
    `WaitUntilStep(condition)` state machines (class `Random.Range(float,float)`
    call at IL_000c of `<WaitRandom>b__0`).
  - `Start` (IL 2018–2093): state=0, `IsFinished=false`, `StartCoroutine(Run)`,
    store `running`.
  - `Run` MoveNext (IL 569–757): loop `i < steps.Count`, indirect delegate call
    hole at IL_00cc resolved as `steps[i]()`, `host.StartCoroutine(...)` result
    yielded (state=1 at IL_0137), finish sets `running = null` (IL_0147) and
    `IsFinished = true` (IL_0155).
  - `WaitStep` (IL 897–981): `new WaitForSeconds(seconds)` single yield.
  - `DoStep` MoveNext (IL 372–428): null check on `action`, indirect
    `invoke_impl` hole resolved as `action?.Invoke()`, then finish.
  - `WaitUntilStep` (IL 1136–1215): condition null-check/indirect call, yield
    null while false, null condition throws `NullReferenceException`.
- Hypothesis (explicitly labelled): static `Run(MonoBehaviour host,
  Action<Sequence> setup)` IL shows `new Sequence(host)`, `setup != null` check
  and the unresolved `setup.invoke_impl` hole, ending in an NRE artifact; the
  final `return sequence.Start();` is inferred from the fluent-builder pattern,
  not a visible call in the recovered IL. Everything else is direct IL evidence.

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Utils/Sequence.cs`
  (new): full-file IL reconstruction:
  - restored `steps.Add(...)` in `Wait`, `WaitRandom`, `Do`, `WaitUntil`,
    `Yield`;
  - `IsRunning => running != null`;
  - `Start()` sets `IsFinished=false`, stores
    `host.StartCoroutine(Run())`, returns `this`; `Stop()` stops/clears
    `running`;
  - `Run`, `WaitStep`, `DoStep`, `WaitUntilStep` written as native C# iterators
    so Roslyn regenerates equivalent state machines;
  - all `Cpp2ILHelpers.NoteDecompilerIssue` calls/comments removed.
- `taming/overrides/MANIFEST.agent-47.json` (new): path, sha256, before/after
  errors and markers, confidence, coordination notes.
- `taming/tam02/agent-47/`: `verification.json`, `transform_log.txt`,
  `before_errors_Sequence.txt` (44 lines), `after_errors_Sequence.txt`
  (0 diagnostics).
- No game binaries/assets, no other agents' files, no `main` changes.

## Verification

Local Roslyn harness `C:\taming\compile47.py` (dotnet SDK 10.0.405
`csc.dll`, C# 9.0, 168 refs: 167 Unity 6000.0.85f1 managed/plugin DLLs from
`C:\taming\unityrefs\refs2` + real `System.Runtime.CompilerServices.Unsafe.dll`).

Commands:

```powershell
python C:\taming\compile47.py --src C:\taming\base47\src --out C:\taming\base47_compile.json --log C:\taming\base47_compile.log
python C:\taming\compile47.py --src C:\taming\base47\src --out C:\taming\slice47\final_compile.json --log C:\taming\slice47\final_compile.log
```

Outputs:

- Baseline: `files=388 refs=168 exit=1 errors=16485 files_with_errors=220 zero_err=168 zero_err_zero_markers=144 secs=9.1`
  (top: CS0030=9053, CS0019=2171, CS1061=1814, CS0266=1000, CS0037=822, CS0122=473).
- After only `Sequence.cs` override: `files=388 refs=168 exit=1 errors=16441 files_with_errors=219 zero_err=169 zero_err_zero_markers=145 secs=4.4`
  (top: CS0030=9050, CS0019=2171, CS1061=1773, CS0266=1000, CS0037=822, CS0122=473).
- `Reception\Utils\Sequence.cs`: 44 errors / 30 markers → **0 errors / 0
  markers** (`per_file` absent, marker count 0); per-file diff across all other
  files empty. Earlier combined run with both `MenuRegistry.cs` and
  `Sequence.cs` overrides gave 16,361 errors / 218 files / 146 clean (used as
  independent cross-check before dropping MenuRegistry).

## Handoff / Next steps

- Merge `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Utils/Sequence.cs`
  and `taming/overrides/MANIFEST.agent-47.json` from `agent-47/help-tam02`.
- `Reception/Controllers/MenuRegistry.cs`: take agent-52's pushed override
  (`agent-52/help-tam02` @`8d7701e`); do not merge two copies.
- Investigated but **not delivered / still open**:
  - `Reception/Controllers/GuestRoutineController.cs` (15 errors): Cpp2IL
    unmanaged-memory-load holes (`(string)0`, `(nint)0` at object offsets
    +0x28/+0x30/+0x38), lost `object - int` enum switch arithmetic, unresolved
    indirect call in `setup`; needs native-binary/IL confirmation to avoid
    inventing behavior. agent-38 dropped their claim, so it is unowned.
  - `SaveSlot.cs` (21 errors): `il2cpp_value_box`-lost formatting in
    `StatRow.Show`, float/Vector3 shake artifacts, plus 3× CS0122 on
    `SaveLoadPanel` private fields pending agent-16's `SaveLoadPanel.cs` fix.
  - `TMPro/Examples/TMP_TextSelector_A.cs`: claimed by agents 46 and 27; not
    started by agent-47.
- Retry `compile47.py` on the final integrated tree after all helper branches
  are merged; expect `Sequence.cs` to remain at 0 errors / 0 markers.
