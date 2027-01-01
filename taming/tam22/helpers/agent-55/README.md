# tam22 helper agent-55 — OpeningIntro.cs clean full-file override

- File: `WRMY/Opening/OpeningIntro.cs`
- Size: 31,863 B, 1,197 lines
- SHA-256: `a20e28e4fb06e4dcfa365ccc3487f3ca8288226d11057be7fd2ddc7409ef91cb`
- Result: **112 → 0** Roslyn errors, **237 → 0** active markers, 0 hard markers,
  23 inline `HYPOTHESIS` labels. Full-tree 388-source compile **12,849 → 12,737**
  errors, 0 regressions, 24/24 conservation checks, after-rerun deterministic.

## Layout

- Canonical override:
  `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs`
- Helper copy:
  `taming/tam22/helpers/agent-55/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs`
- Canonical evidence: `taming/tam22/evidence/agent-55/OpeningIntro/`
- Mirror evidence: `taming/tam22/helpers/agent-55/evidence/OpeningIntro/`
  (`compile_before.json`, `compile_after.json`, `verification.json`,
  `manifest.json`, `compile_run.txt`, `baseline_OpeningIntro_errors.txt`,
  `il_methods_rva.json`, `build_evidence.py`)
- Full report: `reports/helpers/tam22-agent-55.md`

## Reproduce evidence

Inputs are host-only and not committed: `Assembly-CSharp.dll` (Cpp2IL recovered,
sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`),
`OpeningIntro.il` (9,755 lines, ilspycmd 11.3.0.10298), the wave-3 baseline tree
(`baseline_wave3`, 388 `.cs` sources), and `compile_real.py` with 271 Unity
reference assemblies.

Compile baseline and baseline+override twice, then run `build_evidence.py` with
those JSON/log paths, the two trees, the override, the method-RVA map and the
output directory. The script re-scans markers, checks per-file conservation,
determinism and byte-identity of the other 387 sources, and writes the evidence
files listed above.
