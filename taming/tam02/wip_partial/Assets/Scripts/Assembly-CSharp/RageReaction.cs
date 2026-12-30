using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Rendering;
using UnityEngine.UI;

public class RageReaction : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass72_0
	{
		public int index;

		public RageReaction _003C_003E4__this;

		internal void _003CAskChoicesText_003Eb__0()
		{
			RageReaction rageReaction = _003C_003E4__this;
			int chosen = index + 1;
			rageReaction.chosen = chosen;
		}
	}

	[CompilerGenerated]
	private sealed class _003CAskChoiceText_003Ed__64 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction _003C_003E4__this;

		public string firstText;

		public string secondText;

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
		public _003CAskChoiceText_003Ed__64(int _003C_003E1__state)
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
			//IL_0014: Expected I4, but got I8
			//IL_0113: Expected I4, but got I8
			//IL_021c: Expected I4, but got Obj
			//IL_01ed: Expected Obj, but got I4
			RageReaction rageReaction = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					rageReaction.chosen = _003C_003E1__state;
					SetChoiceText(rageReaction.strongText, firstText);
					SetChoiceText(rageReaction.weakText, secondText);
					if (!(rageReaction.choicePanel != null))
					{
						rageReaction.chosen = 2;
					}
					else
					{
						if ((object)rageReaction.choicePanel == null)
						{
							goto IL_020e;
						}
						rageReaction.choicePanel.SetActive(value: true);
					}
					goto IL_0132;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0248;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_0132;
				}
			}
			goto IL_020e;
			IL_0132:
			if (rageReaction.chosen == 0)
			{
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			if (rageReaction.choicePanel != null)
			{
				if ((object)rageReaction.choicePanel == null)
				{
					goto IL_020e;
				}
				rageReaction.choicePanel.SetActive(value: false);
			}
			object obj = rageReaction.chosen - 1;
			bool flag = obj == null;
			rageReaction.LastChoiceIsFirst = flag;
			goto IL_0248;
			IL_0248:
			return false;
			IL_020e:
			NullReferenceException ex = new NullReferenceException();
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

	[CompilerGenerated]
	private sealed class _003CAskChoicesText_003Ed__72 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction _003C_003E4__this;

		public IList<string> texts;

		public string title;

		private RectTransform _003Ccolumn_003E5__2;

		private Vector2 _003CcolumnSize_003E5__3;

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
		public _003CAskChoicesText_003Ed__72(int _003C_003E1__state)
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
			//IL_0025: Expected I4, but got I8
			//IL_0a76: Expected I4, but got I8
			//IL_0080: Unknown result type (might be due to invalid IL or missing references)
			//IL_0085: Expected I4, but got Unknown
			//IL_048a: Expected Obj, but got I4
			//IL_06fd: Unknown result type (might be due to invalid IL or missing references)
			//IL_0702: Expected Obj, but got Unknown
			//IL_070a: Unknown result type (might be due to invalid IL or missing references)
			//IL_070f: Expected I4, but got Unknown
			//IL_0717: Unknown result type (might be due to invalid IL or missing references)
			//IL_071c: Expected I4, but got Unknown
			//IL_04de: Expected VT, but got I4
			RageReaction rageReaction = _003C_003E4__this;
			VerticalLayoutGroup verticalLayoutGroup = default;
			_003CAskChoicesText_003Ed__72 obj;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				bool flag = texts == null;
				obj = this;
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					bool flag2 = (object)_003C_003E4__this == null;
					obj = null;
					if (!flag2)
					{
						object obj2 = default;
						int num = obj2 - 1;
						rageReaction.LastChoiceIndex = num;
						if (!(rageReaction.choicePanel != null) || !(rageReaction.strongButton != null) || !(rageReaction.weakButton != null))
						{
							goto IL_0dce;
						}
						bool flag3 = texts == null;
						obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.weakButton;
						if (!flag3)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							object obj3 = default;
							if (obj3 == null)
							{
								goto IL_0dce;
							}
							bool flag4 = (object)rageReaction.strongButton == null;
							obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.strongButton;
							if (!flag4)
							{
								Transform transform = rageReaction.strongButton.transform;
								bool flag5 = (object)transform == null;
								obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.strongButton;
								if (!flag5)
								{
									Transform parent = transform.parent;
									if ((object)parent == null)
									{
										_003Ccolumn_003E5__2 = (RectTransform)parent;
									}
									else
									{
										bool flag6 = (object)parent.GetType() != typeof(RectTransform);
										Transform transform2 = null;
										if (!flag6)
										{
											transform2 = parent;
										}
										_003Ccolumn_003E5__2 = (RectTransform)transform2;
										if ((object)parent.GetType() == typeof(RectTransform))
										{
											goto IL_02b2;
										}
									}
									_003C_003E4__this.ShowChoiceTitle(_003Ccolumn_003E5__2, title);
									if (_003Ccolumn_003E5__2 != null)
									{
										bool flag7 = (object)_003Ccolumn_003E5__2 == null;
										obj = (_003CAskChoicesText_003Ed__72)(object)_003Ccolumn_003E5__2;
										if (flag7)
										{
											goto IL_0ddc;
										}
										VerticalLayoutGroup component = _003Ccolumn_003E5__2.GetComponent<VerticalLayoutGroup>();
										verticalLayoutGroup = component;
									}
									else
									{
										verticalLayoutGroup = null;
									}
									goto IL_02b2;
								}
							}
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0dce;
				}
				_003C_003E1__state = -1;
				bool flag8 = (object)_003C_003E4__this == null;
				obj = this;
				if (!flag8)
				{
					goto IL_0a9a;
				}
			}
			goto IL_0ddc;
			IL_0a9a:
			if (rageReaction.chosen == 0)
			{
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			bool flag9 = (object)rageReaction.choicePanel == null;
			obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.choicePanel;
			if (!flag9)
			{
				rageReaction.choicePanel.SetActive(value: false);
				bool flag10 = rageReaction.choiceTitle != null;
				bool flag11 = !flag10;
				obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.choiceTitle;
				if (flag11)
				{
					goto IL_0be5;
				}
				bool flag12 = (object)rageReaction.choiceTitle == null;
				obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.choiceTitle;
				if (!flag12)
				{
					GameObject gameObject = rageReaction.choiceTitle.gameObject;
					bool flag13 = (object)gameObject == null;
					obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.choiceTitle;
					if (!flag13)
					{
						gameObject.SetActive(value: false);
						obj = (_003CAskChoicesText_003Ed__72)(object)gameObject;
						goto IL_0be5;
					}
				}
			}
			goto IL_0ddc;
			IL_0dce:
			return false;
			IL_0be5:
			int num2 = rageReaction.chosen - 1;
			rageReaction.LastChoiceIndex = num2;
			List<object>.Enumerator enumerator = default;
			Component component2 = default;
			Vector2 sizeDelta = default;
			if (rageReaction.extraChoiceButtons != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				while (enumerator.MoveNext())
				{
					if ((object)component2 != null)
					{
						GameObject gameObject2 = component2.gameObject;
						if ((object)gameObject2 != null)
						{
							gameObject2.SetActive(value: false);
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				((List<Button>.Enumerator*)(&enumerator))->Dispose();
				bool flag14 = (object)rageReaction.strongButton == null;
				obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.strongButton;
				if (!flag14)
				{
					GameObject gameObject3 = rageReaction.strongButton.gameObject;
					bool flag15 = (object)gameObject3 == null;
					obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.strongButton;
					if (!flag15)
					{
						gameObject3.SetActive(value: true);
						bool flag16 = (object)rageReaction.weakButton == null;
						obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.weakButton;
						if (!flag16)
						{
							GameObject gameObject4 = rageReaction.weakButton.gameObject;
							bool flag17 = (object)gameObject4 == null;
							obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.weakButton;
							if (!flag17)
							{
								gameObject4.SetActive(value: true);
								if (_003Ccolumn_003E5__2 != null)
								{
									bool flag18 = (object)_003Ccolumn_003E5__2 == null;
									obj = (_003CAskChoicesText_003Ed__72)(object)_003Ccolumn_003E5__2;
									if (flag18)
									{
										goto IL_0ddc;
									}
									_003Ccolumn_003E5__2.sizeDelta = sizeDelta;
								}
								goto IL_0dce;
							}
						}
					}
				}
			}
			goto IL_0ddc;
			IL_09f0:
			rageReaction.chosen = 0;
			bool flag19 = (object)rageReaction.choicePanel == null;
			obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.choicePanel;
			if (!flag19)
			{
				rageReaction.choicePanel.SetActive(value: true);
				goto IL_0a9a;
			}
			goto IL_0ddc;
			IL_0ddc:
			throw new NullReferenceException();
			IL_0643:
			int i = 0;
			obj = null;
			List<Button> list;
			object obj5 = default;
			object obj6 = default;
			string value = default;
			for (int num3 = 0; num3 < list._size; i++, num3 = i)
			{
				Button button = list[i];
				bool flag20 = (object)button == null;
				obj = (_003CAskChoicesText_003Ed__72)(object)list;
				if (!flag20)
				{
					GameObject gameObject5 = button.gameObject;
					bool flag21 = texts == null;
					obj = (_003CAskChoicesText_003Ed__72)(object)button;
					if (!flag21)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
						bool flag22 = (object)gameObject5 == null;
						obj = null;
						if (!flag22)
						{
							object obj4 = i - obj5;
							int num4 = i ^ obj5;
							int num5 = i ^ obj4;
							int num6 = num4 & num5;
							bool flag23 = num6 < 0;
							bool flag24 = (nint)obj4 < 0;
							bool active = flag24 != flag23;
							gameObject5.SetActive(active);
							bool flag25 = texts == null;
							obj = (_003CAskChoicesText_003Ed__72)(object)gameObject5;
							if (!flag25)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
								bool flag26 = i >= (nint)obj6;
								obj = null;
								if (flag26)
								{
									continue;
								}
								Button button2 = list[i];
								bool flag27 = (object)button2 == null;
								obj = (_003CAskChoicesText_003Ed__72)(object)list;
								if (!flag27)
								{
									Text componentInChildren = button2.GetComponentInChildren<Text>();
									bool flag28 = texts == null;
									obj = (_003CAskChoicesText_003Ed__72)(object)button2;
									if (!flag28)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
										SetChoiceText(componentInChildren, value);
										int num7 = i;
										obj = (_003CAskChoicesText_003Ed__72)(object)componentInChildren;
										continue;
									}
								}
							}
						}
					}
				}
				goto IL_0ddc;
			}
			if (rageReaction.extraChoiceButtons != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				while (enumerator.MoveNext())
				{
					if (!((List<object>)(object)list).Contains((object)component2))
					{
						if ((object)component2 == null)
						{
							throw new NullReferenceException();
						}
						GameObject gameObject6 = component2.gameObject;
						bool flag29 = (object)gameObject6 == null;
						Component component3 = component2;
						if (flag29)
						{
							throw new NullReferenceException();
						}
						gameObject6.SetActive(value: false);
					}
				}
				((List<Button>.Enumerator*)(&enumerator))->Dispose();
				if (!(_003Ccolumn_003E5__2 != null))
				{
					goto IL_09f0;
				}
				bool flag30 = texts == null;
				obj = (_003CAskChoicesText_003Ed__72)(object)_003Ccolumn_003E5__2;
				if (!flag30)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					bool flag31 = texts == null;
					obj = null;
					if (!flag31)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
						bool flag32 = (object)_003Ccolumn_003E5__2 == null;
						obj = null;
						if (!flag32)
						{
							_003Ccolumn_003E5__2.sizeDelta = sizeDelta;
							goto IL_09f0;
						}
					}
				}
			}
			goto IL_0ddc;
			IL_02b2:
			Vector2 vector;
			if (_003Ccolumn_003E5__2 != null)
			{
				bool flag33 = (object)_003Ccolumn_003E5__2 == null;
				obj = (_003CAskChoicesText_003Ed__72)(object)_003Ccolumn_003E5__2;
				if (flag33)
				{
					goto IL_0ddc;
				}
				vector = _003Ccolumn_003E5__2.sizeDelta;
			}
			else
			{
				float screenHeight = default;
				vector = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight);
			}
			_003CcolumnSize_003E5__3 = vector;
			if (verticalLayoutGroup != null)
			{
				bool flag34 = (object)verticalLayoutGroup == null;
				obj = (_003CAskChoicesText_003Ed__72)(object)verticalLayoutGroup;
				if (flag34)
				{
					goto IL_0ddc;
				}
			}
			list = new List<Button>();
			bool flag35 = list == null;
			obj = (_003CAskChoicesText_003Ed__72)(object)list;
			if (!flag35)
			{
				list.Add(rageReaction.strongButton);
				Button item = rageReaction.weakButton;
				Vector2 vector2 = vector;
				int num7 = 0;
				object obj7 = default;
				object arg = default;
				while (true)
				{
					list.Add(item);
					bool flag36 = texts == null;
					obj = (_003CAskChoicesText_003Ed__72)(object)list;
					if (flag36)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					_003C_003Ec__DisplayClass72_0 CS_0024_003C_003E8__locals8;
					if (list._size < (nint)obj7)
					{
						CS_0024_003C_003E8__locals8 = new _003C_003Ec__DisplayClass72_0();
						bool flag37 = CS_0024_003C_003E8__locals8 == null;
						obj = (_003CAskChoicesText_003Ed__72)(object)CS_0024_003C_003E8__locals8;
						if (flag37)
						{
							break;
						}
						CS_0024_003C_003E8__locals8._003C_003E4__this = _003C_003E4__this;
						CS_0024_003C_003E8__locals8.index = list._size;
						obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.extraChoiceButtons;
						if (rageReaction.extraChoiceButtons == null)
						{
							break;
						}
						object obj8 = list._size - 1;
						object obj9 = obj._003C_003E2__current;
						if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj9) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj8))
						{
							Button button3 = UnityEngine.Object.Instantiate(rageReaction.strongButton, _003Ccolumn_003E5__2);
							Vector2 vector3 = (Vector2)(CS_0024_003C_003E8__locals8.index + 1);
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							string name = $"Btn_Choice{arg}";
							bool flag38 = (object)button3 == null;
							obj = (_003CAskChoicesText_003Ed__72)(object)"Btn_Choice{0}";
							if (!flag38)
							{
								button3.name = name;
								UnityAction unityAction = () =>
								{
									RageReaction rageReaction2 = CS_0024_003C_003E8__locals8._003C_003E4__this;
									int chosen = CS_0024_003C_003E8__locals8.index + 1;
									rageReaction2.chosen = chosen;
								};
								bool flag39 = button3.onClick == null;
								obj = (_003CAskChoicesText_003Ed__72)(object)unityAction;
								if (!flag39)
								{
									button3.onClick.AddListener(unityAction);
									bool flag40 = rageReaction.extraChoiceButtons == null;
									obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.extraChoiceButtons;
									if (!flag40)
									{
										rageReaction.extraChoiceButtons.Add(button3);
										vector2 = vector3;
										num7 = 0;
										goto IL_05de;
									}
								}
							}
							Component component3 = (Component)(object)obj;
							throw new NullReferenceException();
						}
						goto IL_05de;
					}
					goto IL_0643;
					IL_05de:
					bool flag41 = rageReaction.extraChoiceButtons == null;
					obj = (_003CAskChoicesText_003Ed__72)(object)rageReaction.extraChoiceButtons;
					if (flag41)
					{
						break;
					}
					int index = CS_0024_003C_003E8__locals8.index - 2;
					Button button4 = rageReaction.extraChoiceButtons[index];
					item = button4;
				}
			}
			goto IL_0ddc;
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

	[CompilerGenerated]
	private sealed class _003CFadeOutLine_003Ed__115 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction _003C_003E4__this;

		public Text text;

		private float _003CbaseAlpha_003E5__2;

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
		public _003CFadeOutLine_003Ed__115(int _003C_003E1__state)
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
			//IL_0014: Expected I4, but got I8
			//IL_00cd: Expected I4, but got I8
			//IL_0294: Expected I4, but got Obj
			//IL_0173: Expected VT, but got Ref
			//IL_01ff: Expected VT, but got Ref
			RageReaction rageReaction = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					float baseAlpha = _003C_003E4__this.GetBaseAlpha(text);
					_003CbaseAlpha_003E5__2 = baseAlpha;
					if (rageReaction.fadingLines != null)
					{
						bool flag = rageReaction.fadingLines.Add(text);
						_003Ct_003E5__3 = 0f;
						goto IL_0110;
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0278;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__3;
				_003Ct_003E5__3 = num;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_0110;
				}
			}
			goto IL_0286;
			IL_0286:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0278:
			return false;
			IL_0110:
			object obj = default;
			if (rageReaction.lineFadeOutDuration > _003Ct_003E5__3)
			{
				if ((object)text != null)
				{
					Color color = text.color;
					text.color = (Color)(&obj);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)text != null)
			{
				text.text = "";
				if ((object)text != null)
				{
					Color color2 = text.color;
					text.color = (Color)(&obj);
					if (rageReaction.lineRoutines != null)
					{
						bool flag2 = ((Dictionary<object, object>)(object)rageReaction.lineRoutines).Remove((object)text);
						if (rageReaction.fadingLines != null)
						{
							bool flag3 = ((HashSet<object>)(object)rageReaction.fadingLines).Remove((object)text);
							goto IL_0278;
						}
					}
				}
			}
			goto IL_0286;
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

	[CompilerGenerated]
	private sealed class _003CPlay_003Ed__43 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction _003C_003E4__this;

		public bool lockUI;

		public string openingPlayerLineKey;

		public string context;

		private MassageState _003Cstate_003E5__2;

		private string _003Cpart_003E5__3;

		private string _003CangryKey_003E5__4;

		private bool _003CisStrong_003E5__5;

		private string _003Cconvo_003E5__6;

		private int _003Cn_003E5__7;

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
		public _003CPlay_003Ed__43(int _003C_003E1__state)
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
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 63 Invalid \"Jump target not found in method: 0x1805A73E8\"");
			return (byte)_003C_003E1__state != 0;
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

	[CompilerGenerated]
	private sealed class _003CPlayAngryText_003Ed__50 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public string context;

		public RageReaction _003C_003E4__this;

		public string line;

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
		public _003CPlayAngryText_003Ed__50(int _003C_003E1__state)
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
			//IL_0014: Expected I4, but got I8
			//IL_01cb: Expected I4, but got I8
			//IL_01de: Expected I4, but got Obj
			RageReaction rageReaction = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				MassageStateManager massageStateManager = MassageStateManager.Instance;
				if ((object)MassageStateManager.Instance != null)
				{
					MassageState massageState = massageStateManager.State;
					if (massageStateManager.State != null)
					{
						massageState.lastRageContext = context;
						massageState.lastActionRejected = true;
						if ((object)MassageGaugeUI.Instance != null)
						{
							MassageGaugeUI.Instance.IncrementRage();
						}
						if ((object)_003C_003E4__this != null)
						{
							if (rageReaction.bodyPoseController != null)
							{
								if ((object)rageReaction.bodyPoseController == null)
								{
									goto IL_01d0;
								}
								rageReaction.bodyPoseController.PlayAnnoyed(rageReaction.pose1BodyAnnoyedAnimation);
							}
							IEnumerator routine = _003C_003E4__this.Shake();
							Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
							_003C_003E4__this.ClearLine(rageReaction.playerText);
							_003C_003E4__this.ShowLineText(rageReaction.arinText, line);
							IEnumerator enumerator = _003C_003E4__this.WaitLine();
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				goto IL_01d0;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			return false;
			IL_01d0:
			NullReferenceException ex = new NullReferenceException();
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

	[CompilerGenerated]
	private sealed class _003CShake_003Ed__94 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction _003C_003E4__this;

		private Vector2[] _003Corigins_003E5__2;

		private float _003Celapsed_003E5__3;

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
		public _003CShake_003Ed__94(int _003C_003E1__state)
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
			//IL_0014: Expected I4, but got I8
			//IL_01f8: Expected I4, but got I8
			//IL_054f: Expected I4, but got Obj
			//IL_00ac: Expected I, but got Obj
			//IL_04fd: Unknown result type (might be due to invalid IL or missing references)
			//IL_0502: Expected Obj, but got Unknown
			//IL_036b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0370: Expected Obj, but got Unknown
			//IL_0103: Expected I, but got Obj
			//IL_0558: Unknown result type (might be due to invalid IL or missing references)
			//IL_055d: Expected Obj, but got Unknown
			//IL_04b3: Expected VT, but got I
			//IL_04ef: Expected VT, but got F4
			//IL_035d: Expected VT, but got F4
			//IL_01b2: Expected I, but got Obj
			RageReaction rageReaction = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (rageReaction.shakeTargets != null)
					{
						RectTransform[] shakeTargets = rageReaction.shakeTargets;
						if (shakeTargets.Length != 0)
						{
							Vector2[] array = (_003Corigins_003E5__2 = new Vector2[shakeTargets.Length]);
							_003CShake_003Ed__94 obj = null;
							nint num = (nint)array;
							_003CShake_003Ed__94 obj2 = null;
							Vector2 vector2 = default;
							while (true)
							{
								RectTransform[] shakeTargets2 = rageReaction.shakeTargets;
								if (rageReaction.shakeTargets == null)
								{
									break;
								}
								if ((nint)obj2 < shakeTargets2.Length)
								{
									bool flag = shakeTargets2[(object)obj] != null;
									bool flag2 = !flag;
									num = unchecked((nint)null);
									if (!flag2)
									{
										RectTransform[] shakeTargets3 = rageReaction.shakeTargets;
										if (rageReaction.shakeTargets == null || (object)shakeTargets3[(object)obj] == null)
										{
											break;
										}
										Vector2 anchoredPosition = shakeTargets3[(object)obj].anchoredPosition;
										if (_003Corigins_003E5__2 == null)
										{
											break;
										}
										Vector2 vector = vector2;
										num = unchecked((nint)null);
									}
									obj = (_003CShake_003Ed__94)(obj + 1);
									obj2 = obj;
									continue;
								}
								goto IL_01b7;
							}
							goto IL_0541;
						}
					}
					goto IL_0507;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0507;
				}
				_003C_003E1__state = -1;
				bool flag3 = (object)_003C_003E4__this == null;
				_003CShake_003Ed__94 obj2 = this;
				if (!flag3)
				{
					goto IL_021c;
				}
			}
			goto IL_0541;
			IL_01b7:
			_003Celapsed_003E5__3 = 0f;
			goto IL_021c;
			IL_0507:
			return false;
			IL_0541:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_021c:
			bool flag4 = !(rageReaction.shakeDuration > _003Celapsed_003E5__3);
			_003CShake_003Ed__94 obj3 = null;
			RectTransform rectTransform = default;
			Vector2[] array2 = (Vector2[])(object)rectTransform;
			float num3 = default;
			if (!flag4)
			{
				float num2 = _003Celapsed_003E5__3 * 60f;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
				_003CShake_003Ed__94 obj4 = null;
				_003CShake_003Ed__94 obj5 = null;
				while (true)
				{
					RectTransform[] shakeTargets4 = rageReaction.shakeTargets;
					if (rageReaction.shakeTargets == null)
					{
						break;
					}
					if ((nint)obj5 < shakeTargets4.Length)
					{
						if (shakeTargets4[(object)obj4] != null)
						{
							RectTransform[] shakeTargets5 = rageReaction.shakeTargets;
							if (rageReaction.shakeTargets == null || _003Corigins_003E5__2 == null || (object)shakeTargets5[(object)obj4] == null)
							{
								break;
							}
							shakeTargets5[(object)obj4].anchoredPosition = (Vector2)num3;
						}
						obj4 = (_003CShake_003Ed__94)(obj4 + 1);
						obj5 = obj4;
						continue;
					}
					float deltaTime = Time.deltaTime;
					float num4 = deltaTime + _003Celapsed_003E5__3;
					_003C_003E2__current = null;
					_003Celapsed_003E5__3 = num4;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else
			{
				while (true)
				{
					RectTransform[] shakeTargets6 = rageReaction.shakeTargets;
					if (rageReaction.shakeTargets == null)
					{
						break;
					}
					if ((nint)obj3 < shakeTargets6.Length)
					{
						if (shakeTargets6[(object)obj3] != null)
						{
							RectTransform[] shakeTargets7 = rageReaction.shakeTargets;
							if (rageReaction.shakeTargets == null)
							{
								break;
							}
							array2 = _003Corigins_003E5__2;
							if (_003Corigins_003E5__2 == null)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v548 @ r9_v6 (UnityEngine.Vector2[])+24+v88 @ rdi_v7 (RageReaction+<Shake>d__94)*8]");
							Vector2 vector = (Vector2)0;
							if ((object)shakeTargets7[(object)obj3] == null)
							{
								break;
							}
							shakeTargets7[(object)obj3].anchoredPosition = (Vector2)num3;
						}
						obj3 = (_003CShake_003Ed__94)(obj3 + 1);
						continue;
					}
					goto IL_0507;
				}
			}
			goto IL_0541;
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

	[CompilerGenerated]
	private sealed class _003CTypeLine_003Ed__112 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Text text;

		public RageReaction _003C_003E4__this;

		public BubbleLine line;

		private int _003CfontSize_003E5__2;

		private float _003CcharSeconds_003E5__3;

		private float _003Cbudget_003E5__4;

		private int _003Cshown_003E5__5;

		private int _003CnextPause_003E5__6;

		private int _003CnextFace_003E5__7;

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
		public _003CTypeLine_003Ed__112(int _003C_003E1__state)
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
			//IL_0085: Expected I4, but got I8
			//IL_082e: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_0066: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			RageReaction rageReaction = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_0812;
					}
					_003C_003E1__state = -1;
				}
				else
				{
					_003C_003E1__state = -1;
					_003Cbudget_003E5__4 = 0f;
				}
				goto IL_0857;
			}
			_003C_003E1__state = -1;
			if ((object)this.text != null)
			{
				int fontSize = this.text.fontSize;
				_003CfontSize_003E5__2 = fontSize;
				if ((object)_003C_003E4__this != null)
				{
					float num = rageReaction.typingSpeed;
					if (1f > rageReaction.typingSpeed)
					{
						num = 1f;
					}
					_003Cbudget_003E5__4 = 0f;
					_003CnextPause_003E5__6 = 0;
					float num2 = 1f / num;
					_003CcharSeconds_003E5__3 = num2;
					if ((object)this.text != null)
					{
						this.text.text = "";
						goto IL_0857;
					}
				}
			}
			goto IL_0820;
			IL_09c6:
			_003C_003E2__current = null;
			_003C_003E1__state = 2;
			goto IL_09dd;
			IL_0413:
			if (rageReaction.CuesReached > 0)
			{
				rageReaction.CueReached = true;
			}
			goto IL_08c5;
			IL_0812:
			return false;
			IL_0298:
			if ((object)_003C_003E4__this != null)
			{
				if (line != rageReaction.cueLine)
				{
					goto IL_08c5;
				}
				object obj2 = default;
				object obj3 = default;
				while (true)
				{
					BubbleLine bubbleLine = line;
					if (line == null || bubbleLine.cues == null)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					if (rageReaction.CuesReached < (nint)obj2)
					{
						BubbleLine bubbleLine2 = line;
						if (line == null || bubbleLine2.cues == null)
						{
							break;
						}
						int num3 = rageReaction.CuesReached;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
						if (_003Cshown_003E5__5 >= (nint)obj3)
						{
							int num4 = rageReaction.CuesReached + 1;
							rageReaction.CuesReached = num4;
							if (this.text == rageReaction.arinText)
							{
								_003C_003E4__this.PlayArinCueVoice();
							}
							continue;
						}
					}
					goto IL_0413;
				}
			}
			goto IL_0820;
			IL_08c5:
			int next = default;
			int num5 = _003C_003E4__this.AdvanceFaces(this.text, line, _003Cshown_003E5__5, next);
			_003CnextFace_003E5__7 = num5;
			float deltaTime = Time.deltaTime;
			BubbleLine bubbleLine3 = line;
			float num6 = deltaTime + _003Cbudget_003E5__4;
			_003Cbudget_003E5__4 = num6;
			if (line != null)
			{
				int num7 = _003Cshown_003E5__5;
				object obj4 = default;
				while (true)
				{
					int length = bubbleLine3.Length;
					if (num7 >= length)
					{
						break;
					}
					if (line != null)
					{
						int pauseCount = line.PauseCount;
						if (_003CnextPause_003E5__6 < pauseCount)
						{
							BubbleLine bubbleLine4 = line;
							if (line == null || bubbleLine4.pauses == null)
							{
								goto IL_0820;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
							if ((nint)obj4 <= _003Cshown_003E5__5)
							{
								break;
							}
						}
						if (line != null)
						{
							float num8 = ((!line.IsSlow(_003Cshown_003E5__5)) ? 1f : 2.5f);
							float num9 = _003CcharSeconds_003E5__3 * num8;
							if (num9 > _003Cbudget_003E5__4)
							{
								break;
							}
							int num10 = _003Cshown_003E5__5 + 1;
							_003Cshown_003E5__5 = num10;
							num7 = _003Cshown_003E5__5;
							num6 = _003Cbudget_003E5__4 - num9;
							_003Cbudget_003E5__4 = num6;
							bubbleLine3 = line;
							if (line != null)
							{
								continue;
							}
						}
					}
					goto IL_0820;
				}
				if (_003Cshown_003E5__5 == _003Cshown_003E5__5)
				{
					goto IL_09c6;
				}
				if (line != null)
				{
					string text = line.Build(_003Cshown_003E5__5, _003CfontSize_003E5__2);
					if ((object)this.text != null)
					{
						this.text.text = text;
						goto IL_09c6;
					}
				}
			}
			goto IL_0820;
			IL_09dd:
			return true;
			IL_0857:
			if (line != null)
			{
				int length2 = line.Length;
				if (_003Cshown_003E5__5 < length2)
				{
					if (line != null)
					{
						int pauseCount2 = line.PauseCount;
						if (_003CnextPause_003E5__6 >= pauseCount2)
						{
							goto IL_0298;
						}
						BubbleLine bubbleLine5 = line;
						if (line != null && bubbleLine5.pauses != null)
						{
							int num3 = _003CnextPause_003E5__6;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
							object obj5 = default;
							if ((nint)obj5 > _003Cshown_003E5__5)
							{
								goto IL_0298;
							}
							int num11 = _003CnextPause_003E5__6 + 1;
							_003CnextPause_003E5__6 = num11;
							if ((object)_003C_003E4__this != null)
							{
								WaitForSeconds waitForSeconds = new WaitForSeconds(rageReaction.hashPauseSeconds);
								_003C_003E2__current = waitForSeconds;
								_003C_003E1__state = 1;
								goto IL_09dd;
							}
						}
					}
				}
				else if (line != null)
				{
					int length3 = line.Length;
					if (line != null)
					{
						string text2 = line.Build(length3, _003CfontSize_003E5__2);
						if ((object)this.text != null)
						{
							this.text.text = text2;
							if ((object)_003C_003E4__this != null)
							{
								int num12 = _003C_003E4__this.AdvanceFaces(this.text, line, _003Cshown_003E5__5, next);
								if (line == rageReaction.cueLine)
								{
									rageReaction.CueReached = true;
									BubbleLine bubbleLine6 = line;
									if (line == null || bubbleLine6.cues == null)
									{
										goto IL_0820;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
									int num13 = default;
									rageReaction.CuesReached = num13;
								}
								if (rageReaction.lineRoutines != null)
								{
									bool flag2 = ((Dictionary<object, object>)(object)rageReaction.lineRoutines).Remove((object)this.text);
									goto IL_0812;
								}
							}
						}
					}
				}
			}
			goto IL_0820;
			IL_0820:
			NullReferenceException ex = new NullReferenceException();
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

	[CompilerGenerated]
	private sealed class _003CWaitLine_003Ed__76 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction _003C_003E4__this;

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
		public _003CWaitLine_003Ed__76(int _003C_003E1__state)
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
			//IL_0014: Expected I4, but got I8
			//IL_00a6: Expected I4, but got I8
			//IL_00b9: Expected I4, but got Obj
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					float lastLineDuration = _003C_003E4__this.LastLineDuration;
					WaitForSeconds waitForSeconds = new WaitForSeconds(lastLineDuration);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			return false;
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

	[Header("References")]
	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private UIManager uiManager;

	[Header("Talk Bubbles")]
	[SerializeField]
	private Text playerText;

	[SerializeField]
	private Text arinText;

	[Tooltip("Minimum seconds a line stays (typing included)")]
	[SerializeField]
	private float minLineDuration = 2.2f;

	[Tooltip("Extra seconds per character of the line")]
	[SerializeField]
	private float secondsPerCharacter = 0.06f;

	[Tooltip("Characters typed per second when a line appears")]
	[SerializeField]
	private float typingSpeed = 40f;

	[Tooltip("Seconds typing stops at each '#' in a line (the '#' itself is not shown)")]
	[SerializeField]
	private float hashPauseSeconds = 0.5f;

	[Tooltip("Seconds for a line to fade out when cleared")]
	[SerializeField]
	private float lineFadeOutDuration = 0.25f;

	[Tooltip("A line too long for its bubble is shown in a smaller font, down to this size")]
	[SerializeField]
	private int minBubbleFontSize = 18;

	[Header("Choices")]
	[SerializeField]
	private GameObject choicePanel;

	[SerializeField]
	private Button strongButton;

	[SerializeField]
	private Text strongText;

	[SerializeField]
	private Button weakButton;

	[SerializeField]
	private Text weakText;

	[Tooltip("Gap between the top choice button and the question shown above the choices (e.g. \"How should I say it?\")")]
	[SerializeField]
	private float choiceTitleGap = 20f;

	[Header("Annoyed")]
	[Tooltip("Body animation played on pose 1 while she is annoyed (skipped if missing)")]
	[SerializeField]
	private string pose1BodyAnnoyedAnimation = "Annoyed";

	[Header("Shake")]
	[Tooltip("UI rects shaken when she gets angry (e.g. Face panel, main screen)")]
	[SerializeField]
	private RectTransform[] shakeTargets;

	[SerializeField]
	private float shakeDuration = 0.4f;

	[SerializeField]
	private float shakeAmount = 15f;

	[Header("S/M")]
	[SerializeField]
	private float highArousalThreshold = 60f;

	[SerializeField]
	private float smGain = 1f;

	private int chosen;

	private int lastLineLength;

	private int lastLinePauses;

	private float lastLineSlowSeconds;

	private readonly Dictionary<Text, Coroutine> lineRoutines;

	private readonly Dictionary<Text, float> lineBaseAlphas;

	private readonly Dictionary<Text, int> lineBaseFontSizes;

	private bool faceReleasePending;

	private readonly List<Button> extraChoiceButtons;

	private Text choiceTitle;

	private float lastLineVoiceSeconds;

	private AudioSource voice;

	private AudioClip lastReaction;

	private string arinLineKey;

	private BubbleLine cueLine;

	private readonly HashSet<Text> fadingLines;

	public static RageReaction Instance { get; private set; }

	public bool IsPlaying { get; private set; }

	public static string RejectedPart { get; set; }

	public bool IsUILocked { get; private set; }

	public bool LastChoiceIsFirst { get; private set; }

	public int LastChoiceIndex { get; private set; }

	public bool IsChoosing
	{
		get
		{
			//IL_0069: Expected I4, but got Obj
			bool flag = choicePanel != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)choicePanel != null)
			{
				return choicePanel.activeSelf;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public string Pose1BodyAnnoyedAnimation => pose1BodyAnnoyedAnimation;

	public Text PlayerText => playerText;

	public Text ArinText => arinText;

	public float LastLineDuration
	{
		get
		{
			//IL_001f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0024: Expected Obj, but got Unknown
			//IL_0062: Expected F4, but got I4
			float num = (float)lastLineLength * secondsPerCharacter;
			object obj = lastLinePauses * hashPauseSeconds;
			float num2 = num + minLineDuration;
			float num3 = num2 + (float)obj;
			bool flag = !(lastLineVoiceSeconds > 0f);
			float num4 = 0f;
			if (!flag)
			{
				num4 = lastLineVoiceSeconds + 0.3f;
			}
			float num5 = num3 + lastLineSlowSeconds;
			if (num5 < num4)
			{
				num5 = num4;
			}
			return num5;
		}
	}

	public bool CueReached { get; private set; }

	public int CuesReached { get; private set; }

	public bool IsPlayerLineShown
	{
		get
		{
			//IL_00d2: Expected I4, but got Obj
			if (playerText != null)
			{
				if ((object)playerText != null)
				{
					string text = playerText.text;
					if (string.IsNullOrEmpty(text))
					{
						goto IL_00be;
					}
					if (fadingLines != null)
					{
						bool flag = ((HashSet<object>)(object)fadingLines).Contains((object)playerText);
						return (byte)((flag ? 1u : 0u) ^ 1u) != 0;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			goto IL_00be;
			IL_00be:
			return false;
		}
	}

	private void Awake()
	{
		Instance = this;
		if (strongButton != null)
		{
			Button button = strongButton;
			UnityAction call = () =>
			{
				chosen = 1;
			};
			button.onClick.AddListener(call);
		}
		if (weakButton != null)
		{
			Button button2 = weakButton;
			UnityAction call2 = () =>
			{
				chosen = 2;
			};
			button2.onClick.AddListener(call2);
		}
		if (choicePanel != null)
		{
			choicePanel.SetActive(value: false);
		}
		ClearLine(playerText, instant: true);
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 240 Invalid \"Jump target not found in method: 0x1805A0EC0\"");
		throw new NullReferenceException();
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void Update()
	{
		if (!faceReleasePending || IsPlaying || (choicePanel != null && choicePanel.activeSelf))
		{
			return;
		}
		if (ArinRequest.Instance != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502690");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v219 @ rax_v24+162]");
			if ((nint)0 != 0)
			{
				return;
			}
		}
		if (MassageEnding.Instance != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805026D0");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v220 @ rax_v21+B8]");
			if ((nint)0 != 0)
			{
				return;
			}
		}
		ReleaseDialogueFace();
	}

	public void ReleaseDialogueFace()
	{
		faceReleasePending = false;
		if (bodyPoseController != null)
		{
			bodyPoseController.EndDialogueFace();
		}
	}

	public static string GetMassageContext(string part)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A735B]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (part == "chest")
		{
			return "chest";
		}
		if (part == "butt")
		{
			return "butt";
		}
		string result;
		if (part != "groin")
		{
			bool flag = part == "pelvis";
			bool flag2 = !flag;
			result = "massage";
			if (flag2)
			{
				goto IL_00f7;
			}
		}
		result = "groin";
		goto IL_00f7;
		IL_00f7:
		return result;
	}

	[IteratorStateMachine(typeof(_003CPlay_003Ed__43))]
	public IEnumerator Play(string context, string openingPlayerLineKey = null, bool lockUI = false)
	{
		_003CPlay_003Ed__43 obj = new _003CPlay_003Ed__43(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.context = context;
		obj.openingPlayerLineKey = openingPlayerLineKey;
		obj.lockUI = lockUI;
		return obj;
	}

	private static string PickAngryKey(bool withPart)
	{
		//IL_01e0: Expected Obj, but got I4
		//IL_006f: Expected I, but got Obj
		//IL_0156: Unknown result type (might be due to invalid IL or missing references)
		//IL_015b: Expected Obj, but got Unknown
		//IL_00d4: Expected I, but got Obj
		//IL_00e1: Expected I, but got Obj
		List<string> list = new List<string>();
		object obj = 1;
		object arg = default;
		object arg2 = default;
		object arg3 = default;
		object arg4 = default;
		while (true)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string key = $"rage_angry_{arg}";
			string text = LanguageManager.GetText(key);
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string text2 = $"rage_angry_{arg2}";
			if (text != text2)
			{
				object obj2 = obj;
				nint num = unchecked((nint)null);
				nint num2;
				if (!withPart)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					string key2 = $"rage_angry_{arg3}";
					string text3 = LanguageManager.GetText(key2);
					bool flag = text3.Contains("{0}");
					obj2 = obj;
					num = unchecked((nint)null);
					obj2 = obj;
					num2 = unchecked((nint)null);
					if (flag)
					{
						goto IL_014d;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				string item = $"rage_angry_{arg4}";
				if (list == null)
				{
					break;
				}
				list.Add(item);
				obj2 = obj;
				num2 = 0;
				goto IL_014d;
			}
			if (list._size > 0)
			{
				int index = UnityEngine.Random.Range(0, list._size);
				return list[index];
			}
			return "rage_angry_1";
			IL_014d:
			object obj3 = obj + 1;
			object obj4 = obj;
			obj = obj3;
		}
		return (string)(object)new NullReferenceException();
	}

	public IEnumerator PlayAngry(string context, string lineKey)
	{
		string text = LanguageManager.GetText(lineKey);
		return PlayAngryText(context, text);
	}

	[IteratorStateMachine(typeof(_003CPlayAngryText_003Ed__50))]
	private IEnumerator PlayAngryText(string context, string line)
	{
		_003CPlayAngryText_003Ed__50 obj = new _003CPlayAngryText_003Ed__50(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.context = context;
		obj.line = line;
		return obj;
	}

	public void BeginTalk()
	{
		IsPlaying = true;
		SetUILocked(locked: true);
	}

	public void EndTalk()
	{
		Finish(unlockUI: true);
	}

	private void Finish(bool unlockUI)
	{
		if (bodyPoseController != null)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if (!massageStateManager.State.IsRageOver)
			{
				bodyPoseController.StopAnnoyed();
			}
		}
		ClearLine(playerText);
		ClearLine(arinText);
		IsPlaying = false;
		if (unlockUI)
		{
			MassageStateManager massageStateManager2 = MassageStateManager.Instance;
			if (!massageStateManager2.State.IsSessionOver)
			{
				SetUILocked(locked: false);
			}
		}
	}

	public void SetUILocked(bool locked)
	{
		IsUILocked = locked;
		if (!locked)
		{
			if (bodyPoseController != null)
			{
				bodyPoseController.ShowCurrentTargets();
			}
		}
		else
		{
			if (bodyPoseController != null)
			{
				bodyPoseController.HideCurrentTargets();
			}
			if (ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
		}
		if (uiManager != null)
		{
			uiManager.SetNextButtonLocked(locked);
		}
	}

	public IEnumerator AskChoice(string firstKey, string secondKey)
	{
		string text = LanguageManager.GetText(firstKey);
		string text2 = LanguageManager.GetText(secondKey);
		return AskChoiceText(text, text2);
	}

	[IteratorStateMachine(typeof(_003CAskChoiceText_003Ed__64))]
	public IEnumerator AskChoiceText(string firstText, string secondText)
	{
		_003CAskChoiceText_003Ed__64 obj = new _003CAskChoiceText_003Ed__64(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.firstText = firstText;
		obj.secondText = secondText;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CAskChoicesText_003Ed__72))]
	public IEnumerator AskChoicesText(IList<string> texts, string title = null)
	{
		_003CAskChoicesText_003Ed__72 obj = new _003CAskChoicesText_003Ed__72(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.texts = texts;
		obj.title = title;
		return obj;
	}

	private unsafe void ShowChoiceTitle(RectTransform column, string title)
	{
		//IL_0a7d: Expected VT, but got Obj
		//IL_0abd: Expected VT, but got Obj
		//IL_0872: Expected VT, but got Obj
		//IL_08ad: Expected VT, but got Obj
		//IL_0080: Expected VT, but got Obj
		//IL_00ab: Expected VT, but got Obj
		//IL_08f0: Expected VT, but got Obj
		//IL_0143: Expected VT, but got Obj
		//IL_0940: Expected VT, but got Obj
		//IL_00de: Expected I, but got Obj
		//IL_00ee: Expected Obj, but got I
		//IL_0114: Expected VT, but got Obj
		//IL_01d6: Expected VT, but got Obj
		//IL_0171: Expected I, but got Obj
		//IL_0181: Expected Obj, but got I
		//IL_09c4: Expected VT, but got Obj
		//IL_0286: Expected I, but got Obj
		//IL_029f: Expected VT, but got Obj
		//IL_0204: Expected I, but got Obj
		//IL_0214: Expected Obj, but got I
		//IL_0a0c: Expected VT, but got Obj
		//IL_02ce: Expected I, but got Obj
		//IL_02d4: Expected Obj, but got I
		//IL_02e4: Expected VT, but got Obj
		//IL_02fa: Expected I, but got Obj
		//IL_031a: Expected Obj, but got I
		//IL_035a: Expected VT, but got Obj
		//IL_0b93: Expected I, but got Obj
		//IL_0467: Expected I, but got Obj
		//IL_047b: Expected VT, but got Obj
		//IL_0602: Expected VT, but got Obj
		//IL_0629: Expected I, but got Obj
		//IL_04fb: Expected I, but got Obj
		//IL_050d: Expected VT, but got Obj
		//IL_0654: Expected VT, but got I
		//IL_0664: Expected Obj, but got I
		//IL_068d: Expected I, but got Obj
		//IL_0695: Expected Obj, but got Ref
		//IL_069f: Expected VT, but got Obj
		//IL_054f: Expected I, but got Obj
		//IL_0561: Expected VT, but got Obj
		//IL_06dc: Expected I, but got Obj
		//IL_06e5: Expected Obj, but got I4
		//IL_06f4: Expected VT, but got Obj
		//IL_0731: Expected I, but got Obj
		//IL_0745: Expected VT, but got Obj
		//IL_05b7: Expected I, but got Obj
		//IL_05c9: Expected VT, but got Obj
		//IL_076d: Expected VT, but got Obj
		//IL_078c: Expected I, but got Obj
		//IL_0795: Expected Obj, but got I4
		//IL_05ee: Expected Obj, but got I4
		//IL_07c5: Expected Obj, but got I
		//IL_07f9: Expected I, but got Obj
		//IL_07ff: Expected Obj, but got I
		//IL_0807: Expected VT, but got Obj
		//IL_0822: Expected VT, but got Ref
		//IL_0845: Expected I, but got Obj
		//IL_084d: Expected Obj, but got VT
		GameObject gameObject;
		Vector2 vector = default;
		GameObject gameObject2;
		bool active;
		nint num4;
		float num7;
		Vector2 vector2;
		RuntimeTypeHandle runtimeTypeHandle;
		if (!string.IsNullOrEmpty(title) && column != null)
		{
			bool flag = choiceTitle == null;
			bool flag2 = !flag;
			string text = null;
			Type[] array = null;
			if (flag2)
			{
				goto IL_0857;
			}
			Type[] array2 = new Type[3];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag3 = array2 == null;
			text = null;
			array = null;
			runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag3)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v835 @ rdx_v71 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag4 = obj == null;
					array = null;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag4)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type = default;
						throw type;
					}
				}
				array2[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v998 @ rdx_v69 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag5 = obj3 == null;
					array = null;
					Type type2 = typeFromHandle2;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type3 = default;
						throw type3;
					}
				}
				array2[1] = typeFromHandle2;
				Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
				if ((object)typeFromHandle3 != null)
				{
					nint num3 = (nint)array2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1043 @ rdx_v67 (Il2CppClass<System.Type[]>)+40]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj5 = default;
					bool flag6 = obj5 == null;
					array = null;
					Type type4 = typeFromHandle3;
					if (flag6)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj6 = default;
						throw obj6;
					}
				}
				array2[2] = typeFromHandle3;
				gameObject = new GameObject("ChoiceTitle", array2);
				bool flag7 = (object)gameObject == null;
				num4 = unchecked((nint)null);
				text = "ChoiceTitle";
				array = array2;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag7)
				{
					LayoutElement component = gameObject.GetComponent<LayoutElement>();
					bool flag8 = (object)component == null;
					num4 = unchecked((nint)null);
					text = (string)0;
					array = array2;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag8)
					{
						nint num5 = (nint)component;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1060 @ r8_v21 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
						num4 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1060 @ r8_v21 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300]");
						array = (Type[])0;
						component.ignoreLayout = true;
						Transform transform = gameObject.transform;
						bool flag9 = (object)transform == null;
						text = (string)(object)typeof(RectTransform);
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag9)
						{
							bool flag10 = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag10)
							{
								transform2 = transform;
							}
							bool flag11 = (object)transform2 == null;
							nint num6 = (nint)typeof(RectTransform);
							if (flag11)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								throw new IndexOutOfRangeException();
							}
							transform2.SetParent(column, worldPositionStays: false);
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).pivot = vector;
							Text component2 = gameObject.GetComponent<Text>();
							choiceTitle = component2;
							UnityEngine.Object obj7;
							if (strongText != null)
							{
								obj7 = strongText;
							}
							else
							{
								bool flag12 = (object)strongButton == null;
								vector2 = vector;
								num7 = 1f;
								num4 = unchecked((nint)null);
								text = null;
								array = null;
								runtimeTypeHandle = (RuntimeTypeHandle)strongButton;
								if (flag12)
								{
									goto IL_0ada;
								}
								Text componentInChildren = strongButton.GetComponentInChildren<Text>();
								obj7 = componentInChildren;
							}
							bool flag13 = obj7 != null;
							bool flag14 = !flag13;
							text = null;
							array = null;
							if (flag14)
							{
								goto IL_05f8;
							}
							bool flag15 = (object)obj7 == null;
							vector2 = vector;
							num7 = 1f;
							num4 = unchecked((nint)null);
							text = null;
							array = null;
							runtimeTypeHandle = (RuntimeTypeHandle)obj7;
							if (!flag15)
							{
								Font font = ((Text)obj7).font;
								bool flag16 = (object)choiceTitle == null;
								vector2 = vector;
								num7 = 1f;
								num4 = unchecked((nint)null);
								text = null;
								array = null;
								runtimeTypeHandle = (RuntimeTypeHandle)obj7;
								if (!flag16)
								{
									choiceTitle.font = font;
									int fontSize = ((Text)obj7).fontSize;
									bool flag17 = (object)choiceTitle == null;
									vector2 = vector;
									num7 = 1f;
									num4 = unchecked((nint)null);
									text = null;
									array = null;
									runtimeTypeHandle = (RuntimeTypeHandle)obj7;
									if (!flag17)
									{
										choiceTitle.fontSize = fontSize;
										text = (string)fontSize;
										array = null;
										goto IL_05f8;
									}
								}
							}
						}
					}
				}
			}
		}
		else
		{
			if (!(choiceTitle != null))
			{
				return;
			}
			bool flag18 = (object)choiceTitle == null;
			string text = null;
			Type[] array = null;
			runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
			if (!flag18)
			{
				gameObject2 = choiceTitle.gameObject;
				bool flag19 = (object)gameObject2 == null;
				text = null;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
				if (!flag19)
				{
					active = false;
					goto IL_0ba6;
				}
			}
		}
		goto IL_0ada;
		IL_05f8:
		runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
		bool flag20 = (object)choiceTitle == null;
		vector2 = vector;
		num7 = 1f;
		num4 = unchecked((nint)null);
		if (!flag20)
		{
			IntPtr value = runtimeTypeHandle.value;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
			vector2 = (Vector2)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1182 @ r8_v30 (System.IntPtr)+2B0]");
			Type[] array = (Type[])0;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1182 @ r8_v30 (System.IntPtr)+2A8] (should have been resolved before IL gen)");
			bool flag21 = (object)choiceTitle == null;
			num7 = 1f;
			num4 = unchecked((nint)null);
			Vector2 vector3 = default;
			string text = (string)(&vector3);
			runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
			if (!flag21)
			{
				choiceTitle.alignment = TextAnchor.LowerCenter;
				bool flag22 = (object)choiceTitle == null;
				num7 = 1f;
				num4 = unchecked((nint)null);
				text = (string)7;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
				if (!flag22)
				{
					choiceTitle.horizontalOverflow = HorizontalWrapMode.Wrap;
					bool flag23 = (object)choiceTitle == null;
					num7 = 1f;
					num4 = unchecked((nint)null);
					text = null;
					array = null;
					runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
					if (!flag23)
					{
						choiceTitle.verticalOverflow = VerticalWrapMode.Overflow;
						runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
						bool flag24 = (object)choiceTitle == null;
						num7 = 1f;
						num4 = unchecked((nint)null);
						text = (string)1;
						array = null;
						if (!flag24)
						{
							IntPtr value2 = runtimeTypeHandle.value;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1186 @ r8_v35 (System.IntPtr)+2D0]");
							array = (Type[])0;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1186 @ r8_v35 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
							Outline outline = gameObject.AddComponent<Outline>();
							bool flag25 = (object)outline == null;
							num7 = 1f;
							num4 = unchecked((nint)null);
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag25)
							{
								outline.effectColor = (Color)(&vector3);
								outline.effectDistance = vector;
								vector2 = vector;
								num7 = -2f;
								num4 = unchecked((nint)null);
								text = (string)vector;
								array = null;
								goto IL_0857;
							}
						}
					}
				}
			}
		}
		goto IL_0ada;
		IL_0857:
		bool flag26 = (object)choiceTitle == null;
		runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
		if (!flag26)
		{
			RectTransform rectTransform = choiceTitle.rectTransform;
			bool flag27 = (object)column == null;
			string text = null;
			runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
			if (!flag27)
			{
				Rect rect = column.rect;
				bool flag28 = (object)choiceTitle == null;
				text = (string)(object)column;
				Type[] array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
				if (!flag28)
				{
					int fontSize2 = choiceTitle.fontSize;
					num7 = (float)fontSize2 * 1.5f;
					bool flag29 = (object)rectTransform == null;
					text = null;
					array = null;
					runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
					if (!flag29)
					{
						rectTransform.sizeDelta = vector;
						num7 = choiceTitleGap;
						rectTransform.anchoredPosition = vector;
						rectTransform.SetAsLastSibling();
						SetChoiceText(choiceTitle, title);
						bool flag30 = (object)choiceTitle == null;
						vector2 = vector;
						text = title;
						array = null;
						runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
						if (!flag30)
						{
							gameObject2 = choiceTitle.gameObject;
							bool flag31 = (object)gameObject2 == null;
							vector2 = vector;
							text = null;
							array = null;
							runtimeTypeHandle = (RuntimeTypeHandle)choiceTitle;
							if (!flag31)
							{
								active = true;
								goto IL_0ba6;
							}
						}
					}
				}
			}
		}
		goto IL_0ada;
		IL_0ada:
		throw new NullReferenceException();
		IL_0ba6:
		gameObject2.SetActive(active);
	}

	private static void SetChoiceText(Text text, string value)
	{
		if (text != null)
		{
			text.text = value;
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				text.font = currentFont;
			}
		}
	}

	[IteratorStateMachine(typeof(_003CWaitLine_003Ed__76))]
	public IEnumerator WaitLine()
	{
		_003CWaitLine_003Ed__76 obj = new _003CWaitLine_003Ed__76(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	public void ShowArinLine(string key)
	{
		string text = LanguageManager.GetText(key);
		ShowLineText(arinText, text);
	}

	public void ShowArinText(string line)
	{
		ShowLineText(arinText, line);
	}

	public void ShowPlayerLine(string key)
	{
		string text = LanguageManager.GetText(key);
		ShowLineText(playerText, text);
	}

	public void ShowPlayerText(string line)
	{
		ShowLineText(playerText, line);
	}

	public void ClearPlayerLine()
	{
		ClearLine(playerText);
	}

	public unsafe void SetPlayerTextInstant(string line)
	{
		//IL_0062: Expected VT, but got Ref
		if (playerText != null)
		{
			StopLineRoutine(playerText);
			float baseAlpha = GetBaseAlpha(playerText);
			Color color = playerText.color;
			object obj = default;
			playerText.color = (Color)(&obj);
			int baseFontSize = GetBaseFontSize(playerText);
			playerText.fontSize = baseFontSize;
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				playerText.font = currentFont;
			}
			playerText.text = line;
		}
	}

	public void CutArinLine()
	{
		if (arinText != null)
		{
			if (voice != null)
			{
				voice.Stop();
			}
			StopLineRoutine(arinText);
			string text = arinText.text;
			if (!string.IsNullOrEmpty(text))
			{
				string text2 = arinText.text;
				string text3 = text2.TrimEnd();
				string text4 = text3 + "—";
				arinText.text = text4;
			}
		}
	}

	public void ClearLines()
	{
		ClearLine(playerText);
		ClearLine(arinText);
	}

	[IteratorStateMachine(typeof(_003CShake_003Ed__94))]
	private IEnumerator Shake()
	{
		_003CShake_003Ed__94 obj = new _003CShake_003Ed__94(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private void PlayArinVoice(string key)
	{
		if (voice == null)
		{
			SoundManager soundManager = UnityEngine.Object.FindFirstObjectByType<SoundManager>();
			if (soundManager != null)
			{
				voice = soundManager.Voice;
			}
		}
		if (!(voice != null))
		{
			return;
		}
		voice.Stop();
		if (!string.IsNullOrEmpty(key))
		{
			string path = "Voice/Massage/" + key;
			AudioClip audioClip = Resources.Load<AudioClip>(path);
			bool flag = audioClip == null;
			bool flag2 = !flag;
			AudioClip audioClip2 = audioClip;
			if (!flag2)
			{
				AudioClip audioClip3 = PickReaction(key);
				audioClip2 = audioClip3;
			}
			if (audioClip2 != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
				voice.Play();
				float length = audioClip2.length;
				lastLineVoiceSeconds = length;
			}
		}
	}

	private AudioClip PickReaction(string folder)
	{
		//IL_0115: Expected Obj, but got I4
		//IL_011d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0122: Expected Obj, but got Unknown
		//IL_012c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0131: Expected Obj, but got Unknown
		string path = "Voice/Reaction/" + folder;
		AudioClip[] array = Resources.LoadAll<AudioClip>(path);
		if (array.Length != 0)
		{
			int num = UnityEngine.Random.Range(0, array.Length);
			if (num < array.Length)
			{
				AudioClip result = array[num];
				if (array[num] == lastReaction && array.Length > 1)
				{
					int num2 = Array.IndexOf((object[])array, (object)array[num]);
					int maxExclusive = array.Length - 1;
					int num3 = UnityEngine.Random.Range(0, maxExclusive);
					object obj = num3 + 1;
					object obj2 = obj + num2;
					object obj3 = obj2 % array.Length;
					if ((nint)obj3 >= array.Length)
					{
						goto IL_018e;
					}
					result = array[obj3];
				}
				lastReaction = result;
				return result;
			}
			goto IL_018e;
		}
		return null;
		IL_018e:
		return (AudioClip)(object)new IndexOutOfRangeException();
	}

	private void PlayArinCueVoice()
	{
		if (voice != null && !string.IsNullOrEmpty(arinLineKey))
		{
			string folder = arinLineKey + "_cue";
			AudioClip audioClip = PickReaction(folder);
			if (audioClip != null)
			{
				voice.Stop();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
				voice.Play();
			}
		}
	}

	private void ShowLine(Text text, string key)
	{
		string text2 = LanguageManager.GetText(key);
		ShowLineText(text, text2);
	}

	private unsafe void ShowLineText(Text text, string line)
	{
		//IL_0146: Expected VT, but got Ref
		//IL_0252: Expected VT, but got Ref
		//IL_027f: Invalid comparison between Obj and F4
		if (!(text != null))
		{
			return;
		}
		lastLineVoiceSeconds = 0f;
		BubbleLine bubbleLine = new BubbleLine(line);
		if (text == arinText)
		{
			string key = LanguageManager.FindRecentKey(line);
			faceReleasePending = false;
			if (bodyPoseController != null)
			{
				bodyPoseController.PlayDialogueFace(key);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				int count = default;
				bodyPoseController.BeginFaceStages(key, count);
			}
			arinLineKey = key;
			PlayArinVoice(key);
		}
		StopLineRoutine(text);
		float baseAlpha = GetBaseAlpha(text);
		Color color = text.color;
		object obj = default;
		text.color = (Color)(&obj);
		Font currentFont = LanguageManager.GetCurrentFont();
		if (currentFont != null)
		{
			text.font = currentFont;
		}
		text.supportRichText = true;
		RectTransform rectTransform = text.rectTransform;
		Rect rect = rectTransform.rect;
		int baseFontSize = GetBaseFontSize(text);
		text.fontSize = baseFontSize;
		Vector2 extents = default;
		Font font = default;
		object obj2 = default;
		while (true)
		{
			int fontSize = text.fontSize;
			if (fontSize <= minBubbleFontSize)
			{
				break;
			}
			TextGenerationSettings generationSettings = text.GetGenerationSettings(extents);
			TextGenerator cachedTextGeneratorForLayout = text.cachedTextGeneratorForLayout;
			int length = bubbleLine.Length;
			int fontSize2 = text.fontSize;
			string str = bubbleLine.Build(length, fontSize2);
			float preferredHeight = cachedTextGeneratorForLayout.GetPreferredHeight(str, (TextGenerationSettings)(&font));
			float pixelsPerUnit = text.pixelsPerUnit;
			float num = preferredHeight / pixelsPerUnit;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) >= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num))
			{
				break;
			}
			int fontSize3 = text.fontSize;
			int fontSize4 = fontSize3 - 1;
			text.fontSize = fontSize4;
		}
		int length2 = bubbleLine.Length;
		lastLineLength = length2;
		int pauseCount = bubbleLine.PauseCount;
		lastLinePauses = pauseCount;
		int slowCount = bubbleLine.SlowCount;
		bool flag = 1f > typingSpeed;
		float num2 = 1f;
		if (!flag)
		{
			num2 = typingSpeed;
		}
		cueLine = bubbleLine;
		float num3 = (float)slowCount * 1.5f;
		float num4 = num3 / num2;
		lastLineSlowSeconds = num4;
		CueReached = false;
		CuesReached = 0;
		_003CTypeLine_003Ed__112 obj3 = new _003CTypeLine_003Ed__112(0);
		obj3._003C_003E4__this = this;
		obj3.text = text;
		obj3.line = bubbleLine;
		Coroutine value = StartCoroutine(obj3);
		((Dictionary<object, object>)(object)lineRoutines)[(object)text] = value;
	}

	[IteratorStateMachine(typeof(_003CTypeLine_003Ed__112))]
	private IEnumerator TypeLine(Text text, BubbleLine line)
	{
		_003CTypeLine_003Ed__112 obj = new _003CTypeLine_003Ed__112(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.text = text;
			obj.line = line;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private int AdvanceFaces(Text text, BubbleLine line, int shown, int next)
	{
		//IL_02ad: Expected I4, but got Obj
		//IL_001a: Expected I, but got Obj
		//IL_00a5: Expected Obj, but got I4
		//IL_0052: Expected Obj, but got I
		//IL_005b: Expected Obj, but got I4
		//IL_0237: Expected Obj, but got I
		//IL_0240: Unknown result type (might be due to invalid IL or missing references)
		//IL_0245: Expected Obj, but got Unknown
		//IL_024d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0252: Expected Obj, but got Unknown
		//IL_0069: Unknown result type (might be due to invalid IL or missing references)
		//IL_006e: Expected Obj, but got Unknown
		//IL_00e9: Expected I, but got Obj
		//IL_0121: Expected Obj, but got I
		//IL_012a: Expected Obj, but got I4
		//IL_027a: Expected Obj, but got I
		//IL_0283: Unknown result type (might be due to invalid IL or missing references)
		//IL_0288: Expected Obj, but got Unknown
		//IL_0290: Unknown result type (might be due to invalid IL or missing references)
		//IL_0295: Expected Obj, but got Unknown
		//IL_0138: Unknown result type (might be due to invalid IL or missing references)
		//IL_013d: Expected Obj, but got Unknown
		if (line != null)
		{
			int num2 = default;
			int num = num2;
			object obj9 = default;
			object obj18 = default;
			object obj19 = default;
			object obj20 = default;
			while (true)
			{
				List<int> faces = line.faces;
				if (line.faces == null)
				{
					break;
				}
				nint num3 = (nint)faces;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v77 @ r10_v3 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+12E]");
				if ((nint)0 >= (nint)0)
				{
					goto IL_0092;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v77 @ r10_v3 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+B0]");
				object obj = 0;
				object obj2 = 0;
				while (true)
				{
					object obj3 = obj2 + obj2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v65 @ r8_v3+v241 @ rax_v29*8]");
					if (0 == (nint)typeof(IReadOnlyCollection<int>))
					{
						break;
					}
					obj2++;
					object obj4 = obj2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v77 @ r10_v3 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+12E]");
					if ((nint)obj4 < 0)
					{
						continue;
					}
					goto IL_0092;
				}
				object obj5 = obj2 + obj2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v65 @ r8_v3+8+v297 @ rcx_v26*8]");
				object obj6 = (nint)0 << 4;
				object obj7 = obj6 + 312;
				object obj8 = obj7 + num3;
				goto IL_0367;
				IL_0367:
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v302 @ rdx_v4] (should have been resolved before IL gen)");
				if (num >= (nint)obj9)
				{
					goto IL_029a;
				}
				List<int> faces2 = line.faces;
				if (line.faces == null)
				{
					break;
				}
				nint num4 = (nint)faces2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v78 @ r10_v5 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+12E]");
				if ((nint)0 >= (nint)0)
				{
					goto IL_0161;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v78 @ r10_v5 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+B0]");
				object obj10 = 0;
				object obj11 = 0;
				while (true)
				{
					object obj12 = obj11 + obj11;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v357 @ r8_v12+v362 @ rcx_v19*8]");
					if (0 == (nint)typeof(IReadOnlyList<int>))
					{
						break;
					}
					obj11++;
					object obj13 = obj11;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v78 @ r10_v5 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+12E]");
					if ((nint)obj13 < 0)
					{
						continue;
					}
					goto IL_0161;
				}
				object obj14 = obj11 + obj11;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v357 @ r8_v12+8+v416 @ rcx_v21*8]");
				object obj15 = (nint)0 << 4;
				object obj16 = obj15 + 312;
				object obj17 = obj16 + num4;
				goto IL_0390;
				IL_0390:
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v421 @ r8_v5] (should have been resolved before IL gen)");
				if (shown >= (nint)obj18)
				{
					num++;
					if (text == arinText && bodyPoseController != null)
					{
						if ((object)bodyPoseController == null)
						{
							break;
						}
						bodyPoseController.NextFaceStage();
					}
					continue;
				}
				goto IL_029a;
				IL_029a:
				return num;
				IL_0161:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
				obj17 = obj19;
				goto IL_0390;
				IL_0092:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
				obj = 0;
				obj8 = obj20;
				goto IL_0367;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
	}

	private unsafe void ClearLine(Text text, bool instant = false)
	{
		//IL_0171: Expected VT, but got Ref
		if (!(text != null))
		{
			return;
		}
		if (text == arinText)
		{
			faceReleasePending = true;
			if (voice != null)
			{
				voice.Stop();
			}
		}
		StopLineRoutine(text);
		if (!instant && 0f < lineFadeOutDuration)
		{
			string text2 = text.text;
			if (!string.IsNullOrEmpty(text2))
			{
				_003CFadeOutLine_003Ed__115 obj = new _003CFadeOutLine_003Ed__115(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.text = text;
				Coroutine value = StartCoroutine(obj);
				((Dictionary<object, object>)(object)lineRoutines)[(object)text] = value;
				return;
			}
		}
		text.text = "";
		float baseAlpha = GetBaseAlpha(text);
		Color color = text.color;
		object obj2 = default;
		text.color = (Color)(&obj2);
	}

	[IteratorStateMachine(typeof(_003CFadeOutLine_003Ed__115))]
	private IEnumerator FadeOutLine(Text text)
	{
		_003CFadeOutLine_003Ed__115 obj = new _003CFadeOutLine_003Ed__115(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.text = text;
		return obj;
	}

	private void StopLineRoutine(Text text)
	{
		bool flag = ((HashSet<object>)(object)fadingLines).Remove((object)text);
		if (((Dictionary<object, object>)(object)lineRoutines).TryGetValue((object)text, out object value))
		{
			if (value != null)
			{
				StopCoroutine((Coroutine)value);
			}
			bool flag2 = ((Dictionary<object, object>)(object)lineRoutines).Remove((object)text);
		}
	}

	private int GetBaseFontSize(Text text)
	{
		//IL_009e: Expected I4, but got Obj
		int fontSize = default;
		if (lineBaseFontSizes != null)
		{
			if (lineBaseFontSizes.TryGetValue(text, out var _))
			{
				goto IL_008b;
			}
			if ((object)text != null)
			{
				fontSize = text.fontSize;
				if (lineBaseFontSizes != null)
				{
					((Dictionary<object, int>)(object)lineBaseFontSizes)[(object)text] = fontSize;
					goto IL_008b;
				}
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
		IL_008b:
		return fontSize;
	}

	private unsafe void FitFontSize(Text text, BubbleLine line)
	{
		//IL_00f8: Expected VT, but got Ref
		//IL_0125: Invalid comparison between Obj and F4
		RectTransform rectTransform = text.rectTransform;
		Rect rect = rectTransform.rect;
		int baseFontSize = GetBaseFontSize(text);
		text.fontSize = baseFontSize;
		Vector2 extents = default;
		Font font = default;
		object obj = default;
		while (true)
		{
			int fontSize = text.fontSize;
			if (fontSize > minBubbleFontSize)
			{
				TextGenerationSettings generationSettings = text.GetGenerationSettings(extents);
				TextGenerator cachedTextGeneratorForLayout = text.cachedTextGeneratorForLayout;
				int length = line.Length;
				int fontSize2 = text.fontSize;
				string str = line.Build(length, fontSize2);
				float preferredHeight = cachedTextGeneratorForLayout.GetPreferredHeight(str, (TextGenerationSettings)(&font));
				float pixelsPerUnit = text.pixelsPerUnit;
				float num = preferredHeight / pixelsPerUnit;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num))
				{
					int fontSize3 = text.fontSize;
					int fontSize4 = fontSize3 - 1;
					text.fontSize = fontSize4;
					continue;
				}
				break;
			}
			break;
		}
	}

	private float GetBaseAlpha(Text text)
	{
		Color color = default;
		if (!lineBaseAlphas.TryGetValue(text, out var _))
		{
			color = text.color;
			((Dictionary<object, float>)(object)lineBaseAlphas)[(object)text] = color.a;
		}
		return color.a;
	}

	private unsafe static void SetAlpha(Text text, float alpha)
	{
		//IL_001a: Expected VT, but got Ref
		Color color = text.color;
		object obj = default;
		text.color = (Color)(&obj);
	}

	public RageReaction()
	{
		Dictionary<Text, Coroutine> dictionary = new Dictionary<Text, Coroutine>();
		lineRoutines = dictionary;
		lineBaseAlphas = new Dictionary<Text, float>();
		lineBaseFontSizes = new Dictionary<Text, int>();
		extraChoiceButtons = new List<Button>();
		fadingLines = (HashSet<Text>)(object)new HashSet<object>();
	}
}
