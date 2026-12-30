using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace Lobby.DateSkip
{
	public class DateSkipSidePanel : MonoBehaviour
	{
		public struct Style
		{
			public Font font;

			public Color cardColor;

			public Color lineColor;

			public Color bandColor;

			public Color bandTextColor;

			public Color textColor;

			public Color lossColor;

			public Color highlightColor;

			public Color buttonColor;

			public float calendarRightEdge;

			public float verticalOffset;
		}

		[Serializable]
		[CompilerGenerated]
		private sealed class _003C_003Ec
		{
			public static readonly _003C_003Ec _003C_003E9;

			public static Func<string> _003C_003E9__25_0;

			static _003C_003Ec()
			{
				_003C_003Ec obj = new _003C_003Ec();
				_003C_003E9 = obj;
			}

			internal string _003CBuildMemo_003Eb__25_0()
			{
				return LanguageManager.GetText("dateskip_thought_title");
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass27_0
		{
			public string labelKey;

			internal string _003CAddStatusRow_003Eb__0()
			{
				return LanguageManager.GetText(labelKey);
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass40_0
		{
			public string labelKey;

			internal string _003CCreatePrimaryButton_003Eb__0()
			{
				return LanguageManager.GetText(labelKey);
			}
		}

		[CompilerGenerated]
		private sealed class _003CLossPopRoutine_003Ed__35 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DateSkipSidePanel _003C_003E4__this;

			public int amount;

			private Text _003Cpop_003E5__2;

			private Vector2 _003Cstart_003E5__3;

			private Vector2 _003Corigin_003E5__4;

			private float _003Ct_003E5__5;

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
			public _003CLossPopRoutine_003Ed__35(int _003C_003E1__state)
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
				//IL_0215: Expected I4, but got I8
				//IL_0563: Expected I4, but got Obj
				//IL_0117: Expected I, but got Obj
				//IL_018c: Expected VT, but got F4
				//IL_01df: Expected Obj, but got I
				//IL_0326: Expected I, but got Obj
				//IL_0335: Expected VT, but got Ref
				DateSkipSidePanel dateSkipSidePanel = _003C_003E4__this;
				Vector2 vector = default;
				object obj = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					Transform transform = dateSkipSidePanel.affectionValue.transform;
					Transform parent = transform.parent;
					bool flag = (object)parent == null;
					Transform transform2 = null;
					if (!flag)
					{
						bool flag2 = (object)parent.GetType() != typeof(RectTransform);
						transform2 = null;
						if (!flag2)
						{
							transform2 = parent;
						}
						if ((object)transform2 == null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							throw new NullReferenceException();
						}
					}
					Color color = default;
					TextAnchor alignment = default;
					Text text = _003C_003E4__this.CreateText(transform2, "LossPop", 34, color, alignment);
					_003Cpop_003E5__2 = text;
					_003Cpop_003E5__2.fontStyle = FontStyle.Bold;
					Text text2 = _003Cpop_003E5__2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					string text3 = $"-{arg}";
					nint num = (nint)text2;
					text2.text = text3;
					RectTransform rectTransform = _003Cpop_003E5__2.rectTransform;
					rectTransform.sizeDelta = vector;
					Vector2 sizeDelta = ((RectTransform)transform2).sizeDelta;
					float num2 = (float)sizeDelta * 0.5f;
					_ = 1092616192;
					float num3 = num2 - 30f;
					_003Cstart_003E5__3 = (Vector2)num3;
					RectTransform rectTransform2 = dateSkipSidePanel.affectionValue.rectTransform;
					Vector2 anchoredPosition = rectTransform2.anchoredPosition;
					_003Corigin_003E5__4 = anchoredPosition;
					_003Ct_003E5__5 = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (Lobby.DateSkip.DateSkipSidePanel)+78]");
					obj = 0;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num4 = deltaTime + _003Ct_003E5__5;
					_003Ct_003E5__5 = num4;
				}
				if (0.9f > _003Ct_003E5__5)
				{
					float num5 = _003Ct_003E5__5 / 0.9f;
					if ((object)_003Cpop_003E5__2 != null)
					{
						RectTransform rectTransform3 = _003Cpop_003E5__2.rectTransform;
						if ((object)rectTransform3 != null)
						{
							rectTransform3.anchoredPosition = vector;
							if ((object)_003Cpop_003E5__2 != null)
							{
								Color color2 = _003Cpop_003E5__2.color;
								Text text4 = _003Cpop_003E5__2;
								float num6 = num5 * num5;
								float num7 = 1f - num6;
								if ((object)_003Cpop_003E5__2 != null)
								{
									nint num8 = (nint)text4;
									_003Cpop_003E5__2.color = (Color)(&obj);
									if (0.25f > num5)
									{
										float num9 = _003Ct_003E5__5 * 70f;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
									}
									if ((object)_003C_003E4__this != null && (object)dateSkipSidePanel.affectionValue != null)
									{
										RectTransform rectTransform4 = dateSkipSidePanel.affectionValue.rectTransform;
										if ((object)rectTransform4 != null)
										{
											rectTransform4.anchoredPosition = vector;
											_003C_003E2__current = null;
											_003C_003E1__state = 1;
											return true;
										}
									}
								}
							}
						}
					}
				}
				else if ((object)_003C_003E4__this != null && (object)dateSkipSidePanel.affectionValue != null)
				{
					RectTransform rectTransform5 = dateSkipSidePanel.affectionValue.rectTransform;
					if ((object)rectTransform5 != null)
					{
						rectTransform5.anchoredPosition = vector;
						if ((object)_003Cpop_003E5__2 != null)
						{
							GameObject gameObject = _003Cpop_003E5__2.gameObject;
							UnityEngine.Object.Destroy(gameObject);
							return false;
						}
					}
				}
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
		private sealed class _003CSavedRoutine_003Ed__39 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DateSkipSidePanel _003C_003E4__this;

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
			public _003CSavedRoutine_003Ed__39(int _003C_003E1__state)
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
				//IL_00e8: Expected I4, but got I8
				//IL_017f: Expected I4, but got Obj
				DateSkipSidePanel dateSkipSidePanel = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						dateSkipSidePanel.showingSaved = true;
						string text = LanguageManager.GetText("dateskip_saved");
						if ((object)dateSkipSidePanel.saveLabel != null)
						{
							dateSkipSidePanel.saveLabel.text = text;
							WaitForSeconds waitForSeconds = new WaitForSeconds(1.5f);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_016b;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						dateSkipSidePanel.showingSaved = false;
						string text2 = LanguageManager.GetText("dateskip_save");
						if ((object)dateSkipSidePanel.saveLabel != null)
						{
							dateSkipSidePanel.saveLabel.text = text2;
							dateSkipSidePanel.saveLabelRoutine = null;
							goto IL_016b;
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_016b:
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

		[CompilerGenerated]
		private sealed class _003CThoughtRoutine_003Ed__37 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DateSkipSidePanel _003C_003E4__this;

			public string line;

			private float _003Cstart_003E5__2;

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
			public _003CThoughtRoutine_003Ed__37(int _003C_003E1__state)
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
				//IL_0124: Expected I4, but got I8
				//IL_034e: Expected I4, but got Obj
				//IL_0039: Expected Obj, but got I4
				//IL_00cd: Expected I4, but got I8
				//IL_0076: Expected I4, but got I8
				//IL_0219: Expected VT, but got Ref
				//IL_0323: Expected VT, but got Ref
				//IL_02c6: Expected VT, but got Ref
				DateSkipSidePanel dateSkipSidePanel = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				float num;
				float num2;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj != 1)
						{
							goto IL_0332;
						}
						_003C_003E1__state = -1;
						float deltaTime = Time.deltaTime;
						num = (_003Ct_003E5__3 = deltaTime + _003Ct_003E5__3);
						if ((object)_003C_003E4__this != null)
						{
							goto IL_034e;
						}
					}
					else
					{
						_003C_003E1__state = -1;
						float deltaTime2 = Time.deltaTime;
						num2 = (_003Ct_003E5__3 = deltaTime2 + _003Ct_003E5__3);
						if ((object)_003C_003E4__this != null)
						{
							goto IL_036e;
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null && (object)dateSkipSidePanel.thoughtText != null)
					{
						_003Cstart_003E5__2 = dateSkipSidePanel.thoughtText.color.a;
						_003Ct_003E5__3 = 0f;
						num2 = _003Ct_003E5__3;
						goto IL_036e;
					}
				}
				goto IL_0340;
				IL_0340:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_034e:
				object obj2 = default;
				if (0.35f > num)
				{
					if ((object)dateSkipSidePanel.thoughtText != null)
					{
						Color color = dateSkipSidePanel.thoughtText.color;
						dateSkipSidePanel.thoughtText.color = (Color)(&obj2);
						_003C_003E2__current = null;
						_003C_003E1__state = 2;
						goto IL_03b0;
					}
				}
				else if ((object)dateSkipSidePanel.thoughtText != null)
				{
					Color color2 = dateSkipSidePanel.thoughtText.color;
					dateSkipSidePanel.thoughtText.color = (Color)(&obj2);
					dateSkipSidePanel.thoughtRoutine = null;
					goto IL_0332;
				}
				goto IL_0340;
				IL_03b0:
				return true;
				IL_036e:
				if (0.2f > num2)
				{
					float num3 = _003Ct_003E5__3 / 0.2f;
					if (0f > num3 || num3 > 1f)
					{
					}
					if ((object)dateSkipSidePanel.thoughtText != null)
					{
						Color color3 = dateSkipSidePanel.thoughtText.color;
						dateSkipSidePanel.thoughtText.color = (Color)(&obj2);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						goto IL_03b0;
					}
				}
				else if ((object)dateSkipSidePanel.thoughtText != null)
				{
					dateSkipSidePanel.thoughtText.text = line;
					_003Ct_003E5__3 = 0f;
					num = _003Ct_003E5__3;
					goto IL_034e;
				}
				goto IL_0340;
				IL_0332:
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

		private const float ColumnWidth = 540f;

		private const float ColumnGap = 70f;

		private const float ButtonHeight = 92f;

		private Style style;

		private Text thoughtText;

		private Text affectionValue;

		private Text countdownValue;

		private Button skipButton;

		private Button saveButton;

		private Button workButton;

		private Text saveLabel;

		private Coroutine thoughtRoutine;

		private Coroutine saveLabelRoutine;

		private bool showingSaved;

		private int daysLeft;

		private string thoughtKey;

		private readonly List<KeyValuePair<Text, Func<string>>> localized;

		public Action OnSkip;

		public Action OnSave;

		public Action OnWork;

		public void Init(RectTransform parent, Style panelStyle)
		{
			//IL_0093: Expected VT, but got Obj
			style = (Style)panelStyle.font;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [panelStyle @ r8 (Lobby.DateSkip.DateSkipSidePanel+Style)+10]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [panelStyle @ r8 (Lobby.DateSkip.DateSkipSidePanel+Style)+20]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [panelStyle @ r8 (Lobby.DateSkip.DateSkipSidePanel+Style)+30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [panelStyle @ r8 (Lobby.DateSkip.DateSkipSidePanel+Style)+40]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [panelStyle @ r8 (Lobby.DateSkip.DateSkipSidePanel+Style)+50]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [panelStyle @ r8 (Lobby.DateSkip.DateSkipSidePanel+Style)+60]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [panelStyle @ r8 (Lobby.DateSkip.DateSkipSidePanel+Style)+70]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [panelStyle @ r8 (Lobby.DateSkip.DateSkipSidePanel+Style)+80]");
			_ = 0;
			Vector2 vector = default;
			RectTransform column = CreateRect(parent, "SideColumn", vector, vector);
			BuildMemo(column, 230f);
			BuildStatus(column, -40f);
			BuildButtons(column, -150f);
			SetArrived(arrived: false);
			if (Application.isPlaying)
			{
				Action value = HandleLanguageChanged;
				LanguageManager.OnLanguageChanged += value;
			}
		}

		private void OnDestroy()
		{
			Action value = HandleLanguageChanged;
			LanguageManager.OnLanguageChanged -= value;
		}

		private unsafe void Localize(Text text, Func<string> get)
		{
			//IL_0028: Expected Obj, but got I
			//IL_0087: Expected Obj, but got I
			//IL_00a7: Expected Obj, but got I
			//IL_0066: Expected VT, but got Ref
			List<KeyValuePair<Text, Func<string>>> list = localized;
			KeyValuePair<Text, Func<string>> keyValuePair = new KeyValuePair<Text, Func<string>>(text, get);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v38 @ rdi_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+1C]");
			_ = (nint)0 + (nint)1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v38 @ rdi_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+10]");
			object obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v38 @ rdi_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+18]");
			nint num = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rdx_v4+18]");
			if (num >= 0)
			{
				object obj2 = default;
				list.AddWithResize((KeyValuePair<Text, Func<string>>)(&obj2));
				nint num2 = 0;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v38 @ rdi_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+18]");
				object obj3 = (nint)0 + (nint)1;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v38 @ rdi_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+18]");
				object obj4 = (nint)0 + (nint)2;
				object obj5 = obj4 + obj4;
				_ = 0;
				nint num2 = 0;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: get.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			string text2 = default;
			text.text = text2;
		}

		private void HandleLanguageChanged()
		{
			//IL_0052: Expected Obj, but got I4
			//IL_005b: Expected Obj, but got I4
			//IL_00a0: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a5: Expected Obj, but got Unknown
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				Text[] componentsInChildren = GetComponentsInChildren<Text>(includeInactive: true);
				object obj = 0;
				object obj2 = 0;
				while ((nint)obj2 < componentsInChildren.Length)
				{
					componentsInChildren[obj].font = currentFont;
					obj++;
					obj2 = obj;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
			nint num = 0;
			List<KeyValuePair<Text, Func<string>>>.Enumerator enumerator = default;
			Component component = default;
			object obj3 = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					if ((object)component != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v373 @ stack_-18 (UnityEngine.Component)+18] (should have been resolved before IL gen)");
						if (obj3 == null)
						{
							break;
						}
						object obj4 = obj3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v388 @ r8_v8+5F0]");
						num = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v388 @ r8_v8+5E8] (should have been resolved before IL gen)");
						continue;
					}
					throw new NullReferenceException();
				}
				enumerator.Dispose();
				return;
			}
			throw new NullReferenceException();
		}

		private unsafe void BuildMemo(RectTransform column, float y)
		{
			//IL_0013: Unknown result type (might be due to invalid IL or missing references)
			//IL_0018: Expected Obj, but got Unknown
			//IL_0518: Unknown result type (might be due to invalid IL or missing references)
			//IL_051d: Expected VT, but got Unknown
			//IL_0030: Unknown result type (might be due to invalid IL or missing references)
			//IL_0035: Expected VT, but got Unknown
			//IL_007f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0084: Expected VT, but got Unknown
			//IL_00d6: Unknown result type (might be due to invalid IL or missing references)
			//IL_00db: Expected VT, but got Unknown
			//IL_0130: Unknown result type (might be due to invalid IL or missing references)
			//IL_0135: Expected VT, but got Unknown
			//IL_0155: Unknown result type (might be due to invalid IL or missing references)
			//IL_015a: Expected VT, but got Unknown
			//IL_01a4: Unknown result type (might be due to invalid IL or missing references)
			//IL_01a9: Expected VT, but got Unknown
			//IL_02e9: Unknown result type (might be due to invalid IL or missing references)
			//IL_02ee: Expected VT, but got Unknown
			//IL_03f5: Unknown result type (might be due to invalid IL or missing references)
			//IL_03fa: Expected VT, but got Unknown
			//IL_040e: Expected native int or pointer, but got VT
			//IL_043b: Expected Obj, but got I
			//IL_04b0: Expected Obj, but got I
			//IL_04d0: Expected Obj, but got I
			//IL_0475: Unknown result type (might be due to invalid IL or missing references)
			//IL_047a: Expected VT, but got Unknown
			object obj2 = default;
			object obj = obj2 - 95;
			Vector2 vector = default;
			RectTransform rectTransform = CreateRect(column, "Memo", vector, vector);
			_ = (float)Math.PI / 120f;
			Vector3 euler = (Vector3)(obj - 73);
			Quaternion quaternion = Quaternion.Euler(euler);
			Quaternion localRotation = (Quaternion)(obj - 57);
			_ = quaternion.x;
			rectTransform.localRotation = localRotation;
			GameObject gameObject = rectTransform.gameObject;
			Image image = gameObject.AddComponent<Image>();
			RoundedSprite.Apply(image, 14f);
			Color color = (Color)(obj - 57);
			image.color = color;
			image.raycastTarget = false;
			GameObject gameObject2 = image.gameObject;
			Shadow shadow = gameObject2.AddComponent<Shadow>();
			Color effectColor = (Color)(obj - 57);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45030]");
			_ = 0;
			shadow.effectColor = effectColor;
			shadow.effectDistance = vector;
			RectTransform rectTransform2 = CreateRect(rectTransform, "Tape", vector, vector);
			_ = -0.08726646f;
			Vector3 euler2 = (Vector3)(obj - 73);
			Quaternion quaternion2 = Quaternion.Euler(euler2);
			Quaternion localRotation2 = (Quaternion)(obj - 57);
			_ = quaternion2.x;
			rectTransform2.localRotation = localRotation2;
			GameObject gameObject3 = rectTransform2.gameObject;
			Image image2 = gameObject3.AddComponent<Image>();
			RoundedSprite.Apply(image2, 4f);
			Color color2 = (Color)(obj - 57);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45040]");
			_ = 0;
			image2.color = color2;
			image2.raycastTarget = false;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.DateSkipSidePanel)+48]");
			_ = 0;
			Color color3 = default;
			TextAnchor alignment = default;
			Text text = CreateText(rectTransform, "Title", 26, color3, alignment);
			text.fontStyle = FontStyle.Bold;
			Func<string> get = _003C_003Ec._003C_003E9__25_0;
			if (_003C_003Ec._003C_003E9__25_0 == null)
			{
				get = (_003C_003Ec._003C_003E9__25_0 = () => LanguageManager.GetText("dateskip_thought_title"));
			}
			Localize(text, get);
			RectTransform rectTransform3 = text.rectTransform;
			rectTransform3.anchorMin = vector;
			rectTransform3.anchorMax = vector;
			rectTransform3.offsetMin = vector;
			rectTransform3.offsetMax = vector;
			RectTransform rectTransform4 = CreateRect(rectTransform, "TitleLine", vector, vector);
			rectTransform4.anchorMin = vector;
			rectTransform4.anchorMax = vector;
			rectTransform4.offsetMin = vector;
			rectTransform4.offsetMax = vector;
			GameObject gameObject4 = rectTransform4.gameObject;
			Image image3 = gameObject4.AddComponent<Image>();
			Color color4 = (Color)(obj - 73);
			_ = 1051931443;
			image3.color = color4;
			image3.raycastTarget = false;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.DateSkipSidePanel)+68]");
			_ = 0;
			Text text2 = CreateText(rectTransform, "Thought", 34, color3, alignment);
			thoughtText = text2;
			RectTransform rectTransform5 = thoughtText.rectTransform;
			rectTransform5.anchorMin = vector;
			rectTransform5.anchorMax = vector;
			rectTransform5.offsetMin = vector;
			rectTransform5.offsetMax = vector;
			thoughtText.horizontalOverflow = HorizontalWrapMode.Wrap;
			thoughtText.lineSpacing = 1.25f;
			List<KeyValuePair<Text, Func<string>>> list = localized;
			Func<string> value = () => (thoughtKey != null) ? LanguageManager.GetText(thoughtKey) : "";
			KeyValuePair<Text, Func<string>> keyValuePair = (KeyValuePair<Text, Func<string>>)(obj - 57);
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)keyValuePair, new KeyValuePair<Text, Func<string>>(thoughtText, value));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ r14_v5 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+1C]");
			_ = (nint)0 + (nint)1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ r14_v5 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+10]");
			object obj3 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ r14_v5 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+18]");
			nint num = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v388 @ rdx_v53+18]");
			if (num >= 0)
			{
				KeyValuePair<Text, Func<string>> item = (KeyValuePair<Text, Func<string>>)(obj - 73);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-39]");
				_ = 0;
				list.AddWithResize(item);
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ r14_v5 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+18]");
				object obj4 = (nint)0 + (nint)1;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ r14_v5 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+18]");
				object obj5 = (nint)0 + (nint)2;
				object obj6 = obj5 + obj5;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-39]");
				_ = 0;
			}
		}

		private unsafe void BuildStatus(RectTransform column, float y)
		{
			//IL_0049: Expected VT, but got Ref
			//IL_00c5: Expected VT, but got Ref
			//IL_0155: Expected Obj, but got I
			//IL_01af: Expected Obj, but got I
			//IL_01cf: Expected Obj, but got I
			//IL_0193: Expected VT, but got Ref
			Vector2 vector = default;
			RectTransform rectTransform = CreateRect(column, "Status", vector, vector);
			GameObject gameObject = rectTransform.gameObject;
			Image image = gameObject.AddComponent<Image>();
			RoundedSprite.Apply(image, 14f);
			object obj = default;
			image.color = (Color)(&obj);
			image.raycastTarget = false;
			Text text = AddStatusRow(rectTransform, 37f, "dateskip_affection");
			affectionValue = text;
			affectionValue.supportRichText = true;
			RectTransform rectTransform2 = CreateRect(rectTransform, "Divider", vector, vector);
			GameObject gameObject2 = rectTransform2.gameObject;
			Image image2 = gameObject2.AddComponent<Image>();
			image2.color = (Color)(&obj);
			image2.raycastTarget = false;
			Text text2 = AddStatusRow(rectTransform, -37f, "dateskip_visit_label");
			countdownValue = text2;
			List<KeyValuePair<Text, Func<string>>> list = localized;
			Func<string> value = CountdownText;
			KeyValuePair<Text, Func<string>> keyValuePair = new KeyValuePair<Text, Func<string>>(countdownValue, value);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v115 @ rsi_v4 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+1C]");
			_ = (nint)0 + (nint)1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v115 @ rsi_v4 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+10]");
			object obj2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v115 @ rsi_v4 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+18]");
			nint num = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v153 @ rdx_v20+18]");
			if (num >= 0)
			{
				list.AddWithResize((KeyValuePair<Text, Func<string>>)(&obj));
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v115 @ rsi_v4 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+18]");
			object obj3 = (nint)0 + (nint)1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v115 @ rsi_v4 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.UI.Text, System.Func`1<System.String>>>)+18]");
			object obj4 = (nint)0 + (nint)2;
			object obj5 = obj4 + obj4;
			_ = 0;
		}

		private Text AddStatusRow(RectTransform card, float y, string labelKey)
		{
			_003C_003Ec__DisplayClass27_0 CS_0024_003C_003E8__locals3 = new _003C_003Ec__DisplayClass27_0();
			if (CS_0024_003C_003E8__locals3 != null)
			{
				CS_0024_003C_003E8__locals3.labelKey = labelKey;
				Vector2 vector = default;
				RectTransform parent = CreateRect(card, "Row", vector, vector);
				Color color = default;
				TextAnchor alignment = default;
				Text text = CreateText(parent, "Label", 28, color, alignment);
				if ((object)text != null)
				{
					RectTransform rectTransform = text.rectTransform;
					if ((object)rectTransform != null)
					{
						rectTransform.anchorMin = vector;
						rectTransform.anchorMax = vector;
						rectTransform.offsetMin = vector;
						rectTransform.offsetMax = vector;
						Func<string> get = () => LanguageManager.GetText(CS_0024_003C_003E8__locals3.labelKey);
						Localize(text, get);
						Text text2 = CreateText(parent, "Value", 32, color, alignment);
						if ((object)text2 != null)
						{
							RectTransform rectTransform2 = text2.rectTransform;
							if ((object)rectTransform2 != null)
							{
								rectTransform2.anchorMin = vector;
								rectTransform2.anchorMax = vector;
								rectTransform2.offsetMin = vector;
								rectTransform2.offsetMax = vector;
								text2.fontStyle = FontStyle.Bold;
								return text2;
							}
						}
					}
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		private void BuildButtons(RectTransform column, float topY)
		{
			Vector2 position = default;
			Vector2 size = default;
			string text = default;
			int fontSize = default;
			ref Text text2 = default;
			Button button = CreateGhostButton(column, "Btn_Skip", position, size, text, fontSize, out text2);
			skipButton = button;
			Button button2 = CreateGhostButton(column, "Btn_Save", position, size, text, fontSize, out text2);
			saveButton = button2;
			Func<string> get = () =>
			{
				bool flag = !showingSaved;
				string key = "dateskip_save";
				if (!flag)
				{
					key = "dateskip_saved";
				}
				return LanguageManager.GetText(key);
			};
			Localize(saveLabel, get);
			Button button3 = CreatePrimaryButton(column, "Btn_Work", position, size, text);
			workButton = button3;
			Button button4 = skipButton;
			UnityAction call = () =>
			{
				Action onSkip = OnSkip;
				if (OnSkip != null)
				{
					IntPtr invoke_impl = ((Delegate)onSkip).invoke_impl;
					IntPtr method = ((Delegate)onSkip).method;
					IntPtr method_code = ((Delegate)onSkip).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v12 @ rax_v1 (System.IntPtr) (should have been resolved before IL gen)");
				}
			};
			button4.onClick.AddListener(call);
			Button button5 = saveButton;
			UnityAction call2 = () =>
			{
				Action onSave = OnSave;
				if (OnSave != null)
				{
					IntPtr invoke_impl = ((Delegate)onSave).invoke_impl;
					IntPtr method = ((Delegate)onSave).method;
					IntPtr method_code = ((Delegate)onSave).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v12 @ rax_v1 (System.IntPtr) (should have been resolved before IL gen)");
				}
			};
			button5.onClick.AddListener(call2);
			Button button6 = workButton;
			UnityAction call3 = () =>
			{
				Action onWork = OnWork;
				if (OnWork != null)
				{
					IntPtr invoke_impl = ((Delegate)onWork).invoke_impl;
					IntPtr method = ((Delegate)onWork).method;
					IntPtr method_code = ((Delegate)onWork).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v12 @ rax_v1 (System.IntPtr) (should have been resolved before IL gen)");
				}
			};
			button6.onClick.AddListener(call3);
		}

		public void SetArrived(bool arrived)
		{
			GameObject gameObject = skipButton.gameObject;
			bool active = (byte)((arrived ? 1u : 0u) ^ 1u) != 0;
			gameObject.SetActive(active);
			GameObject gameObject2 = workButton.gameObject;
			gameObject2.SetActive(arrived);
			GameObject gameObject3 = saveButton.gameObject;
			gameObject3.SetActive(arrived);
		}

		public void SetInteractable(bool interactable)
		{
			skipButton.interactable = interactable;
			saveButton.interactable = interactable;
			workButton.interactable = interactable;
		}

		public void SetCountdown(int days)
		{
			daysLeft = days;
			string text2;
			if (daysLeft > 0)
			{
				string text = LanguageManager.GetText("dateskip_countdown");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				text2 = string.Format(text, arg);
			}
			else
			{
				text2 = LanguageManager.GetText("dateskip_arrived");
			}
			countdownValue.text = text2;
		}

		private string CountdownText()
		{
			if (daysLeft > 0)
			{
				string text = LanguageManager.GetText("dateskip_countdown");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				return string.Format(text, arg);
			}
			return LanguageManager.GetText("dateskip_arrived");
		}

		public unsafe void SetAffection(float affection, int totalLoss)
		{
			//IL_003c: Expected VT, but got Ref
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6BD6]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = default;
			string arg3;
			if (num > 0)
			{
				object obj = default;
				string arg = ColorUtility.ToHtmlStringRGB((Color)(&obj));
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				string text = $"  <color=#{arg}>(-{arg2})</color>";
				arg3 = text;
			}
			else
			{
				arg3 = "";
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg4 = default;
			string text2 = $"{arg4:0}{arg3}";
			affectionValue.text = text2;
		}

		public void PopLoss(int amount)
		{
			_003CLossPopRoutine_003Ed__35 obj = new _003CLossPopRoutine_003Ed__35(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.amount = amount;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CLossPopRoutine_003Ed__35))]
		private IEnumerator LossPopRoutine(int amount)
		{
			_003CLossPopRoutine_003Ed__35 obj = new _003CLossPopRoutine_003Ed__35(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.amount = amount;
			return obj;
		}

		public unsafe void SetThought(string key, bool instant = false)
		{
			//IL_00a8: Expected VT, but got Ref
			if (thoughtRoutine != null)
			{
				StopCoroutine(thoughtRoutine);
			}
			thoughtKey = key;
			string text = LanguageManager.GetText(key);
			if (!instant)
			{
				_003CThoughtRoutine_003Ed__37 obj = new _003CThoughtRoutine_003Ed__37(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.line = text;
				Coroutine coroutine = StartCoroutine(obj);
				thoughtRoutine = coroutine;
			}
			else
			{
				thoughtText.text = text;
				Color color = thoughtText.color;
				object obj2 = default;
				thoughtText.color = (Color)(&obj2);
			}
		}

		[IteratorStateMachine(typeof(_003CThoughtRoutine_003Ed__37))]
		private IEnumerator ThoughtRoutine(string line)
		{
			_003CThoughtRoutine_003Ed__37 obj = new _003CThoughtRoutine_003Ed__37(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.line = line;
			return obj;
		}

		public void FlashSaved()
		{
			if (saveLabelRoutine != null)
			{
				StopCoroutine(saveLabelRoutine);
			}
			_003CSavedRoutine_003Ed__39 obj = new _003CSavedRoutine_003Ed__39(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
			saveLabelRoutine = coroutine;
		}

		[IteratorStateMachine(typeof(_003CSavedRoutine_003Ed__39))]
		private IEnumerator SavedRoutine()
		{
			_003CSavedRoutine_003Ed__39 obj = new _003CSavedRoutine_003Ed__39(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private unsafe Button CreatePrimaryButton(RectTransform parent, string name, Vector2 position, Vector2 size, string labelKey)
		{
			//IL_00af: Expected VT, but got Ref
			//IL_012c: Expected VT, but got Ref
			//IL_01d5: Expected VT, but got Ref
			//IL_01fc: Expected VT, but got Ref
			//IL_01fc: Expected VT, but got Ref
			_003C_003Ec__DisplayClass40_0 CS_0024_003C_003E8__locals3 = new _003C_003Ec__DisplayClass40_0();
			if (CS_0024_003C_003E8__locals3 != null)
			{
				string labelKey2 = default;
				CS_0024_003C_003E8__locals3.labelKey = labelKey2;
				Vector2 size2 = default;
				RectTransform rectTransform = CreateRect(parent, name, position, size2);
				if ((object)rectTransform != null)
				{
					GameObject gameObject = rectTransform.gameObject;
					if ((object)gameObject != null)
					{
						Image image = gameObject.AddComponent<Image>();
						RoundedSprite.Apply(image, 16f);
						if ((object)image != null)
						{
							Vector2 vector = default;
							image.color = (Color)(&vector);
							image.raycastTarget = false;
							image.raycastTarget = true;
							GameObject gameObject2 = rectTransform.gameObject;
							if ((object)gameObject2 != null)
							{
								Shadow shadow = gameObject2.AddComponent<Shadow>();
								if ((object)shadow != null)
								{
									shadow.effectColor = (Color)(&vector);
									Vector2 vector2 = default;
									shadow.effectDistance = vector2;
									RectTransform rectTransform2 = CreateRect(rectTransform, "Inset", vector2, vector2);
									if ((object)rectTransform2 != null)
									{
										rectTransform2.anchorMin = vector2;
										rectTransform2.anchorMax = vector2;
										rectTransform2.offsetMin = vector2;
										rectTransform2.offsetMax = vector2;
										GameObject gameObject3 = rectTransform2.gameObject;
										if ((object)gameObject3 != null)
										{
											Image image2 = gameObject3.AddComponent<Image>();
											RoundedSprite.Apply(image2, 11f, ringOnly: true);
											if ((object)image2 != null)
											{
												image2.color = (Color)(&vector);
												image2.raycastTarget = false;
												object obj = default;
												Color color = default;
												Button result = AddButton(rectTransform, image, (Color)(&obj), (Color)(&vector), color);
												TextAnchor alignment = default;
												Text text = CreateText(rectTransform, "Label", 34, color, alignment);
												if ((object)text != null)
												{
													RectTransform rectTransform3 = text.rectTransform;
													if ((object)rectTransform3 != null)
													{
														rectTransform3.anchorMin = vector2;
														rectTransform3.anchorMax = vector2;
														rectTransform3.offsetMin = vector2;
														rectTransform3.offsetMax = vector2;
														text.fontStyle = FontStyle.Bold;
														Func<string> get = () => LanguageManager.GetText(CS_0024_003C_003E8__locals3.labelKey);
														Localize(text, get);
														return result;
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
			return (Button)(object)new NullReferenceException();
		}

		private unsafe Button CreateGhostButton(RectTransform parent, string name, Vector2 position, Vector2 size, string label, int fontSize, out Text text)
		{
			//IL_00ad: Expected VT, but got Ref
			//IL_0160: Expected VT, but got Ref
			//IL_0187: Expected VT, but got Ref
			//IL_0187: Expected VT, but got Ref
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6BDC]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Vector2 size2 = default;
			RectTransform rectTransform = CreateRect(parent, name, position, size2);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Image image = gameObject.AddComponent<Image>();
					RoundedSprite.Apply(image, 14f);
					if ((object)image != null)
					{
						Vector2 vector = default;
						image.color = (Color)(&vector);
						image.raycastTarget = false;
						image.raycastTarget = true;
						Vector2 vector2 = default;
						RectTransform rectTransform2 = CreateRect(rectTransform, "Ring", vector2, vector2);
						if ((object)rectTransform2 != null)
						{
							rectTransform2.anchorMin = vector2;
							rectTransform2.anchorMax = vector2;
							rectTransform2.offsetMin = vector2;
							rectTransform2.offsetMax = vector2;
							GameObject gameObject2 = rectTransform2.gameObject;
							if ((object)gameObject2 != null)
							{
								Image image2 = gameObject2.AddComponent<Image>();
								RoundedSprite.Apply(image2, 14f, ringOnly: true);
								if ((object)image2 != null)
								{
									image2.color = (Color)(&vector);
									image2.raycastTarget = false;
									object obj = default;
									Color color = default;
									Button result = AddButton(rectTransform, image, (Color)(&vector), (Color)(&obj), color);
									int fontSize2 = default;
									TextAnchor alignment = default;
									Text text2 = CreateText(rectTransform, "Label", fontSize2, color, alignment);
									object obj2 = text2;
									if (obj2 != null)
									{
										RectTransform rectTransform3 = ((Graphic)obj2).rectTransform;
										if ((object)rectTransform3 != null)
										{
											rectTransform3.anchorMin = vector2;
											rectTransform3.anchorMax = vector2;
											rectTransform3.offsetMin = vector2;
											rectTransform3.offsetMax = vector2;
											if (obj2 != null)
											{
												((Text)obj2).fontStyle = FontStyle.Bold;
												object obj3 = obj2;
												if (obj2 != null)
												{
													object obj4 = obj3;
													Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v799 @ r8_v35+5E8] (should have been resolved before IL gen)");
													return result;
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
			return (Button)(object)new NullReferenceException();
		}

		private unsafe static Button AddButton(RectTransform rect, Image target, Color normal, Color highlighted, Color pressed)
		{
			//IL_0078: Expected VT, but got Ref
			if ((object)rect != null)
			{
				GameObject gameObject = rect.gameObject;
				if ((object)gameObject != null)
				{
					Button button = gameObject.AddComponent<Button>();
					if ((object)button != null)
					{
						button.targetGraphic = target;
						object obj = default;
						button.colors = (ColorBlock)(&obj);
						return button;
					}
				}
			}
			return (Button)(object)new NullReferenceException();
		}

		private unsafe static Image AddRounded(RectTransform rect, Color color, float radius, bool ring = false)
		{
			//IL_007c: Expected VT, but got Ref
			if ((object)rect != null)
			{
				GameObject gameObject = rect.gameObject;
				if ((object)gameObject != null)
				{
					Image image = gameObject.AddComponent<Image>();
					RoundedSprite.Apply(image, radius, ring);
					if ((object)image != null)
					{
						object obj = default;
						image.color = (Color)(&obj);
						image.raycastTarget = false;
						return image;
					}
				}
			}
			return (Image)(object)new NullReferenceException();
		}

		private static RectTransform CreateRect(Transform parent, string name, Vector2 position, Vector2 size)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_004a: Expected VT, but got Obj
			//IL_007d: Expected I, but got Obj
			//IL_008d: Expected Obj, but got I
			//IL_00be: Expected VT, but got Obj
			//IL_012e: Expected VT, but got Obj
			//IL_0137: Expected VT, but got I4
			//IL_0147: Expected VT, but got Obj
			//IL_0179: Expected VT, but got Obj
			//IL_0182: Expected VT, but got I4
			//IL_0188: Expected Obj, but got I
			//IL_0190: Expected VT, but got Obj
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			Vector2 vector = position;
			Vector2 vector2 = size;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v138 @ rdx_v17 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag2 = obj == null;
					vector = position;
					vector2 = size;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					return (RectTransform)(object)new IndexOutOfRangeException();
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag3 = (object)gameObject == null;
				vector = (Vector2)array;
				vector2 = (Vector2)0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag3)
				{
					RectTransform component = gameObject.GetComponent<RectTransform>();
					bool flag4 = (object)component == null;
					vector = (Vector2)array;
					vector2 = (Vector2)0;
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						component.SetParent(parent, worldPositionStays: false);
						Vector2 vector3 = default;
						component.anchorMin = vector3;
						component.anchorMax = vector3;
						component.pivot = vector3;
						component.anchoredPosition = position;
						component.sizeDelta = size;
						return component;
					}
				}
			}
			throw new NullReferenceException();
		}

		private unsafe Text CreateText(Transform parent, string name, int fontSize, Color color, TextAnchor alignment)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_004a: Expected VT, but got Obj
			//IL_007d: Expected I, but got Obj
			//IL_008d: Expected Obj, but got I
			//IL_00be: Expected VT, but got Obj
			//IL_0147: Expected VT, but got Obj
			//IL_018f: Expected VT, but got Obj
			//IL_01d2: Expected Obj, but got VT
			//IL_0221: Expected Obj, but got I
			//IL_022a: Expected VT, but got Obj
			//IL_01f9: Expected Obj, but got VT
			//IL_0286: Expected VT, but got Ref
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = name;
			int num = fontSize;
			string text2 = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				if ((object)typeFromHandle != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v162 @ rdx_v21 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag2 = obj == null;
					text = name;
					num = fontSize;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					return (Text)(object)new IndexOutOfRangeException();
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag3 = (object)gameObject == null;
				text = (string)(object)array;
				num = 0;
				text2 = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag3)
				{
					Transform transform = gameObject.transform;
					bool flag4 = (object)transform == null;
					text = (string)(object)array;
					num = 0;
					text2 = null;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						transform.SetParent(parent, worldPositionStays: false);
						Text text3 = gameObject.AddComponent<Text>();
						Font font;
						if ((UnityEngine.Object)style != null)
						{
							font = (Font)style;
							text2 = null;
							runtimeTypeHandle = (RuntimeTypeHandle)style;
						}
						else
						{
							font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
							text2 = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)"LegacyRuntime.ttf";
						}
						bool flag5 = (object)text3 == null;
						text = null;
						num = 0;
						if (!flag5)
						{
							text3.font = font;
							text3.fontSize = fontSize;
							object obj3 = default;
							text3.color = (Color)(&obj3);
							TextAnchor alignment2 = default;
							text3.alignment = alignment2;
							text3.raycastTarget = false;
							return text3;
						}
					}
				}
			}
			throw new NullReferenceException();
		}

		private static void Place(RectTransform rect, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax)
		{
			rect.anchorMin = anchorMin;
			rect.anchorMax = anchorMax;
			rect.offsetMin = offsetMin;
			Vector2 offsetMax2 = default;
			rect.offsetMax = offsetMax2;
		}

		private unsafe static void SetAlpha(Text text, float alpha)
		{
			//IL_001a: Expected VT, but got Ref
			Color color = text.color;
			object obj = default;
			text.color = (Color)(&obj);
		}

		public DateSkipSidePanel()
		{
			List<KeyValuePair<Text, Func<string>>> list = new List<KeyValuePair<Text, Func<string>>>();
			localized = list;
		}
	}
}
