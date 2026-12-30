using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class WarpTextExample : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CWarpText_003Ed__8 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public WarpTextExample _003C_003E4__this;

			private float _003Cold_CurveScale_003E5__2;

			private AnimationCurve _003Cold_curve_003E5__3;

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
			public _003CWarpText_003Ed__8(int _003C_003E1__state)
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
				//IL_0008: Expected Obj, but got Ref
				//IL_0f10: Expected Obj, but got I4
				//IL_0082: Expected I4, but got I8
				//IL_001d: Expected Obj, but got I4
				//IL_0065: Expected I4, but got I8
				//IL_006e: Expected F4, but got I4
				//IL_02c9: Expected I, but got Obj
				//IL_02d9: Expected Obj, but got I
				//IL_0f57: Expected I4, but got Obj
				//IL_0356: Unknown result type (might be due to invalid IL or missing references)
				//IL_035b: Expected Obj, but got Unknown
				//IL_01f0: Unknown result type (might be due to invalid IL or missing references)
				//IL_01f5: Expected Obj, but got Unknown
				//IL_038d: Unknown result type (might be due to invalid IL or missing references)
				//IL_0392: Expected Obj, but got Unknown
				//IL_03c5: Expected Obj, but got I4
				//IL_03ce: Expected VT, but got I4
				//IL_0246: Unknown result type (might be due to invalid IL or missing references)
				//IL_024b: Expected Obj, but got Unknown
				//IL_025d: Invalid comparison between Obj and F4
				//IL_03fd: Unknown result type (might be due to invalid IL or missing references)
				//IL_0402: Expected Obj, but got Unknown
				//IL_0f60: Unknown result type (might be due to invalid IL or missing references)
				//IL_0f65: Expected Obj, but got Unknown
				//IL_043d: Unknown result type (might be due to invalid IL or missing references)
				//IL_0442: Expected Obj, but got Unknown
				//IL_0452: Expected Obj, but got I
				//IL_0460: Unknown result type (might be due to invalid IL or missing references)
				//IL_0465: Expected Obj, but got Unknown
				//IL_04a4: Expected Obj, but got I
				//IL_04b4: Unknown result type (might be due to invalid IL or missing references)
				//IL_04b9: Expected Obj, but got Unknown
				//IL_04d6: Expected Obj, but got I
				//IL_051d: Expected Obj, but got I
				//IL_0557: Expected Obj, but got I
				//IL_0567: Unknown result type (might be due to invalid IL or missing references)
				//IL_056c: Expected Obj, but got Unknown
				//IL_0575: Unknown result type (might be due to invalid IL or missing references)
				//IL_057a: Expected Obj, but got Unknown
				//IL_05a4: Expected Obj, but got I
				//IL_05ad: Unknown result type (might be due to invalid IL or missing references)
				//IL_05b2: Expected Obj, but got Unknown
				//IL_05d8: Expected Obj, but got I
				//IL_05e8: Unknown result type (might be due to invalid IL or missing references)
				//IL_05ed: Expected Obj, but got Unknown
				//IL_061b: Expected Obj, but got I
				//IL_0652: Unknown result type (might be due to invalid IL or missing references)
				//IL_0657: Expected Obj, but got Unknown
				//IL_0692: Expected Obj, but got I
				//IL_06c9: Unknown result type (might be due to invalid IL or missing references)
				//IL_06ce: Expected Obj, but got Unknown
				//IL_0709: Expected Obj, but got I
				//IL_0740: Unknown result type (might be due to invalid IL or missing references)
				//IL_0745: Expected Obj, but got Unknown
				//IL_0763: Unknown result type (might be due to invalid IL or missing references)
				//IL_0768: Expected Obj, but got Unknown
				//IL_0887: Expected Obj, but got Ref
				//IL_089f: Unknown result type (might be due to invalid IL or missing references)
				//IL_08a4: Expected Obj, but got Unknown
				//IL_08c7: Expected Obj, but got I
				//IL_0f90: Expected VT, but got Ref
				//IL_0fad: Expected VT, but got Ref
				//IL_0fad: Expected VT, but got Ref
				//IL_0fad: Expected VT, but got Ref
				//IL_0fd2: Expected Obj, but got F4
				//IL_0951: Unknown result type (might be due to invalid IL or missing references)
				//IL_0956: Expected Obj, but got Unknown
				//IL_0971: Expected VT, but got Ref
				//IL_097f: Expected VT, but got Ref
				//IL_09a6: Expected Ref, but got VT
				//IL_09d7: Unknown result type (might be due to invalid IL or missing references)
				//IL_09dc: Expected Obj, but got Unknown
				//IL_0a06: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a0b: Expected Obj, but got Unknown
				//IL_0a38: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a3d: Expected Obj, but got Unknown
				//IL_0a58: Expected VT, but got Ref
				//IL_0a66: Expected VT, but got Ref
				//IL_0a8d: Expected Ref, but got VT
				//IL_0a9a: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a9f: Expected Obj, but got Unknown
				//IL_0acc: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ad1: Expected Obj, but got Unknown
				//IL_0afb: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b00: Expected Obj, but got Unknown
				//IL_0b2d: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b32: Expected Obj, but got Unknown
				//IL_0b4d: Expected VT, but got Ref
				//IL_0b5b: Expected VT, but got Ref
				//IL_0b82: Expected Ref, but got VT
				//IL_0b8f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b94: Expected Obj, but got Unknown
				//IL_0bc1: Unknown result type (might be due to invalid IL or missing references)
				//IL_0bc6: Expected Obj, but got Unknown
				//IL_0bf0: Unknown result type (might be due to invalid IL or missing references)
				//IL_0bf5: Expected Obj, but got Unknown
				//IL_0c22: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c27: Expected Obj, but got Unknown
				//IL_0c42: Expected VT, but got Ref
				//IL_0c50: Expected VT, but got Ref
				//IL_0c77: Expected Ref, but got VT
				//IL_0c84: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c89: Expected Obj, but got Unknown
				//IL_0cb6: Unknown result type (might be due to invalid IL or missing references)
				//IL_0cbb: Expected Obj, but got Unknown
				//IL_0d09: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d0e: Expected Obj, but got Unknown
				//IL_0d24: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d29: Expected Obj, but got Unknown
				//IL_0d68: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d6d: Expected Obj, but got Unknown
				//IL_0d83: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d88: Expected Obj, but got Unknown
				//IL_0dc7: Unknown result type (might be due to invalid IL or missing references)
				//IL_0dcc: Expected Obj, but got Unknown
				//IL_0de3: Unknown result type (might be due to invalid IL or missing references)
				//IL_0de8: Expected Obj, but got Unknown
				//IL_0e27: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e2c: Expected Obj, but got Unknown
				//IL_0e4a: Expected Obj, but got I
				//IL_0e90: Expected VT, but got I
				//IL_0e99: Expected Obj, but got I4
				object obj2 = default;
				object obj = (object)(&obj2);
				WarpTextExample warpTextExample = _003C_003E4__this;
				_ = 0;
				_ = 0;
				obj = 0;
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
					warpTextExample.VertexCurve.preWrapMode = WrapMode.Once;
					warpTextExample.VertexCurve.postWrapMode = WrapMode.Once;
					warpTextExample.m_TextComponent.havePropertiesChanged = true;
					_003Cold_CurveScale_003E5__2 = (warpTextExample.CurveScale *= 10f);
					AnimationCurve vertexCurve = warpTextExample.VertexCurve;
					AnimationCurve animationCurve = new AnimationCurve();
					Keyframe[] keys = warpTextExample.VertexCurve.keys;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B33D50");
					_003Cold_curve_003E5__3 = animationCurve;
					AnimationCurve animationCurve2 = animationCurve;
				}
				object obj6 = default;
				object obj9 = default;
				object obj43 = default;
				object obj46 = default;
				object obj47 = default;
				Vector3 vector2 = default;
				Vector3 oneVector = default;
				while (true)
				{
					TMP_Text textComponent = warpTextExample.m_TextComponent;
					if (!textComponent.m_havePropertiesChanged)
					{
						float num = _003Cold_CurveScale_003E5__2;
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018043172Ah\"");
						if (_003Cold_CurveScale_003E5__2 == warpTextExample.CurveScale)
						{
							Keyframe[] keys2 = _003Cold_curve_003E5__3.keys;
							if (keys2.Length > 1)
							{
								object obj4 = keys2 + 60;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDEB0");
								Keyframe[] keys3 = warpTextExample.VertexCurve.keys;
								if (keys3.Length > 1)
								{
									object obj5 = keys3 + 60;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDEB0");
									bool flag2 = obj6 == (object)num;
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018043172Ah\"");
									if (!flag2)
									{
										goto IL_027b;
									}
									_003C_003E2__current = null;
									_003C_003E1__state = 1;
									break;
								}
							}
							goto IL_0f49;
						}
					}
					goto IL_027b;
					IL_0e9e:
					warpTextExample.m_TextComponent.UpdateVertexData();
					WaitForSeconds waitForSeconds = new WaitForSeconds(0.025f);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 2;
					break;
					IL_0f49:
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
					IL_027b:
					_003Cold_CurveScale_003E5__2 = warpTextExample.CurveScale;
					AnimationCurve animationCurve3 = warpTextExample.CopyAnimationCurve(warpTextExample.VertexCurve);
					_003Cold_curve_003E5__3 = animationCurve3;
					TMP_Text textComponent2 = warpTextExample.m_TextComponent;
					nint num2 = (nint)textComponent2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1256 @ r9_v6 (Il2CppClass<TMPro.TMP_Text>)+7E0]");
					object obj7 = 0;
					textComponent2.ForceMeshUpdate();
					TMP_TextInfo textInfo = warpTextExample.m_TextComponent.textInfo;
					if (textInfo.characterCount == 0)
					{
						continue;
					}
					Bounds bounds = warpTextExample.m_TextComponent.bounds;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v317 @ rax_v19 (UnityEngine.Bounds)+10]");
					_ = 0;
					object obj8 = bounds.m_Center - obj9;
					Bounds bounds2 = warpTextExample.m_TextComponent.bounds;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1280 @ rax_v20 (UnityEngine.Bounds)+10]");
					_ = 0;
					object obj10 = obj9 + bounds2.m_Center;
					if (textInfo.characterCount <= 0)
					{
						goto IL_0e9e;
					}
					object obj11 = 0;
					Vector3 vector = (Vector3)0;
					while (true)
					{
						TMP_CharacterInfo[] characterInfo = textInfo.characterInfo;
						if ((nint)obj11 >= characterInfo.Length)
						{
							break;
						}
						object obj12 = obj11 * 376;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1390 @ rcx_v22+190+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
						if ((nint)0 != 0)
						{
							TMP_MeshInfo[] meshInfo = textInfo.meshInfo;
							object obj13 = obj11 * 376;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							AnimationCurve vertexCurve = (AnimationCurve)0;
							object obj14 = obj11 * 376;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v883 @ rcx_v25+50+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)meshInfo.Length)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v883 @ rcx_v25+50+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj15 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v883 @ rcx_v25+50+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj16 = 0 + obj15;
							object obj17 = obj16 + obj16;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v254 @ rbx_v11 (TMPro.TMP_MeshInfo[])+30+v337 @ rcx_v27*8]");
							AnimationCurve animationCurve2 = (AnimationCurve)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)(animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj18 = (nint)0 + (nint)2;
							if ((nint)obj18 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj19 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj20 = 0 + obj19;
							object obj21 = obj18 * 2;
							object obj22 = obj18 + obj21;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+20+v1429 @ rcx_v28*4]");
							nint num3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+20+v1432 @ rax_v33*4]");
							object obj23 = num3 + 0;
							object obj24 = obj11 * 376;
							float num4 = (float)obj23 * 0.5f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj25 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj26 = 0 + obj25;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+28+v884 @ rcx_v30*4]");
							float num5 = 0f + -0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj27 = (nint)0 + (nint)1;
							if ((nint)obj27 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj28 = obj27 * 2;
							object obj29 = obj27 + obj28;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+28+v885 @ rcx_v31*4]");
							float num6 = 0f + -0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj30 = (nint)0 + (nint)2;
							if ((nint)obj30 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj31 = obj30 * 2;
							object obj32 = obj30 + obj31;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+28+v886 @ rcx_v32*4]");
							float num7 = 0f + -0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v336 @ rcx_v24+64+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj33 = (nint)0 + (nint)3;
							if ((nint)obj33 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj34 = obj33 * 2;
							object obj35 = obj33 + obj34;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1435 @ rcx_v29+144+v290 @ rdx_v19 (TMPro.TMP_CharacterInfo[])]");
							object obj36 = 0 ^ -0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+28+v1478 @ rcx_v33*4]");
							float num8 = 0f + -0f;
							object obj37 = obj36 + obj9;
							float num9 = num4 - (float)obj8;
							object obj38 = obj10 - obj8;
							float num10 = num9 / (float)obj38;
							float num11 = num10 + 0.0001f;
							float num12 = warpTextExample.VertexCurve.Evaluate(num10);
							float num13 = num12 * warpTextExample.CurveScale;
							float num14 = warpTextExample.VertexCurve.Evaluate(num11);
							object obj39 = obj10 - obj8;
							float num15 = num14 * warpTextExample.CurveScale;
							float num16 = (float)obj39 * num11;
							float num17 = num15 - num13;
							float num18 = num16 + (float)obj8;
							float num19 = num18 - num4;
							object obj40 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 48));
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E490");
							object obj41 = obj9 * 0;
							object obj42 = obj41 + obj43;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1518 @ rax_v38+8]");
							object obj44 = (nint)0 * (nint)0;
							object obj45 = obj42 + obj44;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1C58");
							float num20 = num19 * 0f;
							float num21 = (float)obj45 * 57.29578f;
							float num22 = num17 - num20;
							if (!(num22 > 0f))
							{
								float num23 = 360f - num21;
								num21 = num23;
							}
							Quaternion quaternion = Quaternion.Euler((Vector3)(&obj46));
							Matrix4x4 matrix4x = Matrix4x4.TRS((Vector3)(&obj47), (Quaternion)(&vector2), (Vector3)(&oneVector));
							_ = matrix4x.m00;
							_ = matrix4x.m01;
							obj = matrix4x.m02;
							_ = matrix4x.m03;
							if ((nint)vertexCurve >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj48 = vertexCurve * 2;
							object obj49 = (object)vertexCurve + obj48;
							Vector3 point = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
							Matrix4x4 matrix4x2 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 32));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+20+v1594 @ rax_v46*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+28+v1594 @ rax_v46*4]");
							_ = 0;
							Vector3 vector3 = ((Matrix4x4*)matrix4x2)->MultiplyPoint3x4(point);
							if ((nint)vertexCurve >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj50 = vertexCurve * 2;
							object obj51 = (object)vertexCurve + obj50;
							_ = vector3.x;
							_ = vector3.z;
							object obj52 = vertexCurve + 1;
							if ((nint)obj52 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj53 = vertexCurve * 2;
							object obj54 = (object)vertexCurve + obj53;
							Vector3 point2 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 112));
							Matrix4x4 matrix4x3 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 32));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+2C+v1599 @ rax_v51*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+34+v1599 @ rax_v51*4]");
							_ = 0;
							Vector3 vector4 = ((Matrix4x4*)matrix4x3)->MultiplyPoint3x4(point2);
							object obj55 = vertexCurve + 1;
							if ((nint)obj55 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj56 = obj55 * 2;
							object obj57 = obj55 + obj56;
							_ = vector4.x;
							_ = vector4.z;
							object obj58 = vertexCurve + 2;
							if ((nint)obj58 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj59 = vertexCurve * 2;
							object obj60 = (object)vertexCurve + obj59;
							Vector3 point3 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
							Matrix4x4 matrix4x4 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 32));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+38+v1605 @ rax_v56*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+40+v1605 @ rax_v56*4]");
							_ = 0;
							Vector3 vector5 = ((Matrix4x4*)matrix4x4)->MultiplyPoint3x4(point3);
							object obj61 = vertexCurve + 2;
							if ((nint)obj61 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj62 = obj61 * 2;
							object obj63 = obj61 + obj62;
							_ = vector5.x;
							_ = vector5.z;
							object obj64 = vertexCurve + 3;
							if ((nint)obj64 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj65 = vertexCurve * 2;
							object obj66 = (object)vertexCurve + obj65;
							vector = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
							Matrix4x4 matrix4x5 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 32));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+44+v1611 @ rax_v61*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+4C+v1611 @ rax_v61*4]");
							_ = 0;
							Vector3 vector6 = ((Matrix4x4*)matrix4x5)->MultiplyPoint3x4(vector);
							object obj67 = vertexCurve + 3;
							if ((nint)obj67 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj68 = obj67 * 2;
							object obj69 = obj67 + obj68;
							_ = vector6.x;
							_ = vector6.z;
							if ((nint)vertexCurve >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj70 = vertexCurve * 2;
							object obj71 = (object)vertexCurve + obj70;
							object obj72 = vertexCurve + 1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+28+v895 @ rcx_v50*4]");
							_ = 0;
							if ((nint)obj72 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj73 = obj72 * 2;
							object obj74 = obj72 + obj73;
							object obj75 = vertexCurve + 2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+28+v896 @ rcx_v51*4]");
							_ = 0;
							if ((nint)obj75 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj76 = obj75 * 2;
							object obj77 = obj75 + obj76;
							object obj78 = vertexCurve + 3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+28+v897 @ rcx_v52*4]");
							_ = 0;
							if ((nint)obj78 >= (animationCurve2.m_RequiresNativeCleanup ? 1 : 0))
							{
								break;
							}
							object obj79 = obj78 * 2;
							object obj80 = obj78 + obj79;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+20]");
							obj10 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+28+v1412 @ rcx_v53*4]");
							_ = 0;
							obj47 = obj9;
							oneVector = Vector3.one;
							obj46 = obj9;
							object obj81 = obj9;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1334 @ rbx_v10 (UnityEngine.AnimationCurve)+20+v1412 @ rcx_v53*4]");
							vector2 = (Vector3)0;
							obj7 = 0;
						}
						obj11++;
						if ((nint)obj11 < textInfo.characterCount)
						{
							continue;
						}
						goto IL_0e9e;
					}
					goto IL_0f49;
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

		public float AngleMultiplier;

		public float SpeedMultiplier;

		public float CurveScale;

		private void Awake()
		{
			GameObject gameObject = base.gameObject;
			TMP_Text component = gameObject.GetComponent<TMP_Text>();
			m_TextComponent = component;
		}

		private void Start()
		{
			_003CWarpText_003Ed__8 obj = new _003CWarpText_003Ed__8(0);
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

		[IteratorStateMachine(typeof(_003CWarpText_003Ed__8))]
		private IEnumerator WarpText()
		{
			_003CWarpText_003Ed__8 obj = new _003CWarpText_003Ed__8(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public unsafe WarpTextExample()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_02ac: Expected VT, but got Ref
			//IL_02cc: Expected native int or pointer, but got VT
			//IL_003d: Expected VT, but got Ref
			//IL_0084: Expected native int or pointer, but got VT
			//IL_00b9: Expected VT, but got Ref
			//IL_0100: Expected native int or pointer, but got VT
			//IL_0135: Expected VT, but got Ref
			//IL_017c: Expected native int or pointer, but got VT
			//IL_01b1: Expected VT, but got Ref
			//IL_01f8: Expected native int or pointer, but got VT
			object obj2 = default;
			object obj = (object)(&obj2);
			Keyframe[] array = new Keyframe[5];
			Keyframe keyframe = (Keyframe)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73));
			_ = 0;
			_ = 0;
			_ = 0;
			*(Keyframe*)(nint)keyframe = new Keyframe(0f, 0f);
			if (array.Length > 0)
			{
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
				if (array.Length > 1)
				{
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
					if (array.Length > 2)
					{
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
						if (array.Length > 3)
						{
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
							if (array.Length > 4)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+37]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+47]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+4F]");
								_ = 0;
								VertexCurve = new AnimationCurve(array);
								AngleMultiplier = 1f;
								SpeedMultiplier = 1f;
								CurveScale = 1f;
								return;
							}
						}
					}
				}
			}
			throw new IndexOutOfRangeException();
		}
	}
}
