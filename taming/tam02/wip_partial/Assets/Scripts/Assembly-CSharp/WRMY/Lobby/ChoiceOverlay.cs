using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class ChoiceOverlay : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass12_0
		{
			public ChoiceOverlay overlay;
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass12_1
		{
			public int index;

			public _003C_003Ec__DisplayClass12_0 CS_0024_003C_003E8__locals1;

			internal void _003CShow_003Eb__0()
			{
				_003C_003Ec__DisplayClass12_0 obj = CS_0024_003C_003E8__locals1;
				ChoiceOverlay choiceOverlay = obj.overlay;
				ChoiceOverlay choiceOverlay2 = obj.overlay;
				int index = this.index;
				if (choiceOverlay._picked)
				{
					return;
				}
				choiceOverlay._picked = true;
				choiceOverlay._group.interactable = false;
				Action done = () =>
				{
					//IL_0070: Expected Obj, but got I
					//IL_0080: Expected Obj, but got I
					//IL_0090: Expected Obj, but got I
					GameObject gameObject = choiceOverlay2.gameObject;
					UnityEngine.Object.Destroy(gameObject);
					ChoiceOverlay choiceOverlay3 = choiceOverlay2;
					Action<int> onPick = choiceOverlay3._onPick;
					if (choiceOverlay3._onPick != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v7 (System.Action`1<System.Int32>)+18]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v7 (System.Action`1<System.Int32>)+28]");
						object obj3 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v7 (System.Action`1<System.Int32>)+40]");
						object obj4 = 0;
						int num = index;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v97 @ rax_v7 (should have been resolved before IL gen)");
					}
				};
				IEnumerator routine = obj.overlay.Fade(0f, done);
				Coroutine coroutine = obj.overlay.StartCoroutine(routine);
			}
		}

		[CompilerGenerated]
		private sealed class _003CFade_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChoiceOverlay _003C_003E4__this;

			public float target;

			public Action done;

			private float _003Cfrom_003E5__2;

			private float _003Ct_003E5__3;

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
			public _003CFade_003Ed__14(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_003b: Expected I4, but got I8
				//IL_00e3: Expected I4, but got I8
				//IL_0290: Expected I4, but got Obj
				//IL_01ad: Expected F4, but got I4
				ChoiceOverlay choiceOverlay = _003C_003E4__this;
				float num;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null && (object)choiceOverlay._group != null)
					{
						float alpha = choiceOverlay._group.alpha;
						_003Cfrom_003E5__2 = alpha;
						_003Ct_003E5__3 = 0f;
						num = _003Ct_003E5__3;
						goto IL_0126;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0290;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					num = (_003Ct_003E5__3 = unscaledDeltaTime + _003Ct_003E5__3);
					if ((object)_003C_003E4__this != null)
					{
						goto IL_0126;
					}
				}
				goto IL_0282;
				IL_0290:
				return false;
				IL_0282:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0126:
				if (0.18f > num)
				{
					float num2 = _003Ct_003E5__3 / 0.18f;
					if (!(0f > num2))
					{
						if (num2 > 1f)
						{
							num2 = 1f;
						}
					}
					else
					{
						num2 = 0f;
					}
					if ((object)choiceOverlay._group != null)
					{
						float num3 = target - _003Cfrom_003E5__2;
						float num4 = num3 * num2;
						float alpha2 = num4 + _003Cfrom_003E5__2;
						choiceOverlay._group.alpha = alpha2;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)choiceOverlay._group != null)
				{
					choiceOverlay._group.alpha = target;
					Action action = done;
					if (done != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v142.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
					goto IL_0290;
				}
				goto IL_0282;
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

		private const float RowHeight = 90f;

		private const float RowWidth = 810f;

		private const float Gap = 26f;

		private const float FadeTime = 0.18f;

		private const float RowsCenterY = -60f;

		private const float TitleGap = 46f;

		private static readonly Color TextColor;

		private static readonly Color DisabledRowColor;

		private static readonly Color DisabledTextColor;

		private Action<int> _onPick;

		private bool _picked;

		private CanvasGroup _group;

		public unsafe static ChoiceOverlay Show(Transform layer, Sprite rowSprite, Font font, IList<string> labels, Action<int> onPick, string title = null, IList<bool> enabled = null)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0021: Expected VT, but got Obj
			//IL_004f: Expected VT, but got Obj
			//IL_0082: Expected I, but got Obj
			//IL_0092: Expected Obj, but got I
			//IL_00bb: Expected VT, but got Obj
			//IL_010c: Expected VT, but got Obj
			//IL_013a: Expected I, but got Obj
			//IL_014a: Expected Obj, but got I
			//IL_01fa: Expected VT, but got Obj
			//IL_0247: Expected VT, but got Obj
			//IL_1cfa: Expected I, but got Obj
			//IL_02d7: Expected VT, but got Obj
			//IL_1d15: Expected VT, but got F4
			//IL_1d22: Expected VT, but got F4
			//IL_1d2f: Expected VT, but got F4
			//IL_0344: Expected VT, but got Obj
			//IL_0385: Expected VT, but got Obj
			//IL_0465: Expected VT, but got Obj
			//IL_0431: Expected VT, but got F4
			//IL_048d: Expected VT, but got Ref
			//IL_1d7a: Expected Obj, but got I
			//IL_1d82: Expected VT, but got Obj
			//IL_04a7: Expected VT, but got F4
			//IL_04ce: Expected VT, but got Obj
			//IL_0552: Expected Obj, but got I
			//IL_055a: Expected VT, but got Obj
			//IL_0576: Unknown result type (might be due to invalid IL or missing references)
			//IL_057b: Expected VT, but got Unknown
			//IL_05fc: Expected VT, but got Obj
			//IL_0644: Expected VT, but got Obj
			//IL_0660: Expected F4, but got I4
			//IL_067d: Expected VT, but got Obj
			//IL_06b0: Expected I, but got Obj
			//IL_06c0: Expected Obj, but got I
			//IL_06e2: Expected F4, but got I4
			//IL_0745: Expected VT, but got Obj
			//IL_0773: Expected I, but got Obj
			//IL_0783: Expected Obj, but got I
			//IL_07a5: Expected F4, but got I4
			//IL_0829: Expected F4, but got I4
			//IL_0847: Expected VT, but got Obj
			//IL_087a: Expected F4, but got I4
			//IL_089d: Expected VT, but got Obj
			//IL_1df4: Expected F4, but got I4
			//IL_1e0f: Expected I, but got Obj
			//IL_0932: Expected F4, but got I4
			//IL_0942: Expected Obj, but got I
			//IL_094a: Expected VT, but got Obj
			//IL_0960: Expected I, but got Obj
			//IL_0970: Expected VT, but got I
			//IL_0980: Expected Obj, but got I
			//IL_098d: Expected VT, but got Ref
			//IL_09a4: Expected Obj, but got I
			//IL_09c8: Expected VT, but got I
			//IL_1e35: Expected F4, but got I4
			//IL_09ef: Expected Obj, but got I
			//IL_09f8: Expected VT, but got Obj
			//IL_0a1f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0a24: Expected Obj, but got Unknown
			//IL_0a84: Expected Obj, but got I
			//IL_0a99: Expected F4, but got I4
			//IL_2146: Expected I, but got Obj
			//IL_0ac9: Expected VT, but got Obj
			//IL_0ae4: Expected VT, but got F4
			//IL_0aed: Expected F4, but got I4
			//IL_0b08: Expected VT, but got Obj
			//IL_10e0: Expected Obj, but got I
			//IL_107a: Expected Obj, but got I
			//IL_1be4: Expected VT, but got F4
			//IL_1bfa: Expected VT, but got Obj
			//IL_1f0c: Expected Obj, but got I4
			//IL_11ef: Expected Obj, but got I4
			//IL_1205: Expected Obj, but got I
			//IL_120e: Unknown result type (might be due to invalid IL or missing references)
			//IL_1213: Expected Obj, but got Unknown
			//IL_121b: Unknown result type (might be due to invalid IL or missing references)
			//IL_1220: Expected Obj, but got Unknown
			//IL_1132: Expected VT, but got F4
			//IL_114d: Expected VT, but got Obj
			//IL_0b3b: Expected I, but got Obj
			//IL_0b4b: Expected Obj, but got I
			//IL_0b6c: Expected VT, but got F4
			//IL_0b75: Expected F4, but got I4
			//IL_0bd6: Expected VT, but got Obj
			//IL_1c28: Expected Obj, but got I4
			//IL_1175: Expected I4, but got Obj
			//IL_123c: Expected Obj, but got I4
			//IL_0c04: Expected I, but got Obj
			//IL_0c14: Expected Obj, but got I
			//IL_0c35: Expected VT, but got F4
			//IL_0c3e: Expected F4, but got I4
			//IL_0c9f: Expected VT, but got Obj
			//IL_1255: Expected VT, but got Obj
			//IL_1270: Expected VT, but got F4
			//IL_1288: Expected VT, but got Obj
			//IL_0ccd: Expected I, but got Obj
			//IL_0cdd: Expected Obj, but got I
			//IL_0cfe: Expected VT, but got F4
			//IL_0d07: Expected F4, but got I4
			//IL_12bb: Expected I, but got Obj
			//IL_12ec: Expected VT, but got F4
			//IL_0d88: Expected VT, but got F4
			//IL_0d91: Expected F4, but got I4
			//IL_0daf: Expected VT, but got Obj
			//IL_134a: Expected VT, but got Obj
			//IL_0de1: Expected VT, but got F4
			//IL_0dea: Expected F4, but got I4
			//IL_0e0d: Expected VT, but got Obj
			//IL_1378: Expected I, but got Obj
			//IL_1388: Expected Obj, but got I
			//IL_13a9: Expected VT, but got F4
			//IL_1407: Expected VT, but got Obj
			//IL_1ecd: Expected VT, but got F4
			//IL_1ed6: Expected F4, but got I4
			//IL_1ef1: Expected I, but got Obj
			//IL_0e76: Expected VT, but got F4
			//IL_1435: Expected I, but got Obj
			//IL_1445: Expected Obj, but got I
			//IL_1466: Expected VT, but got F4
			//IL_0e88: Expected VT, but got F4
			//IL_0e95: Expected VT, but got F4
			//IL_0ea7: Expected VT, but got F4
			//IL_0ed4: Expected VT, but got F4
			//IL_14e3: Expected VT, but got F4
			//IL_1500: Expected VT, but got Obj
			//IL_0efd: Expected VT, but got F4
			//IL_0f0d: Expected Obj, but got I
			//IL_0f15: Expected VT, but got Obj
			//IL_1532: Expected VT, but got F4
			//IL_1555: Expected VT, but got Obj
			//IL_0f2b: Expected I, but got Obj
			//IL_0f3b: Expected Obj, but got I
			//IL_0f50: Expected Obj, but got I
			//IL_0f65: Expected Obj, but got I
			//IL_0f85: Expected VT, but got Ref
			//IL_0f9b: Expected I, but got Obj
			//IL_0fab: Expected Obj, but got I
			//IL_0fe2: Expected VT, but got F4
			//IL_0fe8: Expected Obj, but got I
			//IL_0ff0: Expected VT, but got Obj
			//IL_1ff1: Expected VT, but got F4
			//IL_200c: Expected I, but got Obj
			//IL_100b: Expected VT, but got Ref
			//IL_1018: Expected VT, but got F4
			//IL_1028: Expected VT, but got I
			//IL_15be: Expected VT, but got F4
			//IL_15d0: Expected VT, but got F4
			//IL_15dd: Expected VT, but got F4
			//IL_15ef: Expected VT, but got F4
			//IL_162b: Expected VT, but got F4
			//IL_1654: Expected VT, but got F4
			//IL_1664: Expected Obj, but got I
			//IL_166c: Expected VT, but got Obj
			//IL_168f: Expected Obj, but got I
			//IL_16a6: Expected Obj, but got I
			//IL_2034: Expected F4, but got VT
			//IL_221c: Expected VT, but got F4
			//IL_2227: Expected Obj, but got I
			//IL_222f: Expected VT, but got Obj
			//IL_16d0: Expected I, but got Obj
			//IL_16e0: Expected Obj, but got I
			//IL_16ed: Expected VT, but got Ref
			//IL_16fd: Expected VT, but got I
			//IL_2070: Expected I, but got Obj
			//IL_2080: Expected Obj, but got I
			//IL_208d: Expected VT, but got Ref
			//IL_173a: Expected VT, but got Ref
			//IL_174a: Expected VT, but got I
			//IL_179b: Expected Obj, but got I
			//IL_1818: Expected Obj, but got I
			//IL_182d: Expected VT, but got Obj
			//IL_188b: Expected VT, but got Obj
			//IL_18b1: Expected VT, but got Obj
			//IL_18e4: Expected I, but got Obj
			//IL_18f4: Expected Obj, but got I
			//IL_1966: Expected VT, but got Obj
			//IL_1994: Expected I, but got Obj
			//IL_19a4: Expected Obj, but got I
			//IL_1a4c: Expected VT, but got Obj
			//IL_1a99: Expected VT, but got Obj
			//IL_2114: Expected I, but got Obj
			//IL_1b26: Expected Obj, but got I
			//IL_1b47: Expected Obj, but got I4
			//IL_1b5e: Expected VT, but got I4
			//IL_1b8e: Expected Obj, but got I
			//IL_2139: Expected F4, but got VT
			//IL_225a: Expected VT, but got Ref
			//IL_2284: Expected Obj, but got I4
			//IL_2294: Expected Obj, but got I
			//IL_22a4: Expected VT, but got F4
			//IL_22ac: Expected I4, but got Obj
			//IL_212b: Expected F4, but got VT
			object obj2 = default;
			object obj = (object)(&obj2);
			_003C_003Ec__DisplayClass12_0 obj3 = new _003C_003Ec__DisplayClass12_0();
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			IList<string> list = labels;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (flag)
			{
				goto IL_1c4d;
			}
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rdx_v207 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj4 = default;
				bool flag2 = obj4 == null;
				list = labels;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			GameObject gameObject;
			Transform transform2;
			UnityEngine.Object obj7;
			Font font2;
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1230 @ rdx_v205 (Il2CppClass<System.Type[]>)+40]");
					object obj5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj6 = default;
					bool flag3 = obj6 == null;
					list = labels;
					Type type2 = typeFromHandle2;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type3 = default;
						throw type3;
					}
				}
				if (array.Length > 1)
				{
					array[1] = typeFromHandle2;
					gameObject = new GameObject("ChoiceOverlay", array);
					bool flag4 = (object)gameObject == null;
					font2 = (Font)(object)array;
					list = null;
					text = "ChoiceOverlay";
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						font2 = (Font)(object)array;
						list = null;
						text = (string)(object)typeof(RectTransform);
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							bool flag6 = (object)transform.GetType() != typeof(RectTransform);
							transform2 = null;
							if (!flag6)
							{
								transform2 = transform;
							}
							bool flag7 = (object)transform2 == null;
							Type[] array2 = array;
							list = null;
							nint num3 = (nint)typeof(RectTransform);
							if (flag7)
							{
								goto IL_21a0;
							}
							transform2.SetParent(layer, worldPositionStays: false);
							transform2.SetAsLastSibling();
							bool flag8 = (object)layer == null;
							font2 = null;
							list = null;
							text = null;
							runtimeTypeHandle = (RuntimeTypeHandle)transform2;
							if (!flag8)
							{
								Canvas componentInParent = layer.GetComponentInParent<Canvas>();
								if (!(componentInParent != null))
								{
									obj7 = null;
									goto IL_1d08;
								}
								bool flag9 = (object)componentInParent == null;
								font2 = null;
								list = null;
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)componentInParent;
								if (!flag9)
								{
									Canvas rootCanvas = componentInParent.rootCanvas;
									bool flag10 = (object)rootCanvas == null;
									font2 = null;
									list = null;
									text = null;
									runtimeTypeHandle = (RuntimeTypeHandle)componentInParent;
									if (!flag10)
									{
										Transform transform3 = rootCanvas.transform;
										bool flag11 = (object)transform3 == null;
										obj7 = null;
										if (!flag11)
										{
											bool flag12 = (object)transform3.GetType() != typeof(RectTransform);
											Transform transform4 = null;
											if (!flag12)
											{
												transform4 = transform3;
											}
											obj7 = transform4;
										}
										goto IL_1d08;
									}
								}
							}
						}
					}
					goto IL_1c4d;
				}
			}
			goto IL_1c9c;
			IL_103e:
			IList<string> list2 = null;
			int num4 = 0;
			_003C_003Ec__DisplayClass12_0 obj8 = obj3;
			int num5 = 0;
			IList<string> list3 = labels;
			object obj14 = default;
			float num10;
			object obj15 = default;
			object obj17 = default;
			int num12 = default;
			object obj19 = default;
			object obj21 = default;
			Type type5 = default;
			object obj23 = default;
			Type type7 = default;
			float num17 = default;
			float num19;
			Vector2 vector2 = default;
			object obj25 = default;
			Type type9 = default;
			object obj27 = default;
			object obj28 = default;
			string text4 = default;
			Vector2 vector;
			while (true)
			{
				nint num6 = (nint)list3;
				int num7 = num5;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v133 @ r10_v21 (Il2CppClass<System.Collections.Generic.IList`1<System.String>>)+12E]");
				if ((nint)num7 >= (nint)0)
				{
					goto IL_10b9;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v133 @ r10_v21 (Il2CppClass<System.Collections.Generic.IList`1<System.String>>)+B0]");
				object obj9 = 0;
				int num8 = num5;
				while (true)
				{
					object obj10 = num8 + num8;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2716 @ r8_v83+v2719 @ rax_v223*8]");
					if (0 == (nint)typeof(ICollection<string>))
					{
						break;
					}
					num8++;
					int num9 = num8;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v133 @ r10_v21 (Il2CppClass<System.Collections.Generic.IList`1<System.String>>)+12E]");
					if ((nint)num9 < (nint)0)
					{
						continue;
					}
					goto IL_10b9;
				}
				object obj11 = num8 + num8;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2716 @ r8_v83+8+v2777 @ rcx_v192*8]");
				object obj12 = (nint)0 << 4;
				object obj13 = obj12 + 312;
				obj14 = obj13 + num6;
				goto IL_10c8;
				IL_10c8:
				font2 = (Font)obj14;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2774 @ rax_v110+8]");
				text = (string)0;
				int count = list3.Count;
				_003C_003Ec__DisplayClass12_1 CS_0024_003C_003E8__locals7;
				object obj16;
				if (num4 < count)
				{
					CS_0024_003C_003E8__locals7 = new _003C_003Ec__DisplayClass12_1();
					bool flag13 = CS_0024_003C_003E8__locals7 == null;
					vector = (Vector2)num10;
					list = (IList<string>)typeof(ICollection<string>);
					text = null;
					runtimeTypeHandle = (RuntimeTypeHandle)CS_0024_003C_003E8__locals7;
					if (flag13)
					{
						break;
					}
					CS_0024_003C_003E8__locals7.CS_0024_003C_003E8__locals1 = obj8;
					CS_0024_003C_003E8__locals7.index = (int)list2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+130]");
					if ((nint)0 != 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
						if (System.Runtime.CompilerServices.Unsafe.As<IList<string>, UIntPtr>(ref list2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj15))
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
							list = list2;
							obj16 = obj17;
							goto IL_1f36;
						}
					}
					list = (IList<string>)typeof(ICollection<string>);
					obj16 = 1;
					goto IL_1f36;
				}
				bool flag14 = (object)obj8.overlay == null;
				vector = (Vector2)num10;
				list = (IList<string>)typeof(ICollection<string>);
				runtimeTypeHandle = (RuntimeTypeHandle)list3;
				if (flag14)
				{
					break;
				}
				_003CFade_003Ed__14 obj18 = new _003CFade_003Ed__14(0);
				obj18._003C_003E1__state = num5;
				obj18._003C_003E4__this = obj8.overlay;
				obj18.target = 1f;
				obj18.done = (Action)num5;
				Coroutine coroutine = obj8.overlay.StartCoroutine(obj18);
				return obj8.overlay;
				IL_21d8:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				Type[] array2 = (Type[])(object)font2;
				nint num11;
				nint num3 = num11;
				goto IL_21b0;
				IL_1f36:
				string text2 = num12.ToString();
				string text3 = "Choice" + text2;
				Type[] array3 = new Type[3];
				Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag15 = array3 == null;
				vector = (Vector2)num10;
				font2 = null;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
				if (flag15)
				{
					break;
				}
				if ((object)typeFromHandle3 != null)
				{
					nint num13 = (nint)array3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3005 @ rdx_v154 (Il2CppClass<System.Type[]>)+40]");
					nint num14 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag16 = obj19 == null;
					vector = (Vector2)num10;
					font2 = null;
					Transform transform5 = (Transform)(object)typeFromHandle3;
					if (flag16)
					{
						goto IL_1f68;
					}
				}
				if (array3.Length > 0)
				{
					array3[0] = typeFromHandle3;
					Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
					if ((object)typeFromHandle4 != null)
					{
						nint num15 = (nint)array3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3046 @ rdx_v152 (Il2CppClass<System.Type[]>)+40]");
						object obj20 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag17 = obj21 == null;
						vector = (Vector2)num10;
						font2 = null;
						Type type4 = typeFromHandle4;
						if (flag17)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw type5;
						}
					}
					if (array3.Length > 1)
					{
						array3[1] = typeFromHandle4;
						Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Button));
						if ((object)typeFromHandle5 != null)
						{
							nint num16 = (nint)array3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3091 @ rdx_v150 (Il2CppClass<System.Type[]>)+40]");
							object obj22 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							bool flag18 = obj23 == null;
							vector = (Vector2)num10;
							font2 = null;
							Type type6 = typeFromHandle5;
							if (flag18)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								throw type7;
							}
						}
						if (array3.Length > 2)
						{
							array3[2] = typeFromHandle5;
							GameObject gameObject2 = new GameObject(text3, array3);
							bool flag19 = (object)gameObject2 == null;
							vector = (Vector2)num10;
							font2 = (Font)(object)array3;
							list = null;
							text = text3;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
							if (flag19)
							{
								break;
							}
							Transform transform6 = gameObject2.transform;
							bool flag20 = (object)transform6 == null;
							vector = (Vector2)num10;
							font2 = (Font)(object)array3;
							list = null;
							text = (string)(object)typeof(RectTransform);
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
							if (flag20)
							{
								break;
							}
							bool flag21 = (object)transform6.GetType() != typeof(RectTransform);
							Transform transform7 = null;
							if (!flag21)
							{
								transform7 = transform6;
							}
							bool flag22 = (object)transform7 == null;
							vector = (Vector2)num10;
							font2 = (Font)(object)array3;
							list = null;
							num11 = (nint)typeof(RectTransform);
							if (flag22)
							{
								goto IL_21d8;
							}
							transform7.SetParent(transform2, worldPositionStays: false);
							((RectTransform)transform7).pivot = (Vector2)num17;
							((RectTransform)transform7).anchorMax = (Vector2)num17;
							((RectTransform)transform7).anchorMin = (Vector2)num17;
							((RectTransform)transform7).sizeDelta = (Vector2)num17;
							float num18 = num19 - 45f;
							float num20 = (float)num12 * 116f;
							float num21 = num18 - num20;
							((RectTransform)transform7).anchoredPosition = (Vector2)num17;
							Image component = gameObject2.GetComponent<Image>();
							bool flag23 = (object)component == null;
							vector = (Vector2)num17;
							font2 = null;
							list = null;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
							if (flag23)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+108]");
							component.sprite = (Sprite)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+108]");
							bool flag24 = (UnityEngine.Object)0 == null;
							bool flag25 = !flag24;
							font2 = null;
							if (!flag25)
							{
								nint num22 = (nint)component;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3233 @ r8_v76 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
								font2 = (Font)0;
								component.color = (Color)(&vector2);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45460]");
								vector2 = (Vector2)0;
							}
							bool flag26 = obj16 != null;
							float num23 = (float)vector2;
							float num24 = num17;
							if (!flag26)
							{
								Color color = component.color;
								float num25 = num17 * num17;
								num21 = num17 * num17;
								nint num26 = (nint)component;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3350 @ r8_v74 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
								font2 = (Font)0;
								component.color = (Color)(&vector2);
								num23 = num17;
								num24 = num17;
							}
							Button component2 = gameObject2.GetComponent<Button>();
							bool flag27 = (object)component2 == null;
							vector = (Vector2)num24;
							list = null;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
							if (flag27)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v375 @ rax_v152 (UnityEngine.UI.Button)+A4]");
							_ = 0;
							_ = 1034147594;
							ColorBlock colors = (ColorBlock)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 64));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1-50]");
							vector = (Vector2)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1-50]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45470]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45450]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v375 @ rax_v152 (UnityEngine.UI.Button)+94]");
							obj = 0;
							component2.colors = colors;
							if (obj16 == null)
							{
								component2.interactable = false;
								font2 = null;
								list = null;
							}
							else
							{
								UnityAction unityAction = () =>
								{
									_003C_003Ec__DisplayClass12_0 obj43 = CS_0024_003C_003E8__locals7.CS_0024_003C_003E8__locals1;
									ChoiceOverlay choiceOverlay4 = obj43.overlay;
									ChoiceOverlay choiceOverlay5 = obj43.overlay;
									int index = CS_0024_003C_003E8__locals7.index;
									if (!choiceOverlay4._picked)
									{
										choiceOverlay4._picked = true;
										choiceOverlay4._group.interactable = false;
										Action done = () =>
										{
											//IL_0070: Expected Obj, but got I
											//IL_0080: Expected Obj, but got I
											//IL_0090: Expected Obj, but got I
											GameObject obj44 = choiceOverlay5.gameObject;
											UnityEngine.Object.Destroy(obj44);
											ChoiceOverlay choiceOverlay6 = choiceOverlay5;
											Action<int> onPick2 = choiceOverlay6._onPick;
											if (choiceOverlay6._onPick != null)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v7 (System.Action`1<System.Int32>)+18]");
												object obj45 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v7 (System.Action`1<System.Int32>)+28]");
												object obj46 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v7 (System.Action`1<System.Int32>)+40]");
												object obj47 = 0;
												int num42 = index;
												Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v97 @ rax_v7 (should have been resolved before IL gen)");
											}
										};
										IEnumerator routine = obj43.overlay.Fade(0f, done);
										Coroutine coroutine2 = obj43.overlay.StartCoroutine(routine);
									}
								};
								bool flag28 = component2.onClick == null;
								font2 = (Font)0;
								list = null;
								text = (string)(object)CS_0024_003C_003E8__locals7;
								runtimeTypeHandle = (RuntimeTypeHandle)unityAction;
								if (flag28)
								{
									break;
								}
								component2.onClick.AddListener(unityAction);
								ChoiceRowHover choiceRowHover = gameObject2.AddComponent<ChoiceRowHover>();
								font2 = null;
								list = null;
							}
							Type[] array4 = new Type[2];
							Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
							bool flag29 = array4 == null;
							text = null;
							runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
							if (flag29)
							{
								break;
							}
							if ((object)typeFromHandle6 != null)
							{
								nint num27 = (nint)array4;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3457 @ rdx_v141 (Il2CppClass<System.Type[]>)+40]");
								object obj24 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								bool flag30 = obj25 == null;
								Type type8 = typeFromHandle6;
								if (flag30)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									throw type9;
								}
							}
							if (array4.Length > 0)
							{
								array4[0] = typeFromHandle6;
								Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
								if ((object)typeFromHandle7 != null)
								{
									nint num28 = (nint)array4;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3485 @ rdx_v139 (Il2CppClass<System.Type[]>)+40]");
									object obj26 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
									bool flag31 = obj27 == null;
									Type type10 = typeFromHandle7;
									if (flag31)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
										throw obj28;
									}
								}
								if (array4.Length > 1)
								{
									array4[1] = typeFromHandle7;
									GameObject gameObject3 = new GameObject("Text", array4);
									bool flag32 = (object)gameObject3 == null;
									font2 = (Font)(object)array4;
									list = null;
									text = "Text";
									runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
									if (flag32)
									{
										break;
									}
									Transform transform8 = gameObject3.transform;
									bool flag33 = (object)transform8 == null;
									font2 = (Font)(object)array4;
									list = null;
									text = (string)(object)typeof(RectTransform);
									runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
									if (flag33)
									{
										break;
									}
									bool flag34 = (object)transform8.GetType() != typeof(RectTransform);
									Transform transform9 = null;
									if (!flag34)
									{
										transform9 = transform8;
									}
									bool flag35 = (object)transform9 == null;
									font2 = (Font)(object)array4;
									list = null;
									num11 = (nint)typeof(RectTransform);
									if (!flag35)
									{
										transform9.SetParent(transform7, worldPositionStays: false);
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804D2EA0");
										Text component3 = gameObject3.GetComponent<Text>();
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+118]");
										font2 = (Font)0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
										bool flag36 = (object)component3 == null;
										list = (IList<string>)num12;
										text = (string)(object)typeof(IList<string>);
										runtimeTypeHandle = (RuntimeTypeHandle)0;
										if (flag36)
										{
											break;
										}
										component3.text = text4;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+110]");
										component3.font = (Font)0;
										component3.fontSize = 36;
										num10 = ((obj16 == null) ? ((float)DisabledTextColor) : ((float)TextColor));
										component3.color = (Color)(&num23);
										component3.alignment = TextAnchor.MiddleCenter;
										component3.raycastTarget = false;
										IList<string> list4 = (IList<string>)(num12 + 1);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+118]");
										list3 = (IList<string>)0;
										list2 = list4;
										vector2 = (Vector2)num10;
										num4 = (int)list4;
										obj8 = obj3;
										num5 = 0;
										continue;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
									goto IL_21d8;
								}
							}
						}
					}
				}
				goto IL_1c9c;
				IL_10b9:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
				goto IL_10c8;
			}
			goto IL_1c4d;
			IL_1d08:
			((RectTransform)transform2).pivot = (Vector2)num17;
			((RectTransform)transform2).anchorMax = (Vector2)num17;
			((RectTransform)transform2).anchorMin = (Vector2)num17;
			if (!(obj7 != null))
			{
				vector = (Vector2)num17;
				float num21 = 1080f;
			}
			else
			{
				bool flag37 = (object)obj7 == null;
				font2 = null;
				list = null;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)obj7;
				if (flag37)
				{
					goto IL_1c4d;
				}
				Vector3 position = ((Transform)obj7).position;
				float num29 = default;
				transform2.position = (Vector3)(&num29);
				Rect rect = ((RectTransform)obj7).rect;
				vector = (Vector2)num17;
				float num21 = num17;
			}
			((RectTransform)transform2).sizeDelta = vector;
			ChoiceOverlay choiceOverlay = gameObject.AddComponent<ChoiceOverlay>();
			bool flag38 = obj3 == null;
			font2 = null;
			list = null;
			text = (string)0;
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag38)
			{
				obj3.overlay = choiceOverlay;
				runtimeTypeHandle = (RuntimeTypeHandle)obj3.overlay;
				bool flag39 = (object)obj3.overlay == null;
				font2 = null;
				list = null;
				text = (string)(object)choiceOverlay;
				if (!flag39)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+120]");
					_ = 0;
					ChoiceOverlay choiceOverlay2 = obj3.overlay;
					CanvasGroup component4 = gameObject.GetComponent<CanvasGroup>();
					bool flag40 = (object)obj3.overlay == null;
					font2 = null;
					list = null;
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag40)
					{
						runtimeTypeHandle = (RuntimeTypeHandle)(obj3.overlay + 48);
						choiceOverlay2._group = component4;
						ChoiceOverlay choiceOverlay3 = obj3.overlay;
						bool flag41 = (object)obj3.overlay == null;
						font2 = null;
						list = null;
						text = (string)(object)component4;
						if (!flag41)
						{
							bool flag42 = (object)choiceOverlay3._group == null;
							font2 = null;
							list = null;
							text = (string)(object)component4;
							runtimeTypeHandle = (RuntimeTypeHandle)choiceOverlay3._group;
							if (!flag42)
							{
								choiceOverlay3._group.alpha = 0f;
								Type[] array5 = new Type[2];
								Type typeFromHandle8 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
								bool flag43 = array5 == null;
								float num21 = 0f;
								font2 = null;
								list = null;
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
								if (!flag43)
								{
									if ((object)typeFromHandle8 != null)
									{
										nint num30 = (nint)array5;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2465 @ rdx_v198 (Il2CppClass<System.Type[]>)+40]");
										object obj29 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										object obj30 = default;
										bool flag44 = obj30 == null;
										num21 = 0f;
										font2 = null;
										list = null;
										Type type11 = typeFromHandle8;
										if (flag44)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											Type type12 = default;
											throw type12;
										}
									}
									if (array5.Length > 0)
									{
										array5[0] = typeFromHandle8;
										Type typeFromHandle9 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
										if ((object)typeFromHandle9 != null)
										{
											nint num31 = (nint)array5;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2493 @ rdx_v196 (Il2CppClass<System.Type[]>)+40]");
											object obj31 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj32 = default;
											bool flag45 = obj32 == null;
											num21 = 0f;
											font2 = null;
											list = null;
											Type type13 = typeFromHandle9;
											if (flag45)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												Type type14 = default;
												throw type14;
											}
										}
										if (array5.Length > 1)
										{
											array5[1] = typeFromHandle9;
											GameObject gameObject4 = new GameObject("Dim", array5);
											bool flag46 = (object)gameObject4 == null;
											num21 = 0f;
											font2 = (Font)(object)array5;
											list = null;
											text = "Dim";
											runtimeTypeHandle = (RuntimeTypeHandle)gameObject4;
											if (!flag46)
											{
												Transform transform10 = gameObject4.transform;
												bool flag47 = (object)transform10 == null;
												num21 = 0f;
												font2 = (Font)(object)array5;
												list = null;
												text = (string)(object)typeof(RectTransform);
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject4;
												if (!flag47)
												{
													bool flag48 = (object)transform10.GetType() != typeof(RectTransform);
													Transform transform11 = null;
													if (!flag48)
													{
														transform11 = transform10;
													}
													bool flag49 = (object)transform11 == null;
													num21 = 0f;
													Type[] array2 = array5;
													list = null;
													nint num3 = (nint)typeof(RectTransform);
													if (flag49)
													{
														goto IL_21b0;
													}
													transform11.SetParent(transform2, worldPositionStays: false);
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804D2EA0");
													Image component5 = gameObject4.GetComponent<Image>();
													bool flag50 = (object)component5 == null;
													num21 = 0f;
													font2 = null;
													list = null;
													text = (string)0;
													runtimeTypeHandle = (RuntimeTypeHandle)gameObject4;
													if (!flag50)
													{
														nint num32 = (nint)component5;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45430]");
														vector = (Vector2)0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2541 @ r8_v32 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
														list = (IList<string>)0;
														component5.color = (Color)(&vector2);
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+110]");
														bool flag51 = (UnityEngine.Object)0 == null;
														bool flag52 = !flag51;
														text = null;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+110]");
														runtimeTypeHandle = (RuntimeTypeHandle)0;
														if (!flag52)
														{
															Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
															text = (string)0;
															runtimeTypeHandle = (RuntimeTypeHandle)"LegacyRuntime.ttf";
														}
														bool flag53 = labels == null;
														num21 = 0f;
														font2 = null;
														if (!flag53)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
															object obj34 = default;
															object obj33 = obj34 - 1;
															object obj35 = default;
															num10 = (float)obj35 * 90f;
															float num33 = (float)obj33 * 26f;
															float num34 = num33 + num10;
															float num35 = num34 * 0.5f;
															num19 = num35 - 60f;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+128]");
															bool flag54 = string.IsNullOrEmpty((string)0);
															vector2 = vector;
															num21 = 0f;
															if (flag54)
															{
																goto IL_103e;
															}
															Type[] array6 = new Type[3];
															Type typeFromHandle10 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
															bool flag55 = array6 == null;
															vector = (Vector2)num10;
															num21 = 0f;
															font2 = (Font)(object)labels;
															text = null;
															runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
															if (!flag55)
															{
																if ((object)typeFromHandle10 != null)
																{
																	nint num36 = (nint)array6;
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2816 @ rdx_v193 (Il2CppClass<System.Type[]>)+40]");
																	object obj36 = 0;
																	Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																	object obj37 = default;
																	bool flag56 = obj37 == null;
																	vector = (Vector2)num10;
																	num21 = 0f;
																	font2 = (Font)(object)labels;
																	Type type15 = typeFromHandle10;
																	if (flag56)
																	{
																		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																		Type type16 = default;
																		throw type16;
																	}
																}
																if (array6.Length > 0)
																{
																	array6[0] = typeFromHandle10;
																	Type typeFromHandle11 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
																	if ((object)typeFromHandle11 != null)
																	{
																		nint num37 = (nint)array6;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2868 @ rdx_v191 (Il2CppClass<System.Type[]>)+40]");
																		object obj38 = 0;
																		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																		object obj39 = default;
																		bool flag57 = obj39 == null;
																		vector = (Vector2)num10;
																		num21 = 0f;
																		font2 = (Font)(object)labels;
																		Type type17 = typeFromHandle11;
																		if (flag57)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																			Type type18 = default;
																			throw type18;
																		}
																	}
																	if (array6.Length > 1)
																	{
																		array6[1] = typeFromHandle11;
																		Type typeFromHandle12 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Shadow));
																		if ((object)typeFromHandle12 != null)
																		{
																			nint num38 = (nint)array6;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2964 @ rdx_v189 (Il2CppClass<System.Type[]>)+40]");
																			object obj40 = 0;
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																			object obj41 = default;
																			bool flag58 = obj41 == null;
																			vector = (Vector2)num10;
																			num21 = 0f;
																			font2 = (Font)(object)labels;
																			Type type19 = typeFromHandle12;
																			if (flag58)
																			{
																				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																				object obj42 = default;
																				throw obj42;
																			}
																		}
																		if (array6.Length > 2)
																		{
																			array6[2] = typeFromHandle12;
																			GameObject gameObject5 = new GameObject("Title", array6);
																			bool flag59 = (object)gameObject5 == null;
																			vector = (Vector2)num10;
																			num21 = 0f;
																			font2 = (Font)(object)array6;
																			list = null;
																			text = "Title";
																			runtimeTypeHandle = (RuntimeTypeHandle)gameObject5;
																			if (!flag59)
																			{
																				Transform transform12 = gameObject5.transform;
																				bool flag60 = (object)transform12 == null;
																				vector = (Vector2)num10;
																				num21 = 0f;
																				font2 = (Font)(object)array6;
																				list = null;
																				text = (string)(object)typeof(RectTransform);
																				runtimeTypeHandle = (RuntimeTypeHandle)gameObject5;
																				if (!flag60)
																				{
																					bool flag61 = (object)transform12.GetType() != typeof(RectTransform);
																					Transform transform13 = null;
																					if (!flag61)
																					{
																						transform13 = transform12;
																					}
																					bool flag62 = (object)transform13 == null;
																					vector = (Vector2)num10;
																					num21 = 0f;
																					font2 = (Font)(object)array6;
																					list = null;
																					nint num14 = (nint)typeof(RectTransform);
																					if (flag62)
																					{
																						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																						Transform transform5 = transform12;
																						goto IL_1f68;
																					}
																					transform13.SetParent(transform2, worldPositionStays: false);
																					((RectTransform)transform13).pivot = (Vector2)num17;
																					((RectTransform)transform13).anchorMax = (Vector2)num17;
																					((RectTransform)transform13).anchorMin = (Vector2)num17;
																					((RectTransform)transform13).sizeDelta = (Vector2)num17;
																					float num39 = num19 + 46f;
																					num21 = num39 + 35f;
																					((RectTransform)transform13).anchoredPosition = (Vector2)num17;
																					Text component6 = gameObject5.GetComponent<Text>();
																					bool flag63 = (object)component6 == null;
																					vector = (Vector2)num17;
																					font2 = null;
																					list = null;
																					text = (string)0;
																					runtimeTypeHandle = (RuntimeTypeHandle)gameObject5;
																					if (!flag63)
																					{
																						nint num40 = (nint)component6;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3123 @ r8_v91 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
																						list = (IList<string>)0;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+128]");
																						component6.text = (string)0;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v18 @ rbp_v1+110]");
																						component6.font = (Font)0;
																						component6.fontSize = 44;
																						component6.color = (Color)(&vector2);
																						component6.alignment = TextAnchor.MiddleCenter;
																						nint num41 = (nint)component6;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3155 @ r8_v98 (Il2CppClass<UnityEngine.UI.Text>)+2D0]");
																						font2 = (Font)0;
																						component6.raycastTarget = false;
																						Shadow component7 = gameObject5.GetComponent<Shadow>();
																						bool flag64 = (object)component7 == null;
																						vector = (Vector2)num17;
																						text = (string)0;
																						runtimeTypeHandle = (RuntimeTypeHandle)gameObject5;
																						if (!flag64)
																						{
																							component7.effectColor = (Color)(&vector2);
																							component7.effectDistance = (Vector2)num17;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45310]");
																							vector2 = (Vector2)0;
																							num10 = num17;
																							num21 = -2f;
																							goto IL_103e;
																						}
																					}
																				}
																			}
																			goto IL_1c4d;
																		}
																	}
																}
																goto IL_1c9c;
															}
														}
													}
												}
											}
											goto IL_1c4d;
										}
									}
									goto IL_1c9c;
								}
							}
						}
					}
				}
			}
			goto IL_1c4d;
			IL_1f68:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
			Type type20 = default;
			throw type20;
			IL_21b0:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_21a0;
			IL_1c9c:
			return (ChoiceOverlay)(object)new IndexOutOfRangeException();
			IL_1c4d:
			throw new NullReferenceException();
			IL_21a0:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_1c9c;
		}

		private void Pick(int index)
		{
			if (_picked)
			{
				return;
			}
			_picked = true;
			_group.interactable = false;
			Action done = () =>
			{
				//IL_0070: Expected Obj, but got I
				//IL_0080: Expected Obj, but got I
				//IL_0090: Expected Obj, but got I
				GameObject obj = gameObject;
				UnityEngine.Object.Destroy(obj);
				ChoiceOverlay choiceOverlay = this;
				Action<int> onPick = choiceOverlay._onPick;
				if (choiceOverlay._onPick != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v7 (System.Action`1<System.Int32>)+18]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v7 (System.Action`1<System.Int32>)+28]");
					object obj3 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v7 (System.Action`1<System.Int32>)+40]");
					object obj4 = 0;
					int num = index;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v97 @ rax_v7 (should have been resolved before IL gen)");
				}
			};
			IEnumerator routine = Fade(0f, done);
			Coroutine coroutine = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CFade_003Ed__14))]
		private IEnumerator Fade(float target, Action done)
		{
			_003CFade_003Ed__14 obj = new _003CFade_003Ed__14(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = target;
			obj.done = done;
			return obj;
		}

		private static void Stretch(RectTransform rt)
		{
			Vector2 vector = default;
			rt.anchorMin = vector;
			rt.anchorMax = vector;
			rt.offsetMax = vector;
			rt.offsetMin = vector;
		}

		static ChoiceOverlay()
		{
			//IL_001f: Expected VT, but got I
			Color color = default;
			TextColor = color;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45440]");
			DisabledRowColor = (Color)0;
			DisabledTextColor = color;
		}
	}
}
