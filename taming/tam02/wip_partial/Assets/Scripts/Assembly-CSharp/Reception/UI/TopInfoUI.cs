using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Controllers;
using Reception.Data;
using Reception.Utils;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class TopInfoUI : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CSubscribeNextFrame_003Ed__18 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public TopInfoUI _003C_003E4__this;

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
			public _003CSubscribeNextFrame_003Ed__18(int _003C_003E1__state)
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
				//IL_005d: Expected I4, but got I8
				//IL_00c9: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if (TurnManager.Instance != null)
					{
						Action<float> value = _003C_003E4__this.OnTurnEndedHandler;
						if ((object)TurnManager.Instance != null)
						{
							TurnManager.Instance.OnTurnEnded -= value;
							Action<float> value2 = _003C_003E4__this.OnTurnEndedHandler;
							if ((object)TurnManager.Instance != null)
							{
								TurnManager.Instance.OnTurnEnded += value2;
								goto IL_00b5;
							}
						}
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
				}
				goto IL_00b5;
				IL_00b5:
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

		[Header("Time Left")]
		public Text timeText;

		public Text refusalStackText;

		[Header("Work Progress")]
		public Text workPercentText;

		[Tooltip("Progression Bar (Image, Type=Filled, Fill Method=Horizontal)")]
		public Image workFillImage;

		private static readonly Color WorkFocusBarColor;

		private static readonly Color WorkFocusTextColor;

		private Color workBarOrigColor;

		private Color workTextOrigColor;

		private bool workColorsCached;

		private const float BurstRollDuration = 1f;

		private const float SteadyGameSecPerRealSec = 2f;

		private float shownTime = -1f;

		private bool wasRolling;

		private float steadyDebt;

		private float burstRemaining;

		private float burstSpeed;

		private void OnEnable()
		{
			_003CSubscribeNextFrame_003Ed__18 obj = new _003CSubscribeNextFrame_003Ed__18(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		private void OnDisable()
		{
			if (TurnManager.Instance != null)
			{
				Action<float> value = OnTurnEndedHandler;
				TurnManager.Instance.OnTurnEnded -= value;
			}
			wasRolling = false;
			if ((object)ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.SetTimeRollActive(active: false);
			}
		}

		[IteratorStateMachine(typeof(_003CSubscribeNextFrame_003Ed__18))]
		private IEnumerator SubscribeNextFrame()
		{
			_003CSubscribeNextFrame_003Ed__18 obj = new _003CSubscribeNextFrame_003Ed__18(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private void OnTurnEndedHandler(float secondsConsumed)
		{
			if (0f > shownTime)
			{
				return;
			}
			if (OngoingCommandRunner.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
				object obj = default;
				if (obj != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433350");
					object obj2 = default;
					if (obj2 != null)
					{
						float num = secondsConsumed + steadyDebt;
						steadyDebt = num;
						return;
					}
				}
			}
			burstSpeed = (burstRemaining = secondsConsumed + burstRemaining);
		}

		private unsafe void Update()
		{
			//IL_0239: Expected I, but got Obj
			//IL_0249: Expected Obj, but got I
			//IL_03be: Expected Obj, but got I4
			//IL_06a7: Expected Obj, but got I4
			//IL_03b0: Expected Obj, but got I4
			//IL_05fa: Expected VT, but got F4
			//IL_049d: Expected F4, but got I4
			//IL_03a2: Expected Obj, but got I4
			//IL_081c: Expected VT, but got Ref
			//IL_0653: Expected VT, but got F4
			//IL_078c: Expected VT, but got Ref
			//IL_0794: Expected F4, but got VT
			//IL_0a4b: Expected Obj, but got I4
			//IL_04c0: Expected I, but got Obj
			//IL_04d0: Expected Obj, but got I
			//IL_0394: Expected Obj, but got I4
			//IL_0504: Expected F4, but got I4
			//IL_0386: Expected Obj, but got I4
			//IL_0584: Expected VT, but got Ref
			//IL_035d: Expected Obj, but got I4
			//IL_0378: Expected Obj, but got I8
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			if (0f > shownTime)
			{
				shownTime = gameState.timeLeftSeconds;
			}
			float num;
			if (!(burstRemaining > 0f))
			{
				if (!(steadyDebt > 0f))
				{
					goto IL_0847;
				}
				float deltaTime = Time.deltaTime;
				num = deltaTime + deltaTime;
				if (!(steadyDebt > num))
				{
					num = steadyDebt;
				}
				float num2 = steadyDebt - num;
				steadyDebt = num2;
			}
			else
			{
				float deltaTime2 = Time.deltaTime;
				num = deltaTime2 * burstSpeed;
				if (!(burstRemaining > num))
				{
					num = burstRemaining;
				}
				float num3 = burstRemaining - num;
				burstRemaining = num3;
			}
			float num4 = shownTime - num;
			shownTime = num4;
			goto IL_0847;
			IL_0847:
			float num5 = burstRemaining + steadyDebt;
			float num6 = shownTime - gameState.timeLeftSeconds;
			float num7 = num5 + 0.01f;
			if (!(num6 > num7))
			{
				if (0f > num6)
				{
					shownTime = gameState.timeLeftSeconds;
					steadyDebt = 0f;
				}
			}
			else
			{
				float num8 = burstSpeed;
				float num9 = num6 - num5;
				num6 = (burstRemaining = num9 + burstRemaining);
				if (!(burstSpeed > num6))
				{
					num8 = num6;
				}
				burstSpeed = num8;
			}
			float num10 = burstRemaining;
			bool flag = burstRemaining < 0f;
			bool flag2 = burstRemaining == 0f;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			bool flag5 = flag4 & flag3;
			if (flag5 != wasRolling)
			{
				wasRolling = flag5;
				if ((object)ReceptionSfxManager.Instance != null)
				{
					ReceptionSfxManager.Instance.SetTimeRollActive(flag5);
				}
			}
			if (timeText != null)
			{
				num10 = shownTime;
				Text text = timeText;
				string text2 = TurnManager.FormatTime(shownTime);
				nint num11 = (nint)text;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v590 @ r8_v39 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
				object obj = 0;
				text.text = text2;
			}
			float num15 = default;
			if (refusalStackText != null)
			{
				object obj2;
				if (gameState.obedienceLevel > 5)
				{
					if (gameState.obedienceLevel > 7)
					{
						if (gameState.obedienceLevel > 10)
						{
							if (gameState.obedienceLevel > 14)
							{
								if (gameState.obedienceLevel > 18)
								{
									bool flag6 = gameState.obedienceLevel <= 23;
									obj2 = 7;
									if (!flag6)
									{
										obj2 = 4294967295L;
									}
								}
								else
								{
									obj2 = 6;
								}
							}
							else
							{
								obj2 = 5;
							}
						}
						else
						{
							obj2 = 4;
						}
					}
					else
					{
						obj2 = 3;
					}
				}
				else
				{
					obj2 = 2;
				}
				GameObject gameObject = refusalStackText.gameObject;
				object obj3 = obj2 ^ obj2;
				object obj4 = obj2 & obj3;
				bool flag7 = (nint)obj4 < 0;
				bool flag8 = (nint)obj2 < 0;
				bool flag9 = obj2 == null;
				bool flag10 = flag8 == flag7;
				bool flag11 = !flag9;
				bool active = flag11 & flag10;
				gameObject.SetActive(active);
				bool flag12 = (nint)obj2 < 0;
				if ((nint)obj2 > 0)
				{
					float num12 = (float)obj2 - (float)gameState.refusalStack;
					float num13 = 0f;
					if (!flag12)
					{
						num13 = num12;
					}
					Text text3 = refusalStackText;
					string format = LangManager.T("ui.refusal_left");
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					string text4 = string.Format(format, arg);
					nint num14 = (nint)text3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1380 @ r8_v34 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
					object obj = 0;
					text3.text = text4;
					if (!(num13 > 1f))
					{
						num6 = 0f;
					}
					else if (num13 == 2f)
					{
						num6 = 0.55f;
					}
					else if (num13 == 3f)
					{
						num6 = 235f / 255f;
					}
					else
					{
						num6 = 1f;
					}
					refusalStackText.color = (Color)(&num15);
					float num16 = default;
					num15 = num16;
					float num17 = num13;
					num10 = num16;
				}
			}
			if (!workColorsCached)
			{
				if (workFillImage != null)
				{
					Color color = workFillImage.color;
					num10 = color.r;
					workBarOrigColor = (Color)color.r;
				}
				if (workPercentText != null)
				{
					Color color2 = workPercentText.color;
					num10 = color2.r;
					workTextOrigColor = (Color)color2.r;
				}
				workColorsCached = true;
			}
			object arg2;
			string key;
			object obj5;
			if (workPercentText != null)
			{
				bool flag13 = !gameState.isWorkFocused;
				arg2 = "";
				obj5 = 0;
				if (flag13)
				{
					goto IL_09f6;
				}
				if (!gameState.vibeAttached && !gameState.dildoAttached)
				{
					bool flag14 = !gameState.workRateHalved;
					key = "ui.work_focus.on";
					if (flag14)
					{
						goto IL_0a1b;
					}
				}
				key = "ui.work_focus.low";
				goto IL_0a1b;
			}
			goto IL_0799;
			IL_09f6:
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg3 = default;
			string text5 = $"{arg3}%{arg2}";
			workPercentText.text = text5;
			Color color3 = (gameState.isWorkFocused ? WorkFocusTextColor : workTextOrigColor);
			workPercentText.color = (Color)(&num15);
			num15 = (float)color3;
			goto IL_0799;
			IL_0a1b:
			string text6 = LangManager.T(key);
			string text7 = " " + text6;
			arg2 = text7;
			obj5 = 0;
			goto IL_09f6;
			IL_0799:
			if (workFillImage != null)
			{
				float fillAmount = (float)gameState.workProgress / 100f;
				workFillImage.fillAmount = fillAmount;
				if (gameState.isWorkFocused)
				{
				}
				workFillImage.color = (Color)(&num15);
			}
		}

		static TopInfoUI()
		{
			//IL_0016: Expected VT, but got I
			//IL_0027: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44E60]");
			WorkFocusBarColor = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44E60]");
			WorkFocusTextColor = (Color)0;
		}
	}
}
