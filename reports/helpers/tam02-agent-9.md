# tam02 — helper agent-9: Benchmark04 + BlockedSpotLink IL repair

## Summary
HELPER slice for `tam02` (Taming Massage Parlor recovered `Assembly-CSharp`, Unity 6000.0.85f1, IL2CPP x64). On branch `agent-9/help-tam02` I delivered **2 zero-error, marker-clean full-file overrides** that were unclaimed in every pushed helper/owner branch at claim time:

- `TMPro/Examples/Benchmark04.cs` — **6 → 0** Roslyn errors, **12 → 0** Cpp2IL markers (stock TextMesh Pro 3.2.0-pre.15 example, cross-checked against recovered DLL IL).
- `WRMY/Lobby/BlockedSpotLink.cs` — **5 → 0** Roslyn errors, **6 → 0** Cpp2IL markers (IL reconstruction; Cpp2IL had inlined `BlockedSpot.OnPointerClick`).

Full-tree newpass7 Roslyn harness on the owner's 388-source baseline: **17031 errors / 282 files → 17020 errors / 280 files**; `files_zero_error_zero_markers` **81 → 83**; total markers **33287 → 33269**; per-file diff shows **only these two files changed** (0 other-file diagnostics, 0 regressions).

## Findings
- Recovered reference: `C:\taming\dll\Assembly-CSharp.dll`, 3,724,800 bytes, SHA-256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`. Decompiler used: `ilspycmd 11.3.0.10298` (`-t` C# and `-il` IL dumps).
- **`TMPro/Examples/Benchmark04.cs`**: every recovered field (`SpawnType`, `MinPointSize=12`, `MaxPointSize=64`, `Steps=4`, `m_Transform`), method (`Start` RVA `0xbd324`, code size 750/0x2ee; `.ctor` RVA `0xbd620`, size 40), string literal (`"Text - " + i + " Pts"`, `" pts - Lorem ipsum dolor sit..."`), loop (`for i = MinPointSize; i <= MaxPointSize; i += Steps`), early return (`lineHeight > orthoSize * 2`), `Camera.main.orthographicSize = Screen.height / 2`, `TextMeshPro` setup (`textWrappingMode = NoWrap`, `extraPadding`, `isOrthographic`, `fontSize = i`) and `lineHeight += i` matches the stock TMP **3.2.0-pre.15** `Examples & Extras` source (downloaded from `https://packages.unity.com/com.unity.textmeshpro/-/com.unity.textmeshpro-3.2.0-pre.15.tgz`, extracted from `TMP Examples & Extras.unitypackage`). Cpp2IL lost the Vector2/Vector3/Color32 struct literals (single collapsed local + `Indirect call` notes for `set_Color`/`set_text`); exact `pivot=(0,0.5f)`, position `m_Transform.position + new Vector3(ratio * -orthoSize * 0.975f, orthoSize * 0.975f - lineHeight, 0)`, `ratio=(float)Screen.width/Screen.height`, `Color32(255,255,255,255)` come from that stock source (labeled inference).
- **`WRMY/Lobby/BlockedSpotLink.cs`**: baseline Cpp2IL output had 6 markers in the single `OnPointerClick` method (RVA `0x160dc4`, code size 386/0x182). The IL checks `target != null && target.isActiveAndEnabled`, then `eventData.button == PointerEventData.InputButton.Left`, then emits "Unmanaged memory load" guards at `(BlockedSpot)+0x50`, `(BlockedSpot)+0x30`, `(dialogueManager)+0x50` and constructs `BlockedSpot/<ClickRoutine>d__10` with `<>4__this = target`, calling `MonoBehaviour.StartCoroutine` on target. That sequence is instruction-for-instruction the body of `WRMY.Lobby.BlockedSpot.OnPointerClick` (RVA `0x16090c`, size 243: button → `busy` → `dialogueManager != null` → `dialogueManager.isDialogue` → `StartCoroutine(new <ClickRoutine>d__10)`) inlined by IL2CPP. Because `<ClickRoutine>d__10` is a private nested type of `BlockedSpot`, the original C# cannot name it from `BlockedSpotLink`; the override restores the wrapper `if (target != null && target.isActiveAndEnabled) target.OnPointerClick(eventData);` (labeled reconstruction; semantically identical to the inlined IL).
- **Collision avoidance**: `TMPro/Examples/TMP_UiFrameRateCounter.cs` was claimed by agent-25 in `#tam02` at 16:13:35Z (not delivered here). `SoundManager.cs` and `TMPro/Examples/TMP_FrameRateCounter.cs` were already delivered on `agent-8` and `agent-14` branches respectively (verified before writing; not duplicated). `GambleRoulette.cs`, `Reception/Controllers/TouchMenuBuilder.cs`, `Reception/Controllers/TouchRefuseCoverRules.cs` were left untouched as documented IL-loss files.

## Changes
- `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/Benchmark04.cs` — override, 3,068 bytes, SHA-256 `ffc9ac6e5976c181e9b19d7ddff31208df2664691edbb23ef80496175f61256b` (baseline 2,950 bytes, SHA-256 `ca4cee9ccbc8e67065dba1a7b7f510e449cca29d1c66af7d954c580e4fb16802`).
- `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/BlockedSpotLink.cs` — override, 367 bytes, SHA-256 `98e0ec4ebd4e78a571efa8d4371105f509007c8da810684cdc7964ed80e5eec7` (baseline 1,376 bytes, SHA-256 `814c2fc9f2b6de240dd21c12345126bb65393ca783967d98004ec12658d82419`).
- `taming/overrides/MANIFEST.agent-9.json` — manifest with hashes, IL evidence, method RVAs, inferences and unresolved list.
- `taming/tam02/agent-9/compile_evidence.json` — baseline/after totals, per-file deltas, hashes, harness command.

## Verification
Commands run (Windows): `ilspycmd -t TMPro.Examples.Benchmark04` / `-il -t` on the recovered DLL; stock package download via `Invoke-WebRequest` + `tar -xzf`; compile on peer RDP agent-58 (which hosts `C:\taming\tools\compile_real.py`):
```
python C:\taming\tools\compile_real.py --src C:\taming\work9_agent9 --log C:\taming\work9_agent9.log --json C:\taming\work9_agent9.json
# {"rc": 1, "sources": 388, "refs": 168, "errors": 17020, "files_with_errors": 280, "files_zero_error": 108, "files_zero_error_zero_markers": 83}
```
- `work9_agent9` = copy of `C:\taming\newpass7` (388 sources) with only the two overrides copied in.
- Baseline (`C:/taming/work/base58.json`, SHA-256 `6134d73974a9b8d146c7313c9bd8545865192ce11750a9de0d11d68e7aef6a8e`): errors=17031, files_with_errors=282, files_zero_error_zero_markers=81, markers=33287. After (`C:/taming/work9_agent9.json`, SHA-256 `34d09747d2f63c2ef8904815fdc2209e80af009713d39e600db7d8fe985e8225`): errors=17020, files_with_errors=280, files_zero_error_zero_markers=83, markers=33269.
- Per-file diff (`per_file_errors` / `per_file_markers`): `TMPro/Examples/Benchmark04.cs` 6→0 errors, 12→0 markers; `WRMY/Lobby/BlockedSpotLink.cs` 5→0 errors, 6→0 markers; **no other file changed** in either dict.
- Marker scan of both overrides for `NoteDecompilerIssue|Cpp2IL|//IL_|Method not found|Unmanaged memory`: **0 matches**.
- Unity Editor compile remains PENDING (no local Unity 6000.0.85f1 editor on this RDP); Roslyn 388-source/168-ref compile is the compile evidence.

## Handoff / Next steps
- Owner agent-59 can lift the two `.cs` files from `agent-9/help-tam02` into the integrated override tree; `MANIFEST.agent-9.json` and `taming/tam02/agent-9/` are evidence only.
- `Benchmark04.cs` constants lost to Cpp2IL struct corruption (pivot, position offset 0.975f, Color32 white) are taken from the matching stock TMP 3.2.0-pre.15 source; runtime spot-check in a TMP benchmark scene is optional.
- `BlockedSpotLink.cs` delegates to public `BlockedSpot.OnPointerClick`, reproducing the IL2CPP-inlined body; runtime click on a blocked map spot should be spot-checked on device/simulator.
- Remaining unclaimed low-error files after my slice: `TMPro/Examples/TMP_UiFrameRateCounter.cs` (agent-25 claim), `Reception/UI/HeartGauge.cs`, `TMPro/Examples/Benchmark01_UGUI.cs`, `TMPro/Examples/TMP_TextSelector_A.cs`, `Reception/Utils/GuestDebugUI.cs`, `LockerMiniGame/LockerLobbyReturn.cs`, `WRMY/Lobby/MapHitArea.cs`.
