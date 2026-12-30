using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class VertexShakeB : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CAnimateVertexColors_003Ed__10 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public VertexShakeB _003C_003E4__this;

			private TMP_TextInfo _003CtextInfo_003E5__2;

			private Vector3[][] _003CcopyOfVertices_003E5__3;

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
			public _003CAnimateVertexColors_003Ed__10(int _003C_003E1__state)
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
				//IL_0008: Expected VT, but got Ref
				//IL_007e: Expected I4, but got I8
				//IL_001d: Expected Obj, but got I4
				//IL_0065: Expected I4, but got I8
				//IL_0365: Expected F4, but got I4
				//IL_036e: Expected F4, but got I4
				//IL_0377: Expected F4, but got I4
				//IL_0380: Expected VT, but got I4
				//IL_02f2: Expected Obj, but got I
				//IL_23a4: Expected I4, but got Obj
				//IL_03cf: Expected Obj, but got I4
				//IL_03d7: Unknown result type (might be due to invalid IL or missing references)
				//IL_03dc: Expected Obj, but got Unknown
				//IL_0404: Expected Obj, but got I
				//IL_041f: Expected Obj, but got I4
				//IL_0427: Unknown result type (might be due to invalid IL or missing references)
				//IL_042c: Expected Obj, but got Unknown
				//IL_04a2: Expected Obj, but got I
				//IL_0219: Expected Obj, but got I4
				//IL_0221: Unknown result type (might be due to invalid IL or missing references)
				//IL_0226: Expected Obj, but got Unknown
				//IL_0243: Expected VT, but got I
				//IL_04e2: Expected Obj, but got I
				//IL_04ff: Expected Obj, but got I
				//IL_0547: Expected VT, but got Ref
				//IL_222c: Expected Obj, but got Ref
				//IL_05b7: Expected F4, but got I4
				//IL_05d1: Expected VT, but got I4
				//IL_215b: Expected Obj, but got I
				//IL_2290: Expected Obj, but got Ref
				//IL_061b: Unknown result type (might be due to invalid IL or missing references)
				//IL_0620: Expected Obj, but got Unknown
				//IL_23e0: Unknown result type (might be due to invalid IL or missing references)
				//IL_23e5: Expected Obj, but got Unknown
				//IL_0665: Unknown result type (might be due to invalid IL or missing references)
				//IL_066a: Expected Obj, but got Unknown
				//IL_069a: Unknown result type (might be due to invalid IL or missing references)
				//IL_069f: Expected Obj, but got Unknown
				//IL_06b9: Expected Obj, but got I
				//IL_070a: Expected Obj, but got I
				//IL_071a: Unknown result type (might be due to invalid IL or missing references)
				//IL_071f: Expected Obj, but got Unknown
				//IL_073c: Expected VT, but got I
				//IL_0783: Expected Obj, but got I
				//IL_0799: Expected Obj, but got I
				//IL_07a9: Unknown result type (might be due to invalid IL or missing references)
				//IL_07ae: Expected Obj, but got Unknown
				//IL_07e8: Expected Obj, but got I
				//IL_07f8: Unknown result type (might be due to invalid IL or missing references)
				//IL_07fd: Expected Obj, but got Unknown
				//IL_081a: Expected Obj, but got I
				//IL_08b7: Expected Obj, but got I
				//IL_08c7: Unknown result type (might be due to invalid IL or missing references)
				//IL_08cc: Expected Obj, but got Unknown
				//IL_0927: Expected Obj, but got I
				//IL_0937: Unknown result type (might be due to invalid IL or missing references)
				//IL_093c: Expected Obj, but got Unknown
				//IL_09a5: Expected Obj, but got I
				//IL_09df: Expected Obj, but got I
				//IL_09ef: Unknown result type (might be due to invalid IL or missing references)
				//IL_09f4: Expected Obj, but got Unknown
				//IL_0a26: Expected Obj, but got I
				//IL_0a50: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a55: Expected Obj, but got Unknown
				//IL_0acb: Expected Obj, but got I
				//IL_0b05: Expected Obj, but got I
				//IL_0b15: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b1a: Expected Obj, but got Unknown
				//IL_0b4c: Expected Obj, but got I
				//IL_0b76: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b7b: Expected Obj, but got Unknown
				//IL_0bf1: Expected Obj, but got I
				//IL_0c2b: Expected Obj, but got I
				//IL_0c3b: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c40: Expected Obj, but got Unknown
				//IL_0c72: Expected Obj, but got I
				//IL_0c9c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ca1: Expected Obj, but got Unknown
				//IL_2442: Expected I, but got Obj
				//IL_2466: Expected I, but got Obj
				//IL_249c: Expected VT, but got Ref
				//IL_24af: Expected VT, but got Ref
				//IL_24d8: Expected VT, but got Ref
				//IL_0d69: Expected Obj, but got I
				//IL_0d79: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d7e: Expected Obj, but got Unknown
				//IL_0d8c: Expected VT, but got Ref
				//IL_0df6: Expected Obj, but got I
				//IL_0e06: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e0b: Expected Obj, but got Unknown
				//IL_0e94: Expected Obj, but got I
				//IL_0ecb: Expected Obj, but got I
				//IL_0edb: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ee0: Expected Obj, but got Unknown
				//IL_0eee: Expected VT, but got Ref
				//IL_0f2f: Expected Obj, but got I
				//IL_0f59: Unknown result type (might be due to invalid IL or missing references)
				//IL_0f5e: Expected Obj, but got Unknown
				//IL_0ff4: Expected Obj, but got I
				//IL_102b: Expected Obj, but got I
				//IL_103b: Unknown result type (might be due to invalid IL or missing references)
				//IL_1040: Expected Obj, but got Unknown
				//IL_104e: Expected VT, but got Ref
				//IL_108f: Expected Obj, but got I
				//IL_10b9: Unknown result type (might be due to invalid IL or missing references)
				//IL_10be: Expected Obj, but got Unknown
				//IL_1154: Expected Obj, but got I
				//IL_118b: Expected Obj, but got I
				//IL_119b: Unknown result type (might be due to invalid IL or missing references)
				//IL_11a0: Expected Obj, but got Unknown
				//IL_11ae: Expected VT, but got Ref
				//IL_11ef: Expected Obj, but got I
				//IL_1219: Unknown result type (might be due to invalid IL or missing references)
				//IL_121e: Expected Obj, but got Unknown
				//IL_12cc: Expected Obj, but got I
				//IL_12dc: Unknown result type (might be due to invalid IL or missing references)
				//IL_12e1: Expected Obj, but got Unknown
				//IL_1366: Expected Obj, but got I
				//IL_1390: Unknown result type (might be due to invalid IL or missing references)
				//IL_1395: Expected Obj, but got Unknown
				//IL_1427: Expected Obj, but got I
				//IL_1451: Unknown result type (might be due to invalid IL or missing references)
				//IL_1456: Expected Obj, but got Unknown
				//IL_14e8: Expected Obj, but got I
				//IL_1512: Unknown result type (might be due to invalid IL or missing references)
				//IL_1517: Expected Obj, but got Unknown
				//IL_15d3: Expected Obj, but got I
				//IL_15e3: Unknown result type (might be due to invalid IL or missing references)
				//IL_15e8: Expected Obj, but got Unknown
				//IL_166d: Expected Obj, but got I
				//IL_1697: Unknown result type (might be due to invalid IL or missing references)
				//IL_169c: Expected Obj, but got Unknown
				//IL_172e: Expected Obj, but got I
				//IL_1758: Unknown result type (might be due to invalid IL or missing references)
				//IL_175d: Expected Obj, but got Unknown
				//IL_17ef: Expected Obj, but got I
				//IL_1819: Unknown result type (might be due to invalid IL or missing references)
				//IL_181e: Expected Obj, but got Unknown
				//IL_24fa: Expected I, but got Obj
				//IL_2519: Expected I, but got Obj
				//IL_257c: Expected VT, but got Ref
				//IL_258a: Expected F4, but got VT
				//IL_2585: Expected native int or pointer, but got VT
				//IL_259f: Expected F4, but got I
				//IL_259a: Expected native int or pointer, but got VT
				//IL_25c3: Expected VT, but got Ref
				//IL_25c3: Expected VT, but got Ref
				//IL_18eb: Expected Obj, but got I
				//IL_18fb: Unknown result type (might be due to invalid IL or missing references)
				//IL_1900: Expected Obj, but got Unknown
				//IL_190e: Expected VT, but got Ref
				//IL_1978: Expected Obj, but got I
				//IL_1988: Unknown result type (might be due to invalid IL or missing references)
				//IL_198d: Expected Obj, but got Unknown
				//IL_1a16: Expected Obj, but got I
				//IL_1a4d: Expected Obj, but got I
				//IL_1a5d: Unknown result type (might be due to invalid IL or missing references)
				//IL_1a62: Expected Obj, but got Unknown
				//IL_1a70: Expected VT, but got Ref
				//IL_1ab1: Expected Obj, but got I
				//IL_1adb: Unknown result type (might be due to invalid IL or missing references)
				//IL_1ae0: Expected Obj, but got Unknown
				//IL_1b76: Expected Obj, but got I
				//IL_1bad: Expected Obj, but got I
				//IL_1bbd: Unknown result type (might be due to invalid IL or missing references)
				//IL_1bc2: Expected Obj, but got Unknown
				//IL_1bd0: Expected VT, but got Ref
				//IL_1c11: Expected Obj, but got I
				//IL_1c3b: Unknown result type (might be due to invalid IL or missing references)
				//IL_1c40: Expected Obj, but got Unknown
				//IL_1cd6: Expected Obj, but got I
				//IL_1d0d: Expected Obj, but got I
				//IL_1d1d: Unknown result type (might be due to invalid IL or missing references)
				//IL_1d22: Expected Obj, but got Unknown
				//IL_1d30: Expected VT, but got Ref
				//IL_1d71: Expected Obj, but got I
				//IL_1d9b: Unknown result type (might be due to invalid IL or missing references)
				//IL_1da0: Expected Obj, but got Unknown
				//IL_1e4e: Expected Obj, but got I
				//IL_1e5e: Unknown result type (might be due to invalid IL or missing references)
				//IL_1e63: Expected Obj, but got Unknown
				//IL_1ee8: Expected Obj, but got I
				//IL_1f12: Unknown result type (might be due to invalid IL or missing references)
				//IL_1f17: Expected Obj, but got Unknown
				//IL_1fa9: Expected Obj, but got I
				//IL_1fd3: Unknown result type (might be due to invalid IL or missing references)
				//IL_1fd8: Expected Obj, but got Unknown
				//IL_206a: Expected Obj, but got I
				//IL_2094: Unknown result type (might be due to invalid IL or missing references)
				//IL_2099: Expected Obj, but got Unknown
				//IL_20fe: Expected VT, but got F4
				//IL_2107: Expected Obj, but got I4
				object obj = default;
				Vector3 vector = (Vector3)(&obj);
				VertexShakeB vertexShakeB = _003C_003E4__this;
				_ = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj2 = _003C_003E1__state - 1;
					if (!flag && (nint)obj2 != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
				}
				else
				{
					_003C_003E1__state = -1;
					TMP_Text textComponent = vertexShakeB.m_TextComponent;
					textComponent.ForceMeshUpdate();
					TMP_TextInfo textInfo = vertexShakeB.m_TextComponent.textInfo;
					_003CtextInfo_003E5__2 = textInfo;
					Vector3[][] array = new Vector3[0][];
					_003CcopyOfVertices_003E5__3 = array;
					vertexShakeB.hasTextChanged = true;
				}
				bool flag2 = default;
				if (vertexShakeB.hasTextChanged)
				{
					Vector3[][] array2 = _003CcopyOfVertices_003E5__3;
					TMP_TextInfo tMP_TextInfo = _003CtextInfo_003E5__2;
					TMP_MeshInfo[] meshInfo = tMP_TextInfo.meshInfo;
					if (array2.Length < meshInfo.Length)
					{
						TMP_TextInfo tMP_TextInfo2 = _003CtextInfo_003E5__2;
						TMP_MeshInfo[] meshInfo2 = tMP_TextInfo2.meshInfo;
						Vector3[][] array3 = new Vector3[meshInfo2.Length][];
						_003CcopyOfVertices_003E5__3 = array3;
					}
					TMP_TextInfo tMP_TextInfo3 = _003CtextInfo_003E5__2;
					flag2 = false;
					bool flag3 = false;
					while (true)
					{
						TMP_MeshInfo[] meshInfo3 = tMP_TextInfo3.meshInfo;
						if ((flag3 ? 1 : 0) >= meshInfo3.Length)
						{
							break;
						}
						TMP_TextInfo tMP_TextInfo4 = _003CtextInfo_003E5__2;
						TMP_MeshInfo[] meshInfo4 = tMP_TextInfo4.meshInfo;
						if ((flag2 ? 1 : 0) < meshInfo4.Length)
						{
							object obj3 = (flag2 ? 1 : 0) * 4;
							object obj4 = flag2 + obj3;
							object obj5 = obj4 + obj4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v496 @ rdx_v87 (TMPro.TMP_MeshInfo[])+30+v648 @ rcx_v106*8]");
							TMP_MeshInfo tMP_MeshInfo = (TMP_MeshInfo)0;
							Vector3[][] array4 = _003CcopyOfVertices_003E5__3;
							Vector3[] array5 = new Vector3[(object)tMP_MeshInfo.normals];
							if ((flag2 ? 1 : 0) < array4.Length)
							{
								array4[flag2 ? 1u : 0u] = array5;
								tMP_TextInfo3 = _003CtextInfo_003E5__2;
								flag2 = (byte)((flag2 ? 1u : 0u) + 1u) != 0;
								bool flag4 = _003CtextInfo_003E5__2 != null;
								flag3 = flag2;
								if (flag4)
								{
									continue;
								}
								goto IL_2333;
							}
						}
						goto IL_2396;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (UnityEngine.Vector3)+228]");
					vertexShakeB = (VertexShakeB)0;
					vertexShakeB.hasTextChanged = false;
				}
				TMP_TextInfo tMP_TextInfo5 = _003CtextInfo_003E5__2;
				if (tMP_TextInfo5.characterCount != 0)
				{
					_ = tMP_TextInfo5.lineCount;
					_ = 0;
					if (tMP_TextInfo5.lineCount > 0)
					{
						float num = 0f;
						float num2 = 0f;
						float num3 = 0f;
						Matrix4x4 matrix4x = (Matrix4x4)0;
						bool flag5 = false;
						Vector3[] array6 = default;
						float num12 = default;
						Vector3 vector3 = default;
						Vector3 vector8 = default;
						while (true)
						{
							TMP_TextInfo tMP_TextInfo6 = _003CtextInfo_003E5__2;
							TMP_LineInfo[] lineInfo = tMP_TextInfo6.lineInfo;
							if ((flag5 ? 1 : 0) >= lineInfo.Length)
							{
								break;
							}
							object obj6 = (flag5 ? 1 : 0) * 2;
							object obj7 = flag5 + obj6;
							TMP_TextInfo tMP_TextInfo7 = _003CtextInfo_003E5__2;
							object obj8 = obj7 << 5;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2783 @ rcx_v22+38+v502 @ rdx_v18 (TMPro.TMP_LineInfo[])]");
							object obj9 = 0;
							TMP_LineInfo[] lineInfo2 = tMP_TextInfo7.lineInfo;
							object obj10 = (flag5 ? 1 : 0) * 2;
							object obj11 = flag5 + obj10;
							TMP_TextInfo tMP_TextInfo8 = _003CtextInfo_003E5__2;
							object obj12 = obj11 << 5;
							TMP_CharacterInfo[] characterInfo = tMP_TextInfo8.characterInfo;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2783 @ rcx_v22+38+v502 @ rdx_v18 (TMPro.TMP_LineInfo[])]");
							if ((nint)0 >= (nint)characterInfo.Length)
							{
								break;
							}
							TMP_CharacterInfo[] characterInfo2 = tMP_TextInfo8.characterInfo;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2783 @ rcx_v22+38+v502 @ rdx_v18 (TMPro.TMP_LineInfo[])]");
							object obj13 = (nint)0 * (nint)376;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v653 @ rcx_v24+40+v2784 @ rdx_v19 (TMPro.TMP_LineInfo[])]");
							if ((nint)0 >= (nint)characterInfo2.Length)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v653 @ rcx_v24+40+v2784 @ rdx_v19 (TMPro.TMP_LineInfo[])]");
							object obj14 = (nint)0 * (nint)376;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2790 @ rcx_v25+128+v1728 @ r8_v14 (TMPro.TMP_CharacterInfo[])]");
							nint num4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2879 @ r9_v12+11C+v503 @ rdx_v20 (TMPro.TMP_CharacterInfo[])]");
							object obj15 = num4 + 0;
							float num5 = (float)obj15 * 0.5f;
							float num6 = UnityEngine.Random.Range(-0.25f, 0.25f);
							float num7 = num6 * ((float)Math.PI / 180f);
							Vector3 euler = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj, 128));
							_ = Quaternion.Euler(euler).x;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2783 @ rcx_v22+38+v502 @ rdx_v18 (TMPro.TMP_LineInfo[])]");
							nint num8 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v653 @ rcx_v24+40+v2784 @ rdx_v19 (TMPro.TMP_LineInfo[])]");
							bool flag6 = num8 > 0;
							float num9 = num;
							float num10 = num2;
							float num11 = num3;
							array6 = array6;
							num12 = num12;
							float num13 = 0f;
							VertexShakeB vertexShakeB2 = vertexShakeB;
							bool flag7 = flag2;
							Vector3 vector2 = (Vector3)0;
							if (!flag6)
							{
								while (true)
								{
									TMP_TextInfo tMP_TextInfo9 = _003CtextInfo_003E5__2;
									TMP_CharacterInfo[] characterInfo3 = tMP_TextInfo9.characterInfo;
									if ((nint)obj9 >= characterInfo3.Length)
									{
										break;
									}
									object obj16 = obj9 * 376;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2921 @ rcx_v28+190+v505 @ rdx_v24 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 != 0)
									{
										TMP_TextInfo tMP_TextInfo10 = _003CtextInfo_003E5__2;
										TMP_CharacterInfo[] characterInfo4 = tMP_TextInfo10.characterInfo;
										object obj17 = obj9 * 376;
										TMP_TextInfo tMP_TextInfo11 = _003CtextInfo_003E5__2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										flag7 = false;
										TMP_CharacterInfo[] characterInfo5 = tMP_TextInfo11.characterInfo;
										object obj18 = obj9 * 376;
										TMP_TextInfo tMP_TextInfo12 = _003CtextInfo_003E5__2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										vertexShakeB2 = (VertexShakeB)0;
										TMP_MeshInfo[] meshInfo5 = tMP_TextInfo12.meshInfo;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)meshInfo5.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										object obj19 = (nint)0 * (nint)4;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										object obj20 = 0 + obj19;
										object obj21 = obj20 + obj20;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v506 @ rdx_v28 (TMPro.TMP_MeshInfo[])+30+v656 @ rcx_v33*8]");
										TMP_MeshInfo tMP_MeshInfo2 = (TMP_MeshInfo)0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if (0 >= (nint)tMP_MeshInfo2.normals)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj22 = (nint)0 + (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj23 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj24 = 0 + obj23;
										Vector3[] normals = tMP_MeshInfo2.normals;
										if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj22) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals))
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj25 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj26 = 0 + obj25;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v507 @ rdx_v29 (TMPro.TMP_MeshInfo)+40+v657 @ rcx_v34*4]");
										nint num14 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v507 @ rdx_v29 (TMPro.TMP_MeshInfo)+28+v1729 @ r8_v19*4]");
										object obj27 = num14 + 0;
										float num15 = (float)obj27 * 0.5f;
										Vector3[][] array7 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array7.Length)
										{
											break;
										}
										Vector3[] array8 = array7[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if (0 >= (nint)tMP_MeshInfo2.normals)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj28 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj29 = 0 + obj28;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v507 @ rdx_v29 (TMPro.TMP_MeshInfo)+28+v658 @ rcx_v35*4]");
										float num16 = 0f - num15;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array8.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj30 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj31 = 0 + obj30;
										Vector3[][] array9 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array9.Length)
										{
											break;
										}
										Vector3[] array10 = array9[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj32 = (nint)0 + (nint)1;
										Vector3[] normals2 = tMP_MeshInfo2.normals;
										if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj32) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals2))
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj33 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj34 = 0 + obj33;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v507 @ rdx_v29 (TMPro.TMP_MeshInfo)+34+v660 @ rcx_v37*4]");
										float num17 = 0f - num15;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj35 = (nint)0 + (nint)1;
										if ((nint)obj35 >= array10.Length)
										{
											break;
										}
										object obj36 = obj35 * 2;
										object obj37 = obj35 + obj36;
										Vector3[][] array11 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array11.Length)
										{
											break;
										}
										Vector3[] array12 = array11[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj38 = (nint)0 + (nint)2;
										Vector3[] normals3 = tMP_MeshInfo2.normals;
										if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj38) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals3))
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj39 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj40 = 0 + obj39;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v507 @ rdx_v29 (TMPro.TMP_MeshInfo)+40+v662 @ rcx_v39*4]");
										float num18 = 0f - num15;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj41 = (nint)0 + (nint)2;
										if ((nint)obj41 >= array12.Length)
										{
											break;
										}
										object obj42 = obj41 * 2;
										object obj43 = obj41 + obj42;
										Vector3[][] array13 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array13.Length)
										{
											break;
										}
										Vector3[] array14 = array13[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj44 = (nint)0 + (nint)3;
										Vector3[] normals4 = tMP_MeshInfo2.normals;
										if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj44) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals4))
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj45 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj46 = 0 + obj45;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v507 @ rdx_v29 (TMPro.TMP_MeshInfo)+4C+v664 @ rcx_v41*4]");
										float num19 = 0f - num15;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj47 = (nint)0 + (nint)3;
										if ((nint)obj47 >= array14.Length)
										{
											break;
										}
										object obj48 = obj47 * 2;
										object obj49 = obj47 + obj48;
										float num20 = UnityEngine.Random.Range(0.95f, 1.05f);
										nint num21 = (nint)typeof(Vector3);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3048 @ rax_v47 (Il2CppClass<UnityEngine.Vector3>)+B8]");
										nint num22 = 0;
										nint num23 = (nint)typeof(Vector3);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3074 @ rax_v51 (Il2CppClass<UnityEngine.Vector3>)+B8]");
										nint num24 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3075 @ rcx_v48 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
										float num25 = 0f * num20;
										Vector3 s = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj, 112));
										Vector3 pos = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj, 96));
										_ = Vector3.one;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3049 @ rcx_v44 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
										_ = 0;
										Matrix4x4 matrix4x2 = Matrix4x4.TRS(pos, (Quaternion)(&vector3), s);
										Vector3[][] array15 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array15.Length)
										{
											break;
										}
										Vector3[][] array16 = _003CcopyOfVertices_003E5__3;
										Vector3[] array17 = array15[flag7 ? 1u : 0u];
										Vector3[] array18 = array16[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array18.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj50 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj51 = 0 + obj50;
										Vector3 point = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj, 80));
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v509 @ rdx_v34 (UnityEngine.Vector3[])+20+v3094 @ rax_v53*4]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v509 @ rdx_v34 (UnityEngine.Vector3[])+28+v3094 @ rax_v53*4]");
										_ = 0;
										Vector3 vector4 = matrix4x.MultiplyPoint3x4(point);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array17.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj52 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj53 = 0 + obj52;
										_ = vector4.x;
										_ = vector4.z;
										Vector3[][] array19 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array19.Length)
										{
											break;
										}
										Vector3[] array20 = array19[flag7 ? 1u : 0u];
										Vector3[] array21 = array19[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj54 = (nint)0 + (nint)1;
										if ((nint)obj54 >= array20.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj55 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj56 = 0 + obj55;
										Vector3 point2 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj, 64));
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v511 @ rdx_v37 (UnityEngine.Vector3[])+2C+v3097 @ rax_v58*4]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v511 @ rdx_v37 (UnityEngine.Vector3[])+34+v3097 @ rax_v58*4]");
										_ = 0;
										Vector3 vector5 = matrix4x.MultiplyPoint3x4(point2);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj57 = (nint)0 + (nint)1;
										if ((nint)obj57 >= array21.Length)
										{
											break;
										}
										object obj58 = obj57 * 2;
										object obj59 = obj57 + obj58;
										_ = vector5.x;
										_ = vector5.z;
										Vector3[][] array22 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array22.Length)
										{
											break;
										}
										Vector3[] array23 = array22[flag7 ? 1u : 0u];
										Vector3[] array24 = array22[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj60 = (nint)0 + (nint)2;
										if ((nint)obj60 >= array23.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj61 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj62 = 0 + obj61;
										Vector3 point3 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj, 48));
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v513 @ rdx_v39 (UnityEngine.Vector3[])+38+v3102 @ rax_v63*4]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v513 @ rdx_v39 (UnityEngine.Vector3[])+40+v3102 @ rax_v63*4]");
										_ = 0;
										Vector3 vector6 = matrix4x.MultiplyPoint3x4(point3);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj63 = (nint)0 + (nint)2;
										if ((nint)obj63 >= array24.Length)
										{
											break;
										}
										object obj64 = obj63 * 2;
										object obj65 = obj63 + obj64;
										_ = vector6.x;
										_ = vector6.z;
										Vector3[][] array25 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array25.Length)
										{
											break;
										}
										Vector3[] array26 = array25[flag7 ? 1u : 0u];
										Vector3[] array27 = array25[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj66 = (nint)0 + (nint)3;
										if ((nint)obj66 >= array26.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj67 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj68 = 0 + obj67;
										Vector3 point4 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj, 32));
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v515 @ rdx_v41 (UnityEngine.Vector3[])+44+v3107 @ rax_v68*4]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v515 @ rdx_v41 (UnityEngine.Vector3[])+4C+v3107 @ rax_v68*4]");
										_ = 0;
										Vector3 vector7 = matrix4x.MultiplyPoint3x4(point4);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj69 = (nint)0 + (nint)3;
										if ((nint)obj69 >= array27.Length)
										{
											break;
										}
										object obj70 = obj69 * 2;
										object obj71 = obj69 + obj70;
										_ = vector7.x;
										_ = vector7.z;
										Vector3[][] array28 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array28.Length)
										{
											break;
										}
										Vector3[] array29 = array28[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array29.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj72 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj73 = 0 + obj72;
										float num26 = num15;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v517 @ rdx_v44 (UnityEngine.Vector3[])+28+v671 @ rcx_v64*4]");
										float num27 = num26 + 0f;
										Vector3[][] array30 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array30.Length)
										{
											break;
										}
										Vector3[] array31 = array30[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj74 = (nint)0 + (nint)1;
										if ((nint)obj74 >= array31.Length)
										{
											break;
										}
										object obj75 = obj74 * 2;
										object obj76 = obj74 + obj75;
										float num28 = num15;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v519 @ rdx_v46 (UnityEngine.Vector3[])+28+v672 @ rcx_v65*4]");
										float num29 = num28 + 0f;
										Vector3[][] array32 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array32.Length)
										{
											break;
										}
										Vector3[] array33 = array32[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj77 = (nint)0 + (nint)2;
										if ((nint)obj77 >= array33.Length)
										{
											break;
										}
										object obj78 = obj77 * 2;
										object obj79 = obj77 + obj78;
										float num30 = num15;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v521 @ rdx_v48 (UnityEngine.Vector3[])+28+v673 @ rcx_v66*4]");
										float num31 = num30 + 0f;
										Vector3[][] array34 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array34.Length)
										{
											break;
										}
										Vector3[] array35 = array34[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj80 = (nint)0 + (nint)3;
										if ((nint)obj80 >= array35.Length)
										{
											break;
										}
										object obj81 = obj80 * 2;
										object obj82 = obj80 + obj81;
										float num32 = num15;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v523 @ rdx_v50 (UnityEngine.Vector3[])+28+v674 @ rcx_v67*4]");
										num12 = num32 + 0f;
										Vector3[][] array36 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array36.Length)
										{
											break;
										}
										Vector3[] array37 = array36[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array37.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj83 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj84 = 0 + obj83;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v525 @ rdx_v52 (UnityEngine.Vector3[])+28+v675 @ rcx_v68*4]");
										float num33 = 0f - num5;
										Vector3[][] array38 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array38.Length)
										{
											break;
										}
										Vector3[] array39 = array38[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj85 = (nint)0 + (nint)1;
										if ((nint)obj85 >= array39.Length)
										{
											break;
										}
										object obj86 = obj85 * 2;
										object obj87 = obj85 + obj86;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v527 @ rdx_v54 (UnityEngine.Vector3[])+28+v676 @ rcx_v69*4]");
										float num34 = 0f - num5;
										Vector3[][] array40 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array40.Length)
										{
											break;
										}
										Vector3[] array41 = array40[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj88 = (nint)0 + (nint)2;
										if ((nint)obj88 >= array41.Length)
										{
											break;
										}
										object obj89 = obj88 * 2;
										object obj90 = obj88 + obj89;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v529 @ rdx_v56 (UnityEngine.Vector3[])+28+v677 @ rcx_v70*4]");
										float num35 = 0f - num5;
										Vector3[][] array42 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array42.Length)
										{
											break;
										}
										Vector3[] array43 = array42[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj91 = (nint)0 + (nint)3;
										if ((nint)obj91 >= array43.Length)
										{
											break;
										}
										object obj92 = obj91 * 2;
										object obj93 = obj91 + obj92;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v531 @ rdx_v58 (UnityEngine.Vector3[])+28+v3176 @ rcx_v71*4]");
										float num36 = 0f - num5;
										nint num37 = (nint)typeof(Vector3);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3206 @ rdx_v59 (Il2CppClass<UnityEngine.Vector3>)+B8]");
										nint num38 = 0;
										nint num39 = (nint)typeof(Vector3);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3221 @ rdx_v60 (Il2CppClass<UnityEngine.Vector3>)+B8]");
										nint num40 = 0;
										Vector3 s2 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj, 16));
										((Vector3*)(nint)vector)->x = (float)Vector3.one;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3207 @ rax_v79 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
										((Vector3*)(nint)vector)->z = 0f;
										_ = Vector3.one;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3225 @ rax_v81 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
										_ = 0;
										Matrix4x4 matrix4x3 = Matrix4x4.TRS((Vector3)(&obj), (Quaternion)(&vector8), s2);
										Vector3[][] array44 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array44.Length)
										{
											break;
										}
										Vector3[][] array45 = _003CcopyOfVertices_003E5__3;
										Vector3[] array46 = array44[flag7 ? 1u : 0u];
										Vector3[] array47 = array45[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array47.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj94 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj95 = 0 + obj94;
										Vector3 point5 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj, 16));
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v533 @ rdx_v62 (UnityEngine.Vector3[])+20+v3232 @ rax_v84*4]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v533 @ rdx_v62 (UnityEngine.Vector3[])+28+v3232 @ rax_v84*4]");
										_ = 0;
										Vector3 vector9 = matrix4x.MultiplyPoint3x4(point5);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array46.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj96 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj97 = 0 + obj96;
										_ = vector9.x;
										_ = vector9.z;
										Vector3[][] array48 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array48.Length)
										{
											break;
										}
										Vector3[] array49 = array48[flag7 ? 1u : 0u];
										Vector3[] array50 = array48[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj98 = (nint)0 + (nint)1;
										if ((nint)obj98 >= array49.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj99 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj100 = 0 + obj99;
										Vector3 point6 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj, 32));
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v535 @ rdx_v65 (UnityEngine.Vector3[])+2C+v3235 @ rax_v89*4]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v535 @ rdx_v65 (UnityEngine.Vector3[])+34+v3235 @ rax_v89*4]");
										_ = 0;
										Vector3 vector10 = matrix4x.MultiplyPoint3x4(point6);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj101 = (nint)0 + (nint)1;
										if ((nint)obj101 >= array50.Length)
										{
											break;
										}
										object obj102 = obj101 * 2;
										object obj103 = obj101 + obj102;
										_ = vector10.x;
										_ = vector10.z;
										Vector3[][] array51 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array51.Length)
										{
											break;
										}
										Vector3[] array52 = array51[flag7 ? 1u : 0u];
										Vector3[] array53 = array51[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj104 = (nint)0 + (nint)2;
										if ((nint)obj104 >= array52.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj105 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj106 = 0 + obj105;
										Vector3 point7 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj, 48));
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v537 @ rdx_v67 (UnityEngine.Vector3[])+38+v3240 @ rax_v94*4]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v537 @ rdx_v67 (UnityEngine.Vector3[])+40+v3240 @ rax_v94*4]");
										_ = 0;
										Vector3 vector11 = matrix4x.MultiplyPoint3x4(point7);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj107 = (nint)0 + (nint)2;
										if ((nint)obj107 >= array53.Length)
										{
											break;
										}
										object obj108 = obj107 * 2;
										object obj109 = obj107 + obj108;
										_ = vector11.x;
										_ = vector11.z;
										Vector3[][] array54 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array54.Length)
										{
											break;
										}
										Vector3[] array55 = array54[flag7 ? 1u : 0u];
										array6 = array54[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj110 = (nint)0 + (nint)3;
										if ((nint)obj110 >= array55.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj111 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj112 = 0 + obj111;
										vector2 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj, 64));
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v539 @ rdx_v69 (UnityEngine.Vector3[])+44+v3245 @ rax_v99*4]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v539 @ rdx_v69 (UnityEngine.Vector3[])+4C+v3245 @ rax_v99*4]");
										_ = 0;
										Vector3 vector12 = matrix4x.MultiplyPoint3x4(vector2);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj113 = (nint)0 + (nint)3;
										if ((nint)obj113 >= array6.Length)
										{
											break;
										}
										object obj114 = obj113 * 2;
										object obj115 = obj113 + obj114;
										_ = vector12.x;
										_ = vector12.z;
										Vector3[][] array56 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array56.Length)
										{
											break;
										}
										Vector3[] array57 = array56[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array57.Length)
										{
											break;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj116 = (nint)0 * (nint)2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj117 = 0 + obj116;
										float num41 = num5;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v541 @ rdx_v72 (UnityEngine.Vector3[])+28+v684 @ rcx_v90*4]");
										float num42 = num41 + 0f;
										Vector3[][] array58 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array58.Length)
										{
											break;
										}
										Vector3[] array59 = array58[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj118 = (nint)0 + (nint)1;
										if ((nint)obj118 >= array59.Length)
										{
											break;
										}
										object obj119 = obj118 * 2;
										object obj120 = obj118 + obj119;
										float num43 = num5;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v543 @ rdx_v74 (UnityEngine.Vector3[])+28+v685 @ rcx_v91*4]");
										float num44 = num43 + 0f;
										Vector3[][] array60 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array60.Length)
										{
											break;
										}
										Vector3[] array61 = array60[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj121 = (nint)0 + (nint)2;
										if ((nint)obj121 >= array61.Length)
										{
											break;
										}
										object obj122 = obj121 * 2;
										object obj123 = obj121 + obj122;
										float num45 = num5;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v545 @ rdx_v76 (UnityEngine.Vector3[])+28+v686 @ rcx_v92*4]");
										float num46 = num45 + 0f;
										Vector3[][] array62 = _003CcopyOfVertices_003E5__3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2935 @ rcx_v30+50+v2933 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
										if ((nint)0 >= (nint)array62.Length)
										{
											break;
										}
										Vector3[] array63 = array62[flag7 ? 1u : 0u];
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rcx_v31+64+v2937 @ rdx_v27 (TMPro.TMP_CharacterInfo[])]");
										object obj124 = (nint)0 + (nint)3;
										if ((nint)obj124 >= array63.Length)
										{
											break;
										}
										object obj125 = obj124 * 2;
										object obj126 = obj124 + obj125;
										float num47 = num5;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v547 @ rdx_v78 (UnityEngine.Vector3[])+28+v2949 @ rcx_v93*4]");
										num13 = num47 + 0f;
										num9 = matrix4x3.m03;
										num10 = matrix4x3.m02;
										num11 = matrix4x3.m01;
										matrix4x = (Matrix4x4)matrix4x3.m00;
										obj13 = 0;
									}
									obj9++;
									object obj127 = obj9;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v653 @ rcx_v24+40+v2784 @ rdx_v19 (TMPro.TMP_LineInfo[])]");
									bool flag8 = (nint)obj127 <= 0;
									num = num9;
									num2 = num10;
									num3 = num11;
									vertexShakeB = vertexShakeB2;
									flag2 = flag7;
									if (flag8)
									{
										continue;
									}
									goto IL_210c;
								}
								break;
							}
							goto IL_210c;
							IL_210c:
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (UnityEngine.Vector3)+210]");
							flag5 = (byte)((nuint)0u + (nuint)1u) != 0;
							bool flag9 = flag5;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (UnityEngine.Vector3)+220]");
							if ((nint)(flag9 ? 1 : 0) < (nint)0)
							{
								continue;
							}
							goto IL_214b;
						}
						goto IL_2396;
					}
					goto IL_23b6;
				}
				WaitForSeconds waitForSeconds = new WaitForSeconds(0.25f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				goto IL_252d;
				IL_2396:
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (byte)(int)ex != 0;
				IL_252d:
				return true;
				IL_214b:
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1 (UnityEngine.Vector3)+228]");
				vertexShakeB = (VertexShakeB)0;
				goto IL_23b6;
				IL_2333:
				throw new NullReferenceException();
				IL_23b6:
				TMP_TextInfo tMP_TextInfo13 = _003CtextInfo_003E5__2;
				bool flag10 = false;
				bool flag11 = false;
				while (true)
				{
					TMP_MeshInfo[] meshInfo6 = tMP_TextInfo13.meshInfo;
					if ((flag11 ? 1 : 0) >= meshInfo6.Length)
					{
						break;
					}
					TMP_TextInfo tMP_TextInfo14 = _003CtextInfo_003E5__2;
					TMP_MeshInfo[] meshInfo7 = tMP_TextInfo14.meshInfo;
					if ((flag10 ? 1 : 0) < meshInfo7.Length)
					{
						Vector3[][] array64 = _003CcopyOfVertices_003E5__3;
						if ((flag10 ? 1 : 0) < array64.Length)
						{
							((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref meshInfo7[flag10 ? 1u : 0u])).vertices = array64[flag10 ? 1u : 0u];
							TMP_TextInfo tMP_TextInfo15 = _003CtextInfo_003E5__2;
							TMP_MeshInfo[] meshInfo8 = tMP_TextInfo15.meshInfo;
							if ((flag10 ? 1 : 0) < meshInfo8.Length)
							{
								vertexShakeB.m_TextComponent.UpdateGeometry((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref meshInfo8[flag10 ? 1u : 0u]), flag10 ? 1 : 0);
								tMP_TextInfo13 = _003CtextInfo_003E5__2;
								flag10 = (byte)((flag10 ? 1u : 0u) + 1u) != 0;
								bool flag12 = _003CtextInfo_003E5__2 != null;
								flag11 = flag10;
								if (flag12)
								{
									continue;
								}
								goto IL_2333;
							}
						}
					}
					goto IL_2396;
				}
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(0.1f);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 2;
				goto IL_252d;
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

		public float AngleMultiplier = 1f;

		public float SpeedMultiplier = 1f;

		public float CurveScale = 1f;

		private TMP_Text m_TextComponent;

		private bool hasTextChanged;

		private void Awake()
		{
			TMP_Text component = GetComponent<TMP_Text>();
			m_TextComponent = component;
		}

		private void OnEnable()
		{
			Action<UnityEngine.Object> rhs = ON_TEXT_CHANGED;
			TMPro_EventManager.TEXT_CHANGED_EVENT.Add(rhs);
		}

		private void OnDisable()
		{
			Action<UnityEngine.Object> rhs = ON_TEXT_CHANGED;
			TMPro_EventManager.TEXT_CHANGED_EVENT.Remove(rhs);
		}

		private void Start()
		{
			_003CAnimateVertexColors_003Ed__10 obj = new _003CAnimateVertexColors_003Ed__10(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		private void ON_TEXT_CHANGED(UnityEngine.Object obj)
		{
			if ((bool)m_TextComponent)
			{
				hasTextChanged = true;
			}
		}

		[IteratorStateMachine(typeof(_003CAnimateVertexColors_003Ed__10))]
		private IEnumerator AnimateVertexColors()
		{
			_003CAnimateVertexColors_003Ed__10 obj = new _003CAnimateVertexColors_003Ed__10(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}
	}
}
