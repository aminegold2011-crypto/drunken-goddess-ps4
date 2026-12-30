using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class VertexJitter : MonoBehaviour
	{
		private struct VertexAnim
		{
			public float angleRange;

			public float angle;

			public float speed;
		}

		[CompilerGenerated]
		private sealed class _003CAnimateVertexColors_003Ed__11 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public VertexJitter _003C_003E4__this;

			private TMP_TextInfo _003CtextInfo_003E5__2;

			private int _003CloopCount_003E5__3;

			private VertexAnim[] _003CvertexAnim_003E5__4;

			private TMP_MeshInfo[] _003CcachedMeshInfo_003E5__5;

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
				//IL_0009: Unknown result type (might be due to invalid IL or missing references)
				//IL_000e: Expected Obj, but got Unknown
				//IL_00b6: Expected I4, but got I8
				//IL_1109: Expected I4, but got Obj
				//IL_0032: Expected Obj, but got I4
				//IL_007a: Expected I4, but got I8
				//IL_010c: Expected I, but got Obj
				//IL_011c: Expected Obj, but got I
				//IL_00a2: Expected F4, but got I4
				//IL_03d1: Expected Obj, but got I4
				//IL_03d9: Unknown result type (might be due to invalid IL or missing references)
				//IL_03de: Expected Obj, but got Unknown
				//IL_01e1: Expected Obj, but got I4
				//IL_01e9: Unknown result type (might be due to invalid IL or missing references)
				//IL_01ee: Expected Obj, but got Unknown
				//IL_0250: Expected Obj, but got I4
				//IL_0258: Unknown result type (might be due to invalid IL or missing references)
				//IL_025d: Expected Obj, but got Unknown
				//IL_0441: Unknown result type (might be due to invalid IL or missing references)
				//IL_0446: Expected Obj, but got Unknown
				//IL_0ed7: Expected Obj, but got I4
				//IL_0edf: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ee4: Expected Obj, but got Unknown
				//IL_04b6: Expected Obj, but got I4
				//IL_04be: Unknown result type (might be due to invalid IL or missing references)
				//IL_04c3: Expected Obj, but got Unknown
				//IL_0f24: Expected Obj, but got I4
				//IL_0f2c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0f31: Expected Obj, but got Unknown
				//IL_0f5c: Expected Obj, but got I
				//IL_0f5c: Expected Obj, but got Ref
				//IL_052c: Expected Obj, but got I4
				//IL_0551: Expected Obj, but got I4
				//IL_0561: Expected Obj, but got I
				//IL_05a0: Expected Obj, but got I
				//IL_05b0: Unknown result type (might be due to invalid IL or missing references)
				//IL_05b5: Expected Obj, but got Unknown
				//IL_05d2: Expected VT, but got I
				//IL_0ff8: Expected Obj, but got Ref
				//IL_068b: Expected Obj, but got I
				//IL_069b: Unknown result type (might be due to invalid IL or missing references)
				//IL_06a0: Expected Obj, but got Unknown
				//IL_06d8: Expected Obj, but got I
				//IL_06e8: Unknown result type (might be due to invalid IL or missing references)
				//IL_06ed: Expected Obj, but got Unknown
				//IL_0728: Expected Obj, but got I
				//IL_0738: Unknown result type (might be due to invalid IL or missing references)
				//IL_073d: Expected Obj, but got Unknown
				//IL_076a: Expected Obj, but got I
				//IL_077a: Unknown result type (might be due to invalid IL or missing references)
				//IL_077f: Expected Obj, but got Unknown
				//IL_0795: Expected Obj, but got I
				//IL_07a3: Unknown result type (might be due to invalid IL or missing references)
				//IL_07a8: Expected Obj, but got Unknown
				//IL_07e2: Expected Obj, but got I
				//IL_07f2: Unknown result type (might be due to invalid IL or missing references)
				//IL_07f7: Expected Obj, but got Unknown
				//IL_080d: Expected Obj, but got I
				//IL_081b: Unknown result type (might be due to invalid IL or missing references)
				//IL_0820: Expected Obj, but got Unknown
				//IL_085a: Expected Obj, but got I
				//IL_086a: Unknown result type (might be due to invalid IL or missing references)
				//IL_086f: Expected Obj, but got Unknown
				//IL_0895: Expected Obj, but got I
				//IL_08a3: Unknown result type (might be due to invalid IL or missing references)
				//IL_08a8: Expected Obj, but got Unknown
				//IL_0982: Expected F4, but got I4
				//IL_11a3: Unknown result type (might be due to invalid IL or missing references)
				//IL_11a8: Expected Obj, but got Unknown
				//IL_09b7: Expected VT, but got Ref
				//IL_122a: Expected VT, but got Ref
				//IL_122a: Expected VT, but got Ref
				//IL_122a: Expected VT, but got Ref
				//IL_09c9: Unknown result type (might be due to invalid IL or missing references)
				//IL_09ce: Expected Obj, but got Unknown
				//IL_09e5: Unknown result type (might be due to invalid IL or missing references)
				//IL_09ea: Expected VT, but got Unknown
				//IL_09f7: Expected VT, but got Ref
				//IL_09f7: Expected Ref, but got VT
				//IL_0a09: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a0e: Expected Obj, but got Unknown
				//IL_0a3d: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a42: Expected Obj, but got Unknown
				//IL_0a58: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a5d: Expected VT, but got Unknown
				//IL_0a66: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a6b: Expected VT, but got Unknown
				//IL_0a92: Expected Ref, but got VT
				//IL_0a9f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0aa4: Expected Obj, but got Unknown
				//IL_0ab2: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ab7: Expected Obj, but got Unknown
				//IL_0ae6: Unknown result type (might be due to invalid IL or missing references)
				//IL_0aeb: Expected Obj, but got Unknown
				//IL_0b01: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b06: Expected VT, but got Unknown
				//IL_0b0f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b14: Expected VT, but got Unknown
				//IL_0b3b: Expected Ref, but got VT
				//IL_0b48: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b4d: Expected Obj, but got Unknown
				//IL_0b5b: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b60: Expected Obj, but got Unknown
				//IL_0b8f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b94: Expected Obj, but got Unknown
				//IL_0baa: Unknown result type (might be due to invalid IL or missing references)
				//IL_0baf: Expected VT, but got Unknown
				//IL_0bb8: Unknown result type (might be due to invalid IL or missing references)
				//IL_0bbd: Expected VT, but got Unknown
				//IL_0be4: Expected Ref, but got VT
				//IL_0bf1: Unknown result type (might be due to invalid IL or missing references)
				//IL_0bf6: Expected Obj, but got Unknown
				//IL_0c04: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c09: Expected Obj, but got Unknown
				//IL_0c38: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c3d: Expected Obj, but got Unknown
				//IL_0c53: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c58: Expected Obj, but got Unknown
				//IL_0c78: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c7d: Expected Obj, but got Unknown
				//IL_0c93: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c98: Expected Obj, but got Unknown
				//IL_0cb8: Unknown result type (might be due to invalid IL or missing references)
				//IL_0cbd: Expected Obj, but got Unknown
				//IL_0ce2: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ce7: Expected Obj, but got Unknown
				//IL_0d07: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d0c: Expected Obj, but got Unknown
				//IL_0d29: Expected F4, but got I
				//IL_0d73: Expected Obj, but got I4
				//IL_0d7b: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d80: Expected Obj, but got Unknown
				//IL_0db5: Expected Obj, but got I
				//IL_0dd6: Expected F4, but got I
				//IL_0df9: Expected Obj, but got I4
				object obj2 = default;
				object obj = obj2 - 728;
				VertexJitter vertexJitter = _003C_003E4__this;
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
					if ((object)_003C_003E4__this != null)
					{
						float num = 0f;
						goto IL_02ce;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						TMP_Text textComponent = vertexJitter.m_TextComponent;
						if ((object)vertexJitter.m_TextComponent != null)
						{
							nint num2 = (nint)textComponent;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v743 @ r9_v18 (Il2CppClass<TMPro.TMP_Text>)+7E0]");
							object obj4 = 0;
							vertexJitter.m_TextComponent.ForceMeshUpdate();
							if ((object)vertexJitter.m_TextComponent != null)
							{
								TMP_TextInfo textInfo = vertexJitter.m_TextComponent.textInfo;
								_003CtextInfo_003E5__2 = textInfo;
								_003CloopCount_003E5__3 = 0;
								vertexJitter.hasTextChanged = true;
								VertexAnim[] array = new VertexAnim[1024];
								_003CvertexAnim_003E5__4 = array;
								int num3 = 0;
								while (_003CvertexAnim_003E5__4 != null)
								{
									float num4 = UnityEngine.Random.Range(10f, 25f);
									object obj5 = num3 * 2;
									object obj6 = num3 + obj5;
									VertexAnim[] array2 = _003CvertexAnim_003E5__4;
									if (_003CvertexAnim_003E5__4 == null)
									{
										break;
									}
									float num = UnityEngine.Random.Range(1f, 3f);
									int num5 = num3 + 1;
									object obj7 = num3 * 2;
									object obj8 = num3 + obj7;
									bool flag2 = num5 < 1024;
									num3 = num5;
									if (flag2)
									{
										continue;
									}
									goto IL_0287;
								}
							}
						}
					}
				}
				goto IL_10fb;
				IL_0287:
				if (_003CtextInfo_003E5__2 != null)
				{
					TMP_MeshInfo[] array3 = _003CtextInfo_003E5__2.CopyMeshInfoVertexData();
					_003CcachedMeshInfo_003E5__5 = array3;
					float num6 = 3f;
					goto IL_02ce;
				}
				goto IL_10fb;
				IL_128a:
				return true;
				IL_02ce:
				if (vertexJitter.hasTextChanged)
				{
					if (_003CtextInfo_003E5__2 == null)
					{
						goto IL_10fb;
					}
					TMP_MeshInfo[] array4 = _003CtextInfo_003E5__2.CopyMeshInfoVertexData();
					_003CcachedMeshInfo_003E5__5 = array4;
					vertexJitter.hasTextChanged = false;
				}
				TMP_TextInfo tMP_TextInfo = _003CtextInfo_003E5__2;
				if (_003CtextInfo_003E5__2 != null)
				{
					_ = tMP_TextInfo.characterCount;
					int num7 = tMP_TextInfo.characterCount ^ tMP_TextInfo.characterCount;
					int num8 = tMP_TextInfo.characterCount & num7;
					bool flag3 = num8 < 0;
					bool flag4 = tMP_TextInfo.characterCount < 0;
					bool flag5 = tMP_TextInfo.characterCount == 0;
					if (flag5)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(0.25f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						goto IL_128a;
					}
					bool flag6 = flag4 == flag3;
					object obj9 = !flag6;
					object obj10 = obj9 | flag5;
					if (obj10 != null)
					{
						goto IL_0dfe;
					}
					float num9 = 25f;
					float num10 = 2f;
					float num11 = 0.5f;
					int num12 = 0;
					float num14 = default;
					float num28 = default;
					float num29 = default;
					float num30 = default;
					Vector3 oneVector = default;
					object obj44 = default;
					while (true)
					{
						TMP_TextInfo tMP_TextInfo2 = _003CtextInfo_003E5__2;
						if (_003CtextInfo_003E5__2 == null || tMP_TextInfo2.characterInfo == null)
						{
							break;
						}
						object obj11 = obj + 144;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002EA0");
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1+200]");
						if ((nint)0 != 0)
						{
							VertexAnim[] array5 = _003CvertexAnim_003E5__4;
							if (_003CvertexAnim_003E5__4 == null)
							{
								break;
							}
							TMP_TextInfo tMP_TextInfo3 = _003CtextInfo_003E5__2;
							object obj12 = num12 * 2;
							object obj13 = num12 + obj12;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v364 @ rdx_v22 (VertexAnim[])+20+v411 @ rcx_v25*4]");
							_ = 0;
							if (_003CtextInfo_003E5__2 == null)
							{
								break;
							}
							TMP_CharacterInfo[] characterInfo = tMP_TextInfo3.characterInfo;
							if (tMP_TextInfo3.characterInfo == null)
							{
								break;
							}
							object obj14 = num12 * 376;
							TMP_TextInfo tMP_TextInfo4 = _003CtextInfo_003E5__2;
							TMP_CharacterInfo[] characterInfo2 = tMP_TextInfo4.characterInfo;
							object obj15 = num12 * 376;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							VertexAnim[] array2 = (VertexAnim[])0;
							TMP_MeshInfo[] array6 = _003CcachedMeshInfo_003E5__5;
							if (_003CcachedMeshInfo_003E5__5 == null)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1647 @ rcx_v26+50+v383 @ r8_v18 (TMPro.TMP_CharacterInfo[])]");
							object obj16 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1647 @ rcx_v26+50+v383 @ r8_v18 (TMPro.TMP_CharacterInfo[])]");
							object obj17 = 0 + obj16;
							object obj18 = obj17 + obj17;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rdx_v24 (TMPro.TMP_MeshInfo[])+30+v413 @ rcx_v29*8]");
							TMP_MeshInfo tMP_MeshInfo = (TMP_MeshInfo)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rdx_v24 (TMPro.TMP_MeshInfo[])+30+v413 @ rcx_v29*8]");
							if ((nint)0 == 0)
							{
								break;
							}
							float num13 = num14 + num14;
							float num15 = num13 * num11;
							TMP_TextInfo tMP_TextInfo5 = _003CtextInfo_003E5__2;
							if (_003CtextInfo_003E5__2 == null)
							{
								break;
							}
							TMP_MeshInfo[] meshInfo = tMP_TextInfo5.meshInfo;
							if (tMP_TextInfo5.meshInfo == null)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1647 @ rcx_v26+50+v383 @ r8_v18 (TMPro.TMP_CharacterInfo[])]");
							object obj19 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1647 @ rcx_v26+50+v383 @ r8_v18 (TMPro.TMP_CharacterInfo[])]");
							object obj20 = 0 + obj19;
							object obj21 = obj20 + obj20;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v348 @ rbx_v13 (TMPro.TMP_MeshInfo[])+30+v1246 @ rcx_v32*8]");
							int num5 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj22 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj23 = 0 + obj22;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v348 @ rbx_v13 (TMPro.TMP_MeshInfo[])+30+v1246 @ rcx_v32*8]");
							if ((nint)0 == 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj24 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj25 = 0 + obj24;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rdx_v25 (TMPro.TMP_MeshInfo)+28+v415 @ rcx_v33*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj26 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj27 = 0 + obj26;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj28 = (nint)0 + (nint)1;
							object obj29 = obj28 * 2;
							object obj30 = obj28 + obj29;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rdx_v25 (TMPro.TMP_MeshInfo)+34+v1248 @ rcx_v35*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj31 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj32 = 0 + obj31;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj33 = (nint)0 + (nint)2;
							object obj34 = obj33 * 2;
							object obj35 = obj33 + obj34;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rdx_v25 (TMPro.TMP_MeshInfo)+40+v1250 @ rcx_v37*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj36 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj37 = 0 + obj36;
							float num16 = num14 - num15;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v27+64+v1649 @ rdx_v23 (TMPro.TMP_CharacterInfo[])]");
							object obj38 = (nint)0 + (nint)3;
							object obj39 = obj38 * 2;
							object obj40 = obj38 + obj39;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rdx_v25 (TMPro.TMP_MeshInfo)+4C+v1252 @ rcx_v39*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm6,dword ptr [rsi+30h]\"");
							float num17 = 0f / num9;
							float num18 = num17;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v364 @ rdx_v22 (VertexAnim[])+28+v411 @ rcx_v25*4]");
							float num19 = num18 * 0f;
							float num20 = num19 * num11;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
							float num21 = num20 + num20;
							float num22 = num19 - num21;
							if (!(0f > num22))
							{
								if (num22 > num10)
								{
									num22 = num10;
								}
							}
							else
							{
								num22 = 0f;
							}
							float num23 = num22 - 1f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
							object obj41 = num23 & 0;
							float num24 = 1f - (float)obj41;
							if (0f > num24 || num24 > 1f)
							{
							}
							float num25 = UnityEngine.Random.Range(-0.25f, 0.25f);
							float num26 = UnityEngine.Random.Range(-0.25f, 0.25f);
							float num27 = UnityEngine.Random.Range(-5f, 5f);
							Quaternion quaternion = Quaternion.Euler((Vector3)(&num28));
							Matrix4x4 matrix4x = Matrix4x4.TRS((Vector3)(&num29), (Quaternion)(&num30), (Vector3)(&oneVector));
							_ = matrix4x.m00;
							_ = matrix4x.m01;
							_ = matrix4x.m02;
							_ = matrix4x.m03;
							object obj42 = array2 * 2;
							object obj43 = (object)array2 + obj42;
							Matrix4x4 matrix4x2 = (Matrix4x4)(obj - 80);
							Vector3 vector = ((Matrix4x4*)matrix4x2)->MultiplyPoint3x4((Vector3)(&obj44));
							object obj45 = array2 * 2;
							object obj46 = (object)array2 + obj45;
							_ = vector.x;
							_ = vector.z;
							object obj47 = array2 * 2;
							object obj48 = (object)array2 + obj47;
							Vector3 point = (Vector3)(obj - 128);
							Matrix4x4 matrix4x3 = (Matrix4x4)(obj - 80);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+2C+v1886 @ rax_v61*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+34+v1886 @ rax_v61*4]");
							_ = 0;
							Vector3 vector2 = ((Matrix4x4*)matrix4x3)->MultiplyPoint3x4(point);
							object obj49 = array2 + 1;
							object obj50 = obj49 * 2;
							object obj51 = obj49 + obj50;
							_ = vector2.x;
							_ = vector2.z;
							object obj52 = array2 * 2;
							object obj53 = (object)array2 + obj52;
							Vector3 point2 = (Vector3)(obj - 112);
							Matrix4x4 matrix4x4 = (Matrix4x4)(obj - 80);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+38+v1892 @ rax_v66*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+40+v1892 @ rax_v66*4]");
							_ = 0;
							Vector3 vector3 = ((Matrix4x4*)matrix4x4)->MultiplyPoint3x4(point2);
							object obj54 = array2 + 2;
							object obj55 = obj54 * 2;
							object obj56 = obj54 + obj55;
							_ = vector3.x;
							_ = vector3.z;
							object obj57 = array2 * 2;
							object obj58 = (object)array2 + obj57;
							Vector3 point3 = (Vector3)(obj - 96);
							Matrix4x4 matrix4x5 = (Matrix4x4)(obj - 80);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+44+v1898 @ rax_v71*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+4C+v1898 @ rax_v71*4]");
							_ = 0;
							Vector3 vector4 = ((Matrix4x4*)matrix4x5)->MultiplyPoint3x4(point3);
							object obj59 = array2 + 3;
							object obj60 = obj59 * 2;
							object obj61 = obj59 + obj60;
							_ = vector4.x;
							_ = vector4.z;
							object obj62 = array2 * 2;
							object obj63 = (object)array2 + obj62;
							object obj64 = array2 + 1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+28+v1261 @ rcx_v54*4]");
							_ = 0;
							object obj65 = obj64 * 2;
							object obj66 = obj64 + obj65;
							object obj67 = array2 + 2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+28+v1262 @ rcx_v55*4]");
							_ = 0;
							object obj68 = obj67 * 2;
							object obj69 = obj67 + obj68;
							float num31 = num15 + num14;
							object obj70 = array2 + 3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+28+v1263 @ rcx_v56*4]");
							_ = 0;
							object obj71 = obj70 * 2;
							object obj72 = obj70 + obj71;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+20+v416 @ rcx_v57*4]");
							float num6 = 0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+28+v416 @ rcx_v57*4]");
							_ = 0;
							VertexAnim[] array7 = _003CvertexAnim_003E5__4;
							if (_003CvertexAnim_003E5__4 == null)
							{
								break;
							}
							object obj73 = num12 * 2;
							object obj74 = num12 + obj73;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v364 @ rdx_v22 (VertexAnim[])+28+v411 @ rcx_v25*4]");
							_ = 0;
							num29 = num14;
							oneVector = Vector3.one;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+20+v1881 @ rax_v56*4]");
							obj44 = 0;
							num9 = 25f;
							num28 = num14;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rbx_v11 (System.Int32)+20+v416 @ rcx_v57*4]");
							num30 = 0f;
							num10 = 2f;
							num11 = 0.5f;
							float num = num14;
							object obj4 = 0;
						}
						num12++;
						int num32 = num12;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1+2E0]");
						if ((nint)num32 < (nint)0)
						{
							continue;
						}
						goto IL_0dfe;
					}
				}
				goto IL_10fb;
				IL_10fb:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_103f:
				int num33 = _003CloopCount_003E5__3 + 1;
				_003CloopCount_003E5__3 = num33;
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(0.1f);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 2;
				goto IL_128a;
				IL_0dfe:
				TMP_TextInfo tMP_TextInfo6 = _003CtextInfo_003E5__2;
				bool flag7 = _003CtextInfo_003E5__2 == null;
				int num34 = 0;
				int num35 = 0;
				if (!flag7)
				{
					while (true)
					{
						TMP_MeshInfo[] meshInfo2 = tMP_TextInfo6.meshInfo;
						if (tMP_TextInfo6.meshInfo == null)
						{
							break;
						}
						if (num35 < meshInfo2.Length)
						{
							TMP_TextInfo tMP_TextInfo7 = _003CtextInfo_003E5__2;
							if (_003CtextInfo_003E5__2 == null)
							{
								break;
							}
							TMP_MeshInfo[] meshInfo3 = tMP_TextInfo7.meshInfo;
							if (tMP_TextInfo7.meshInfo == null)
							{
								break;
							}
							TMP_TextInfo tMP_TextInfo8 = _003CtextInfo_003E5__2;
							TMP_MeshInfo[] meshInfo4 = tMP_TextInfo8.meshInfo;
							object obj75 = num34 * 4;
							object obj76 = num34 + obj75;
							object obj77 = obj76 + obj76;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v389 @ r8_v11 (TMPro.TMP_MeshInfo[])+20+v1638 @ rcx_v19*8]");
							if ((nint)0 == 0)
							{
								break;
							}
							object obj78 = num34 * 4;
							object obj79 = num34 + obj78;
							object obj80 = obj79 + obj79;
							ref TMP_MeshInfo reference = ref meshInfo3[num34];
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v400 @ r9_v8 (TMPro.TMP_MeshInfo[])+30+v1641 @ rdx_v13*8]");
							((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref reference)).vertices = (Vector3[])0;
							TMP_TextInfo tMP_TextInfo9 = _003CtextInfo_003E5__2;
							if (_003CtextInfo_003E5__2 == null)
							{
								break;
							}
							TMP_MeshInfo[] meshInfo5 = tMP_TextInfo9.meshInfo;
							if (tMP_TextInfo9.meshInfo == null || (object)vertexJitter.m_TextComponent == null)
							{
								break;
							}
							vertexJitter.m_TextComponent.UpdateGeometry((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref meshInfo5[num34]), num34);
							tMP_TextInfo6 = _003CtextInfo_003E5__2;
							num34++;
							bool flag8 = _003CtextInfo_003E5__2 != null;
							num35 = num34;
							if (!flag8)
							{
								break;
							}
							continue;
						}
						goto IL_103f;
					}
				}
				goto IL_10fb;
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
			_003CAnimateVertexColors_003Ed__11 obj = new _003CAnimateVertexColors_003Ed__11(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		private void ON_TEXT_CHANGED(UnityEngine.Object obj)
		{
			if (obj == m_TextComponent)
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
