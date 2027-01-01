# tam16 / MassageTutorial.cs — remaining compile-error clusters in helper agent-60 candidate

- candidate: `MassageTutorial.wip.cs` (4758 lines, 130492 B, sha256 `563d81b4b6ad173348dacb44577b37fe8b830eb2f532a3409ef277ab5fe4002f`)
- compile: full wave-3 tree (388 sources / 271 refs), tree errors 12849 -> 12576, MT errors 420 -> 147, MT markers 639 -> 173, 0 regressions in other 387 files
- all remaining errors are in IL-loss methods (Cpp2IL register-shuffle / unresolved call targets / lost operands); every HYPOTHESIS/NOTE in the candidate is marked inline.

| method | lines | errors | markers | error codes |
|---|---|---:|---:|---|
| `private void BuildUI()` | 2933-3814 | 84 | 63 | CS0030 60, CS0019 13, CS0029 7, CS0266 2, CS0246 1, CS0165 1 |
| `private void ApplyTexts()` | 3840-4087 | 25 | 32 | CS0030 17, CS0029 4, CS0266 3, CS0023 1 |
| `private Vector2 CardPosition(Rect target, Vector2 size)` | 4118-4246 | 13 | 3 | CS0030 9, CS0019 2, CS1510 1, CS0023 1 |
| `private void SetHole(List<RectTransform> targets)` | 4247-4270 | 1 | 0 | CS0030 1 |
| `private void ApplyHole(Rect h)` | 4271-4382 | 8 | 4 | CS0030 4, CS0019 4 |
| `private unsafe Rect ScreenBounds(List<RectTransform> targets)` | 4399-4563 | 9 | 8 | CS0030 3, CS0019 3, CS0246 1, CS1620 1, CS0103 1 |
| `private static Rect VisibleRect(Graphic graphic)` | 4564-4623 | 7 | 12 | CS0030 5, CS1510 2 |

## Error lines by method

### `private void BuildUI()` (starts line 2933; 84 errors, 63 markers)

- L2989:16 **CS0030** Cannot convert type 'System.Type[]' to 'nint' || `nint num = (nint)array2;`
- L3001:12 **CS0029** Cannot implicitly convert type 'System.Type' to 'System.Exception' || `throw type;`
- L3008:17 **CS0030** Cannot convert type 'System.Type[]' to 'nint' || `nint num2 = (nint)array2;`
- L3020:12 **CS0029** Cannot implicitly convert type 'System.Type' to 'System.Exception' || `throw type3;`
- L3027:17 **CS0030** Cannot convert type 'System.Type[]' to 'nint' || `nint num3 = (nint)array2;`
- L3039:12 **CS0029** Cannot implicitly convert type 'System.Type' to 'System.Exception' || `throw type5;`
- L3046:17 **CS0030** Cannot convert type 'System.Type[]' to 'nint' || `nint num4 = (nint)array2;`
- L3058:12 **CS0029** Cannot implicitly convert type 'System.Type' to 'System.Exception' || `throw type7;`
- L3065:17 **CS0030** Cannot convert type 'System.Type[]' to 'nint' || `nint num5 = (nint)array2;`
- L3077:12 **CS0029** Cannot implicitly convert type 'System.Type' to 'System.Exception' || `throw type9;`
- L3137:34 **CS0266** Cannot implicitly convert type 'UnityEngine.ScaleMode' to 'UnityEngine.UI.CanvasScaler.ScaleMode'. An explicit conversion exists ( || `component2.uiScaleMode = (ScaleMode)1;`
- L3184:24 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color val7 = (Color)(obj10 - 80);`
- L3192:11 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val7;`
- L3197:16 **CS0030** Cannot convert type 'System.Type' to 'nint' || `nint num7 = (nint)typeof(Vector2);`
- L3206:12 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val7;`
- L3212:17 **CS0030** Cannot convert type 'System.Type' to 'nint' || `nint num9 = (nint)typeof(Vector2);`
- L3221:26 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `matchWidthOrHeight = (float)val6;`
- L3230:27 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `matchWidthOrHeight = (float)val6;`
- L3242:28 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `matchWidthOrHeight = (float)val6;`
- L3245:15 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])0;`
- L3252:29 **CS0030** Cannot convert type 'UnityEngine.Color' to 'float' || `matchWidthOrHeight = (float)frameColor;`
- L3253:30 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color color = (Color)(obj10 - 80);`
- L3261:16 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])1;`
- L3270:17 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])1;`
- L3277:31 **CS0030** Cannot convert type 'UnityEngine.Color' to 'float' || `matchWidthOrHeight = (float)cardColor;`
- L3278:33 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color color2 = (Color)(obj10 - 80);`
- L3339:23 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])0;`
- L3360:25 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])32;`
- L3388:41 **CS0246** The type or namespace name 'FitMode' could not be found (are you missing a using directive or an assembly reference?) || `val20.verticalFit = (FitMode)2;`
- L3401:42 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `matchWidthOrHeight = (float)val6;`
- L3411:36 **CS0030** Cannot convert type 'System.Type[]' to 'nint' || `nint num12 = (nint)array3;`
- L3417:44 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `matchWidthOrHeight = (float)val6;`
- L3426:30 **CS0029** Cannot implicitly convert type 'System.Type' to 'System.Exception' || `throw type11;`
- L3433:36 **CS0030** Cannot convert type 'System.Type[]' to 'nint' || `nint num13 = (nint)array3;`
- L3439:44 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `matchWidthOrHeight = (float)val6;`
- L3448:30 **CS0029** Cannot implicitly convert type 'UnityEngine.Transform' to 'System.Exception' || `throw val21;`
- L3454:43 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `matchWidthOrHeight = (float)val6;`
- L3464:44 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `matchWidthOrHeight = (float)val6;`
- L3475:45 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `matchWidthOrHeight = (float)val6;`
- L3488:48 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color color3 = (Color)(obj10 - 80);`
- L3493:46 **CS0030** Cannot convert type 'UnityEngine.Color' to 'float' || `matchWidthOrHeight = (float)bodyColor;`
- L3494:47 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color val24 = (Color)(obj10 - 80);`
- L3508:40 **CS0030** Cannot convert type 'UnityEngine.Color' to 'int' || `flag10 = (byte)(int)val24 != 0;`
- L3510:33 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])hintSize;`
- L3513:39 **CS0030** Cannot convert type 'UnityEngine.Object' to 'nint' || `nint num14 = (nint)val2;`
- L3515:34 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])0;`
- L3518:41 **CS0030** Cannot convert type 'UnityEngine.Color' to 'int' || `flag10 = (byte)(int)val24 != 0;`
- L3525:42 **CS0030** Cannot convert type 'UnityEngine.Color' to 'int' || `flag10 = (byte)(int)val24 != 0;`
- L3532:43 **CS0030** Cannot convert type 'UnityEngine.Color' to 'int' || `flag10 = (byte)(int)val24 != 0;`
- L3544:37 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])0;`
- L3558:52 **CS0030** Cannot convert type 'UnityEngine.Color' to 'float' || `matchWidthOrHeight = (float)titleColor;`
- L3559:53 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color val28 = (Color)(obj10 - 80);`
- L3563:46 **CS0030** Cannot convert type 'UnityEngine.Color' to 'int' || `flag10 = (byte)(int)val28 != 0;`
- L3565:39 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])titleSize;`
- L3570:53 **CS0030** Cannot convert type 'UnityEngine.Color' to 'float' || `matchWidthOrHeight = (float)titleColor;`
- L3571:54 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color val30 = (Color)(obj10 - 80);`
- L3586:40 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val30;`
- L3594:41 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val30;`
- L3602:42 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val30;`
- L3607:56 **CS0030** Cannot convert type 'UnityEngine.Color' to 'float' || `matchWidthOrHeight = (float)bodyColor;`
- L3608:57 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color val33 = (Color)(obj10 - 80);`
- L3613:50 **CS0030** Cannot convert type 'UnityEngine.Color' to 'int' || `flag10 = (byte)(int)val33 != 0;`
- L3615:43 **CS0030** Cannot convert type 'int' to 'System.Type[]' || `array = (Type[])bodySize;`
- L3620:59 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color color4 = (Color)(obj10 - 80);`
- L3629:52 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Rect h = (Rect)(obj10 - 80);`
- L3631:43 **CS0030** Cannot convert type 'int' to 'UnityEngine.Rect' || `hole = (Rect)0;`
- L3725:19 **CS0019** Operator '+' cannot be applied to operands of type 'object' and 'int' || `object obj17 = obj10 + 32;`
- L3728:25 **CS0030** Cannot convert type 'UnityEngine.Color' to 'float' || `matchWidthOrHeight = (float)dimColor;`
- L3729:26 **CS0019** Operator '-' cannot be applied to operands of type 'object' and 'int' || `Color val41 = (Color)(obj10 - 80);`
- L3736:12 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val41;`
- L3746:12 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val41;`
- L3752:18 **CS0030** Cannot convert type 'UnityEngine.UI.CanvasScaler' to 'nint' || `bool flag60 = (nint)val40 >= array4.Length;`
- L3755:12 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val41;`
- L3759:12 **CS0266** Cannot implicitly convert type 'object' to 'int'. An explicit conversion exists (are you missing a cast?) || `array4[(object)val40] = rectTransform2;`
- L3764:13 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val41;`
- L3771:19 **CS0030** Cannot convert type 'UnityEngine.UI.CanvasScaler' to 'nint' || `bool flag62 = (nint)val43 >= 0;`
- L3774:13 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val41;`
- L3781:14 **CS0030** Cannot convert type 'UnityEngine.Color' to 'System.Type[]' || `array = (Type[])val41;`
- L3789:7 **CS0030** Cannot convert type 'int' to 'UnityEngine.RectTransform' || `((RectTransform)0).pivot = val6;`
- L3791:7 **CS0030** Cannot convert type 'int' to 'UnityEngine.RectTransform' || `((RectTransform)0).anchorMax = val6;`
- L3793:7 **CS0030** Cannot convert type 'int' to 'UnityEngine.RectTransform' || `((RectTransform)0).anchorMin = val6;`
- L3794:37 **CS0019** Operator '+' cannot be applied to operands of type 'CanvasScaler' and 'int' || `val40 = (CanvasScaler)(object)(val40 + 1);`
- L3795:20 **CS0030** Cannot convert type 'UnityEngine.UI.CanvasScaler' to 'nint' || `bool flag64 = (nint)val40 < 4;`
- L3725:19 **CS0165** Use of unassigned local variable 'obj10' || `object obj17 = obj10 + 32;`

### `private void ApplyTexts()` (starts line 3840; 25 errors, 32 markers)

- L3851:14 **CS0030** Cannot convert type 'System.Type' to 'nint' || `nint num = (nint)typeof(Text[]);`
- L3863:11 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'nint' || `num = (nint)stepText;`
- L3868:12 **CS0029** Cannot implicitly convert type 'UnityEngine.UI.Text' to 'System.Exception' || `throw val2;`
- L3886:12 **CS0029** Cannot implicitly convert type 'UnityEngine.UI.Text' to 'System.Exception' || `throw val4;`
- L3904:12 **CS0029** Cannot implicitly convert type 'UnityEngine.UI.Text' to 'System.Exception' || `throw val6;`
- L3922:12 **CS0029** Cannot implicitly convert type 'UnityEngine.UI.Text' to 'System.Exception' || `throw val8;`
- L3940:12 **CS0266** Cannot implicitly convert type 'object' to 'System.Exception'. An explicit conversion exists (are you missing a cast?) || `throw obj16;`
- L3958:31 **CS0266** Cannot implicitly convert type 'object' to 'int'. An explicit conversion exists (are you missing a cast?) || `bool flag9 = (int)array[obj17] == 0;`
- L3958:20 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'int' || `bool flag9 = (int)array[obj17] == 0;`
- L3961:13 **CS0030** Cannot convert type 'UnityEngine.Font' to 'nint' || `num = (nint)currentFont;`
- L3966:13 **CS0266** Cannot implicitly convert type 'object' to 'int'. An explicit conversion exists (are you missing a cast?) || `array[obj17].font = currentFont;`
- L3970:6 **CS0023** Operator '++' cannot be applied to operand of type 'object' || `obj17++;`
- L3973:11 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'nint' || `num = (nint)stepText;`
- L3986:21 **CS0030** Cannot convert type 'string' to 'nint' || `num = unchecked((nint)"tutorial_skip");`
- L3991:17 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'nint' || `nint num2 = (nint)val10;`
- L4002:12 **CS0030** Cannot convert type 'MassageTutorial' to 'nint' || `num = (nint)this;`
- L4007:12 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'nint' || `num = (nint)skipText;`
- L4013:17 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'nint' || `nint num3 = (nint)val11;`
- L4024:12 **CS0030** Cannot convert type 'MassageTutorial' to 'nint' || `num = (nint)this;`
- L4029:12 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'nint' || `num = (nint)titleText;`
- L4035:17 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'nint' || `nint num4 = (nint)val12;`
- L4046:22 **CS0030** Cannot convert type 'string' to 'nint' || `num = unchecked((nint)"▶ ");`
- L4051:22 **CS0030** Cannot convert type 'string' to 'nint' || `num = unchecked((nint)"tutorial_hint_click");`
- L4059:17 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'nint' || `nint num5 = (nint)val13;`
- L4064:11 **CS0030** Cannot convert type 'UnityEngine.UI.Text' to 'nint' || `num = (nint)hintText;`

### `private Vector2 CardPosition(Rect target, Vector2 size)` (starts line 4118; 13 errors, 3 markers)

- L4122:15 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `float num = (float)val * 0.5f;`
- L4123:16 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `float num2 = (float)val * 0.5f;`
- L4129:17 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `float num5 = (float)size * 0.5f;`
- L4138:19 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `float num12 = (float)size * 0.5f;`
- L4158:22 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `float num25 = (float)size * 0.5f;`
- L4170:24 **CS0019** Operator '^' cannot be applied to operands of type 'float' and 'float' || `object obj4 = num2 ^ -0f;`
- L4191:24 **CS0019** Operator '^' cannot be applied to operands of type 'float' and 'float' || `object obj5 = num ^ -0f;`
- L4209:38 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `float num39 = target.xMin + (float)val;`
- L4212:33 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `float num40 = num37 + (float)size;`
- L4216:150 **CS1510** A ref or out value must be an assignable variable || `if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (o`
- L4219:33 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `bool flag = num41 < (float)val;`
- L4220:35 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `float num42 = num41 - (float)val;`
- L4227:14 **CS0023** Operator '++' cannot be applied to operand of type 'object' || `obj2++;`

### `private void SetHole(List<RectTransform> targets)` (starts line 4247; 1 errors, 0 markers)

- L4267:10 **CS0030** Cannot convert type 'float' to 'UnityEngine.Rect' || `hole = (Rect)num2;`

### `private void ApplyHole(Rect h)` (starts line 4271; 8 errors, 4 markers)

- L4277:14 **CS0030** Cannot convert type 'System.Type' to 'nint' || `nint num = (nint)typeof(Vector2);`
- L4280:16 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `float num3 = (float)Vector2.one * 5000f;`
- L4299:16 **CS0030** Cannot convert type 'System.Type' to 'nint' || `nint num7 = (nint)typeof(Vector2);`
- L4304:14 **CS0030** Cannot convert type 'UnityEngine.Vector2' to 'float' || `h.width = (float)Vector2.zero;`
- L4318:17 **CS0019** Operator '^' cannot be applied to operands of type 'float' and 'float' || `object obj = num3 ^ -0f;`
- L4332:18 **CS0019** Operator '^' cannot be applied to operands of type 'float' and 'float' || `float yMin2 = num4 ^ -0f;`
- L4333:18 **CS0019** Operator '^' cannot be applied to operands of type 'float' and 'float' || `float xMin2 = num3 ^ -0f;`
- L4336:18 **CS0019** Operator '^' cannot be applied to operands of type 'float' and 'float' || `object obj2 = num3 ^ -0f;`

### `private unsafe Rect ScreenBounds(List<RectTransform> targets)` (starts line 4399; 9 errors, 8 markers)

- L4408:3 **CS0246** The type or namespace name '_003C_003Ec__DisplayClass126_0' could not be found (are you missing a using directive or an assembly r || `_003C_003Ec__DisplayClass126_0 CS_0024_003C_003E8__locals9 = default;`
- L4439:30 **CS0030** Cannot convert type 'System.Collections.Generic.List<object>.Enumerator*' to 'object' || `Object val3 = (Object)(object)(&enumerator2);`
- L4448:22 **CS0030** Cannot convert type 'UnityEngine.Behaviour' to 'nint' || `nint num2 = (nint)val2;`
- L4503:16 **CS0030** Cannot convert type 'UnityEngine.Camera' to 'nint' || `while ((nint)val7 < array.Length)`
- L4507:110 **CS1620** Argument 4 must be passed with the 'out' keyword || `bool flag2 = RectTransformUtility.ScreenPointToLocalPointInRectangle(root, val11, (Camera)null, ref val12);`
- L4518:15 **CS0019** Operator '<=' cannot be applied to operands of type 'UIntPtr' and 'UIntPtr' || `if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref o`
- L4525:58 **CS0019** Operator '<=' cannot be applied to operands of type 'UIntPtr' and 'UIntPtr' || `if (CS_0024_003C_003E8__locals9.max > val12 && System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4) <= System.Runtime.Compil`
- L4537:34 **CS0019** Operator '+' cannot be applied to operands of type 'Camera' and 'int' || `val8 = (Camera)(object)(val8 + 1);`
- L4548:8 **CS0103** The name 'Add' does not exist in the current context || `Add((RectTransform)(object)val, rect);`

### `private static Rect VisibleRect(Graphic graphic)` (starts line 4564; 7 errors, 12 markers)

- L4573:16 **CS0030** Cannot convert type 'System.Type' to 'nint' || `nint num = (nint)typeof(Text);`
- L4574:17 **CS0030** Cannot convert type 'UnityEngine.UI.Graphic' to 'nint' || `nint num2 = (nint)graphic;`
- L4585:15 **CS0030** Cannot convert type 'System.Type' to 'nint' || `if (0 == (nint)typeof(Text))`
- L4591:20 **CS0030** Cannot convert type 'UnityEngine.UI.Graphic' to 'nint' || `nint num4 = (nint)graphic;`
- L4595:75 **CS1510** A ref or out value must be an assignable variable || `if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num5) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPt`
- L4597:21 **CS0030** Cannot convert type 'UnityEngine.UI.Graphic' to 'nint' || `nint num6 = (nint)graphic;`
- L4599:76 **CS1510** A ref or out value must be an assignable variable || `if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num5) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPt`

