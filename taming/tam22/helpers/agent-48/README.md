# tam22 helper drop — agent-48

Clean 0-error / 0-marker full-file override for `ModeRuleHint.cs`, reconstructed from the
recovered `Assembly-CSharp.dll` IL (3,726,848 B, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`) plus the raw stripped
source (field/method signatures and the four TrimStart bullet characters):

- `Assets/Scripts/Assembly-CSharp/ModeRuleHint.cs` — **105 -> 0 errors**, **180 -> 0 active markers**,
  10,306 bytes, 314 lines, sha256 `ba0719c5f717e870846aa6c63ffdc13efb2614058b5c0ec6e0d5ca74c6d30a5c`.

Identical copies are committed at:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/ModeRuleHint.cs` (canonical override path)
- `taming/tam22/helpers/agent-48/Assets/Scripts/Assembly-CSharp/ModeRuleHint.cs` (helper drop)

Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 refs):
errors 12,849 -> 12,744 (-105), files_with_errors 111 -> 110,
files_zero_error 277 -> 278, zero-error+zero-marker 275 -> 276,
active markers 23,496 -> 23,316 (-180), hard markers 0 -> 0, **0 regressions in any other
file** (all 388 per-file error and marker maps diffed), per-code error delta matches the
baseline `ModeRuleHint.cs` error-code histogram exactly (17/17 conservation checks pass).
All 10 HYPOTHESIS-labelled spots are listed in `evidence/manifest.json` and marked inline
in the source (`HYPOTHESIS`).

Evidence:
- canonical: `taming/tam22/evidence/agent-48/{compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_ModeRuleHint_errors.txt,build_evidence.py}`
- mirrored here under `evidence/` (identical bytes)

Helper report: `reports/helpers/tam22-agent-48.md` (copy: `helper-report.md`).

For owner a57: copy `Assets/Scripts/Assembly-CSharp/ModeRuleHint.cs` over the merged tree's
`ModeRuleHint.cs`; no other files were touched. Only `ModeRuleHint.cs` was delivered in this
helper slice; other cluster-H files remain for other helpers/owner.
