# tam02-agent-43 — Taming Assembly-CSharp IL repair (helper slice, final)

## Summary

HELPER on tam02 (agent-43, branch `agent-43/help-tam02`). Rebuilt the new-export baseline locally
(taming-scripts artifact 18248389564 + taming-unity-export artifact 18249570915, CI run 52768422933;
recovered `Assembly-CSharp.dll` sha256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`,
388 raw scripts) and reconstructed owner checkpoint 3 (`origin/agent-59/tam02` @ `720b2fe`: raw 388
scripts + 123 override files + 181 wip_partial files) in a local Roslyn harness (dotnet SDK 10.0.405
`csc.dll`, 168 refs = Unity 6000.0.85f1 `refs2` + real `System.Runtime.CompilerServices.Unsafe.dll`).
Reconstructed tree reproduces 16,412 errors / 265 files / 123 zero-error / 95 zero-error-zero-marker.

Delivered **10 IL-reconstructed overrides**, all 0 Roslyn errors / 0 recovery markers, clearing
39 errors and 10 files with no new diagnostics anywhere else:

| File | Errors before -> after | Markers before -> after | Confidence |
|---|---|---|---|
| `PointerOver3.cs` | 22 -> 0 | 28 -> 0 | 1 hypothesis (inlined Vector3 multiply) |
| `Reception/Utils/BlinkLoop.cs` | 4 -> 0 | 13 -> 0 | IL-pinned (also independently delivered by agent-56) |
| `LockerMiniGame/LockerOutOfOrderSign.cs` | 2 -> 0 | 6 -> 0 | IL-pinned |
| `LogoVoice.cs` | 2 -> 0 | 11 -> 0 | IL-pinned |
| `Reception/Utils/PingPongLoop.cs` | 2 -> 0 | 6 -> 0 | IL-pinned |
| `WRMY/Legal/TitleLanguageSelector.cs` | 3 -> 0 | 18 -> 0 | 2 documented hypotheses (modulo wrap, Toggle pre-reset) |
| `Reception/Data/WeltsCalculator.cs` | 1 -> 0 | 12 -> 0 | IL-pinned |
| `Reception/Utils/LangTester.cs` | 1 -> 0 | 2 -> 0 | HUD `Rect` literal lost (dev tester only) |
| `Reception/Utils/SystemLogTester.cs` | 1 -> 0 | 3 -> 0 | HUD `Rect` literal lost (dev tester only) |
| `WRMY/Lobby/ChoiceRowHover.cs` | 1 -> 0 | 3 -> 0 | 1 documented lossy-IL hypothesis (easing/lerp) |

IL source was dumped from the recovered DLL with `ilspycmd 11.3.0.10298 -il -t <Type>`; every RVA and
hypothesis is recorded per file in `taming/overrides/MANIFEST.agent-43.json`.

## Findings

- `PointerOver3`: Start RVA 0xb6404, Awake 0xb64c8, OnPointerEnter 0xb6724, OnPointerExit 0xb6884,
  OnDisable 0xb697c, .ctor 0xb6a74. Restored `originalScales[i] = targetObjects[i].localScale`
  (Cpp2IL dropped the Vector3 element store) and enter/exit/disable scale lerp; Start keeps
  `sprite != null -> sprite.texture.isReadable -> alphaHitTestMinimumThreshold = 0.01f`.
  Hypothesis: `originalScales[i] * hoverScale` on enter, inferred from IL shape + sibling
  `PointerOver` pattern (inlined Vector3 op lost).
- `Reception/Utils/BlinkLoop`: get_IsRunning 0xc5d70, .ctor 0xc5dc8, Start 0xc5e20, Stop 0xc5f14,
  StopAndRestoreNormal 0xc5f60, Loop 0xc6004, IsSuppressed 0xc608c, nested `<Loop>d__15.MoveNext`
  0x1ee83c. `IsRunning => running != null`; `SuppressOn` is `HashSet<string>`; `IsSuppressed` returns
  true on exact match or `normalName.StartsWith(item)` with next char `'_'` and all following chars
  ASCII digits; iterator state 0 = `slot.Set(NormalName)` + wait `Random.Range(minInterval,
  maxInterval)`, state 1 = if `!IsSuppressed(NormalName) && slot != null` blink/wait `blinkDuration`/
  restore. Removed Cpp2IL HashSet<object> enumerator casts and NullReferenceException-as-int artifacts.
- `LockerOutOfOrderSign`: RVA OnEnable 0x1395a0, LateUpdate 0x1395b4, Refresh 0x1395c8, Set 0x1398e8.
  `isOut = nowPlayer.lockerFoundDay >= 0 && nowPlayer.lockerFoundDay >= nowPlayer.daysSinceArinArrived`
  (IL signed-compare idiom); `open = door != null && doorOpenSprite != null && door.sprite ==
  doorOpenSprite`; `paperClosed = !open && isOut`, `paperOpen = open && isOut`, SetActive only when
  `activeSelf` differs. Removed `object`/`^`/`&` Cpp2IL artifacts.
- `LogoVoice`: Start 0xb544c, .ctor 0xb5490 (delay default 0.3f), `<Start>d__2.MoveNext` 0x1e0b50.
  Restored `yield return new WaitForSeconds(delay)` (Cpp2IL zeroed the field load) and
  `gameObject.AddComponent<AudioSource>().PlayOneShot(clip, PlayerPrefs.GetFloat("Voice", 0.5f))`
  (clip field load lost; only matching field + tooltip text).
- `Reception/Utils/PingPongLoop`: `<Loop>d__7.MoveNext` 0x1eead8, get_IsRunning 0xcad74, Start
  0xcadf0, Stop 0xcaeb0, Loop 0xcaefc. `IsRunning => running != null`; iterator toggles `aOn` between
  steps (initial true, toggled after wait), sets `a` to `aOn` and `b` to `!aOn` when non-null, yields
  `WaitForSeconds(interval)`. Removed NRE-as-bool artifact.
- `TitleLanguageSelector`: RVA get_Language 0x1ac5a0, Awake 0x1ac5f8, Update 0x1ac6e8, Show 0x1ac864,
  Step 0x1ac97c, Select 0x1acba4, .ctor 0x1acd2c. IL-pinned: arrays sized 5, `_shown = -1`, PlayerPrefs
  key `"Language"`, `Step` direction +/-1, `Select(int)` toggles `languageToggles[lang]` with `isOn`
  false-then-true, `SetInt` + `Save` + `DataManager.NotifyLanguageChanged()` only when pref differs,
  `Show`/`Update` set sprite + `SetNativeSize()` with sprite != null guard.
  Hypotheses: (1) wrap expression `((current + direction) % 5 + 5) % 5` — IL lost the idiv/imul
  modulo instructions (`Not implemented instruction: "imul r9d"/"imul edi"`), constants +4,+1 (=+5)
  and Count=5 prove modulo 5; expression shape inferred. (2) `if (toggle.isOn) toggle.isOn = false;
  toggle.isOn = true;` — lost bool load at Object+120 before `ceq; brtrue`, inferred as `isOn`.
- `WeltsCalculator`: OnSpank 0xe24b8, UpdateWelts 0xe2720, `<UpdateWelts>b__0` 0x1f0044. OnSpank adds
  `totalTimeSeconds - timeLeftSeconds` then runs the (compiler-inlined) UpdateWelts logic. UpdateWelts
  removes timestamps where `!((now - t) < 180f) && (now - t) != 180f`, then Count thresholds:
  >=10 -> (true,true), >=7 -> (false,true), >=3 -> (true,false), else (false,false) for
  `weltsLevel1/2`. Removed `List.AddWithResize` and unmanaged-memory markers.
- `LangTester`: RVA OnGUI 0xca060. `LangManager.Instance != null` guard; missing language value in
  `$"Current: ..."` is `LangManager.Instance.CurrentLanguage` (IL boxes a `LangCode` from a lost getter
  call; only matching property). Button strings restored with U+2192 arrow from raw export strings;
  `SystemLog.Log(text)` default priority=2 matches IL. **Hypothesis**: `BeginArea` Rect was entirely
  lost (`(Rect)(&obj)`); reconstructed as `Rect(10, 10, Screen.width - 20, 300)` because IL loads
  `Screen.width` and nothing else. Exact panel rect NOT evidenced (dev-only test HUD).
- `SystemLogTester`: RVA OnGUI 0xd0288. Counter post-increment restored into both log strings
  (`Test log #{num} - blah blah`, `#{num}: Dana looked at ...`, il2cpp_value_box args lost); both
  `SystemLog.Log(text)` use default priority=2 per IL. **Hypothesis**: BeginArea Rect lost;
  reconstructed as `Rect(10, 10, Screen.width - 20, 120)`; exact rect NOT evidenced.
- `ChoiceRowHover`: RVA OnPointerEnter 0x153bdc (`_target = 1.04f`), OnPointerExit 0x153bf4
  (`_target = 1f`), Update 0x153c0c, .ctor 0x153ccc (`_target = 1f`). **Hypothesis (lossy IL)**:
  call `@1803B3430` in Update is unresolvable/lost; reconstructed as `Mathf.Exp(num)` with
  `num = Time.unscaledDeltaTime * -12f`, inlined `Clamp01` as `t = Mathf.Clamp01(1 - Exp(num))`, then
  `transform.localScale = Vector3.Lerp(localScale, new Vector3(_target, _target, _target), t)`.
  Exact easing form and target vector shape are not byte-exact. Constants (HoverScale=1.04,
  Speed=12, fields, `-12f` product) are IL-pinned.

## Changes

- 10 override files under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (listed above; `LogoVoice.cs`
  and `PointerOver3.cs` at the root, `Reception/Utils/BlinkLoop.cs`, `LockerMiniGame/...`,
  `Reception/Utils/PingPongLoop.cs`, `WRMY/Legal/...`, `Reception/Data/...`, `Reception/Utils/LangTester.cs`,
  `Reception/Utils/SystemLogTester.cs`, `WRMY/Lobby/ChoiceRowHover.cs`).
- `taming/overrides/MANIFEST.agent-43.json` — per-file raw/override sha256, before/after errors and
  markers, IL RVAs, hypothesis notes, full-tree before/after summary, and explicit unresolved list.
- `taming/tam02/agent-43/compile_summary_final.json` + `compile_filtered_final.log` — Roslyn
  per-file results and filtered diagnostics for the full 388-file tree with all 10 overrides.
- `reports/helpers/tam02-agent-43.md` (this report).

## Verification

```
python C:\taming\compile_real.py --src C:\taming\work_owner\Assembly-CSharp --log C:\taming\logs\owner.log --json C:\taming\logs\owner.json
=> {"rc": 1, "sources": 388, "refs": 168, "errors": 16412, "files_with_errors": 265, "files_zero_error": 123, "files_zero_error_zero_markers": 95}

# after first batch (PointerOver3 + BlinkLoop):
=> {"rc": 1, "sources": 388, "refs": 168, "errors": 16386, "files_with_errors": 263, "files_zero_error": 125, "files_zero_error_zero_markers": 97}

# intermediate batch (+ LockerOutOfOrderSign, LogoVoice, PingPongLoop, TitleLanguageSelector, WeltsCalculator):
=> {"rc": 1, "sources": 388, "refs": 168, "errors": 16376, "files_with_errors": 258, "files_zero_error": 130, "files_zero_error_zero_markers": 102}

# final (all 10 overrides overlaid on reconstructed owner checkpoint 3 tree):
python C:\taming\compile_real.py --src C:\taming\work_test\Assembly-CSharp --log C:\taming\logs\test5.log --json C:\taming\logs\test5.json
=> {"rc": 1, "sources": 388, "refs": 168, "errors": 16373, "files_with_errors": 255, "files_zero_error": 133, "files_zero_error_zero_markers": 105}
```

- Delta from reconstructed owner integ baseline: **-39 errors, -10 files with errors, +10 zero-error
  files, +10 zero-error-zero-marker files**; error-code deltas show `CS1061 -1` (WeltsCalculator),
  `CS0019 -5`, `CS0030 -7` etc. — all in the 10 target files, no new diagnostics in any other file.
- Override sha256 (first 12): PointerOver3 `edaa65373368`, BlinkLoop `f3bf6995337c`,
  LockerOutOfOrderSign `8e0e6913b0ab`, LogoVoice `9374bae292d1`, PingPongLoop `0a6c45b3bc26`,
  TitleLanguageSelector `ba357a946aef`, WeltsCalculator `7be9cab7b9b2`, LangTester `e39ea1f43544`,
  SystemLogTester `0e2b0b0837d6`, ChoiceRowHover `ff90b1e359f6`.
- `Assembly-CSharp.dll` hash verified locally: `2B28D301...C6C3F8D` (matches new baseline).
- Unity 6000.0.85f1 editor import/compile: **PENDING** (no Unity editor/license on this VM); Roslyn
  semantic compile against real Unity 6000.0.85f1 managed refs is the strongest check run here.

## Handoff / Next steps

- Owner agent-59: lift any subset of the 10 overrides + `MANIFEST.agent-43.json` from
  `agent-43/help-tam02` (first push `c4e599c4` had PointerOver3 + BlinkLoop; second push adds the
  other 8 + final manifest/report/evidence). `BlinkLoop.cs` was also delivered independently by
  agent-56; `PointerOver3.cs` was also claimed later by agent-5/agent-46 — either zero-error version
  is equivalent.
- Prefer the IL-pinned 7 files first; if the owner wants zero-hypothesis only, skip `LangTester.cs`,
  `SystemLogTester.cs`, `WRMY/Lobby/ChoiceRowHover.cs` (lost HUD Rect / easing call) and the
  noted hypotheses in `TitleLanguageSelector.cs` / `PointerOver3.cs` (documented per file in the
  manifest).
- Unresolved / not delivered by me: `PoseChangeTalk.cs` (10 errors — nested `<TowelOffer>d__9.MoveNext`
  IL body missing entirely, RVA 0x1d23a4 code size 101 B unresolved indirect jump table;
  `RageReaction.IsPlaying` private setter inlined/lost; `Pick` value-box loss) and the released large
  files `WRMY/Lobby/LobbyEasterEggs.cs` (52 err) and `WRMY/Lobby/HintTooltip.cs` (75 err).
- Next probe for `PoseChangeTalk`: dump native ARM64/x64 code at the IL2CPP method RVA for
  `<TowelOffer>d__9.MoveNext` from the original binary (not present in exported Unity project) or
  recover the jump-table targets from `dump.cs`/metadata; not available on this VM.
