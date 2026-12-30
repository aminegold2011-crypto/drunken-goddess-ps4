using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class VertexShakeA : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CAnimateVertexColors_003Ed__11 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public VertexShakeA _003C_003E4__this;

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
			public _003CAnimateVertexColors_003Ed__11(int _003C_003E1__state)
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
				//IL_007e: Expected I4, but got I8
				//IL_001d: Expected Obj, but got I4
				//IL_0065: Expected I4, but got I8
				//IL_1819: Expected I4, but got Obj
				//IL_039b: Expected Obj, but got I4
				//IL_03a3: Unknown result type (might be due to invalid IL or missing references)
				//IL_03a8: Expected Obj, but got Unknown
				//IL_03dd: Expected Obj, but got I
				//IL_03eb: Expected Obj, but got I4
				//IL_03f3: Unknown result type (might be due to invalid IL or missing references)
				//IL_03f8: Expected Obj, but got Unknown
				//IL_0420: Expected Obj, but got I
				//IL_048b: Expected Obj, but got I
				//IL_0219: Expected Obj, but got I4
				//IL_0221: Unknown result type (might be due to invalid IL or missing references)
				//IL_0226: Expected Obj, but got Unknown
				//IL_0243: Expected VT, but got I
				//IL_04cb: Expected Obj, but got I
				//IL_04e8: Expected Obj, but got I
				//IL_0535: Expected VT, but got Ref
				//IL_1690: Expected Obj, but got Ref
				//IL_0565: Expected F4, but got I4
				//IL_056f: Expected VT, but got I4
				//IL_16f4: Expected Obj, but got Ref
				//IL_0618: Unknown result type (might be due to invalid IL or missing references)
				//IL_061d: Expected Obj, but got Unknown
				//IL_1834: Unknown result type (might be due to invalid IL or missing references)
				//IL_1839: Expected Obj, but got Unknown
				//IL_0662: Unknown result type (might be due to invalid IL or missing references)
				//IL_0667: Expected Obj, but got Unknown
				//IL_0681: Expected Obj, but got I
				//IL_0697: Unknown result type (might be due to invalid IL or missing references)
				//IL_069c: Expected Obj, but got Unknown
				//IL_06b6: Expected Obj, but got I
				//IL_0750: Expected Obj, but got I
				//IL_0760: Unknown result type (might be due to invalid IL or missing references)
				//IL_0765: Expected Obj, but got Unknown
				//IL_0782: Expected VT, but got I
				//IL_07c9: Expected Obj, but got I
				//IL_07d9: Unknown result type (might be due to invalid IL or missing references)
				//IL_07de: Expected Obj, but got Unknown
				//IL_0839: Expected Obj, but got I
				//IL_0849: Unknown result type (might be due to invalid IL or missing references)
				//IL_084e: Expected Obj, but got Unknown
				//IL_08b7: Expected Obj, but got I
				//IL_08f1: Expected Obj, but got I
				//IL_0901: Unknown result type (might be due to invalid IL or missing references)
				//IL_0906: Expected Obj, but got Unknown
				//IL_0938: Expected Obj, but got I
				//IL_0962: Unknown result type (might be due to invalid IL or missing references)
				//IL_0967: Expected Obj, but got Unknown
				//IL_09dd: Expected Obj, but got I
				//IL_0a17: Expected Obj, but got I
				//IL_0a27: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a2c: Expected Obj, but got Unknown
				//IL_0a5e: Expected Obj, but got I
				//IL_0a88: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a8d: Expected Obj, but got Unknown
				//IL_0b03: Expected Obj, but got I
				//IL_0b3d: Expected Obj, but got I
				//IL_0b4d: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b52: Expected Obj, but got Unknown
				//IL_0b84: Expected Obj, but got I
				//IL_0bae: Unknown result type (might be due to invalid IL or missing references)
				//IL_0bb3: Expected Obj, but got Unknown
				//IL_18b6: Expected I, but got Obj
				//IL_18dd: Expected I, but got Obj
				//IL_1947: Expected VT, but got Ref
				//IL_1947: Expected VT, but got Ref
				//IL_1947: Expected VT, but got Ref
				//IL_0cc3: Expected Obj, but got I
				//IL_0cd3: Unknown result type (might be due to invalid IL or missing references)
				//IL_0cd8: Expected Obj, but got Unknown
				//IL_0ce6: Expected VT, but got Ref
				//IL_0cf3: Expected VT, but got Ref
				//IL_0cf3: Expected Ref, but got VT
				//IL_0d36: Expected Obj, but got I
				//IL_0d46: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d4b: Expected Obj, but got Unknown
				//IL_0dc3: Expected Obj, but got I
				//IL_0dfa: Expected Obj, but got I
				//IL_0e0a: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e0f: Expected Obj, but got Unknown
				//IL_0e1d: Expected VT, but got Ref
				//IL_0e2b: Expected VT, but got Ref
				//IL_0e52: Expected Ref, but got VT
				//IL_0e6c: Expected Obj, but got I
				//IL_0e96: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e9b: Expected Obj, but got Unknown
				//IL_0f20: Expected Obj, but got I
				//IL_0f57: Expected Obj, but got I
				//IL_0f67: Unknown result type (might be due to invalid IL or missing references)
				//IL_0f6c: Expected Obj, but got Unknown
				//IL_0f7a: Expected VT, but got Ref
				//IL_0f88: Expected VT, but got Ref
				//IL_0faf: Expected Ref, but got VT
				//IL_0fc9: Expected Obj, but got I
				//IL_0ff3: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ff8: Expected Obj, but got Unknown
				//IL_107d: Expected Obj, but got I
				//IL_10b4: Expected Obj, but got I
				//IL_10c4: Unknown result type (might be due to invalid IL or missing references)
				//IL_10c9: Expected Obj, but got Unknown
				//IL_10d7: Expected VT, but got Ref
				//IL_10e5: Expected VT, but got Ref
				//IL_110c: Expected Ref, but got VT
				//IL_1126: Expected Obj, but got I
				//IL_1150: Unknown result type (might be due to invalid IL or missing references)
				//IL_1155: Expected Obj, but got Unknown
				//IL_1203: Expected Obj, but got I
				//IL_1213: Unknown result type (might be due to invalid IL or missing references)
				//IL_1218: Expected Obj, but got Unknown
				//IL_129d: Expected Obj, but got I
				//IL_12c7: Unknown result type (might be due to invalid IL or missing references)
				//IL_12cc: Expected Obj, but got Unknown
				//IL_135e: Expected Obj, but got I
				//IL_1388: Unknown result type (might be due to invalid IL or missing references)
				//IL_138d: Expected Obj, but got Unknown
				//IL_141f: Expected Obj, but got I
				//IL_1449: Unknown result type (might be due to invalid IL or missing references)
				//IL_144e: Expected Obj, but got Unknown
				//IL_1492: Expected Obj, but got I
				//IL_14b5: Expected Obj, but got I
				//IL_14e6: Expected VT, but got I
				//IL_14f6: Expected VT, but got I
				//IL_1507: Expected Obj, but got I4
				object obj2 = default;
				object obj = (object)(&obj2);
				VertexShakeA vertexShakeA = _003C_003E4__this;
				_ = 0;
				_ = 0;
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
				}
				else
				{
					_003C_003E1__state = -1;
					TMP_Text textComponent = vertexShakeA.m_TextComponent;
					textComponent.ForceMeshUpdate();
					TMP_TextInfo textInfo = vertexShakeA.m_TextComponent.textInfo;
					_003CtextInfo_003E5__2 = textInfo;
					Vector3[][] array = new Vector3[0][];
					_003CcopyOfVertices_003E5__3 = array;
					vertexShakeA.hasTextChanged = true;
				}
				Vector3[][] array4 = default;
				if (vertexShakeA.hasTextChanged)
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
					bool flag2 = false;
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
							object obj4 = (flag2 ? 1 : 0) * 4;
							object obj5 = flag2 + obj4;
							object obj6 = obj5 + obj5;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v411 @ rdx_v51 (TMPro.TMP_MeshInfo[])+30+v513 @ rcx_v74*8]");
							TMP_MeshInfo tMP_MeshInfo = (TMP_MeshInfo)0;
							array4 = _003CcopyOfVertices_003E5__3;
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
								goto IL_1797;
							}
						}
						goto IL_180b;
					}
					vertexShakeA.hasTextChanged = false;
				}
				TMP_TextInfo tMP_TextInfo5 = _003CtextInfo_003E5__2;
				if (tMP_TextInfo5.characterCount != 0)
				{
					_ = tMP_TextInfo5.lineCount;
					_ = 0;
					if (tMP_TextInfo5.lineCount <= 0)
					{
						goto IL_15a3;
					}
					bool flag5 = false;
					float num3 = default;
					float num7 = default;
					bool flag8 = default;
					object obj19 = default;
					float num11 = default;
					Vector3 vector3 = default;
					float num13 = default;
					Vector3 vector5 = default;
					Vector3[] array7 = default;
					float num15 = default;
					float num17 = default;
					Vector3 oneVector = default;
					Vector3 vector6 = default;
					float num30 = default;
					Vector3 vector8 = default;
					while (true)
					{
						TMP_TextInfo tMP_TextInfo6 = _003CtextInfo_003E5__2;
						TMP_LineInfo[] lineInfo = tMP_TextInfo6.lineInfo;
						if ((flag5 ? 1 : 0) >= lineInfo.Length)
						{
							break;
						}
						object obj7 = (flag5 ? 1 : 0) * 2;
						object obj8 = flag5 + obj7;
						TMP_TextInfo tMP_TextInfo7 = _003CtextInfo_003E5__2;
						object obj9 = obj8 << 5;
						TMP_LineInfo[] lineInfo2 = tMP_TextInfo7.lineInfo;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2042 @ rcx_v22+38+v371 @ r15_v6 (TMPro.TMP_LineInfo[])]");
						object obj10 = 0;
						object obj11 = (flag5 ? 1 : 0) * 2;
						object obj12 = flag5 + obj11;
						TMP_TextInfo tMP_TextInfo8 = _003CtextInfo_003E5__2;
						object obj13 = obj12 << 5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ rcx_v24+40+v2043 @ rdx_v17 (TMPro.TMP_LineInfo[])]");
						object obj14 = 0;
						TMP_CharacterInfo[] characterInfo = tMP_TextInfo8.characterInfo;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ rcx_v24+40+v2043 @ rdx_v17 (TMPro.TMP_LineInfo[])]");
						_ = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2042 @ rcx_v22+38+v371 @ r15_v6 (TMPro.TMP_LineInfo[])]");
						if ((nint)0 >= (nint)characterInfo.Length)
						{
							break;
						}
						TMP_CharacterInfo[] characterInfo2 = tMP_TextInfo8.characterInfo;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2042 @ rcx_v22+38+v371 @ r15_v6 (TMPro.TMP_LineInfo[])]");
						object obj15 = (nint)0 * (nint)376;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ rcx_v24+40+v2043 @ rdx_v17 (TMPro.TMP_LineInfo[])]");
						if ((nint)0 >= (nint)characterInfo2.Length)
						{
							break;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ rcx_v24+40+v2043 @ rdx_v17 (TMPro.TMP_LineInfo[])]");
						object obj16 = (nint)0 * (nint)376;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2049 @ rcx_v25+128+v1319 @ r8_v14 (TMPro.TMP_CharacterInfo[])]");
						nint num = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2136 @ r9_v13+11C+v417 @ rdx_v18 (TMPro.TMP_CharacterInfo[])]");
						object obj17 = num + 0;
						float num2 = num3 + num3;
						float num4 = num2 * 0.5f;
						float num5 = (float)obj17 * 0.5f;
						float num6 = UnityEngine.Random.Range(-0.25f, 0.25f);
						Quaternion quaternion = Quaternion.Euler((Vector3)(&num7));
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2042 @ rcx_v22+38+v371 @ r15_v6 (TMPro.TMP_LineInfo[])]");
						nint num8 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ rcx_v24+40+v2043 @ rdx_v17 (TMPro.TMP_LineInfo[])]");
						bool flag6 = num8 > 0;
						float num9 = 0f;
						Vector3 vector = (Vector3)0;
						bool flag7 = flag8;
						object obj18 = obj19;
						float num10 = num11;
						Vector3 vector2 = vector3;
						float num12 = num13;
						Vector3 vector4 = vector5;
						Vector3[] array6 = array7;
						float num14 = num15;
						float num16 = num17;
						Vector3[][] array8 = array4;
						if (!flag6)
						{
							while (true)
							{
								TMP_TextInfo tMP_TextInfo9 = _003CtextInfo_003E5__2;
								TMP_CharacterInfo[] characterInfo3 = tMP_TextInfo9.characterInfo;
								if ((nint)obj10 >= characterInfo3.Length)
								{
									break;
								}
								object obj20 = obj10 * 376;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2178 @ rcx_v29+190+v419 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
								if ((nint)0 != 0)
								{
									TMP_TextInfo tMP_TextInfo10 = _003CtextInfo_003E5__2;
									TMP_CharacterInfo[] characterInfo4 = tMP_TextInfo10.characterInfo;
									object obj21 = obj10 * 376;
									TMP_TextInfo tMP_TextInfo11 = _003CtextInfo_003E5__2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									object obj22 = 0;
									TMP_CharacterInfo[] characterInfo5 = tMP_TextInfo11.characterInfo;
									object obj23 = obj10 * 376;
									TMP_TextInfo tMP_TextInfo12 = _003CtextInfo_003E5__2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									array4 = (Vector3[][])0;
									TMP_MeshInfo[] meshInfo5 = tMP_TextInfo12.meshInfo;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)meshInfo5.Length)
									{
										break;
									}
									Vector3[][] array9 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array9.Length)
									{
										break;
									}
									Vector3[] array10 = array9[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									object obj24 = (nint)0 * (nint)4;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									object obj25 = 0 + obj24;
									object obj26 = obj25 + obj25;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v420 @ rdx_v27 (TMPro.TMP_MeshInfo[])+30+v522 @ rcx_v35*8]");
									TMP_MeshInfo tMP_MeshInfo2 = (TMP_MeshInfo)0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									if (0 >= (nint)tMP_MeshInfo2.normals)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj27 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj28 = 0 + obj27;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rdx_v28 (TMPro.TMP_MeshInfo)+28+v523 @ rcx_v36*4]");
									float num18 = 0f - num5;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array10.Length)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj29 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj30 = 0 + obj29;
									Vector3[][] array11 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array11.Length)
									{
										break;
									}
									Vector3[] array12 = array11[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj31 = (nint)0 + (nint)1;
									Vector3[] normals = tMP_MeshInfo2.normals;
									if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj31) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals))
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj32 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj33 = 0 + obj32;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rdx_v28 (TMPro.TMP_MeshInfo)+34+v525 @ rcx_v38*4]");
									float num19 = 0f - num5;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj34 = (nint)0 + (nint)1;
									if ((nint)obj34 >= array12.Length)
									{
										break;
									}
									object obj35 = obj34 * 2;
									object obj36 = obj34 + obj35;
									Vector3[][] array13 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array13.Length)
									{
										break;
									}
									Vector3[] array14 = array13[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj37 = (nint)0 + (nint)2;
									Vector3[] normals2 = tMP_MeshInfo2.normals;
									if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj37) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals2))
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj38 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj39 = 0 + obj38;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rdx_v28 (TMPro.TMP_MeshInfo)+40+v527 @ rcx_v40*4]");
									float num20 = 0f - num5;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj40 = (nint)0 + (nint)2;
									if ((nint)obj40 >= array14.Length)
									{
										break;
									}
									object obj41 = obj40 * 2;
									object obj42 = obj40 + obj41;
									Vector3[][] array15 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array15.Length)
									{
										break;
									}
									Vector3[] array16 = array15[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj43 = (nint)0 + (nint)3;
									Vector3[] normals3 = tMP_MeshInfo2.normals;
									if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj43) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals3))
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj44 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj45 = 0 + obj44;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rdx_v28 (TMPro.TMP_MeshInfo)+4C+v529 @ rcx_v42*4]");
									float num21 = 0f - num5;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj46 = (nint)0 + (nint)3;
									if ((nint)obj46 >= array16.Length)
									{
										break;
									}
									object obj47 = obj46 * 2;
									object obj48 = obj46 + obj47;
									float num22 = vertexShakeA.ScaleMultiplier * 0.001f;
									float num23 = vertexShakeA.ScaleMultiplier * 0.001f;
									float maxInclusive = num22 + 1.005f;
									float minInclusive = 0.995f - num23;
									float num24 = UnityEngine.Random.Range(minInclusive, maxInclusive);
									nint num25 = (nint)typeof(Vector3);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2284 @ rdx_v29 (Il2CppClass<UnityEngine.Vector3>)+B8]");
									nint num26 = 0;
									vector3 = Vector3.one;
									nint num27 = (nint)typeof(Vector3);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2299 @ rdx_v30 (Il2CppClass<UnityEngine.Vector3>)+B8]");
									nint num28 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2303 @ rax_v49 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
									float num29 = 0f * num24;
									Matrix4x4 matrix4x = Matrix4x4.TRS((Vector3)(&oneVector), (Quaternion)(&vector6), (Vector3)(&num30));
									Vector3[][] array17 = _003CcopyOfVertices_003E5__3;
									_ = matrix4x.m00;
									_ = matrix4x.m01;
									_ = matrix4x.m02;
									_ = matrix4x.m03;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array17.Length)
									{
										break;
									}
									Vector3[][] array18 = _003CcopyOfVertices_003E5__3;
									Vector3[] array19 = array17[obj22];
									Vector3[] array20 = array18[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array20.Length)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj49 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj50 = 0 + obj49;
									Matrix4x4 matrix4x2 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
									Vector3 vector7 = ((Matrix4x4*)matrix4x2)->MultiplyPoint3x4((Vector3)(&vector8));
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array19.Length)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj51 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj52 = 0 + obj51;
									_ = vector7.x;
									_ = vector7.z;
									Vector3[][] array21 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array21.Length)
									{
										break;
									}
									Vector3[] array22 = array21[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj53 = (nint)0 + (nint)1;
									if ((nint)obj53 >= array22.Length)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj54 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj55 = 0 + obj54;
									Vector3 point = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
									Matrix4x4 matrix4x3 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v202 @ r14_v11 (UnityEngine.Vector3[])+2C+v2325 @ rax_v56*4]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v202 @ r14_v11 (UnityEngine.Vector3[])+34+v2325 @ rax_v56*4]");
									_ = 0;
									Vector3 vector9 = ((Matrix4x4*)matrix4x3)->MultiplyPoint3x4(point);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj56 = (nint)0 + (nint)1;
									if ((nint)obj56 >= array22.Length)
									{
										break;
									}
									object obj57 = obj56 * 2;
									object obj58 = obj56 + obj57;
									_ = vector9.x;
									_ = vector9.z;
									Vector3[][] array23 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array23.Length)
									{
										break;
									}
									Vector3[] array24 = array23[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj59 = (nint)0 + (nint)2;
									if ((nint)obj59 >= array24.Length)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj60 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj61 = 0 + obj60;
									Vector3 point2 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 112));
									Matrix4x4 matrix4x4 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v203 @ r14_v12 (UnityEngine.Vector3[])+38+v2330 @ rax_v61*4]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v203 @ r14_v12 (UnityEngine.Vector3[])+40+v2330 @ rax_v61*4]");
									_ = 0;
									Vector3 vector10 = ((Matrix4x4*)matrix4x4)->MultiplyPoint3x4(point2);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj62 = (nint)0 + (nint)2;
									if ((nint)obj62 >= array24.Length)
									{
										break;
									}
									object obj63 = obj62 * 2;
									object obj64 = obj62 + obj63;
									_ = vector10.x;
									_ = vector10.z;
									Vector3[][] array25 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array25.Length)
									{
										break;
									}
									array7 = array25[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj65 = (nint)0 + (nint)3;
									if ((nint)obj65 >= array7.Length)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj66 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj67 = 0 + obj66;
									vector = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
									Matrix4x4 matrix4x5 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2119 @ r14_v7 (UnityEngine.Vector3[])+44+v2335 @ rax_v66*4]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2119 @ r14_v7 (UnityEngine.Vector3[])+4C+v2335 @ rax_v66*4]");
									_ = 0;
									Vector3 vector11 = ((Matrix4x4*)matrix4x5)->MultiplyPoint3x4(vector);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj68 = (nint)0 + (nint)3;
									if ((nint)obj68 >= array7.Length)
									{
										break;
									}
									object obj69 = obj68 * 2;
									object obj70 = obj68 + obj69;
									_ = vector11.x;
									_ = vector11.z;
									Vector3[][] array26 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array26.Length)
									{
										break;
									}
									Vector3[] array27 = array26[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array27.Length)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj71 = (nint)0 * (nint)2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj72 = 0 + obj71;
									float num31 = num5;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v428 @ rdx_v39 (UnityEngine.Vector3[])+28+v536 @ rcx_v62*4]");
									float num32 = num31 + 0f;
									Vector3[][] array28 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array28.Length)
									{
										break;
									}
									Vector3[] array29 = array28[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj73 = (nint)0 + (nint)1;
									if ((nint)obj73 >= array29.Length)
									{
										break;
									}
									object obj74 = obj73 * 2;
									object obj75 = obj73 + obj74;
									float num33 = num5;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v430 @ rdx_v41 (UnityEngine.Vector3[])+28+v537 @ rcx_v63*4]");
									float num34 = num33 + 0f;
									Vector3[][] array30 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array30.Length)
									{
										break;
									}
									Vector3[] array31 = array30[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj76 = (nint)0 + (nint)2;
									if ((nint)obj76 >= array31.Length)
									{
										break;
									}
									object obj77 = obj76 * 2;
									object obj78 = obj76 + obj77;
									float num35 = num5;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v432 @ rdx_v43 (UnityEngine.Vector3[])+28+v538 @ rcx_v64*4]");
									float num36 = num35 + 0f;
									Vector3[][] array32 = _003CcopyOfVertices_003E5__3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2192 @ rcx_v31+50+v2190 @ rdx_v25 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 >= (nint)array32.Length)
									{
										break;
									}
									Vector3[] array33 = array32[obj22];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v520 @ rcx_v32+64+v2194 @ rdx_v26 (TMPro.TMP_CharacterInfo[])]");
									object obj79 = (nint)0 + (nint)3;
									if ((nint)obj79 >= array33.Length)
									{
										break;
									}
									object obj80 = obj79 * 2;
									object obj81 = obj79 + obj80;
									num17 = num4 + num3;
									float num37 = num5;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v434 @ rdx_v45 (UnityEngine.Vector3[])+28+v2207 @ rcx_v65*4]");
									num9 = num37 + 0f;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+170]");
									obj14 = 0;
									flag8 = false;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2285 @ rax_v47 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
									obj19 = 0;
									oneVector = Vector3.one;
									num11 = num29;
									num30 = num3;
									num13 = num3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v423 @ rdx_v32 (UnityEngine.Vector3[])+28+v2322 @ rax_v51*4]");
									vector5 = (Vector3)0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v423 @ rdx_v32 (UnityEngine.Vector3[])+20+v2322 @ rax_v51*4]");
									vector8 = (Vector3)0;
									num15 = num24;
									obj15 = 0;
								}
								obj10++;
								bool flag9 = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj10) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj14);
								flag7 = flag8;
								obj18 = obj19;
								num10 = num11;
								vector2 = vector3;
								num12 = num13;
								vector4 = vector5;
								array6 = array7;
								num14 = num15;
								num16 = num17;
								array8 = array4;
								if (flag9)
								{
									continue;
								}
								goto IL_150c;
							}
							break;
						}
						goto IL_150c;
						IL_150c:
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+160]");
						flag5 = (byte)((nuint)0u + (nuint)1u) != 0;
						bool flag10 = flag5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+178]");
						bool flag11 = (nint)(flag10 ? 1 : 0) < (nint)0;
						flag8 = flag7;
						obj19 = obj18;
						num11 = num10;
						vector3 = vector2;
						num13 = num12;
						vector5 = vector4;
						array7 = array6;
						num15 = num14;
						num17 = num16;
						num7 = num3;
						array4 = array8;
						if (flag11)
						{
							continue;
						}
						goto IL_15a3;
					}
					goto IL_180b;
				}
				WaitForSeconds waitForSeconds = new WaitForSeconds(0.25f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				goto IL_18f1;
				IL_180b:
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (byte)(int)ex != 0;
				IL_18f1:
				return true;
				IL_1797:
				throw new NullReferenceException();
				IL_15a3:
				TMP_TextInfo tMP_TextInfo13 = _003CtextInfo_003E5__2;
				bool flag12 = false;
				bool flag13 = false;
				while (true)
				{
					TMP_MeshInfo[] meshInfo6 = tMP_TextInfo13.meshInfo;
					if ((flag13 ? 1 : 0) >= meshInfo6.Length)
					{
						break;
					}
					TMP_TextInfo tMP_TextInfo14 = _003CtextInfo_003E5__2;
					TMP_MeshInfo[] meshInfo7 = tMP_TextInfo14.meshInfo;
					if ((flag12 ? 1 : 0) < meshInfo7.Length)
					{
						Vector3[][] array34 = _003CcopyOfVertices_003E5__3;
						if ((flag12 ? 1 : 0) < array34.Length)
						{
							((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref meshInfo7[flag12 ? 1u : 0u])).vertices = array34[flag12 ? 1u : 0u];
							TMP_TextInfo tMP_TextInfo15 = _003CtextInfo_003E5__2;
							TMP_MeshInfo[] meshInfo8 = tMP_TextInfo15.meshInfo;
							if ((flag12 ? 1 : 0) < meshInfo8.Length)
							{
								vertexShakeA.m_TextComponent.UpdateGeometry((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref meshInfo8[flag12 ? 1u : 0u]), flag12 ? 1 : 0);
								tMP_TextInfo13 = _003CtextInfo_003E5__2;
								flag12 = (byte)((flag12 ? 1u : 0u) + 1u) != 0;
								bool flag14 = _003CtextInfo_003E5__2 != null;
								flag13 = flag12;
								if (flag14)
								{
									continue;
								}
								goto IL_1797;
							}
						}
					}
					goto IL_180b;
				}
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(0.1f);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 2;
				goto IL_18f1;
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

		public float ScaleMultiplier = 1f;

		public float RotationMultiplier = 1f;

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
			_003CAnimateVertexColors_003Ed__11 obj = new _003CAnimateVertexColors_003Ed__11(0);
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

		[IteratorStateMachine(typeof(_003CAnimateVertexColors_003Ed__11))]
		private IEnumerator AnimateVertexColors()
		{
			_003CAnimateVertexColors_003Ed__11 obj = new _003CAnimateVertexColors_003Ed__11(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}
	}
}
