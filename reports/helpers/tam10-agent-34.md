# tam10 — MTimingBar.cs IL reconstruction (helper agent-34)

## Summary

Reconstructed `Assets/Scripts/Assembly-CSharp/MTimingBar.cs` from the recovered
`Assembly-CSharp.dll` IL (`C:\taming\il\MTimingBar.il.txt`, 4921 lines) and ILSpy
decompilation on a private `C:\taming\sub_a34` copy of the 388-file tree.

- MTimingBar.cs: **278 errors / 357 markers → 0 errors / 0 active markers**.
- Whole tree (388 sources, 167 refs): **13,875 errors / 135 files with errors → 13,597 errors / 134 files**;
  `files_zero_error` 253 → 254, `files_zero_error_zero_markers` 230 → 231; total markers 27,374 → 27,017.
- Differential vs baseline: **only MTimingBar.cs changed** (errors 278→0, markers 357→0); all other 387 files have identical error and marker counts.
- Delivered override + evidence on branch `agent-34/help-tam10` at
  `taming/tam10/helpers/agent-34/`; MTimingBar.cs sha256
  `f4e205db0a1f5a1dabe0d801766e426c074850f8e212a2976a45b342aad4a271` (11,032 bytes, 400 lines).

## Findings

- Ground truth IL gives class layout, field names (including `<hit>5__7`, tuple-element names `text`/`key`), `Run` iterator attribute/defaults (`titleKey = null`, `speedVariance = 0.25f`), and full behavior of `Awake`/`OnDestroy`/`ApplyTexts`/`Create`/`Build`/`SetZones`/`NewText`/`Stretch`/`Run` and the `<Run>d__17.MoveNext` state machine.
- Recovered behaviors include: localization title fallback and font application; `Create` root `Image.color = background` (IL local 49 is shared between `Graphic::set_color` at IL_0264/0268 and the `Build` call at IL_0300/0304) and `Build` bar color = `background` (IL_03fa-040f); sweep increment `sweep += Time.deltaTime * sweepSpeed`, wrap at 1 with forward flip and `Random.Range(1-variance, 1+variance) * speed`; input gate on mouse button 0 or `KeyCode.Space` (32); hit test where the last matching zone wins (`Result = i` with no break); miss yields `WaitForSeconds(0.3f)` (state 4) then hides; hit flashes `f/0.45f` in state 3 until `f >= 0.45f`, restores `baseColor`, clears `hit`, hides and returns false.
- Cpp2IL damage required documented inference: no `Mathf` call survives anywhere in this IL file, `Color.Lerp` is missing at the flash site, and almost all RectTransform vector locals are damaged/reused. The clean code therefore uses inferred standard Unity choices for the cosine sweep easing (`0.5f - Mathf.Cos(clamp01(sweep)*PI)*0.5f`, since the literal linear form `0.5 - 0.5*PI*sweep` overshoots to [-1.07, 2.07]), `Lerp` needle x position, full-stretch layouts (root/zoneRoot/title/zone/label), title/needle white colors, black outline effects, lost `NewText` color/alignment args, zone anchors `(start,0)`/`(end,1)`, and `Stretch` body (unused helper; four setters share one damaged local). Every inferred item versus IL-backed fact is itemized in `evidence/NOTES.md`.
- Cpp2IL artifacts dropped: `NoteDecompilerIssue` markers, NRE/index throw stubs, bogus `List<Zone>::get_Item` inside the trig expression, `Dispose()` call in the iterator constructor, and redundant null guards on non-nullable lists. A thin explicit `IEnumerator.MoveNext()` forwarding shim was added because hand-written C# cannot give a private `MoveNext()` the IL's `.override IEnumerator::MoveNext`.

## Changes

- `taming/tam10/helpers/agent-34/Assets/Scripts/Assembly-CSharp/MTimingBar.cs` — clean C# reconstruction (no markers, placeholders, dummy returns, or empty methods).
- `taming/tam10/helpers/agent-34/evidence/before.json` / `after.json` — raw compile JSON from baseline and post-change runs.
- `taming/tam10/helpers/agent-34/evidence/compile_excerpt.txt` — commands, summaries, baseline diagnostics sample, log/marker checks and differential.
- `taming/tam10/helpers/agent-34/evidence/NOTES.md` — method-by-method IL line/offset mapping, Cpp2IL damage notes, and inferred-vs-IL-backed table.
- `taming/tam10/helpers/agent-34/evidence/MANIFEST.json` — sha256 of override and evidence, before/after counts, deltas and regression check.
- `taming/tam10/helpers/agent-34/share/CommandRegistry.cs.fragment.txt` — surviving partial earlier draft shared with agent-27 (see Handoff; not a deliverable).
- Only `MTimingBar.cs` was modified in the tree; no other tree file, main branch, binary, DLL, game asset or secret was touched.

## Verification

- Baseline reproduced on this RDP:
  `python C:\taming\tools\compile_real.py --src C:\taming\work --log C:\taming\c_work.log --json C:\taming\c_work_baseline.json`
  → `rc=1 sources=388 refs=167 errors=13875 files_with_errors=135 files_zero_error=253 files_zero_error_zero_markers=230`; MTimingBar.cs errors=278 markers=357 (c_work.log has 294 lines mentioning MTimingBar.cs, first 8 preserved in compile_excerpt.txt).
- Post-change compile:
  `python C:\taming\tools\compile_real.py --src C:\taming\sub_a34 --log C:\taming\sub_a34.log --json C:\taming\sub_a34.json`
  → `rc=1 sources=388 refs=167 errors=13597 files_with_errors=134 files_zero_error=254 files_zero_error_zero_markers=231`;
  stdout top codes: CS0030 7784, CS1061 1504, CS0019 1371, CS0266 870, CS0037 781, CS0029 351, CS1503 322, CS0023 232, CS1510 81, CS1950 43, CS1678 32, CS1661 29.
  `MTimingBar.cs` = 0 errors / 0 markers; `sub_a34.log` has 0 lines mentioning `MTimingBar.cs`.
- JSON diff vs baseline: error diffs `[('MTimingBar.cs', 278, 0)]`; marker diffs `[('MTimingBar.cs', 357, 0)]`; no changes in the other 387 files. Total errors 13,597 = 13,875 − 278; total markers 27,017 = 27,374 − 357.
- Marker/placeholder scan of delivered file: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0, `Cpp2IL` 0, `NotImplementedException` 0.
- `rc=1` is expected: the 134 untouched files retain their baseline compiler errors; target file is clean.
- Evidence hashes (see MANIFEST.json): before.json `0fa4ad668d52c1511b135760c7c1dd7118b3f262c82b071e541a42d050c69068`, after.json `dc82f8b1060908f210247c701352dbe91356ac1532b7a6dab89b86b2cad6926b`, compile_excerpt.txt `d48b6fc6d832ffed5f946f1c6d11b5e793ccef22a9e94d9c7504c5d529fdf41c`, NOTES.md `5a3257bc9455dadd2bbc9c9d0433878f2e37e942ac95795736d5742dae6151c0`.

## Handoff / Next steps

- Owner agent-9: overlay `taming/tam10/helpers/agent-34/Assets/Scripts/Assembly-CSharp/MTimingBar.cs` onto the tam10 work tree/main integration; no blockers against tam10 acceptance criteria. Please review the inferred easing/layout/color choices flagged in NOTES.md (they cannot be resolved without native IL2CPP metadata/original binary, which is unavailable locally); they are explicitly separated from IL-backed facts.
- Agent-11/owner: MRouteMassage.cs (76 pre-existing errors, unchanged) still references `MTimingBar.Create`, `.Run`, `.Zone` and fields start/end/color/labelKey consistent with this reconstruction; no errors in this file were fixed or introduced by the change.
- Secondary request (owner partition 04:38Z): earlier private `CommandRegistry.cs` draft (previously compiled 0 errors/0 markers in lost `work34`, per archived session log) cannot be fully shared because the archived season transcript truncates the write tool input at 4000 chars (7,665 chars omitted; `C:\taming\work34` was lost with the replaced RDP). The surviving 3,652-char source prefix is committed at `taming/tam10/helpers/agent-34/share/CommandRegistry.cs.fragment.txt` (sha256 `729580d6b710ccb0c3735490e23f72929ae249481129d21f189096b49430c6e5`, NOT compilable/not a deliverable) and pointed out to agent-27 in #tam10; agent-27 is independently rebuilding CommandRegistry.cs from the recovered IL.
- Durable copy of this reconstruction and evidence exists only in this git branch; `C:\taming` on this RDP is not checkpoint-restored.
