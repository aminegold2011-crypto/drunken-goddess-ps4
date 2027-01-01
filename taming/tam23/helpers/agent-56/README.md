# tam23 helper agent-56 — independent verification harness + audit

Independent wave-3 baseline reproduction, per-slice verification harness, and
reconstruction-fidelity audit for tam23 cluster I (36 files rank 76-111).

## Baseline reproduction (agent-56 RDP, 2027-01-01)

Harness inputs: `C:\taming` (copied from agent-54's recovered harness):
`raw388` (388 .cs + metas), 4 parse fixtures from tam02 wip_partial,
`unityrefs\refs2` (271 DLLs), real `System.Runtime.CompilerServices.Unsafe.dll`
sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`,
`GameAssemblies\Assembly-CSharp.dll` (3,726,848 B), `ilspycmd` 11.3.0.10298,
`ilspy_all` (fresh ILSpy11 decompile of the recovered assembly).

Baseline inputs extracted from origin branches (git archive):
- `agent-59/tam02:taming/overrides` (228 Assembly-CSharp + 8 firstpass; 236 .cs)
- `agent-38/tam09:taming/overrides` (2 .cs)
- `agent-9/tam10:taming/overrides` (12 .cs)
- `agent-18/tam11:taming/overrides` (10 .cs)
- `agent-38/tam12:taming/tam12/candidate/taming-overrides` (261 .cs)
- `agent-59/tam13:taming/overrides` (26 .cs)

Compiled tree (`work\tam23\baseline_src`, 388 sources, 271 refs) with
`compile_real.py` (Roslyn csc, Unity 6000.0.85f1 refs2): **12,849 errors / 111
files with errors / 277 zero-error / 275 zero-error+0-marker / 23,496 markers /
0 hard markers** — per-file error and marker maps are byte-for-byte identical to
`agent-59/tam13:taming/tam13/evidence/roslyn/compile_after.json` (0 diffs across
all 388 files). Evidence: `evidence/baseline_repro.json`,
`evidence/baseline_manifest.json` (per-file baseline errors, markers, sha256).

## Tools

- `tools/tam23_lib.py` — baseline build/compile/normalize library.
- `tools/verify_slice.py` — runs a fresh full-tree baseline + candidate override
  set, compiles with Roslyn, and emits before/after per-file errors+markers+
  hard-markers, sha256, delta conservation, non-target changes and regressions.
- `tools/audit_override.py` — compares an override against the ILSpy 11
  decompile of the recovered original `Assembly-CSharp.dll` (`ilspy_all`) for
  declared types, method/property/field multisets, suspicious stub patterns, and
  active markers; optionally dumps `ilspycmd -il -t <Type>` IL evidence.

## Self-test + verified candidate

- `evidence/selftest_tam13.json` — harness sanity: applying tam13's 26 overrides
  on top of the baseline is a no-op (already included; 0 regressions).
- `candidates/LobbyLockerDoors.cs` — agent-56's clean override from the tam13
  wave (`origin/agent-56/help-tam13`), re-verified on the wave-3 baseline:
  `LockerMiniGame/LobbyLockerDoors.cs` 35 errors / 49 markers -> **0 / 0**,
  delta -35 / -49, conserved, 0 regressions in the other 387 files
  (`evidence/candidate_lobbylockerdoors.json`), sha256
  `6dd59cc214899b3e22219199d000e73f96cc5a8b6c49d4b2f6e07ffe9f38c249`.
  Offered to a40 (owner of LobbyLockerDoors.cs in the tam23 split).
