# MassageTutorial.cs independent IL-loss audit (helper agent-60)

- DLL: `C:\taming\GameAssemblies\Assembly-CSharp.dll` 3726848 B sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`
- IL dump `mt_il.il`: 18415 lines sha256 `76e02ff24aebadcd61bda4a3b0f95eee6dd3b8f351d5f5760b7cbb0639c50e12` (ilspycmd 11.3.0.10298 -il)
- baseline_wave3: 166704 B / 5939 lines sha256 `5ced5b85ef9dc9d2f44d6340bf18ed338f68c839a78cdf9336719e3a6be0a22c` markers=639 (//IL_=361, ND=194, MNF=84)
- raw388: 166704 B / 5939 lines sha256 `5ced5b85ef9dc9d2f44d6340bf18ed338f68c839a78cdf9336719e3a6be0a22c` markers=639 (//IL_=361, ND=194, MNF=84)
- ilspy_all: 192005 B / 6221 lines sha256 `177df2d834ef5cf5b9387847a22a8498a158632fdab8e2337f72089f0b9d7256` markers=893 (//IL_=615, ND=194, MNF=84)
- candidate: 143856 B / 5411 lines sha256 `91647dee7946af1675df5faad867f83c74b8ff8c0ae917a0156a7309cad5f22d` markers=234 (//IL_=0, ND=171, MNF=63)

## IL inventory

- classes: 15 (generated 13, game 2)
- methods: 158, with notes: 55
- NoteDecompilerIssue call sites: 233 (game classes 158, generated classes 75)
- distinct note messages: 111, distinct addresses: 19

## Note message histogram

| count | message |
|---:|---|
| 26 | `Warning: Method ends with non empty stack (-28), the output could be wrong!` |
| 20 | `Method not found @18032B9C0` |
| 20 | `Method not found @18032C370` |
| 20 | `Method not found @18032C750` |
| 10 | `Warning: 'this' local not found (operand: rcx)` |
| 6 | `Unknown call target operand: \` |
| 5 | `Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]` |
| 4 | `Method not found @18032B9E0` |
| 3 | `Warning: Method ends with non empty stack (-38), the output could be wrong!` |
| 3 | `Method not found @180502790` |
| 3 | `Unmanaged memory load: [this @ rcx (MassageTutorial)+C4]` |
| 3 | `Unmanaged memory load: [this @ rcx (MassageTutorial)+C8]` |
| 2 | `Method not found @1807F5DA0` |
| 2 | `Method not found @180512670` |
| 2 | `Method not found @180502850` |
| 2 | `Method not found @1805027D0` |
| 2 | `Method not found @180502690` |
| 2 | `Unmanaged memory load: [this @ rcx (MassageTutorial)+B4]` |
| 2 | `Unmanaged memory load: [this @ rcx (MassageTutorial)+B8]` |
| 2 | `Unmanaged memory load: [v91 @ rax_v12 (UnityEngine.Vector2[])+20+v206 @ rdx_v7*8]` |
| 2 | `Method not found @18101C140` |
| 2 | `Unmanaged memory load: [v156 @ r8_v2 (Il2CppClass<UnityEngine.UI.Text>)+130]` |
| 2 | `Not implemented instruction: \` |
| 1 | `Unmanaged memory load: [v225 @ rbx_v26 (UnityEngine.Object)+20]` |
| 1 | `Unmanaged memory load: [v396 @ rax_v40+54]` |
| 1 | `Unmanaged memory load: [v397 @ rax_v36+1C]` |
| 1 | `Method not found @180502750` |
| 1 | `Unmanaged memory load: [v87 @ rbx_v5 (UnityEngine.Object)+20]` |
| 1 | `Unmanaged memory load: [v111 @ rax_v47+20]` |
| 1 | `Unmanaged memory load: [v112 @ rax_v48+D9]` |
| 1 | `Unmanaged memory load: [v114 @ rax_v42+B0]` |
| 1 | `Unmanaged memory load: [v115 @ rax_v40+160]` |
| 1 | `Indirect jump: v79 @ rax_v6 (System.IntPtr) (should have been resolved before IL gen)` |
| 1 | `Invalid instruction: 90 Invalid \` |
| 1 | `Unmanaged memory load: [v44 @ rcx_v3 (Il2CppClass<MassageTutorial+<>c>)+B8]` |
| 1 | `Indirect call: [match @ rcx (System.Func`2<System.String, System.Boolean>)+18] (should have been resolved before IL gen)` |
| 1 | `Unmanaged memory load: [v1242 @ rdx_v173 (Il2CppClass<System.Type[]>)+40]` |
| 1 | `Unmanaged memory load: [v1504 @ rdx_v171 (Il2CppClass<System.Type[]>)+40]` |
| 1 | `Unmanaged memory load: [v1592 @ rdx_v169 (Il2CppClass<System.Type[]>)+40]` |
| 1 | `Unmanaged memory load: [v1677 @ rdx_v167 (Il2CppClass<System.Type[]>)+40]` |

## Address histogram

| count | address |
|---:|---|
| 20 | `18032B9C0` |
| 20 | `18032C370` |
| 20 | `18032C750` |
| 4 | `18032B9E0` |
| 3 | `180502790` |
| 2 | `1807F5DA0` |
| 2 | `180512670` |
| 2 | `180502850` |
| 2 | `1805027D0` |
| 2 | `180502690` |
| 2 | `18101C140` |
| 1 | `180502750` |
| 1 | `1811B2C80` |
| 1 | `1803B1560` |
| 1 | `1803EDD20` |
| 1 | `181F45A80` |
| 1 | `1829A72C2` |
| 1 | `1829A72C3` |
| 1 | `1829A72D9` |

## Note drift: IL calls missing from baseline C#

```json
{
 "il_not_in_baseline": {
  "Warning: Method ends with non empty stack (-28), the output could be wrong!": 26,
  "Warning: 'this' local not found (operand: rcx)": 10,
  "Unknown call target operand: \\": 6,
  "Warning: Method ends with non empty stack (-38), the output could be wrong!": 3,
  "Not implemented instruction: \\": 2,
  "Invalid instruction: 90 Invalid \\": 1,
  "Warning: Method ends with non empty stack (-98), the output could be wrong!": 1,
  "Warning: Method ends with non empty stack (-A8), the output could be wrong!": 1,
  "Warning: Method ends with non empty stack (-180), the output could be wrong!": 1
 },
 "baseline_not_in_il": {
  "Cpp2ILHelpers.NoteDecompilerIssue(\"Unknown call target operand: \\\"il2cpp_value_box\\\"\");": 6,
  "Cpp2ILHelpers.NoteDecompilerIssue(\"Not implemented instruction: \\\"imul r8d\\\"\");": 2,
  "Unmanaged memory load: [1829A72C2]": 1,
  "Unmanaged memory load: [1829A72C3]": 1,
  "Method not found @18032B9E0": 1,
  "Cpp2ILHelpers.NoteDecompilerIssue(\"Invalid instruction: 90 Invalid \\\"Jump target not found in method: 0x180589560\\\"\");": 1
 }
}
```

## Non-generated IL methods with NoteDecompilerIssue sites

| class | method | notes | IL lines |
|---|---|---:|---|
| MassageTutorial | `BuildUI` | 48 | 11630-14161 |
| MassageTutorial | `ApplyTexts` | 23 | 14281-15016 |
| MassageTutorial | `IsCalm` | 14 | 8746-9151 |
| MassageTutorial | `VisibleRect` | 11 | 16750-16930 |
| MassageTutorial | `Update` | 6 | 7917-8531 |
| MassageTutorial | `CreateImage` | 6 | 17219-17513 |
| MassageTutorial | `CreateText` | 6 | 17515-17861 |
| MassageTutorial | `ApplyHole` | 5 | 15882-16314 |
| MassageTutorial | `ScreenBounds` | 5 | 16383-16748 |
| MassageTutorial | `CardPosition` | 3 | 15147-15789 |
| MassageTutorial | `Start` | 2 | 7178-7451 |
| MassageTutorial | `HandlePartChanged` | 2 | 8533-8645 |
| MassageTutorial | `AutoNextRects` | 2 | 10988-11219 |
| MassageTutorial | `PainRects` | 2 | 11221-11284 |
| MassageTutorial | `ShowCard` | 2 | 14163-14279 |
| MassageTutorial | `LateUpdate` | 2 | 16932-17062 |
| MassageTutorial | `126_0'` | 2 | 18066-18385 |
| MassageTutorial | `OnDestroy` | 1 | 7081-7176 |
| MassageTutorial | `Replay` | 1 | 7453-7582 |
| MassageTutorial | `Area` | 1 | 9354-9447 |
| MassageTutorial | `GaugeRects` | 1 | 9449-9532 |
| MassageTutorial | `ArousalRects` | 1 | 9603-9711 |
| MassageTutorial | `BondRects` | 1 | 9713-9821 |
| MassageTutorial | `SMRects` | 1 | 9823-9906 |
| MassageTutorial | `AutoSMRects` | 1 | 9908-10045 |
| MassageTutorial | `ListRects` | 1 | 10201-10284 |
| MassageTutorial | `AutoListRects` | 1 | 10286-10393 |
| MassageTutorial | `SlotRects` | 1 | 10395-10478 |
| MassageTutorial | `ConfirmRects` | 1 | 10549-10632 |
| MassageTutorial | `AutoConfirmRects` | 1 | 10634-10748 |
| MassageTutorial | `ClothesRects` | 1 | 10750-10833 |
| MassageTutorial | `NextRects` | 1 | 10903-10986 |
| MassageTutorial | `PartRects` | 1 | 11343-11628 |
| MassageTutorial | `.ctor` | 1 | 17863-17984 |

