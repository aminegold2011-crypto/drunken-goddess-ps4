using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace WRMY.Lobby
{
	public class FertilityPage : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CNightCheck_003Ed__50 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public FertilityPage _003C_003E4__this;

			public PlayerData p;

			private bool _003Csuccess_003E5__2;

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
			public _003CNightCheck_003Ed__50(int _003C_003E1__state)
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
				//IL_08f7: Expected Obj, but got I4
				//IL_023e: Expected I4, but got I8
				//IL_000e: Unknown result type (might be due to invalid IL or missing references)
				//IL_0013: Expected Obj, but got Unknown
				//IL_028a: Expected Obj, but got I4
				//IL_0201: Expected I4, but got I8
				//IL_002a: Unknown result type (might be due to invalid IL or missing references)
				//IL_002f: Expected Obj, but got Unknown
				//IL_00a9: Expected I4, but got I8
				//IL_0367: Expected Obj, but got I4
				//IL_006c: Expected I4, but got I8
				//IL_03c7: Expected Obj, but got I4
				//IL_09ed: Expected I, but got Obj
				//IL_09f6: Expected Obj, but got I4
				//IL_04d7: Expected I, but got Obj
				//IL_04e7: Expected Obj, but got I
				//IL_0a38: Expected I4, but got Obj
				//IL_061d: Expected I, but got Obj
				//IL_0a7c: Expected F4, but got I4
				//IL_0a84: Expected I, but got Obj
				//IL_0a8c: Expected Obj, but got I
				//IL_0a55: Expected F4, but got I4
				//IL_06a2: Expected I, but got Obj
				//IL_06b2: Expected Obj, but got I
				//IL_0856: Expected Obj, but got I4
				//IL_074a: Expected F4, but got I4
				//IL_0763: Expected Obj, but got I4
				//IL_0774: Expected Obj, but got I4
				//IL_0785: Expected I, but got Obj
				//IL_070e: Expected Obj, but got I4
				CanvasGroup canvasGroup = (CanvasGroup)_003C_003E1__state;
				FertilityPage fertilityPage = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				float num = default;
				if (!flag)
				{
					object obj = canvasGroup - 1;
					if (!flag)
					{
						canvasGroup = (CanvasGroup)(obj - 1);
						if (!flag)
						{
							if ((nint)canvasGroup != 1)
							{
								goto IL_01e4;
							}
							_003C_003E1__state = -1;
							float deltaTime = Time.deltaTime;
							num = deltaTime + _003Ct_003E5__3;
							_003Ct_003E5__3 = num;
							canvasGroup = null;
						}
						else
						{
							_003C_003E1__state = -1;
							_003Ct_003E5__3 = 0f;
						}
						if ((object)_003C_003E4__this != null)
						{
							canvasGroup = fertilityPage._result;
							if (1.6f > _003Ct_003E5__3)
							{
								bool flag2 = (object)fertilityPage._result == null;
								float num2 = 1.6f;
								if (!flag2)
								{
									float num3 = _003Ct_003E5__3 / 1.6f;
									float alpha = 1f - num3;
									fertilityPage._result.alpha = alpha;
									_003C_003E2__current = null;
									_003C_003E1__state = 3;
									goto IL_0966;
								}
							}
							else
							{
								bool flag3 = (object)fertilityPage._result == null;
								float num2 = 1.6f;
								if (!flag3)
								{
									fertilityPage._result.alpha = 0f;
									if (_003Csuccess_003E5__2)
									{
										_003C_003E4__this.ShowEgg(FertilityCycle.Egg.EggReveal);
									}
									fertilityPage._night = null;
									goto IL_01e4;
								}
							}
						}
						goto IL_08e1;
					}
					_003C_003E1__state = -1;
					float deltaTime2 = Time.deltaTime;
					num = (_003Ct_003E5__3 = deltaTime2 + _003Ct_003E5__3);
					canvasGroup = null;
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_08e1;
					}
					_003C_003E4__this.ShowEgg(FertilityCycle.Egg.Egg3);
					_003Ct_003E5__3 = 0f;
					nint num4 = 3;
					object obj2 = 0;
					canvasGroup = (CanvasGroup)(object)_003C_003E4__this;
				}
				if (3f > _003Ct_003E5__3)
				{
					float num5 = _003Ct_003E5__3 / 3f;
					float num6 = num5 * 9f;
					float num7 = num6 * num5;
					float num8 = _003Ct_003E5__3 * 60f;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
					float num9 = UnityEngine.Random.Range(-0.3f, 0.3f);
					float num10 = num9 * num7;
					float num11 = num8 * num7;
					float num12 = num10 + num11;
					num = UnityEngine.Random.Range(-0.35f, 0.35f);
					float num13 = num * num7;
					bool flag4 = (object)_003C_003E4__this == null;
					object obj2 = 0;
					float num2 = 0.35f;
					if (!flag4)
					{
						Vector2 eggPos = EggPos;
						num = (float)eggPos + num12;
						object obj3 = default;
						num2 = (float)obj3 + num13;
						bool flag5 = (object)fertilityPage._egg == null;
						obj2 = 0;
						canvasGroup = null;
						if (!flag5)
						{
							Vector2 anchoredPosition = default;
							fertilityPage._egg.anchoredPosition = anchoredPosition;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							goto IL_0966;
						}
					}
				}
				else
				{
					bool flag6 = (object)_003C_003E4__this == null;
					float num2 = 3f;
					if (!flag6)
					{
						Vector2 eggPos2 = EggPos;
						bool flag7 = (object)fertilityPage._egg == null;
						num2 = 3f;
						canvasGroup = null;
						if (!flag7)
						{
							fertilityPage._egg.anchoredPosition = eggPos2;
							PlayerData playerData = p;
							_003Csuccess_003E5__2 = false;
							if (p != null)
							{
								playerData.fertilityNightChecked = true;
								Action changed = FertilityCycle.Changed;
								if (FertilityCycle.Changed != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v769.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								}
							}
							bool flag8 = !_003Csuccess_003E5__2;
							bool flag9 = !flag8;
							FertilityCycle.Egg egg = (FertilityCycle.Egg)((flag9 ? 1 : 0) + 4);
							_003C_003E4__this.ShowEgg(egg);
							bool flag10 = !_003Csuccess_003E5__2;
							string text = "fertility.result.fail";
							if (!flag10)
							{
								text = "fertility.result.success";
							}
							Text resultText = fertilityPage._resultText;
							string text2 = UIText.Get(text);
							bool flag11 = (object)fertilityPage._resultText == null;
							nint num4 = unchecked((nint)null);
							object obj2 = 0;
							num2 = 3f;
							canvasGroup = (CanvasGroup)(object)text;
							if (!flag11)
							{
								nint num14 = (nint)resultText;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v823 @ r8_v7 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
								obj2 = 0;
								fertilityPage._resultText.text = text2;
								Text[] array = new Text[1];
								bool flag12 = array == null;
								num4 = 1;
								num2 = 3f;
								canvasGroup = (CanvasGroup)(object)typeof(Text[]);
								if (!flag12)
								{
									if ((object)fertilityPage._resultText != null)
									{
										object obj4 = array;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v837 @ rdx_v24+40]");
										num4 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										object obj5 = default;
										bool flag13 = obj5 == null;
										num2 = 3f;
										canvasGroup = (CanvasGroup)(object)fertilityPage._resultText;
										if (flag13)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											object obj6 = default;
											throw obj6;
										}
									}
									if (array.Length <= 0)
									{
										goto IL_0a2a;
									}
									array[0] = fertilityPage._resultText;
									int num15 = 40;
									CanvasGroup canvasGroup2 = (CanvasGroup)(object)fertilityPage._resultText;
									nint num16 = (nint)typeof(FertilityPage);
									float num18;
									int num19;
									object obj7;
									bool flag16;
									do
									{
										float num17 = 0f;
										num4 = (nint)canvasGroup2;
										canvasGroup = (CanvasGroup)num16;
										while (true)
										{
											bool flag14 = !(num17 < (float)array.Length);
											num18 = 0f;
											num19 = num15;
											obj7 = obj2;
											if (flag14)
											{
												break;
											}
											if (num17 < (float)array.Length)
											{
												Text text3 = array[num17];
												bool flag15 = (object)array[num17] == null;
												num2 = 3f;
												if (!flag15)
												{
													array[num17].fontSize = num15;
													nint num20 = (nint)text3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v956 @ rdx_v22 (Il2CppClass<UnityEngine.UI.Text>)+660]");
													canvasGroup2 = (CanvasGroup)0;
													float preferredHeight = array[num17].preferredHeight;
													if (!(num > 120f))
													{
														num17++;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v956 @ rdx_v22 (Il2CppClass<UnityEngine.UI.Text>)+660]");
														num4 = 0;
														obj2 = 0;
														canvasGroup = (CanvasGroup)(object)array[num17];
														continue;
													}
													goto IL_0724;
												}
												goto IL_08e1;
											}
											goto IL_0a2a;
										}
										break;
										IL_0724:
										num19 = num15 - 1;
										flag16 = num19 > 20;
										num18 = 0f;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v956 @ rdx_v22 (Il2CppClass<UnityEngine.UI.Text>)+660]");
										num4 = 0;
										obj7 = 0;
										num15 = num19;
										obj2 = 0;
										num16 = (nint)array[num17];
									}
									while (flag16);
									while (num18 < (float)array.Length)
									{
										if (num18 < (float)array.Length)
										{
											bool flag17 = (object)array[num18] == null;
											obj2 = obj7;
											num2 = 3f;
											canvasGroup = (CanvasGroup)(object)array[num18];
											if (!flag17)
											{
												array[num18].fontSize = num19;
												num18++;
												num4 = num19;
												obj7 = 0;
												continue;
											}
											goto IL_08e1;
										}
										goto IL_0a2a;
									}
									canvasGroup = fertilityPage._result;
									bool flag18 = (object)fertilityPage._result == null;
									obj2 = obj7;
									num2 = 3f;
									if (!flag18)
									{
										fertilityPage._result.alpha = 1f;
										WaitForSeconds waitForSeconds = new WaitForSeconds(1.8f);
										_003C_003E2__current = waitForSeconds;
										_003C_003E1__state = 2;
										goto IL_0966;
									}
								}
							}
						}
					}
				}
				goto IL_08e1;
				IL_0a2a:
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (byte)(int)ex != 0;
				IL_08e1:
				throw new NullReferenceException();
				IL_01e4:
				return false;
				IL_0966:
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

		public Text urlText;

		public RectTransform contentRoot;

		public const string Url = "arin/fertility";

		private const float W = 1240f;

		private const float H = 980f;

		private const float UterusX = 54f;

		private const float UterusY = 230f;

		private const float UterusW = 440f;

		private const float PsdW = 323f;

		private const float PsdH = 321f;

		private static readonly Rect EggInPsd;

		private const float ListY = 222f;

		private const float ListH = 454f;

		private const float ShakeTime = 3f;

		private const float ShakeMax = 9f;

		private const float ResultHold = 1.8f;

		private const float ResultFade = 1.6f;

		private static readonly Color Ink;

		private static readonly Color Sub;

		private static readonly Color Accent;

		private Font _font;

		private bool _built;

		private Image _belly;

		private Image _semen1;

		private Image _semen2;

		private Image _uterus;

		private readonly Image[] _weeks;

		private RectTransform _egg;

		private Image _eggBg;

		private Image _eggPic;

		private RectTransform _highlight;

		private Text _date;

		private Text _status;

		private Text _tab;

		private readonly Text[] _rows;

		private readonly Text[] _items;

		private CanvasGroup _result;

		private Text _resultText;

		private Coroutine _night;

		private static readonly string[] EnglishMonths;

		private const int EffectMaxSize = 23;

		private const int EffectMinSize = 15;

		private const float EffectH = 78f;

		private static float UterusScale => 1.3622291f;

		private static Vector2 EggPos
		{
			get
			{
				Vector2 result = default;
				return result;
			}
		}

		private void OnEnable()
		{
			if (urlText != null)
			{
				urlText.text = "arin/fertility";
			}
			PlayerData playerData;
			if (!(DataManager.instance != null))
			{
				playerData = null;
			}
			else
			{
				DataManager instance = DataManager.instance;
				playerData = instance.nowPlayer;
			}
			Build();
			Refresh(playerData);
			if (playerData != null && !playerData.fertilityPageSeen)
			{
				playerData.fertilityPageSeen = true;
				Action changed = FertilityCycle.Changed;
				if (FertilityCycle.Changed != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v306.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
			if (playerData != null && playerData._shopState == 2 && playerData.fertilityNightDay == playerData.daysSinceArinArrived && !playerData.fertilityNightChecked)
			{
				_003CNightCheck_003Ed__50 obj = new _003CNightCheck_003Ed__50(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.p = playerData;
				Coroutine night = StartCoroutine(obj);
				_night = night;
			}
		}

		private void OnDisable()
		{
			if (_night != null)
			{
				StopCoroutine(_night);
			}
			_night = null;
			if (_egg != null)
			{
				Vector2 eggPos = EggPos;
				_egg.anchoredPosition = eggPos;
			}
			if (_result != null)
			{
				_result.alpha = 0f;
			}
		}

		private unsafe void Refresh(PlayerData p)
		{
			//IL_0184: Expected Obj, but got I4
			//IL_01c0: Unknown result type (might be due to invalid IL or missing references)
			//IL_01c5: Expected Obj, but got Unknown
			//IL_01d2: Expected I4, but got Obj
			//IL_00c6: Expected Obj, but got I4
			//IL_02ca: Expected Obj, but got I4
			//IL_030d: Expected Obj, but got I4
			//IL_0323: Unknown result type (might be due to invalid IL or missing references)
			//IL_0328: Expected I4, but got Unknown
			//IL_03a5: Expected Obj, but got I4
			//IL_03ad: Unknown result type (might be due to invalid IL or missing references)
			//IL_03b2: Expected Obj, but got Unknown
			//IL_041a: Expected Obj, but got I4
			//IL_0445: Unknown result type (might be due to invalid IL or missing references)
			//IL_044a: Expected Obj, but got Unknown
			//IL_04bd: Expected Obj, but got I4
			//IL_04cf: Unknown result type (might be due to invalid IL or missing references)
			//IL_04d4: Expected Obj, but got Unknown
			//IL_04f9: Unknown result type (might be due to invalid IL or missing references)
			//IL_04fe: Expected Obj, but got Unknown
			//IL_050b: Expected I4, but got Obj
			//IL_0519: Expected Obj, but got I4
			//IL_06c1: Expected Obj, but got I4
			//IL_07ff: Expected Obj, but got I4
			//IL_083e: Expected VT, but got Ref
			if (p == null)
			{
				return;
			}
			Font currentFont = DataManager.instance.GetCurrentFont();
			bool flag = currentFont != null;
			bool flag2 = !flag;
			int num = 0;
			UnityEngine.Object obj = null;
			if (!flag2)
			{
				bool flag3 = currentFont != _font;
				bool flag4 = !flag3;
				num = 0;
				obj = _font;
				if (!flag4)
				{
					_font = currentFont;
					Text[] componentsInChildren = GetComponentsInChildren<Text>(includeInactive: true);
					num = 0;
					obj = (UnityEngine.Object)1;
					FertilityCycle.Egg egg = FertilityCycle.Egg.None;
					int num2 = 0;
					while ((int)egg < componentsInChildren.Length)
					{
						bool flag5 = componentsInChildren[num2] != urlText;
						bool flag6 = !flag5;
						obj = urlText;
						if (!flag6)
						{
							componentsInChildren[num2].font = currentFont;
							obj = currentFont;
						}
						num2 = num + 1;
						num = num2;
						egg = (FertilityCycle.Egg)num2;
					}
				}
			}
			object obj2 = p.currentDay - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
			object obj3 = (object)obj + obj2;
			object obj4 = obj3 >> 2;
			object obj5 = obj4 >> 31;
			object obj6 = obj5 + 1;
			int num3 = (int)(obj6 + obj4);
			if (num3 >= 1)
			{
				if (num3 > 4)
				{
					num3 = 4;
				}
			}
			else
			{
				num3 = 1;
			}
			string text = DateText(p.currentMonth, p.currentDay);
			_date.text = text;
			int num4 = ((p.semenDay == p.daysSinceArinArrived) ? p.semenCount : 0);
			GameObject gameObject = _semen1.gameObject;
			object obj7 = num4 - 1;
			bool active = obj7 == null;
			gameObject.SetActive(active);
			GameObject gameObject2 = _semen2.gameObject;
			object obj8 = num4 - 2;
			int num5 = num4 ^ 2;
			int num6 = num4 ^ obj8;
			int num7 = num5 & num6;
			bool flag7 = num7 < 0;
			bool flag8 = (nint)obj8 < 0;
			bool active2 = flag8 == flag7;
			gameObject2.SetActive(active2);
			FertilityCycle.Egg egg2 = FertilityCycle.Egg.None;
			bool flag9;
			do
			{
				Image[] weeks = _weeks;
				GameObject gameObject3 = weeks[(int)egg2].gameObject;
				object obj9 = num3 - 1;
				object obj10 = egg2 - obj9;
				flag9 = obj10 == null;
				gameObject3.SetActive(flag9);
				egg2++;
			}
			while (egg2 < FertilityCycle.Egg.Egg4Fail);
			object obj11 = p.daysSinceArinArrived - p.fertilityNightDay;
			FertilityCycle.Egg egg3;
			if (p.fertilityNightDay >= 0)
			{
				object obj12 = obj11 - 1;
				if ((nint)obj12 <= 6)
				{
					bool flag10 = !p.fertilityNightChecked;
					egg3 = FertilityCycle.Egg.Egg5;
					if (!flag10)
					{
						egg3 = FertilityCycle.Egg.None;
					}
					goto IL_0c47;
				}
			}
			object obj13 = p.currentDay - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
			object obj14 = flag9 + obj13;
			object obj15 = obj14 >> 2;
			object obj16 = obj15 >> 31;
			object obj17 = obj16 + 1;
			FertilityCycle.Egg egg4 = (FertilityCycle.Egg)(obj17 + obj15);
			object obj18 = egg4 - 1;
			if ((nint)obj18 <= 3 && egg4 == FertilityCycle.Egg.Egg3)
			{
				if (p.fertilityNightDay != p.daysSinceArinArrived || p._shopState != 2)
				{
					egg3 = ((p._shopState < 1 || p.semenDay != p.daysSinceArinArrived || p.semenCount <= 0) ? FertilityCycle.Egg.Egg1 : FertilityCycle.Egg.Egg2);
				}
				else if (!p.fertilityNightChecked)
				{
					egg3 = egg4;
				}
				else
				{
					bool flag11 = !p.fertilityNightSuccess;
					egg3 = FertilityCycle.Egg.Egg4Fail;
					if (!flag11)
					{
						egg3 = FertilityCycle.Egg.EggReveal;
					}
				}
			}
			else
			{
				egg3 = FertilityCycle.Egg.None;
			}
			goto IL_0c47;
			IL_0c47:
			ShowEgg(egg3);
			string format = UIText.Get("fertility.status");
			string[] phases = FertilityCycle.Phases;
			object obj19 = num3 - 1;
			string key = "fertility.phase." + phases[obj19];
			string arg = UIText.Get(key);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6E73]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string key2;
			if (num3 == 3)
			{
				key2 = "fertility.risk.danger";
			}
			else
			{
				bool flag12 = num3 != 2;
				key2 = "fertility.risk.safe";
				if (!flag12)
				{
					key2 = "fertility.risk.low";
				}
			}
			string arg2 = UIText.Get(key2);
			string text2 = string.Format(format, arg, arg2);
			_status.text = text2;
			FertilityCycle.Egg egg5 = FertilityCycle.Egg.None;
			Color color = default;
			bool flag13;
			do
			{
				Text[] rows = _rows;
				int num8 = (int)(egg5 + 1);
				string text3 = num.ToString();
				string key3 = "fertility.week." + text3;
				string text4 = UIText.Get(key3);
				rows[(int)egg5].text = text4;
				Text[] rows2 = _rows;
				object obj20 = num3 - 1;
				if ((nint)egg5 == (nint)obj20)
				{
				}
				rows2[(int)egg5].color = (Color)(&color);
				egg5++;
				flag13 = egg5 < FertilityCycle.Egg.Egg4Fail;
				num = num8;
			}
			while (flag13);
			Vector2 anchoredPosition = _highlight.anchoredPosition;
			Vector2 anchoredPosition2 = default;
			_highlight.anchoredPosition = anchoredPosition2;
			string text5 = UIText.Get("fertility.effects");
			_tab.text = text5;
			Text[] items = _items;
			int num9 = default;
			string text6 = num9.ToString();
			string key4 = "fertility.mood." + text6;
			string text7 = UIText.Get(key4);
			string text8 = Item("fertility.label.mood", text7);
			items[0].text = text8;
			Text[] items2 = _items;
			string text9 = num9.ToString();
			string key5 = "fertility.bust." + text9;
			string format2 = UIText.Get(key5);
			string key6 = FertilityCycle.CupKey(p);
			string arg3 = UIText.Get(key6);
			string text10 = string.Format(format2, arg3);
			string text11 = Item("fertility.label.bust", text10);
			items2[1].text = text11;
			Text[] items3 = _items;
			string text12 = num9.ToString();
			string key7 = "fertility.weight." + text12;
			string format3 = UIText.Get(key7);
			float num10 = FertilityCycle.Weight(p);
			CultureInfo invariantCulture = CultureInfo.InvariantCulture;
			float num11 = default;
			string arg4 = num11.ToString("0.0", invariantCulture);
			string text13 = string.Format(format3, arg4);
			string text14 = Item("fertility.label.weight", text13);
			items3[2].text = text14;
			Text[] items4 = _items;
			int num12 = FertilityCycle.Pheromone(p);
			string text15 = num.ToString();
			string text16 = Item("fertility.label.pheromone", text15);
			items4[3].text = text16;
			Text[] items5 = _items;
			int num13 = 23;
			while (true)
			{
				FertilityCycle.Egg egg6 = FertilityCycle.Egg.None;
				while (true)
				{
					bool flag14 = (int)egg6 >= items5.Length;
					FertilityCycle.Egg egg7 = FertilityCycle.Egg.None;
					int num14 = num13;
					if (!flag14)
					{
						items5[(int)egg6].fontSize = num13;
						float preferredHeight = items5[(int)egg6].preferredHeight;
						if (!(num10 > 78f))
						{
							egg6++;
							continue;
						}
						num14 = num13 - 1;
						bool flag15 = num14 > 15;
						egg7 = FertilityCycle.Egg.None;
						num13 = num14;
						if (flag15)
						{
							break;
						}
					}
					for (; (int)egg7 < items5.Length; egg7++)
					{
						items5[(int)egg7].fontSize = num14;
					}
					return;
				}
			}
		}

		private static void FitSameSize(Text[] texts, int max, int min, float room)
		{
			//IL_00e2: Expected Obj, but got I4
			//IL_00f3: Expected Obj, but got I4
			//IL_0030: Expected Obj, but got I4
			//IL_0117: Unknown result type (might be due to invalid IL or missing references)
			//IL_011c: Expected Obj, but got Unknown
			//IL_00cb: Expected Obj, but got I4
			//IL_00d4: Expected Obj, but got I4
			//IL_0069: Invalid comparison between Obj and F4
			//IL_0086: Unknown result type (might be due to invalid IL or missing references)
			//IL_008b: Expected Obj, but got Unknown
			bool flag = max <= min;
			int num = max;
			int fontSize;
			object obj3;
			object obj4;
			if (!flag)
			{
				object obj2 = default;
				bool flag3;
				do
				{
					object obj = 0;
					while (true)
					{
						bool flag2 = (nint)obj >= texts.Length;
						fontSize = num;
						if (flag2)
						{
							break;
						}
						texts[obj].fontSize = num;
						float preferredHeight = texts[obj].preferredHeight;
						if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)room))
						{
							obj++;
							continue;
						}
						goto IL_0090;
					}
					break;
					IL_0090:
					num--;
					flag3 = num > min;
					fontSize = num;
				}
				while (flag3);
				obj3 = 0;
				obj4 = 0;
			}
			else
			{
				obj3 = 0;
				fontSize = max;
				obj4 = 0;
			}
			while ((nint)obj4 < texts.Length)
			{
				texts[obj3].fontSize = fontSize;
				obj3++;
				obj4 = obj3;
			}
		}

		private static string DateText(int month, int day)
		{
			//IL_0013: Expected Obj, but got I4
			//IL_0063: Expected Obj, but got I4
			//IL_006c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0071: Expected Obj, but got Unknown
			//IL_0079: Unknown result type (might be due to invalid IL or missing references)
			//IL_007e: Expected Obj, but got Unknown
			//IL_0087: Unknown result type (might be due to invalid IL or missing references)
			//IL_008c: Expected Obj, but got Unknown
			//IL_018a: Unknown result type (might be due to invalid IL or missing references)
			//IL_018f: Expected Obj, but got Unknown
			//IL_01b1: Unknown result type (might be due to invalid IL or missing references)
			//IL_01b6: Expected Obj, but got Unknown
			//IL_01bf: Unknown result type (might be due to invalid IL or missing references)
			//IL_01c4: Expected Obj, but got Unknown
			//IL_00f4: Unknown result type (might be due to invalid IL or missing references)
			//IL_00f9: Expected Obj, but got Unknown
			//IL_0101: Unknown result type (might be due to invalid IL or missing references)
			//IL_0106: Expected Obj, but got Unknown
			//IL_010f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0114: Expected Obj, but got Unknown
			//IL_01db: Unknown result type (might be due to invalid IL or missing references)
			//IL_01e0: Expected Obj, but got Unknown
			//IL_0251: Expected Obj, but got I4
			int language = UIText.Language;
			string text;
			if (language == 1)
			{
				object obj = month - 1;
				if ((nint)obj <= 11)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
					int num = day >> 5;
					int num2 = num >> 31;
					object obj2 = num + num2;
					object obj3 = obj2 * 100;
					object obj4 = day - obj3;
					object obj5 = obj4 - 11;
					bool flag = obj5 == null;
					if ((nint)obj4 >= 11)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
						object obj6 = obj4 >> 5;
						object obj7 = obj6 >> 31;
						obj4 = obj6 + obj7;
						object obj8 = obj4 * 100;
						object obj9 = day - obj8;
						object obj10 = obj9 - 13;
						flag = obj10 == null;
						if ((nint)obj9 <= 13)
						{
							text = "th";
							goto IL_0339;
						}
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
					object obj11 = obj4 >> 2;
					object obj12 = obj11 >> 31;
					object obj13 = obj11 + obj12;
					object obj14 = obj13 * 4;
					object obj15 = obj13 + obj14;
					object obj16 = obj15 + obj15;
					object obj17 = day - obj16;
					object obj18 = obj17 - 1;
					if (!flag)
					{
						object obj19 = obj18 - 1;
						if (flag)
						{
							text = "nd";
						}
						else
						{
							text = (((nint)obj19 == 1) ? "rd" : "th");
						}
					}
					else
					{
						text = "st";
					}
					goto IL_0339;
				}
			}
			string format = UIText.Get("ui.date.month_day");
			int num3 = default;
			string text2 = num3.ToString();
			string key = "ui.month." + text2;
			string arg = UIText.Get(key);
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			return string.Format(format, arg, arg2);
			IL_0339:
			string[] englishMonths = EnglishMonths;
			if (EnglishMonths != null)
			{
				object obj20 = month - 1;
				int num4 = default;
				string text3 = num4.ToString();
				return englishMonths[obj20] + " " + text3 + text;
			}
			return (string)(object)new NullReferenceException();
		}

		private unsafe static string Item(string labelKey, string text)
		{
			//IL_0176: Expected VT, but got Ref
			string[] array = new string[6];
			if (array.Length > 0)
			{
				array[0] = "· <color=#";
				object obj = default;
				string text2 = ColorUtility.ToHtmlStringRGB((Color)(&obj));
				if (array.Length > 1)
				{
					array[1] = text2;
					if (array.Length > 2)
					{
						array[2] = "><b>";
						string text3 = UIText.Get(labelKey);
						if (array.Length > 3)
						{
							array[3] = text3;
							if (array.Length > 4)
							{
								array[4] = "</b></color> - ";
								if (array.Length > 5)
								{
									array[5] = text;
									return string.Concat(array);
								}
							}
						}
					}
				}
			}
			return (string)(object)new IndexOutOfRangeException();
		}

		private unsafe void ShowEgg(FertilityCycle.Egg egg)
		{
			//IL_0066: Expected Obj, but got Ref
			GameObject gameObject = _egg.gameObject;
			bool flag = egg == FertilityCycle.Egg.None;
			bool active = !flag;
			gameObject.SetActive(active);
			if (egg != FertilityCycle.Egg.None)
			{
				object obj = default;
				string text = ((Enum)(&obj)).ToString();
				string text2 = "Uterus_" + text;
				string path = "Fertility/" + text2;
				Sprite sprite = Resources.Load<Sprite>(path);
				_eggPic.sprite = sprite;
			}
		}

		[IteratorStateMachine(typeof(_003CNightCheck_003Ed__50))]
		private IEnumerator NightCheck(PlayerData p)
		{
			_003CNightCheck_003Ed__50 obj = new _003CNightCheck_003Ed__50(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.p = p;
			return obj;
		}

		private unsafe void Build()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0b11: Expected I4, but got F4
			//IL_0b11: Expected I4, but got F4
			//IL_0b11: Expected VT, but got F4
			//IL_0a73: Expected I, but got Obj
			//IL_0b94: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b99: Expected Obj, but got Unknown
			//IL_0281: Unknown result type (might be due to invalid IL or missing references)
			//IL_0286: Expected Obj, but got Unknown
			//IL_01ff: Expected I, but got Obj
			//IL_020f: Expected Obj, but got I
			//IL_03b8: Expected Obj, but got I
			//IL_045d: Expected Obj, but got I
			//IL_0518: Expected Obj, but got I
			//IL_0582: Expected Obj, but got I
			//IL_065e: Expected I4, but got F4
			//IL_065e: Expected I4, but got F4
			//IL_065e: Expected VT, but got F4
			//IL_0d63: Unknown result type (might be due to invalid IL or missing references)
			//IL_0d68: Expected Obj, but got Unknown
			//IL_0cca: Expected F4, but got VT
			//IL_0d21: Expected I4, but got F4
			//IL_0d21: Expected I4, but got F4
			//IL_0d21: Expected VT, but got F4
			//IL_0783: Unknown result type (might be due to invalid IL or missing references)
			//IL_0788: Expected Obj, but got Unknown
			//IL_0710: Expected I, but got Obj
			//IL_0720: Expected Obj, but got I
			//IL_0dd8: Expected I4, but got F4
			//IL_0dd8: Expected I4, but got F4
			//IL_0dd8: Expected VT, but got F4
			//IL_07e2: Expected Obj, but got I4
			//IL_0e71: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e76: Expected Obj, but got Unknown
			//IL_0e02: Expected F4, but got VT
			//IL_0e4a: Expected I4, but got F4
			//IL_0e4a: Expected I4, but got F4
			//IL_0e4a: Expected VT, but got F4
			//IL_0824: Expected I, but got Obj
			//IL_0834: Expected Obj, but got I
			//IL_08a5: Unknown result type (might be due to invalid IL or missing references)
			//IL_08aa: Expected Obj, but got Unknown
			//IL_0927: Expected VT, but got Ref
			//IL_09e2: Expected I4, but got F4
			//IL_09e2: Expected I4, but got F4
			//IL_09e2: Expected VT, but got I4
			//IL_0a2e: Expected VT, but got Ref
			object obj2 = default;
			object obj = (object)(&obj2);
			if (_built)
			{
				return;
			}
			_built = true;
			Font font = ((!(DataManager.instance != null)) ? null : DataManager.instance.GetCurrentFont());
			_font = font;
			if (_font == null)
			{
				Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
				_font = builtinResource;
			}
			Transform transform;
			if (contentRoot != null)
			{
				transform = contentRoot;
			}
			else
			{
				Transform transform2 = base.transform;
				bool flag = (object)transform2 == null;
				transform = null;
				if (!flag)
				{
					bool flag2 = (object)transform2.GetType() != typeof(RectTransform);
					transform = null;
					if (!flag2)
					{
						transform = transform2;
					}
					if ((object)transform == null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						nint num = (nint)typeof(RectTransform);
						Transform transform3 = null;
						Transform transform4 = transform2;
						goto IL_0bd0;
					}
				}
			}
			_ = Ink;
			float num2 = default;
			float num3 = default;
			float h = default;
			int size = default;
			Text date = NewText("Date", transform, 50f, num2, num3, h, size, (Color)124f, (TextAnchor)590, (FontStyle)76);
			_date = date;
			RectTransform parent = Box("Uterus", transform, 54f, 230f, num2, num3);
			Image belly = Layer(parent, "Uterus_Belly");
			_belly = belly;
			Image semen = Layer(parent, "Uterus_Semen1");
			_semen1 = semen;
			Image semen2 = Layer(parent, "Uterus_Semen2");
			_semen2 = semen2;
			Font font2 = null;
			object obj5 = default;
			Image image3 = default;
			do
			{
				Image[] weeks = _weeks;
				object obj3 = font2 + 1;
				int num4 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 103));
				string text = ((int*)num4)->ToString();
				string sprite = "Uterus_Week" + text;
				Image image = Layer(parent, sprite);
				if ((object)image != null)
				{
					nint num5 = (nint)weeks;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1378 @ rdx_v112 (Il2CppClass<UnityEngine.UI.Image[]>)+40]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag3 = obj5 == null;
					float num6 = 54f;
					float num7 = 230f;
					float num8 = 440f;
					float num9 = 437.27554f;
					Transform transform3 = null;
					Image image2 = image;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						throw image3;
					}
				}
				weeks[(object)font2] = image;
				font2 = (Font)(font2 + 1);
			}
			while ((nint)font2 < 4);
			Image uterus = Layer(parent, "Uterus_Uterus");
			_uterus = uterus;
			Image[] array = new Image[3];
			if ((object)_semen1 != null)
			{
				object obj6 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1666 @ rdx_v110+40]");
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj7 = default;
				bool flag4 = obj7 == null;
				float num6 = 54f;
				float num7 = 230f;
				float num8 = 440f;
				float num9 = 437.27554f;
				Transform transform3 = null;
				Transform transform4 = (Transform)(object)_semen1;
				if (flag4)
				{
					goto IL_0bd0;
				}
			}
			array[0] = _semen1;
			if ((object)_semen2 != null)
			{
				object obj8 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1691 @ rdx_v108+40]");
				object obj9 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj10 = default;
				bool flag5 = obj10 == null;
				float num6 = 54f;
				float num7 = 230f;
				float num8 = 440f;
				float num9 = 437.27554f;
				Transform transform3 = null;
				Image semen3 = _semen2;
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Image image4 = default;
					throw image4;
				}
			}
			array[1] = _semen2;
			if ((object)_uterus != null)
			{
				object obj11 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1717 @ rdx_v106+40]");
				object obj12 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj13 = default;
				bool flag6 = obj13 == null;
				float num6 = 54f;
				float num7 = 230f;
				float num8 = 440f;
				float num9 = 437.27554f;
				Transform transform3 = null;
				Image uterus2 = _uterus;
				if (flag6)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text text2 = default;
					throw text2;
				}
			}
			array[2] = _uterus;
			Font font3 = null;
			Font font4 = null;
			while ((nint)font4 < array.Length)
			{
				GameObject gameObject = array[(object)font3].gameObject;
				FertilityPulse fertilityPulse = gameObject.AddComponent<FertilityPulse>();
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+67]");
				font3 = (Font)((nint)0 + (nint)1);
				font4 = font3;
			}
			Image[] weeks2 = _weeks;
			_ = 0;
			Font font5 = null;
			Font font6 = null;
			while ((nint)font6 < weeks2.Length)
			{
				GameObject gameObject2 = weeks2[(object)font5].gameObject;
				FertilityPulse fertilityPulse2 = gameObject2.AddComponent<FertilityPulse>();
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+67]");
				font5 = (Font)((nint)0 + (nint)1);
				font6 = font5;
			}
			RectTransform egg = Box("Egg", transform, 0f, 0f, num2, num3);
			_egg = egg;
			Vector2 vector = default;
			_egg.anchoredPosition = vector;
			Image eggBg = Layer(_egg, "Uterus_EggBG");
			_eggBg = eggBg;
			Image eggPic = Layer(_egg, "Uterus_Egg1");
			_eggPic = eggPic;
			RectTransform rt = Box("Frame", transform, 46f, 222f, num2, num3);
			Pic(rt, "FertilityFrame");
			_ = Ink;
			Text status = NewText("Status", transform, 50f, num2, num3, h, size, (Color)686f, (TextAnchor)448, (FontStyle)44);
			_status = status;
			FitOneLine fitOneLine = FitOneLine.Add(_status, 16);
			RectTransform highlight = Box("Highlight", transform, 580f, 0f, num2, num3);
			_highlight = highlight;
			_highlight.pivot = vector;
			Pic(_highlight, "FertilityRowHighlight");
			Font font7 = null;
			object obj16 = default;
			Text text7 = default;
			do
			{
				Text[] rows = _rows;
				object obj14 = font7 + 1;
				int num10 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 103));
				string text3 = ((int*)num10)->ToString();
				string text4 = "Week" + text3;
				float num9 = (float)Sub;
				float num11 = (float)font7 * 113.5f;
				_ = Sub;
				float num8 = num11 + 222f;
				Text text5 = NewText(text4, transform, 640f, num2, num3, h, size, (Color)num8, (TextAnchor)540, (FontStyle)113);
				if ((object)text5 != null)
				{
					nint num12 = (nint)rows;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2006 @ rdx_v100 (Il2CppClass<UnityEngine.UI.Text[]>)+40]");
					object obj15 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag7 = obj16 == null;
					float num6 = 580f;
					float num7 = 640f;
					Transform transform3 = transform;
					Text text6 = text5;
					if (flag7)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						throw text7;
					}
				}
				rows[(object)font7] = text5;
				font7 = (Font)(font7 + 1);
			}
			while ((nint)font7 < 4);
			_ = Ink;
			Text tab = NewText("EffectsTab", transform, 46f, num2, num3, h, size, (Color)740f, (TextAnchor)254, (FontStyle)56);
			_tab = tab;
			float[] array2 = new float[4] { 50f, 640f, 50f, 640f };
			float[] array3 = new float[4] { 800f, 800f, 882f, 882f };
			object obj17 = 0;
			object obj20 = default;
			while (true)
			{
				object obj18 = obj17 + 1;
				int num13 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 103));
				string text8 = ((int*)num13)->ToString();
				string text9 = "Effect" + text8;
				float num9 = (float)Ink;
				_ = Ink;
				Text text10 = NewText(text9, transform, array2[obj17], num2, num3, h, size, (Color)array3[obj17], (TextAnchor)550, (FontStyle)78);
				text10.supportRichText = true;
				text10.lineSpacing = 1.05f;
				Text[] items = _items;
				nint num14 = (nint)items;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2128 @ rdx_v82 (Il2CppClass<UnityEngine.UI.Text[]>)+40]");
				object obj19 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				bool flag8 = obj20 == null;
				float num6 = 580f;
				float num7 = array2[obj17];
				float num8 = 1.05f;
				Transform transform3 = null;
				Text text11 = text10;
				if (flag8)
				{
					break;
				}
				items[obj17] = text10;
				obj17++;
				if ((nint)obj17 >= 4)
				{
					RectTransform rectTransform = Box("Result", transform, 16f, 380f, num2, num3);
					GameObject gameObject3 = rectTransform.gameObject;
					Image image5 = gameObject3.AddComponent<Image>();
					Color color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45690]");
					_ = 0;
					image5.color = color;
					image5.raycastTarget = false;
					GameObject gameObject4 = rectTransform.gameObject;
					CanvasGroup result = gameObject4.AddComponent<CanvasGroup>();
					_result = result;
					_result.alpha = 0f;
					_result.blocksRaycasts = false;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
					_ = 0;
					Text resultText = NewText("Text", rectTransform, 20f, num2, num3, h, size, (Color)0, (TextAnchor)1168, (FontStyle)120);
					_resultText = resultText;
					GameObject gameObject5 = _resultText.gameObject;
					Outline outline = gameObject5.AddComponent<Outline>();
					Color effectColor = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F456A0]");
					_ = 0;
					outline.effectColor = effectColor;
					outline.effectDistance = vector;
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
			object obj21 = default;
			throw obj21;
			IL_0bd0:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
			Image image6 = default;
			throw image6;
		}

		private static Sprite Load(string name)
		{
			string path = "Fertility/" + name;
			return Resources.Load<Sprite>(path);
		}

		private static RectTransform Box(string name, Transform parent, float x, float y, float w, float h)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00ab: Expected Obj, but got I
			//IL_00b3: Expected VT, but got Obj
			//IL_012c: Expected Obj, but got I4
			//IL_013c: Expected VT, but got Obj
			//IL_0177: Expected Obj, but got I4
			//IL_018d: Expected VT, but got Obj
			//IL_02a6: Expected Obj, but got I4
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				bool flag2 = (object)typeFromHandle == null;
				string text2 = null;
				if (!flag2)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					goto IL_02ca;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				Type[] array2 = array;
				object obj3 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					array2 = array;
					obj3 = 0;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						bool flag6 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag6)
						{
							transform2 = transform;
						}
						bool flag7 = (object)transform2 == null;
						array2 = array;
						obj3 = 0;
						text2 = (string)(object)typeof(RectTransform);
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						if (!flag7)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).sizeDelta = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							return (RectTransform)transform2;
						}
						goto IL_02ca;
					}
				}
			}
			throw new NullReferenceException();
			IL_02ca:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			RectTransform result = default;
			return result;
		}

		private static Image Layer(RectTransform parent, string sprite)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_006d: Expected I, but got Obj
			//IL_007d: Expected Obj, but got I
			//IL_009e: Expected VT, but got Obj
			//IL_00ef: Expected VT, but got Obj
			//IL_011d: Expected I, but got Obj
			//IL_012d: Expected Obj, but got I
			//IL_01be: Expected I, but got Obj
			//IL_01c7: Expected Obj, but got I4
			//IL_01d7: Expected VT, but got Obj
			//IL_0209: Expected I, but got Obj
			//IL_0212: Expected Obj, but got I4
			//IL_0228: Expected VT, but got Obj
			//IL_039a: Expected I, but got Obj
			//IL_03a3: Expected Obj, but got I4
			//IL_03b1: Expected I, but got Obj
			//IL_03f1: Expected I, but got Obj
			//IL_0460: Expected I, but got Obj
			//IL_0469: Expected Obj, but got I4
			//IL_046f: Expected Obj, but got I
			//IL_0477: Expected VT, but got Obj
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (flag)
			{
				goto IL_030e;
			}
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v180 @ rdx_v36 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v389 @ rdx_v34 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					Type type2 = typeFromHandle2;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj4 = default;
						throw obj4;
					}
				}
				if (array.Length > 1)
				{
					array[1] = typeFromHandle2;
					GameObject gameObject = new GameObject(sprite, array);
					bool flag4 = (object)gameObject == null;
					nint num3 = (nint)array;
					object obj5 = 0;
					text = sprite;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						num3 = (nint)array;
						obj5 = 0;
						text = (string)(object)typeof(RectTransform);
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							bool flag6 = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag6)
							{
								transform2 = transform;
							}
							bool flag7 = (object)transform2 == null;
							num3 = (nint)array;
							obj5 = 0;
							nint num4 = (nint)typeof(RectTransform);
							if (flag7)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								goto IL_0353;
							}
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).anchorMax = vector;
							nint num5 = (nint)typeof(Vector2);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v555 @ rax_v33 (Il2CppClass<UnityEngine.Vector2>)+B8]");
							nint num6 = 0;
							((RectTransform)transform2).offsetMax = vector;
							((RectTransform)transform2).offsetMin = vector;
							Image component = gameObject.GetComponent<Image>();
							string text2 = "Fertility/" + sprite;
							Sprite sprite2 = Resources.Load<Sprite>(text2);
							bool flag8 = (object)component == null;
							num3 = unchecked((nint)null);
							obj5 = 0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)text2;
							if (!flag8)
							{
								component.sprite = sprite2;
								component.raycastTarget = false;
								if (component.sprite == null)
								{
									string message = "[Fertility] Missing Resources/Fertility/" + sprite + ".png";
									Debug.LogWarning(message);
								}
								return component;
							}
						}
					}
					goto IL_030e;
				}
			}
			goto IL_0353;
			IL_030e:
			throw new NullReferenceException();
			IL_0353:
			return (Image)(object)new IndexOutOfRangeException();
		}

		private static void Pic(RectTransform rt, string sprite)
		{
			//IL_0043: Expected I, but got Obj
			//IL_0053: Expected Obj, but got I
			//IL_0063: Expected Obj, but got I
			GameObject gameObject = rt.gameObject;
			Image image = gameObject.AddComponent<Image>();
			while (true)
			{
				string path = "Fertility/" + sprite;
				Sprite sprite2 = Resources.Load<Sprite>(path);
				image.sprite = sprite2;
				nint num = (nint)image;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v150 @ r8_v4 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
				object obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v150 @ r8_v4 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v96 @ rax_v11 (should have been resolved before IL gen)");
			}
		}

		private unsafe Text NewText(string name, Transform parent, float x, float y, float w, float h, int size, Color color, TextAnchor align, FontStyle style)
		{
			//IL_00a1: Expected F4, but got I4
			//IL_0076: Expected F4, but got I4
			//IL_0156: Expected VT, but got Ref
			RectTransform rectTransform;
			float w2 = default;
			float h2 = default;
			if (parent != contentRoot)
			{
				Transform transform = base.transform;
				if (parent != transform)
				{
					rectTransform = Child(name, parent, x, (float)align, w2, h2);
					goto IL_00aa;
				}
			}
			rectTransform = Box(name, parent, x, (float)align, w2, h2);
			goto IL_00aa;
			IL_00aa:
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Text text = gameObject.AddComponent<Text>();
					if ((object)text != null)
					{
						text.font = _font;
						int fontSize = default;
						text.fontSize = fontSize;
						FontStyle fontStyle = default;
						text.fontStyle = fontStyle;
						object obj = default;
						text.color = (Color)(&obj);
						TextAnchor alignment = default;
						text.alignment = alignment;
						text.horizontalOverflow = HorizontalWrapMode.Wrap;
						text.verticalOverflow = VerticalWrapMode.Truncate;
						text.supportRichText = false;
						text.raycastTarget = false;
						return text;
					}
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		private static RectTransform Child(string name, Transform parent, float x, float y, float w, float h)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00ab: Expected Obj, but got I
			//IL_00b3: Expected VT, but got Obj
			//IL_012c: Expected Obj, but got I4
			//IL_013c: Expected VT, but got Obj
			//IL_0177: Expected Obj, but got I4
			//IL_018d: Expected VT, but got Obj
			//IL_02a6: Expected Obj, but got I4
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				bool flag2 = (object)typeFromHandle == null;
				string text2 = null;
				if (!flag2)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					goto IL_02ca;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				Type[] array2 = array;
				object obj3 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					array2 = array;
					obj3 = 0;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						bool flag6 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag6)
						{
							transform2 = transform;
						}
						bool flag7 = (object)transform2 == null;
						array2 = array;
						obj3 = 0;
						text2 = (string)(object)typeof(RectTransform);
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						if (!flag7)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).sizeDelta = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							return (RectTransform)transform2;
						}
						goto IL_02ca;
					}
				}
			}
			throw new NullReferenceException();
			IL_02ca:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			RectTransform result = default;
			return result;
		}

		public FertilityPage()
		{
			Image[] weeks = new Image[4];
			_weeks = weeks;
			Text[] rows = new Text[4];
			_rows = rows;
			_items = new Text[4];
		}

		static FertilityPage()
		{
			//IL_0117: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F456D0]");
			EggInPsd = (Rect)0;
			Color color = default;
			Ink = color;
			Sub = color;
			Accent = color;
			EnglishMonths = new string[12]
			{
				"January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
				"November", "December"
			};
		}
	}
}
