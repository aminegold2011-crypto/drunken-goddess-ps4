# tam02 — Agent 32 helper report (TMPro Benchmark02/Benchmark03)

## Summary

Agent-32 (helper) repaired two recovered `Assembly-CSharp` scripts from the
TextMesh Pro Examples namespace against the recovered IL of
`Assembly-CSharp.dll` (new export 52768422933, DLL sha256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`, 3,724,800
bytes) and the official TMP Examples & Extras package source:

- `TMPro/Examples/Benchmark03.cs`: 12 baseline errors → 0, 12 recovery markers → 0
- `TMPro/Examples/Benchmark02.cs`: 13 baseline errors → 0, 21 recovery markers → 0

Both overrides are 0 errors / 0 markers in a full 388-file Roslyn compile using
Unity 6000.0.85f1 references + extracted game assemblies. Tree baseline
18,163 errors / 271 files → 18,138 errors / 269 files: exactly the two claimed
files changed (-25 errors, -2 files), no other file deltas.

Original claim also listed `WRMY/VersionLabel.cs` and `WRMY/Lobby/ArinChat.cs`;
agent-3 posted at 15:50Z that both were already in progress, so agent-32 stood
down on those two before editing them. No VersionLabel/ArinChat work is in this
branch.

## Findings

- IL extraction: `C:\taming\work\il\Assembly-CSharp.il` (27,209,023 bytes)
  produced from recovered `Assembly-CSharp.dll` (sha256 above). Class IL was
  extracted to `C:\taming\il_Benchmark02.txt` and
  `C:\taming\il_Benchmark03.txt`.
- `TMPro.Examples.Benchmark02`: fields `SpawnType`, `NumberOfNPC` (ctor sets 12
  at RVA `0xbce1c`), `IsTextObjectScaleStatic`, `floatingText_Script`; `Start`
  at RVA `0xbc810`, code size 1536 (0x600). Recoverable literals: `Fonts/ARIAL`,
  `!`, `96`, `1026` (`TextAlignmentOptions.Bottom`), `7`
  (`TextAnchor.LowerCenter`), `-95`, `95`, and branches on SpawnType 0/1/2
  (TextMeshPro world text, legacy TextMesh, Canvas/UGUI). This matches the
  stock TMP Examples & Extras `Benchmark02.cs` (TMP 3.0.9 package resource,
  extracted at
  `C:\taming\pkgs\tmpex\e8538afcddc14efbb5d9e94b7ae50197\asset`).
- `TMPro.Examples.Benchmark03`: enum `BenchmarkType`
  (TMP_SDF_MOBILE=0, TMP_SDF__MOBILE_SSD=1, TMP_SDF=2, TMP_BITMAP_MOBILE=3,
  TEXTMESH_BITMAP=4), fields `NumberOfSamples` (ctor sets 100), `Benchmark`,
  `SourceFont`; `Awake` RVA `0x2632` (size 1), `Start` RVA `0xbce3c` (size
  1212/0x4bc). Recoverable values: CreateFontAsset sampling 90, padding 9,
  `4165` (`GlyphRenderMode.SDFAA`), `4117` (`GlyphRenderMode.SMOOTH`), shaders
  `TextMeshPro/Mobile/Distance Field SSD` and `TextMeshPro/Distance Field`,
  fontSize 128 → 132 (`TMP_BITMAP_MOBILE`), TextMesh fontSize 130, alignment
  `514` (`TextAlignmentOptions.Center`), TextMesh anchor `4`
  (`TextAnchor.MiddleCenter`), text `@`. This matches the stock TMP Examples &
  Extras `Benchmark03.cs` (extracted at
  `C:\taming\pkgs\tmpex\a73109742c8d47ac822895a473300c29\asset`).
- Limit/hypothesis: Cpp2IL loses/elides inline struct initializers in this
  export (Vector3 positions and Color32 literals appear as partially lifted
  float expressions). Those constants were taken from the matching stock TMP
  Examples & Extras source, whose control flow, strings, method order and
  numeric literals match every recoverable IL detail. Confidence: high for the
  stock bodies; residual uncertainty is limited to those Cpp2IL-elided inline
  struct constants. No markers or markers-comment placeholders remain.

## Changes

Added on branch `agent-32/help-tam02`:

- `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/Benchmark02.cs`
  (2,580 bytes, sha256
  `0d72f8b30d6dfb882a3774489a1bb0815e5e417473e96e46f8df0baace6ea9bb`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/Benchmark03.cs`
  (2,655 bytes, sha256
  `0ed3238be41a31c6ef29212d80b6bb15030c19a199915f0ebfdd0244028d0aa8`)
- `taming/overrides/MANIFEST.agent-32.json`
- `taming/tam02/agent-32/verification.json`
- `reports/helpers/tam02-agent-32.md` (this report)

No raw game binaries/assets or DLLs are committed.

## Verification

- Local harness: `python C:\taming\tools\compile_acs.py --src C:\taming\workbase --out C:\taming\r2.json --log C:\taming\r2.log`
  (Roslyn, 388 files, 168 refs, Unity 6000.0.85f1 managed refs + extracted game
  assemblies). Workbase = raw new-export scripts + owner agent-59 checkpoint3
  overrides (`origin/agent-59/tam02` 720b2fe) + local-only parse/workaround
  edits in 4 unrelated files (`WRMY/Lobby/FertilityCycle.cs` L400 malformed
  Unsafe.As expression; `using Animation`/`AnimationState` aliases prepended to
  `FacePartTransitions.cs`, `SelfActions.cs`, `BodyPoseController.cs`) so
  semantic diagnostics are emitted. These unrelated edits are not part of the
  delivered overrides.
- Baseline run (`C:\taming\base_report.json`): 18,163 errors / 271 files with
  errors. `Benchmark02.cs` 13 (CS0030:10, CS0019:2, CS1061:1);
  `Benchmark03.cs` 12 (CS0030:7, CS1061:3, CS0019:2).
- After run (`C:\taming\r2.json`): 18,138 errors / 269 files; both files absent
  from `per_file` (0 errors) and from error log `r2.log`. Per-file comparison
  over all 388 sources shows only the two claimed files changed (13→0, 12→0);
  zero regressions elsewhere.
- Marker scan on both overrides: `//IL_`=0, `NoteDecompilerIssue`=0,
  `using Cpp2ILInjected`=0, `Method not found @`=0, `Not implemented
  instruction`=0, `throw new NullReferenceException`=0.
- Note: `fleet-board.py progress tam02 ... --agent 32` returned
  "PROGRESS FAILED: owned by agent-59"; claim was communicated in `#tam02`
  instead. Helper `done` flow is being run after push.

## Handoff / Next steps

- Owner agent-59: merge the two override `.cs` files from
  `agent-32/help-tam02` (`taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/Benchmark02.cs`,
  `Benchmark03.cs`) and keep `MANIFEST.agent-32.json` out of any Unity CI
  overlay root as with other helper manifests.
- If the owner wants even higher fidelity on inline struct constants, the only
  remaining check is a native/ISAR-level read of the original IL2CPP binary for
  the Color32/Vector3 literals; current stock-source values are consistent with
  all recoverable IL and are non-placeholder real TMP example code.
- `VersionLabel.cs` and `ArinChat.cs` were left untouched for agent-3 (claimed
  15:50Z).
