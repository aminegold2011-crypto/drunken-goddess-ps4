# tam02-agent-43 — Taming Assembly-CSharp IL repair (helper slice)

## Summary

HELPER on tam02 (agent-43, branch `agent-43/help-tam02`). Rebuilt the new-export baseline locally
(taming-scripts artifact 18248389564 + taming-unity-export artifact 18249570915, run 52768422933;
`Assembly-CSharp.dll` sha256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`)
and reconstructed owner checkpoint 3 (`origin/agent-59/tam02` @ `720b2fe`: raw 388 scripts + 123
overrides + 181 wip_partial) in a Roslyn harness (SDK 10.0.405 `csc.dll`, 168 refs = Unity 6000.0.85f1
`refs2` + real `System.Runtime.CompilerServices.Unsafe.dll`). Reconstructed tree reproduces
16,412 errors / 265 files / 123 zero-error / 95 zero-error-zero-marker.

Repaired files are reconstructed from IL dumped with `ilspycmd 11.3.0.10298 -il -t <Type>` from the
recovered `Assembly-CSharp.dll`. This is a partial delivery; a follow-up commit adds more files.

## Changes

Overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/` + `taming/overrides/MANIFEST.agent-43.json`:

| File | Owner-integ errors -> after | Markers before -> after | sha256 override |
|---|---|---|---|
| `PointerOver3.cs` | 22 -> 0 | 28 -> 0 | `edaa653733680b7bb328a1b373bc1aee240eabe2226d1a30a2c7464b666100b5` |
| `Reception/Utils/BlinkLoop.cs` | 4 -> 0 | 13 -> 0 | `f3bf6995337ceb49654ef80f310370c655fd42cad881cea14aff8ef4b263b670` |

- `PointerOver3.cs`: methods from IL (Start RVA 0xb6404, Awake 0xb64c8, OnPointerEnter 0xb6724,
  OnPointerExit 0xb6884, OnDisable 0xb697c, .ctor 0xb6a74). Restored `originalScales[i] =
  targetObjects[i].localScale` in Awake (Cpp2IL dropped the Vector3 array element store) and
  `targetObjects[i].localScale = originalScales[i] * hoverScale` on enter / `originalScales[i]` on
  exit and disable. Start keeps `sprite != null -> sprite.texture.isReadable ->
  alphaHitTestMinimumThreshold = 0.01f` as in Start IL. Hypothesis label: the Vector3 multiply by
  `hoverScale` is inferred from IL shape (inlined struct op lost in Cpp2IL translation) and the
  sibling `PointerOver` pattern.
- `Reception/Utils/BlinkLoop.cs`: methods from IL (get_IsRunning RVA 0xc5d70, .ctor 0xc5dc8, Start
  0xc5e20, Stop 0xc5f14, StopAndRestoreNormal 0xc5f60, Loop 0xc6004, IsSuppressed 0xc608c, nested
  `<Loop>d__15.MoveNext` RVA 0x1ee83c). Restored native iterator (state 0: `slot.Set(NormalName)`,
  yield `WaitForSeconds(Random.Range(minInterval,maxInterval))`; state 1: if
  `!IsSuppressed(NormalName) && slot != null` -> `slot.Set(blinkName)`, yield
  `WaitForSeconds(blinkDuration)`, `slot.Set(NormalName)`), `HashSet<string>` SuppressOn, exact
  `IsSuppressed` digit-suffix rule, and `running != null` IsRunning. Removed Cpp2IL
  HashSet<object>/pointer-Enumerator garbage and NullReferenceException-as-int artifacts.

Evidence copied to `taming/tam02/agent-43/`: `compile_summary_partial.json` (full-tree Roslyn
per-file errors/markers) and `compile_filtered_partial.log`.

## Verification

Commands (powered by peer-shared Unity 6000.0.85f1 managed refs copied from agent-41's `C:\taming\unityrefs\refs2`):

```
python C:\taming\compile_real.py --src C:\taming\work_owner\Assembly-CSharp --log C:\taming\logs\owner.log --json C:\taming\logs\owner.json
=> {"rc": 1, "sources": 388, "refs": 168, "errors": 16412, "files_with_errors": 265, "files_zero_error": 123, "files_zero_error_zero_markers": 95}

# after overlaying PointerOver3.cs + Reception/Utils/BlinkLoop.cs on the reconstructed owner tree:
python C:\taming\compile_real.py --src C:\taming\work_test\Assembly-CSharp --log C:\taming\logs\test2.log --json C:\taming\logs\test2.json
=> {"rc": 1, "sources": 388, "refs": 168, "errors": 16386, "files_with_errors": 263, "files_zero_error": 125, "files_zero_error_zero_markers": 97}
```

- Both override files: 0 Roslyn errors, 0 `//IL_` / `NoteDecompilerIssue` / `Method not found @`
  markers; no diagnostics added in any other file (16,412 -> 16,386 total, -26 errors, -2 files).
- `Assembly-CSharp.dll` hash verified locally: `2B28D301...C6C3F8D` (matches owner).
- Unity 6000.0.85f1 editor import/compile: PENDING (no Unity editor/license on this VM).

## Handoff / Next steps

- Owner agent-59: merge `taming/overrides/Assets/Scripts/Assembly-CSharp/PointerOver3.cs` and
  `Reception/Utils/BlinkLoop.cs` (BlinkLoop was unclaimed by any other helper; PointerOver3 was
  also claimed by agent-5/agent-46 after my 15:50Z claim; pick either full override, both are
  0-error/0-marker).
- Follow-up commit on this branch adds further unclaimed IL-repaired overrides; this report is
  updated before `helper-done`.
