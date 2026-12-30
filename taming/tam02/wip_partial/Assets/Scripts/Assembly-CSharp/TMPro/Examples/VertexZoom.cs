using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class VertexZoom : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass10_0
		{
			public List<float> modifiedCharScale;

			public Comparison<int> _003C_003E9__0;

			internal int _003CAnimateVertexColors_003Eb__0(int a, int b)
			{
				//IL_0073: Expected I4, but got Obj
				if (modifiedCharScale != null)
				{
					float num = modifiedCharScale[a];
					if (modifiedCharScale != null)
					{
						float value = modifiedCharScale[b];
						float num2 = default;
						return num2.CompareTo(value);
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (int)ex;
			}
		}

		[CompilerGenerated]
		private sealed class _003CAnimateVertexColors_003Ed__10 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public VertexZoom _003C_003E4__this;

			private _003C_003Ec__DisplayClass10_0 _003C_003E8__1;

			private TMP_TextInfo _003CtextInfo_003E5__2;

			private TMP_MeshInfo[] _003CcachedMeshInfoVertexData_003E5__3;

			private List<int> _003CscaleSortingOrder_003E5__4;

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
				//IL_0008: Expected Obj, but got Ref
				//IL_007e: Expected I4, but got I8
				//IL_001d: Expected Obj, but got I4
				//IL_0065: Expected I4, but got I8
				//IL_00b6: Expected I, but got Obj
				//IL_00c6: Expected Obj, but got I
				//IL_0271: Expected Obj, but got I4
				//IL_028d: Expected Obj, but got Ref
				//IL_1a8e: Expected I4, but got Obj
				//IL_030c: Expected Obj, but got I4
				//IL_0331: Expected Obj, but got I4
				//IL_0341: Expected Obj, but got I
				//IL_1694: Expected Obj, but got I4
				//IL_169c: Unknown result type (might be due to invalid IL or missing references)
				//IL_16a1: Expected Obj, but got Unknown
				//IL_16b8: Unknown result type (might be due to invalid IL or missing references)
				//IL_16bd: Expected Obj, but got Unknown
				//IL_16ca: Expected VT, but got Obj
				//IL_16d9: Expected Ref, but got VT
				//IL_038f: Expected Obj, but got I
				//IL_039f: Unknown result type (might be due to invalid IL or missing references)
				//IL_03a4: Expected Obj, but got Unknown
				//IL_03c1: Expected VT, but got I
				//IL_0408: Expected Obj, but got I
				//IL_1748: Expected Obj, but got I4
				//IL_1750: Unknown result type (might be due to invalid IL or missing references)
				//IL_1755: Expected Obj, but got Unknown
				//IL_1780: Expected Obj, but got I
				//IL_1780: Expected Obj, but got Ref
				//IL_17ef: Expected Obj, but got I4
				//IL_17f7: Unknown result type (might be due to invalid IL or missing references)
				//IL_17fc: Expected Obj, but got Unknown
				//IL_182c: Expected Obj, but got I
				//IL_182c: Expected Obj, but got Ref
				//IL_04ac: Expected Obj, but got I
				//IL_04bc: Unknown result type (might be due to invalid IL or missing references)
				//IL_04c1: Expected Obj, but got Unknown
				//IL_04de: Expected Obj, but got I
				//IL_0520: Expected Obj, but got I
				//IL_0530: Unknown result type (might be due to invalid IL or missing references)
				//IL_0535: Expected Obj, but got Unknown
				//IL_189b: Expected Obj, but got I4
				//IL_18a3: Unknown result type (might be due to invalid IL or missing references)
				//IL_18a8: Expected Obj, but got Unknown
				//IL_18d3: Expected Obj, but got I
				//IL_18d3: Expected Obj, but got Ref
				//IL_057f: Expected Obj, but got I
				//IL_058f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0594: Expected Obj, but got Unknown
				//IL_05aa: Expected Obj, but got I
				//IL_05f6: Expected Obj, but got I
				//IL_0606: Unknown result type (might be due to invalid IL or missing references)
				//IL_060b: Expected Obj, but got Unknown
				//IL_0621: Expected Obj, but got I
				//IL_1937: Expected Obj, but got Ref
				//IL_0651: Unknown result type (might be due to invalid IL or missing references)
				//IL_0656: Expected Obj, but got Unknown
				//IL_0679: Expected Obj, but got I
				//IL_06c5: Expected Obj, but got I
				//IL_06d5: Unknown result type (might be due to invalid IL or missing references)
				//IL_06da: Expected Obj, but got Unknown
				//IL_06f0: Expected Obj, but got I
				//IL_0720: Unknown result type (might be due to invalid IL or missing references)
				//IL_0725: Expected Obj, but got Unknown
				//IL_0748: Expected Obj, but got I
				//IL_0794: Expected Obj, but got I
				//IL_07a4: Unknown result type (might be due to invalid IL or missing references)
				//IL_07a9: Expected Obj, but got Unknown
				//IL_07bf: Expected Obj, but got I
				//IL_07ef: Unknown result type (might be due to invalid IL or missing references)
				//IL_07f4: Expected Obj, but got Unknown
				//IL_1ae7: Expected VT, but got Ref
				//IL_1ae7: Expected VT, but got Ref
				//IL_1ae7: Expected VT, but got Ref
				//IL_08a8: Expected Obj, but got I
				//IL_08b8: Unknown result type (might be due to invalid IL or missing references)
				//IL_08bd: Expected Obj, but got Unknown
				//IL_08cc: Expected VT, but got Ref
				//IL_08d9: Expected VT, but got Ref
				//IL_08d9: Expected Ref, but got VT
				//IL_0922: Expected Obj, but got I
				//IL_0932: Unknown result type (might be due to invalid IL or missing references)
				//IL_0937: Expected Obj, but got Unknown
				//IL_0961: Expected Obj, but got I
				//IL_099e: Expected Obj, but got I
				//IL_09ae: Unknown result type (might be due to invalid IL or missing references)
				//IL_09b3: Expected Obj, but got Unknown
				//IL_09c2: Expected VT, but got Ref
				//IL_09cf: Expected VT, but got Ref
				//IL_09cf: Expected Ref, but got VT
				//IL_09e9: Expected Obj, but got I
				//IL_0a19: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a1e: Expected Obj, but got Unknown
				//IL_0a55: Expected Obj, but got I
				//IL_0a92: Expected Obj, but got I
				//IL_0aa2: Unknown result type (might be due to invalid IL or missing references)
				//IL_0aa7: Expected Obj, but got Unknown
				//IL_0ab5: Expected VT, but got Ref
				//IL_0ac3: Expected VT, but got Ref
				//IL_0aea: Expected Ref, but got VT
				//IL_0b04: Expected Obj, but got I
				//IL_0b34: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b39: Expected Obj, but got Unknown
				//IL_0b70: Expected Obj, but got I
				//IL_0bad: Expected Obj, but got I
				//IL_0bbd: Unknown result type (might be due to invalid IL or missing references)
				//IL_0bc2: Expected Obj, but got Unknown
				//IL_0bd0: Expected VT, but got Ref
				//IL_0bde: Expected VT, but got Ref
				//IL_0c05: Expected Ref, but got VT
				//IL_0c1f: Expected Obj, but got I
				//IL_0c4f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0c54: Expected Obj, but got Unknown
				//IL_0cba: Expected Obj, but got I
				//IL_0cca: Unknown result type (might be due to invalid IL or missing references)
				//IL_0ccf: Expected Obj, but got Unknown
				//IL_0ce5: Expected Obj, but got I
				//IL_0d27: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d2c: Expected Obj, but got Unknown
				//IL_0d4f: Expected Obj, but got I
				//IL_0d91: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d96: Expected Obj, but got Unknown
				//IL_0dc8: Expected Obj, but got I
				//IL_0e0a: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e0f: Expected Obj, but got Unknown
				//IL_0ec7: Expected Obj, but got I
				//IL_0ed7: Unknown result type (might be due to invalid IL or missing references)
				//IL_0edc: Expected Obj, but got Unknown
				//IL_0ef9: Expected VT, but got I
				//IL_0f40: Expected Obj, but got I
				//IL_0f50: Unknown result type (might be due to invalid IL or missing references)
				//IL_0f55: Expected Obj, but got Unknown
				//IL_0f78: Expected Obj, but got I
				//IL_0f95: Expected VT, but got I
				//IL_0fdc: Expected Obj, but got I
				//IL_100c: Expected Obj, but got I
				//IL_1039: Unknown result type (might be due to invalid IL or missing references)
				//IL_103e: Expected Obj, but got Unknown
				//IL_1061: Expected Obj, but got I
				//IL_108e: Unknown result type (might be due to invalid IL or missing references)
				//IL_1093: Expected Obj, but got Unknown
				//IL_10c3: Expected Obj, but got I
				//IL_10f0: Unknown result type (might be due to invalid IL or missing references)
				//IL_10f5: Expected Obj, but got Unknown
				//IL_1118: Expected Obj, but got I
				//IL_1145: Unknown result type (might be due to invalid IL or missing references)
				//IL_114a: Expected Obj, but got Unknown
				//IL_117a: Expected Obj, but got I
				//IL_11a7: Unknown result type (might be due to invalid IL or missing references)
				//IL_11ac: Expected Obj, but got Unknown
				//IL_11cf: Expected Obj, but got I
				//IL_1203: Expected Obj, but got I
				//IL_120c: Unknown result type (might be due to invalid IL or missing references)
				//IL_1211: Expected Obj, but got Unknown
				//IL_12c3: Expected Obj, but got I
				//IL_12d3: Unknown result type (might be due to invalid IL or missing references)
				//IL_12d8: Expected Obj, but got Unknown
				//IL_12f5: Expected VT, but got I
				//IL_133c: Expected Obj, but got I
				//IL_134c: Unknown result type (might be due to invalid IL or missing references)
				//IL_1351: Expected Obj, but got Unknown
				//IL_136e: Expected VT, but got I
				//IL_13c2: Expected Obj, but got I
				//IL_13fc: Expected Obj, but got I
				//IL_1443: Expected Obj, but got I
				//IL_147d: Expected Obj, but got I
				//IL_14c4: Expected Obj, but got I
				//IL_14fe: Expected Obj, but got I
				//IL_1551: Expected Obj, but got I
				//IL_1561: Expected Obj, but got I
				//IL_1571: Expected VT, but got I
				object obj2 = default;
				object obj = (object)(&obj2);
				VertexZoom vertexZoom = _003C_003E4__this;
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
					_003C_003Ec__DisplayClass10_0 obj4 = new _003C_003Ec__DisplayClass10_0();
					_003C_003E8__1 = obj4;
					TMP_Text textComponent = vertexZoom.m_TextComponent;
					nint num = (nint)textComponent;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1987 @ r9_v24 (Il2CppClass<TMPro.TMP_Text>)+7E0]");
					object obj5 = 0;
					textComponent.ForceMeshUpdate();
					TMP_TextInfo textInfo = vertexZoom.m_TextComponent.textInfo;
					_003CtextInfo_003E5__2 = textInfo;
					TMP_MeshInfo[] array = _003CtextInfo_003E5__2.CopyMeshInfoVertexData();
					_003CcachedMeshInfoVertexData_003E5__3 = array;
					_003C_003Ec__DisplayClass10_0 obj6 = _003C_003E8__1;
					List<float> list = (obj6.modifiedCharScale = new List<float>());
					List<int> list2 = (_003CscaleSortingOrder_003E5__4 = new List<int>());
					vertexZoom.hasTextChanged = true;
					List<float> list3 = list;
					List<int> list4 = list2;
				}
				if (vertexZoom.hasTextChanged)
				{
					TMP_MeshInfo[] array2 = _003CtextInfo_003E5__2.CopyMeshInfoVertexData();
					_003CcachedMeshInfoVertexData_003E5__3 = array2;
					vertexZoom.hasTextChanged = false;
				}
				TMP_TextInfo tMP_TextInfo = _003CtextInfo_003E5__2;
				_ = tMP_TextInfo.characterCount;
				if (tMP_TextInfo.characterCount != 0)
				{
					_003C_003Ec__DisplayClass10_0 obj7 = _003C_003E8__1;
					List<float> list5 = obj7.modifiedCharScale;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v417 @ rcx_v11 (System.Collections.Generic.List`1<System.Single>)+1C]");
					_ = (nint)0 + (nint)1;
					_ = 0;
					List<int> list6 = _003CscaleSortingOrder_003E5__4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v418 @ rcx_v12 (System.Collections.Generic.List`1<System.Int32>)+1C]");
					_ = (nint)0 + (nint)1;
					_ = 0;
					if (tMP_TextInfo.characterCount <= 0)
					{
						goto IL_1576;
					}
					object obj8 = 0;
					int num2 = 0;
					object obj17 = default;
					object obj45 = default;
					Vector3 vector = default;
					object obj46 = default;
					object obj49 = default;
					object obj55 = default;
					while (true)
					{
						TMP_TextInfo tMP_TextInfo2 = _003CtextInfo_003E5__2;
						object obj9 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 96));
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002EA0");
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+1D0]");
						if ((nint)0 != 0)
						{
							TMP_TextInfo tMP_TextInfo3 = _003CtextInfo_003E5__2;
							TMP_CharacterInfo[] characterInfo = tMP_TextInfo3.characterInfo;
							if (num2 >= characterInfo.Length)
							{
								break;
							}
							object obj10 = num2 * 376;
							TMP_TextInfo tMP_TextInfo4 = _003CtextInfo_003E5__2;
							TMP_CharacterInfo[] characterInfo2 = tMP_TextInfo4.characterInfo;
							object obj11 = num2 * 376;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							List<int> list4 = (List<int>)0;
							TMP_MeshInfo[] array3 = _003CcachedMeshInfoVertexData_003E5__3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)array3.Length)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj12 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj13 = 0 + obj12;
							object obj14 = obj13 + obj13;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v361 @ rdx_v33 (TMPro.TMP_MeshInfo[])+30+v422 @ rcx_v45*8]");
							TMP_MeshInfo tMP_MeshInfo = (TMP_MeshInfo)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							if (0 >= (nint)tMP_MeshInfo.normals)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj15 = (nint)0 + (nint)2;
							Vector3[] normals = tMP_MeshInfo.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj15) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals))
							{
								break;
							}
							object obj16 = obj17 + obj17;
							float num3 = (float)obj16 * 0.5f;
							TMP_TextInfo tMP_TextInfo5 = _003CtextInfo_003E5__2;
							TMP_MeshInfo[] meshInfo = tMP_TextInfo5.meshInfo;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)meshInfo.Length)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj18 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj19 = 0 + obj18;
							object obj20 = obj19 + obj19;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v301 @ rdi_v12 (TMPro.TMP_MeshInfo[])+30+v1404 @ rcx_v48*8]");
							List<float> list3 = (List<float>)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							if (0 >= (nint)tMP_MeshInfo.normals)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj21 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj22 = 0 + obj21;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							nint num4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if (num4 >= 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj23 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj24 = 0 + obj23;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj25 = (nint)0 + (nint)1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v362 @ rdx_v34 (TMPro.TMP_MeshInfo)+28+v424 @ rcx_v49*4]");
							_ = 0;
							Vector3[] normals2 = tMP_MeshInfo.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj25) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals2))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj26 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj27 = 0 + obj26;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj28 = (nint)0 + (nint)1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj28 >= 0)
							{
								break;
							}
							object obj29 = obj28 * 2;
							object obj30 = obj28 + obj29;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj31 = (nint)0 + (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v362 @ rdx_v34 (TMPro.TMP_MeshInfo)+34+v1406 @ rcx_v51*4]");
							_ = 0;
							Vector3[] normals3 = tMP_MeshInfo.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj31) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals3))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj32 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj33 = 0 + obj32;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj34 = (nint)0 + (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj34 >= 0)
							{
								break;
							}
							object obj35 = obj34 * 2;
							object obj36 = obj34 + obj35;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj37 = (nint)0 + (nint)3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v362 @ rdx_v34 (TMPro.TMP_MeshInfo)+40+v1408 @ rcx_v53*4]");
							_ = 0;
							Vector3[] normals4 = tMP_MeshInfo.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj37) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals4))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj38 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj39 = 0 + obj38;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj40 = (nint)0 + (nint)3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj40 >= 0)
							{
								break;
							}
							object obj41 = obj40 * 2;
							object obj42 = obj40 + obj41;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v362 @ rdx_v34 (TMPro.TMP_MeshInfo)+4C+v1410 @ rcx_v55*4]");
							_ = 0;
							float item = UnityEngine.Random.Range(1f, 1.5f);
							_003C_003Ec__DisplayClass10_0 obj43 = _003C_003E8__1;
							obj43.modifiedCharScale.Add(item);
							_003C_003Ec__DisplayClass10_0 obj44 = _003C_003E8__1;
							List<float> list7 = obj44.modifiedCharScale;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v363 @ rdx_v35 (System.Collections.Generic.List`1<System.Single>)+18]");
							int item2 = (int)(-1);
							_003CscaleSortingOrder_003E5__4.Add(item2);
							Matrix4x4 matrix4x = Matrix4x4.TRS((Vector3)(&obj45), (Quaternion)(&vector), (Vector3)(&obj46));
							_ = matrix4x.m00;
							_ = matrix4x.m01;
							_ = matrix4x.m02;
							_ = matrix4x.m03;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							nint num5 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if (num5 >= 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj47 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj48 = 0 + obj47;
							Matrix4x4 matrix4x2 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
							Vector3 vector2 = ((Matrix4x4*)matrix4x2)->MultiplyPoint3x4((Vector3)(&obj49));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							nint num6 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if (num6 >= 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj50 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj51 = 0 + obj50;
							_ = vector2.x;
							_ = vector2.z;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj52 = (nint)0 + (nint)1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj52 >= 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj53 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj54 = 0 + obj53;
							Matrix4x4 matrix4x3 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
							Vector3 vector3 = ((Matrix4x4*)matrix4x3)->MultiplyPoint3x4((Vector3)(&obj55));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj56 = (nint)0 + (nint)1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj56 >= 0)
							{
								break;
							}
							object obj57 = obj56 * 2;
							object obj58 = obj56 + obj57;
							_ = vector3.x;
							_ = vector3.z;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj59 = (nint)0 + (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj59 >= 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj60 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj61 = 0 + obj60;
							Vector3 point = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
							Matrix4x4 matrix4x4 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+38+v2362 @ rax_v78*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+40+v2362 @ rax_v78*4]");
							_ = 0;
							Vector3 vector4 = ((Matrix4x4*)matrix4x4)->MultiplyPoint3x4(point);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj62 = (nint)0 + (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj62 >= 0)
							{
								break;
							}
							object obj63 = obj62 * 2;
							object obj64 = obj62 + obj63;
							_ = vector4.x;
							_ = vector4.z;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj65 = (nint)0 + (nint)3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj65 >= 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj66 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj67 = 0 + obj66;
							Vector3 point2 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 112));
							Matrix4x4 matrix4x5 = (Matrix4x4)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+44+v2368 @ rax_v83*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+4C+v2368 @ rax_v83*4]");
							_ = 0;
							Vector3 vector5 = ((Matrix4x4*)matrix4x5)->MultiplyPoint3x4(point2);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj68 = (nint)0 + (nint)3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj68 >= 0)
							{
								break;
							}
							object obj69 = obj68 * 2;
							object obj70 = obj68 + obj69;
							_ = vector5.x;
							_ = vector5.z;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							nint num7 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if (num7 >= 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj71 = (nint)0 * (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj72 = 0 + obj71;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj73 = (nint)0 + (nint)1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+28+v1419 @ rcx_v75*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj73 >= 0)
							{
								break;
							}
							object obj74 = obj73 * 2;
							object obj75 = obj73 + obj74;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj76 = (nint)0 + (nint)2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+28+v1420 @ rcx_v76*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj76 >= 0)
							{
								break;
							}
							object obj77 = obj76 * 2;
							object obj78 = obj76 + obj77;
							float num8 = num3 + (float)obj17;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj79 = (nint)0 + (nint)3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+28+v1421 @ rcx_v77*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+18]");
							if ((nint)obj79 >= 0)
							{
								break;
							}
							object obj80 = obj79 * 2;
							object obj81 = obj79 + obj80;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+28+v428 @ rcx_v78*4]");
							_ = 0;
							TMP_MeshInfo[] array4 = _003CcachedMeshInfoVertexData_003E5__3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)array4.Length)
							{
								break;
							}
							TMP_TextInfo tMP_TextInfo6 = _003CtextInfo_003E5__2;
							TMP_MeshInfo[] meshInfo2 = tMP_TextInfo6.meshInfo;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)meshInfo2.Length)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj82 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj83 = 0 + obj82;
							object obj84 = obj83 + obj83;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v314 @ r8_v33 (TMPro.TMP_MeshInfo[])+48+v429 @ rcx_v80*8]");
							TMP_MeshInfo tMP_MeshInfo2 = (TMP_MeshInfo)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							if (0 >= (nint)tMP_MeshInfo2.normals)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj85 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj86 = 0 + obj85;
							object obj87 = obj86 + obj86;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj88 = (nint)0 + (nint)2;
							object obj5 = obj88 + obj88;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rdx_v45 (TMPro.TMP_MeshInfo[])+48+v430 @ rcx_v82*8]");
							TMP_MeshInfo tMP_MeshInfo3 = (TMP_MeshInfo)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							if (0 >= (nint)tMP_MeshInfo3.normals)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj89 = (nint)0 + (nint)2;
							object obj90 = obj89 + obj89;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v315 @ r8_v34 (TMPro.TMP_MeshInfo)+v2054 @ r9_v14*8]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj91 = (nint)0 + (nint)1;
							Vector3[] normals5 = tMP_MeshInfo2.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj91) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals5))
							{
								break;
							}
							object obj92 = obj91 + 2;
							object obj93 = obj92 + obj92;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj94 = (nint)0 + (nint)1;
							Vector3[] normals6 = tMP_MeshInfo3.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj94) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals6))
							{
								break;
							}
							object obj95 = obj94 + 2;
							object obj96 = obj95 + obj95;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v315 @ r8_v34 (TMPro.TMP_MeshInfo)+v1422 @ rcx_v84*8]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj97 = (nint)0 + (nint)2;
							Vector3[] normals7 = tMP_MeshInfo2.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj97) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals7))
							{
								break;
							}
							object obj98 = obj97 + 2;
							object obj99 = obj98 + obj98;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj100 = (nint)0 + (nint)2;
							Vector3[] normals8 = tMP_MeshInfo3.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj100) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals8))
							{
								break;
							}
							object obj101 = obj100 + 2;
							object obj102 = obj101 + obj101;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v315 @ r8_v34 (TMPro.TMP_MeshInfo)+v1423 @ rcx_v86*8]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj103 = (nint)0 + (nint)3;
							Vector3[] normals9 = tMP_MeshInfo2.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj103) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals9))
							{
								break;
							}
							object obj104 = obj103 + 2;
							object obj105 = obj104 + obj104;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj106 = (nint)0 + (nint)3;
							Vector3[] normals10 = tMP_MeshInfo3.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj106) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals10))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v315 @ r8_v34 (TMPro.TMP_MeshInfo)+v431 @ rcx_v88*8]");
							obj8 = 0;
							object obj107 = obj106 + 2;
							object obj108 = obj107 + obj107;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v315 @ r8_v34 (TMPro.TMP_MeshInfo)+v431 @ rcx_v88*8]");
							_ = 0;
							TMP_MeshInfo[] array5 = _003CcachedMeshInfoVertexData_003E5__3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)array5.Length)
							{
								break;
							}
							TMP_TextInfo tMP_TextInfo7 = _003CtextInfo_003E5__2;
							TMP_MeshInfo[] meshInfo3 = tMP_TextInfo7.meshInfo;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							if ((nint)0 >= (nint)meshInfo3.Length)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj109 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj110 = 0 + obj109;
							object obj111 = obj110 + obj110;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v316 @ r8_v35 (TMPro.TMP_MeshInfo[])+58+v432 @ rcx_v90*8]");
							TMP_MeshInfo tMP_MeshInfo4 = (TMP_MeshInfo)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							if (0 >= (nint)tMP_MeshInfo4.normals)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj112 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2185 @ rcx_v42+50+v269 @ r15_v12 (TMPro.TMP_CharacterInfo[])]");
							object obj113 = 0 + obj112;
							object obj114 = obj113 + obj113;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v369 @ rdx_v48 (TMPro.TMP_MeshInfo[])+58+v433 @ rcx_v92*8]");
							TMP_MeshInfo tMP_MeshInfo5 = (TMP_MeshInfo)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							if (0 >= (nint)tMP_MeshInfo5.normals)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v317 @ r8_v36 (TMPro.TMP_MeshInfo)+20+v2055 @ rbx_v11 (System.Collections.Generic.List`1<System.Int32>)*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj115 = (nint)0 + (nint)1;
							Vector3[] normals11 = tMP_MeshInfo4.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj115) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals11))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj116 = (nint)0 + (nint)1;
							Vector3[] normals12 = tMP_MeshInfo5.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj116) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals12))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v317 @ r8_v36 (TMPro.TMP_MeshInfo)+20+v1400 @ rax_v105*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj117 = (nint)0 + (nint)2;
							Vector3[] normals13 = tMP_MeshInfo4.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj117) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals13))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj118 = (nint)0 + (nint)2;
							Vector3[] normals14 = tMP_MeshInfo5.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj118) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals14))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v317 @ r8_v36 (TMPro.TMP_MeshInfo)+20+v1401 @ rax_v107*4]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj119 = (nint)0 + (nint)3;
							Vector3[] normals15 = tMP_MeshInfo4.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj119) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals15))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v421 @ rcx_v43+64+v2187 @ rdx_v32 (TMPro.TMP_CharacterInfo[])]");
							object obj120 = (nint)0 + (nint)3;
							Vector3[] normals16 = tMP_MeshInfo5.normals;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj120) >= System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals16))
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v317 @ r8_v36 (TMPro.TMP_MeshInfo)+20+v1402 @ rax_v109*4]");
							_ = 0;
							obj46 = obj17;
							obj45 = obj17;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+2C+v2356 @ rax_v73*4]");
							obj55 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+20+v2351 @ rax_v68*4]");
							obj49 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2052 @ rdi_v10 (System.Collections.Generic.List`1<System.Single>)+20+v428 @ rcx_v78*4]");
							vector = (Vector3)0;
						}
						num2++;
						int num9 = num2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+290]");
						if ((nint)num9 < (nint)0)
						{
							continue;
						}
						goto IL_1576;
					}
					goto IL_1a80;
				}
				WaitForSeconds waitForSeconds = new WaitForSeconds(0.25f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				goto IL_1aa6;
				IL_1576:
				TMP_TextInfo tMP_TextInfo8 = _003CtextInfo_003E5__2;
				int num10 = 0;
				int num11 = 0;
				while (true)
				{
					TMP_MeshInfo[] meshInfo4 = tMP_TextInfo8.meshInfo;
					if (num11 >= meshInfo4.Length)
					{
						break;
					}
					_003C_003Ec__DisplayClass10_0 obj121 = _003C_003E8__1;
					Comparison<int> comparison = obj121._003C_003E9__0;
					if (obj121._003C_003E9__0 == null)
					{
						object obj122 = _003C_003E8__1;
						Comparison<int> comparison2 = (int a, int b) =>
						{
							//IL_0073: Expected I4, but got Obj
							if (_003C_003E8__1.modifiedCharScale != null)
							{
								float num12 = _003C_003E8__1.modifiedCharScale[a];
								if (_003C_003E8__1.modifiedCharScale != null)
								{
									float value = _003C_003E8__1.modifiedCharScale[b];
									float num13 = default;
									return num13.CompareTo(value);
								}
							}
							NullReferenceException ex2 = new NullReferenceException();
							return (int)ex2;
						};
						comparison = comparison2;
					}
					_003CscaleSortingOrder_003E5__4.Sort(comparison);
					TMP_TextInfo tMP_TextInfo9 = _003CtextInfo_003E5__2;
					TMP_MeshInfo[] meshInfo5 = tMP_TextInfo9.meshInfo;
					if (num10 < meshInfo5.Length)
					{
						object obj123 = num10 * 4;
						object obj124 = num10 + obj123;
						object obj125 = obj124 << 4;
						object obj126 = obj125 + 32;
						TMP_MeshInfo tMP_MeshInfo6 = (TMP_MeshInfo)(obj126 + (object)meshInfo5);
						((TMP_MeshInfo*)tMP_MeshInfo6)->SortGeometry(_003CscaleSortingOrder_003E5__4);
						TMP_TextInfo tMP_TextInfo10 = _003CtextInfo_003E5__2;
						TMP_MeshInfo[] meshInfo6 = tMP_TextInfo10.meshInfo;
						if (num10 < meshInfo6.Length)
						{
							TMP_TextInfo tMP_TextInfo11 = _003CtextInfo_003E5__2;
							TMP_MeshInfo[] meshInfo7 = tMP_TextInfo11.meshInfo;
							object obj127 = num10 * 4;
							object obj128 = num10 + obj127;
							object obj129 = obj128 + obj128;
							ref TMP_MeshInfo reference = ref meshInfo6[num10];
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v338 @ r9_v7 (TMPro.TMP_MeshInfo[])+30+v2232 @ rdx_v15*8]");
							((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref reference)).vertices = (Vector3[])0;
							TMP_TextInfo tMP_TextInfo12 = _003CtextInfo_003E5__2;
							TMP_MeshInfo[] meshInfo8 = tMP_TextInfo12.meshInfo;
							if (num10 < meshInfo8.Length)
							{
								TMP_TextInfo tMP_TextInfo13 = _003CtextInfo_003E5__2;
								TMP_MeshInfo[] meshInfo9 = tMP_TextInfo13.meshInfo;
								object obj130 = num10 * 4;
								object obj131 = num10 + obj130;
								object obj132 = obj131 + obj131;
								ref TMP_MeshInfo reference2 = ref meshInfo8[num10];
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r10_v4 (TMPro.TMP_MeshInfo[])+48+v2255 @ r8_v15*8]");
								((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref reference2)).SetUVs(0, (Vector4[])0);
								TMP_TextInfo tMP_TextInfo14 = _003CtextInfo_003E5__2;
								TMP_MeshInfo[] meshInfo10 = tMP_TextInfo14.meshInfo;
								if (num10 < meshInfo10.Length)
								{
									TMP_TextInfo tMP_TextInfo15 = _003CtextInfo_003E5__2;
									TMP_MeshInfo[] meshInfo11 = tMP_TextInfo15.meshInfo;
									object obj133 = num10 * 4;
									object obj134 = num10 + obj133;
									object obj135 = obj134 + obj134;
									ref TMP_MeshInfo reference3 = ref meshInfo10[num10];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v340 @ r9_v9 (TMPro.TMP_MeshInfo[])+58+v2278 @ rdx_v21*8]");
									((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref reference3)).colors32 = (Color32[])0;
									TMP_TextInfo tMP_TextInfo16 = _003CtextInfo_003E5__2;
									TMP_MeshInfo[] meshInfo12 = tMP_TextInfo16.meshInfo;
									if (num10 < meshInfo12.Length)
									{
										vertexZoom.m_TextComponent.UpdateGeometry((Mesh)System.Runtime.CompilerServices.Unsafe.AsPointer(ref meshInfo12[num10]), num10);
										tMP_TextInfo8 = _003CtextInfo_003E5__2;
										num10++;
										bool flag2 = _003CtextInfo_003E5__2 != null;
										num11 = num10;
										if (!flag2)
										{
											throw new NullReferenceException();
										}
										continue;
									}
								}
							}
						}
					}
					goto IL_1a80;
				}
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(0.1f);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 2;
				goto IL_1aa6;
				IL_1aa6:
				return true;
				IL_1a80:
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (byte)(int)ex != 0;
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
			if (obj == m_TextComponent)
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
