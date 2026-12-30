# tam04 CI-drift reproduction (agent-17 helper)

- overall: **PASS** (27 checks, 0 failures)
- CI repo commit: `4fcdb108046176bd626e7ed0981ce727f546e13f` (4fcdb10 Taming decompile guard: ignore/remove empty generated _PrivateImplementationDetails_.cs)
- prepared baseline: 7190 files, 396 .cs (386 ACS + 9 firstpass + 1 Editor), 67 missing .cs.meta
- overlay applied on 4fcdb10-prepared tree: 96 files / 927,819 B -> creates orphan `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta` (278 B sha256 `14b79ed9eac7768a858f2d783b5ddb95cc27ac94bf1c841e24c24e653e7145d4`)

## Validator / verifier return codes

| step | rc | errors / failures | warnings |
|---|---|---|---|
| validate prepared 4fcdb10 | 1 | 1 errors: 6 C# file(s) contain unrecovered IL markers that cannot compile: Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenModuleUI.cs, Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs, Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs, Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs, Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs, Assets/Scripts/Assembly-CSharp/WRMY/Lobby/XwitterPage.cs | 2 |
| validate overlaid 4fcdb10 (96 files) | 1 | 2 errors: duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta | 6 C# file(s) contain unrecovered IL markers that cannot compile: Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenModuleUI.cs, Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs, Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs, Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs, Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs, Assets/Scripts/Assembly-CSharp/WRMY/Lobby/XwitterPage.cs | 1 |
| validate overlaid minus orphan meta (simulated 95) | 1 | 1 errors: 6 C# file(s) contain unrecovered IL markers that cannot compile: Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenModuleUI.cs, Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs, Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs, Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs, Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs, Assets/Scripts/Assembly-CSharp/WRMY/Lobby/XwitterPage.cs | 1 |

- owner verify (96-file overlay on 4fcdb10): ok=False failures=["scripts.zero_byte_has_meta: None"]
- owner verify (95-file simulation on 4fcdb10): ok=False failures=["scripts.zero_byte_has_meta: None", "scripts.key_meta_Assets_Scripts_Assembly-CSharp__PrivateImplementationDetails_.cs.meta", "overlay.bytes_match_project: [('Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta', 'missing in project')]"]

## Workflow drift
- `taming-ios.yml:14`: `export_run_id:`
- `taming-ios.yml:59`: `EXPORT_RUN_ID: ${{ inputs.export_run_id || '52746669712' }}`
- `taming-ios.yml:65`: `OVERLAY_DIR: "taming-overrides"`
- `taming-ios.yml:66`: `OVERLAY_REVISION: ${{ inputs.overlay_revision || '1' }}`
- `taming-ios.yml:118`: `key: Library-Taming-iOS-${{ runner.arch }}-${{ env.EXPORT_RUN_ID }}-ov${{ env.OVERLAY_REVISION }}-v2`
- `taming-ios.yml:120`: `Library-Taming-iOS-${{ runner.arch }}-${{ env.EXPORT_RUN_ID }}-ov${{ env.OVERLAY_REVISION }}-`
- `taming-ios.yml:121`: `Library-Taming-iOS-${{ runner.arch }}-${{ env.EXPORT_RUN_ID }}-`
- `taming-ios.yml:128`: `run-id: ${{ env.EXPORT_RUN_ID }}`
- `taming-ios.yml:145`: `if [ ! -d "$OVERLAY_DIR" ]; then`
- `taming-ios.yml:146`: `echo "::error title=Taming repair overlay missing::Create $OVERLAY_DIR/ in this repository with the tam01-tam05 text fixes mirrored as Assets/, Packages/ and ProjectSettings/ (see taming/ci/README.md)."`
- `taming-ios.yml:149`: `python3 scripts/taming/apply_taming_overlay.py "$OVERLAY_DIR" UnityProject --manifest overlay-manifest.json 2>&1 | tee overlay.log`
- `taming-ios.yml:846`: `echo "- Export run: \`$EXPORT_RUN_ID\`"`

