using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class SkewTextExample : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CWarpText_003Ed__7 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public SkewTextExample _003C_003E4__this;

			private float _003Cold_CurveScale_003E5__2;

			private float _003Cold_ShearValue_003E5__3;

			private AnimationCurve _003Cold_curve_003E5__4;

			object IEnumerator<object>.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			object IEnumerator.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			[DebuggerHidden]
			public _003CWarpText_003Ed__7(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0018: Unknown result type (might be due to invalid IL or missing references)
				//IL_001d: Expected Obj, but got Unknown
				//IL_0068: Expected Obj, but got I4
				//IL_0108: Expected I4, but got I8
				//IL_00a3: Expected Obj, but got I4
				//IL_00eb: Expected I4, but got I8
				//IL_00f4: Expected F4, but got I4
				//IL_1178: Expected I4, but got Obj
				//IL_040c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0411: Expected Obj, but got Unknown
				//IL_0273: Unknown result type (might be due to invalid IL or missing references)
				//IL_0278: Expected Obj, but got Unknown
				//IL_0443: Unknown result type (might be due to invalid IL or missing references)
				//IL_0448: Expected Obj, but got Unknown
				//IL_047b: Expected Obj, but got I4
				//IL_0484: Expected VT, but got I4
				//IL_02c9: Unknown result type (might be due to invalid IL or missing references)
				//IL_02ce: Expected Obj, but got Unknown
				//IL_04b3: Unknown result type (might be due to invalid IL or missing references)
				//IL_04b8: Expected Obj, but got Unknown
				//IL_1193: Unknown result type (might be due to invalid IL or missing references)
				//IL_1198: Expected Obj, but got Unknown
				//IL_04f3: Unknown result type (might be due to invalid IL or missing references)
				//IL_04f8: Expected Obj, but got Unknown
				//IL_0508: Expected Obj, but got I
				//IL_0516: Unknown result type (might be due to invalid IL or missing references)
				//IL_051b: Expected Obj, but got Unknown
				//IL_055a: Expected Obj, but got I
				//IL_056a: Unknown result type (might be due to invalid IL or missing references)
				//IL_056f: Expected Obj, but got Unknown
				//IL_058c: Expected Obj, but got I
				//IL_05d3: Expected Obj, but got I
				//IL_060d: Expected Obj, but got I
				//IL_061d: Unknown result type (might be due to invalid IL or missing references)
				//IL_0622: Expected Obj, but got Unknown
				//IL_062b: Unknown result type (might be due to invalid IL or missing references)
				//IL_0630: Expected Obj, but got Unknown
				//IL_065a: Expected Obj, but got I
				//IL_0681: Expected Obj, but got I
				//IL_0691: Unknown result type (might be due to invalid IL or missing references)
				//IL_0696: Expected Obj, but got Unknown
				//IL_06c4: Expected Obj, but got I
				//IL_06fb: Unknown result type (might be due to invalid IL or missing references)
				//IL_0700: Expected Obj, but got Unknown
				//IL_073b: Expected Obj, but got I
				//IL_0772: Unknown result type (might be due to invalid IL or missing references)
				//IL_0777: Expected Obj, but got Unknown
				//IL_07b2: Expected Obj, but got I
				//IL_07e9: Unknown result type (might be due to invalid IL or missing references)
				//IL_07ee: Expected Obj, but got Unknown
				//IL_0897: Expected Obj, but got I
				//IL_08a7: Unknown result type (might be due to invalid IL or missing references)
				//IL_08ac: Expected Obj, but got Unknown
				//IL_08da: Expected Obj, but got I
				//IL_0911: Unknown result type (might be due to invalid IL or missing references)
				//IL_0916: Expected Obj, but got Unknown
				//IL_0939: Expected Obj, but got I
				//IL_0978: Unknown result type (might be due to invalid IL or missing references)
				//IL_097d: Expected Obj, but got Unknown
				//IL_09a0: Expected Obj, but got I
				//IL_09df: Unknown result type (might be due to invalid IL or missing references)
				//IL_09e4: Expected Obj, but got Unknown
				//IL_0abd: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ac2: Expected Obj, but got Unknown
				//IL_0b07: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b0c: Expected Obj, but got Unknown
				//IL_0b24: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b29: Expected Obj, but got Unknown
				//IL_0b4c: Expected Obj, but got I
				//IL_11c3: Expected VT, but got Ref
				//IL_11ed: Expected VT, but got Ref
				//IL_11ed: Expected VT, but got Ref
				//IL_11ed: Expected VT, but got Ref
				//IL_1208: Expected Obj, but got F4
				//IL_0bd6: Unknown result type (might be due to invalid IL or missing references)
				//IL_0bdb: Expected Obj, but got Unknown
				//IL_0bf1: Unknown result type (might be due to invalid IL or missing references)
				//IL_0bf6: Expected VT, but got Unknown
				//IL_0bff: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c04: Expected VT, but got Unknown
				//IL_0c2b: Expected Ref, but got VT
				//IL_0c5c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c61: Expected Obj, but got Unknown
				//IL_0c8b: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c90: Expected Obj, but got Unknown
				//IL_0cbd: Unknown result type (might be due to invalid IL or missing references)
				//IL_0cc2: Expected Obj, but got Unknown
				//IL_0cd8: Unknown result type (might be due to invalid IL or missing references)
				//IL_0cdd: Expected VT, but got Unknown
				//IL_0ce6: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ceb: Expected VT, but got Unknown
				//IL_0d12: Expected Ref, but got VT
				//IL_0d1f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d24: Expected Obj, but got Unknown
				//IL_0d51: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d56: Expected Obj, but got Unknown
				//IL_0d80: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d85: Expected Obj, but got Unknown
				//IL_0db2: Unknown result type (might be due to invalid IL or missing references)
				//IL_0db7: Expected Obj, but got Unknown
				//IL_0dcd: Unknown result type (might be due to invalid IL or missing references)
				//IL_0dd2: Expected VT, but got Unknown
				//IL_0ddb: Unknown result type (might be due to invalid IL or missing references)
				//IL_0de0: Expected VT, but got Unknown
				//IL_0e07: Expected Ref, but got VT
				//IL_0e14: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e19: Expected Obj, but got Unknown
				//IL_0e46: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e4b: Expected Obj, but got Unknown
				//IL_0e75: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e7a: Expected Obj, but got Unknown
				//IL_0ea7: Unknown result type (might be due to invalid IL or missing references)
				//IL_0eac: Expected Obj, but got Unknown
				//IL_0ec2: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ec7: Expected VT, but got Unknown
				//IL_0ed0: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ed5: Expected VT, but got Unknown
				//IL_0efc: Expected Ref, but got VT
				//IL_0f09: Unknown result type (might be due to invalid IL or missing references)
				//IL_0f0e: Expected Obj, but got Unknown
				//IL_0f3b: Unknown result type (might be due to invalid IL or missing references)
				//IL_0f40: Expected Obj, but got Unknown
				//IL_0f8e: Unknown result type (might be due to invalid IL or missing references)
				//IL_0f93: Expected Obj, but got Unknown
				//IL_0fa9: Unknown result type (might be due to invalid IL or missing references)
				//IL_0fae: Expected Obj, but got Unknown
				//IL_0fed: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ff2: Expected Obj, but got Unknown
				//IL_1008: Unknown result type (might be due to invalid IL or missing references)
				//IL_100d: Expected Obj, but got Unknown
				//IL_104c: Unknown result type (might be due to invalid IL or missing references)
				//IL_1051: Expected Obj, but got Unknown
				//IL_1067: Unknown result type (might be due to invalid IL or missing references)
				//IL_106c: Expected Obj, but got Unknown
				//IL_10ab: Unknown result type (might be due to invalid IL or missing references)
				//IL_10b0: Expected Obj, but got Unknown
				//IL_10ce: Expected Obj, but got I
				//IL_1114: Expected Obj, but got I
				object obj2 = default;
				object obj = obj2 - 392;
				SkewTextExample skewTextExample = _003C_003E4__this;
				_ = 0;
				obj = 0;
				_ = 0;
				_ = 0;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj3 = _003C_003E1__state - 1;
					if (!flag && (nint)obj3 != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					float num = 0f;
				}
				else
				{
					_003C_003E1__state = -1;
					skewTextExample.VertexCurve.preWrapMode = WrapMode.Once;
					skewTextExample.VertexCurve.postWrapMode = WrapMode.Once;
					skewTextExample.m_TextComponent.havePropertiesChanged = true;
					_003Cold_CurveScale_003E5__2 = (skewTextExample.CurveScale *= 10f);
					_003Cold_ShearValue_003E5__3 = skewTextExample.ShearAmount;
					AnimationCurve vertexCurve = skewTextExample.VertexCurve;
					AnimationCurve animationCurve = new AnimationCurve();
					Keyframe[] keys = skewTextExample.VertexCurve.keys;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B33D50");
					_003Cold_curve_003E5__4 = animationCurve;
					AnimationCurve animationCurve2 = animationCurve;
				}
				float num2 = default;
				object obj7 = default;
				object obj49 = default;
				object obj52 = default;
				object obj53 = default;
				object obj54 = default;
				Vector3 oneVector = default;
				while (true)
				{
					TMP_Text textComponent = skewTextExample.m_TextComponent;
					if (!textComponent.m_havePropertiesChanged)
					{
						float num = _003Cold_CurveScale_003E5__2;
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp near ptr 00000001805EADE0h\"");
						if (_003Cold_CurveScale_003E5__2 == skewTextExample.CurveScale)
						{
							Keyframe[] keys2 = _003Cold_curve_003E5__4.keys;
							if (keys2.Length > 1)
							{
								object obj4 = keys2 + 60;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDEB0");
								Keyframe[] keys3 = skewTextExample.VertexCurve.keys;
								if (keys3.Length > 1)
								{
									object obj5 = keys3 + 60;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDEB0");
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001805EADE0h\"");
									if (num2 == num)
									{
										num = _003Cold_ShearValue_003E5__3;
										bool flag2 = _003Cold_ShearValue_003E5__3 == skewTextExample.ShearAmount;
										Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001805EADE0h\"");
										if (flag2)
										{
											_003C_003E2__current = null;
											_003C_003E1__state = 1;
											break;
										}
									}
									goto IL_0338;
								}
							}
							goto IL_116a;
						}
					}
					goto IL_0338;
					IL_0338:
					_003Cold_CurveScale_003E5__2 = skewTextExample.CurveScale;
					AnimationCurve animationCurve3 = skewTextExample.CopyAnimationCurve(skewTextExample.VertexCurve);
					_003Cold_curve_003E5__4 = animationCurve3;
					_003Cold_ShearValue_003E5__3 = skewTextExample.ShearAmount;
					TMP_Text textComponent2 = skewTextExample.m_TextComponent;
					textComponent2.ForceMeshUpdate();
					TMP_TextInfo textInfo = skewTextExample.m_TextComponent.textInfo;
					if (textInfo.characterCount == 0)
					{
						continue;
					}
					Bounds bounds = skewTextExample.m_TextComponent.bounds;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v569 @ rax_v20 (UnityEngine.Bounds)+10]");
					_ = 0;
					object obj6 = bounds.m_Center - obj7;
					Bounds bounds2 = skewTextExample.m_TextComponent.bounds;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1396 @ rax_v21 (UnityEngine.Bounds)+10]");
					_ = 0;
					object obj8 = obj7 + bounds2.m_Center;
					if (textInfo.characterCount <= 0)
					{
						goto IL_111a;
					}
					object obj9 = 0;
					Vector3 vector = (Vector3)0;
					while (true)
					{
						TMP_CharacterInfo[] characterInfo = textInfo.characterInfo;
						if ((nint)obj9 >= characterInfo.Length)
						{
							break;
						}
						object obj10 = obj9 * 376;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1501 @ rcx_v19+190+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
						if ((nint)0 != 0)
						{
							TMP_MeshInfo[] meshInfo = textInfo.meshInfo;
							object obj11 = obj9 * 376;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							AnimationCurve vertexCurve = (AnimationCurve)0;
							object obj12 = obj9 * 376;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1181 @ rcx_v22+50+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)meshInfo.Length)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1181 @ rcx_v22+50+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj13 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1181 @ rcx_v22+50+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj14 = 0 + obj13;
							object obj15 = obj14 + obj14;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v239 @ rbx_v10 (TMPro.TMP_MeshInfo[])+30+v539 @ rcx_v24*8]");
							AnimationCurve animationCurve2 = (AnimationCurve)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)(animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj16 = (nint)0 + (nint)2;
							if ((nint)obj16 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj17 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj18 = 0 + obj17;
							object obj19 = obj16 * 2;
							object obj20 = obj16 + obj19;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+20+v1539 @ rcx_v25*4]");
							nint num3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+20+v1542 @ rax_v32*4]");
							object obj21 = num3 + 0;
							float num4 = (float)obj21 * 0.5f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj22 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj23 = 0 + obj22;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1182 @ rcx_v27*4]");
							float num5 = 0f + -0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj24 = (nint)0 + (nint)1;
							if ((nint)obj24 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj25 = obj24 * 2;
							object obj26 = obj24 + obj25;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1183 @ rcx_v28*4]");
							float num6 = 0f + -0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj27 = (nint)0 + (nint)2;
							if ((nint)obj27 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj28 = obj27 * 2;
							object obj29 = obj27 + obj28;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1184 @ rcx_v29*4]");
							float num7 = 0f + -0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj30 = (nint)0 + (nint)3;
							if ((nint)obj30 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj31 = obj30 * 2;
							object obj32 = obj30 + obj31;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v540 @ rcx_v30*4]");
							float num8 = 0f + -0f;
							TMP_CharacterInfo[] characterInfo2 = textInfo.characterInfo;
							if ((nint)obj9 >= characterInfo2.Length)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)(animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj33 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj34 = 0 + obj33;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1186 @ rcx_v33*4]");
							float num9 = 0f + -0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj35 = (nint)0 + (nint)1;
							if ((nint)obj35 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj36 = obj35 * 2;
							object obj37 = obj35 + obj36;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj38 = (nint)0 + (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1187 @ rcx_v34*4]");
							_ = 0;
							if ((nint)obj38 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj39 = obj38 * 2;
							object obj40 = obj38 + obj39;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rcx_v21+64+v278 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj41 = (nint)0 + (nint)3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1188 @ rcx_v35*4]");
							_ = 0;
							if ((nint)obj41 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj42 = obj41 * 2;
							object obj43 = obj41 + obj42;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1644 @ rcx_v36*4]");
							float num10 = 0f + -0f;
							float num11 = num4 - (float)obj6;
							object obj44 = obj8 - obj6;
							float num12 = num11 / (float)obj44;
							float num13 = num12 + 0.0001f;
							float num14 = skewTextExample.VertexCurve.Evaluate(num12);
							float num15 = num14 * skewTextExample.CurveScale;
							float num16 = skewTextExample.VertexCurve.Evaluate(num13);
							float num17 = num16 * skewTextExample.CurveScale;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v15 @ rbp_v1-20]");
							object obj45 = 0 - obj6;
							float num18 = num17 - num15;
							float num19 = (float)obj45 * num13;
							float num20 = num19 + (float)obj6;
							float num21 = num20 - num4;
							object obj46 = obj + 48;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E490");
							object obj47 = obj7 * 0;
							object obj48 = obj47 + obj49;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1685 @ rax_v44+8]");
							object obj50 = (nint)0 * (nint)0;
							object obj51 = obj48 + obj50;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1C58");
							float num22 = num21 * 0f;
							float num23 = (float)obj51 * 57.29578f;
							float num24 = num18 - num22;
							if (!(num24 > 0f))
							{
								float num25 = 360f - num23;
								num23 = num25;
							}
							float x = Quaternion.Euler((Vector3)(&obj52)).x;
							Matrix4x4 matrix4x = Matrix4x4.TRS((Vector3)(&obj53), (Quaternion)(&obj54), (Vector3)(&oneVector));
							_ = matrix4x.m00;
							obj = matrix4x.m01;
							_ = matrix4x.m02;
							_ = matrix4x.m03;
							if ((nint)vertexCurve >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj55 = vertexCurve * 2;
							object obj56 = (object)vertexCurve + obj55;
							Vector3 point = (Vector3)(obj - 128);
							Matrix4x4 matrix4x2 = (Matrix4x4)(obj - 16);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+20+v1760 @ rax_v52*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1760 @ rax_v52*4]");
							_ = 0;
							Vector3 vector2 = ((Matrix4x4*)matrix4x2)->MultiplyPoint3x4(point);
							if ((nint)vertexCurve >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj57 = vertexCurve * 2;
							object obj58 = (object)vertexCurve + obj57;
							_ = vector2.x;
							_ = vector2.z;
							object obj59 = vertexCurve + 1;
							if ((nint)obj59 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj60 = vertexCurve * 2;
							object obj61 = (object)vertexCurve + obj60;
							Vector3 point2 = (Vector3)(obj - 112);
							Matrix4x4 matrix4x3 = (Matrix4x4)(obj - 16);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+2C+v1765 @ rax_v57*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+34+v1765 @ rax_v57*4]");
							_ = 0;
							Vector3 vector3 = ((Matrix4x4*)matrix4x3)->MultiplyPoint3x4(point2);
							object obj62 = vertexCurve + 1;
							if ((nint)obj62 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj63 = obj62 * 2;
							object obj64 = obj62 + obj63;
							_ = vector3.x;
							_ = vector3.z;
							object obj65 = vertexCurve + 2;
							if ((nint)obj65 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj66 = vertexCurve * 2;
							object obj67 = (object)vertexCurve + obj66;
							Vector3 point3 = (Vector3)(obj - 96);
							Matrix4x4 matrix4x4 = (Matrix4x4)(obj - 16);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+38+v1771 @ rax_v62*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+40+v1771 @ rax_v62*4]");
							_ = 0;
							Vector3 vector4 = ((Matrix4x4*)matrix4x4)->MultiplyPoint3x4(point3);
							object obj68 = vertexCurve + 2;
							if ((nint)obj68 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj69 = obj68 * 2;
							object obj70 = obj68 + obj69;
							_ = vector4.x;
							_ = vector4.z;
							object obj71 = vertexCurve + 3;
							if ((nint)obj71 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj72 = vertexCurve * 2;
							object obj73 = (object)vertexCurve + obj72;
							vector = (Vector3)(obj - 80);
							Matrix4x4 matrix4x5 = (Matrix4x4)(obj - 16);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+44+v1777 @ rax_v67*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+4C+v1777 @ rax_v67*4]");
							_ = 0;
							Vector3 vector5 = ((Matrix4x4*)matrix4x5)->MultiplyPoint3x4(vector);
							object obj74 = vertexCurve + 3;
							if ((nint)obj74 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj75 = obj74 * 2;
							object obj76 = obj74 + obj75;
							_ = vector5.x;
							_ = vector5.z;
							if ((nint)vertexCurve >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj77 = vertexCurve * 2;
							object obj78 = (object)vertexCurve + obj77;
							object obj79 = vertexCurve + 1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1197 @ rcx_v53*4]");
							_ = 0;
							if ((nint)obj79 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj80 = obj79 * 2;
							object obj81 = obj79 + obj80;
							object obj82 = vertexCurve + 2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1198 @ rcx_v54*4]");
							_ = 0;
							if ((nint)obj82 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj83 = obj82 * 2;
							object obj84 = obj82 + obj83;
							object obj85 = vertexCurve + 3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1199 @ rcx_v55*4]");
							_ = 0;
							if ((nint)obj85 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj86 = obj85 * 2;
							object obj87 = obj85 + obj86;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v15 @ rbp_v1-20]");
							obj8 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+28+v1533 @ rcx_v56*4]");
							_ = 0;
							obj53 = obj7;
							oneVector = Vector3.one;
							obj52 = obj7;
							object obj88 = obj7;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1449 @ rbx_v9 (UnityEngine.AnimationCurve)+20+v1533 @ rcx_v56*4]");
							obj54 = 0;
						}
						obj9++;
						if ((nint)obj9 < textInfo.characterCount)
						{
							continue;
						}
						goto IL_111a;
					}
					goto IL_116a;
					IL_111a:
					skewTextExample.m_TextComponent.UpdateVertexData();
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					break;
					IL_116a:
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
				return true;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				NotSupportedException ex = new NotSupportedException();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				throw ex;
			}
		}

		private TMP_Text m_TextComponent;

		public AnimationCurve VertexCurve;

		public float CurveScale;

		public float ShearAmount;

		private void Awake()
		{
			GameObject gameObject = base.gameObject;
			TMP_Text component = gameObject.GetComponent<TMP_Text>();
			m_TextComponent = component;
		}

		private void Start()
		{
			_003CWarpText_003Ed__7 obj = new _003CWarpText_003Ed__7(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		private AnimationCurve CopyAnimationCurve(AnimationCurve curve)
		{
			AnimationCurve animationCurve = new AnimationCurve();
			if (curve != null)
			{
				Keyframe[] keys = curve.keys;
				if (animationCurve != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B33D50");
					return animationCurve;
				}
			}
			return (AnimationCurve)(object)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CWarpText_003Ed__7))]
		private IEnumerator WarpText()
		{
			_003CWarpText_003Ed__7 obj = new _003CWarpText_003Ed__7(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public unsafe SkewTextExample()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_020b: Expected VT, but got Ref
			//IL_022b: Expected native int or pointer, but got VT
			//IL_001b: Expected VT, but got Ref
			//IL_0062: Expected native int or pointer, but got VT
			//IL_007a: Expected VT, but got Ref
			//IL_00c1: Expected native int or pointer, but got VT
			//IL_00d9: Expected VT, but got Ref
			//IL_0120: Expected native int or pointer, but got VT
			//IL_0138: Expected VT, but got Ref
			//IL_017f: Expected native int or pointer, but got VT
			object obj2 = default;
			object obj = (object)(&obj2);
			Keyframe[] keys = new Keyframe[5];
			Keyframe keyframe = (Keyframe)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73));
			_ = 0;
			_ = 0;
			_ = 0;
			*(Keyframe*)(nint)keyframe = new Keyframe(0f, 0f);
			Keyframe keyframe2 = (Keyframe)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 41));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-49]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-39]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-31]");
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			*(Keyframe*)(nint)keyframe2 = new Keyframe(0.25f, 2f);
			Keyframe keyframe3 = (Keyframe)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 9));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-29]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-19]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-11]");
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			*(Keyframe*)(nint)keyframe3 = new Keyframe(0.5f, 0f);
			Keyframe keyframe4 = (Keyframe)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 23));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-9]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+7]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+F]");
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			*(Keyframe*)(nint)keyframe4 = new Keyframe(0.75f, 2f);
			Keyframe keyframe5 = (Keyframe)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 55));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+17]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+27]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+2F]");
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			*(Keyframe*)(nint)keyframe5 = new Keyframe(1f, 0f);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+37]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+47]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+4F]");
			_ = 0;
			VertexCurve = new AnimationCurve(keys);
			CurveScale = 1f;
			ShearAmount = 1f;
		}
	}
}
