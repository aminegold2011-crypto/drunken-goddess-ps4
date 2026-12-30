using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace TMPro.Examples
{
	public class VertexColorCycler : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CAnimateVertexColors_003Ed__3 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public VertexColorCycler _003C_003E4__this;

			private TMP_TextInfo _003CtextInfo_003E5__2;

			private int _003CcurrentCharacter_003E5__3;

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
			public _003CAnimateVertexColors_003Ed__3(int _003C_003E1__state)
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
				//IL_0071: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_005d: Expected I4, but got I8
				//IL_00df: Expected VT, but got Ref
				//IL_046c: Expected I4, but got Obj
				//IL_0170: Expected Obj, but got I4
				//IL_01af: Expected Obj, but got I
				//IL_01bf: Unknown result type (might be due to invalid IL or missing references)
				//IL_01c4: Expected Obj, but got Unknown
				//IL_01f8: Expected VT, but got I
				//IL_0230: Expected Obj, but got I4
				//IL_027f: Expected Obj, but got I4
				//IL_047c: Expected Obj, but got I4
				//IL_0489: Unknown result type (might be due to invalid IL or missing references)
				//IL_048e: Expected I4, but got Unknown
				//IL_0329: Expected Obj, but got I
				//IL_036d: Expected Obj, but got I
				//IL_03ac: Expected Obj, but got I
				VertexColorCycler vertexColorCycler = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag && (nint)obj != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
				}
				else
				{
					_003C_003E1__state = -1;
					vertexColorCycler.m_TextComponent.ForceMeshUpdate();
					TMP_TextInfo textInfo = vertexColorCycler.m_TextComponent.textInfo;
					_003CtextInfo_003E5__2 = textInfo;
					_003CcurrentCharacter_003E5__3 = 0;
					Color color = vertexColorCycler.m_TextComponent.color;
					object obj2 = default;
					Color32 color2 = (Color)(&obj2);
				}
				TMP_TextInfo tMP_TextInfo = _003CtextInfo_003E5__2;
				if (tMP_TextInfo.characterCount != 0)
				{
					TMP_CharacterInfo[] characterInfo = tMP_TextInfo.characterInfo;
					if (_003CcurrentCharacter_003E5__3 < characterInfo.Length)
					{
						TMP_MeshInfo[] meshInfo = tMP_TextInfo.meshInfo;
						object obj3 = _003CcurrentCharacter_003E5__3 * 376;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v371 @ rcx_v12+50+v118 @ rdx_v7 (TMPro.TMP_CharacterInfo[])]");
						if ((nint)0 < (nint)meshInfo.Length)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v371 @ rcx_v12+50+v118 @ rdx_v7 (TMPro.TMP_CharacterInfo[])]");
							object obj4 = (nint)0 * (nint)4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v371 @ rcx_v12+50+v118 @ rdx_v7 (TMPro.TMP_CharacterInfo[])]");
							object obj5 = 0 + obj4;
							TMP_TextInfo tMP_TextInfo2 = _003CtextInfo_003E5__2;
							object obj6 = obj5 + obj5;
							TMP_CharacterInfo[] characterInfo2 = tMP_TextInfo2.characterInfo;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rbx_v7 (TMPro.TMP_MeshInfo[])+58+v141 @ rcx_v14*8]");
							TMP_MeshInfo tMP_MeshInfo = (TMP_MeshInfo)0;
							if (_003CcurrentCharacter_003E5__3 < characterInfo2.Length)
							{
								object obj7 = _003CcurrentCharacter_003E5__3 * 376;
								TMP_TextInfo tMP_TextInfo3 = _003CtextInfo_003E5__2;
								TMP_CharacterInfo[] characterInfo3 = tMP_TextInfo3.characterInfo;
								if (_003CcurrentCharacter_003E5__3 < characterInfo3.Length)
								{
									object obj8 = _003CcurrentCharacter_003E5__3 * 376;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v539 @ rcx_v16+190+v119 @ rdx_v8 (TMPro.TMP_CharacterInfo[])]");
									if ((nint)0 == 0)
									{
										goto IL_046c;
									}
									int num = UnityEngine.Random.Range(0, 255);
									int num2 = UnityEngine.Random.Range(0, 255);
									int num3 = UnityEngine.Random.Range(0, 255);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rcx_v15+64+v102 @ rbp_v6 (TMPro.TMP_CharacterInfo[])]");
									if (0 < (nint)tMP_MeshInfo.normals)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rcx_v15+64+v102 @ rbp_v6 (TMPro.TMP_CharacterInfo[])]");
										object obj9 = (nint)0 + (nint)1;
										Vector3[] normals = tMP_MeshInfo.normals;
										if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj9) < System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals))
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rcx_v15+64+v102 @ rbp_v6 (TMPro.TMP_CharacterInfo[])]");
											object obj10 = (nint)0 + (nint)2;
											Vector3[] normals2 = tMP_MeshInfo.normals;
											if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj10) < System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals2))
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rcx_v15+64+v102 @ rbp_v6 (TMPro.TMP_CharacterInfo[])]");
												object obj11 = (nint)0 + (nint)3;
												Vector3[] normals3 = tMP_MeshInfo.normals;
												if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj11) < System.Runtime.CompilerServices.Unsafe.As<Vector3[], UIntPtr>(ref normals3))
												{
													vertexColorCycler.m_TextComponent.UpdateVertexData(TMP_VertexDataUpdateFlags.Colors32);
													goto IL_046c;
												}
											}
										}
									}
								}
							}
						}
					}
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
				WaitForSeconds waitForSeconds = new WaitForSeconds(0.25f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				goto IL_04b6;
				IL_04b6:
				return true;
				IL_046c:
				object obj12 = _003CcurrentCharacter_003E5__3 + 1;
				int num4 = obj12 % tMP_TextInfo.characterCount;
				_003CcurrentCharacter_003E5__3 = num4;
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(0.05f);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 2;
				goto IL_04b6;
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

		private void Awake()
		{
			TMP_Text component = GetComponent<TMP_Text>();
			m_TextComponent = component;
		}

		private void Start()
		{
			_003CAnimateVertexColors_003Ed__3 obj = new _003CAnimateVertexColors_003Ed__3(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CAnimateVertexColors_003Ed__3))]
		private IEnumerator AnimateVertexColors()
		{
			_003CAnimateVertexColors_003Ed__3 obj = new _003CAnimateVertexColors_003Ed__3(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}
	}
}
