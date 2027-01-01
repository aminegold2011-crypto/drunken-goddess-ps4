using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;
using Debug = UnityEngine.Debug;

public class ActionOrderManager : MonoBehaviour
{
	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Func<bool> _003C_003E9__77_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal bool _003CAnnounceUnlocks_003Eb__77_0()
		{
			if (ArinRequest.Instance == null)
			{
				return true;
			}
			return !ArinRequest.Instance.IsShowingResult;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass69_0
	{
		public ActionOrderManager _003C_003E4__this;

		public List<string> keys;

		public int rejectIndex;

		public int caughtIndex;

		public int leftoverActionCount;

		public string rageContext;

		internal void _003CConfirmRoutine_003Eb__0(int index, float duration)
		{
			string actionKey = keys[index];
			_003C_003E4__this.OnActionStarted(index, actionKey, duration, false);
		}

		internal void _003CConfirmRoutine_003Eb__1(int index, float duration)
		{
			string actionKey = keys[index];
			// HYPOTHESIS: recovered IL compares index with rejectIndex but loses
			// the bool local; reconstructed as the rejection flag.
			bool isRejectedAction = index == rejectIndex;
			_003C_003E4__this.OnActionStarted(index, actionKey, duration, isRejectedAction);
		}

		internal void _003CConfirmRoutine_003Eb__2()
		{
			IEnumerator routine = _003C_003E4__this.AfterSequenceRoutine(leftoverActionCount, rageContext, caughtIndex);
			Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass77_0
	{
		public KeyValuePair<string, int> pair;

		internal bool _003CAnnounceUnlocks_003Eb__1(MassageActionInfo a)
		{
			if (a == null)
			{
				return false;
			}
			// IL_001f loads pair.Value (this+0x18) and compares with a.number (sub; ceq 0)
			return a.number == pair.Value;
		}
	}

	[CompilerGenerated]
	private sealed class _003CAfterSequenceRoutine_003Ed__70 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public int caughtIndex;

		public ActionOrderManager _003C_003E4__this;

		public string rageContext;

		public int leftoverActionCount;

		private bool _003CwasRejected_003E5__2;

		private float _003CwaitDuration_003E5__3;

		private float _003CstartTime_003E5__4;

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
		public _003CAfterSequenceRoutine_003Ed__70(int _003C_003E1__state)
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
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			switch (_003C_003E1__state)
			{
			case 0:
				_003C_003E1__state = -1;
				if (caughtIndex < 0)
				{
					_003CwasRejected_003E5__2 = rageContext != null;
					if (rageContext == null)
					{
						// HYPOTHESIS: dropped native call @180502690 resolves ArinRequest.Instance.
						ArinRequest arinRequest = ArinRequest.Instance;
						if (arinRequest != null && arinRequest.WillJudge())
						{
							arinRequest.Judge();
						}
					}
					if (!_003CwasRejected_003E5__2)
					{
						if (actionOrderManager != null)
						{
							actionOrderManager.SetHighlight(-1, null);
						}
						goto IL_ShowAfterDelay;
					}
					if (actionOrderManager == null)
					{
						return false;
					}
					_003CwaitDuration_003E5__3 = (float)leftoverActionCount * actionOrderManager.rejectWaitSecondsPerAction;
					if (actionOrderManager.timeGaugeUI != null && leftoverActionCount > 0)
					{
						actionOrderManager.timeGaugeUI.Drain(actionOrderManager.actionCostSeconds / 60f * (float)leftoverActionCount, _003CwaitDuration_003E5__3);
					}
					_003CstartTime_003E5__4 = Time.time;
					// HYPOTHESIS: dropped native call @180502790 resolves RageReaction.Instance.
					RageReaction rageReaction = RageReaction.Instance;
					if (rageReaction == null)
					{
						if (actionOrderManager.gaugeUI != null)
						{
							actionOrderManager.gaugeUI.IncrementRage();
						}
					}
					else
					{
						_003C_003E2__current = actionOrderManager.StartCoroutine(rageReaction.Play(rageContext, null, false));
						_003C_003E1__state = 2;
						return true;
					}
					goto IL_RageOverCheck;
				}
				if (SelfActions.Instance == null)
				{
					// HYPOTHESIS: two dropped native lookups (@180502810)
					// resolve a SelfActions component for the caught reaction.
					SelfActions selfActions = UnityEngine.Object.FindFirstObjectByType<SelfActions>(FindObjectsInactive.Include);
					if (selfActions != null)
					{
						SelfActions caught = selfActions.GetComponent<SelfActions>();
						if (caught != null)
						{
							if (actionOrderManager != null)
							{
								_003C_003E2__current = actionOrderManager.StartCoroutine(caught.CaughtRoutine());
								_003C_003E1__state = 1;
								return true;
							}
							return false;
						}
						return false;
					}
					if (actionOrderManager != null)
					{
						actionOrderManager.EndSession(0f);
					}
					return false;
				}
				return false;
			case 1:
				_003C_003E1__state = -1;
				if (actionOrderManager != null)
				{
					actionOrderManager.EndSession(0f);
				}
				return false;
			case 2:
				_003C_003E1__state = -1;
				goto IL_RageOverCheck;
			case 3:
				_003C_003E1__state = -1;
				goto IL_ShowAfterDelay;
			case 4:
				_003C_003E1__state = -1;
				if (_003CwasRejected_003E5__2 && actionOrderManager != null)
				{
					actionOrderManager.SetHighlight(-1, null);
				}
				return false;
			default:
				return false;
			}
			IL_RageOverCheck:
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if (massageStateManager != null && massageStateManager.State != null)
			{
				if (!massageStateManager.State.IsRageOver)
				{
					float remaining = _003CwaitDuration_003E5__3 - (Time.time - _003CstartTime_003E5__4);
					if (remaining > 0f)
					{
						_003C_003E2__current = new WaitForSeconds(remaining);
						_003C_003E1__state = 3;
						return true;
					}
					goto IL_ShowAfterDelay;
				}
				if (actionOrderManager != null)
				{
					actionOrderManager.EndSession(0f);
				}
			}
			return false;
			IL_ShowAfterDelay:
			if (actionOrderManager != null)
			{
				_003C_003E2__current = actionOrderManager.StartCoroutine(new _003CShowAfterDelay_003Ed__75(0)
				{
					_003C_003E1__state = 0,
					_003C_003E4__this = actionOrderManager
				});
				_003C_003E1__state = 4;
				return true;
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
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CConfirmRoutine_003Ed__69 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ActionOrderManager _003C_003E4__this;

		public List<string> keys;

		public int rejectIndex;

		public int caughtIndex;

		public int leftoverActionCount;

		public string rageContext;

		private _003C_003Ec__DisplayClass69_0 _003C_003E8__1;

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
		public _003CConfirmRoutine_003Ed__69(int _003C_003E1__state)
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
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			switch (_003C_003E1__state)
			{
			case 0:
				_003C_003E1__state = -1;
				_003C_003E8__1 = new _003C_003Ec__DisplayClass69_0
				{
					_003C_003E4__this = _003C_003E4__this,
					keys = keys,
					rejectIndex = rejectIndex,
					caughtIndex = caughtIndex,
					leftoverActionCount = leftoverActionCount,
					rageContext = rageContext
				};
				if (actionOrderManager == null)
				{
					return false;
				}
				if (actionOrderManager.confirmDelay > 0f)
				{
					_003C_003E2__current = new WaitForSeconds(actionOrderManager.confirmDelay);
					_003C_003E1__state = 1;
					return true;
				}
				break;
			case 1:
				_003C_003E1__state = -1;
				break;
			case 2:
				_003C_003E1__state = -1;
				goto IL_StartSequence;
			case 3:
				_003C_003E1__state = -1;
				if (actionOrderManager != null)
				{
					_003C_003E2__current = actionOrderManager.AfterSequenceRoutine(0, null, -1);
					_003C_003E1__state = 4;
					return true;
				}
				return false;
			case 4:
				_003C_003E1__state = -1;
				return false;
			default:
				return false;
			}
			if (ArinRequest.Instance != null)
			{
				ArinRequest._003CNagBeforeCombo_003Ed__103 nag = new ArinRequest._003CNagBeforeCombo_003Ed__103(0);
				nag._003C_003E4__this = ArinRequest.Instance;
				_003C_003E2__current = nag;
				_003C_003E1__state = 2;
				return true;
			}
			IL_StartSequence:
			if (PartCondition.Instance != null)
			{
				PartCondition.Instance.BeginCombo();
			}
			if (!MRouteMassage.IsOn)
			{
				if (actionOrderManager != null && _003C_003E8__1 != null && actionOrderManager.bodyPoseController != null)
				{
					_003C_003Ec__DisplayClass69_0 display = _003C_003E8__1;
					actionOrderManager.bodyPoseController.PlayActionSequence(display.keys, display._003CConfirmRoutine_003Eb__1, display._003CConfirmRoutine_003Eb__2, false);
				}
				return false;
			}
			if (_003C_003E8__1 != null && MRouteMassage.Instance != null)
			{
				_003C_003E2__current = MRouteMassage.Instance.PlaySequence(_003C_003E8__1.keys, _003C_003E8__1._003CConfirmRoutine_003Eb__0);
				_003C_003E1__state = 3;
				return true;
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
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CEndSessionRoutine_003Ed__81 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public float delay;

		public ActionOrderManager _003C_003E4__this;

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
		public _003CEndSessionRoutine_003Ed__81(int _003C_003E1__state)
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
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (delay > 0f)
				{
					_003C_003E2__current = new WaitForSeconds(delay);
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			else
			{
				return false;
			}
			if (MassageEnding.Instance != null)
			{
				MassageEnding.Instance.Play();
			}
			else if (actionOrderManager.uiManager != null)
			{
				actionOrderManager.uiManager.FinishSession();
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
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CEnterSMNowRoutine_003Ed__79 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ActionOrderManager _003C_003E4__this;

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
		public _003CEnterSMNowRoutine_003Ed__79(int _003C_003E1__state)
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
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (SMMassage.Instance != null)
				{
					IEnumerator routine = SMMassage.Instance.EnterRoutine();
					if (_003C_003E4__this != null)
					{
						_003C_003E2__current = _003C_003E4__this.StartCoroutine(routine);
						_003C_003E1__state = 1;
						return true;
					}
				}
				return false;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				SMMassage sMMassage = SMMassage.Instance;
				if (sMMassage != null && !sMMassage.IsActive && _003C_003E4__this != null)
				{
					_003C_003E4__this.RestoreControls();
				}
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
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CFadeBackgroundRoutine_003Ed__74 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ActionOrderManager _003C_003E4__this;

		public int index;

		public float targetAlpha;

		private Image _003Cimage_003E5__2;

		private float _003Cstart_003E5__3;

		private float _003Ctimer_003E5__4;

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
		public _003CFadeBackgroundRoutine_003Ed__74(int _003C_003E1__state)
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
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Cimage_003E5__2 = actionOrderManager.orderBackgrounds[index];
				_003Cstart_003E5__3 = _003Cimage_003E5__2.color.a;
				_003Ctimer_003E5__4 = 0f;
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			else
			{
				return false;
			}
			while (actionOrderManager.highlightFadeDuration > _003Ctimer_003E5__4)
			{
				_003Ctimer_003E5__4 += Time.deltaTime;
				// HYPOTHESIS: Cpp2IL elided the Color handed to Graphic.set_color;
				// inferred alpha Lerp(start, targetAlpha, Clamp01(timer / duration)).
				Color color = _003Cimage_003E5__2.color;
				float num = Mathf.Clamp01(_003Ctimer_003E5__4 / actionOrderManager.highlightFadeDuration);
				color.a = Mathf.Lerp(_003Cstart_003E5__3, targetAlpha, num);
				_003Cimage_003E5__2.color = color;
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			// HYPOTHESIS: elided Color assignment to final targetAlpha.
			Color color2 = _003Cimage_003E5__2.color;
			color2.a = targetAlpha;
			_003Cimage_003E5__2.color = color2;
			actionOrderManager.backgroundFadeRoutines[index] = null;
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
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CShowAfterDelay_003Ed__75 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ActionOrderManager _003C_003E4__this;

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
		public _003CShowAfterDelay_003Ed__75(int _003C_003E1__state)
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
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			switch (_003C_003E1__state)
			{
			case 0:
				_003C_003E1__state = -1;
				if (actionOrderManager == null)
				{
					return false;
				}
				if (actionOrderManager.confirmDelay > 0f)
				{
					_003C_003E2__current = new WaitForSeconds(actionOrderManager.confirmDelay);
					_003C_003E1__state = 1;
					return true;
				}
				break;
			case 1:
				_003C_003E1__state = -1;
				break;
			case 2:
				_003C_003E1__state = -1;
				if (SMMassage.Instance != null && !SMMassage.Instance.IsActive && actionOrderManager != null)
				{
					actionOrderManager.RestoreControls();
				}
				return false;
			default:
				return false;
			}
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if (massageStateManager == null || massageStateManager.State == null || actionOrderManager == null)
			{
				return false;
			}
			if (massageStateManager.State.IsSessionOver)
			{
				actionOrderManager.EndSession(0f);
				return false;
			}
			actionOrderManager.ClearOrderTexts();
			if (SMMassage.Instance == null)
			{
				Debug.LogWarning("[SMMassage] No SMMassage component in the scene");
			}
			if (SMMassage.Instance == null)
			{
				actionOrderManager.RestoreControls();
				return false;
			}
			if (!SMMassage.Instance.ShouldEnter())
			{
				actionOrderManager.RestoreControls();
				return false;
			}
			// HYPOTHESIS: dropped native call @1805027D0 resolves SMMassage.Instance.
			SMMassage sMMassage = SMMassage.Instance;
			if (sMMassage != null)
			{
				_003C_003E2__current = actionOrderManager.StartCoroutine(sMMassage.EnterRoutine());
				_003C_003E1__state = 2;
				return true;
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
			throw new NotSupportedException();
		}
	}

	private const int MaxOrder = 6;

	[Header("Order1 ~ Order6 In Order")]
	[SerializeField]
	private LocalizedText[] orderTexts;

	[SerializeField]
	private Image[] orderBackgrounds;

	[Header("Buttons")]
	[SerializeField]
	private Button reloadButton;

	[SerializeField]
	private Button confirmButton;

	[Header("script")]
	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private UIManager uiManager;

	[SerializeField]
	private TimeGaugeUI timeGaugeUI;

	[SerializeField]
	private MassageGaugeUI gaugeUI;

	[Header("Confirm")]
	[SerializeField]
	private float confirmDelay;

	[Header("Time Cost")]
	[SerializeField]
	public float actionCostSeconds;

	[Header("Rejection")]
	[SerializeField]
	private Text rejectChanceText;

	[SerializeField]
	private float rejectWaitSecondsPerAction;

	[SerializeField]
	private Color rejectHighlightColor;

	[Header("Rejection Chance Color")]
	[SerializeField]
	private Color rejectChanceSafeColor;

	[SerializeField]
	private Color rejectChanceWarningColor;

	[SerializeField]
	private float rejectChanceWarningThreshold;

	[SerializeField]
	private float rejectChanceDangerThreshold;

	[Header("Order BG Fade")]
	[SerializeField]
	private Color defaultHighlightColor;

	[SerializeField]
	private float highlightFadeDuration;

	[Header("Slot Intensity Number")]
	[SerializeField]
	private int slotLevelFontSize;

	[Tooltip("From the slot's top-right corner")]
	[SerializeField]
	private Vector2 slotLevelOffset;

	private readonly List<string> selectedKeys;

	private Color[] orderTextColors;

	private Text[] slotLevels;

	private readonly Coroutine[] backgroundFadeRoutines;

	private bool isEnding;

	private float comboStartTime;

	private int highlightedIndex;

	[CompilerGenerated]
	private static Action m_SelectionChanged;

	public static ActionOrderManager Instance { get; private set; }

	public bool IsConfirming { get; private set; }

	private float ActionCostMinutes => actionCostSeconds / 60f;

	public float ActionCostSeconds => actionCostSeconds;

	public int SelectedCount => selectedKeys.Count;

	public bool IsRejectChanceShown
	{
		get
		{
			if (rejectChanceText != null)
			{
				return rejectChanceText.gameObject.activeInHierarchy;
			}
			return false;
		}
	}

	public bool IsFull => selectedKeys.Count >= 6;

	public RectTransform ConfirmRect
	{
		get
		{
			if (confirmButton != null)
			{
				return confirmButton.transform as RectTransform;
			}
			return null;
		}
	}

	private static bool IsRageTalking
	{
		get
		{
			if (RageReaction.Instance != null)
			{
				return RageReaction.Instance.IsPlaying;
			}
			return false;
		}
	}

	public static event Action SelectionChanged
	{
		[CompilerGenerated]
		add
		{
			Action action = m_SelectionChanged;
			Action action2;
			do
			{
				action2 = action;
				Action value2 = (Action)Delegate.Combine(action2, value);
				action = System.Threading.Interlocked.CompareExchange(ref m_SelectionChanged, value2, action2);
			}
			while ((object)action != (object)action2);
		}
		[CompilerGenerated]
		remove
		{
			Action action = m_SelectionChanged;
			Action action2;
			do
			{
				action2 = action;
				Action value2 = (Action)Delegate.Remove(action2, value);
				action = System.Threading.Interlocked.CompareExchange(ref m_SelectionChanged, value2, action2);
			}
			while ((object)action != (object)action2);
		}
	}

	public List<RectTransform> GetSlotRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		foreach (LocalizedText orderText in orderTexts)
		{
			if (orderText != null)
			{
				Transform parent = orderText.transform.parent;
				if (parent != null)
				{
					list.Add(parent as RectTransform);
				}
			}
		}
		if (rejectChanceText != null)
		{
			list.Add(rejectChanceText.rectTransform);
		}
		if (reloadButton != null)
		{
			list.Add(reloadButton.transform as RectTransform);
		}
		return list;
	}

	public LocalizedText GetOrderText(int index)
	{
		// IL: index < 0 -> null (IL_0075); orderTexts == null -> NullReferenceException
		// (IL_0077, the same mis-rendered throw pattern agent-29 fixed in GetOrderLabel);
		// index >= Length -> null. Letting .Length dereference the array keeps the IL null check.
		if (index < 0 || index >= orderTexts.Length)
		{
			return null;
		}
		return orderTexts[index];
	}

	public Image GetOrderBackground(int index)
	{
		// IL: index < 0 -> null (IL_0075); orderBackgrounds == null -> NullReferenceException
		// (IL_0077); index >= Length -> null.
		if (index < 0 || index >= orderBackgrounds.Length)
		{
			return null;
		}
		return orderBackgrounds[index];
	}

	public void SetBusy(bool busy)
	{
		IsConfirming = busy;
		if (SleepCutController.Instance != null)
		{
			SleepCutController.Instance.Refresh(restoreTargets: false);
		}
	}

	public void SetComboButtonsVisible(bool visible)
	{
		if (reloadButton != null)
		{
			reloadButton.gameObject.SetActive(visible);
		}
		if (confirmButton != null)
		{
			confirmButton.gameObject.SetActive(visible);
		}
	}

	public List<string> GetSelectedParts()
	{
		// HYPOTHESIS(agent-11): recovered IL keeps the GetInfos(selectedKeys) call and
		// the list-add loop, but Cpp2IL dropped the GetEnumerator call feeding the
		// enumerator (@18101C140 at IL_0005) and rendered the Current field load feeding
		// list.Add as "Unmanaged memory load" notes (IL_00c9/IL_00ed).
		// MassageActionInfo.part is the only part-name field on that type, and callers
		// (ArinRequest.HandleSelectionChanged, MassageTutorial) compare the returned
		// strings against entry.part/firstPart, so list.Add(info.part) is used.
		List<string> list = new List<string>();
		foreach (MassageActionInfo info in GetInfos(selectedKeys))
		{
			list.Add(info.part);
		}
		return list;
	}

	private void Awake()
	{
		Instance = this;
		orderTextColors = new Color[orderTexts.Length];
		slotLevels = new Text[orderTexts.Length];
		for (int i = 0; i < orderTexts.Length; i++)
		{
			LocalizedText orderText = orderTexts[i];
			if (orderText != null)
			{
				Text component = orderText.GetComponent<Text>();
				if (component != null)
				{
					orderTextColors[i] = component.color;
				}
				Transform parent = orderText.transform.parent;
				if (parent != null && parent.GetComponent<OrderSlotDrag>() == null)
				{
					parent.gameObject.AddComponent<OrderSlotDrag>().index = i;
				}
				if (parent != null && component != null)
				{
					slotLevels[i] = CreateSlotLevel(parent, component.font);
				}
			}
		}
		if (rejectChanceText != null && rejectChanceText.TryGetComponent<LocalizedText>(out LocalizedText localizedText))
		{
			UnityEngine.Object.Destroy(localizedText);
		}
		UpdateButtonStates();
		RefreshRejectChance();
		LanguageManager.OnLanguageChanged += RefreshRejectChance;
		if (UnityEngine.Object.FindFirstObjectByType<ArinRequest>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<ArinRequest>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<ArinIdleTalk>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<ArinIdleTalk>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<PoseChangeTalk>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<PoseChangeTalk>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<MassageTutorial>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<MassageTutorial>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<SRouteMassage>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<SRouteMassage>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<MRouteMassage>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<MRouteMassage>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<S1Massage>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<S1Massage>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<M1Massage>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<M1Massage>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<SelfActions>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<SelfActions>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<ArinMood>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<ArinMood>();
		}
	}

	private void OnDestroy()
	{
		Action value = RefreshRejectChance;
		LanguageManager.OnLanguageChanged -= value;
		if (Instance == this)
		{
			Instance = null;
		}
	}

	public void SelectAction(string actionKey)
	{
		if (SRouteMassage.IsOn)
		{
			SRouteMassage.Instance.OnPick(actionKey);
			return;
		}
		List<string> list = selectedKeys;
		if (list.Count >= 6 || IsRageTalking)
		{
			return;
		}
		if (timeGaugeUI != null)
		{
			float minutes = actionCostSeconds / 60f;
			timeGaugeUI.Reserve(minutes);
		}
		selectedKeys.Add(actionKey);
		List<string> list2 = selectedKeys;
		LocalizedText[] array = orderTexts;
		int index = list2.Count - 1;
		if (array[index] != null)
		{
			LocalizedText[] array2 = orderTexts;
			int index2 = list2.Count - 1;
			string newKey = "action_" + actionKey;
			array2[index2].SetKey(newKey);
		}
		RefreshJumpColors();
		UpdateButtonStates();
		RefreshRejectChance();
		List<string> list3 = selectedKeys;
		if (list3.Count >= 6)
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
	}

	public void Reload()
	{
		if (!MassageTutorial.IsGuiding)
		{
			ResetSelectionState();
			ClearOrderTexts();
			SetHighlight(-1, null);
			if (bodyPoseController != null)
			{
				bodyPoseController.ShowCurrentTargets(0f);
			}
		}
	}

	public void Confirm()
	{
		if (IsRageTalking)
		{
			return;
		}
		List<string> playableKeys = GetPlayableKeys();
		if (playableKeys.Count == 0)
		{
			ResetSelectionState();
			ClearOrderTexts();
			SetHighlight(-1, null);
			return;
		}
		List<MassageActionInfo> infos = GetInfos(playableKeys);
		List<string> list = new List<string>(playableKeys);
		List<int> list2 = MassageIndices(infos);
		List<MassageActionInfo> actions = list2.ConvertAll((int i) => infos[i]);
		MassageStateManager stateManager = MassageStateManager.Instance;
		List<MassageActionInfo> awakeActions = MassageRejection.GetAwakeActions(actions, stateManager.State, out var awakeIndex);
		int rejectIndex = -1;
		int leftoverActionCount = 0;
		string rageContext = null;
		List<string> keys = list;
		if (awakeActions.Count > 0 && !MassageTutorial.SuppressRejection && !MRouteMassage.IsOn)
		{
			float percent = MassageRejection.GetPercent(awakeActions, MassageStateManager.Instance.State);
			float roll = UnityEngine.Random.Range(0f, 100f);
			if (percent > roll)
			{
				int rejectionIndex = MassageRejection.GetRejectionIndex(awakeActions);
				int index = rejectionIndex + awakeIndex;
				int infoIndex = list2[index];
				int count = infoIndex + 1;
				List<string> range = playableKeys.GetRange(0, count);
				leftoverActionCount = playableKeys.Count - range.Count;
				MassageActionInfo massageActionInfo = infos[infoIndex];
				string massageContext = RageReaction.GetMassageContext(massageActionInfo.part);
				RageReaction.RejectedPart = infos[infoIndex].part;
				string arg = range[range.Count - 1];
				string message = string.Format("[ActionOrder] Rejected at {0} (chance was {1:0.0}%), {2} skipped", arg, percent, leftoverActionCount);
				Debug.Log(message);
				rejectIndex = infoIndex;
				rageContext = massageContext;
				keys = range;
			}
		}
		int caughtIndex = -1;
		string rageContext2 = rageContext;
		if (SelfActions.Instance != null)
		{
			int num = SelfActions.Instance.PlanCombo(infos);
			if (num >= 0 && (rejectIndex < 0 || num < rejectIndex))
			{
				int count2 = num + 1;
				List<string> range2 = playableKeys.GetRange(0, count2);
				leftoverActionCount = playableKeys.Count - range2.Count;
				string arg2 = playableKeys[num];
				string message2 = string.Format("[ActionOrder] Caught at {0}, {1} skipped", arg2, leftoverActionCount);
				Debug.Log(message2);
				caughtIndex = num;
				rejectIndex = -1;
				keys = range2;
				rageContext2 = null;
			}
		}
		string text = string.Join(" -> ", keys);
		string message3 = "[ActionOrder] Confirmed: " + text;
		Debug.Log(message3);
		if ((object)SelfActions.Instance != null)
		{
			SelfActions.Instance.SetComboKeys(keys);
		}
		if (bodyPoseController != null)
		{
			if (timeGaugeUI != null)
			{
				float minutesEach = actionCostSeconds / 60f;
				float total = minutesEach * (float)playableKeys.Count;
				timeGaugeUI.Commit(total);
			}
			bodyPoseController.HideCurrentTargets();
			if (ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
			if (uiManager != null)
			{
				uiManager.SetNextButtonLocked(true);
			}
			IsConfirming = true;
			if ((object)SleepCutController.Instance != null)
			{
				SleepCutController.Instance.Refresh();
			}
			MassageState state = MassageStateManager.Instance.State;
			comboStartTime = state.time;
			if ((object)ArinRequest.Instance != null)
			{
				ArinRequest.Instance.BeginCombo();
			}
			StartCoroutine(ConfirmRoutine(keys, leftoverActionCount, rejectIndex, rageContext2, caughtIndex));
		}
		ResetSelectionState();
	}

	private List<string> GetPlayableKeys()
	{
		int count;
		if (timeGaugeUI != null)
		{
			float minutesEach = actionCostSeconds / 60f;
			count = timeGaugeUI.CountAffordable(minutesEach, selectedKeys.Count);
		}
		else
		{
			count = selectedKeys.Count;
		}
		return selectedKeys.GetRange(0, count);
	}

	private List<MassageActionInfo> GetInfos(List<string> keys)
	{
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		if (bodyPoseController != null)
		{
			string currentPosePath = bodyPoseController.CurrentPosePath;
			foreach (string key in keys)
			{
				MassageActionInfo massageActionInfo = MassageActionTable.Find(currentPosePath, key);
				if (massageActionInfo != null)
				{
					list.Add(massageActionInfo);
				}
			}
		}
		return list;
	}

	private static List<int> MassageIndices(List<MassageActionInfo> infos)
	{
		List<int> list = new List<int>();
		for (int i = 0; i < infos.Count; i++)
		{
			MassageActionInfo massageActionInfo = infos[i];
			if (massageActionInfo == null)
			{
				break;
			}
			if (!massageActionInfo.IsSelf)
			{
				list.Add(i);
			}
		}
		return list;
	}

	private void RefreshRejectChance()
	{
		List<string> list = selectedKeys;
		bool flag = list.Count == 0;
		bool flag2;
		List<MassageActionInfo> allInfos;
		if (list.Count <= 0)
		{
			allInfos = null;
			flag2 = false;
		}
		else
		{
			flag2 = !MRouteMassage.IsOn;
			allInfos = null;
			if (!flag)
			{
				List<string> playableKeys = GetPlayableKeys();
				List<MassageActionInfo> infos = GetInfos(playableKeys);
				allInfos = infos;
			}
		}
		if ((object)SelfActions.Instance != null)
		{
			SelfActions.Instance.RefreshDetectChance(allInfos);
		}
		if (rejectChanceText == null)
		{
			return;
		}
		GameObject gameObject = rejectChanceText.gameObject;
		gameObject.SetActive(flag2);
		if (!flag2)
		{
			return;
		}
		List<int> list2 = MassageIndices(allInfos);
		List<MassageActionInfo> actions = list2.ConvertAll((int i) => allInfos[i]);
		MassageStateManager stateManager = MassageStateManager.Instance;
		List<MassageActionInfo> awakeActions = MassageRejection.GetAwakeActions(actions, stateManager.State, out var awakeIndex);
		float percent;
		if (awakeActions.Count == 0)
		{
			percent = 0f;
		}
		else
		{
			MassageStateManager stateManager2 = MassageStateManager.Instance;
			percent = MassageRejection.GetPercent(awakeActions, stateManager2.State);
		}
		string text = LanguageManager.GetText("reject_chance_label");
		// HYPOTHESIS: recovered IL lost the call @1803EDE40 feeding the boxed {1} argument; Mathf.RoundToInt(percent) is the best-fit integer conversion for the "{0} : {1}%" label.
		string text2 = string.Format("{0} : {1}%", text, Mathf.RoundToInt(percent));
		rejectChanceText.text = text2;
		// HYPOTHESIS: recovered IL keeps the three branch conditions but lost the Color assignments feeding set_color; safe/warning fields and Color.red mapped by field names and threshold order.
		Color color;
		if (percent < rejectChanceDangerThreshold)
		{
			if (percent < rejectChanceWarningThreshold)
			{
				color = rejectChanceSafeColor;
			}
			else
			{
				color = rejectChanceWarningColor;
			}
		}
		else
		{
			color = Color.red;
		}
		rejectChanceText.color = color;
		Font currentFont = LanguageManager.GetCurrentFont();
		if (currentFont != null)
		{
			rejectChanceText.font = currentFont;
		}
	}

	[IteratorStateMachine(typeof(_003CConfirmRoutine_003Ed__69))]
	private IEnumerator ConfirmRoutine(List<string> keys, int leftoverActionCount, int rejectIndex, string rageContext, int caughtIndex)
	{
		_003CConfirmRoutine_003Ed__69 obj = new _003CConfirmRoutine_003Ed__69(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.keys = keys;
		// FIX(agent-29): the recovered stub IL leaves its string/int locals [5]/[6]
		// uninitialized (Cpp2IL recovery artifact). Confirm()'s inlined state-machine
		// construction stores the real rageContext/caughtIndex arguments into these
		// fields (IL_070a/IL_071c), and MoveNext forwards them to DisplayClass69_0 and
		// AfterSequenceRoutine. Storing default here broke rejection and caught logic.
		obj.rageContext = rageContext;
		obj.leftoverActionCount = leftoverActionCount;
		obj.rejectIndex = rejectIndex;
		obj.caughtIndex = caughtIndex;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CAfterSequenceRoutine_003Ed__70))]
	private IEnumerator AfterSequenceRoutine(int leftoverActionCount, string rageContext, int caughtIndex = -1)
	{
		_003CAfterSequenceRoutine_003Ed__70 obj = new _003CAfterSequenceRoutine_003Ed__70(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.leftoverActionCount = leftoverActionCount;
		obj.rageContext = rageContext;
		obj.caughtIndex = caughtIndex;
		return obj;
	}

	private void OnActionStarted(int index, string actionKey, float duration, bool isRejectedAction)
	{
		float scale = PlaybackSpeedButton.Scale;
		float duration2 = duration / scale;
		Color? color = null;
		if (isRejectedAction)
		{
			color = rejectHighlightColor;
		}
		SetHighlight(index, color);
		int actionNumber = index + 1;
		float costMinutes = actionCostSeconds / 60f;
		float num2 = costMinutes * (float)actionNumber;
		float num3 = comboStartTime - num2;
		if (0f > num3)
		{
			// The recovered branch body is empty: the condition jumps to the
			// merge point on both outcomes and no observable call survives.
		}
		if (timeGaugeUI != null)
		{
			timeGaugeUI.Drain(actionCostSeconds / 60f, duration2);
		}
		string currentPosePath = bodyPoseController.CurrentPosePath;
		MassageActionInfo massageActionInfo = MassageActionTable.Find(currentPosePath, actionKey);
		if (massageActionInfo == null)
		{
			return;
		}
		if (!massageActionInfo.IsSelf)
		{
			string actionKeyForCondition = actionKey;
			if (!isRejectedAction)
			{
				MassageProgress.AddExp(massageActionInfo.part, massageActionInfo.number);
				HStatus.OnMassageTouch(massageActionInfo.pose, massageActionInfo.key, massageActionInfo.part);
			}
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			massageState.actionsDone++;
			if (isRejectedAction)
			{
				massageState.actionsRejected++;
			}
			bool flag4 = MassageState.IsDozingOrAsleep(massageState.relaxation);
			bool flag5;
			string idleName;
			if (flag4)
			{
				idleName = MassageState.GetIdleAnimationName(massageState, 0f);
				flag5 = flag4;
			}
			else
			{
				flag5 = false;
				idleName = null;
			}
			bool startsPain = false;
			if (!isRejectedAction && PartCondition.Instance != null)
			{
				startsPain = PartCondition.Instance.WillStartPain(massageActionInfo.pose, actionKeyForCondition, massageActionInfo.part);
			}
			MassageLevelEffects.Apply(massageState, massageActionInfo.level, massageActionInfo.part, startsPain);
			if (PartCondition.Instance != null)
			{
				float timeAtActionEnd = massageState.time - actionCostSeconds / 60f;
				PartCondition.Instance.OnActionStarted(massageActionInfo.pose, actionKeyForCondition, massageActionInfo.part, isRejectedAction, timeAtActionEnd);
			}
			if (!isRejectedAction && ArinMood.Instance != null)
			{
				MassageState state = MassageStateManager.Instance.State;
				state.recentLevels.Add(massageActionInfo.level);
				while (state.recentLevels.Count > ArinMood.Instance.window)
				{
					MassageStateManager.Instance.State.recentLevels.RemoveAt(0);
				}
				ArinMood.Instance.Refresh();
			}
			ArinRequest arinRequest = ArinRequest.Instance;
			if (arinRequest != null)
			{
				if (arinRequest.inCombo && isRejectedAction)
				{
					arinRequest.comboRejected = true;
				}
				if (arinRequest.inCombo && !isRejectedAction)
				{
					string part = massageActionInfo.part;
					ArinRequest.Entry entry = arinRequest.entries.Find((ArinRequest.Entry e) => e.part == part);
					if (entry != null)
					{
						entry.played++;
					}
				}
			}
			if (gaugeUI != null)
			{
				gaugeUI.RefreshAll(immediate: false, duration2);
			}
			bodyPoseController.ApplyArousalBody();
			massageState.lastActionRejected = isRejectedAction;
			massageState.sulkingAfterIgnoredOrder = false;
			if (!flag5)
			{
				bodyPoseController.RefreshComfortIdle();
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				int reactionCategory = MassageLevelEffects.GetReactionCategory(massageActionInfo.level, isRejectedAction, nowPlayer.affection, massageState.arousal);
				bool pain = PartCondition.Instance != null && (PartCondition.Instance.PainStartedThisAction || PartCondition.Instance.PainContinuedThisAction);
				bodyPoseController.PlayFaceReaction(actionKey, reactionCategory, pain);
			}
			else
			{
				bodyPoseController.PlayFaceSleepyHold(actionKey, idleName);
			}
		}
		else
		{
			MassageStateManager massageStateManager5 = MassageStateManager.Instance;
			MassageState massageState5 = massageStateManager5.State;
			massageState5.actionsDone++;
			if (isRejectedAction)
			{
				massageState5.actionsRejected++;
			}
			if (SelfActions.Instance != null)
			{
				float num5 = SelfActions.Instance.OnActionStarted(massageActionInfo, index, duration2);
				duration2 = num5;
			}
			if (gaugeUI != null)
			{
				gaugeUI.RefreshAll(immediate: false, duration2);
			}
		}
	}

	private void SetHighlight(int index, Color? color = null)
	{
		FadeBackground(highlightedIndex, 0f);
		highlightedIndex = index;
		FadeBackground(index, 1f, color);
	}

	private void FadeBackground(int index, float targetAlpha, Color? color = null)
	{
		if (index < 0)
		{
			return;
		}
		Image[] array = orderBackgrounds;
		if (index < array.Length && array[index] != null)
		{
			Coroutine[] array2 = backgroundFadeRoutines;
			if (array2[index] != null)
			{
				StopCoroutine(array2[index]);
			}
			if (color.HasValue)
			{
				// Recovered IL keeps the highlight RGB and the existing image alpha;
				// the exact Color constructor operands were lost by Cpp2IL, so the
				// residual (value.r/g/b, current alpha) form is a reconstruction.
				Color value = color.Value;
				Color color2 = orderBackgrounds[index].color;
				orderBackgrounds[index].color = new Color(value.r, value.g, value.b, color2.a);
			}
			backgroundFadeRoutines[index] = StartCoroutine(FadeBackgroundRoutine(index, targetAlpha));
		}
	}

	[IteratorStateMachine(typeof(_003CFadeBackgroundRoutine_003Ed__74))]
	private IEnumerator FadeBackgroundRoutine(int index, float targetAlpha)
	{
		_003CFadeBackgroundRoutine_003Ed__74 obj = new _003CFadeBackgroundRoutine_003Ed__74(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.targetAlpha = targetAlpha;
		obj.index = index;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CShowAfterDelay_003Ed__75))]
	private IEnumerator ShowAfterDelay()
	{
		_003CShowAfterDelay_003Ed__75 obj = new _003CShowAfterDelay_003Ed__75(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	public void RestoreControls()
	{
		AnnounceUnlocks();
		bodyPoseController.ShowCurrentTargets();
		if (uiManager != null)
		{
			uiManager.SetNextButtonLocked(locked: false);
		}
		IsConfirming = false;
		if ((object)SleepCutController.Instance != null)
		{
			SleepCutController.Instance.Refresh();
		}
		if ((object)ArinRequest.Instance != null)
		{
			ArinRequest.Instance.OnControlsRestored();
		}
	}

	public void AnnounceUnlocks()
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if (massageStateManager == null || massageStateManager.State == null)
		{
			return;
		}
		List<KeyValuePair<string, int>> list = massageStateManager.State.ApplyLevelUps();
		if (list == null || list.Count == 0)
		{
			return;
		}
		List<string> list2 = new List<string>();
		List<string> list3 = new List<string>();
		if (bodyPoseController == null)
		{
			return;
		}
		string currentPosePath = bodyPoseController.CurrentPosePath;
		foreach (KeyValuePair<string, int> pair in list)
		{
			string text = LanguageManager.GetText("part_" + pair.Key);
			string item = $"{text} Lv{pair.Value}";
			List<MassageActionInfo> actions = MassageActionTable.GetActions(currentPosePath, pair.Key);
			MassageActionInfo massageActionInfo = actions.Find((MassageActionInfo a) => a != null && a.number == pair.Value);
			if (massageActionInfo != null && massageActionInfo.DemoLocked)
			{
				list3.Add(item);
			}
			else
			{
				list2.Add(item);
			}
		}
		if (MassageTutorial.IsGuiding)
		{
			return;
		}
		string text2 = LanguageManager.GetText("list_separator");
		List<string> list4 = new List<string>();
		if (list2.Count > 0)
		{
			string text3 = LanguageManager.GetText("unlock_toast");
			string arg = string.Join(text2, list2);
			list4.Add(string.Format(text3, arg));
		}
		if (list3.Count > 0)
		{
			string text4 = LanguageManager.GetText("unlock_toast_demo");
			string arg2 = string.Join(text2, list3);
			list4.Add(string.Format(text4, arg2));
		}
		TipToast instance = TipToast.Instance;
		if (instance != null)
		{
			instance.ShowTextWhen(string.Join("\n", list4), () => ArinRequest.Instance == null || !ArinRequest.Instance.IsShowingResult);
		}
	}

	public void TryEnterSMNow()
	{
		if (IsConfirming || isEnding || IsRageTalking || !(SMMassage.Instance != null))
		{
			return;
		}
		// @1805027D0 = SMMassage.Instance getter (same receiver type as the ShouldEnter call below)
		if (SMMassage.Instance.ShouldEnter())
		{
			IsConfirming = true;
			ClearSelection();
			if (bodyPoseController != null)
			{
				bodyPoseController.HideCurrentTargets();
			}
			// @180502610 = ActionListPanel.Instance getter (same target as SelectAction)
			if (ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
			if (uiManager != null)
			{
				uiManager.SetNextButtonLocked(locked: true);
			}
			// @180502850 = SleepCutController.Instance getter (Refresh(true) per ldc.i4 1 at IL_01d3)
			if ((object)SleepCutController.Instance != null)
			{
				SleepCutController.Instance.Refresh(true);
			}
			_003CEnterSMNowRoutine_003Ed__79 obj = new _003CEnterSMNowRoutine_003Ed__79(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			StartCoroutine(obj);
		}
	}

	[IteratorStateMachine(typeof(_003CEnterSMNowRoutine_003Ed__79))]
	private IEnumerator EnterSMNowRoutine()
	{
		_003CEnterSMNowRoutine_003Ed__79 obj = new _003CEnterSMNowRoutine_003Ed__79(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	public void EndSession(float delay)
	{
		if (!isEnding)
		{
			isEnding = true;
			IsConfirming = true;
			ResetSelectionState();
			ClearOrderTexts();
			SetHighlight(-1, null);
			if (bodyPoseController != null)
			{
				bodyPoseController.HideCurrentTargets();
			}
			if (ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
			if (uiManager != null)
			{
				uiManager.SetNextButtonLocked(locked: true);
			}
			if (SleepCutController.Instance != null)
			{
				SleepCutController.Instance.Refresh(true);
			}
			_003CEndSessionRoutine_003Ed__81 obj2 = new _003CEndSessionRoutine_003Ed__81(0);
			obj2._003C_003E1__state = 0;
			obj2._003C_003E4__this = this;
			obj2.delay = delay;
			Coroutine coroutine = StartCoroutine(obj2);
		}
	}

	[IteratorStateMachine(typeof(_003CEndSessionRoutine_003Ed__81))]
	private IEnumerator EndSessionRoutine(float delay)
	{
		_003CEndSessionRoutine_003Ed__81 obj = new _003CEndSessionRoutine_003Ed__81(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.delay = delay;
		return obj;
	}

	public void ClearSelection()
	{
		ResetSelectionState();
		ClearOrderTexts();
		SetHighlight(-1, null);
	}

	private void ResetSelectionState()
	{
		selectedKeys.Clear();
		if (timeGaugeUI != null)
		{
			timeGaugeUI.ClearPreview();
		}
		UpdateButtonStates();
		RefreshRejectChance();
	}

	private void ClearOrderTexts()
	{
		for (int i = 0; i < orderTexts.Length; i++)
		{
			if (orderTexts[i] != null)
			{
				orderTexts[i].SetKey("", "");
			}
		}
		RefreshJumpColors();
	}

	private void RefreshJumpColors()
	{
		if (orderTextColors == null || SRouteMassage.IsOn)
		{
			return;
		}
		List<MassageActionInfo> infos = GetInfos(selectedKeys);
		List<int> list = MassageIndices(infos);
		List<MassageActionInfo> actions = list.ConvertAll((int i) => infos[i]);
		for (int i = 0; i < orderTexts.Length; i++)
		{
			Text text = ((orderTexts[i] != null) ? orderTexts[i].GetComponent<Text>() : null);
			if (text == null)
			{
				continue;
			}
			int num = list.IndexOf(i);
			Color color;
			if (!MRouteMassage.IsOn && num >= 0 && MassageRejection.IsJump(actions, num))
			{
				color = rejectHighlightColor;
			}
			else
			{
				// HYPOTHESIS: Cpp2IL elided the lookup index (symbolic 16-byte stride at (i+2)).
				color = orderTextColors[i];
			}
			text.color = color;
			Text text2 = ((slotLevels != null) ? slotLevels[i] : null);
			if (text2 == null)
			{
				continue;
			}
			bool flag = !MRouteMassage.IsOn && i < infos.Count && infos[i] != null && !infos[i].IsSelf;
			text2.gameObject.SetActive(flag);
			if (flag)
			{
				text2.text = infos[i].level.ToString();
				text2.color = IntensityBadge.ColorFor(infos[i].level);
			}
		}
	}

	private Text CreateSlotLevel(Transform slot, Font font)
	{
		GameObject gameObject = new GameObject("IntensityNumber", typeof(RectTransform), typeof(Text), typeof(Outline));
		RectTransform rectTransform = gameObject.transform as RectTransform;
		if (rectTransform != null)
		{
			rectTransform.SetParent(slot, worldPositionStays: false);
			// HYPOTHESIS: Cpp2IL elided the Vector2 literals passed to these RectTransform
			// setters (one shared temp local was reused for all of them).
			rectTransform.pivot = new Vector2(1f, 1f);
			rectTransform.anchorMax = new Vector2(1f, 1f);
			rectTransform.anchorMin = new Vector2(1f, 1f);
			rectTransform.anchoredPosition = Vector2.zero;
			float num = (float)slotLevelFontSize * 1.4f;
			rectTransform.sizeDelta = new Vector2(num, num);
		}
		Text component = gameObject.GetComponent<Text>();
		if (component != null)
		{
			component.font = font;
			component.fontSize = slotLevelFontSize;
			component.fontStyle = FontStyle.Bold;
			component.alignment = TextAnchor.UpperRight;
			component.horizontalOverflow = HorizontalWrapMode.Overflow;
			component.verticalOverflow = VerticalWrapMode.Overflow;
			component.raycastTarget = false;
			Outline component2 = gameObject.GetComponent<Outline>();
			if (component2 != null)
			{
				// HYPOTHESIS: Cpp2IL elided the Color literal (local 56 uninitialized).
				component2.effectColor = new Color(0f, 0f, 0f, 0.85f);
				// HYPOTHESIS: elided Vector2 literal (uninitialized temp local).
				component2.effectDistance = new Vector2(1f, -1f);
				gameObject.SetActive(value: false);
				return component;
			}
		}
		return null;
	}

	public bool CanReorder(int index)
	{
		if (SRouteMassage.IsOn || IsConfirming || IsRageTalking || MassageTutorial.IsGuiding)
		{
			return false;
		}
		if (index < 0 || index >= selectedKeys.Count)
		{
			return false;
		}
		return selectedKeys.Count >= 2;
	}

	public int SlotIndexAt(Vector2 screenPosition, Camera eventCamera)
	{
		for (int i = 0; i < orderTexts.Length; i++)
		{
			if (orderTexts[i] != null)
			{
				RectTransform rect = orderTexts[i].transform.parent as RectTransform;
				if (rect != null && RectTransformUtility.RectangleContainsScreenPoint(rect, screenPosition, eventCamera))
				{
					int num = selectedKeys.Count - 1;
					if (i >= num)
					{
						return num;
					}
					return i;
				}
			}
		}
		return -1;
	}

	public Text GetOrderLabel(int index)
	{
		if (index >= 0)
		{
			LocalizedText[] array = orderTexts;
			if (orderTexts != null)
			{
				if (index >= array.Length || !(array[index] != null))
				{
					goto IL_00ee;
				}
				LocalizedText[] array2 = orderTexts;
				if (orderTexts != null && (object)array2[index] != null)
				{
					return array2[index].GetComponent<Text>();
				}
			}
			// Recovered IL constructs a NullReferenceException and transfers control out
			// (implicit dereference null check); Cpp2IL mis-rendered the throw as a return.
			throw new NullReferenceException();
		}
		goto IL_00ee;
		IL_00ee:
		return null;
	}

	public void ShowDropTarget(int index)
	{
		SetHighlight(index, null);
	}

	public void MoveSelected(int from, int to)
	{
		if (from == to || from < 0 || to < 0)
		{
			return;
		}
		if (from >= selectedKeys.Count || to >= selectedKeys.Count)
		{
			return;
		}
		string item = selectedKeys[from];
		selectedKeys.RemoveAt(from);
		selectedKeys.Insert(to, item);
		for (int i = 0; i < selectedKeys.Count; i++)
		{
			if (orderTexts[i] != null)
			{
				orderTexts[i].SetKey("action_" + selectedKeys[i], "");
			}
		}
		RefreshJumpColors();
		UpdateButtonStates();
		RefreshRejectChance();
	}

	private void UpdateButtonStates()
	{
		if (reloadButton != null)
		{
			reloadButton.interactable = selectedKeys.Count > 0 && !MassageTutorial.IsGuiding;
		}
		if (confirmButton != null)
		{
			confirmButton.interactable = selectedKeys.Count >= 6;
		}
		if (ActionOrderManager.m_SelectionChanged != null)
		{
			ActionOrderManager.m_SelectionChanged();
		}
	}

	public ActionOrderManager()
	{
		orderTexts = new LocalizedText[6];
		orderBackgrounds = new Image[6];
		confirmDelay = 0.3f;
		actionCostSeconds = 40f;
		rejectWaitSecondsPerAction = 1.5f;
		// HYPOTHESIS(agent-29): the flattened ctor IL leaves Color temp local [3]
		// uninitialized, so the four Color field initializers are unrecoverable;
		// default (0,0,0,0) is the only IL-supported value.
		rejectHighlightColor = default;
		rejectChanceSafeColor = default;
		rejectChanceWarningThreshold = 40f;
		rejectChanceDangerThreshold = 70f;
		rejectChanceWarningColor = default;
		highlightFadeDuration = 0.25f;
		slotLevelFontSize = 20;
		slotLevelOffset = new Vector2(-10f, 0f);
		defaultHighlightColor = default;
		selectedKeys = new List<string>();
		backgroundFadeRoutines = new Coroutine[6];
		highlightedIndex = -1;
	}
}
