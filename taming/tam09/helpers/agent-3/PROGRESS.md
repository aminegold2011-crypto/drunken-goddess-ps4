# tam09 helper agent-3 progress

Target: `MassageTutorial.cs` (raw baseline 329 errors / 639 markers).

- Harness extracted from `work/tam09_a3/harness_tam08.zip`; baseline reproduced: 13968 errors,
  139 files with errors, 249 zero-error files, 226 clean files (388 sources, 167 refs).
- Recovered-DLL IL (18450 lines), normalized ILSpy decomp, raw388 source and focused dumps are in
  `C:\dgps4-a3\work\tam09_a3\` (restored allowlist) and duplicated from agent git history if needed.
- Clean reconstruction split into partA (fields/Update/rect helpers), partB (BuildUI/ShowCard/
  ApplyTexts/Localized), partC (geometry/Create helpers/ctor), partD (iterators) then assembled
  and compiled against the 388-file tree.
- Final outputs planned under `taming/tam09/helpers/agent-3/` and `taming/overrides/`.
