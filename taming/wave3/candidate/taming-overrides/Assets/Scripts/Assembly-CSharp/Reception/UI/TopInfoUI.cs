using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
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
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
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
						TurnManager.Instance.OnTurnEnded -= _003C_003E4__this.OnTurnEndedHandler;
						if (TurnManager.Instance != null)
						{
							TurnManager.Instance.OnTurnEnded += _003C_003E4__this.OnTurnEndedHandler;
						}
						else
						{
							throw new NullReferenceException();
						}
					}
				}
				return false;
			}

			bool IEnumerator.MoveNext()
			{
				return MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				throw new NotSupportedException();
			}
		}

		[Header("Time Left")]
		public Text timeText;

		public Text refusalStackText;

		[Header("Work Progress")]
		public Text workPercentText;

		[Tooltip("Progression Bar (Image, Type=Filled, Fill Method=Horizontal)")]
		public Image workFillImage;

		// Recovered .cctor loads both colours from unresolved unmanaged metadata slot [181F44E60].
		// Fallback: Unity's yellow highlight colour (documented as unresolved in report).
		private static readonly Color WorkFocusBarColor = new Color(1f, 235f / 255f, 4f / 255f, 1f);

		private static readonly Color WorkFocusTextColor = new Color(1f, 235f / 255f, 4f / 255f, 1f);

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
			StartCoroutine(obj);
		}

		private void OnDisable()
		{
			if (TurnManager.Instance != null)
			{
				TurnManager.Instance.OnTurnEnded -= OnTurnEndedHandler;
			}
			wasRolling = false;
			if ((object)ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.SetTimeRollActive(false);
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
				// Recovered IL has two unresolved calls here: @180427E70 (consistent with
				// OngoingCommandRunner.IsRunning, same target before Stop() in CommandExecutor)
				// and @180433350 (consistent with Mathf.Approximately, unresolved the same way in
				// HeartGauge/BreathingMesh). Exact float arguments are not recoverable from the
				// recovered IL; burstRemaining ~= 0 is the hypothesis used here.
				if (OngoingCommandRunner.Instance.IsRunning && Mathf.Approximately(burstRemaining, 0f))
				{
					steadyDebt += secondsConsumed;
					return;
				}
			}
			burstRemaining += secondsConsumed;
			burstSpeed = burstRemaining;
		}

		private void Update()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if (gameStateManager == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameState == null)
			{
				return;
			}
			if (0f > shownTime)
			{
				shownTime = gameState.timeLeftSeconds;
			}
			if (burstRemaining > 0f)
			{
				float num = Time.deltaTime * burstSpeed;
				if (!(burstRemaining > num))
				{
					num = burstRemaining;
				}
				burstRemaining -= num;
				shownTime -= num;
			}
			else if (steadyDebt > 0f)
			{
				float deltaTime = Time.deltaTime;
				float num2 = deltaTime + deltaTime;
				if (!(steadyDebt > num2))
				{
					num2 = steadyDebt;
				}
				steadyDebt -= num2;
				shownTime -= num2;
			}
			float pending = burstRemaining + steadyDebt;
			float ahead = shownTime - gameState.timeLeftSeconds;
			if (ahead > pending + 0.01f)
			{
				burstRemaining = ahead - pending + burstRemaining;
				burstSpeed = Mathf.Max(burstSpeed, burstRemaining);
			}
			else if (0f > ahead)
			{
				shownTime = gameState.timeLeftSeconds;
				steadyDebt = 0f;
			}
			bool rolling = burstRemaining > 0f;
			if (rolling != wasRolling)
			{
				wasRolling = rolling;
				if ((object)ReceptionSfxManager.Instance != null)
				{
					ReceptionSfxManager.Instance.SetTimeRollActive(rolling);
				}
			}
			if (timeText != null)
			{
				timeText.text = TurnManager.FormatTime(shownTime);
			}
			if (refusalStackText != null)
			{
				long requiredStack;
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
									if (gameState.obedienceLevel > 23)
									{
										requiredStack = -1L;
									}
									else
									{
										requiredStack = 7L;
									}
								}
								else
								{
									requiredStack = 6L;
								}
							}
							else
							{
								requiredStack = 5L;
							}
						}
						else
						{
							requiredStack = 4L;
						}
					}
					else
					{
						requiredStack = 3L;
					}
				}
				else
				{
					requiredStack = 2L;
				}
				refusalStackText.gameObject.SetActive(requiredStack > 0);
				if (requiredStack > 0)
				{
					float remaining = (float)requiredStack - (float)gameState.refusalStack;
					if (requiredStack < 0)
					{
						remaining = 0f;
					}
					refusalStackText.text = string.Format(LangManager.T("ui.refusal_left"), remaining);
					float color;
					if (!(remaining > 1f))
					{
						color = 0f;
					}
					else if (remaining == 2f)
					{
						color = 0.55f;
					}
					else if (remaining == 3f)
					{
						color = 235f / 255f;
					}
					else
					{
						color = 1f;
					}
					// IL keeps a single scalar (0 / 0.55 / 235/255 / 1); reconstructed as a
					// white->red warning gradient (r=1, g=b=scalar).
					refusalStackText.color = new Color(1f, color, color, 1f);
				}
			}
			if (!workColorsCached)
			{
				if (workFillImage != null)
				{
					workBarOrigColor = workFillImage.color;
				}
				if (workPercentText != null)
				{
					workTextOrigColor = workPercentText.color;
				}
				workColorsCached = true;
			}
			if (workPercentText != null)
			{
				string suffix = "";
				if (gameState.isWorkFocused)
				{
					if (!gameState.vibeAttached && !gameState.dildoAttached)
					{
						suffix = " " + LangManager.T(gameState.workRateHalved ? "ui.work_focus.low" : "ui.work_focus.on");
					}
					else
					{
						suffix = " " + LangManager.T("ui.work_focus.low");
					}
				}
				workPercentText.text = $"{gameState.workProgress}%{suffix}";
				workPercentText.color = (gameState.isWorkFocused ? WorkFocusTextColor : workTextOrigColor);
			}
			if (workFillImage != null)
			{
				workFillImage.fillAmount = (float)gameState.workProgress / 100f;
				workFillImage.color = (gameState.isWorkFocused ? WorkFocusBarColor : workBarOrigColor);
			}
		}
	}
}
