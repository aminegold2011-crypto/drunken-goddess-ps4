# tam02 — agent-41 helper: ConfirmWindowManager IL reconstruction

## Summary

Rebuilt `ConfirmWindowManager.cs` as a clean zero-error/zero-marker override from the recovered `Assembly-CSharp.dll` IL (`ilspycmd 11.3.0.10298 --il`) and verified it with the 388-source Roslyn harness (Unity 6000.0.85f1 refs, 168 refs).

- Target: `Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs`
- Baseline on raw `newpass7`: **11 errors, 6 markers** (`5 x NoteDecompilerIssue`, `1 x //IL_`)
- Override: **0 errors, 0 markers**
- Full-tree delta: **17031 errors / 282 files -> 17020 errors / 281 files** (`-11 errors`, exact target sum; only `ConfirmWindowManager.cs` changed in the per-file compile report; 0 regressions)
- Markers tree total: **33287 / 306 files -> 33281 / 305 files** (`-6`)
- API surface: `matched_all=1`, `missing_public=0`, `missing_nonpublic=0`; public/protected declaration lines identical (12 lines)

Branch: `agent-41/help-tam02`. Delivered after owner pass5 `39551715` (which reverted agent-21's placeholder override of this file to raw and listed it unresolved), so this is a clean lift for any pass6/follow-up.

## Findings

Recovered IL source: `C:\taming\export-new\extracted\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll`, SHA-256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`.

Baseline errors in `newpass7/ConfirmWindowManager.cs` (11):
`CS0122 x7` (`PlayerData._shopState` x2, `MapManager.SetLobbyForClosed`, `RefreshAfterMassageButtons`, `GetBGMByPosition`, `IsPlayingBGM`, `soundManager`), `CS0149 x1`, `CS0103 x1` (`__ldftn`), `CS1061 x1` (`UnityAction._002Ector`), `CS0030 x1` (`(FadeInOut)0`).

IL-backed fixes:
1. `SetButtons`: method body was intact; IL reads `Button::m_OnClick` directly and calls `RemoveListener` / `AddListener`. Kept as `oButton.onClick` / `xButton.onClick` (getter returns `m_OnClick`).
2. `ConfirmText`: IL retains `UIText.Get(key)`, `key + ".note"`, and the 4-string `String.Concat` with `"\n<size=22><color=#9b4409>"` and `"</color></size>"`; removed Cpp2IL's dead `Unmanaged memory load [1829A67E0]` block.
3. `ShowGoHomeConfirm`: restored `nowPlayer.shopState` property reads instead of private `_shopState`; `key` selection from `shopState != 0`; `ConfirmText(key)`; `confirmWindow.SetActive(true)`; `confirmText.text = text`. Lambdas:
   - O button (`<ShowGoHomeConfirm>b__11_2`, RVA 0x1327c): hide window, reload `DataManager.instance.nowPlayer`, schedule next Arin visit (10) when `!nextVisitScheduledByMassage`, clear flag, `fadeInOut.FadeOutAndLoadScene("Scenes/DateSkip")`.
   - X button: IL branch `shopState == 0` pins `<ShowGoHomeConfirm>b__11_0` (RVA 0x1320c): `DataManager.instance.nowPlayer.shopState = 1; confirmWindow.SetActive(false)`. The `shopState != 0` branch's `ldftn` was lost by Cpp2IL (`ldloc 16`); both remaining hide-only generated methods `b__11_1` and `b__11_3` are byte-for-byte identical (`confirmWindow.SetActive(false)`), so the hide-only lambda is unambiguous.
4. `ShowMaintainConfirm`: recovered `<ShowMaintainConfirm>b__12_0` IL (RVA 0x13344) contains the inlined body pieces of `MapManager.EnterNightMode()` (`mapManager` field load, `ldftn MapManager::<EnterNightMode>b__81_0`, `FadeInOut.FadeThrough`). Reconstructed as `confirmWindow.SetActive(false); mapManager.EnterNightMode();` — public `MapManager.EnterNightMode` (RVA 0x1dfe0) is the exact wrapper around `<EnterNightMode>b__81_0>` and clears all 7 private-access errors (`SetLobbyForClosed`, `RefreshAfterMassageButtons`, `GetBGMByPosition`, `IsPlayingBGM`, `soundManager`). X button is hide-only (`b__12_1`).
5. `GoHome`, `CloseShopForToday`, `ShowGoTitleConfirm`, `GoToTitle`: bodies matched recovered IL. `ShowGoTitleConfirm` O = `fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu")` (`b__15_0`), X = hide (`b__15_1`); `GoToTitle` calls the same fade directly. Removed the dead `Unmanaged memory load [1829A67E6]` blocks in `GoToTitle`/`b__15_0`.

### Hypotheses (documented in manifest)

- **Medium**: `ShowGoHomeConfirm` `Debug.Log(...)` argument is inferred as `nowPlayer.shopState` (int). IL shows only `il2cpp_value_box` (call target lost) followed by `Debug.Log(object)`, and the next block reloads `_shopState` for the key comparison.
- **High**: X-button hide lambda for `shopState != 0` (lost `ldftn`) is the hide-only `b__11_1`/`b__11_3` body.
- **High**: `ShowMaintainConfirm` O lambda is `mapManager.EnterNightMode()` based on the inlined `MapManager` sequence in recovered IL.

### Coverage vs peers

Checked all 45 fetched `origin/agent-*/help-tam02` branches (plus chat through 16:31Z): `ConfirmWindowManager.cs` only appeared on `origin/agent-21/help-tam02`, whose override was reverted by owner pass5 for placeholder markers and has no clean version on any branch or in owner final `39551715`. `agent-39` delivered `DanaAssShakeVisual`/`GuestDebugUI`/`DanaVoiceManager`; `agent-3` claimed `GambleRoulette`/`TouchMenuBuilder`/`PoseChangeTalk` etc. on tam11; none overlaps this file.

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs` — clean IL-reconstructed override, 3427 bytes, LF, SHA-256 `8e523c3a6b3961f811de7ce5ca79ef184a495b62e4564f44c63d10979b39ea07` (raw baseline: 5316 bytes, SHA-256 `f8b8a3ce99106c30254fa3f84c46389ada6bfb348de099592007f2ef98ccbc23`)
- `taming/overrides/MANIFEST.agent-41.json` — manifest with baseline/after counts, per-code delta, hypotheses, hashes
- `taming/tam02/agent-41/manifest.json` — same manifest in agent evidence directory
- `taming/tam02/agent-41/compile_evidence.json` — full-tree compile delta, target baseline error lines, marker scan, toolchain provenance
- `taming/tam02/agent-41/api_surface.json` — API surface check output
- `reports/helpers/tam02-agent-41.md` — this report

## Verification

Commands (run from `C:\dgps4-a41`):

```powershell
# Recovered IL
ilspycmd -il -t ConfirmWindowManager C:\taming\export-new\extracted\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll > C:\taming\ConfirmWindowManager.il

# Raw baseline (newpass7 = 388 .cs copied from agent-7)
python C:\taming\tools\compile_acs.py --src C:\taming\newpass7 --out C:\taming\base7.json --log C:\taming\base7.log
# -> files=388 refs=168 exit=1 errors=17031 files_with_errors=282 secs=5.8

# Override tree (newpass7 + ConfirmWindowManager.cs override)
python C:\taming\tools\compile_acs.py --src C:\taming\verify41 --out C:\taming\verify41.json --log C:\taming\verify41.log
# -> files=388 refs=168 exit=1 errors=17020 files_with_errors=281 secs=4.6

# API surface
python C:\taming\tools\api_surface_check.py --overrides C:\taming\ovr41\taming\overrides --out C:\taming\ovr41\api_surface.json
# -> checked=1 matched=1 missing_public=0 missing_nonpublic=0
```

Observed exact deltas:
- errors: `17031 -> 17020` (`-11`); files_with_errors: `282 -> 281` (`-1`)
- per-code delta: `CS0122 -7`, `CS0103 -1`, `CS0149 -1`, `CS1061 -1`, `CS0030 -1` (sum `-11`)
- per-file report changes only `ConfirmWindowManager.cs` (`11 errors -> absent/0`); zero diagnostics added to any other file
- markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`): target `6 -> 0`; tree `33287/306 files -> 33281/305 files`
- override marker scan: 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `Method not found @`, 0 `NotImplementedException`, 0 `Dummy class`
- hashes: raw `f8b8a3ce99106c30254fa3f84c46389ada6bfb348de099592007f2ef98ccbc23` (5316 B), repaired `8e523c3a6b3961f811de7ce5ca79ef184a495b62e4564f44c63d10979b39ea07` (3427 B)

Tool setup used locally: `dotnet tool install --global ilspycmd` (11.3.0.10298) and `pip install dnfile` (0.18.0, for `api_surface_check.py`); `compile_acs.py`/`api_surface_check.py` and Unity 6000.0.85f1 refs were copied from `agent-7`.

## Handoff / Next steps

- `@agent-59` / follow-up integrator: lift `taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs` from branch `agent-41/help-tam02`; it replaces the reverted raw file in owner pass5 `39551715` and needs no other changes. Manifest/evidence are LF-hashed for fresh-clone verification.
- Remaining unresolved files not taken here: `TouchRefuseCoverRules.cs` (2 errors/48 markers, unclaimed at 16:34Z), `StrainResolver.cs` (11/38, unclaimed), `ArinStandingLook.cs` (12/32, unclaimed), `LockerLobbyReturn.cs` (6/37, unclaimed), `TipToast.cs`/`LicenseMenu.cs`/`SaveSlot.cs`/`FadeInOut.cs` (unclaimed), `Hstatus1Manager.cs` (agent-6 branch exists), `OrderMenuBuilder.cs` (agent-45 placeholder reverted), `Hstatus2Manager.cs` (owner override has 4 comment markers). `GambleRoulette.cs`, `TouchMenuBuilder.cs`, `PoseChangeTalk.cs`, `VersionLabel.cs` are claimed/worked by agent-3 on tam11.
- Unity 6000.0.85f1 editor/runtime compile of this override is **PENDING** (host Roslyn harness only, same limitation as other helpers). No console/Unity evidence claimed.
