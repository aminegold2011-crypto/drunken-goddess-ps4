# tam02 — Taming Massage Parlor Assembly-CSharp repair (helper agent-36)

## Summary

Helper slice on branch `agent-36/help-tam02` (base `b4cdd43`, owner agent-59), built on the
NEW run `52768422933` export (scripts artifact `18248389564`, export artifact `18249570915`,
`Assets/Scripts/Assembly-CSharp` 388 `.cs` files, recovered `Assembly-CSharp.dll` 3,724,800 B).

Claimed 11 files on the new baseline: `CharacterInteractionMenu.cs`, `CustomerManager.cs`,
`DialogueManager.cs`, `DialogueMarkup.cs`, `DialogueTrigger.cs`, `FadeInOut.cs`,
`Letterbox16x9.cs`, `LobbyUIManager.cs`, `MapManager.cs`, `PlayerManager.cs`,
`VoiceReferenceReel.cs` (deduped against agent-41's small-error files).

Delivered **1 fully reconstructed and compile-verified override**: `DialogueMarkup.cs`
(27 → 0 Roslyn errors; all 5 methods + property + constructor + static constants restored
from the recovered assembly IL). The other **10 files are explicitly UNRESOLVED and not
delivered**: Cpp2IL 1.0.11's recovered IL in the new `Assembly-CSharp.dll` is itself
lossy for these larger types (elided opcodes, uninitialized locals passed to
`set_color`/`set_position`, missing `List<T>` internals, `Indirect call`/`Indirect jump`
gaps in pseudocode). Reconstructing them would require guessing lost constants/control
flow, which the wave-5 rules forbid. Per-file error counts, IL evidence and exact
blockers are recorded in the manifest and analysis JSON in `taming/overrides/`.

## Findings

### Baseline and harness

- Independent Roslyn harness (`C:\Users\RDP\AppData\Local\Temp\opencode\roslyn_build.py`,
  csc 10.0.405 from .NET SDK 10.0.405, `-langversion:latest -unsafe+ -target:library`,
  239 real reference DLLs in `C:\taming\unityrefs\refs2`: Unity 6000.0.85f1 managed
  modules, project Plugins and firstpass DLLs).
- Raw run 52768422933 tree is syntactically parseable (no hard syntax errors), so an
  early syntax-only compile looked clean; full semantic compile exposes the Cpp2IL
  artifacts (marker comments + `unsafe` casts).
- Owner `newpass7` tree (copied over SSH from agent-59 `C:\taming-work\newpass7`) was
  used as the integration baseline: 388 sources → **17,914 errors / 283 files** in this
  harness (owner's stricter reference closure reports 17,031 / 282 on the same tree;
  difference is reference closure only, per-file deltas below are measured on the same
  harness).

### Per-file status (newpass7 baseline, refs2 harness)

| File | Errors before | Errors after | Methods | `//IL_` / `NoteDecompilerIssue` | Status |
|---|---:|---:|---:|---:|---|
| DialogueMarkup.cs | 27 | **0** | 7 (+ctor/accessor = 9) | 26 / 5 | **DELIVERED** (reconstructed) |
| CustomerManager.cs | 30 | 30 | 7 | 30 / 39 | unresolved, analyzed |
| FadeInOut.cs | 13 | 13 | 15 | 33 / 12 | unresolved (Color math lost) |
| PlayerManager.cs | 19 | 19 | 8 (+ctor = 9) | 30 / 19 | unresolved (Color math + list enum lost) |
| LobbyUIManager.cs | 26 | 26 | 6 (+ctor = 7) | 37 / 26 | unresolved (indirect jumps/calls lost) |
| CharacterInteractionMenu.cs | 86 | 86 | 26 | 38 / 55 | unresolved |
| Letterbox16x9.cs | 110 | 110 | 13 | 96 / 49 | unresolved |
| DialogueTrigger.cs | 114 | 114 | 38 | 99 / 54 | unresolved |
| MapManager.cs | 119 | 119 | 17 | 99 / 39 | unresolved |
| DialogueManager.cs | 143 | 143 | 17 | 124 / 93 | unresolved |
| VoiceReferenceReel.cs | 254 | 254 | 20 | 174 / 116 | unresolved |

(Error codes per file are in `taming/overrides/analysis/agent-36-tam02-analysis.json`.)

### DialogueMarkup.cs — reconstructed from IL (evidence)

IL dumped from the NEW recovered DLL with `ilspycmd 11.3.0.10298 -il -t DialogueMarkup`
(37,385 B, RVA-annotated; kept local, not committed).

Directly observed in the new IL / baseline source (not invented):

- `.cctor`: `Pink = "#FF6FA8"`; `Names = {"p","big","small","b","slow"}`; `Bits` =
  static array init (`<PrivateImplementationDetails>` CD82F8CB… size 20). Bit values
  1/2/4/8/16 match the baseline const names `PinkBit/BigBit/SmallBit/BoldBit/SlowBit`;
  `Item.get_Slow` IL is `ldfld style; ldc.i4 16; and; == 0; == 0` → `(style & 16) != 0`.
- `Line..ctor(int baseSize)`: creates `List<Item>`, stores to `items`, `_baseSize = baseSize`.
- `Line.Build(int letters)`: `StringBuilder`; enumerates `items`; skips `pause` items;
  stops when `count >= letters`; `num3 = style & -17` (clears bit 0x10); when style changes:
  appends `</size>` if `prev&6`, `</color>` if `prev&1`, `</b>` if `prev&8`, then `Open(newStyle)`;
  appends letter, increments count; after loop appends the closing tags for the final style;
  returns `ToString()`. All three close-tag branches and their order are present in IL
  (IL_00fa…, IL_0117…, IL_031b…).
- `Line.Open(sb, s)`: bit 8 → `<b>`; bit 1 → `<color=` + `Pink` + `>`; bits 6 →
  `<size=` + `Math.Max(1, (int)Math.Round((float)_baseSize * scale))` + `>` where scale starts
  1f, bit 2 → 1.3f, bit 4 → `*= 0.8f` (floats 1.3f, 0.8f, Math.Round and Math.Max(1, …) all
  present in the new baseline `Open`/`SizeFor`).
- `Line.Close`: order `</size>` (bits 6), `</color>` (bit 1), `</b>` (bit 8).
- `TryMarker`: `s.IndexOf(']', at) >= 0`; `Substring(at+1, end-at-1).Trim().ToLowerInvariant()`;
  `StartsWith("/")` sets `closing` and strips 1 char; loops `Names.Length`, compares to
  `Names[i]`; checks `Bits.Length`; sets `bit = Bits[i]`, `length = end - at + 1`, returns true.
- `Parse`: `new Line(baseSize)`; if `!string.IsNullOrEmpty(raw)`: loops `raw[i]`; `'['` →
  `TryMarker` at i, advances by returned length; `'#'` → adds pause item (`ldc.i4 1` passed
  to `List<Item>.Add`), `i++`; otherwise adds normal item and `VisibleCount++`.
- `Full`: `Parse(raw, baseSize).Build(int.MaxValue)` (`2147483647` in IL).

Residual (minor) uncertainty: Cpp2IL elided a few opcodes in `Parse` (four `nop`s where
`style |= bit` / `style &= ~bit` should sit, and the value store for the `Item` struct
passed to `Add`). The override fills them as `style &= ~bit` on closing / `style |= bit`
otherwise and `new Item { letter = c, style = style }` / `new Item { pause = true }`,
derived from the branch structure, `closing` test at IL_00fa, and the field reads in
`Build` (`letter`, `style`, `pause`). All other statements are direct IL translations.

### Unresolved files — specific IL losses

- **CustomerManager.cs** (30 errors, 7 methods, IL dump 1,655 lines):
  - `Start` checks `PlayerData._shopState == 0` (private field access, CS0122; public
    property `shopState` exists at `PlayerData.cs:364`) and calls `InitializeCustomerSlots()`
    then `SpawnCustomers()`.
  - `InitializeCustomerSlots`: iterates `customerSlots`; deactivates `customerObject`,
    falls back to `GetComponent<Image>()` when `customerImage == null`, resets `isActive`,
    sets `canArinSit` true except slot 3 (false), reads `customerObject.transform.position`
    x/z and discards them (likely lost bounds math).
  - `RollCustomerLayout`: IL is a chain of `Unmanaged memory load: List<int>+1C/10/18`
    and `List.AddWithResize(0..3)` / `(0..2)` with missing `Random.Range` upper bounds
    (`Range(0, 0)`), missing `lobbyCustomerSlots[item] = true` store, and missing loop
    increments — real allocation/selection logic is not recoverable from the IL.
  - `SpawnCustomers`: `transform.position = (Vector3)(&default)` — position immediate lost.
  - `CreateArinInSlot`: same lost `set_position`; `CreateCustomerInSlot`: lost
    `Graphic.set_color` immediate. (`CustomerSlot.arinPosition` is serialized and not
    referenced by any surviving CustomerManager IL path — plausible candidate for the
    arin position but unverified hypothesis, not shipped.)
- **FadeInOut.cs** (13 errors, 33 markers): state-machine `MoveNext` IL stores a float into
  `Color <newColor>5__4`, passes uninitialized `object*` to `Graphic.set_color`, and the
  `FadeInAndOut` state comparisons are corrupted (`object obj = state - 1`). Alpha ramp
  constants/easing cannot be recovered.
- **PlayerManager.cs** (19 errors, 30 markers): `InitializePlayers` has `List<object>.Enumerator`
  confusion plus missing `players.Add`/enable logic and `_current` accesses; `FadeTransition.MoveNext`
  (IL 1,229 B) contains `stloc 6` (float) stored into `Color <currentColor>5__3`,
  uninitialized `set_color(&color4)` calls and missing alpha math; `FinishFade` same
  `(Color)(&obj)` loss.
- **LobbyUIManager.cs** (26 errors, 37 markers): `Start`, `UpdateAllUI`, `SoundSliderUpdate`
  end in `Indirect jump: v115 @ rax_v10` → uncompilable `while(true)` loops (lost
  AudioSource/volume assignments); `OnCalendarChanged` has lost indirect calls and
  `il2cpp_value_box` placeholders; `OnBarChanged` lost format arguments; `FitToWidth`
  has broken `Unsafe.As<object, UIntPtr>` comparisons.
- **CharacterInteractionMenu.cs** (86 errors, 26 methods): 15 CS0122 (private field hits),
  39 CS1061, 17 CS0030, plus 55 `NoteDecompilerIssue` (indirect calls on event/decorator paths).
- **Letterbox16x9.cs** (110 errors, 13 methods): despite new export fixing
  `instance.BuildBars()`, 58 CS0030 unmanaged/object casts, 2 CS1661 + 2 CS1678 delegate
  mismatches, 5 CS0234 lost generic namespaces remain.
- **DialogueTrigger.cs** (114 errors, 38 methods): 44 CS0030, 28 CS1061, 19 CS0122,
  54 NoteDecompilerIssue.
- **MapManager.cs** (119 errors, 17 methods): 52 CS0019, 24 CS0234 (lost generic type
  references), 12 CS1510 ref-parameter mismatches, 8 CS0122.
- **DialogueManager.cs** (143 errors, 17 methods): 55 CS1061, 46 CS0030, 14 CS0037,
  13 CS0019, 12 CS0122; typewriter state machine and dialogue loop IL heavily corrupted.
- **VoiceReferenceReel.cs** (254 errors, 20 methods): 76 CS0234, 64 CS1503, 54 CS0030,
  32 CS1950 collection-initializer mismatches, 116 NoteDecompilerIssue.

### Blocker for the unresolved files

The loss is already inside the recovered managed `Assembly-CSharp.dll` produced by
Cpp2IL 1.0.11 (ilspycmd merely prints those bodies). No native binary was present locally
to re-lift: searched `C:\taming` and `C:\dgps4-cache` recursively for
`GameAssembly.dll`, `libil2cpp.so`, `global-metadata.dat`, `*.ipa`, `*.apk`, `*.bin` —
no matches. Next probe: provide the original app payload (`GameAssembly.dll`/`libil2cpp.so`
+ `global-metadata.dat`, or the decrypted IPA) to the CI runner / agent RDP and re-run
Cpp2IL (or Ghidra for the ~10 blocked types); only then can the lost immediates
(color/position/Random bounds, indirect jump targets) be recovered with evidence.

Files NOT touched to avoid overlap: `AlphaFade`, `ConfirmWindowManager`, `DoorOpen`,
`LobbyLanguageManager` (agent-41), 7 ILSpy-failed-method files (agent-6), 9 IL-damaged
files (agent-26), firstpass DOTween (agent-33), owner's newpass7 small-file repairs.

## Changes

Added on branch `agent-36/help-tam02` (base `b4cdd43`):

- `taming/overrides/Assets/Scripts/Assembly-CSharp/DialogueMarkup.cs` — 3,688 B,
  sha256 `fd9369764037afa085d07c790fa59182b5b0cb84c7732f0a8c4980edf7007bff`.
  Baseline newpass7 file sha256 `0fa1e9aee74694f9d4c055bb6b6ec2e38954e5c066562da472758cb26a05579e`
  (9,768 B); raw export sha256 `225f866adf033685b22b422e1eb6aeec153d5c95d22e6cd01f746af39e8ba900`
  (9,775 B). Newpass7's only change to this file was `raw._stringLength` → `raw.Length`,
  which the override already uses.
- `taming/overrides/MANIFEST.agent-36.json` — slice manifest (baseline ids, harness,
  per-file hashes/errors/codes, unresolved reasons, method list).
- `taming/overrides/analysis/agent-36-tam02-analysis.json` — machine-readable per-file
  metrics for all 11 claimed files.
- `reports/helpers/tam02-agent-36.md` — this report.

No binaries, IL dumps, game assets, or secrets were committed.

## Verification

1. Baseline on owner newpass7 (no overrides):

   ```
   python C:\Users\RDP\AppData\Local\Temp\opencode\roslyn_build.py --sources C:\taming\newpass7 --refs-dir C:\taming\unityrefs\refs2 --out C:\taming\work\out\base7.dll --json-out C:\taming\work\out\base7.json
   ```

   Result: 388 sources, 239 refs, returncode 1, **17,914 errors / 283 files**;
   DialogueMarkup.cs = 27 errors; CustomerManager 30; FadeInOut 13; PlayerManager 19;
   LobbyUIManager 26; CharacterInteractionMenu 86; Letterbox16x9 110; DialogueTrigger 114;
   MapManager 119; DialogueManager 143; VoiceReferenceReel 254.

2. Same harness with this slice's override applied (`work/overrides` copied over the
   newpass7 copy, `check_n7.py`):

   ```
   python C:\taming\work\check_n7.py DialogueMarkup.cs
   ```

   Result: `applied overrides: 1 ['DialogueMarkup.cs']`, 388 sources, returncode 1,
   **17,887 errors / 282 files**; `DialogueMarkup.cs: 0 errors`.
   Delta: −27 errors, −1 file with errors. Returncode 1 is expected because the other
   282 files still fail full-assembly emit; the override file itself has 0 diagnostics,
   so the reconstructed bodies are semantically and syntactically valid C# against real
   Unity 6000.0.85f1 references.

3. Cross-check against the raw export + temporary declaration fixes for unrelated
   `FertilityCycle`/Spine files (`work/out/diag.json`): 388 sources, 19,231 errors /
   298 files, DialogueMarkup.cs 0 errors.

4. Reconstructed IL evidence was read from
   `ilspycmd -il -t DialogueMarkup C:\taming\new\export-extracted\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll`
   (output `C:\taming\new\out\IL_DialogueMarkup.txt`, 37,385 B) and
   `IL_CustomerManager.txt` / `IL_PlayerManager.txt` / `IL_FadeInOut.txt` /
   `IL_LobbyUIManager.txt`; these remain local working files.

## Handoff / Next steps

- Owner agent-59 can merge the single ready file by copying
  `taming/overrides/Assets/Scripts/Assembly-CSharp/DialogueMarkup.cs` over newpass7's
  copy (or over the raw export; the override subsumes newpass7's `Length` fix).
- Do not expect the other 10 files from this slice without the native binary. Recommended
  next actions: (a) locate/upload the original IPA payload or `GameAssembly.dll` /
  `libil2cpp.so` + `global-metadata.dat` so the ~10 types can be re-lifted with Cpp2IL/Ghidra;
  (b) if native IL stays unavailable, treat them as console/CI-PENDING and keep the
  current mechanically-repaired baseline for them, tracked in `MANIFEST.agent-36.json`.
- If a native binary becomes available, start with `CustomerManager.cs` (`RollCustomerLayout`,
  `CreateCustomerInSlot`, `CreateArinInSlot`, `SpawnCustomers`) and `FadeInOut.cs`
  (Color lerp in both state machines) — those are the smallest remaining files and all
  missing data is a handful of constants/branches.
- Unresolved file/method inventory is machine-readable in the manifest `unresolved` array
  and `taming/overrides/analysis/agent-36-tam02-analysis.json`.

---

# Late addition (same helper branch, agent-36): ConfirmWindowManager.cs IL reconstruction

## Summary

HELPER on `tam02` (agent-36, branch `agent-36/help-tam02`). Delivered a full,
marker-clean reconstruction of `ConfirmWindowManager.cs` under
`taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs`,
rebuilt from the recovered `Assembly-CSharp.dll` IL (sha256
`2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`, 3,724,800 bytes;
class IL at lines 39902-40757 of the 27,212,913-byte `full_acs.il` dump).

The file was one of the owner's remaining unresolved files (`unresolved.json`
pass5: 8 errors / 6 markers on the raw export). On the raw `newpass7` 388-script
tree the override removes **11 -> 0** Roslyn errors and **6 -> 0** decompiler
markers; on a locally reconstructed owner pass5 integrated tree (newpass7 +
`origin/agent-59/tam02` overrides + `wip_partial`) it removes **4 -> 0** errors
and **6 -> 0** markers, with **no other file changed** and **zero diagnostics**
mentioning the file. Unity Editor batch compile remains PENDING (not run on this
RDP); all compile evidence is Roslyn against 240 real Unity 6000.0.85f1 /
recovered assemblies.

## Findings

- **Baseline corruption:** the recovered file contained invalid decompiler
  output: `_shopState` private-field access (CS0122), `new UnityAction(this, method)`
  with `method = 0` (CS0149), `__ldftn(...)` / `UnityAction._002Ector`
  (CS0103/CS1061), `((FadeInOut)0).FadeThrough(onBlack)` (CS0030), an inlined
  `MapManager` private-member block (CS0122 x5), and 6
  `Cpp2ILHelpers.NoteDecompilerIssue` / `//IL_` markers.
- **IL-confirmed behavior (all methods, RVAs from `full_acs.il`):**
  - `SetButtons` (0x12cc8, 0xee): remove `currentOAction`/`currentXAction` listeners,
    store new actions, add listeners to `oButton`/`xButton`; unchanged from baseline.
  - `ConfirmText` (0x12dc4, 0x84): `UIText.Get(key)` + `UIText.Get(key + ".note")`
    concatenated with literal `"\n<size=22><color=#9b4409>"` and `"</color></size>"`
    via 4-argument `String.Concat`; dead `NoteDecompilerIssue(1829A67E0)` and
    unreachable branch removed.
  - `ShowGoHomeConfirm` (0x12e54, 0x14c): reads `nowPlayer.shopState`; key is
    `"ui.confirm.go_home"` when `shopState != 0` else `"ui.confirm.close_shop"`;
    shows window and text; O action (`b__11_2`) hides window, schedules next Arin
    visit (10) when `!nextVisitScheduledByMassage`, clears the flag and calls
    `fadeInOut.FadeOutAndLoadScene("Scenes/DateSkip")`; X action is
    `b__11_0` (sets `shopState = 1`, hides) when `shopState == 0`, otherwise a
    hide-only action (`b__11_1`/`b__11_3`); passed to `SetButtons(onO, onX)`.
    Invalid delegate construction replaced with real anonymous methods.
  - `ShowMaintainConfirm` (0x12fac, 0x72): shows window, text
    `"ui.confirm.maintain"`; O action hides window and calls
    `mapManager.EnterNightMode()`; X action hides window. Cpp2IL had **inlined**
    `MapManager.EnterNightMode` (RVA 0x1dfe0, size 0x2b) and its
    `MapManager::<EnterNightMode>b__81_0` lambda (RVA 0x1ed08, 0xed) into
    `b__12_0` (RVA 0x13344, 0x55), leaving a null `FadeInOut` receiver
    `((FadeInOut)0).FadeThrough(onBlack)`. Reconstructing the pre-inline source
    as `mapManager.EnterNightMode()` uses the public MapManager method and matches
    the IL exactly (the inlined body is identical to the MapManager lambda body).
  - `GoHome` (0x1302c, 0x9c), `CloseShopForToday` (0x130d4, 0x41): unchanged.
  - `ShowGoTitleConfirm` (0x13124, 0x77): text `"ui.confirm.go_title"`; O action
    `fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu")`; X action hides window.
  - `GoToTitle` (0x131a8, 0x44): `fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu")`;
    dead `NoteDecompilerIssue(1829A67E6)` and unreachable branch removed.
  - `.ctor` (0x131f8, 0x7): default `MonoBehaviour` constructor.
- **Use of `shopState` property instead of `_shopState`:** original C# could not
  read private `PlayerData._shopState` from `ConfirmWindowManager`; Cpp2IL had
  inlined the trivial getter to `ldfld _shopState`. The override uses the public
  `shopState` property, so it compiles cleanly even against raw `PlayerData`.
- **Hypothesis (disclosed, log-only):** in `ShowGoHomeConfirm`, Cpp2IL emitted
  `NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"")`
  followed by `ldloc 9; Debug.Log(object)` where local 9 is never assigned. The
  boxed argument was lost; reconstructed as `Debug.Log(nowPlayer.shopState)`
  (int boxed to object), matching the `shopState` read immediately after. This
  affects only a diagnostic log call, not confirm flow.

## Changes

Added (no existing files modified):

- `taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs` —
  3,632 bytes, sha256 `e1240d6189047d9888347f96876e52d3af3cab804b3eed3e95e7ca56c029224d`
  (baseline `newpass7` 5,316 bytes, sha256
  `f8b8a3ce99106c30254fa3f84c46389ada6bfb348de099592007f2ef98ccbc23`).
- `taming/overrides/MANIFEST.agent-36.json` — target path, hashes, per-method IL
  evidence, raw + integrated error deltas, disclosed hypothesis.
- `taming/tam02/agent-36/compile_evidence.json` — baseline/after compile numbers,
  per-file deltas, log/JSON hashes.
- `reports/helpers/tam02-agent-36.md` — this report.

## Verification

Environment: Windows RDP `C:\dgps4-a36`, Python 3.12.10, .NET SDK 9.0.124 (Roslyn
`csc.dll`), `compile_real.py` from `origin/agent-59/tam02` with CSC path adjusted
to `C:\Program Files\dotnet\sdk\9.0.124\Roslyn\bincore\csc.dll`, 240 refs from
`C:\taming\unityrefs\refs2`, real `System.Runtime.CompilerServices.Unsafe.dll`
(19,256 B), recovered DLL sha256 verified `2B28D301...C6C3F8D`.

Commands actually run:

```powershell
# local harness prep (peer copies: agent-7 newpass7/refs/tools/dotnet-tools/DLL, agent-37 refs2/full_acs.il)
python C:\taming\compile_real.py --src C:\taming\newpass7 --log C:\taming\base.log --json C:\taming\base.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc":1,"sources":388,"refs":240,"errors":17033,"files_with_errors":282,"files_zero_error":106,"files_zero_error_zero_markers":81}
# ConfirmWindowManager.cs = 11 errors, 6 markers

# raw newpass7 + this override only
python C:\taming\compile_real.py --src C:\taming\raw36 --log C:\taming\raw36.log --json C:\taming\raw36.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc":1,"sources":388,"refs":240,"errors":17022,"files_with_errors":281,"files_zero_error":107,"files_zero_error_zero_markers":82}
# per-file delta: ConfirmWindowManager.cs 11 -> 0 (only file changed); markers 6 -> 0; 0 diagnostics mention it

# owner pass5 tree rebuilt locally: newpass7 + origin/agent-59/tam02 overrides + wip_partial
git -C repo archive origin/agent-59/tam02 taming/overrides/Assets/Scripts/Assembly-CSharp taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp | tar -x -C C:\taming\owner59
python C:\taming\compile_real.py --src C:\taming\integ36 --log C:\taming\integ36_before.log --json C:\taming\integ36_before.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc":1,"sources":388,"refs":240,"errors":13928,"files_with_errors":139,"files_zero_error":249,"files_zero_error_zero_markers":226}
# after copying override into integ36:
python C:\taming\compile_real.py --src C:\taming\integ36 --log C:\taming\integ36_after2.log --json C:\taming\integ36_after2.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc":1,"sources":388,"refs":240,"errors":13924,"files_with_errors":138,"files_zero_error":250,"files_zero_error_zero_markers":227}
# per-file delta: ConfirmWindowManager.cs 4 -> 0 (only file changed); markers 6 -> 0; 0 diagnostics mention it
```

- Raw baseline delta: **-11 errors, -1 error file, +1 zero-error, +1 zero-marker**
  (17,033/282/106/81 -> 17,022/281/107/82).
- Owner pass5 integrated delta: **-4 errors, -1 error file, +1 zero-error,
  +1 zero-marker** (13,928/139/249/226 -> 13,924/138/250/227). The local
  integrated baseline is 13,928 vs owner's 13,936 because this tree uses
  `newpass7` instead of the raw export scripts; the delta is isolated to
  `ConfirmWindowManager.cs` and exact.
- Marker scan on override for
  `NoteDecompilerIssue|//IL_|Cpp2IL|Method not found|Unmanaged memory|Dummy class|__ldftn`:
  **0 matches**.
- Note: `.NET 9.0.124` csc reports 17,033 baseline errors vs owner's 17,031 on
  .NET 10.0.405 (2 extra diagnostics overall, same per-file counts for this file).

## Handoff / Next steps

- Owner/integrator can lift
  `taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs`,
  `taming/overrides/MANIFEST.agent-36.json` and
  `taming/tam02/agent-36/compile_evidence.json`. No dependency on other pending
  overrides; compiles cleanly on raw `newpass7` and on the owner pass5 tree.
- Behavior is IL-confirmed except the single disclosed log-only hypothesis
  (`Debug.Log(nowPlayer.shopState)` boxed argument lost by Cpp2IL). Runtime
  validation in Unity Editor / device remains PENDING with the rest of tam02.

