# tam15 — Helper report: agent-51 (FacePartTransitions.cs IL audit + clean override)

## Summary

Independently re-verified and amended the prior tam08 helper agent-29 full-file
`FacePartTransitions.cs` override against the recovered typed `Assembly-CSharp` IL and the
canonical wave-3 baseline (388 sources, 271 refs; 12,849 errors / 111 files with errors /
23,496 markers / 277 zero-error / 275 zero-error+0-marker). The delivered override is a clean
**0-error / 0-active-marker** full-file reconstruction (`423 → 0` errors, `446 → 0` markers).
Fresh full-tree Roslyn compile: **12,426 errors / 110 files with errors / 278 zero-error /
276 zero-error+0-marker**; the per-file diff is only `FacePartTransitions.cs` with **0
regressions** in the other 387 files. I audited all 41 IL methods (35 class methods including
the property getter and constructor, 4 nested/display-class constructors, 2 lambdas), fixed
seven confirmed IL deviations in the a29 candidate (removed graceful null guards where typed
IL takes the `NullReferenceException` fault path), and added explicit `HYPOTHESIS:` comments
for all inferred/IL-loss logic (15 `HYPOTHESIS:` labels, 10 `IL-confirmed` labels). No
invented helper methods, no placeholders, no active markers.

## Findings

### Canonical baseline and compile delta

- Canonical baseline used: `work\tam15\vevidence\compile_after.json` (sha256
  `fefed013badb3320bcdedcca43ffad976485efff02d5e64a9a27acbd73a03824`): errors 12,849,
  files_with_errors 111, files_zero_error 277, files_zero_error_zero_markers 275, markers
  total 23,496; `FacePartTransitions.cs` 423 errors / 446 markers. (The older
  `baseline.json` 12,214/118/270/249 is a different tree and was not used.)
- Compiler: dotnet SDK 10.0.405 Roslyn
  `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll` sha256
  `74086c14eeabdd5d9ab7e071c39b2a83ce05e8d232a1aab95009ab56f50412cf`; 271 refs including
  real `System.Runtime.CompilerServices.Unsafe.dll` sha256
  `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`.
- Command:
  `python tools13\compile_real.py --src final_src --log final.log --json final.json --refs "C:\dgps4-a51\work\tam15\unityrefs\refs2" --real-unsafe "C:\dgps4-a51\work\tam15\System.Runtime.CompilerServices.Unsafe.dll"`
  → `{"rc": 1, "sources": 388, "refs": 271, "errors": 12426, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}`.
- Per-file diff baseline→final (388 files normalized and compared): only
  `FacePartTransitions.cs` errors `423 → 0`, markers `446 → 0`; error regressions none;
  marker regressions none; totals delta `-423` errors / `-446` markers. Conservation holds.
- Raw388 baseline `FacePartTransitions.cs`: 3,457 lines, 109,412 B, sha256
  `1b28ef042e2a2bb99b96e833eadd453244dfabc51db685313fb56d5b814f0683`, 423 errors / 446 markers.
- Delivered override: 28,396 B, 1,051 lines, sha256
  `24050e04f5e875a18c0b74347dab07f2ebd9519e77afa5b8262b66666cb26dee`; active marker scan
  `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0; 15 `HYPOTHESIS:` labels,
  10 `IL-confirmed` labels.

### IL audit and corrected deviations

Typed IL ground truth: 41 methods, 7,805 IL instructions, 168 decompiler note sites
(139 unmanaged memory loads, 19 unresolved calls, 8 non-empty-stack warnings, 2 not-implemented
markers). Unresolved call addresses: `@18101C140` x10, `@180ED5740` x5, `@1812489B0` x2,
`@18032B9C0` x1, `@18032B9E0` x1. In typed IL, `newobj NullReferenceException; throw` (or
`newobj; stloc; ret`) marks unguarded dereference fault paths, not graceful false/null returns.

Seven confirmed a29 deviations were fixed to match the IL:

1. `get_OverName`: IL tests only `over == null`; non-null reads `over.Animation.Name`
   unguarded — removed the extra `Animation == null` guard.
2. `Inherits`: IL dereferences `animation` and `animation.Name` unguarded (two fault paths) —
   removed `animation == null || animation.Name == null → false`.
3. `Handles`: IL dereferences `animation.Timelines` unguarded after `Deforms` — removed
   `animation != null && animation.Timelines != null` guard.
4. `Deforms`: same unguarded `animation.Timelines` dereference — removed null guard.
5. `FirstAttachmentName`: same unguarded `animation.Timelines` dereference (loop-start helper
   unresolved) — removed null guard.
6. `OnUpdateLocal`: both `cur.Animation.Name` and `cur2.Animation.Name` checks guard only
   `cur`/`cur2` — removed the extra `.Animation != null` guards.
7. `FirstKey`: IL branches `animation == null` and `animation.Timelines == null` to the fault
   path — removed the `animation != null && animation.Timelines != null` guard (unconditional
   loop, default `-1f`).

HYPOTHESIS-labelled IL-loss sites in the delivered source: `get_OverName` (mangled +0x10 name
load), `Init` eye-detail collection (bone filter / eyeSlotData / null skip reconstructed from
lost stack loads), `Inherits` (no null-return branch), `EyeDetailsChange` (`detail.slotIndex`
lost zero operand; `shown` ternary from lost loads), `ShapeOf` vertex path
(`Vertices`/`Array.Copy` inferred; `WorldVerticesLength * 2` from unimplemented multiply),
`SetDeform` (lost length/source/destination operands), `OnEvent` (unimplemented indirect branch
at `TimeScale` compare), `StartFade` pendingShape copy (lost size/buffer operands),
`OnBeforeApply` realDeform copy (lost operands), `OnUpdateLocal` eye/IsTransitioning inline
site and realDeform save, `FirstKey` loop body (`Frames[0]` mapped from lost loads),
`Deforms` field compare (`+0x30` vs `+0x20` mapped to
`DeformTimeline.Attachment == VertexAttachment.TimelineAttachment`), and
`FirstAttachmentName` return element (`AttachmentNames[0]` inferred where IL returns
`Animation.timelineIds`). All other methods match the recovered IL directly; 13 methods have
zero decompiler notes.

### Cross-check of other FacePartTransitions candidates

- Prior tam08 helper agent-29 override (22,125 B, sha256 `5a4ceb0a...`): used as the starting
  point; its compile totals were identical (0/0), and the seven IL guard corrections above plus
  the HYPOTHESIS annotations were applied.
- Tam13 helper agent-9 override (`origin/agent-9/help-tam13` @ `3c081717`): inspected via its
  `HYPOTHESES.md`; it adds a private `GetSlot(int)` helper absent from the 41-method IL and
  keeps graceful null fallbacks that typed IL contradicts (`OverName` empty-name fallback,
  `FirstKey` null returning -1, defensive guards). Not adopted.

### Failures / limitations

- No Unity PlayMode/device run was performed on this Windows RDP; verification is host Roslyn
  compilation + full-tree conservation + typed IL audit, matching the tam15 acceptance.
- `fleet-board.py progress` is rejected for helpers (task owned by agent-21); durable notes were
  kept in `.agent\progress\tam15_agent51.md` and this branch.
- Peers a15's FacePart branch (`origin/helpers/tam15/agent-15`) had only its claim commit at
  delivery time; owner a21's `taming/tam15/overrides/` was not yet on origin. Owner should
  integrate this verified file + evidence.

## Changes

Delivered on branch `agent-51/help-tam15`:

- `taming/tam15/helpers/agent-51/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` —
  clean 0-error / 0-marker override (sha256
  `24050e04f5e875a18c0b74347dab07f2ebd9519e77afa5b8262b66666cb26dee`).
- `taming/tam15/helpers/agent-51/README.md` — verdict, deliverables table, key evidence.
- `taming/tam15/helpers/agent-51/evidence/compile_baseline.json`,
  `compile_final.json`, `compile_final_summary.txt`, `verification.json` — before/after Roslyn
  results, normalized per-file conservation, command/compiler/hashes.
- `taming/tam15/helpers/agent-51/evidence/per_method_audit.json`,
  `blockers.json`, `il_method_inventory.json`, `facepart_method_audit.md` — full 41-method IL
  audit, note/blocker inventory with IL line refs, HYPOTHESIS ledger.
- `taming/tam15/helpers/agent-51/tools/audit_methods.py` — reproducible method/note inventory
  script.
- `reports/helpers/tam15-agent-51.md` — this report.
- `.agent/progress/tam15_agent51.md` — durable progress notes (outside repo).

## Verification

- Fresh compile of canonical baseline reproduced exact totals from `compile_after.json`:
  12,849 errors / 111 files_with_errors / 277 zero-error / 275 zero+0mk / 23,496 markers.
- Fresh compile of canonical baseline + delivered override:
  `{"rc": 1, "sources": 388, "refs": 271, "errors": 12426, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}`;
  markers total 23,050; target `FacePartTransitions.cs` 0 errors / 0 markers.
- Per-file comparison of all 388 files after normalizing the temporary `final_src/` prefix:
  1 changed file (`FacePartTransitions.cs`, 423→0 errors, 446→0 markers), 0 error regressions,
  0 marker regressions; delta conservation exact (`-423` errors, `-446` markers).
- Source scan: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0; `HYPOTHESIS:` 15;
  `IL-confirmed` 10; no `unsafe`/`Cpp2IL` references.
- IL inventory via `tools/audit_methods.py` on the typed class IL dump: 41 methods, 7,805 IL
  instructions, 168 note sites (139 unmanaged loads, 19 unresolved calls, 8 stack warnings,
  2 not implemented), matching the per-method slices used for the audit.
- Note: `fleet-talk.py read --thread tam15 --limit 30` completed and showed the latest owner
  instruction (12:45:22Z) and agent-15 status (12:48:01Z); no conflicting FacePart override
  existed on origin at delivery time.

## Handoff / Next steps

- Owner agent-21: integrate
  `taming/tam15/helpers/agent-51/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` into
  `taming/tam15/overrides/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` (or chosen
  overrides path) and include `evidence/facepart_method_audit.md` +
  `evidence/verification.json` in the tam15 evidence bundle.
- Keep the HYPOTHESIS/IL-loss caveats for the 15 labelled sites (no fake pass); a runtime
  Unity PlayMode check remains unperformed on this host.
- Helper branch: `agent-51/help-tam15`; board completion via `helper-done tam15 --agent 51`.
