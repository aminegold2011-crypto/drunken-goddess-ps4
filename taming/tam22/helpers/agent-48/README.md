# tam22 helper drop - agent-48

Clean 0-error / 0-marker full-file overrides reconstructed from the recovered
`Assembly-CSharp.dll` IL (3,726,848 B, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`) plus the raw stripped
source (field/method signatures, serialized tooltips and headers):

- Round 1: `Assets/Scripts/Assembly-CSharp/ModeRuleHint.cs` - **105 -> 0 errors**,
  **180 -> 0 active markers**, 10,306 bytes, 314 lines, sha256
  `ba0719c5f717e870846aa6c63ffdc13efb2614058b5c0ec6e0d5ca74c6d30a5c`.
- Round 2: `Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs` - **89 -> 0 errors**,
  **121 -> 0 active markers**, 16,007 bytes, 355 lines, sha256
  `1e9b9c1e551b0b691bd5cfcedccd03ff0506a8cb384f79db25832b067286cc5c`.
- Round 3: `Assets/Scripts/Assembly-CSharp/MapManager.cs` - **92 -> 0 errors**,
  **147 -> 0 active markers**, 23,393 bytes, 821 lines, sha256
  `b4e03c6c05bfd713c61b180c382ff03f3727795fbcb04bad60a5b85f17602fae` (22 HYPOTHESIS
  comment lines; pattern tables PE-verified at RVAs 0x2100 / 0x2218).
- Round 4: `Assets/Scripts/Assembly-CSharp/M1Massage.cs` - **101 -> 0 errors**,
  **241 -> 0 active markers**, 17,396 bytes, 643 lines, sha256
  `31a0a17393f4d6e44976c11e69ee43ca3b931692d2f3eee8939d0b3922694fa4` (9 HYPOTHESIS
  comment lines, 11 HYPOTHESIS entries in `manifest.json`; 12 baseline error codes).

Identical copies are committed at:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/{ModeRuleHint,ArinNextPanel,MapManager,M1Massage}.cs` (canonical override path)
- `taming/tam22/helpers/agent-48/Assets/Scripts/Assembly-CSharp/{ModeRuleHint,ArinNextPanel,MapManager,M1Massage}.cs` (helper drop)

Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 refs):
- ModeRuleHint: errors 12,849 -> 12,744 (-105), files_with_errors 111 -> 110,
  files_zero_error 277 -> 278, zero-error+zero-marker 275 -> 276, active markers
  23,496 -> 23,316 (-180), hard markers 0 -> 0, **0 regressions in any other file**
  (17/17 conservation checks pass).
- ArinNextPanel: errors 12,849 -> 12,760 (-89), files_with_errors 111 -> 110,
  files_zero_error 277 -> 278, zero-error+zero-marker 275 -> 276, active markers
  23,496 -> 23,375 (-121), hard markers 0 -> 0, **0 regressions in any other file**
  (18/18 conservation checks pass).
- MapManager: errors 12,849 -> 12,757 (-92), files_with_errors 111 -> 110,
  files_zero_error 277 -> 278, zero-error+zero-marker 275 -> 276, active markers
  23,496 -> 23,349 (-147), hard markers 0 -> 0, **0 regressions in any other file**
  (18/18 conservation checks pass; only `MapManager.cs` differs between the 710-file
  baseline and after trees).
- M1Massage: errors 12,849 -> 12,748 (-101), files_with_errors 111 -> 110,
  files_zero_error 277 -> 278, zero-error+zero-marker 275 -> 276, active markers
  23,496 -> 23,255 (-241), hard markers 0 -> 0, **0 regressions in any other file**
  (18/18 conservation checks pass; only `M1Massage.cs` differs between the baseline and
  after trees; per-code delta matches the 12 baseline error codes exactly).
All HYPOTHESIS-labelled spots are listed in each `evidence/manifest.json` and marked inline
in the source (`HYPOTHESIS`). `MapManager.WL`/`ML` lost constants return `default(Vector2)`
instead of invented coordinates. `M1Massage.cs` uses natural C# `yield` iterators and no
compiler-generated state-machine noise; dropped boxed log arguments / struct or CustomEntry
stores are labelled HYPOTHESIS inline.

Evidence:
- canonical: `taming/tam22/evidence/agent-48/{compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_ModeRuleHint_errors.txt,build_evidence.py}`
  and `taming/tam22/evidence/agent-48/ArinNextPanel/`,
  `taming/tam22/evidence/agent-48/MapManager/`, `taming/tam22/evidence/agent-48/M1Massage/`
  (same file set per round)
- mirrored here under `evidence/`, `evidence/ArinNextPanel/`, `evidence/MapManager/` and
  `evidence/M1Massage/` (identical bytes)

Helper report: `reports/helpers/tam22-agent-48.md` (copy: `helper-report.md`).

For owner a57: copy `Assets/Scripts/Assembly-CSharp/{ModeRuleHint,ArinNextPanel,MapManager,M1Massage}.cs`
over the merged tree; no other files were touched. Other cluster-H files remain for
other helpers/owner.
