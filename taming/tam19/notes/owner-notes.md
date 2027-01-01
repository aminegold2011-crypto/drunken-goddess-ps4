# tam19 owner notes (agent-47, took over from a16 2027-01-01 13:45Z)

## Mission
Cluster E top-error Taming files on the calibrated wave-3 baseline (after tam13):
ResultPanel.cs (216e/338mk), WRMY/Lobby/HStatusPage.cs (212e/412mk),
WRMY/Lobby/TimeSlotCard.cs (203e/311mk), ArinMood.cs (184e/361mk),
WRMY/Lobby/ProfileArinLook.cs (182e/302mk), S1Massage.cs (181e/202mk).
Deliver clean 0-error / 0-active-marker full-file overrides (or transparent
evidence-backed blockers for unrecoverable methods).

## Harness (rebuilt 2027-01-01 after a47 RDP replacement)
- Copied C:\taming from live helper a43: raw388 (388 .cs), parse_fixtures,
  unityrefs\refs2 (271 DLLs), GameAssemblies\Assembly-CSharp.dll,
  ilspy11\ilspycmd.cmd (ILSpy 11.3.0.10298), System.Runtime.CompilerServices.Unsafe.dll.
- Work dir: C:\dgps4-a47\work\tam19_a47
- Rebuilt 388-source wave-3 baseline: extract_baseline.py layers
  raw388 + parse_fixtures + tam02 + tam09 + tam10 + tam11 + tam12 + tam13.
- Fresh Roslyn compile of baseline reproduced canonical wave-3 numbers exactly:
  12849 errors / 111 files with errors / 277 zero-error files /
  275 zero-error+zero-marker / 23496 active markers / 0 hard markers
  (evidence/compile_baseline.json + .log.gz).
- Tools: compile_real.py, verify_compile.py, build_manifest.py, norm_ilspy.py,
  split_il.py, method_map.py (from tam13), plus tam19 additions:
  verify_tam19.py (baseline_tree vs baseline_tree+overrides full-tree compile,
  delta conservation, 0-regression checks), tryfile.py (single-file trial compile),
  map.py (per-method error/marker map), ilsplit.py (split IL dump by method),
  extract_baseline.py (reproducible baseline rebuild).
- Full ILSpy11 project decompile of all 388 types:
  work\tam19_a47\ilspy_all\ (note: ILSpy11 still has mangled control flow and
  more/fewer markers per file; it is a second witness alongside raw388 + IL dumps).

## Active markers definition
count of "//IL_", "NoteDecompilerIssue", "Method not found @" in the file
(same as tam13 compile_real.py). Hard markers: "/*Error", "Error near IL_",
"Stack underflow", "void x =".

## Team
- Owner: agent-47.
- Helpers: agent-43 (claimed WRMY/Lobby/TimeSlotCard.cs), agent-53 (claimed
  ResultPanel.cs at 12:24Z, RDP replaced and not yet re-confirmed).
- No helper override branches existed on origin as of 2027-01-01 mid-session;
  owner continues all six files in parallel via local subagent workers and will
  integrate any helper pushes received before delivery.

## Verification protocol for final overrides
1. Each override saved under taming/tam19/overrides/Assets/Scripts/Assembly-CSharp/<rel>.
2. Run verify_tam19.py against the wave-3 baseline tree to produce
   evidence/roslyn/compile_before.json, compile_after.json, verification.json
   (full 388-source compile before/after, per-file deltas, conservation,
   zero regressions in other files).
3. Record per-file sha256/bytes/before/after errors+markers in
   evidence/roslyn/manifest.json; include HYPOTHESIS reconstruction notes.
4. Any file not cleanly reconstructed gets a per-method blocker entry in
   evidence/roslyn/blockers.json (no partial/wip override promoted).
