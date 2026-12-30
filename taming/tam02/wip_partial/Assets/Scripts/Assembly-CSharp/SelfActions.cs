using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Spine;
using Spine.Unity;
using UnityEngine;
using UnityEngine.UI;
using Animation = Spine.Animation;
using AnimationState = Spine.AnimationState;
using Debug = UnityEngine.Debug;

public class SelfActions : MonoBehaviour
{
	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Predicate<MassageActionInfo> _003C_003E9__64_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal bool _003CRefreshDetectChance_003Eb__64_0(MassageActionInfo i)
		{
			//IL_003d: Expected I4, but got Obj
			if (i != null)
			{
				return i.IsSelf;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass69_0
	{
		public int id;

		public SelfActions _003C_003E4__this;

		internal void _003CDemoEjaculation_003Eb__0(TrackEntry _)
		{
			SelfActions selfActions = _003C_003E4__this;
			if (id == selfActions.jerkId)
			{
				SelfActions selfActions2 = _003C_003E4__this;
				if (selfActions2.jerkSkeleton != null)
				{
					SelfActions selfActions3 = _003C_003E4__this;
					GameObject gameObject = selfActions3.jerkSkeleton.gameObject;
					gameObject.SetActive(value: false);
				}
			}
		}
	}

	[CompilerGenerated]
	private sealed class _003CCaughtDuringAction_003Ed__70 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SelfActions _003C_003E4__this;

		public float duration;

		private float _003Cstart_003E5__2;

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
		public _003CCaughtDuringAction_003Ed__70(int _003C_003E1__state)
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
			//IL_0184: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_0127: Expected I4, but got I8
			//IL_01c2: Expected I4, but got Obj
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_0082: Expected I4, but got I8
			//IL_006e: Expected I4, but got I8
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						if ((nint)obj2 != 1)
						{
							goto IL_00e4;
						}
						_003C_003E1__state = -1;
					}
					else
					{
						_003C_003E1__state = -1;
						float time = Time.time;
						float num = time - _003Cstart_003E5__2;
						float num2 = duration - num;
						if (num2 > 0f)
						{
							WaitForSeconds waitForSeconds = new WaitForSeconds(num2);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 3;
							return true;
						}
					}
					if ((object)ActionOrderManager.Instance != null)
					{
						ActionOrderManager.Instance.EndSession(0f);
					}
					goto IL_00e4;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					IEnumerator enumerator = _003C_003E4__this.CaughtRoutine();
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 2;
					return true;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			_003C_003E1__state = -1;
			float time2 = Time.time;
			_003Cstart_003E5__2 = time2;
			_003C_003E2__current = null;
			_003C_003E1__state = 1;
			return true;
			IL_00e4:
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
	private sealed class _003CCaughtRoutine_003Ed__71 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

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
		public _003CCaughtRoutine_003Ed__71(int _003C_003E1__state)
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
			//IL_021c: Expected I4, but got I8
			//IL_022f: Expected I4, but got Obj
			//IL_014d: Expected Obj, but got I
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
				object obj = default;
				if (obj != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
					object obj2 = default;
					if (obj2 != null)
					{
						_ = 4;
						if ((object)MassageGaugeUI.Instance != null)
						{
							MassageGaugeUI.Instance.RefreshAll();
						}
						UnityEngine.Object obj3 = RageReaction.Instance;
						BodyPoseController bodyPoseController = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
						if (bodyPoseController != null && RageReaction.Instance != null)
						{
							if ((object)RageReaction.Instance == null || (object)bodyPoseController == null)
							{
								goto IL_0221;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v73 @ rbx_v4 (UnityEngine.Object)+90]");
							bodyPoseController.PlayAnnoyed((string)0);
						}
						if (!(RageReaction.Instance != null))
						{
							goto IL_027d;
						}
						if ((object)RageReaction.Instance != null)
						{
							RageReaction.Instance.BeginTalk();
							string line = ArinRequest.RandomLine("self_caught");
							RageReaction.Instance.ShowArinText(line);
							IEnumerator enumerator = RageReaction.Instance.WaitLine();
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				goto IL_0221;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			goto IL_027d;
			IL_0221:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_027d:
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
	private sealed class _003CDemoEjaculation_003Ed__69 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SelfActions _003C_003E4__this;

		public float reachAt;

		private _003C_003Ec__DisplayClass69_0 _003C_003E8__1;

		private BodyPoseController _003Cbody_003E5__2;

		private RageReaction _003Crage_003E5__3;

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
		public _003CDemoEjaculation_003Ed__69(int _003C_003E1__state)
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
			//IL_02f1: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_0919: Expected I4, but got Obj
			//IL_02dd: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_0240: Expected I4, but got I8
			//IL_0048: Unknown result type (might be due to invalid IL or missing references)
			//IL_004d: Expected Obj, but got Unknown
			//IL_0202: Expected I4, but got I8
			//IL_0094: Expected I4, but got I8
			SelfActions selfActions = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (flag)
				{
					_003C_003E1__state = -1;
					goto IL_0394;
				}
				object obj2 = obj - 1;
				if (!flag)
				{
					object obj3 = obj2 - 1;
					if (!flag)
					{
						if ((nint)obj3 != 1)
						{
							goto IL_0942;
						}
						_003C_003Ec__DisplayClass69_0 obj4 = _003C_003E8__1;
						_003C_003E1__state = -1;
						if (_003C_003E8__1 != null && (object)_003C_003E4__this != null)
						{
							if (obj4.id != selfActions.jerkId || !(selfActions.jerkSkeleton != null))
							{
								goto IL_0190;
							}
							if ((object)selfActions.jerkSkeleton != null)
							{
								GameObject gameObject = selfActions.jerkSkeleton.gameObject;
								if ((object)gameObject != null)
								{
									gameObject.SetActive(value: false);
									goto IL_0190;
								}
							}
						}
					}
					else
					{
						_003C_003E1__state = -1;
						if ((object)_003Crage_003E5__3 != null)
						{
							_003Crage_003E5__3.ClearPlayerLine();
							goto IL_04e6;
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					string text = LanguageManager.GetText("self_ejaculate_2");
					if ((object)_003Crage_003E5__3 != null)
					{
						_003Crage_003E5__3.ShowPlayerText(text);
						if ((object)_003Crage_003E5__3 != null)
						{
							IEnumerator enumerator = _003Crage_003E5__3.WaitLine();
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 3;
							goto IL_09ef;
						}
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass69_0 obj5 = new _003C_003Ec__DisplayClass69_0();
				_003C_003E8__1 = obj5;
				_003C_003Ec__DisplayClass69_0 obj6 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					obj6._003C_003E4__this = _003C_003E4__this;
					if ((object)_003C_003E4__this != null)
					{
						selfActions.ejaculating = true;
						if (!(reachAt > 0f))
						{
							goto IL_0394;
						}
						WaitForSeconds waitForSeconds = new WaitForSeconds(reachAt);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						goto IL_09ef;
					}
				}
			}
			goto IL_090b;
			IL_0190:
			selfActions.jerking = false;
			selfActions.jerkCut = true;
			if ((object)_003Cbody_003E5__2 != null)
			{
				_003Cbody_003E5__2.SetSequencePaused(paused: false);
			}
			selfActions.ejaculating = false;
			goto IL_0942;
			IL_0974:
			Skeleton skeleton;
			string suffix;
			Animation animation = FindJerkAnimation(skeleton.data, "Out", suffix);
			if (animation == null)
			{
				goto IL_07ed;
			}
			SkeletonGraphic jerkSkeleton = selfActions.jerkSkeleton;
			if ((object)selfActions.jerkSkeleton != null)
			{
				bool flag2 = !(0.01f < selfActions.ejaculationResetDuration);
				float num = 0.01f;
				if (!flag2)
				{
					num = selfActions.ejaculationResetDuration;
				}
				float timeScale = animation.duration / num;
				jerkSkeleton.timeScale = timeScale;
				if ((object)selfActions.jerkSkeleton != null)
				{
					AnimationState animationState = selfActions.jerkSkeleton.AnimationState;
					if (animationState != null)
					{
						TrackEntry trackEntry = animationState.SetAnimation(0, animation, loop: false);
						if (trackEntry != null)
						{
							trackEntry.mixDuration = 0f;
							AnimationState.TrackEntryDelegate value = (TrackEntry _) =>
							{
								SelfActions selfActions2 = _003C_003E8__1._003C_003E4__this;
								if (_003C_003E8__1.id == selfActions2.jerkId)
								{
									SelfActions selfActions3 = _003C_003E8__1._003C_003E4__this;
									if (selfActions3.jerkSkeleton != null)
									{
										SelfActions selfActions4 = _003C_003E8__1._003C_003E4__this;
										GameObject gameObject3 = selfActions4.jerkSkeleton.gameObject;
										gameObject3.SetActive(value: false);
									}
								}
							};
							trackEntry.Complete += value;
							goto IL_07ed;
						}
					}
				}
			}
			goto IL_090b;
			IL_04e6:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
			object obj7 = default;
			if (obj7 != null)
			{
				_ = 0;
				if ((object)_003C_003E4__this != null)
				{
					if ((object)MassageGaugeUI.Instance != null)
					{
						MassageGaugeUI.Instance.RefreshAll(immediate: false, selfActions.ejaculationResetDuration);
					}
					if (!(selfActions.jerkSkeleton != null))
					{
						goto IL_07ed;
					}
					if ((object)selfActions.jerkSkeleton != null)
					{
						GameObject gameObject2 = selfActions.jerkSkeleton.gameObject;
						if ((object)gameObject2 != null)
						{
							if (!gameObject2.activeInHierarchy)
							{
								goto IL_07ed;
							}
							if ((object)selfActions.jerkSkeleton != null)
							{
								skeleton = selfActions.jerkSkeleton.Skeleton;
								if (skeleton != null)
								{
									if (_003Cbody_003E5__2 != null)
									{
										BodyPoseController bodyPoseController = _003Cbody_003E5__2;
										if ((object)_003Cbody_003E5__2 == null)
										{
											goto IL_090b;
										}
										bool flag3 = bodyPoseController.CurrentPoseKind == BodyPoseController.PoseKind.Pose1;
										suffix = "_NoLeg";
										if (flag3)
										{
											goto IL_0974;
										}
									}
									suffix = "";
									goto IL_0974;
								}
							}
						}
					}
				}
			}
			goto IL_090b;
			IL_0942:
			return false;
			IL_07ed:
			WaitForSeconds waitForSeconds2 = new WaitForSeconds(selfActions.ejaculationResetDuration);
			_003C_003E2__current = waitForSeconds2;
			_003C_003E1__state = 4;
			goto IL_09ef;
			IL_090b:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0394:
			BodyPoseController bodyPoseController2 = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
			_003Cbody_003E5__2 = bodyPoseController2;
			if ((object)_003Cbody_003E5__2 != null)
			{
				_003Cbody_003E5__2.SetSequencePaused(paused: true);
			}
			_003C_003Ec__DisplayClass69_0 obj8 = _003C_003E8__1;
			if ((object)_003C_003E4__this != null)
			{
				int id = ++selfActions.jerkId;
				if (_003C_003E8__1 != null)
				{
					obj8.id = id;
					if (selfActions.jerkSkeleton != null)
					{
						SkeletonGraphic jerkSkeleton2 = selfActions.jerkSkeleton;
						if ((object)selfActions.jerkSkeleton == null)
						{
							goto IL_090b;
						}
						jerkSkeleton2.timeScale = 0f;
					}
					_003Crage_003E5__3 = RageReaction.Instance;
					if (_003Crage_003E5__3 == null)
					{
						goto IL_04e6;
					}
					if ((object)_003Crage_003E5__3 != null)
					{
						_003Crage_003E5__3.SetPlayerTextInstant("");
						string text2 = LanguageManager.GetText("self_ejaculate_1");
						if ((object)_003Crage_003E5__3 != null)
						{
							_003Crage_003E5__3.ShowPlayerText(text2);
							if ((object)_003Crage_003E5__3 != null)
							{
								IEnumerator enumerator2 = _003Crage_003E5__3.WaitLine();
								_003C_003E2__current = enumerator2;
								_003C_003E1__state = 2;
								goto IL_09ef;
							}
						}
					}
				}
			}
			goto IL_090b;
			IL_09ef:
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

	public const int MaxSuspicion = 3;

	[Header("Target")]
	[Tooltip("Target group (TargetGroupFader + CanvasGroup) holding the self-action target. Shown and hidden with every pose's targets")]
	[SerializeField]
	private TargetGroupFader targetGroup;

	[Header("Suspicion")]
	[Tooltip("Chance (%) that one self action raises Arin's suspicion by one step")]
	[Range(0f, 100f)]
	[SerializeField]
	private float raiseChance = 50f;

	[Tooltip("Chance (%) that one self action gets caught at suspicion 0 / 1 / 2 (step 3 is always 100%)")]
	[SerializeField]
	private float[] detectChanceByLevel = new float[3] { 5f, 15f, 30f };

	[Tooltip("Extra detect chance (%) for each self action placed right before it in the same combo")]
	[SerializeField]
	private float streakBonus;

	[Tooltip("Game minutes without change before suspicion drops one step")]
	[SerializeField]
	private float decayMinutes;

	[Header("Detect Chance Text")]
	[Tooltip("Text under the reject chance. Shown only when the combo has a self action")]
	[SerializeField]
	private Text detectChanceText;

	[SerializeField]
	private Color detectSafeColor;

	[SerializeField]
	private Color detectWarningColor;

	[SerializeField]
	private Color detectDangerColor;

	[SerializeField]
	private float detectWarningThreshold;

	[SerializeField]
	private float detectDangerThreshold;

	[Header("Suspicion Badge")]
	[Tooltip("Empty RectTransform where the suspicion circle is drawn (the circle fills it)")]
	[SerializeField]
	private RectTransform suspicionAnchor;

	[Tooltip("Circle color per step 0 / 1 / 2 / 3")]
	[SerializeField]
	private Color[] suspicionColors;

	[Header("Suspicion Panel (on hover)")]
	[SerializeField]
	private float panelWidth;

	[Tooltip("Panel pivot. (1,1) = panel's top-right sits at the offset point")]
	[SerializeField]
	private Vector2 panelPivot;

	[Tooltip("Panel position from the badge center")]
	[SerializeField]
	private Vector2 panelOffset;

	[Tooltip("Optional. Empty RectTransform placed in the scene where the hover panel should appear (the panel's pivot sits on its center). Empty = Panel Offset from the badge")]
	[SerializeField]
	private RectTransform panelAnchor;

	[SerializeField]
	private int panelTitleFontSize;

	[SerializeField]
	private int panelFontSize;

	[SerializeField]
	private Color panelColor;

	[SerializeField]
	private Color panelBorderColor;

	[SerializeField]
	private Color panelTextColor;

	[SerializeField]
	private Color panelBulletColor;

	[Header("Jerk Off Spine")]
	[Tooltip("Spine object for jerking off (In / Onani / Out, pose 1 uses the _NoLeg ones). Hidden except while that action plays")]
	[SerializeField]
	private SkeletonGraphic jerkSkeleton;

	[Tooltip("How many times Onani loops between In and Out")]
	[SerializeField]
	private int jerkStrokes;

	[Header("Ejaculation (demo)")]
	[Tooltip("Seconds the ejaculation gauge takes to drop back to 0")]
	[SerializeField]
	private float ejaculationResetDuration;

	private readonly List<int> pendingRaises;

	private int caughtIndex;

	private bool ejaculating;

	private bool lastExposed;

	private bool jerking;

	private int jerkId;

	private int jerkStrokeCount;

	private Animation caughtJerkOut;

	private bool jerkCut;

	private float jerkStrokeStart;

	private float jerkStrokeLength;

	private readonly List<string> comboKeys;

	private float lastSuspicionChange;

	private Image badgeCircle;

	private Text badgeNumber;

	private RectTransform panelContent;

	private static BodyPoseController body;

	public static SelfActions Instance { get; private set; }

	public RectTransform SuspicionAnchor => suspicionAnchor;

	private static MassageState State
	{
		get
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				return massageStateManager.State;
			}
			return (MassageState)(object)new NullReferenceException();
		}
	}

	private unsafe TooltipPanel.Style PanelStyle
	{
		get
		{
			//IL_005b: Expected native int or pointer, but got VT
			//IL_008e: Expected native int or pointer, but got VT
			//IL_009d: Expected native int or pointer, but got VT
			//IL_004d: Expected VT, but got I
			//IL_00d1: Expected native int or pointer, but got VT
			//IL_00e5: Expected native int or pointer, but got VT
			//IL_00f4: Expected native int or pointer, but got VT
			//IL_0103: Expected native int or pointer, but got VT
			//IL_0112: Expected native int or pointer, but got VT
			//IL_0121: Expected native int or pointer, but got VT
			//IL_0130: Expected native int or pointer, but got VT
			TooltipPanel.Style style = default;
			((TooltipPanel.Style*)(nint)style)->width = 0f;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			((TooltipPanel.Style*)(nint)style)->width = panelWidth;
			((TooltipPanel.Style*)(nint)style)->pivot = panelPivot;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rdx (SelfActions)+98]");
			_ = 0;
			Vector2 offset;
			if (!(panelAnchor != null))
			{
				offset = panelOffset;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rdx (SelfActions)+A0]");
				Vector2 vector = (Vector2)0;
			}
			else
			{
				Vector2 vector2 = default;
				Vector2 vector = vector2;
				offset = vector2;
			}
			((TooltipPanel.Style*)(nint)style)->offset = offset;
			((TooltipPanel.Style*)(nint)style)->titleFontSize = panelTitleFontSize;
			((TooltipPanel.Style*)(nint)style)->fontSize = panelFontSize;
			((TooltipPanel.Style*)(nint)style)->color = panelColor;
			((TooltipPanel.Style*)(nint)style)->borderColor = panelBorderColor;
			((TooltipPanel.Style*)(nint)style)->textColor = panelTextColor;
			((TooltipPanel.Style*)(nint)style)->bulletColor = panelBulletColor;
			return style;
		}
	}

	private void Awake()
	{
		Instance = this;
		Action value = RefreshBadge;
		LanguageManager.OnLanguageChanged += value;
	}

	private void OnDestroy()
	{
		Action value = RefreshBadge;
		LanguageManager.OnLanguageChanged -= value;
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void Update()
	{
		//IL_015d: Expected F4, but got I
		bool flag = IsExposed();
		if (flag != lastExposed)
		{
			lastExposed = flag;
			RefreshBadge();
		}
		if (!(MassageStateManager.Instance != null))
		{
			return;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		if (massageState.suspicion <= 0)
		{
			return;
		}
		if (ActionOrderManager.Instance != null)
		{
			ActionOrderManager actionOrderManager = ActionOrderManager.Instance;
			if (actionOrderManager.IsConfirming)
			{
				return;
			}
		}
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		float num = lastSuspicionChange - massageState2.time;
		if (!(decayMinutes > num))
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v222 @ rax_v25+38]");
			_ = -1;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v223 @ rax_v26+18]");
			lastSuspicionChange = 0f;
			RefreshBadge();
		}
	}

	private void Start()
	{
		BuildBadge();
		RefreshBadge();
		if (detectChanceText != null)
		{
			if (detectChanceText.TryGetComponent<LocalizedText>(out var component))
			{
				UnityEngine.Object.Destroy(component);
			}
			GameObject gameObject = detectChanceText.gameObject;
			gameObject.SetActive(value: false);
		}
		if (jerkSkeleton != null)
		{
			GameObject gameObject2 = jerkSkeleton.gameObject;
			gameObject2.SetActive(value: false);
		}
	}

	public void ShowTarget(float delay)
	{
		if (targetGroup != null && !SRouteMassage.IsOn && !MRouteMassage.IsOn)
		{
			targetGroup.Show(delay);
		}
	}

	public void HideTarget()
	{
		if (targetGroup != null)
		{
			targetGroup.Hide();
		}
	}

	public int PlanCombo(IReadOnlyList<MassageActionInfo> infos)
	{
		//IL_002d: Expected I4, but got I8
		//IL_0262: Expected I4, but got Obj
		List<int> list = pendingRaises;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rcx_v2 (System.Collections.Generic.List`1<System.Int32>)+1C]");
		_ = (nint)0 + (nint)1;
		_ = 0;
		caughtIndex = -1;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		int num = massageState.suspicion;
		bool[] array = AsleepAt(infos);
		bool flag = IsExposed();
		bool flag2 = false;
		bool flag3 = false;
		int num2 = 0;
		object obj = default;
		MassageActionInfo massageActionInfo = default;
		while (true)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
			if ((flag2 ? 1 : 0) < (nint)obj)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
				bool flag5;
				if (massageActionInfo.IsSelf)
				{
					if ((flag3 ? 1 : 0) >= array.Length)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rbx_v4 (System.Boolean)+20+v249 @ rax_v9 (System.Boolean[])]");
					if ((nint)0 == 0)
					{
						float num3 = UnityEngine.Random.Range(0f, 100f);
						float num4 = DetectChance(num, num2, flag);
						if (!(num4 > num3))
						{
							bool flag4 = num >= 3;
							float num5 = 100f;
							if (!flag4)
							{
								num4 = UnityEngine.Random.Range(0f, 100f);
								num5 = raiseChance;
								if (raiseChance > num4)
								{
									num++;
									pendingRaises.Add(flag3 ? 1 : 0);
								}
							}
							num2++;
							flag3 = (byte)((flag3 ? 1u : 0u) + 1u) != 0;
							flag5 = flag;
							flag2 = flag3;
							continue;
						}
						caughtIndex = (flag3 ? 1 : 0);
						goto IL_024d;
					}
				}
				else
				{
					num2 = 0;
				}
				bool flag6 = (byte)((flag3 ? 1u : 0u) + 1u) != 0;
				flag5 = flag3;
				flag2 = flag6;
				flag3 = flag6;
				continue;
			}
			goto IL_024d;
			IL_024d:
			return caughtIndex;
		}
		IndexOutOfRangeException ex = new IndexOutOfRangeException();
		return (int)ex;
	}

	private static bool[] AsleepAt(IReadOnlyList<MassageActionInfo> infos)
	{
		//IL_004e: Expected F4, but got I4
		//IL_0057: Expected F4, but got I4
		//IL_0060: Expected F4, but got I4
		//IL_02ba: Expected F4, but got I4
		//IL_0275: Expected F4, but got I4
		//IL_027e: Expected F4, but got I4
		//IL_019a: Expected Obj, but got I
		//IL_0229: Expected F4, but got I4
		//IL_0256: Expected F4, but got I4
		//IL_025e: Expected F4, but got I4
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
		object obj = default;
		bool[] array = new bool[obj];
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		float num = massageState.relaxation;
		float arousal = 0f;
		float num2 = 0f;
		float num3 = 0f;
		int num4 = 0;
		PartCondition partCondition = default;
		MassageState state = default;
		while (true)
		{
			int count = infos.Count;
			if (num3 < (float)count)
			{
				if (num4 >= array.Length)
				{
					break;
				}
				bool flag = num < 100f;
				bool flag2 = !flag;
				MassageActionInfo massageActionInfo = infos[num4];
				if (!massageActionInfo.IsSelf)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v119 @ rax_v19+28]");
					MassageLevelEffects.LevelEffect levelEffect = MassageLevelEffects.Get(0);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502750");
					bool flag3 = (object)partCondition == null;
					num2 = levelEffect.relaxation;
					if (!flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v120 @ rax_v27+18]");
						partCondition.ModifyEffect((string)0, ref num2, ref arousal);
					}
					bool flag4 = !(num2 > 0f);
					float num5 = num2;
					if (!flag4)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
						ArinMood.Mood mood = ArinMood.Get(state);
						Vector2 vector = ArinMood.Multiplier(mood);
						num5 = (float)vector * num2;
						num2 = num5;
					}
					float num6 = num5 + num;
					if (!(0f > num6))
					{
						bool flag5 = !(num6 > 200f);
						arousal = 0f;
						num = num6;
						if (!flag5)
						{
							num4++;
							arousal = 0f;
							num3 = num4;
							num = 200f;
							continue;
						}
					}
					else
					{
						arousal = 0f;
						num = 0f;
					}
				}
				num4++;
				num3 = num4;
				continue;
			}
			return array;
		}
		return (bool[])(object)new IndexOutOfRangeException();
	}

	public void SetComboKeys(List<string> keys)
	{
		List<string> list = comboKeys;
		int version = list._version + 1;
		list._version = version;
		list._size = 0;
		if (list._size > 0)
		{
			Array.Clear(list._items, 0, list._size);
		}
		((List<object>)(object)comboKeys).AddRange((IEnumerable<object>)keys);
	}

	private static bool IsExposed()
	{
		//IL_0106: Expected I4, but got Obj
		if (body == null)
		{
			BodyPoseController bodyPoseController = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
			body = bodyPoseController;
		}
		if (body != null)
		{
			BodyPoseController bodyPoseController2 = body;
			if ((object)body == null)
			{
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			if (bodyPoseController2.CurrentPoseKind == BodyPoseController.PoseKind.Pose2_1 || bodyPoseController2.CurrentPoseKind == BodyPoseController.PoseKind.Pose2_2)
			{
				return !bodyPoseController2.TowelOn;
			}
		}
		return false;
	}

	private float DetectChance(int level, int streak, bool exposed)
	{
		//IL_0097: Expected F4, but got I4
		//IL_00b9: Unknown result type (might be due to invalid IL or missing references)
		//IL_00be: Expected Obj, but got Unknown
		float num;
		if (!exposed && level < 3)
		{
			if (detectChanceByLevel != null)
			{
				float[] array = detectChanceByLevel;
				if (level < array.Length)
				{
					num = array[level];
					goto IL_00af;
				}
			}
			num = 0f;
			goto IL_00af;
		}
		return 100f;
		IL_00af:
		object obj = streak * streakBonus;
		float num2 = (float)obj + num;
		bool flag = !(100f > num2);
		float result = 100f;
		if (!flag)
		{
			result = num2;
		}
		return result;
	}

	public float GetDetectPercent(IReadOnlyList<MassageActionInfo> infos)
	{
		//IL_00d2: Expected F4, but got I4
		//IL_012e: Expected F4, but got I4
		//IL_02dc: Expected Obj, but got I4
		//IL_0302: Unknown result type (might be due to invalid IL or missing references)
		//IL_0307: Expected Obj, but got Unknown
		//IL_035a: Unknown result type (might be due to invalid IL or missing references)
		//IL_035f: Expected Obj, but got Unknown
		float[] array = new float[4];
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if ((object)MassageStateManager.Instance != null)
		{
			MassageState massageState = massageStateManager.State;
			if (massageStateManager.State != null)
			{
				int num = massageState.suspicion;
				if (massageState.suspicion >= 0)
				{
					if (num > 3)
					{
						num = 3;
					}
				}
				else
				{
					num = 0;
				}
				if (array != null)
				{
					if (num >= array.Length)
					{
						goto IL_0460;
					}
					array[num] = 1.0653532E+09f;
					bool[] array2 = AsleepAt(infos);
					bool flag = IsExposed();
					if (infos != null)
					{
						bool flag2 = false;
						bool flag3 = false;
						int num2 = 0;
						float num3 = 0f;
						object obj = default;
						MassageActionInfo massageActionInfo = default;
						while (true)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							if ((flag2 ? 1 : 0) < (nint)obj)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003CD0");
								if (massageActionInfo == null)
								{
									break;
								}
								if (massageActionInfo.IsSelf)
								{
									if (array2 == null)
									{
										break;
									}
									if ((flag3 ? 1 : 0) < array2.Length)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v119 @ rsi_v4 (System.Boolean)+20+v418 @ rax_v13 (System.Boolean[])]");
										if ((nint)0 != 0)
										{
											goto IL_046b;
										}
										int num4 = 0;
										while (num4 < array.Length)
										{
											float num5 = DetectChance(num4, num2, flag);
											float num6 = num5 * array[num4];
											float num7 = num6 / 100f;
											num3 += num7;
											if (num4 >= array.Length)
											{
												break;
											}
											int num8 = num4 + 1;
											num5 = array[num4] - num7;
											array[num4] = num5;
											bool flag4 = num8 <= 3;
											num4 = num8;
											if (flag4)
											{
												continue;
											}
											goto IL_02c1;
										}
									}
									goto IL_0460;
								}
								num2 = 0;
								goto IL_046b;
							}
							return num3 * 100f;
							IL_03a9:
							num2++;
							flag3 = (byte)((flag3 ? 1u : 0u) + 1u) != 0;
							bool flag5 = flag;
							flag2 = flag3;
							continue;
							IL_02c1:
							float num9 = raiseChance / 100f;
							object obj2 = 2;
							while ((nint)obj2 < array.Length)
							{
								float num10 = num9 * array[obj2];
								object obj3 = obj2 + 1;
								float num5 = array[obj2] - num10;
								array[obj2] = num5;
								if ((nint)obj3 >= array.Length)
								{
									break;
								}
								obj2--;
								float num11 = num10 + array[obj3];
								array[obj3] = num11;
								if ((nint)obj3 >= array.Length)
								{
									continue;
								}
								goto IL_03a9;
							}
							goto IL_0460;
							IL_046b:
							bool flag6 = (byte)((flag3 ? 1u : 0u) + 1u) != 0;
							flag5 = flag3;
							flag2 = flag6;
							flag3 = flag6;
						}
					}
				}
			}
		}
		throw new NullReferenceException();
		IL_0460:
		throw new IndexOutOfRangeException();
	}

	public unsafe void RefreshDetectChance(List<MassageActionInfo> infos)
	{
		//IL_016c: Expected VT, but got Ref
		if (!(detectChanceText != null))
		{
			return;
		}
		bool flag;
		if (infos == null)
		{
			flag = false;
		}
		else
		{
			Predicate<MassageActionInfo> match = _003C_003Ec._003C_003E9__64_0;
			if (_003C_003Ec._003C_003E9__64_0 == null)
			{
				match = (_003C_003Ec._003C_003E9__64_0 = (Predicate<object>)((MassageActionInfo i) =>
				{
					//IL_003d: Expected I4, but got Obj
					if (i == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					return i.IsSelf;
				}));
			}
			bool flag2 = infos.Exists(match);
			flag = flag2;
		}
		GameObject gameObject = detectChanceText.gameObject;
		gameObject.SetActive(flag);
		if (flag)
		{
			float detectPercent = GetDetectPercent(infos);
			string text = LanguageManager.GetText("detect_chance_label");
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			string text2 = $"{text} : {arg}%";
			detectChanceText.text = text2;
			if (!(detectPercent < detectDangerThreshold) || !(detectPercent < detectWarningThreshold))
			{
			}
			object obj = default;
			detectChanceText.color = (Color)(&obj);
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				detectChanceText.font = currentFont;
			}
		}
	}

	public float OnActionStarted(MassageActionInfo info, int index, float duration)
	{
		//IL_0137: Expected Obj, but got I4
		//IL_00ae: Expected Obj, but got I4
		//IL_04b7: Expected F4, but got I
		//IL_04c8: Invalid comparison between I and F4
		//IL_056f: Expected F4, but got I4
		if (info == null)
		{
			goto IL_064f;
		}
		if (!(info.key == "self_jerk"))
		{
			goto IL_01bd;
		}
		bool fromPrev;
		if (!jerkCut && index > 0)
		{
			List<string> list = comboKeys;
			if (comboKeys == null)
			{
				goto IL_064f;
			}
			object obj = index - 1;
			if ((nint)obj < list._size)
			{
				int index2 = index - 1;
				string text = comboKeys[index2];
				bool flag = text == info.key;
				fromPrev = flag;
				goto IL_0677;
			}
		}
		fromPrev = false;
		goto IL_0677;
		IL_01bd:
		if (pendingRaises != null)
		{
			if (!pendingRaises.Contains(index))
			{
				goto IL_02ea;
			}
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager.State;
				MassageStateManager massageStateManager2 = MassageStateManager.Instance;
				if ((object)MassageStateManager.Instance != null)
				{
					MassageState massageState2 = massageStateManager2.State;
					if (massageStateManager2.State != null)
					{
						int num = massageState2.suspicion + 1;
						if (num > 3)
						{
							num = 3;
						}
						if (massageStateManager.State != null)
						{
							massageState.suspicion = num;
							MassageStateManager massageStateManager3 = MassageStateManager.Instance;
							if ((object)MassageStateManager.Instance != null)
							{
								MassageState massageState3 = massageStateManager3.State;
								if (massageStateManager3.State != null)
								{
									lastSuspicionChange = massageState3.time;
									RefreshBadge();
									goto IL_02ea;
								}
							}
						}
					}
				}
			}
		}
		goto IL_064f;
		IL_0677:
		List<string> list2 = comboKeys;
		jerkCut = false;
		if (comboKeys != null)
		{
			object obj2 = index + 1;
			bool toNext;
			if ((nint)obj2 >= list2._size)
			{
				toNext = false;
			}
			else
			{
				int index3 = index + 1;
				string text2 = comboKeys[index3];
				toNext = text2 == info.key;
			}
			bool endless = default;
			PlayJerk(duration, fromPrev, toNext, endless);
			goto IL_01bd;
		}
		goto IL_064f;
		IL_0642:
		return duration;
		IL_07fb:
		_003CDemoEjaculation_003Ed__69 obj3 = new _003CDemoEjaculation_003Ed__69(0);
		float num2;
		if (obj3 != null)
		{
			obj3._003C_003E4__this = this;
			obj3.reachAt = num2;
			Coroutine coroutine = StartCoroutine(obj3);
			return num2;
		}
		goto IL_064f;
		IL_02ea:
		if (index != caughtIndex)
		{
			float m = info.m;
			if (info.m > 0f)
			{
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance == null || instance.nowPlayer == null)
				{
					goto IL_064f;
				}
				instance.nowPlayer.AddM(info.m);
				UnityEngine.Object.FindFirstObjectByType<UIManager>()?.UpdateSM();
			}
			m = info.ejaculation;
			if (!(info.ejaculation > 0f) || ejaculating)
			{
				goto IL_0642;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
			object obj4 = default;
			if (obj4 != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
				object obj5 = default;
				if (obj5 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v114 @ rax_v17+24]");
					float num3 = 0f + info.ejaculation;
					bool flag2 = !(100f > num3);
					m = 100f;
					if (!flag2)
					{
						m = num3;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
					object obj6 = default;
					if (obj6 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v116 @ rax_v19+24]");
						m = 0f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v116 @ rax_v19+24]");
						if (0f < 100f)
						{
							goto IL_0642;
						}
						float num4 = 100f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v114 @ rax_v17+24]");
						float num5 = num4 - 0f;
						float num6 = num5 / info.ejaculation;
						if (!(0f > num6))
						{
							bool flag3 = !(num6 > 1f);
							m = 1f;
							if (!flag3)
							{
								num6 = 1f;
								m = 1f;
							}
						}
						else
						{
							num6 = 0f;
						}
						if (info.key == "self_jerk")
						{
							m = jerkStrokeLength;
							if (jerkStrokeLength > 0f)
							{
								float num7 = num6 * jerkStrokeLength;
								num2 = num7 + jerkStrokeStart;
								goto IL_07fb;
							}
						}
						num2 = num6 * duration;
						goto IL_07fb;
					}
				}
			}
		}
		else
		{
			_003CCaughtDuringAction_003Ed__70 obj7 = new _003CCaughtDuringAction_003Ed__70(0);
			if (obj7 != null)
			{
				obj7._003C_003E4__this = this;
				obj7.duration = duration;
				Coroutine coroutine2 = StartCoroutine(obj7);
				goto IL_0642;
			}
		}
		goto IL_064f;
		IL_064f:
		throw new NullReferenceException();
	}

	private void PlayJerk(float duration, bool fromPrev, bool toNext, bool endless = false)
	{
		//IL_084d: Expected Obj, but got I4
		//IL_01a1: Expected Obj, but got I4
		//IL_01fc: Unknown result type (might be due to invalid IL or missing references)
		//IL_0201: Expected Obj, but got Unknown
		//IL_020e: Unknown result type (might be due to invalid IL or missing references)
		//IL_0213: Expected Obj, but got Unknown
		//IL_0220: Unknown result type (might be due to invalid IL or missing references)
		//IL_0225: Expected Obj, but got Unknown
		//IL_0247: Expected F4, but got I4
		//IL_0267: Expected F4, but got I4
		//IL_0299: Expected Obj, but got I4
		//IL_02ab: Unknown result type (might be due to invalid IL or missing references)
		//IL_02b0: Expected Obj, but got Unknown
		//IL_0957: Unknown result type (might be due to invalid IL or missing references)
		//IL_095c: Expected Obj, but got Unknown
		//IL_0343: Expected F4, but got I4
		//IL_0408: Expected F4, but got I4
		//IL_03ec: Expected Obj, but got I4
		//IL_03f5: Expected F4, but got I4
		//IL_04fc: Expected Obj, but got I4
		//IL_0612: Invalid comparison between F4 and Obj
		//IL_0629: Expected Obj, but got I4
		//IL_0540: Unknown result type (might be due to invalid IL or missing references)
		//IL_0545: Expected Obj, but got Unknown
		//IL_0648: Expected F4, but got I4
		jerkStrokeLength = 0f;
		if (!(jerkSkeleton != null))
		{
			return;
		}
		GameObject gameObject = jerkSkeleton.gameObject;
		gameObject.SetActive(value: true);
		Skeleton skeleton = jerkSkeleton.Skeleton;
		BodyPoseController bodyPoseController = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
		string text;
		if (bodyPoseController != null)
		{
			bool flag = bodyPoseController.CurrentPoseKind == BodyPoseController.PoseKind.Pose1;
			text = "_NoLeg";
			if (flag)
			{
				goto IL_0793;
			}
		}
		text = "";
		goto IL_0793;
		IL_0793:
		string animationName = "In" + text;
		Animation animation = skeleton.data.FindAnimation(animationName);
		bool flag2 = animation != null;
		Animation animation2 = animation;
		if (!flag2)
		{
			Animation animation3 = skeleton.data.FindAnimation("In");
			animation2 = animation3;
		}
		string animationName2 = "Onani" + text;
		Animation animation4 = skeleton.data.FindAnimation(animationName2);
		bool flag3 = animation4 != null;
		Animation animation5 = animation4;
		Animation animation6 = animation4;
		if (!flag3)
		{
			Animation animation7 = skeleton.data.FindAnimation("Onani");
			animation5 = animation7;
			animation6 = animation7;
		}
		string animationName3 = "Out" + text;
		Animation animation8 = skeleton.data.FindAnimation(animationName3);
		bool flag4 = animation8 != null;
		Animation animation9 = animation8;
		object obj = 0;
		SkeletonData data = skeleton.data;
		if (!flag4)
		{
			animation8 = skeleton.data.FindAnimation("Out");
			animation9 = animation8;
			obj = 0;
			data = skeleton.data;
		}
		if (animation2 != null && animation5 != null && animation8 != null)
		{
			object obj2 = jerkStrokes * animation5.duration;
			object obj3 = obj2 + animation2.duration;
			object obj4 = obj3 + animation8.duration;
			float num = ((!fromPrev) ? animation2.duration : 0f);
			float num2 = ((!toNext) ? animation8.duration : 0f);
			float num3 = num2 + num;
			bool flag5 = 0.01f > animation5.duration;
			float num4 = 0.01f;
			if (!flag5)
			{
				num4 = animation5.duration;
			}
			float num5 = (float)obj4 - num3;
			float num6 = num5 / num4;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			object obj5 = default;
			bool flag6 = (nint)obj5 >= 1;
			object obj6 = obj5;
			if (!flag6)
			{
				obj6 = 1;
			}
			float timeScale;
			if (duration > 0f)
			{
				object obj7 = obj6 * animation5.duration;
				float num7 = (float)obj7 + num3;
				timeScale = num7 / duration;
			}
			else
			{
				timeScale = 1f;
			}
			SkeletonGraphic skeletonGraphic = jerkSkeleton;
			skeletonGraphic.timeScale = timeScale;
			SkeletonGraphic skeletonGraphic2 = jerkSkeleton;
			bool flag7 = 0.0001f > skeletonGraphic2.timeScale;
			float num8 = 0.0001f;
			if (!flag7)
			{
				num8 = skeletonGraphic2.timeScale;
			}
			float num9 = ((!fromPrev) ? animation2.duration : 0f);
			float num10 = num9 / num8;
			jerkStrokeStart = num10;
			int num11 = jerkId + 1;
			object obj8 = obj6 * animation5.duration;
			jerking = true;
			jerkId = num11;
			float num12 = (float)obj8 / num8;
			jerkStrokeLength = num12;
			int id = num11;
			if (!fromPrev)
			{
				jerkStrokeCount = 0;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
			RageReaction rageReaction = default;
			RageReaction rage = rageReaction;
			AnimationState animationState = jerkSkeleton.AnimationState;
			TrackEntry trackEntry2;
			float num13;
			if (!fromPrev)
			{
				TrackEntry trackEntry = animationState.SetAnimation(0, animation2, loop: false);
				trackEntry.mixDuration = 0f;
				AnimationState.TrackEntryDelegate value = (TrackEntry _) =>
				{
					if ((object)rage != null)
					{
						string text5 = LanguageManager.GetText("self_jerk_in");
						rage.SetPlayerTextInstant(text5);
					}
				};
				trackEntry.Start += value;
				trackEntry2 = trackEntry;
				obj = 0;
				num13 = 0f;
			}
			else
			{
				trackEntry2 = null;
				num13 = 0f;
			}
			string text2 = LanguageManager.GetText("self_jerk_stroke_first");
			string first = text2;
			string text3 = LanguageManager.GetText("self_jerk_stroke_more");
			string more = text3;
			bool flag8 = obj6 == null;
			Animation animation10 = animation8;
			float delay = default;
			if (!flag8)
			{
				bool flag11;
				do
				{
					int num14 = ++jerkStrokeCount;
					bool flag9 = num14 >= 20;
					int num15 = 20;
					if (!flag9)
					{
						num15 = num14;
					}
					string line = first;
					bool flag10 = num15 <= 1;
					object obj9 = 1;
					if (!flag10)
					{
						do
						{
							string text4 = line + more;
							line = text4;
							obj9++;
						}
						while ((nint)obj9 < num15);
					}
					TrackEntry trackEntry3 = ((trackEntry2 != null) ? animationState.AddAnimation(0, animation6, loop: false, delay) : animationState.SetAnimation(0, animation6, loop: false));
					trackEntry3.mixDuration = 0f;
					AnimationState.TrackEntryDelegate value2 = (TrackEntry _) =>
					{
						if ((object)rage != null)
						{
							rage.SetPlayerTextInstant(line);
						}
					};
					trackEntry3.Start += value2;
					float num16 = num13 + 1f;
					flag11 = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num16) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6);
					trackEntry2 = trackEntry3;
					obj = 0;
				}
				while (flag11);
				animation10 = animation9;
				num13 = 0f;
			}
			object obj10 = default;
			if (obj10 == null)
			{
				if (toNext)
				{
					return;
				}
				TrackEntry trackEntry4 = animationState.AddAnimation(0, animation10, loop: false, delay);
				trackEntry4.mixDuration = num13;
				AnimationState.TrackEntryDelegate value3 = (TrackEntry _) =>
				{
					if ((object)rage != null)
					{
						string text5 = LanguageManager.GetText("self_jerk_out");
						rage.SetPlayerTextInstant(text5);
					}
				};
				trackEntry4.Start += value3;
				AnimationState.TrackEntryDelegate value4 = (TrackEntry _) =>
				{
					SelfActions selfActions = this;
					if (id == selfActions.jerkId)
					{
						SelfActions selfActions2 = this;
						selfActions2.jerking = false;
						if ((object)rage != null)
						{
							rage.ClearPlayerLine();
						}
						SelfActions selfActions3 = this;
						if (selfActions3.jerkSkeleton != null)
						{
							SelfActions selfActions4 = this;
							GameObject gameObject3 = selfActions4.jerkSkeleton.gameObject;
							gameObject3.SetActive(value: false);
						}
					}
				};
				trackEntry4.Complete += value4;
				return;
			}
			TrackEntry trackEntry5 = animationState.AddAnimation(0, animation6, loop: true, delay);
			trackEntry5.mixDuration = num13;
			AnimationState.TrackEntryDelegate value5 = (TrackEntry _) =>
			{
				//IL_0077: Expected Obj, but got I4
				//IL_00b4: Expected Obj, but got I4
				//IL_0158: Expected Obj, but got I4
				SelfActions selfActions = this;
				if (id != selfActions.jerkId)
				{
					return;
				}
				SelfActions selfActions2 = this;
				int num17 = ++selfActions2.jerkStrokeCount;
				string text5 = first;
				object obj11 = num17 - 20;
				bool flag12 = obj11 == null;
				if (num17 < 20)
				{
					object obj12 = num17 - 1;
					flag12 = obj12 == null;
					if (num17 <= 1)
					{
						goto IL_0114;
					}
				}
				else
				{
					num17 = 20;
				}
				string text6;
				object obj13;
				do
				{
					text6 = text5 + more;
					obj13 = !flag12;
					text5 = text6;
				}
				while (obj13 != null);
				text5 = text6;
				goto IL_0114;
				IL_0114:
				if ((object)rage != null)
				{
					rage.SetPlayerTextInstant(text5);
				}
			};
			trackEntry5.Complete += value5;
			caughtJerkOut = animation10;
		}
		else
		{
			Debug.LogWarning("[SelfActions] Jerk animations (In / Onani / Out) not found");
			GameObject gameObject2 = jerkSkeleton.gameObject;
			gameObject2.SetActive(value: false);
		}
	}

	public void StopCaughtJerk()
	{
		if (caughtJerkOut == null || !(jerkSkeleton != null))
		{
			return;
		}
		int id = ++jerkId;
		AnimationState animationState = jerkSkeleton.AnimationState;
		TrackEntry current = animationState.GetCurrent(0);
		if (current != null)
		{
			float trackComplete = current.TrackComplete;
		}
		float delay = default;
		TrackEntry trackEntry = animationState.AddAnimation(0, caughtJerkOut, loop: false, delay);
		trackEntry.mixDuration = 0f;
		AnimationState.TrackEntryDelegate value = (TrackEntry _) =>
		{
			SelfActions selfActions = this;
			if (id == selfActions.jerkId && (object)RageReaction.Instance != null)
			{
				RageReaction.Instance.ClearPlayerLine();
			}
		};
		trackEntry.Start += value;
		AnimationState.TrackEntryDelegate value2 = (TrackEntry _) =>
		{
			SelfActions selfActions = this;
			if (id == selfActions.jerkId)
			{
				SelfActions selfActions2 = this;
				selfActions2.jerking = false;
				SelfActions selfActions3 = this;
				if (selfActions3.jerkSkeleton != null)
				{
					SelfActions selfActions4 = this;
					GameObject gameObject = selfActions4.jerkSkeleton.gameObject;
					gameObject.SetActive(value: false);
				}
			}
		};
		trackEntry.Complete += value2;
		caughtJerkOut = null;
	}

	private static Animation FindJerkAnimation(SkeletonData data, string name, string suffix)
	{
		string animationName = name + suffix;
		if (data != null)
		{
			Animation animation = data.FindAnimation(animationName);
			if (animation == null)
			{
				animation = data.FindAnimation(name);
			}
			return animation;
		}
		return (Animation)(object)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CDemoEjaculation_003Ed__69))]
	private IEnumerator DemoEjaculation(float reachAt)
	{
		_003CDemoEjaculation_003Ed__69 obj = new _003CDemoEjaculation_003Ed__69(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.reachAt = reachAt;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CCaughtDuringAction_003Ed__70))]
	private IEnumerator CaughtDuringAction(float duration)
	{
		_003CCaughtDuringAction_003Ed__70 obj = new _003CCaughtDuringAction_003Ed__70(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.duration = duration;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CCaughtRoutine_003Ed__71))]
	public IEnumerator CaughtRoutine()
	{
		//yield-return decompiler failed: Assigned non-constant to iterator.state field
		return new _003CCaughtRoutine_003Ed__71(0);
	}

	private unsafe void BuildBadge()
	{
		//IL_0045: Expected VT, but got Obj
		//IL_0070: Expected VT, but got Obj
		//IL_0108: Expected VT, but got Obj
		//IL_00a3: Expected I, but got Obj
		//IL_00b3: Expected Obj, but got I
		//IL_00d9: Expected VT, but got Obj
		//IL_01d5: Expected VT, but got Obj
		//IL_0136: Expected I, but got Obj
		//IL_0146: Expected Obj, but got I
		//IL_0226: Expected VT, but got Obj
		//IL_0737: Expected I, but got Obj
		//IL_077f: Expected I, but got Obj
		//IL_079f: Expected F4, but got I
		//IL_028f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0294: Expected VT, but got Unknown
		//IL_0325: Expected VT, but got Ref
		//IL_034f: Invalid comparison between F4 and VT
		//IL_035d: Expected F4, but got VT
		//IL_07f9: Expected VT, but got Obj
		//IL_0817: Expected VT, but got F4
		//IL_03be: Expected VT, but got I
		//IL_0424: Expected VT, but got Obj
		//IL_084b: Expected I, but got Obj
		//IL_086b: Expected F4, but got I
		//IL_088a: Expected Obj, but got I
		//IL_08a1: Expected VT, but got Obj
		//IL_08cf: Expected I, but got Obj
		//IL_08ef: Expected F4, but got I
		//IL_0932: Expected Obj, but got VT
		//IL_0941: Expected VT, but got Obj
		//IL_0492: Expected Obj, but got I4
		//IL_04a1: Expected VT, but got Obj
		//IL_04e9: Expected Obj, but got I4
		//IL_04f8: Expected VT, but got Obj
		//IL_0548: Expected VT, but got Obj
		//IL_0588: Expected Obj, but got I
		//IL_0595: Expected VT, but got Obj
		//IL_05b0: Expected VT, but got Ref
		//IL_096e: Expected VT, but got I
		//IL_097e: Expected F4, but got I
		//IL_0990: Expected VT, but got Ref
		//IL_0629: Expected Obj, but got Ref
		//IL_0633: Expected VT, but got Obj
		//IL_0680: Expected Obj, but got I
		//IL_0688: Expected Obj, but got Ref
		//IL_0690: Expected VT, but got Obj
		if (!(suspicionAnchor != null))
		{
			return;
		}
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		Type[] array2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v561 @ rdx_v55 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				array2 = null;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v712 @ rdx_v53 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				array2 = null;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj4 = default;
					throw obj4;
				}
			}
			array[1] = typeFromHandle2;
			GameObject gameObject = new GameObject("SuspicionBadge", array);
			bool flag4 = (object)gameObject == null;
			int num3 = 0;
			text = "SuspicionBadge";
			array2 = array;
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag4)
			{
				Transform transform = gameObject.transform;
				bool flag5 = (object)transform == null;
				num3 = 0;
				text = (string)(object)typeof(RectTransform);
				array2 = array;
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
					num3 = 0;
					nint num4 = (nint)typeof(RectTransform);
					array2 = array;
					if (flag7)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						throw new IndexOutOfRangeException();
					}
					transform2.SetParent(suspicionAnchor, worldPositionStays: false);
					Vector2 vector = default;
					((RectTransform)transform2).anchorMin = vector;
					((RectTransform)transform2).anchorMax = vector;
					nint num5 = (nint)typeof(Vector2);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v887 @ rax_v36 (Il2CppClass<UnityEngine.Vector2>)+B8]");
					nint num6 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v888 @ rcx_v32 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
					float num7 = 0f;
					((RectTransform)transform2).offsetMax = vector;
					((RectTransform)transform2).offsetMin = vector;
					Image component = gameObject.GetComponent<Image>();
					runtimeTypeHandle = (RuntimeTypeHandle)(this + 328);
					badgeCircle = component;
					bool flag8 = (object)suspicionAnchor == null;
					Vector2 vector2 = vector;
					num3 = 0;
					text = (string)(object)suspicionAnchor;
					array2 = null;
					if (!flag8)
					{
						Rect rect = suspicionAnchor.rect;
						bool flag9 = (object)suspicionAnchor == null;
						vector2 = vector;
						num3 = 0;
						text = (string)(object)suspicionAnchor;
						array2 = null;
						Vector2 vector3 = default;
						runtimeTypeHandle = (RuntimeTypeHandle)(&vector3);
						if (!flag9)
						{
							Rect rect2 = suspicionAnchor.rect;
							bool flag10 = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)rect2.height) > System.Runtime.CompilerServices.Unsafe.As<Vector2, UIntPtr>(ref vector);
							float num8 = (float)vector;
							if (!flag10)
							{
								num8 = rect2.height;
							}
							num7 = num8 * 0.5f;
							RoundedSprite.Apply(badgeCircle, num7);
							runtimeTypeHandle = (RuntimeTypeHandle)badgeCircle;
							bool flag11 = (object)badgeCircle == null;
							vector2 = (Vector2)rect2.height;
							num3 = 0;
							text = (string)(object)suspicionAnchor;
							array2 = null;
							if (!flag11)
							{
								IntPtr value = runtimeTypeHandle.value;
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v921 @ r8_v17 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
								float num9 = num8 * 0.6f;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
								vector2 = (Vector2)0;
								int num10 = default;
								Color color = default;
								Font font = default;
								Text text2 = (badgeNumber = TooltipPanel.NewText("Number", transform2, "0", num10, color, font));
								bool flag12 = (object)badgeNumber == null;
								num3 = num10;
								text = (string)(object)text2;
								array2 = (Type[])(object)"0";
								runtimeTypeHandle = (RuntimeTypeHandle)badgeNumber;
								if (!flag12)
								{
									RectTransform rectTransform = badgeNumber.rectTransform;
									nint num11 = (nint)typeof(Vector2);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v411 @ rcx_v46 (Il2CppClass<UnityEngine.Vector2>)+B8]");
									nint num12 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v372 @ rdx_v34 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
									num7 = 0f;
									bool flag13 = (object)rectTransform == null;
									num3 = num10;
									text = (string)num12;
									array2 = (Type[])(object)"0";
									runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
									if (!flag13)
									{
										rectTransform.anchorMin = vector;
										rectTransform.anchorMax = vector;
										nint num13 = (nint)typeof(Vector2);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1003 @ rax_v56 (Il2CppClass<UnityEngine.Vector2>)+B8]");
										nint num14 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1004 @ rcx_v51 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
										num7 = 0f;
										rectTransform.offsetMax = vector;
										rectTransform.offsetMin = vector;
										bool flag14 = (object)badgeNumber == null;
										vector2 = vector;
										num3 = num10;
										text = (string)vector;
										array2 = null;
										runtimeTypeHandle = (RuntimeTypeHandle)badgeNumber;
										if (!flag14)
										{
											badgeNumber.fontStyle = FontStyle.Bold;
											bool flag15 = (object)badgeNumber == null;
											vector2 = vector;
											num3 = num10;
											text = (string)1;
											array2 = null;
											runtimeTypeHandle = (RuntimeTypeHandle)badgeNumber;
											if (!flag15)
											{
												badgeNumber.alignment = TextAnchor.MiddleCenter;
												bool flag16 = (object)badgeNumber == null;
												vector2 = vector;
												num3 = num10;
												text = (string)4;
												array2 = null;
												runtimeTypeHandle = (RuntimeTypeHandle)badgeNumber;
												if (!flag16)
												{
													GameObject gameObject2 = badgeNumber.gameObject;
													bool flag17 = (object)gameObject2 == null;
													vector2 = vector;
													num3 = num10;
													text = null;
													array2 = null;
													runtimeTypeHandle = (RuntimeTypeHandle)badgeNumber;
													if (!flag17)
													{
														Outline outline = gameObject2.AddComponent<Outline>();
														bool flag18 = (object)outline == null;
														vector2 = vector;
														num3 = num10;
														text = (string)0;
														array2 = null;
														runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
														if (!flag18)
														{
															outline.effectColor = (Color)(&vector3);
															outline.effectDistance = vector;
															if (panelAnchor != null)
															{
																transform2 = panelAnchor;
															}
															TooltipPanel.Style panelStyle = PanelStyle;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1071 @ rax_v68 (TooltipPanel+Style)+40]");
															vector2 = (Vector2)0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1071 @ rax_v68 (TooltipPanel+Style)+50]");
															num7 = 0f;
															object obj5 = default;
															RectTransform rectTransform2 = (panelContent = TooltipPanel.Build("SuspicionPanel", (RectTransform)transform2, (TooltipPanel.Style)(&obj5)));
															bool flag19 = (object)panelContent == null;
															num3 = 0;
															text = (string)(object)rectTransform2;
															array2 = (Type[])(&obj5);
															runtimeTypeHandle = (RuntimeTypeHandle)panelContent;
															if (!flag19)
															{
																GameObject tooltip = panelContent.gameObject;
																HoverTooltip hoverTooltip = gameObject.AddComponent<HoverTooltip>();
																bool flag20 = (object)hoverTooltip == null;
																num3 = 0;
																text = (string)0;
																array2 = (Type[])(&obj5);
																runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
																if (!flag20)
																{
																	hoverTooltip.SetTooltip(tooltip);
																	return;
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
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	private unsafe GameObject BuildPanel(RectTransform parent)
	{
		//IL_00a7: Expected VT, but got Ref
		bool flag = panelAnchor != null;
		bool flag2 = !flag;
		RectTransform parent2 = parent;
		if (!flag2)
		{
			parent2 = panelAnchor;
		}
		TooltipPanel.Style panelStyle = PanelStyle;
		object obj = default;
		RectTransform rectTransform = TooltipPanel.Build("SuspicionPanel", parent2, (TooltipPanel.Style)(&obj));
		panelContent = rectTransform;
		if ((object)panelContent != null)
		{
			return panelContent.gameObject;
		}
		return (GameObject)(object)new NullReferenceException();
	}

	private unsafe void FillPanel(int level, Font font)
	{
		//IL_0008: Expected Obj, but got Ref
		//IL_007a: Expected Obj, but got Ref
		//IL_00b3: Expected I, but got Obj
		//IL_0168: Unknown result type (might be due to invalid IL or missing references)
		//IL_016d: Expected Obj, but got Unknown
		//IL_0120: Expected I, but got Obj
		//IL_0130: Expected Obj, but got I
		//IL_01c7: Expected I, but got Obj
		//IL_01d7: Expected Obj, but got I
		//IL_033e: Unknown result type (might be due to invalid IL or missing references)
		//IL_0343: Expected Obj, but got Unknown
		//IL_02ee: Expected I, but got Obj
		//IL_02fe: Expected Obj, but got I
		//IL_03e5: Unknown result type (might be due to invalid IL or missing references)
		//IL_03ea: Expected Obj, but got Unknown
		//IL_02bd: Expected F4, but got I4
		//IL_039d: Expected I, but got Obj
		//IL_03ad: Expected Obj, but got I
		//IL_07d7: Expected F4, but got I4
		//IL_0444: Expected I, but got Obj
		//IL_0454: Expected Obj, but got I
		//IL_02d3: Expected F4, but got I4
		//IL_04f3: Expected Obj, but got I
		//IL_04fd: Expected Obj, but got I4
		//IL_0508: Expected Obj, but got I4
		//IL_0898: Unknown result type (might be due to invalid IL or missing references)
		//IL_089d: Expected Obj, but got Unknown
		//IL_0607: Expected Obj, but got I
		//IL_0607: Expected VT, but got Ref
		//IL_0614: Expected Obj, but got I4
		//IL_05bf: Expected VT, but got Ref
		//IL_05c8: Unknown result type (might be due to invalid IL or missing references)
		//IL_05cd: Expected Obj, but got Unknown
		//IL_08ee: Expected F4, but got VT
		//IL_092e: Expected VT, but got Ref
		//IL_0944: Unknown result type (might be due to invalid IL or missing references)
		//IL_0949: Expected Obj, but got Unknown
		//IL_064d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0652: Expected Obj, but got Unknown
		//IL_066f: Expected VT, but got I
		//IL_06e1: Expected VT, but got Ref
		//IL_06f1: Expected Obj, but got I
		object obj2 = default;
		object obj = (object)(&obj2);
		if (!(panelContent != null))
		{
			return;
		}
		TooltipPanel.Clear(panelContent);
		TooltipPanel.Style panelStyle = PanelStyle;
		string text = LanguageManager.GetText("suspicion_tooltip");
		object[] array = new object[6];
		object obj3 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 112));
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj4 = default;
		if (obj4 != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj5 = default;
			if (obj5 == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj6 = default;
				throw obj6;
			}
		}
		array[0] = obj4;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj7 = default;
		if (obj7 != null)
		{
			nint num2 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v644 @ rdx_v61 (Il2CppClass<System.Object[]>)+40]");
			object obj8 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj9 = default;
			bool flag = obj9 == null;
			object obj10 = obj7;
			if (flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj11 = default;
				throw obj11;
			}
		}
		object obj12 = array + 40;
		array[1] = obj7;
		float num3 = raiseChance;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj13 = default;
		if (obj13 != null)
		{
			nint num4 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v742 @ rdx_v59 (Il2CppClass<System.Object[]>)+40]");
			object obj14 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj15 = default;
			bool flag2 = obj15 == null;
			object obj16 = obj13;
			if (flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj17 = default;
				throw obj17;
			}
		}
		array[2] = obj13;
		float num5;
		if (!IsExposed() && level < 3)
		{
			if (detectChanceByLevel != null)
			{
				float[] array2 = detectChanceByLevel;
				if (level < array2.Length)
				{
					num5 = array2[level];
					goto IL_0795;
				}
			}
			num5 = 0f;
			goto IL_0795;
		}
		float num6 = 100f;
		goto IL_07e5;
		IL_07e5:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj18 = default;
		if (obj18 != null)
		{
			nint num7 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v989 @ rdx_v57 (Il2CppClass<System.Object[]>)+40]");
			object obj19 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj20 = default;
			bool flag3 = obj20 == null;
			num3 = num6;
			object obj21 = obj18;
			if (flag3)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj22 = default;
				throw obj22;
			}
		}
		object obj23 = array + 56;
		array[3] = obj18;
		num3 = streakBonus;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj24 = default;
		if (obj24 != null)
		{
			nint num8 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1149 @ rdx_v55 (Il2CppClass<System.Object[]>)+40]");
			object obj25 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj26 = default;
			bool flag4 = obj26 == null;
			object obj27 = obj24;
			if (flag4)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj28 = default;
				throw obj28;
			}
		}
		object obj29 = array + 64;
		array[4] = obj24;
		num3 = decayMinutes;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj30 = default;
		if (obj30 != null)
		{
			nint num9 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1179 @ rdx_v53 (Il2CppClass<System.Object[]>)+40]");
			object obj31 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj32 = default;
			bool flag5 = obj32 == null;
			object obj33 = obj30;
			if (flag5)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj34 = default;
				throw obj34;
			}
		}
		array[5] = obj30;
		string text2 = string.Format(text, array);
		string text3 = text2.Replace("\\n", "\n");
		string[] array3 = text3.Split('\n');
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1+80]");
		Font font2 = (Font)0;
		object obj35 = 0;
		object obj36 = 0;
		float width = default;
		float num11 = default;
		float num10;
		while ((nint)obj36 < array3.Length)
		{
			string text4 = array3[obj35].Trim();
			if (text4.Length != 0)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+20]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+30]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+40]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+50]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+58]");
				_ = 0;
				if (obj35 != null)
				{
					TooltipPanel.AddBullet(panelContent, text4, (TooltipPanel.Style)(&width), font2);
					obj35++;
					width = panelStyle.width;
					obj36 = obj35;
					continue;
				}
				RectTransform panel = panelContent;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1+80]");
				Transform row = TooltipPanel.AddTitle(panel, text4, (TooltipPanel.Style)(&width), (Font)0);
				object obj37 = 1;
				do
				{
					Color color;
					if (suspicionColors != null)
					{
						Color[] array4 = suspicionColors;
						if ((nint)obj37 < array4.Length)
						{
							object obj38 = obj37 + 2;
							object obj39 = obj38 + obj38;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1059 @ rcx_v57 (UnityEngine.Color[])+v1343 @ rax_v71*8]");
							color = (Color)0;
							goto IL_08cb;
						}
					}
					color = panelBulletColor;
					goto IL_08cb;
					IL_08cb:
					Color color2 = panelBorderColor;
					bool flag6 = (nint)obj37 <= level;
					num10 = (float)color;
					if (!flag6)
					{
						num10 = num11;
					}
					Color color3 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 64));
					TooltipPanel.AddDot(row, color3);
					obj37++;
				}
				while ((nint)obj37 <= 3);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+20]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+30]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+40]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+50]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v229 @ rax_v6 (TooltipPanel+Style)+58]");
				_ = 0;
				TooltipPanel.AddDivider(panelContent, (TooltipPanel.Style)(&width));
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1+80]");
				font2 = (Font)0;
				width = panelStyle.width;
			}
			obj35++;
			obj36 = obj35;
		}
		return;
		IL_0795:
		float num12 = streakBonus * 0f;
		float num13 = num12 + num5;
		bool flag7 = num13 > 100f;
		num6 = 100f;
		num10 = 0f;
		if (!flag7)
		{
			num6 = num13;
			num10 = 0f;
		}
		goto IL_07e5;
	}

	private static Text NewText(string name, Transform parent, string value, int size, Color color, Font font)
	{
		Color color2 = default;
		Font font2 = default;
		return TooltipPanel.NewText(name, parent, value, size, color2, font2);
	}

	private unsafe void RefreshBadge()
	{
		//IL_00df: Expected VT, but got Ref
		if (!(badgeCircle != null))
		{
			return;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		int num = massageState.suspicion;
		if (massageState.suspicion >= 0)
		{
			if (num > 3)
			{
				num = 3;
			}
		}
		else
		{
			num = 0;
		}
		if (suspicionColors != null)
		{
			Color[] array = suspicionColors;
			if (num < array.Length)
			{
				object obj = default;
				badgeCircle.color = (Color)(&obj);
			}
		}
		int level = default;
		string text = level.ToString();
		badgeNumber.text = text;
		Font currentFont = LanguageManager.GetCurrentFont();
		bool flag = currentFont == null;
		bool flag2 = !flag;
		Font font = currentFont;
		if (!flag2)
		{
			Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			font = builtinResource;
		}
		badgeNumber.font = font;
		FillPanel(level, font);
	}

	public SelfActions()
	{
		//IL_00b0: Expected Obj, but got I
		//IL_00c6: Expected Obj, but got I
		//IL_00dc: Expected Obj, but got I
		//IL_0146: Expected Obj, but got I
		//IL_0169: Expected Obj, but got I
		//IL_017f: Expected Obj, but got I
		//IL_01e9: Expected Obj, but got I
		//IL_020c: Expected Obj, but got I
		//IL_0222: Expected Obj, but got I
		//IL_028c: Expected Obj, but got I
		//IL_02af: Expected Obj, but got I
		//IL_02c5: Expected Obj, but got I
		//IL_0346: Expected VT, but got I4
		//IL_035b: Expected VT, but got I8
		//IL_0404: Expected I4, but got I8
		_ = 4290304756L;
		streakBonus = 10f;
		decayMinutes = 10f;
		_ = 4283409384L;
		Color color = default;
		detectSafeColor = color;
		_ = 4284700389L;
		detectWarningColor = color;
		detectWarningThreshold = 30f;
		detectDangerThreshold = 60f;
		detectDangerColor = color;
		Color[] array = new Color[4];
		_ = 4284507758L;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj = (nint)0 >> 8;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj2 = (nint)0 >> 16;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj3 = (nint)0 >> 24;
		float num = (float)obj / 255f;
		float num2 = (float)obj2 / 255f;
		float num3 = (float)obj3 / 255f;
		_ = 110f / 255f;
		_ = 4283417832L;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj4 = (nint)0 >> 8;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj5 = (nint)0 >> 16;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj6 = (nint)0 >> 24;
		float num4 = (float)obj5 / 255f;
		float num5 = (float)obj6 / 255f;
		float num6 = (float)obj4 / 255f;
		_ = 232f / 255f;
		_ = 4282354408L;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj7 = (nint)0 >> 8;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj8 = (nint)0 >> 16;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj9 = (nint)0 >> 24;
		float num7 = (float)obj8 / 255f;
		float num8 = (float)obj9 / 255f;
		float num9 = (float)obj7 / 255f;
		_ = 232f / 255f;
		_ = 4283647717L;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj10 = (nint)0 >> 8;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj11 = (nint)0 >> 16;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+10]");
		object obj12 = (nint)0 >> 24;
		float num10 = (float)obj11 / 255f;
		float num11 = (float)obj12 / 255f;
		float num12 = (float)obj10 / 255f;
		_ = 229f / 255f;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
		_ = 0;
		suspicionColors = array;
		_ = 4290961651L;
		panelWidth = 520f;
		panelPivot = (Vector2)1065353216;
		_ = 1065353216;
		panelOffset = (Vector2)3248488448L;
		_ = 3248488448L;
		panelTitleFontSize = 26;
		panelFontSize = 21;
		_ = 4281024090L;
		panelColor = color;
		_ = 4280166971L;
		panelBorderColor = color;
		_ = 4282018496L;
		panelTextColor = color;
		jerkStrokes = 8;
		ejaculationResetDuration = 1.5f;
		panelBulletColor = color;
		pendingRaises = new List<int>();
		caughtIndex = -1;
		comboKeys = new List<string>();
	}
}
