using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Spine;
using Spine.Unity;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using WRMY.Lobby;
using Debug = UnityEngine.Debug;
using Animation = Spine.Animation;
using AnimationState = Spine.AnimationState;

public class SleepCutController : MonoBehaviour
{
	[Serializable]
	public class SleepCutEntry
	{
		public BodyPoseController.PoseKind pose;

		public Button button;

		[Tooltip("Leave empty for poses without a sleep cut yet (button shows as disabled with hover tooltip)")]
		public GameObject cut;

		[Tooltip("Matches the 'cut' column of Resources/SleepCutActions.csv. Leave empty if this cut has no action list")]
		public string cutId;

		[Tooltip("Body cut: the pose's body SkeletonGraphic to zoom on track 1 (sleep/zoom_in, zoom_idle, zoom_out). Leave empty for normal cuts")]
		public SkeletonGraphic zoomBody;

		[Tooltip("Button label key in MassageTexts.csv. Empty = automatic by pose / cut (sleep_btn_neck, _face, _top, _bottom)")]
		public string labelKey;
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass122_0
	{
		public SleepCutController _003C_003E4__this;

		public SleepCutAction action;

		internal void _003CMakeItem_003Eb__0()
		{
			_003C_003E4__this.PlayAction(action);
		}

		internal void _003CMakeItem_003Eb__1()
		{
			_003C_003E4__this.PlayAction(action);
		}
	}

	[CompilerGenerated]
	private sealed class _003CCaughtRoutine_003Ed__115 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SleepCutController _003C_003E4__this;

		private MassageState _003Cstate_003E5__2;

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
		public _003CCaughtRoutine_003Ed__115(int _003C_003E1__state)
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
			//IL_01e0: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_037e: Expected I4, but got Obj
			//IL_0066: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			//IL_00f6: Expected Obj, but got I
			//IL_02b9: Expected F4, but got I
			//IL_02f4: Expected Obj, but got I
			//IL_0339: Expected Obj, but got I
			MonoBehaviour monoBehaviour = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj == 1)
					{
						_003C_003E1__state = -1;
						goto IL_00fb;
					}
					goto IL_015b;
				}
				_003C_003E1__state = -1;
				if (RageReaction.Instance == null)
				{
					if ((object)MassageGaugeUI.Instance != null)
					{
						MassageGaugeUI.Instance.IncrementRage();
					}
					if ((object)_003C_003E4__this != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+20]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+20]");
							((BodyPoseController)0).ShowCurrentTargets();
							goto IL_00fb;
						}
					}
				}
				else if ((object)RageReaction.Instance != null)
				{
					IEnumerator routine = RageReaction.Instance.Play("sleep", null, lockUI: true);
					if ((object)_003C_003E4__this != null)
					{
						Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
						_003C_003E2__current = coroutine;
						_003C_003E1__state = 2;
						return true;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				MassageStateManager massageStateManager = MassageStateManager.Instance;
				if ((object)MassageStateManager.Instance != null)
				{
					_003Cstate_003E5__2 = massageStateManager.State;
					if ((object)RageReaction.Instance != null)
					{
						RageReaction.Instance.SetUILocked(locked: true);
					}
					MassageState massageState = _003Cstate_003E5__2;
					if (_003Cstate_003E5__2 != null)
					{
						massageState.relaxation = 0f;
						MassageState massageState2 = _003Cstate_003E5__2;
						if (_003Cstate_003E5__2 != null)
						{
							massageState2.lastActionRejected = true;
							if ((object)_003C_003E4__this != null)
							{
								if ((object)MassageGaugeUI.Instance != null)
								{
									MassageGaugeUI massageGaugeUI = MassageGaugeUI.Instance;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+90]");
									massageGaugeUI.RefreshAll(immediate: false, 0f);
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+20]");
								if ((nint)0 != 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+20]");
									((BodyPoseController)0).ReleaseFace();
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+20]");
									if ((nint)0 != 0)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+20]");
										float seconds = ((BodyPoseController)0).HoldFace("WakeUp_Angry", once: true);
										WaitForSeconds waitForSeconds = new WaitForSeconds(seconds);
										_003C_003E2__current = waitForSeconds;
										_003C_003E1__state = 1;
										return true;
									}
								}
							}
						}
					}
				}
			}
			goto IL_0370;
			IL_0370:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_015b:
			return false;
			IL_00fb:
			if (_003Cstate_003E5__2 != null)
			{
				if (_003Cstate_003E5__2.IsSessionOver && (object)ActionOrderManager.Instance != null)
				{
					ActionOrderManager.Instance.EndSession(0f);
				}
				goto IL_015b;
			}
			goto IL_0370;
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
	private sealed class _003CFadeOutCut_003Ed__118 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SleepCutController _003C_003E4__this;

		public GameObject cut;

		private float _003Ct_003E5__2;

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
		public _003CFadeOutCut_003Ed__118(int _003C_003E1__state)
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
			//IL_022f: Expected I4, but got I8
			//IL_032c: Expected I4, but got Obj
			//IL_01ce: Unknown result type (might be due to invalid IL or missing references)
			//IL_01d3: Expected Obj, but got Unknown
			//IL_0124: Unknown result type (might be due to invalid IL or missing references)
			//IL_0129: Expected Obj, but got Unknown
			//IL_013a: Expected F4, but got Obj
			SleepCutController sleepCutController = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				sleepCutController.fadingCut = cut;
				Graphic[] componentsInChildren = cut.GetComponentsInChildren<Graphic>();
				sleepCutController.fadingGraphics = componentsInChildren;
				Graphic[] fadingGraphics = sleepCutController.fadingGraphics;
				float[] fadingAlphas = new float[fadingGraphics.Length];
				sleepCutController.fadingAlphas = fadingAlphas;
				object obj = null;
				object obj2 = null;
				object obj4 = default;
				while (true)
				{
					Graphic[] fadingGraphics2 = sleepCutController.fadingGraphics;
					if ((nint)obj2 < fadingGraphics2.Length)
					{
						float[] fadingAlphas2 = sleepCutController.fadingAlphas;
						if ((nint)obj < fadingGraphics2.Length)
						{
							Color color = fadingGraphics2[obj].color;
							if ((nint)obj < fadingAlphas2.Length)
							{
								object obj3 = obj + 1;
								fadingAlphas2[obj] = (float)obj4;
								obj = obj3;
								obj2 = obj3;
								continue;
							}
						}
						goto IL_031e;
					}
					SkeletonGraphic[] componentsInChildren2 = cut.GetComponentsInChildren<SkeletonGraphic>();
					object obj5 = null;
					object obj6 = null;
					while ((nint)obj5 < componentsInChildren2.Length)
					{
						if ((nint)obj6 < componentsInChildren2.Length)
						{
							SkeletonGraphic skeletonGraphic = componentsInChildren2[obj6];
							obj6++;
							skeletonGraphic.timeScale = 0f;
							obj5 = obj6;
							continue;
						}
						goto IL_031e;
					}
					break;
					IL_031e:
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
				_003Ct_003E5__2 = 0f;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_02e4;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
			}
			if (sleepCutController.caughtCutFadeDuration > _003Ct_003E5__2)
			{
				float num2 = _003Ct_003E5__2 / sleepCutController.caughtCutFadeDuration;
				float fadeAlpha = 1f - num2;
				sleepCutController.SetFadeAlpha(fadeAlpha);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			sleepCutController.StopFade();
			goto IL_02e4;
			IL_02e4:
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

	private const int IdleTrack = 0;

	private const string CutIdle = "Idle";

	private const int LoopTrack = 1;

	private const int BraTrack = 2;

	private const int ZoomTrack = 1;

	private const int StirTrack = 3;

	private const string ZoomIn = "sleep/zoom_in";

	private const string ZoomIdle = "sleep/zoom_idle";

	private const string ZoomOut = "sleep/zoom_out";

	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private TimeGaugeUI timeGaugeUI;

	[SerializeField]
	private SleepCutEntry[] entries;

	[Tooltip("Full-screen transparent button placed behind the cuts. Clicking outside the cut closes it")]
	[SerializeField]
	private Button closeBackdrop;

	[Header("Sleep Buttons")]
	[Tooltip("Pos X / Y of the first button inside the body mask area (anchor and pivot centered). (0, 0) = top-right corner automatically")]
	[SerializeField]
	private Vector2 buttonPosition;

	[SerializeField]
	private Vector2 buttonSize;

	[SerializeField]
	private float buttonSpacing;

	[SerializeField]
	private int buttonFontSize;

	[SerializeField]
	private float buttonHoverScale;

	[SerializeField]
	private Color buttonColor;

	[SerializeField]
	private Color buttonTextColor;

	private readonly Dictionary<Button, Text> buttonLabels;

	[Header("Time")]
	[Tooltip("Game seconds that pass per real second while a cut is open (2 = time runs twice as fast)")]
	[SerializeField]
	private float realtimeScale;

	[Header("Idle")]
	[Tooltip("Relaxation gained per real-time second while a cut is open and no sleep action is playing")]
	[SerializeField]
	private float idleRelaxationPerSecond;

	[Header("Caught")]
	[Tooltip("Seconds for relaxation to drain to 0 after she wakes up inside a sleep cut")]
	[SerializeField]
	private float caughtRelaxationDrainDuration;

	[Tooltip("Seconds the cut takes to fade out when she wakes up inside it")]
	[SerializeField]
	private float caughtCutFadeDuration;

	[Header("Sleep Action")]
	[Tooltip("Seconds to blend back to the default pose when a looping action is stopped")]
	[SerializeField]
	private float returnToSetupMix;

	[Tooltip("Seconds of holding a looping action to reach full intensity")]
	[SerializeField]
	private float holdRampSeconds;

	[Tooltip("Relaxation / arousal per second multiplier at full intensity")]
	[SerializeField]
	private float holdMaxMultiplier;

	[Header("Stir")]
	[Tooltip("She only stirs while sleep is this shallow or lighter (relaxation 100~200)")]
	[SerializeField]
	private float stirMaxRelaxation;

	[Tooltip("Seconds of continuing after her 'Nngh...!?' before she wakes up")]
	[SerializeField]
	private float stirWakeAfter;

	[Tooltip("Seconds of continuous acting before she stirs (random in this range). Stronger acting fills it faster")]
	[SerializeField]
	private Vector2 stirInterval;

	[Tooltip("Acting seconds drained per second while not acting")]
	[SerializeField]
	private float stirDecay;

	[Tooltip("Seconds one stir lasts")]
	[SerializeField]
	private float stirDuration;

	[Tooltip("Seconds after a stir starts before acting / moving the peek bar is punished")]
	[SerializeField]
	private float stirReactionWindow;

	[Tooltip("Peek bar safe speed multiplier during 'Mmh...' (lower = more sensitive)")]
	[SerializeField]
	private float stirSafeSpeedScale;

	[Tooltip("Peek bar safe speed multiplier during 'Nngh...!?'")]
	[SerializeField]
	private float stirDangerSafeSpeedScale;

	[Tooltip("Seconds of staying still during 'Nngh...!?' to calm back down to 'Mmh...'")]
	[SerializeField]
	private float stirCalmDown;

	[Tooltip("Looping action relaxation multiplier while acting through a stir (after the reaction window)")]
	[SerializeField]
	private float stirActionMultiplier;

	[Tooltip("Optional animation on the cut / zoomed body Spine, played once on track 3")]
	[SerializeField]
	private string stirAnimation;

	[SerializeField]
	private int stirTextSize;

	[Tooltip("Stir text color while she notices you keep going")]
	[SerializeField]
	private Color stirDangerColor;

	[SerializeField]
	private Vector2 stirTextOffset;

	[Header("Stir Jolt")]
	[Tooltip("Jolt distance in pixels when 'Mmh...' appears (0 = off). Not used on zoomed body cuts")]
	[SerializeField]
	private float stirJoltDistance;

	[Tooltip("Seconds the jolt takes to settle back")]
	[SerializeField]
	private float stirJoltDuration;

	[Header("Heartbeat")]
	[SerializeField]
	private AudioClip heartbeatClip;

	[Tooltip("Seconds in the clip where one beat (lub-dub) starts / ends")]
	[SerializeField]
	private float heartbeatBeatStart;

	[SerializeField]
	private float heartbeatBeatEnd;

	[Tooltip("Beats per minute when the danger just starts / at 'Nngh...!?'")]
	[SerializeField]
	private Vector2 heartbeatBpm;

	[Tooltip("Volume at full danger (times the SE volume setting)")]
	[SerializeField]
	private float heartbeatVolume;

	[Tooltip("Danger level (0-1) while 'Mmh...' shows. Before that it follows how close she is to stirring, up to Charge Danger")]
	[SerializeField]
	private float heartbeatStirDanger;

	[SerializeField]
	private float heartbeatChargeDanger;

	private SleepCutEntry openEntry;

	private SleepCutAction loopingAction;

	private TrackEntry loopEntry;

	private SleepCutAction holdingAction;

	private TrackEntry holdEntry;

	private TrackEntry braEntry;

	private bool braEntryPulls;

	private bool cutBraPulled;

	private Coroutine fadeRoutine;

	private GameObject fadingCut;

	private Graphic[] fadingGraphics;

	private float[] fadingAlphas;

	private float holdTime;

	private float stirCharge;

	private float stirThreshold;

	private float stirElapsed;

	private float stirDangerTime;

	private Text stirText;

	private bool stirDangerShown;

	private float stirCalmTime;

	private RectTransform joltTarget;

	private Vector2 joltBasePosition;

	private float joltLeft;

	private Vector2 joltDirection;

	private AudioClip heartbeatBeat;

	private readonly AudioSource[] heartbeatSources;

	private int heartbeatNextSource;

	private double heartbeatNextTime;

	private float heartbeatLevel;

	private bool buttonsHidden;

	public static SleepCutController Instance { get; private set; }

	public bool IsOpen
	{
		get
		{
			bool flag = (nint)openEntry < 0;
			bool flag2 = openEntry == null;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			return flag4 & flag3;
		}
	}

	private bool IsAnimating
	{
		get
		{
			if (loopEntry == null && braEntry == null)
			{
				bool flag = (nint)holdEntry < 0;
				bool flag2 = holdEntry == null;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
			return true;
		}
	}

	private bool IsActionPlaying
	{
		get
		{
			if (loopEntry == null && braEntry == null && (nint)holdEntry <= 0)
			{
				bool flag = (nint)holdingAction < 0;
				bool flag2 = holdingAction == null;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
			return true;
		}
	}

	public bool IsStirAlert
	{
		get
		{
			bool flag = stirElapsed < stirReactionWindow;
			return !flag;
		}
	}

	public bool IsStirring
	{
		get
		{
			bool flag = stirElapsed < 0f;
			return !flag;
		}
	}

	public bool IsStirDanger => stirDangerShown;

	public float StirSafeSpeedScale
	{
		get
		{
			if (stirDangerShown)
			{
				return stirDangerSafeSpeedScale;
			}
			if (!(stirElapsed < 0f))
			{
				return stirSafeSpeedScale;
			}
			return 1f;
		}
	}

	private unsafe void StyleButton(SleepCutEntry entry)
	{
		//IL_00e1: Expected I, but got Obj
		//IL_0919: Expected I, but got Obj
		//IL_0110: Expected I, but got Obj
		//IL_0229: Expected VT, but got F4
		//IL_0236: Expected VT, but got F4
		//IL_0248: Expected VT, but got F4
		//IL_0255: Expected VT, but got F4
		//IL_014c: Expected I, but got Obj
		//IL_093e: Expected F4, but got VT
		//IL_094b: Expected VT, but got Ref
		//IL_019d: Expected I, but got Obj
		//IL_0286: Expected F4, but got VT
		//IL_0331: Expected F4, but got I
		//IL_0341: Expected F4, but got I
		//IL_0353: Expected VT, but got Ref
		//IL_02c8: Expected Obj, but got I4
		//IL_02d2: Expected I, but got Obj
		//IL_01e0: Expected Obj, but got I4
		//IL_02f5: Expected VT, but got Ref
		//IL_030d: Expected F4, but got VT
		//IL_0316: Expected Obj, but got I4
		//IL_0987: Expected I, but got Obj
		//IL_03de: Expected I, but got Obj
		//IL_046d: Expected I, but got Obj
		//IL_0414: Expected Obj, but got I
		//IL_04cd: Expected VT, but got Obj
		//IL_0523: Expected I, but got Obj
		//IL_0539: Expected I, but got Obj
		//IL_054e: Expected Obj, but got I
		//IL_0585: Expected Obj, but got I
		//IL_05f2: Expected VT, but got Obj
		//IL_060f: Expected I, but got Obj
		//IL_0625: Expected I, but got Obj
		//IL_0635: Expected Obj, but got I
		//IL_064a: Expected Obj, but got I
		//IL_06ff: Expected Obj, but got I4
		//IL_0710: Expected I, but got Obj
		//IL_074b: Expected Obj, but got I4
		//IL_0761: Expected I, but got Obj
		//IL_0a00: Expected Obj, but got I4
		//IL_0a0e: Expected I, but got Obj
		//IL_0a16: Expected I, but got Obj
		//IL_0a31: Expected VT, but got F4
		//IL_0a43: Expected VT, but got F4
		//IL_0a56: Expected I, but got Obj
		//IL_0a76: Expected F4, but got I
		//IL_0a83: Expected VT, but got F4
		//IL_0a90: Expected VT, but got F4
		//IL_07ea: Expected Obj, but got I4
		//IL_07f0: Expected Obj, but got I
		//IL_07f5: Expected I, but got Obj
		//IL_0822: Expected I, but got Obj
		//IL_082c: Expected F4, but got VT
		//IL_083c: Expected Obj, but got I
		//IL_0849: Expected VT, but got Ref
		//IL_0864: Expected I, but got Obj
		SleepCutEntry sleepCutEntry = default;
		bool flag = sleepCutEntry == null;
		SleepCutController sleepCutController = this;
		Transform transform2;
		object obj;
		nint num2;
		IndexOutOfRangeException ex;
		if (!flag)
		{
			bool flag2 = (object)sleepCutEntry.button == null;
			sleepCutController = this;
			if (!flag2)
			{
				RectMask2D componentInParent = sleepCutEntry.button.GetComponentInParent<RectMask2D>(includeInactive: true);
				Transform transform = sleepCutEntry.button.transform;
				bool flag3 = (object)transform == null;
				transform2 = null;
				if (!flag3)
				{
					bool flag4 = (object)transform.GetType() != typeof(RectTransform);
					transform2 = null;
					if (!flag4)
					{
						transform2 = transform;
					}
					bool flag5 = (object)transform2 == null;
					nint num = (nint)typeof(RectTransform);
					num2 = 0;
					ex = (IndexOutOfRangeException)(object)transform;
					if (flag5)
					{
						goto IL_0aa2;
					}
				}
				bool flag6 = componentInParent != null;
				bool flag7 = !flag6;
				sleepCutEntry = null;
				num2 = unchecked((nint)null);
				sleepCutController = (SleepCutController)(object)componentInParent;
				if (flag7)
				{
					goto IL_01e5;
				}
				bool flag8 = (object)transform2 == null;
				sleepCutEntry = null;
				num2 = unchecked((nint)null);
				sleepCutController = (SleepCutController)(object)componentInParent;
				if (!flag8)
				{
					Transform parent = transform2.parent;
					bool flag9 = (object)componentInParent == null;
					sleepCutEntry = null;
					num2 = unchecked((nint)null);
					sleepCutController = (SleepCutController)(object)transform2;
					if (!flag9)
					{
						Transform transform3 = componentInParent.transform;
						bool flag10 = parent != transform3;
						bool flag11 = !flag10;
						sleepCutEntry = (SleepCutEntry)(object)transform3;
						num2 = unchecked((nint)null);
						sleepCutController = (SleepCutController)(object)parent;
						if (flag11)
						{
							goto IL_01e5;
						}
						Transform parent2 = componentInParent.transform;
						transform2.SetParent(parent2, worldPositionStays: false);
						obj = 0;
						goto IL_021c;
					}
				}
			}
		}
		goto IL_08ce;
		IL_08ce:
		throw new NullReferenceException();
		IL_021c:
		float num3 = default;
		((RectTransform)transform2).pivot = (Vector2)num3;
		((RectTransform)transform2).anchorMax = (Vector2)num3;
		((RectTransform)transform2).anchorMin = (Vector2)num3;
		((RectTransform)transform2).sizeDelta = (Vector2)num3;
		float num4 = (float)Vector3.one;
		float num5 = default;
		transform2.localScale = (Vector3)(&num5);
		transform2.SetAsLastSibling();
		Image component = sleepCutEntry.button.GetComponent<Image>();
		bool flag12 = component != null;
		bool flag13 = !flag12;
		num5 = (float)Vector3.one;
		object obj2 = default;
		float num6;
		if (!flag13)
		{
			RoundedSprite.Apply(component, 20f);
			bool flag14 = (object)component == null;
			num6 = 20f;
			obj2 = 0;
			sleepCutEntry = null;
			num2 = unchecked((nint)null);
			sleepCutController = (SleepCutController)(object)component;
			if (flag14)
			{
				goto IL_08ce;
			}
			component.color = (Color)(&num5);
			component.preserveAspect = false;
			num5 = (float)buttonColor;
			obj = 0;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		num6 = 0f;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45790]");
		num4 = 0f;
		object obj3 = default;
		sleepCutEntry.button.colors = (ColorBlock)(&obj3);
		ButtonHoverScale component2 = sleepCutEntry.button.GetComponent<ButtonHoverScale>();
		bool flag15 = component2 == null;
		bool flag16 = !flag15;
		ButtonHoverScale buttonHoverScale = component2;
		sleepCutEntry = null;
		sleepCutController = (SleepCutController)(object)component2;
		if (!flag16)
		{
			GameObject gameObject = sleepCutEntry.button.gameObject;
			bool flag17 = (object)gameObject == null;
			obj2 = obj;
			sleepCutEntry = null;
			num2 = unchecked((nint)null);
			sleepCutController = (SleepCutController)(object)sleepCutEntry.button;
			if (flag17)
			{
				goto IL_08ce;
			}
			ButtonHoverScale buttonHoverScale2 = gameObject.AddComponent<ButtonHoverScale>();
			buttonHoverScale = buttonHoverScale2;
			sleepCutEntry = (SleepCutEntry)0;
			sleepCutController = (SleepCutController)(object)gameObject;
		}
		bool flag18 = (object)buttonHoverScale == null;
		obj2 = obj;
		num2 = unchecked((nint)null);
		if (!flag18)
		{
			buttonHoverScale.selectable = sleepCutEntry.button;
			buttonHoverScale.hoverScale = this.buttonHoverScale;
			bool flag19 = buttonLabels == null;
			obj2 = obj;
			sleepCutEntry = (SleepCutEntry)(object)sleepCutEntry.button;
			num2 = unchecked((nint)null);
			sleepCutController = (SleepCutController)(object)buttonLabels;
			if (!flag19)
			{
				if (buttonLabels.ContainsKey(sleepCutEntry.button))
				{
					return;
				}
				Type[] array = new Type[2];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag20 = array == null;
				obj2 = obj;
				sleepCutEntry = null;
				num2 = 0;
				sleepCutController = (SleepCutController)(object)typeof(RectTransform);
				if (!flag20)
				{
					bool flag21 = (object)typeFromHandle == null;
					nint num = unchecked((nint)null);
					if (!flag21)
					{
						nint num7 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1095 @ rdx_v55 (Il2CppClass<System.Type[]>)+40]");
						bool flag22 = ((Dictionary<Button, Text>)(object)typeFromHandle).ContainsKey((Button)0);
						bool flag23 = !flag22;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1095 @ rdx_v55 (Il2CppClass<System.Type[]>)+40]");
						num = 0;
						obj2 = obj;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1095 @ rdx_v55 (Il2CppClass<System.Type[]>)+40]");
						sleepCutEntry = (SleepCutEntry)0;
						num2 = 0;
						sleepCutController = (SleepCutController)(object)typeFromHandle;
						if (flag23)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Dictionary<Button, Text> dictionary = default;
							throw dictionary;
						}
					}
					bool flag24 = array.Length <= 0;
					obj2 = obj;
					num2 = 0;
					if (!flag24)
					{
						array[0] = typeFromHandle;
						Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
						bool flag25 = (object)typeFromHandle2 == null;
						num = unchecked((nint)null);
						if (!flag25)
						{
							nint num8 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1123 @ rdx_v53 (Il2CppClass<System.Type[]>)+40]");
							Button button = (Button)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1123 @ rdx_v53 (Il2CppClass<System.Type[]>)+40]");
							bool flag26 = ((Dictionary<Button, Text>)(object)typeFromHandle2).ContainsKey((Button)0);
							bool flag27 = !flag26;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1123 @ rdx_v53 (Il2CppClass<System.Type[]>)+40]");
							num = 0;
							obj2 = obj;
							num2 = 0;
							Dictionary<Button, Text> dictionary2 = (Dictionary<Button, Text>)(object)typeFromHandle2;
							if (flag27)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								object obj4 = default;
								throw obj4;
							}
						}
						bool flag28 = array.Length <= 1;
						obj2 = obj;
						num2 = 0;
						if (!flag28)
						{
							array[1] = typeFromHandle2;
							GameObject gameObject2 = new GameObject("Label", array);
							bool flag29 = (object)gameObject2 == null;
							obj2 = 0;
							sleepCutEntry = (SleepCutEntry)(object)"Label";
							num2 = (nint)array;
							sleepCutController = (SleepCutController)(object)gameObject2;
							if (!flag29)
							{
								Transform transform4 = gameObject2.transform;
								bool flag30 = (object)transform4 == null;
								obj2 = 0;
								sleepCutEntry = (SleepCutEntry)(object)typeof(RectTransform);
								num2 = (nint)array;
								sleepCutController = (SleepCutController)(object)gameObject2;
								if (!flag30)
								{
									bool flag31 = (object)transform4.GetType() != typeof(RectTransform);
									Transform transform5 = null;
									if (!flag31)
									{
										transform5 = transform4;
									}
									bool flag32 = (object)transform5 == null;
									obj2 = 0;
									num = (nint)typeof(RectTransform);
									num2 = (nint)array;
									if (flag32)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
										goto IL_09b7;
									}
									transform5.SetParent(transform2, worldPositionStays: false);
									((RectTransform)transform5).anchorMin = (Vector2)num3;
									((RectTransform)transform5).anchorMax = (Vector2)num3;
									nint num9 = (nint)typeof(Vector2);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1225 @ rax_v64 (Il2CppClass<UnityEngine.Vector2>)+B8]");
									nint num10 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1226 @ rdx_v44 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
									num6 = 0f;
									((RectTransform)transform5).offsetMax = (Vector2)num3;
									((RectTransform)transform5).offsetMin = (Vector2)num3;
									Text component3 = gameObject2.GetComponent<Text>();
									bool flag33 = (object)component3 == null;
									num4 = num3;
									obj2 = 0;
									sleepCutEntry = (SleepCutEntry)0;
									num2 = unchecked((nint)null);
									sleepCutController = (SleepCutController)(object)gameObject2;
									if (!flag33)
									{
										component3.fontSize = buttonFontSize;
										nint num11 = (nint)component3;
										num4 = (float)buttonTextColor;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1236 @ r8_v28 (Il2CppClass<UnityEngine.UI.Text>)+2A8]");
										obj2 = 0;
										component3.color = (Color)(&num5);
										component3.alignment = TextAnchor.MiddleCenter;
										nint num12 = (nint)component3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1244 @ r8_v31 (Il2CppClass<UnityEngine.UI.Text>)+2D0]");
										num2 = 0;
										component3.raycastTarget = false;
										bool flag34 = buttonLabels == null;
										sleepCutEntry = null;
										sleepCutController = (SleepCutController)(object)buttonLabels;
										if (!flag34)
										{
											((Dictionary<object, object>)(object)buttonLabels)[(object)sleepCutEntry.button] = component3;
											return;
										}
									}
								}
							}
							goto IL_08ce;
						}
					}
					goto IL_09b7;
				}
			}
		}
		goto IL_08ce;
		IL_0aa2:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		return;
		IL_09b7:
		ex = new IndexOutOfRangeException();
		goto IL_0aa2;
		IL_01e5:
		bool flag35 = (object)transform2 == null;
		obj = obj2;
		num6 = 0.5f;
		num4 = 0.5f;
		if (!flag35)
		{
			goto IL_021c;
		}
		goto IL_08ce;
	}

	private static string LabelKey(SleepCutEntry entry)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7437]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (entry != null)
		{
			if (string.IsNullOrEmpty(entry.labelKey))
			{
				if (entry.pose == BodyPoseController.PoseKind.Pose1)
				{
					return "sleep_btn_neck";
				}
				if (entry.pose == BodyPoseController.PoseKind.Pose2_1)
				{
					bool flag = entry.cutId == "2-1_Face";
					bool flag2 = !flag;
					string result = "sleep_btn_top";
					if (!flag2)
					{
						result = "sleep_btn_face";
					}
					return result;
				}
				return "sleep_btn_bottom";
			}
			return entry.labelKey;
		}
		return (string)(object)new NullReferenceException();
	}

	private void RefreshButtonLabels()
	{
		//IL_0146: Unknown result type (might be due to invalid IL or missing references)
		//IL_014b: Expected Obj, but got Unknown
		//IL_0128: Expected I, but got Obj
		Font currentFont = LanguageManager.GetCurrentFont();
		SleepCutEntry[] array = entries;
		object obj = null;
		object value = null;
		object obj2 = null;
		while ((nint)obj2 < array.Length)
		{
			SleepCutEntry sleepCutEntry = array[obj];
			if (sleepCutEntry.button != null && ((Dictionary<object, object>)(object)buttonLabels).TryGetValue((object)sleepCutEntry.button, out value))
			{
				Font font = ((!(currentFont != null)) ? Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf") : currentFont);
				((Text)value).font = font;
				string key = LabelKey(sleepCutEntry);
				string text = LanguageManager.GetText(key);
				nint num = (nint)value;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v344 @ r8_v7 (Il2CppClass<System.Object>)+5E8] (should have been resolved before IL gen)");
			}
			obj++;
			obj2 = obj;
		}
	}

	private void LayoutButtons(List<Button> visible)
	{
		//IL_01b4: Expected I, but got Obj
		//IL_01d4: Expected Obj, but got VT
		//IL_01f1: Expected Obj, but got I
		//IL_0253: Expected I4, but got Obj
		//IL_0178: Expected I4, but got Obj
		int num = 0;
		int num2 = 0;
		Transform transform;
		Vector2 anchoredPosition = default;
		while (true)
		{
			if (num2 >= visible._size)
			{
				return;
			}
			Button button = visible[num];
			transform = button.transform;
			bool flag = (object)transform == null;
			Transform transform2 = null;
			if (!flag)
			{
				bool flag2 = (object)transform.GetType() != typeof(RectTransform);
				transform2 = null;
				if (!flag2)
				{
					transform2 = transform;
				}
				if ((object)transform2 == null)
				{
					break;
				}
			}
			nint num3 = (nint)typeof(Vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v127 @ rax_v9 (Il2CppClass<UnityEngine.Vector2>)+B8]");
			nint num4 = 0;
			object obj = buttonPosition - Vector2.zero;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (SleepCutController)+44]");
			nint num5 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v132 @ rcx_v7 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
			object obj2 = num5 - 0;
			object obj3 = obj2 * obj2;
			object obj4 = obj * obj;
			float num6 = (float)obj3 + (float)obj4;
			bool flag3 = !(9.9999994E-11f > num6);
			RectTransform rectTransform = (RectTransform)(object)typeof(RectTransform);
			if (!flag3)
			{
				Transform parent = transform2.parent;
				bool flag4 = (object)parent == null;
				rectTransform = null;
				if (!flag4)
				{
					bool flag5 = (object)parent.GetType() != typeof(RectTransform);
					Transform transform3 = null;
					if (!flag5)
					{
						transform3 = parent;
					}
					bool flag6 = (object)transform3 == null;
					rectTransform = null;
					if (!flag6)
					{
						Rect rect = ((RectTransform)transform3).rect;
						Rect rect2 = ((RectTransform)transform3).rect;
						rectTransform = (RectTransform)transform3;
					}
				}
			}
			Button button2 = ((List<Button>)null)[(int)rectTransform];
			((RectTransform)transform2).anchoredPosition = anchoredPosition;
			num++;
			num2 = num;
		}
		Button button3 = ((List<Button>)(object)transform)[(int)typeof(RectTransform)];
		throw new NullReferenceException();
	}

	private void Awake()
	{
		//IL_02ef: Expected Obj, but got I4
		//IL_02f8: Expected Obj, but got I4
		//IL_01e2: Unknown result type (might be due to invalid IL or missing references)
		//IL_01e7: Expected Obj, but got Unknown
		Instance = this;
		SleepCutEntry[] array = entries;
		object obj = 0;
		object obj2 = 0;
		while ((nint)obj2 < array.Length)
		{
			SleepCutEntry captured = array[obj];
			SleepCutEntry sleepCutEntry = captured;
			if (sleepCutEntry.button != null)
			{
				SleepCutEntry sleepCutEntry2 = captured;
				if (sleepCutEntry2.cut != null)
				{
					SleepCutEntry sleepCutEntry3 = captured;
					Button button = sleepCutEntry3.button;
					UnityAction call = () =>
					{
						Open(captured);
					};
					button.onClick.AddListener(call);
				}
			}
			SleepCutEntry sleepCutEntry4 = captured;
			if (sleepCutEntry4.button != null)
			{
				StyleButton(captured);
			}
			SleepCutEntry sleepCutEntry5 = captured;
			if (sleepCutEntry5.cut != null)
			{
				SleepCutEntry sleepCutEntry6 = captured;
				sleepCutEntry6.cut.SetActive(value: false);
			}
			obj++;
			obj2 = obj;
		}
		if (closeBackdrop != null)
		{
			Button button2 = closeBackdrop;
			UnityAction call2 = () =>
			{
				Close(restoreTargets: true);
			};
			button2.onClick.AddListener(call2);
			GameObject gameObject = closeBackdrop.gameObject;
			gameObject.SetActive(value: false);
		}
		RefreshButtonLabels();
		Action value = RefreshButtonLabels;
		LanguageManager.OnLanguageChanged += value;
	}

	private void OnDestroy()
	{
		Action value = RefreshButtonLabels;
		LanguageManager.OnLanguageChanged -= value;
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void Start()
	{
		Refresh();
	}

	private void Update()
	{
		//IL_0167: Expected Obj, but got I4
		//IL_0193: Expected Obj, but got I4
		//IL_022f: Expected F4, but got I4
		//IL_020b: Expected F4, but got I4
		//IL_04f4: Expected F4, but got I4
		//IL_024c: Expected Obj, but got I4
		//IL_0353: Expected Obj, but got I4
		//IL_039f: Expected Obj, but got I4
		//IL_03c8: Expected Obj, but got I4
		if (openEntry == null)
		{
			return;
		}
		if (timeGaugeUI != null)
		{
			float deltaTime = Time.deltaTime;
			float num = deltaTime * realtimeScale;
			float minutes = num / 60f;
			timeGaugeUI.Consume(minutes);
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		float deltaTime2 = Time.deltaTime;
		float num2 = deltaTime2 * realtimeScale;
		float num3 = num2 / 60f;
		float otherMinutes = num3 + massageState.otherMinutes;
		massageState.otherMinutes = otherMinutes;
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		if (!massageStateManager2.State.IsTimeUp)
		{
			if (fadeRoutine == null && UpdateStir())
			{
				return;
			}
			bool flag = joltTarget != null;
			object obj = 0;
			if (flag)
			{
				bool flag2 = !(0f < joltLeft);
				obj = 0;
				if (!flag2)
				{
					float num6;
					if (stirJoltDuration > 0f)
					{
						float deltaTime3 = Time.deltaTime;
						float num4 = deltaTime3 / stirJoltDuration;
						float num5 = joltLeft - num4;
						bool flag3 = !(0f < num5);
						num6 = 0f;
						if (!flag3)
						{
							num6 = num5;
						}
					}
					else
					{
						num6 = 0f;
					}
					joltLeft = num6;
					float num7 = num6 * stirJoltDistance;
					float num8 = num7 * num6;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (SleepCutController)+1C0]");
					float num9 = 0f * num8;
					float num10 = num9;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (SleepCutController)+1B4]");
					float num11 = num10 + 0f;
					Vector2 anchoredPosition = default;
					joltTarget.anchoredPosition = anchoredPosition;
					obj = 0;
				}
			}
			UpdateHeartbeat();
			if (loopingAction == null)
			{
				if (loopEntry != null || braEntry != null || (nint)holdEntry > 0 || (nint)holdingAction > 0 || !(idleRelaxationPerSecond > 0f))
				{
					return;
				}
				SleepCutEntry sleepCutEntry = openEntry;
				bool flag4 = openEntry == null;
				UnityEngine.Object obj2 = null;
				if (!flag4)
				{
					bool flag5 = sleepCutEntry.cut != null;
					obj2 = null;
					obj = 0;
					if (flag5)
					{
						BraPeekSlider componentInChildren = sleepCutEntry.cut.GetComponentInChildren<BraPeekSlider>();
						bool flag6 = componentInChildren != null;
						bool flag7 = !flag6;
						obj2 = null;
						obj = 0;
						if (!flag7)
						{
							bool flag8 = componentInChildren.isActiveAndEnabled;
							obj2 = null;
							obj = 0;
							if (flag8)
							{
								return;
							}
						}
					}
				}
				float deltaTime4 = Time.deltaTime;
				float num12 = deltaTime4 * idleRelaxationPerSecond;
				float num13 = num12 + massageState2.relaxation;
				bool flag9 = !(200f > num13);
				float relaxation = 200f;
				if (!flag9)
				{
					relaxation = num13;
				}
				massageState2.relaxation = relaxation;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502710");
				MassageGaugeUI massageGaugeUI = default;
				massageGaugeUI?.RefreshAll(immediate: true);
				return;
			}
			float deltaTime5 = Time.deltaTime;
			float num14 = (holdTime = deltaTime5 + holdTime);
			float num15 = ((!(holdRampSeconds > 0f)) ? 1f : (num14 / holdRampSeconds));
			bool flag10 = massageState2.relaxation < 100f;
			bool flag11 = !flag10;
			if (!(0f > num15))
			{
				if (num15 > 1f)
				{
					num15 = 1f;
				}
			}
			else
			{
				num15 = 0f;
			}
			SleepCutAction sleepCutAction = loopingAction;
			float num16 = holdMaxMultiplier - 1f;
			float num17 = num16 * num15;
			float num18 = num17 + 1f;
			float num19 = ((stirElapsed < stirReactionWindow) ? 1f : stirActionMultiplier);
			float deltaTime6 = Time.deltaTime;
			SleepCutAction sleepCutAction2 = loopingAction;
			float deltaTime7 = Time.deltaTime;
			float num20 = num17 + 1f;
			float num21 = sleepCutAction2.arousal * num18;
			float arousalDelta = num21 * deltaTime7;
			float num22 = num20 * sleepCutAction.relaxation;
			float num23 = num22 * num19;
			float relaxationDelta = num23 * deltaTime6;
			float duration = default;
			ApplyEffect(relaxationDelta, arousalDelta, immediate: true, duration);
			if (flag11 && 100f > massageState2.relaxation)
			{
				Refresh();
			}
		}
		else
		{
			Close(restoreTargets: false);
			if ((object)ActionOrderManager.Instance != null)
			{
				ActionOrderManager.Instance.EndSession(0f);
			}
		}
	}

	public void SetButtonsHidden(bool hidden)
	{
		buttonsHidden = hidden;
		Refresh(restoreTargets: false);
	}

	public void Refresh(bool restoreTargets = true)
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		bool flag = massageState.relaxation < 100f;
		bool flag2 = !flag;
		bool flag3;
		if (!(ActionOrderManager.Instance != null))
		{
			flag3 = false;
		}
		else
		{
			ActionOrderManager actionOrderManager = ActionOrderManager.Instance;
			flag3 = actionOrderManager.IsConfirming;
		}
		bool flag6;
		bool flag7;
		bool flag8;
		if (flag2 && !flag3 && !buttonsHidden)
		{
			bool flag4 = this.bodyPoseController != null;
			bool flag5 = !flag4;
			flag6 = flag4;
			flag7 = flag4;
			if (!flag5)
			{
				BodyPoseController bodyPoseController = this.bodyPoseController;
				flag8 = (byte)bodyPoseController.CurrentPoseKind != 0;
				flag6 = flag4;
				flag7 = flag4;
				goto IL_0484;
			}
		}
		else
		{
			flag6 = false;
			flag7 = false;
		}
		flag8 = false;
		goto IL_0484;
		IL_0484:
		SleepCutEntry[] array = entries;
		bool flag9 = false;
		bool flag10 = false;
		while ((flag10 ? 1 : 0) < array.Length)
		{
			SleepCutEntry sleepCutEntry = array[flag9 ? 1u : 0u];
			if (sleepCutEntry.button != null)
			{
				GameObject gameObject = sleepCutEntry.button.gameObject;
				gameObject.SetActive(value: false);
			}
			flag9 = (byte)((flag9 ? 1u : 0u) + 1u) != 0;
			flag10 = flag9;
		}
		List<Button> list = new List<Button>();
		SleepCutEntry[] array2 = entries;
		bool flag11 = false;
		bool flag12 = false;
		while ((flag12 ? 1 : 0) < array2.Length)
		{
			SleepCutEntry sleepCutEntry2 = array2[flag11 ? 1u : 0u];
			if (flag7 && sleepCutEntry2.pose == (flag8 ? BodyPoseController.PoseKind.Pose2_1 : BodyPoseController.PoseKind.Pose1) && sleepCutEntry2.button != null)
			{
				GameObject gameObject2 = sleepCutEntry2.button.gameObject;
				gameObject2.SetActive(value: true);
				bool interactable = sleepCutEntry2.cut != null;
				sleepCutEntry2.button.interactable = interactable;
				if (!((List<object>)(object)list).Contains((object)sleepCutEntry2.button))
				{
					list.Add(sleepCutEntry2.button);
				}
				flag7 = flag6;
			}
			flag11 = (byte)((flag11 ? 1u : 0u) + 1u) != 0;
			flag12 = flag11;
		}
		LayoutButtons(list);
		if (openEntry == null)
		{
			return;
		}
		if (flag7)
		{
			SleepCutEntry sleepCutEntry3 = openEntry;
			if (sleepCutEntry3.pose == (flag8 ? BodyPoseController.PoseKind.Pose2_1 : BodyPoseController.PoseKind.Pose1))
			{
				return;
			}
		}
		if (flag2)
		{
			bool flag13 = !restoreTargets;
			bool restoreTargets2 = false;
			if (!flag13)
			{
				bool flag14 = !flag3;
				restoreTargets2 = flag14;
			}
			Close(restoreTargets2);
		}
		else
		{
			Close(restoreTargets: false, fade: true);
			_003CCaughtRoutine_003Ed__115 obj = new _003CCaughtRoutine_003Ed__115(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	private unsafe bool UpdateStir()
	{
		//IL_08b9: Expected I4, but got Obj
		//IL_080b: Expected F4, but got I4
		//IL_0885: Expected F4, but got I4
		//IL_0166: Expected F4, but got I4
		//IL_0281: Expected F4, but got I4
		//IL_02b3: Expected F4, but got I
		//IL_02dd: Expected F4, but got I
		//IL_07fd: Expected F4, but got I4
		//IL_09b9: Expected Obj, but got I4
		//IL_04a8: Expected VT, but got Ref
		//IL_0545: Invalid comparison between F4 and I
		//IL_03bb: Expected VT, but got Ref
		//IL_056c: Expected F4, but got I
		float num2;
		float num8;
		if (!(0f > stirElapsed))
		{
			float deltaTime = Time.deltaTime;
			SleepCutEntry sleepCutEntry = openEntry;
			float num = deltaTime + stirElapsed;
			stirElapsed = num;
			if (openEntry != null)
			{
				UnityEngine.Object obj;
				if (sleepCutEntry.cut != null)
				{
					SleepCutEntry sleepCutEntry2 = openEntry;
					if (openEntry == null || (object)sleepCutEntry2.cut == null)
					{
						goto IL_08ab;
					}
					BraPeekSlider componentInChildren = sleepCutEntry2.cut.GetComponentInChildren<BraPeekSlider>();
					obj = componentInChildren;
				}
				else
				{
					obj = null;
				}
				if (!(stirElapsed < stirReactionWindow) && (loopEntry != null || braEntry != null || (nint)holdEntry > 0))
				{
					num2 = 1f;
					goto IL_0959;
				}
				float num3;
				if (!(obj != null))
				{
					num3 = 0f;
				}
				else
				{
					if ((object)obj == null)
					{
						goto IL_08ab;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v181 @ rsi_v5 (UnityEngine.Object)+D0]");
					num3 = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v181 @ rsi_v5 (UnityEngine.Object)+D0]");
					bool flag = (nint)0 != 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v181 @ rsi_v5 (UnityEngine.Object)+D0]");
					num2 = 0f;
					if (flag)
					{
						goto IL_0959;
					}
				}
				bool flag2 = !stirDangerShown;
				num2 = num3;
				if (!flag2)
				{
					float deltaTime2 = Time.deltaTime;
					bool flag3 = (stirCalmTime = deltaTime2 + stirCalmTime) < stirCalmDown;
					num2 = num3;
					if (!flag3)
					{
						stirDangerShown = false;
						stirDangerTime = 0f;
						float num4 = stirElapsed;
						if (stirElapsed > stirReactionWindow)
						{
							num4 = stirReactionWindow;
						}
						stirElapsed = num4;
						num2 = num3;
					}
				}
				goto IL_08f9;
			}
		}
		else
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager.State;
				if (massageStateManager.State != null)
				{
					if (stirMaxRelaxation < massageState.relaxation)
					{
						goto IL_0802;
					}
					if (loopingAction != null)
					{
						float num5 = ((!(holdRampSeconds > 0f)) ? 1f : (holdTime / holdRampSeconds));
						if (!(0f > num5))
						{
							if (num5 > 1f)
							{
								float num6 = holdMaxMultiplier - 1f;
								float num7 = num6 * 1f;
								num8 = num7 + 1f;
								goto IL_0a67;
							}
						}
						else
						{
							num5 = 0f;
						}
						float num9 = holdMaxMultiplier - 1f;
						float num10 = num9 * num5;
						num8 = num10 + 1f;
						goto IL_0a67;
					}
					SleepCutEntry sleepCutEntry3 = openEntry;
					if (openEntry != null)
					{
						UnityEngine.Object obj2;
						if (sleepCutEntry3.cut != null)
						{
							SleepCutEntry sleepCutEntry4 = openEntry;
							if (openEntry == null || (object)sleepCutEntry4.cut == null)
							{
								goto IL_08ab;
							}
							BraPeekSlider componentInChildren2 = sleepCutEntry4.cut.GetComponentInChildren<BraPeekSlider>();
							obj2 = componentInChildren2;
						}
						else
						{
							obj2 = null;
						}
						if (!(obj2 != null))
						{
							goto IL_0802;
						}
						if ((object)obj2 != null)
						{
							float activity = ((BraPeekSlider)obj2).Activity;
							num8 = activity;
							goto IL_0a67;
						}
					}
				}
			}
		}
		goto IL_08ab;
		IL_05be:
		return false;
		IL_03c5:
		if (stirText != null)
		{
			bool flag4 = !stirDangerShown;
			if (!flag4)
			{
			}
			object obj3 = !flag4;
			if (obj3 == null)
			{
				float num11 = stirDuration * 0.6f;
				float num12 = stirDuration * 0.4f;
				float num13 = stirElapsed - num11;
				float num14 = num13 / num12;
				if (!(0f > num14) && !(num14 > 1f))
				{
				}
			}
			if ((object)stirText == null)
			{
				goto IL_08ab;
			}
			object obj4 = default;
			stirText.color = (Color)(&obj4);
		}
		if (num2 != 0f)
		{
			float deltaTime3 = Time.deltaTime;
			if (!((stirDangerTime = deltaTime3 + stirDangerTime) < stirWakeAfter))
			{
				MassageStateManager massageStateManager2 = MassageStateManager.Instance;
				if ((object)MassageStateManager.Instance != null)
				{
					MassageState massageState2 = massageStateManager2.State;
					if (massageStateManager2.State != null)
					{
						float relaxation = massageState2.relaxation;
						float relaxation2 = massageState2.relaxation;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DAC]");
						if (relaxation2 > 0f)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DAC]");
							relaxation = 0f;
						}
						massageState2.relaxation = relaxation;
						Refresh();
						return true;
					}
				}
				goto IL_08ab;
			}
		}
		if (!(stirElapsed < stirDuration) && !stirDangerShown)
		{
			EndStir();
		}
		goto IL_05be;
		IL_0959:
		stirDangerShown = true;
		stirCalmTime = 0f;
		goto IL_08f9;
		IL_0a67:
		float num16;
		if (num8 > 0f)
		{
			float deltaTime4 = Time.deltaTime;
			float num15 = deltaTime4 * num8;
			num16 = num15 + stirCharge;
		}
		else
		{
			float deltaTime5 = Time.deltaTime;
			float num17 = deltaTime5 * stirDecay;
			float num18 = stirCharge - num17;
			bool flag5 = !(0f < num18);
			num16 = 0f;
			if (!flag5)
			{
				num16 = num18;
			}
		}
		stirCharge = num16;
		if (!(num16 < stirThreshold))
		{
			BeginStir();
		}
		goto IL_05be;
		IL_0802:
		num8 = 0f;
		goto IL_0a67;
		IL_08ab:
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
		IL_08f9:
		if ((object)MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.SetSleepDanger(stirDangerShown);
		}
		if (stirText != null)
		{
			bool flag6 = !stirDangerShown;
			string key = "sleep_stir";
			if (!flag6)
			{
				key = "sleep_stir_danger";
			}
			string text = LanguageManager.GetText(key);
			if ((object)stirText != null)
			{
				stirText.text = text;
				if ((object)stirText != null)
				{
					RectTransform rectTransform = stirText.rectTransform;
					if (stirDangerShown)
					{
					}
					if ((object)rectTransform != null)
					{
						Vector3 vector = default;
						rectTransform.localScale = (Vector3)(&vector);
						goto IL_03c5;
					}
				}
			}
			goto IL_08ab;
		}
		goto IL_03c5;
	}

	private float StirActivity()
	{
		//IL_013c: Expected F4, but got I4
		//IL_00bc: Expected F4, but got I4
		if (loopingAction == null)
		{
			SleepCutEntry sleepCutEntry = openEntry;
			UnityEngine.Object obj;
			if (sleepCutEntry.cut != null)
			{
				SleepCutEntry sleepCutEntry2 = openEntry;
				BraPeekSlider componentInChildren = sleepCutEntry2.cut.GetComponentInChildren<BraPeekSlider>();
				obj = componentInChildren;
			}
			else
			{
				obj = null;
			}
			if (obj != null)
			{
				return ((BraPeekSlider)obj).Activity;
			}
			return 0f;
		}
		float num = ((!(holdRampSeconds > 0f)) ? 1f : (holdTime / holdRampSeconds));
		if (!(0f > num))
		{
			if (num > 1f)
			{
				num = 1f;
			}
		}
		else
		{
			num = 0f;
		}
		float num2 = holdMaxMultiplier - 1f;
		float num3 = num2 * num;
		return num3 + 1f;
	}

	private void BeginStir()
	{
		//IL_03a9: Expected I, but got Obj
		//IL_0079: Expected Obj, but got VT
		//IL_00ca: Expected F8, but got I4
		//IL_0409: Expected VT, but got F8
		//IL_03bc: Expected I, but got Obj
		//IL_03d5: Expected F8, but got VT
		//IL_03e5: Expected F8, but got I
		stirElapsed = 0f;
		if (joltTarget != null && 0f < stirJoltDistance)
		{
			joltLeft = 1f;
			Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
			nint num = (nint)typeof(Math);
			object obj2 = default;
			object obj = obj2 * obj2;
			object obj3 = insideUnitCircle * insideUnitCircle;
			double d = (double)obj + (double)obj3;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,xmm2\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v358 @ rcx_v36 (Il2CppClass<System.Math>)+E4]");
			double num2;
			if ((nint)0 <= (nint)0)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtpd xmm0,xmm2\"");
				num2 = 0.0;
			}
			else
			{
				num2 = Math.Sqrt(d);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsd2ss xmm0,xmm0\"");
			double num3;
			if (num2 > 9.999999747378752E-06)
			{
				num3 = (double)insideUnitCircle / num2;
				double num4 = (double)obj2 / num2;
			}
			else
			{
				nint num5 = (nint)typeof(Vector2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v552 @ rax_v45 (Il2CppClass<UnityEngine.Vector2>)+B8]");
				nint num6 = 0;
				num3 = (double)Vector2.zero;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v553 @ rcx_v39 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
				double num4 = 0.0;
			}
			joltDirection = (Vector2)num3;
		}
		SleepCutEntry sleepCutEntry = openEntry;
		bool flag = sleepCutEntry.zoomBody != null;
		SleepCutEntry sleepCutEntry2 = openEntry;
		UnityEngine.Object obj4;
		if (flag)
		{
			obj4 = sleepCutEntry2.zoomBody;
		}
		else if (sleepCutEntry2.cut != null)
		{
			SkeletonGraphic componentInChildren = sleepCutEntry2.cut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
			obj4 = componentInChildren;
		}
		else
		{
			obj4 = null;
		}
		if (obj4 != null && !string.IsNullOrEmpty(stirAnimation))
		{
			Skeleton skeleton = ((SkeletonGraphic)obj4).Skeleton;
			Animation animation = skeleton.data.FindAnimation(stirAnimation);
			if (animation != null)
			{
				AnimationState animationState = ((SkeletonGraphic)obj4).AnimationState;
				TrackEntry trackEntry = animationState.SetAnimation(3, stirAnimation, loop: false);
				AnimationState animationState2 = ((SkeletonGraphic)obj4).AnimationState;
				TrackEntry trackEntry2 = animationState2.AddEmptyAnimation(3, 0.2f, 0f);
			}
		}
		bool flag2 = obj4 != null;
		bool flag3 = !flag2;
		RectTransform area = null;
		if (!flag3)
		{
			RectTransform rectTransform = ((Graphic)obj4).rectTransform;
			Transform parent = rectTransform.parent;
			bool flag4 = (object)parent == null;
			area = null;
			if (!flag4)
			{
				bool flag5 = (object)parent.GetType() != typeof(RectTransform);
				area = null;
				if (!flag5)
				{
					area = (RectTransform)parent;
				}
			}
		}
		ShowStirText(area);
	}

	private void EndStir()
	{
		//IL_00bc: Expected F4, but got I
		//IL_00bc: Expected F4, but got VT
		if (stirText != null)
		{
			GameObject gameObject = stirText.gameObject;
			gameObject.SetActive(value: false);
		}
		if ((object)MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.SetSleepDanger(on: false);
		}
		stirDangerShown = false;
		stirDangerTime = 0f;
		stirCalmTime = 0f;
		stirCharge = 0f;
		stirElapsed = -1f;
		Vector2 vector = stirInterval;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (SleepCutController)+B0]");
		float num = UnityEngine.Random.Range((float)vector, 0f);
		stirThreshold = num;
	}

	private unsafe void ShowStirText(RectTransform area)
	{
		//IL_004a: Expected VT, but got I4
		//IL_0478: Expected Obj, but got VT
		//IL_0482: Expected VT, but got Obj
		//IL_04bd: Expected VT, but got Obj
		//IL_007f: Expected VT, but got Obj
		//IL_00aa: Expected VT, but got Obj
		//IL_0142: Expected VT, but got Obj
		//IL_00dd: Expected I, but got Obj
		//IL_00ed: Expected Obj, but got I
		//IL_0113: Expected VT, but got Obj
		//IL_01d5: Expected VT, but got Obj
		//IL_0170: Expected I, but got Obj
		//IL_0180: Expected Obj, but got I
		//IL_057e: Expected VT, but got Obj
		//IL_05a8: Expected Obj, but got I
		//IL_05b1: Expected VT, but got Obj
		//IL_0289: Expected Obj, but got I4
		//IL_02a2: Expected VT, but got Obj
		//IL_0203: Expected I, but got Obj
		//IL_0213: Expected Obj, but got I
		//IL_083f: Expected Obj, but got I4
		//IL_05e7: Expected Obj, but got I4
		//IL_05fe: Expected VT, but got Obj
		//IL_02e6: Expected Obj, but got I4
		//IL_0300: Expected VT, but got Obj
		//IL_0328: Expected VT, but got Obj
		//IL_0342: Expected Obj, but got I4
		//IL_034b: Expected Obj, but got I4
		//IL_065c: Expected Obj, but got I4
		//IL_066f: Expected VT, but got Obj
		//IL_037b: Expected Obj, but got I
		//IL_039f: Expected Obj, but got I4
		//IL_03ae: Expected VT, but got Obj
		//IL_0685: Expected I, but got Obj
		//IL_0695: Expected Obj, but got I
		//IL_06a5: Expected Obj, but got I
		//IL_06be: Expected VT, but got Obj
		//IL_070a: Expected VT, but got I
		//IL_071a: Expected Obj, but got I
		//IL_073d: Expected Obj, but got Ref
		//IL_0747: Expected VT, but got Obj
		//IL_03f6: Expected Obj, but got I4
		//IL_03fc: Expected Obj, but got I
		//IL_0409: Expected VT, but got Obj
		//IL_0782: Expected VT, but got Obj
		//IL_0427: Expected VT, but got I
		//IL_0434: Expected VT, but got Ref
		//IL_0444: Expected VT, but got I
		//IL_044d: Expected Obj, but got I4
		//IL_0455: Expected VT, but got Ref
		if (!(area != null))
		{
			return;
		}
		bool flag = stirText == null;
		bool flag2 = !flag;
		Color color = (Color)0;
		Type[] array = null;
		if (flag2)
		{
			goto IL_045f;
		}
		Type[] array2 = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag3 = array2 == null;
		string text = null;
		array = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		Vector2 vector2 = default;
		if (!flag3)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v574 @ rdx_v53 (Il2CppClass<System.Type[]>)+40]");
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v741 @ rdx_v51 (Il2CppClass<System.Type[]>)+40]");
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
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Outline));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v818 @ rdx_v49 (Il2CppClass<System.Type[]>)+40]");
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
			GameObject gameObject = new GameObject("StirText", array2);
			bool flag7 = (object)gameObject == null;
			object obj7 = 0;
			text = "StirText";
			array = array2;
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag7)
			{
				Text text2 = (stirText = gameObject.GetComponent<Text>());
				bool flag8 = (object)stirText == null;
				obj7 = 0;
				text = (string)(object)text2;
				array = array2;
				runtimeTypeHandle = (RuntimeTypeHandle)stirText;
				if (!flag8)
				{
					stirText.alignment = TextAnchor.MiddleCenter;
					runtimeTypeHandle = (RuntimeTypeHandle)stirText;
					bool flag9 = (object)stirText == null;
					obj7 = 0;
					text = (string)4;
					array = null;
					if (!flag9)
					{
						IntPtr value = runtimeTypeHandle.value;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v876 @ r8_v26 (System.IntPtr)+2D0]");
						array = (Type[])0;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v876 @ r8_v26 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
						bool flag10 = (object)stirText == null;
						obj7 = 0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)stirText;
						if (!flag10)
						{
							stirText.horizontalOverflow = HorizontalWrapMode.Overflow;
							Outline component = gameObject.GetComponent<Outline>();
							bool flag11 = (object)component == null;
							obj7 = 0;
							text = (string)0;
							array = null;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag11)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45310]");
								Vector2 vector = (Vector2)0;
								component.effectColor = (Color)(&vector2);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45310]");
								vector2 = (Vector2)0;
								obj7 = 0;
								color = (Color)(&vector2);
								array = null;
								goto IL_045f;
							}
						}
					}
				}
			}
		}
		goto IL_07a3;
		IL_045f:
		bool flag12 = (object)stirText == null;
		text = (string)color;
		runtimeTypeHandle = (RuntimeTypeHandle)stirText;
		if (!flag12)
		{
			RectTransform rectTransform = stirText.rectTransform;
			bool flag13 = (object)rectTransform == null;
			text = null;
			runtimeTypeHandle = (RuntimeTypeHandle)stirText;
			if (!flag13)
			{
				rectTransform.SetParent(area, worldPositionStays: false);
				Vector2 vector3 = default;
				rectTransform.pivot = vector3;
				rectTransform.anchorMax = vector3;
				rectTransform.anchorMin = vector3;
				rectTransform.anchoredPosition = vector3;
				float num4 = (float)stirTextSize * 1.5f;
				rectTransform.sizeDelta = vector3;
				rectTransform.SetAsLastSibling();
				Font currentFont = LanguageManager.GetCurrentFont();
				bool flag14 = currentFont == null;
				Font font = currentFont;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)currentFont;
				if (flag14)
				{
					Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
					font = builtinResource;
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)"LegacyRuntime.ttf";
				}
				bool flag15 = (object)stirText == null;
				Vector2 vector = vector3;
				object obj7 = 0;
				array = null;
				if (!flag15)
				{
					stirText.font = font;
					bool flag16 = (object)stirText == null;
					vector = vector3;
					obj7 = 0;
					text = (string)(object)font;
					array = null;
					runtimeTypeHandle = (RuntimeTypeHandle)stirText;
					if (!flag16)
					{
						stirText.fontSize = stirTextSize;
						Text text3 = stirText;
						string text4 = LanguageManager.GetText("sleep_stir");
						bool flag17 = (object)stirText == null;
						vector = vector3;
						obj7 = 0;
						text = null;
						array = null;
						runtimeTypeHandle = (RuntimeTypeHandle)"sleep_stir";
						if (!flag17)
						{
							nint num5 = (nint)text3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v874 @ r8_v19 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
							obj7 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v874 @ r8_v19 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
							array = (Type[])0;
							stirText.text = text4;
							runtimeTypeHandle = (RuntimeTypeHandle)stirText;
							bool flag18 = (object)stirText == null;
							vector = vector3;
							text = text4;
							if (!flag18)
							{
								IntPtr value2 = runtimeTypeHandle.value;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
								vector = (Vector2)0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v878 @ r8_v21 (System.IntPtr)+2B0]");
								array = (Type[])0;
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v878 @ r8_v21 (System.IntPtr)+2A8] (should have been resolved before IL gen)");
								bool flag19 = (object)stirText == null;
								text = (string)(&vector2);
								runtimeTypeHandle = (RuntimeTypeHandle)stirText;
								if (!flag19)
								{
									GameObject gameObject2 = stirText.gameObject;
									bool flag20 = (object)gameObject2 == null;
									text = null;
									runtimeTypeHandle = (RuntimeTypeHandle)stirText;
									if (!flag20)
									{
										gameObject2.SetActive(value: true);
										return;
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_07a3;
		IL_07a3:
		throw new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CCaughtRoutine_003Ed__115))]
	private IEnumerator CaughtRoutine()
	{
		_003CCaughtRoutine_003Ed__115 obj = new _003CCaughtRoutine_003Ed__115(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private void Open(SleepCutEntry entry)
	{
		StopFade();
		if (openEntry == null)
		{
			bodyPoseController.HideCurrentTargets();
			if (ActionOrderManager.Instance != null)
			{
				ActionOrderManager.Instance.ClearSelection();
			}
		}
		else
		{
			ClearActionState();
			ZoomBody(openEntry, zoomIn: false);
			SleepCutEntry sleepCutEntry = openEntry;
			sleepCutEntry.cut.SetActive(value: false);
		}
		openEntry = entry;
		SleepCutEntry sleepCutEntry2 = openEntry;
		sleepCutEntry2.cut.SetActive(value: true);
		EndStir();
		ZoomBody(entry, zoomIn: true);
		StopJolt();
		if (entry.zoomBody == null)
		{
			SkeletonGraphic skeletonGraphic;
			if (entry.cut != null)
			{
				SkeletonGraphic componentInChildren = entry.cut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
				skeletonGraphic = componentInChildren;
			}
			else
			{
				skeletonGraphic = null;
			}
			if (skeletonGraphic != null)
			{
				RectTransform rectTransform = skeletonGraphic.rectTransform;
				joltTarget = rectTransform;
				Vector2 anchoredPosition = joltTarget.anchoredPosition;
				joltBasePosition = anchoredPosition;
			}
		}
		if (closeBackdrop != null)
		{
			GameObject gameObject = closeBackdrop.gameObject;
			gameObject.SetActive(value: true);
		}
		if (!string.IsNullOrEmpty(entry.cutId))
		{
			ResetToSetupPose(entry);
		}
		ApplyClothing(entry);
		RefreshList();
	}

	private void Close(bool restoreTargets, bool fade = false)
	{
		if (openEntry != null)
		{
			ClearActionState();
			StopJolt();
			heartbeatLevel = 0f;
			heartbeatNextTime = 0.0;
			ZoomBody(openEntry, zoomIn: false);
			if (fade && caughtCutFadeDuration > 0f)
			{
				SleepCutEntry sleepCutEntry = openEntry;
				_003CFadeOutCut_003Ed__118 obj = new _003CFadeOutCut_003Ed__118(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.cut = sleepCutEntry.cut;
				Coroutine coroutine = StartCoroutine(obj);
				fadeRoutine = coroutine;
			}
			else
			{
				SleepCutEntry sleepCutEntry2 = openEntry;
				sleepCutEntry2.cut.SetActive(value: false);
			}
			openEntry = null;
			if (closeBackdrop != null)
			{
				GameObject gameObject = closeBackdrop.gameObject;
				gameObject.SetActive(value: false);
			}
			if ((object)ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
			if (restoreTargets)
			{
				bodyPoseController.ShowCurrentTargets();
			}
		}
	}

	[IteratorStateMachine(typeof(_003CFadeOutCut_003Ed__118))]
	private IEnumerator FadeOutCut(GameObject cut)
	{
		_003CFadeOutCut_003Ed__118 obj = new _003CFadeOutCut_003Ed__118(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.cut = cut;
		return obj;
	}

	private unsafe void SetFadeAlpha(float factor)
	{
		//IL_00b5: Expected Obj, but got I4
		//IL_00be: Expected Obj, but got I4
		//IL_00d6: Unknown result type (might be due to invalid IL or missing references)
		//IL_00db: Expected Obj, but got Unknown
		//IL_008f: Expected VT, but got Ref
		Graphic[] array = fadingGraphics;
		object obj = 0;
		object obj2 = 0;
		float num = default;
		while ((nint)obj2 < array.Length)
		{
			Graphic[] array2 = fadingGraphics;
			if (array2[obj] != null)
			{
				Graphic[] array3 = fadingGraphics;
				Color color = array3[obj].color;
				Graphic[] array4 = fadingGraphics;
				array4[obj].color = (Color)(&num);
			}
			array = fadingGraphics;
			obj++;
			obj2 = obj;
		}
	}

	private void StopFade()
	{
		//IL_0092: Unknown result type (might be due to invalid IL or missing references)
		//IL_0097: Expected Obj, but got Unknown
		if (fadeRoutine != null)
		{
			StopCoroutine(fadeRoutine);
		}
		fadeRoutine = null;
		if (fadingCut != null)
		{
			SetFadeAlpha(1f);
			SkeletonGraphic[] componentsInChildren = fadingCut.GetComponentsInChildren<SkeletonGraphic>(includeInactive: true);
			Coroutine coroutine = null;
			Coroutine coroutine2 = null;
			while ((nint)coroutine < componentsInChildren.Length)
			{
				SkeletonGraphic skeletonGraphic = componentsInChildren[(object)coroutine2];
				coroutine2 = (Coroutine)(coroutine2 + 1);
				skeletonGraphic.timeScale = 1f;
				coroutine = coroutine2;
			}
			fadingCut.SetActive(value: false);
			fadingCut = null;
			fadingGraphics = null;
			fadingAlphas = null;
		}
	}

	private unsafe void RefreshList()
	{
		//IL_05cb: Expected VT, but got Ref
		//IL_05f1: Expected VT, but got Ref
		//IL_0798: Expected Obj, but got Ref
		//IL_04a0: Expected Obj, but got Ref
		//IL_028d: Expected Obj, but got I
		//IL_0577: Expected VT, but got Ref
		//IL_04d1: Expected Obj, but got Ref
		//IL_0584: Expected VT, but got Ref
		//IL_02e7: Expected Obj, but got Ref
		//IL_053e: Expected Obj, but got Ref
		//IL_045d: Expected Obj, but got Ref
		//IL_055a: Expected VT, but got Ref
		//IL_0473: Expected VT, but got Ref
		//IL_06d7: Expected Obj, but got Ref
		//IL_0432: Expected VT, but got Ref
		if (!(ActionListPanel.Instance != null) || openEntry == null)
		{
			return;
		}
		SleepCutEntry sleepCutEntry = openEntry;
		string cutId = sleepCutEntry.cutId;
		List<SleepCutAction> list;
		bool flag;
		if (string.IsNullOrEmpty(sleepCutEntry.cutId))
		{
			list = null;
			flag = false;
		}
		else
		{
			SleepCutEntry sleepCutEntry2 = openEntry;
			if (openEntry == null)
			{
				goto IL_062b;
			}
			SleepCutActionTable.EnsureLoaded();
			if (((Dictionary<object, object>)(object)SleepCutActionTable.actionsByCut).TryGetValue((object)sleepCutEntry2.cutId, out object value))
			{
				list = (List<SleepCutAction>)value;
				flag = false;
			}
			else
			{
				List<SleepCutAction> list2 = new List<SleepCutAction>();
				list = list2;
				flag = false;
			}
		}
		List<ActionListPanel.CustomEntry> list3;
		ActionListPanel.CustomEntry item;
		Color? titleColor;
		List<object>.Enumerator enumerator2 = default;
		List<ActionListPanel.CustomEntry> items;
		if (braEntry == null && holdEntry == null)
		{
			Action action = () =>
			{
				Close(restoreTargets: true);
			};
			string text2 = default;
			if (list != null && list._size != 0)
			{
				list3 = new List<ActionListPanel.CustomEntry>();
				Action action2 = ReturnToDefaultPose;
				if (loopEntry != null)
				{
					return;
				}
				List<object>.Enumerator enumerator = default;
				string text = default;
				if (holdingAction == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804E8E70");
					object obj = default;
					bool flag2 = obj == null;
					cutId = null;
					if (!flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rax_v56+20]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rax_v56+20]");
						bool flag3 = (nint)0 == 0;
						cutId = null;
						if (!flag3)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
							bool flag4 = false;
							string text3 = default;
							while (enumerator.MoveNext())
							{
								bool flag5 = text == null;
								cutId = (string)(&enumerator);
								if (!flag5)
								{
									if (!string.IsNullOrEmpty(((SleepCutAction)(object)text).after))
									{
										continue;
									}
									if (text != null)
									{
										if (((SleepCutAction)(object)text).mode == SleepCutActionMode.BraOff)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v535 @ r12_v13+11]");
											if ((nint)0 == 0)
											{
												flag4 = flag;
											}
											else
											{
												bool flag6 = !cutBraPulled;
												flag4 = flag6;
											}
										}
										else if (((SleepCutAction)(object)text).mode == SleepCutActionMode.BraOn)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v535 @ r12_v13+11]");
											bool flag7 = (nint)0 == 0;
											bool flag8 = flag;
											if (!flag7)
											{
												flag8 = cutBraPulled;
											}
											bool flag9 = !flag8;
											flag4 = !flag9;
										}
										else
										{
											flag4 = true;
										}
										ActionListPanel.CustomEntry customEntry = MakeItem((SleepCutAction)(object)text, flag4);
										bool flag10 = list3 == null;
										cutId = (string)(&text2);
										if (!flag10)
										{
											list3.Add((ActionListPanel.CustomEntry)(&text3));
											continue;
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							((List<SleepCutAction>.Enumerator*)(&enumerator))->Dispose();
							Action action3 = () =>
							{
								Close(restoreTargets: true);
							};
							bool flag11 = list3 == null;
							object obj3 = default;
							cutId = (string)(&obj3);
							if (!flag11)
							{
								item = (ActionListPanel.CustomEntry)(&text3);
								goto IL_0725;
							}
						}
					}
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					object obj4 = default;
					while (enumerator.MoveNext())
					{
						bool flag12 = text == null;
						cutId = (string)(&enumerator);
						if (!flag12)
						{
							SleepCutAction sleepCutAction = holdingAction;
							bool flag13 = holdingAction == null;
							cutId = (string)(&enumerator);
							if (!flag13)
							{
								if (((SleepCutAction)(object)text).after == sleepCutAction.key)
								{
									ActionListPanel.CustomEntry customEntry2 = MakeItem((SleepCutAction)(object)text, interactable: true);
									bool flag14 = list3 == null;
									cutId = (string)(&obj4);
									if (flag14)
									{
										throw new NullReferenceException();
									}
									list3.Add((ActionListPanel.CustomEntry)(&text2));
								}
								continue;
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					((List<SleepCutAction>.Enumerator*)(&enumerator))->Dispose();
					bool flag15 = list3 == null;
					cutId = (string)(&enumerator);
					if (!flag15)
					{
						item = (ActionListPanel.CustomEntry)(&text2);
						goto IL_0725;
					}
				}
			}
			else
			{
				List<ActionListPanel.CustomEntry> list4 = new List<ActionListPanel.CustomEntry>();
				if (list4 != null)
				{
					list4.Add((ActionListPanel.CustomEntry)(&text2));
					if ((object)ActionListPanel.Instance != null)
					{
						titleColor = (Color?)(object)(&enumerator2);
						items = list4;
						goto IL_07a6;
					}
				}
			}
		}
		else if ((object)ActionListPanel.Instance != null)
		{
			ActionListPanel.Instance.Hide();
			return;
		}
		goto IL_062b;
		IL_07a6:
		Action onReset = default;
		ActionListPanel.Instance.ShowCustomEntries("sleep_list_title", items, titleColor, onReset);
		return;
		IL_0725:
		list3.Add(item);
		if ((object)ActionListPanel.Instance == null)
		{
			goto IL_062b;
		}
		titleColor = (Color?)(object)(&enumerator2);
		items = list3;
		goto IL_07a6;
		IL_062b:
		throw new NullReferenceException();
	}

	private unsafe ActionListPanel.CustomEntry MakeItem(SleepCutAction action, bool interactable)
	{
		//IL_01a7: Expected native int or pointer, but got VT
		//IL_01b1: Expected native int or pointer, but got VT
		//IL_01bb: Expected native int or pointer, but got VT
		//IL_01c5: Expected native int or pointer, but got VT
		//IL_01a2: Expected VT, but got Obj
		//IL_005d: Expected native int or pointer, but got VT
		//IL_006a: Expected native int or pointer, but got VT
		//IL_0077: Expected native int or pointer, but got VT
		//IL_0084: Expected native int or pointer, but got VT
		//IL_0126: Expected native int or pointer, but got VT
		//IL_0149: Expected native int or pointer, but got VT
		//IL_00fb: Expected native int or pointer, but got VT
		//IL_018a: Expected native int or pointer, but got VT
		ActionListPanel.CustomEntry customEntry = default;
		System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->key, null);
		System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->onClick, null);
		System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->onRelease, null);
		System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->suffix, null);
		_003C_003Ec__DisplayClass122_0 CS_0024_003C_003E8__locals11 = new _003C_003Ec__DisplayClass122_0();
		if (CS_0024_003C_003E8__locals11 != null)
		{
			CS_0024_003C_003E8__locals11._003C_003E4__this = this;
			CS_0024_003C_003E8__locals11.action = action;
			SleepCutAction sleepCutAction = CS_0024_003C_003E8__locals11.action;
			if (CS_0024_003C_003E8__locals11.action != null)
			{
				System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->key, sleepCutAction.key);
				Action onClick = default;
				System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->onClick, onClick);
				Action onRelease = default;
				System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->onRelease, onRelease);
				string suffix = default;
				System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->suffix, suffix);
				SleepCutAction sleepCutAction2 = CS_0024_003C_003E8__locals11.action;
				if (CS_0024_003C_003E8__locals11.action != null)
				{
					if (sleepCutAction2.mode != SleepCutActionMode.Loop)
					{
						Action onClick2 = () =>
						{
							CS_0024_003C_003E8__locals11._003C_003E4__this.PlayAction(CS_0024_003C_003E8__locals11.action);
						};
						System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->onClick, onClick2);
					}
					else
					{
						Action onPress = () =>
						{
							CS_0024_003C_003E8__locals11._003C_003E4__this.PlayAction(CS_0024_003C_003E8__locals11.action);
						};
						System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->onPress, onPress);
						Action onRelease2 = StopLoop;
						System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->onRelease, onRelease2);
						string text = LanguageManager.GetText("sleep_hold_hint");
						string suffix2 = " <size=16><color=#B9A58C>" + text + "</color></size>";
						System.Runtime.CompilerServices.Unsafe.Write(&((ActionListPanel.CustomEntry*)(nint)customEntry)->suffix, suffix2);
					}
					return customEntry;
				}
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (ActionListPanel.CustomEntry)ex;
	}

	private void StopLoop()
	{
		if (loopingAction == null || openEntry == null)
		{
			return;
		}
		loopEntry = null;
		loopingAction = null;
		SkeletonGraphic cutSkeleton = GetCutSkeleton(openEntry);
		if (holdingAction != null && cutSkeleton != null)
		{
			AnimationState animationState = cutSkeleton.AnimationState;
			SleepCutAction sleepCutAction = holdingAction;
			TrackEntry trackEntry = animationState.SetAnimation(1, sleepCutAction.animation, loop: false);
			trackEntry.trackTime = trackEntry.animationEnd;
			trackEntry.mixDuration = returnToSetupMix;
		}
		else
		{
			loopEntry = null;
			loopingAction = null;
			holdingAction = null;
			SleepCutEntry sleepCutEntry = openEntry;
			bool flag = sleepCutEntry.cut != null;
			bool flag2 = !flag;
			UnityEngine.Object obj = null;
			if (!flag2)
			{
				SkeletonGraphic componentInChildren = sleepCutEntry.cut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
				obj = componentInChildren;
			}
			if (obj != null)
			{
				AnimationState animationState2 = ((SkeletonGraphic)obj).AnimationState;
				TrackEntry trackEntry2 = animationState2.SetEmptyAnimation(1, returnToSetupMix);
			}
		}
		RefreshList();
	}

	private void PlayAction(SleepCutAction action)
	{
		//IL_0139: Expected Obj, but got I4
		if (openEntry == null || loopEntry != null || braEntry != null || (nint)holdEntry > 0)
		{
			return;
		}
		SkeletonGraphic cutSkeleton = GetCutSkeleton(openEntry);
		if (!(cutSkeleton != null))
		{
			return;
		}
		Skeleton skeleton = cutSkeleton.Skeleton;
		Animation animation = skeleton.data.FindAnimation(action.animation);
		if (animation != null)
		{
			if (action.mode != SleepCutActionMode.Loop)
			{
				if (action.mode != SleepCutActionMode.Hold)
				{
					object obj = action.mode - 2;
					bool flag = obj == null;
					braEntryPulls = flag;
					AnimationState animationState = cutSkeleton.AnimationState;
					TrackEntry trackEntry = animationState.SetAnimation(2, action.animation, loop: false);
					braEntry = trackEntry;
					AnimationState.TrackEntryDelegate value = OnBraComplete;
					braEntry.Complete += value;
				}
				else
				{
					holdingAction = action;
					AnimationState animationState2 = cutSkeleton.AnimationState;
					TrackEntry trackEntry2 = animationState2.SetAnimation(1, action.animation, loop: false);
					holdEntry = trackEntry2;
					AnimationState.TrackEntryDelegate value2 = OnHoldComplete;
					holdEntry.Complete += value2;
				}
			}
			else
			{
				loopingAction = action;
				holdTime = 0f;
				AnimationState animationState3 = cutSkeleton.AnimationState;
				TrackEntry trackEntry3 = animationState3.SetAnimation(1, action.animation, loop: true);
				loopEntry = trackEntry3;
			}
			HStatus.OnActionContact(action.key);
			if (action.mode != SleepCutActionMode.Loop)
			{
				float duration = default;
				ApplyEffect(action.relaxation, action.arousal, immediate: false, duration);
				if (action.mode != SleepCutActionMode.Loop)
				{
					RefreshList();
				}
			}
		}
		else
		{
			SleepCutEntry sleepCutEntry = openEntry;
			string message = "[SleepCutController] Animation not found: " + action.animation + " (cut " + sleepCutEntry.cutId + "). Check the animation name in SleepCutActions.csv.";
			Debug.LogWarning(message);
		}
	}

	private void OnBraComplete(TrackEntry entry)
	{
		AnimationState.TrackEntryDelegate value = OnBraComplete;
		entry.Complete -= value;
		if (entry == braEntry)
		{
			cutBraPulled = braEntryPulls;
			braEntry = null;
			Refresh();
			RefreshList();
		}
	}

	private void OnHoldComplete(TrackEntry entry)
	{
		AnimationState.TrackEntryDelegate value = OnHoldComplete;
		entry.Complete -= value;
		if (entry == holdEntry)
		{
			holdEntry = null;
			Refresh();
			RefreshList();
		}
	}

	private void ReturnToDefaultPose()
	{
		loopEntry = null;
		loopingAction = null;
		holdingAction = null;
		SleepCutEntry sleepCutEntry = openEntry;
		bool flag = sleepCutEntry.cut != null;
		bool flag2 = !flag;
		UnityEngine.Object obj = null;
		if (!flag2)
		{
			SkeletonGraphic componentInChildren = sleepCutEntry.cut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
			obj = componentInChildren;
		}
		if (obj != null)
		{
			AnimationState animationState = ((SkeletonGraphic)obj).AnimationState;
			TrackEntry trackEntry = animationState.SetEmptyAnimation(1, returnToSetupMix);
		}
		RefreshList();
	}

	private void ApplyEffect(float relaxationDelta, float arousalDelta, bool immediate, float duration = -1f)
	{
		//IL_006b: Expected F4, but got I4
		//IL_0151: Expected F4, but got I4
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		float num = ((stirElapsed < 0f || massageState.relaxation < 100f) ? 0f : 100f);
		float num2 = relaxationDelta + massageState.relaxation;
		if (!(num > num2))
		{
			if (num2 > 200f)
			{
				num2 = 200f;
			}
		}
		else
		{
			num2 = num;
		}
		massageState.relaxation = num2;
		float num3 = FertilityCycle.ScaleArousal(arousalDelta);
		float num4 = num3 + massageState.arousal;
		if (!(0f > num4))
		{
			if (num4 > 100f)
			{
				num4 = 100f;
			}
		}
		else
		{
			num4 = 0f;
		}
		massageState.arousal = num4;
		if ((object)MassageGaugeUI.Instance != null)
		{
			float duration2 = default;
			MassageGaugeUI.Instance.RefreshAll(immediate, duration2);
		}
		bodyPoseController.RefreshComfortIdle();
		bool flag = num3 == 0f;
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001805C325Dh\"");
		if (!flag)
		{
			bodyPoseController.ApplyArousalBody();
			ApplyClothing(openEntry);
		}
	}

	private static bool HasPeekSlider(SleepCutEntry entry)
	{
		//IL_00ce: Expected I4, but got Obj
		if (entry == null || !(entry.cut != null))
		{
			goto IL_00ba;
		}
		if ((object)entry.cut != null)
		{
			BraPeekSlider componentInChildren = entry.cut.GetComponentInChildren<BraPeekSlider>();
			if (!(componentInChildren != null))
			{
				goto IL_00ba;
			}
			if ((object)componentInChildren != null)
			{
				return componentInChildren.isActiveAndEnabled;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
		IL_00ba:
		return false;
	}

	private static void ZoomBody(SleepCutEntry entry, bool zoomIn)
	{
		//IL_021f: Expected Obj, but got I
		if (entry == null || !(entry.zoomBody != null))
		{
			return;
		}
		AnimationState animationState = entry.zoomBody.AnimationState;
		if (animationState == null)
		{
			return;
		}
		AnimationState animationState2 = entry.zoomBody.AnimationState;
		Skeleton skeleton = entry.zoomBody.Skeleton;
		Animation animation = skeleton.Data.FindAnimation("sleep/zoom_in");
		if (animation != null)
		{
			Animation animation2 = skeleton.Data.FindAnimation("sleep/zoom_idle");
			if (animation2 != null)
			{
				Animation animation3 = skeleton.data.FindAnimation("sleep/zoom_out");
				if (animation3 != null)
				{
					if (!zoomIn)
					{
						TrackEntry trackEntry = animationState2.SetAnimation(1, "sleep/zoom_out", loop: false);
						TrackEntry trackEntry2 = animationState2.AddEmptyAnimation(1, 0f, 0f);
						return;
					}
					TrackEntry trackEntry3 = animationState2.SetAnimation(1, "sleep/zoom_in", loop: false);
					float delay = default;
					TrackEntry trackEntry4 = animationState2.AddAnimation(1, "sleep/zoom_idle", loop: true, delay);
					BraPeekSlider componentInChildren = entry.cut.GetComponentInChildren<BraPeekSlider>(includeInactive: true);
					if (componentInChildren != null)
					{
						GameObject gameObject = componentInChildren.gameObject;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804E8E70");
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v255 @ rax_v27+20]");
						object obj = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v241 @ rdx_v21+10]");
						gameObject.SetActive(value: false);
					}
					return;
				}
			}
		}
		string text = entry.zoomBody.name;
		string message = "[SleepCutController] " + text + " is missing sleep/zoom_in / sleep/zoom_idle / sleep/zoom_out";
		Debug.LogWarning(message);
	}

	private void ApplyClothing(SleepCutEntry entry)
	{
		//IL_0238: Expected Obj, but got I4
		SkeletonGraphic skeletonGraphic;
		if (entry.cut != null)
		{
			SkeletonGraphic componentInChildren = entry.cut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
			skeletonGraphic = componentInChildren;
		}
		else
		{
			skeletonGraphic = null;
		}
		if (!(skeletonGraphic != null))
		{
			return;
		}
		Skeleton skeleton = skeletonGraphic.Skeleton;
		if (skeleton == null)
		{
			return;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		bool isNippleUp = bodyPoseController.IsNippleUp;
		Skeleton skeleton2 = skeletonGraphic.Skeleton;
		if (!massageState.arinPantyOn)
		{
			Slot slot = skeleton2.FindSlot("Panty");
			if (slot != null)
			{
				skeleton2.SetAttachment("Panty", null);
			}
		}
		if (!massageState.arinBraOn)
		{
			Slot slot2 = skeleton2.FindSlot("Bra");
			if (slot2 != null)
			{
				skeleton2.SetAttachment("Bra", null);
			}
			Slot slot3 = skeleton2.FindSlot("Bra_1");
			if (slot3 != null)
			{
				skeleton2.SetAttachment("Bra_1", null);
			}
			Slot slot4 = skeleton2.FindSlot("Bra_2");
			if (slot4 != null)
			{
				skeleton2.SetAttachment("Bra_2", null);
			}
		}
		object obj = massageState.arinBraOn & isNippleUp;
		string slotName;
		string attachmentName;
		if (obj != null)
		{
			slotName = "Bra_Up";
			attachmentName = "Bra_Up";
		}
		else
		{
			slotName = "Bra_Up";
			attachmentName = null;
		}
		Slot slot5 = skeleton2.FindSlot(slotName);
		if (slot5 != null)
		{
			skeleton2.SetAttachment(slotName, attachmentName);
		}
		string attachmentName2;
		string slotName2;
		if (isNippleUp)
		{
			attachmentName2 = "Nipple_Up";
			slotName2 = "Nipple";
		}
		else
		{
			attachmentName2 = "Nipple";
			slotName2 = "Nipple";
		}
		Slot slot6 = skeleton2.FindSlot(slotName2);
		if (slot6 != null)
		{
			skeleton2.SetAttachment(slotName2, attachmentName2);
		}
		BraPeekSlider componentInChildren2 = entry.cut.GetComponentInChildren<BraPeekSlider>(includeInactive: true);
		if (componentInChildren2 != null)
		{
			GameObject gameObject = componentInChildren2.gameObject;
			gameObject.SetActive(massageState.arinBraOn);
		}
	}

	private static void SetSlotAttachment(Skeleton skeleton, string slotName, string attachmentName)
	{
		Slot slot = skeleton.FindSlot(slotName);
		if (slot != null)
		{
			skeleton.SetAttachment(slotName, attachmentName);
		}
	}

	private void ClearActionState()
	{
		if (holdEntry != null)
		{
			AnimationState.TrackEntryDelegate value = OnHoldComplete;
			holdEntry.Complete -= value;
		}
		if (braEntry != null)
		{
			AnimationState.TrackEntryDelegate value2 = OnBraComplete;
			braEntry.Complete -= value2;
		}
		loopEntry = null;
		holdEntry = null;
		braEntry = null;
		loopingAction = null;
		holdingAction = null;
		cutBraPulled = false;
		if (!(stirElapsed < 0f))
		{
			EndStir();
		}
	}

	private void UpdateHeartbeat()
	{
		//IL_01ac: Expected F4, but got I4
		//IL_0153: Expected F4, but got I4
		//IL_01f9: Expected Obj, but got I4
		//IL_0202: Expected Obj, but got I4
		//IL_00a9: Expected Obj, but got I
		//IL_00c0: Invalid comparison between F4 and I
		//IL_0226: Unknown result type (might be due to invalid IL or missing references)
		//IL_022b: Expected Obj, but got Unknown
		//IL_026d: Expected Obj, but got F4
		//IL_0275: Unknown result type (might be due to invalid IL or missing references)
		//IL_027a: Expected Obj, but got Unknown
		//IL_0145: Expected F4, but got I4
		//IL_02ed: Expected Obj, but got I4
		//IL_02f5: Unknown result type (might be due to invalid IL or missing references)
		//IL_02fa: Expected Obj, but got Unknown
		//IL_0508: Expected Obj, but got I4
		//IL_0510: Unknown result type (might be due to invalid IL or missing references)
		//IL_0515: Expected Obj, but got Unknown
		//IL_034f: Expected Obj, but got I4
		//IL_0359: Unknown result type (might be due to invalid IL or missing references)
		//IL_035e: Expected I4, but got Unknown
		bool flag = heartbeatClip == null;
		if (flag)
		{
			return;
		}
		float num3;
		if (stirDangerShown == flag)
		{
			if (stirElapsed < 0f)
			{
				if (stirThreshold > 0f)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804E8E70");
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v302 @ rax_v25+20]");
					object obj = 0;
					float num = stirMaxRelaxation;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v250 @ rax_v26+1C]");
					if (!(num < 0f))
					{
						float num2 = stirCharge / stirThreshold;
						if (!(0f > num2))
						{
							if (num2 > 1f)
							{
								num3 = 1f * heartbeatChargeDanger;
								goto IL_040b;
							}
						}
						else
						{
							num2 = 0f;
						}
						num3 = num2 * heartbeatChargeDanger;
						goto IL_040b;
					}
				}
				num3 = 0f;
			}
			else
			{
				num3 = heartbeatStirDanger;
			}
		}
		else
		{
			num3 = 1f;
		}
		goto IL_040b;
		IL_040b:
		float deltaTime = Time.deltaTime;
		float num4 = deltaTime * -3f;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B3430");
		float num5 = 1f - num4;
		if (!(0f > num5))
		{
			if (num5 > 1f)
			{
				num5 = 1f;
			}
		}
		else
		{
			num5 = 0f;
		}
		float num6 = num3 - heartbeatLevel;
		float num7 = num6 * num5;
		float num8 = num7 + heartbeatLevel;
		heartbeatLevel = num8;
		if (!PrepareHeartbeat())
		{
			return;
		}
		float num9 = PlayerPrefs.GetFloat("SE", 0.5f);
		AudioSource[] array = heartbeatSources;
		float num10 = heartbeatLevel * heartbeatVolume;
		float volume = num9 * num10;
		object obj2 = 0;
		object obj3 = 0;
		while ((nint)obj3 < array.Length)
		{
			array[obj2].volume = volume;
			obj2++;
			obj3 = obj2;
		}
		if (!(0.05f > heartbeatLevel))
		{
			float timeScale = Time.timeScale;
			object obj4 = timeScale ^ timeScale;
			object obj5 = timeScale & obj4;
			bool flag2 = (nint)obj5 < 0;
			bool flag3 = timeScale < 0f;
			bool flag4 = timeScale == 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001805C8499h\"");
			if (!flag4)
			{
				double dspTime = AudioSettings.dspTime;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"comisd xmm0,qword ptr [rbx+1E0h]\"");
				bool flag5 = flag3 == flag2;
				object obj6 = !flag5;
				object obj7 = obj6 | flag4;
				if (obj7 == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm1,qword ptr [181F45B38h]\"");
					heartbeatNextTime = dspTime;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"subsd xmm1,xmm0\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"comisd xmm1,qword ptr [181F45B40h]\"");
				bool flag6 = flag3 == flag2;
				object obj8 = !flag4;
				object obj9 = flag6 & obj8;
				if (obj9 == null)
				{
					AudioSource[] array2 = heartbeatSources;
					int num11 = heartbeatNextSource;
					object obj10 = heartbeatNextSource + 1;
					int num12 = obj10 % array2.Length;
					heartbeatNextSource = num12;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
					array2[num11].PlayScheduled(heartbeatNextTime);
					if (0f > heartbeatLevel || heartbeatLevel > 1f)
					{
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"divsd xmm1,xmm0\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm1,qword ptr [rbx+1E0h]\"");
					heartbeatNextTime = 60.0;
				}
				return;
			}
		}
		heartbeatNextTime = 0.0;
	}

	private void StopHeartbeat()
	{
		heartbeatLevel = 0f;
		heartbeatNextTime = 0.0;
	}

	private bool PrepareHeartbeat()
	{
		//IL_007f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0084: Expected Obj, but got Unknown
		//IL_0511: Expected Obj, but got I4
		//IL_01e0: Expected I4, but got Obj
		//IL_01e8: Unknown result type (might be due to invalid IL or missing references)
		//IL_01ed: Expected I4, but got Unknown
		//IL_022b: Expected Obj, but got I4
		//IL_0233: Unknown result type (might be due to invalid IL or missing references)
		//IL_0238: Expected Obj, but got Unknown
		//IL_02d5: Unknown result type (might be due to invalid IL or missing references)
		//IL_02da: Expected Obj, but got Unknown
		//IL_02e2: Unknown result type (might be due to invalid IL or missing references)
		//IL_02e7: Expected Obj, but got Unknown
		//IL_0568: Expected I4, but got Obj
		//IL_055b: Expected I4, but got Obj
		//IL_025d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0262: Expected Obj, but got Unknown
		//IL_026a: Unknown result type (might be due to invalid IL or missing references)
		//IL_026f: Expected I4, but got Unknown
		//IL_042f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0434: Expected Obj, but got Unknown
		if (!(heartbeatBeat == null))
		{
			goto IL_04c0;
		}
		AudioDataLoadState loadState = heartbeatClip.loadState;
		int frequency;
		int channels;
		int num8;
		float[] array;
		if (loadState == AudioDataLoadState.Loaded)
		{
			frequency = heartbeatClip.frequency;
			channels = heartbeatClip.channels;
			object obj = frequency * heartbeatBeatStart;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			int samples = heartbeatClip.samples;
			int num = samples - 1;
			int num2 = default;
			int num3;
			if (num2 >= 0)
			{
				bool flag = num2 <= num;
				num3 = num2;
				if (!flag)
				{
					num3 = num;
				}
			}
			else
			{
				num3 = 0;
			}
			float num4 = heartbeatBeatEnd - heartbeatBeatStart;
			float num5 = num4 * (float)frequency;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			int samples2 = heartbeatClip.samples;
			int num6 = samples2 - num3;
			int num7 = default;
			if (num7 >= 1)
			{
				bool flag2 = num7 <= num6;
				num8 = num7;
				if (!flag2)
				{
					num8 = num6;
				}
			}
			else
			{
				num8 = 1;
			}
			object obj2 = num8 * channels;
			array = new float[obj2];
			AudioClip audioClip = heartbeatClip;
			if (heartbeatClip.GetData(array, num3))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r12d\"");
				object obj3 = (object)array >> 4;
				int num9 = obj3 >> 31;
				int num10 = obj3 + num9;
				bool flag3 = num8 < num10;
				int num11 = num8;
				if (!flag3)
				{
					num11 = num10;
				}
				if (num11 <= 0)
				{
					goto IL_0303;
				}
				object obj4 = num8 - num11;
				object obj5 = obj4 * channels;
				int num12 = frequency;
				AudioClip audioClip2 = null;
				while (true)
				{
					if (channels > 0)
					{
						AudioClip audioClip3 = null;
						while (true)
						{
							num9 = (int)(obj5 + (object)audioClip3);
							if (num9 >= array.Length)
							{
								break;
							}
							audioClip = (AudioClip)(audioClip3 + 1);
							num12 = audioClip2 / num11;
							float num13 = 1f - (float)num12;
							float num14 = num13 * array[num9];
							array[num9] = num14;
							bool flag4 = (nint)audioClip < channels;
							audioClip3 = audioClip;
							if (flag4)
							{
								continue;
							}
							goto IL_02cc;
						}
						break;
					}
					goto IL_02cc;
					IL_02cc:
					audioClip2 = (AudioClip)(audioClip2 + 1);
					obj5 += channels;
					if ((nint)audioClip2 < num11)
					{
						continue;
					}
					goto IL_0303;
				}
				goto IL_054d;
			}
			Debug.LogWarning("[SleepCutController] Can't read the heartbeat clip. Set its Load Type to Decompress On Load.");
			heartbeatClip = null;
			return false;
		}
		if (heartbeatClip.loadState == AudioDataLoadState.Unloaded)
		{
			bool flag5 = heartbeatClip.LoadAudioData();
		}
		return false;
		IL_054d:
		IndexOutOfRangeException ex = new IndexOutOfRangeException();
		return (byte)(int)ex != 0;
		IL_04c0:
		return true;
		IL_0303:
		bool stream = default;
		AudioClip audioClip4 = AudioClip.Create("HeartbeatBeat", num8, channels, frequency, stream);
		heartbeatBeat = audioClip4;
		bool flag6 = heartbeatBeat.SetData(array, 0);
		GameObject gameObject = new GameObject("Heartbeat");
		Transform transform = gameObject.transform;
		Transform parent = base.transform;
		transform.SetParent(parent, worldPositionStays: false);
		AudioSource[] array2 = heartbeatSources;
		AudioClip audioClip5 = null;
		AudioClip audioClip6 = null;
		while ((nint)audioClip6 < array2.Length)
		{
			AudioSource audioSource = gameObject.AddComponent<AudioSource>();
			audioSource.playOnAwake = false;
			audioSource.spatialBlend = 0f;
			AudioSource[] array3 = heartbeatSources;
			if ((nint)audioClip5 < array3.Length)
			{
				array3[(object)audioClip5] = audioSource;
				array2 = heartbeatSources;
				audioClip5 = (AudioClip)(audioClip5 + 1);
				audioClip6 = audioClip5;
				continue;
			}
			goto IL_054d;
		}
		goto IL_04c0;
	}

	private void StartJolt(SleepCutEntry entry)
	{
		StopJolt();
		if (entry.zoomBody == null)
		{
			SkeletonGraphic skeletonGraphic;
			if (entry.cut != null)
			{
				SkeletonGraphic componentInChildren = entry.cut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
				skeletonGraphic = componentInChildren;
			}
			else
			{
				skeletonGraphic = null;
			}
			if (skeletonGraphic != null)
			{
				RectTransform rectTransform = skeletonGraphic.rectTransform;
				joltTarget = rectTransform;
				Vector2 anchoredPosition = joltTarget.anchoredPosition;
				joltBasePosition = anchoredPosition;
			}
		}
	}

	private void StopJolt()
	{
		if (joltTarget != null)
		{
			Vector2 anchoredPosition = default;
			joltTarget.anchoredPosition = anchoredPosition;
		}
		joltTarget = null;
		joltLeft = 0f;
	}

	private void Jolt()
	{
		//IL_013b: Expected I, but got Obj
		//IL_0079: Expected Obj, but got VT
		//IL_010f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0114: Expected VT, but got Unknown
		//IL_011d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0122: Expected Obj, but got Unknown
		//IL_014e: Expected I, but got Obj
		//IL_0177: Expected Obj, but got I
		if (joltTarget != null && 0f < stirJoltDistance)
		{
			joltLeft = 1f;
			Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
			nint num = (nint)typeof(Math);
			object obj2 = default;
			object obj = obj2 * obj2;
			object obj3 = insideUnitCircle * insideUnitCircle;
			double d = (double)obj + (double)obj3;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,xmm2\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rcx_v7 (Il2CppClass<System.Math>)+E4]");
			if ((nint)0 <= (nint)0)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtpd xmm0,xmm2\"");
			}
			else
			{
				double num2 = Math.Sqrt(d);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsd2ss xmm1,xmm0\"");
			Vector2 vector;
			if (0f > 1E-05f)
			{
				vector = insideUnitCircle / 0;
				object obj4 = obj2 / 0;
			}
			else
			{
				nint num3 = (nint)typeof(Vector2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ rax_v10 (Il2CppClass<UnityEngine.Vector2>)+B8]");
				nint num4 = 0;
				vector = Vector2.zero;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v196 @ rcx_v10 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
				object obj4 = 0;
			}
			joltDirection = vector;
		}
	}

	private void UpdateJolt()
	{
		//IL_0064: Expected F4, but got I4
		//IL_00b9: Expected F4, but got I4
		if (!(joltTarget != null) || !(0f < joltLeft))
		{
			return;
		}
		bool flag = !(stirJoltDuration > 0f);
		float num = 0f;
		if (!flag)
		{
			float deltaTime = Time.deltaTime;
			float num2 = deltaTime / stirJoltDuration;
			float num3 = joltLeft - num2;
			bool flag2 = !(0f < num3);
			num = 0f;
			if (!flag2)
			{
				num = num3;
			}
		}
		joltLeft = num;
		Vector2 anchoredPosition = default;
		joltTarget.anchoredPosition = anchoredPosition;
	}

	private void ResetToSetupPose(SleepCutEntry entry)
	{
		SkeletonGraphic skeletonGraphic;
		if (entry.cut != null)
		{
			SkeletonGraphic componentInChildren = entry.cut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
			skeletonGraphic = componentInChildren;
		}
		else
		{
			skeletonGraphic = null;
		}
		if (!(skeletonGraphic != null))
		{
			return;
		}
		Skeleton skeleton = skeletonGraphic.Skeleton;
		if (skeleton != null)
		{
			AnimationState animationState = skeletonGraphic.AnimationState;
			animationState.ClearTracks();
			Skeleton skeleton2 = skeletonGraphic.Skeleton;
			skeleton2.SetToSetupPose();
			cutBraPulled = false;
			Skeleton skeleton3 = skeletonGraphic.Skeleton;
			Animation animation = skeleton3.data.FindAnimation("Idle");
			if (animation != null)
			{
				AnimationState animationState2 = skeletonGraphic.AnimationState;
				TrackEntry trackEntry = animationState2.SetAnimation(0, "Idle", loop: true);
			}
		}
	}

	private static SkeletonGraphic GetCutSkeleton(SleepCutEntry entry)
	{
		if (entry != null)
		{
			if (!(entry.cut != null))
			{
				return null;
			}
			if ((object)entry.cut != null)
			{
				return entry.cut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
			}
		}
		return (SkeletonGraphic)(object)new NullReferenceException();
	}

	public SleepCutController()
	{
		//IL_01a8: Expected I, but got Obj
		//IL_01db: Expected VT, but got I4
		//IL_0073: Expected VT, but got I4
		//IL_00e3: Expected VT, but got I
		//IL_00f9: Expected VT, but got I4
		//IL_013a: Expected VT, but got I4
		nint num = (nint)typeof(Vector2);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v48 @ rax_v3 (Il2CppClass<UnityEngine.Vector2>)+B8]");
		nint num2 = 0;
		buttonPosition = Vector2.zero;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v49 @ rcx_v3 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
		_ = 0;
		buttonSize = (Vector2)1131413504;
		_ = 1112539136;
		buttonSpacing = 10f;
		buttonFontSize = 22;
		buttonHoverScale = 1.05f;
		Color color = default;
		buttonColor = color;
		buttonTextColor = color;
		Dictionary<Button, Text> dictionary = new Dictionary<Button, Text>();
		buttonLabels = dictionary;
		realtimeScale = 2f;
		idleRelaxationPerSecond = 0.3f;
		caughtRelaxationDrainDuration = 1.5f;
		caughtCutFadeDuration = 0.5f;
		returnToSetupMix = 0.2f;
		holdRampSeconds = 4f;
		holdMaxMultiplier = 2.5f;
		stirMaxRelaxation = 150f;
		stirWakeAfter = 0.8f;
		stirInterval = (Vector2)1077936128;
		_ = 1086324736;
		stirDecay = 1f;
		stirDuration = 2.2f;
		stirReactionWindow = 1.2f;
		stirSafeSpeedScale = 0.5f;
		stirDangerSafeSpeedScale = 0.25f;
		stirCalmDown = 1f;
		stirActionMultiplier = 2f;
		stirAnimation = "sleep/stir";
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45B60]");
		stirDangerColor = (Color)0;
		stirTextSize = 34;
		stirTextOffset = (Vector2)0;
		_ = 3266576384L;
		stirJoltDistance = 10f;
		stirJoltDuration = 0.3f;
		heartbeatBeatStart = 0.56f;
		heartbeatBeatEnd = 1.42f;
		heartbeatBpm = (Vector2)1116471296;
		_ = 1124532224;
		heartbeatVolume = 0.9f;
		heartbeatStirDanger = 0.75f;
		heartbeatChargeDanger = 0.6f;
		stirElapsed = -1f;
		heartbeatSources = new AudioSource[2];
	}
}
