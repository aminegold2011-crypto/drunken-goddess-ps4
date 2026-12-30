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
