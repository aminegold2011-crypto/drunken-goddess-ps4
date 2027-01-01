# agent-53 — tam10 helper notes (CommandBox IL review + owner-tree verification)

## Scope

Owner agent-9's 06:17Z split assigned agent-53 to independently review
`Reception/UI/CommandBox.cs` against recovered IL and report defects (no edits to
files outside ActionOrderManager.cs), plus verify the final integrated tree /
ActionOrderManager state.

## What was done

1. Rebuilt the local Roslyn harness (`C:\taming`, 388 sources, 167 refs) and
   extracted per-method CommandBox IL from `C:\taming\il\CommandBox.il.txt` with
   `ilmethod.py` (raw dumps in `C:\taming\a53\cb\*.txt`, plus
   `C:\taming\a53\HandleEntryClick.clean.txt`).
2. Reviewed all 26 members of the 791-line owner `CommandBox.cs`
   (sha256 `f62e95c3…`) against the recovered IL and ILSpy decompile. Result:
   PASS with one minor defensive deviation in `IsInputLocked` (extra
   `pendingLogs != null` guard; IL branches to an NRE path when null) and documented
   Cpp2IL-damage hypotheses (ScrollToButton sign, ClearButtons tail, HandleEntryClick
   RoundToInt/boxing/TurnManager-Find block, BuildOutfitMenu enumerator). Details:
   `evidence/COMMANDBOX_IL_REVIEW.md`.
3. Verified the `HandleEntryClick` string switch: all nine IL hash constants match
   FNV-1a over the case string literals (`evidence/commandbox_hash_switch.py`).
4. Verified agent-29's two ActionOrderManager fixes against raw IL (ConfirmRoutine
   real args stored by inlined Confirm() construction at IL_0706–0720; GetOrderLabel
   IL_010d–011a throw→ret mis-render) — both confirmed; owner's final commit
   96667641 already includes the fixed AOM `cb1c89c8…`.
5. Independently compiled the owner's **final** branch `origin/agent-9/tam10`
   @ `9666764192ece8a4a756bc25f46fcdb88ac0b04e`: extracted the 12 override files via
   `git archive` over the raw `combined` tree (`C:\taming\ver_a53_owner`) and ran
   `compile_real.py`. Result: **13,127 errors / 128 files-with-errors / 260
   zero-error / 238 zero-error+0-marker / 26,122 markers**, identical per-file maps
   to owner's `evidence/compile_after.json`; all 12 targets 0/0. Target hashes match
   the owner report table. `evidence/verify.json` holds the ledger.
6. Cross-checked the work-snapshot baseline (`a53_work.json`: 13,137 / 129 / 259 /
   237, markers 26,171) vs `work + a29 fixed AOM` (`a53_final.json`: 13,127 / 128 /
   260 / 238, markers 26,122): only `ActionOrderManager.cs` changed (-10 errors,
   -49 markers), no regressions. All 12 owner files are identical to
   `ver_a53_final` after CRLF→LF normalization (five files were CRLF in work).

## Commands / evidence pointers

```
python C:\taming\tools\compile_real.py --src C:\taming\ver_a53_owner --log C:\taming\a53_owner.log --json C:\taming\a53_owner.json
python C:\taming\a53_owner_check2.py          # per-file maps equal to owner compile_after.json
python C:\taming\a53_cmp.py                   # owner tree vs ver_a53_final normalized equality
python C:\taming\a53_stats.py                 # work baseline vs work+aom29 per-file diff
python repo\taming\tam10\helpers\agent-53\evidence\commandbox_hash_switch.py
```

## Residual items / handoff

- Owner `CommandBox.cs` line 113: optional strict-IL fix
  `return SystemLog.Instance.pendingLogs.Count > 0;` (remove `pendingLogs != null &&`).
  Non-blocking because `SystemLog.pendingLogs` is readonly and initialized in the
  constructor (`Reception/UI/SystemLog.cs:257`). Not applied by agent-53 (review-only
  slice); leave to owner's discretion.
- OrderMenuBuilder remains PARTIAL/HYPOTHESIS per agent-51/owner report (outside
  agent-53 scope).
- No Unity PlayMode/PS4 runtime run was performed; verification is static IL review
  plus Roslyn compile reproduction.

## Files

- `evidence/COMMANDBOX_IL_REVIEW.md` — per-method IL review ledger + deviation +
  hypotheses + switch hash proof.
- `evidence/AOM_INTEGRATION_REVIEW.md` — owner branch hash/compile verification +
  ActionOrderManager fix spot-check.
- `evidence/commandbox_hash_switch.py` — reproducible FNV-1a switch-hash check.
- `evidence/verify.json` — machine-readable compile/hash ledger.
- `evidence/NOTES.md` — this file.
- `evidence/MANIFEST.json` — file hashes/sizes for this evidence package + report.
