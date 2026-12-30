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
using WRMY.Lobby;

public class MassageEnding : MonoBehaviour
{
	public enum EndReason
	{
		Finished = 0,
		TimeUp = 1,
		Rage = 2,
		EarlyFinish = 3
	}

	private class ArinFader
	{
		public float factor = 1f;

		private readonly SkeletonGraphic graphic;

		private readonly Slot[] slots;

		private readonly float[] baseAlphas;

		public unsafe ArinFader(SkeletonGraphic graphic)
		{
			//IL_004c: Expected VT, but got Ref
			//IL_0083: Expected VT, but got Ref
			//IL_01fb: Expected Obj, but got I4
			//IL_0204: Expected Obj, but got I4
			//IL_0257: Unknown result type (might be due to invalid IL or missing references)
			//IL_025c: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			this.graphic = graphic;
			List<Slot> list = new List<Slot>();
			Skeleton skeleton = graphic.Skeleton;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
			ExposedList<object>.Enumerator enumerator = default;
			Slot slot = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					bool flag = slot == null;
					ExposedList<object>.Enumerator enumerator2 = (ExposedList<object>.Enumerator)(&enumerator);
					if (!flag)
					{
						SlotData data = slot.data;
						bool flag2 = slot.data == null;
						enumerator2 = (ExposedList<object>.Enumerator)(&enumerator);
						if (!flag2)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7236]");
							if ((nint)0 == 0)
							{
								_ = 1;
							}
							if (data.name != "BG")
							{
								if (data.name == null)
								{
									break;
								}
								if (!data.name.EndsWith("_BG") && data.name != "BG_End" && data.name != "pillow" && data.name != "FaceArea")
								{
									list.Add(slot);
								}
							}
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				((ExposedList<Slot>.Enumerator*)(&enumerator))->Dispose();
				Slot[] array = list.ToArray();
				slots = array;
				Slot[] array2 = slots;
				float[] array3 = new float[array2.Length];
				baseAlphas = array3;
				Slot[] array4 = slots;
				object obj = 0;
				object obj2 = 0;
				while ((nint)obj2 < array4.Length)
				{
					float[] array5 = baseAlphas;
					Slot[] array6 = slots;
					Slot slot2 = array6[obj];
					array5[obj] = slot2.a;
					obj++;
					array4 = slots;
					obj2 = obj;
				}
				UpdateBonesDelegate value = RestoreBase;
				graphic.BeforeApply += value;
				UpdateBonesDelegate value2 = ApplyFactor;
				graphic.UpdateLocal += value2;
				return;
			}
			throw new NullReferenceException();
		}

		public void Detach()
		{
			if (graphic != null)
			{
				UpdateBonesDelegate value = RestoreBase;
				graphic.BeforeApply -= value;
				UpdateBonesDelegate value2 = ApplyFactor;
				graphic.UpdateLocal -= value2;
			}
		}

		private static bool IsBackgroundSlot(string name)
		{
			//IL_00db: Expected I4, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7236]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (name != "BG")
			{
				if (name == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				if (!name.EndsWith("_BG") && name != "BG_End" && name != "pillow")
				{
					return name == "FaceArea";
				}
			}
			return true;
		}

		private void RestoreBase(ISkeletonAnimation animated)
		{
			//IL_0022: Expected Obj, but got I4
			//IL_002b: Expected Obj, but got I4
			//IL_005e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0063: Expected Obj, but got Unknown
			Slot[] array = slots;
			Slot[] array2 = slots;
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj < array.Length)
			{
				float[] array3 = baseAlphas;
				Slot slot = array2[obj2];
				object obj3 = obj2 + 1;
				slot.a = array3[obj2];
				array2 = slots;
				array = slots;
				obj = obj3;
				obj2 = obj3;
			}
		}

		private void ApplyFactor(ISkeletonAnimation animated)
		{
			//IL_0022: Expected Obj, but got I4
			//IL_002b: Expected Obj, but got I4
			//IL_00a8: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ad: Expected Obj, but got Unknown
			Slot[] array = slots;
			Slot[] array2 = slots;
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj < array.Length)
			{
				Slot slot = array2[obj2];
				float[] array3 = baseAlphas;
				array3[obj2] = slot.a;
				Slot[] array4 = slots;
				float[] array5 = baseAlphas;
				Slot slot2 = array4[obj2];
				object obj3 = obj2 + 1;
				float a = array5[obj2] * factor;
				slot2.a = a;
				array2 = slots;
				array = slots;
				obj = obj3;
				obj2 = obj3;
			}
		}
	}

	[CompilerGenerated]
	private sealed class _003CFadeForeverText_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Color color;

		public MassageEnding _003C_003E4__this;

		public Text text;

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
		public _003CFadeForeverText_003Ed__54(int _003C_003E1__state)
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
			//IL_003b: Expected I4, but got I8
			//IL_0047: Expected F4, but got I4
			//IL_007d: Expected I4, but got I8
			//IL_0154: Expected I4, but got Obj
			//IL_0141: Expected VT, but got Ref
			//IL_00fb: Expected VT, but got Ref
			MassageEnding massageEnding = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__2 = _003C_003E1__state;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0173;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				float num = unscaledDeltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
			}
			if ((object)_003C_003E4__this != null)
			{
				Color color = default;
				if (massageEnding.foreverLineFadeSeconds > _003Ct_003E5__2)
				{
					if ((object)text != null)
					{
						text.color = (Color)(&color);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)text != null)
				{
					text.color = (Color)(&color);
					goto IL_0173;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0173:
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
	private sealed class _003CFadeOutArin_003Ed__61 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageEnding _003C_003E4__this;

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
		public _003CFadeOutArin_003Ed__61(int _003C_003E1__state)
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
			//IL_01ce: Expected I4, but got I8
			//IL_02b2: Expected I4, but got Obj
			MassageEnding massageEnding = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (!(massageEnding.bodyPoseController != null))
					{
						goto IL_0119;
					}
					BodyPoseController bodyPoseController = massageEnding.bodyPoseController;
					if ((object)massageEnding.bodyPoseController != null)
					{
						_003C_003E4__this.AddFader(bodyPoseController.CurrentSkeleton);
						BodyPoseController bodyPoseController2 = massageEnding.bodyPoseController;
						if ((object)massageEnding.bodyPoseController != null)
						{
							if (bodyPoseController2.CurrentPoseKind == BodyPoseController.PoseKind.Pose2_1)
							{
								_003C_003E4__this.AddFader(bodyPoseController2.pose2_1HeadFace);
							}
							goto IL_0119;
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_029e;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_0211;
				}
			}
			goto IL_02a4;
			IL_0119:
			if (massageEnding.faceController != null)
			{
				FaceController faceController = massageEnding.faceController;
				if ((object)massageEnding.faceController == null)
				{
					goto IL_02a4;
				}
				_003C_003E4__this.AddFader(faceController.faceSkeleton);
			}
			_003Ct_003E5__2 = 0f;
			goto IL_0211;
			IL_029e:
			return false;
			IL_02a4:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0211:
			if (massageEnding.arinLeaveDuration > _003Ct_003E5__2)
			{
				float num2 = _003Ct_003E5__2 / massageEnding.arinLeaveDuration;
				float fadeFactor = 1f - num2;
				_003C_003E4__this.SetFadeFactor(fadeFactor);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			_003C_003E4__this.SetFadeFactor(0f);
			goto IL_029e;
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
	private sealed class _003CForeverEndingRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageEnding _003C_003E4__this;

		public bool toTitle;

		private GameObject _003Croot_003E5__2;

		private Image _003Cblack_003E5__3;

		private CanvasGroup _003CcolumnGroup_003E5__4;

		private List<Text> _003Clines_003E5__5;

		private Text _003CgameOver_003E5__6;

		private Text _003Chint_003E5__7;

		private SoundManager _003Csound_003E5__8;

		private float _003CbgmFrom_003E5__9;

		private float _003Cshown_003E5__10;

		private float _003Ct_003E5__11;

		private List<Text>.Enumerator _003C_003E7__wrap11;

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
		public _003CForeverEndingRoutine_003Ed__53(int _003C_003E1__state)
		{
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		unsafe void IDisposable.Dispose()
		{
			//IL_0065: Unknown result type (might be due to invalid IL or missing references)
			//IL_006a: Expected VT, but got Unknown
			//IL_0073: Expected Ref, but got VT
			//IL_002f: Expected Obj, but got I4
			if (_003C_003E1__state != -3)
			{
				object obj = _003C_003E1__state + -3;
				if ((nint)obj > 1)
				{
					return;
				}
			}
			_ = 4294967295L;
			object obj2 = default;
			List<Text>.Enumerator enumerator = (List<Text>.Enumerator)(obj2 + 120);
			((List<Text>.Enumerator*)enumerator)->Dispose();
		}

		private bool MoveNext()
		{
			//IL_004b: Expected Obj, but got I
			//IL_0012: Expected Obj, but got I8
			//IL_002c: Expected Obj, but got I8
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v49 @ stack_8_v2+10]");
			object obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v49 @ stack_8_v2+10]");
			if ((nint)0 <= (nint)10)
			{
				object obj2 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v69 @ r8_v1+590F70+v52 @ rax_v3*4]");
				object obj3 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v71 @ rcx_v3 (should have been resolved before IL gen)");
			}
			return false;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		private unsafe void _003C_003Em__Finally1()
		{
			//IL_0014: Expected I4, but got I8
			//IL_001a: Unknown result type (might be due to invalid IL or missing references)
			//IL_001f: Expected VT, but got Unknown
			//IL_0028: Expected Ref, but got VT
			_003C_003E1__state = -1;
			List<Text>.Enumerator enumerator = (List<Text>.Enumerator)(this + 120);
			((List<Text>.Enumerator*)enumerator)->Dispose();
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
	private sealed class _003CPlayRoutine_003Ed__41 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageEnding _003C_003E4__this;

		private EndReason _003Creason_003E5__2;

		private RageReaction _003Crage_003E5__3;

		private PlayerData _003CnowPlayer_003E5__4;

		private string _003Cprefix_003E5__5;

		private int _003Cn_003E5__6;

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
		public _003CPlayRoutine_003Ed__41(int _003C_003E1__state)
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
			//IL_0012: Expected Obj, but got I8
			//IL_002c: Expected Obj, but got I8
			while (true)
			{
				int num = _003C_003E1__state;
				if (_003C_003E1__state > 10)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v58 @ rdx_v1+593838+v33 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v60 @ rcx_v3 (should have been resolved before IL gen)");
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

	[CompilerGenerated]
	private sealed class _003CWaitForeverClick_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public float lockSeconds;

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
		public _003CWaitForeverClick_003Ed__55(int _003C_003E1__state)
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
			//IL_0093: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_0055: Expected I4, but got I8
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (flag || (nint)obj == 1)
				{
					_003C_003E1__state = -1;
					if (!ForeverClicked())
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 2;
						return true;
					}
				}
				return false;
			}
			_003C_003E1__state = -1;
			WaitForSecondsRealtime waitForSecondsRealtime = new WaitForSecondsRealtime(lockSeconds);
			_003C_003E2__current = waitForSecondsRealtime;
			_003C_003E1__state = 1;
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

	[Header("References")]
	[SerializeField]
	private ArinSlapManager slapManager;

	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private FaceController faceController;

	[SerializeField]
	private ResultPanel resultPanel;

	[SerializeField]
	private UIManager uiManager;

	[Header("Arin Leaves")]
	[Tooltip("Seconds for Arin to fade out (background slots stay)")]
	[SerializeField]
	private float arinLeaveDuration = 1.2f;

	[Tooltip("Seconds to wait on the empty room before the result panel")]
	[SerializeField]
	private float afterLeaveDelay = 0.6f;

	[Header("Early Finish")]
	[Tooltip("Finishing with more than this fraction of the session time left counts as quitting early (rank F)")]
	[SerializeField]
	private float earlyFinishRemainingRatio = 0.5f;

	[Header("Rank (massage performance)")]
	[SerializeField]
	private float pointsPerAction = 10f;

	[SerializeField]
	private float ragePenalty = 30f;

	[SerializeField]
	private float refusalPenalty = 10f;

	[Tooltip("Bonus for each stiff part relieved (PartCondition)")]
	[SerializeField]
	private float stiffBonus = 30f;

	[Tooltip("Minimum performance (% of the max) for each rank")]
	[SerializeField]
	private float rankS = 80f;

	[SerializeField]
	private float rankA = 60f;

	[SerializeField]
	private float rankB = 40f;

	[Header("Affection By Rank (temporary)")]
	[SerializeField]
	private float affectionS = 5f;

	[SerializeField]
	private float affectionA = 2f;

	[SerializeField]
	private float affectionB;

	[SerializeField]
	private float affectionC;

	[SerializeField]
	private float affectionF;

	[Header("Next Visit By Rank (days, min-max)")]
	[SerializeField]
	private Vector2Int visitS = (Vector2Int)3;

	[SerializeField]
	private Vector2Int visitA = (Vector2Int)6;

	[SerializeField]
	private Vector2Int visitB = (Vector2Int)13;

	[SerializeField]
	private Vector2Int visitC = (Vector2Int)29;

	[SerializeField]
	private Vector2Int visitF = (Vector2Int)80;

	private float startAffection;

	private float startS;

	private float startM;

	private bool isPlaying;

	private readonly List<ArinFader> faders;

	[Header("Rage Game Over (3rd walk-out) Epilogue")]
	[SerializeField]
	private float foreverFadeSeconds;

	[SerializeField]
	private float foreverLineFadeSeconds;

	[Tooltip("Seconds after a line appears before a click can move on")]
	[SerializeField]
	private float foreverLineLockSeconds;

	[SerializeField]
	private Color foreverTextColor;

	[SerializeField]
	private Color foreverGameOverColor;

	[SerializeField]
	private Color foreverHintColor;

	private bool foreverPlaying;

	public static MassageEnding Instance { get; private set; }

	public bool IsPlaying => isPlaying;

	private void Awake()
	{
		Instance = this;
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		ArinFader arinFader = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				if (arinFader == null)
				{
					break;
				}
				arinFader.Detach();
				continue;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			return;
		}
		throw new NullReferenceException();
	}

	private void Start()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		startAffection = nowPlayer.affection;
		startS = nowPlayer.s;
		startM = nowPlayer.m;
	}

	public void Play()
	{
		if (!isPlaying)
		{
			isPlaying = true;
			_003CPlayRoutine_003Ed__41 obj = new _003CPlayRoutine_003Ed__41(0);
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	[IteratorStateMachine(typeof(_003CPlayRoutine_003Ed__41))]
	private IEnumerator PlayRoutine()
	{
		_003CPlayRoutine_003Ed__41 obj = new _003CPlayRoutine_003Ed__41(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private static string LevelPrefix(string prefix, int level)
	{
		if (level > 1)
		{
			object arg = default;
			object arg2 = default;
			int num;
			object arg3 = default;
			do
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				string key = $"{prefix}_lv{arg}_1_arin";
				string text = LanguageManager.GetText(key);
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				string text2 = $"{prefix}_lv{arg2}_1_arin";
				if (text == text2)
				{
					num = level - 1;
					continue;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				return $"{prefix}_lv{arg3}";
			}
			while (num > 1);
		}
		return prefix + "_lv1";
	}

	private static string PickLine(string key)
	{
		//IL_0111: Expected Obj, but got I4
		//IL_00c7: Unknown result type (might be due to invalid IL or missing references)
		//IL_00cc: Expected I4, but got Unknown
		//IL_006f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0074: Expected Obj, but got Unknown
		//IL_0083: Expected Obj, but got I4
		//IL_008c: Expected Obj, but got I4
		object obj = 0;
		object arg = default;
		object arg2 = default;
		while (true)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string key2 = $"{key}_{arg}";
			string text = LanguageManager.GetText(key2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string text2 = $"{key}_{arg2}";
			if (!(text != text2))
			{
				break;
			}
			obj++;
			object obj2 = 1 + 1;
			object obj3 = 1;
			object obj4 = obj2;
		}
		if (obj == null)
		{
			return key;
		}
		int maxExclusive = obj + 1;
		int num = UnityEngine.Random.Range(1, maxExclusive);
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg3 = default;
		return $"{key}_{arg3}";
	}

	private void PlayAnnoyed(bool coverBody = true)
	{
		if (!(this.bodyPoseController != null))
		{
			return;
		}
		BodyPoseController bodyPoseController = this.bodyPoseController;
		if (!bodyPoseController.IsAnnoyed)
		{
			string pose1BodyAnimation;
			if (!(RageReaction.Instance != null))
			{
				pose1BodyAnimation = "Annoyed";
			}
			else
			{
				RageReaction rageReaction = RageReaction.Instance;
				pose1BodyAnimation = rageReaction.pose1BodyAnnoyedAnimation;
			}
			bodyPoseController.PlayAnnoyed(pose1BodyAnimation, coverBody);
		}
	}

	private void GoToLobby()
	{
		if (uiManager != null)
		{
			uiManager.FinishSession();
		}
	}

	[IteratorStateMachine(typeof(_003CForeverEndingRoutine_003Ed__53))]
	private IEnumerator ForeverEndingRoutine(bool toTitle)
	{
		_003CForeverEndingRoutine_003Ed__53 obj = new _003CForeverEndingRoutine_003Ed__53(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.toTitle = toTitle;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CFadeForeverText_003Ed__54))]
	private IEnumerator FadeForeverText(Text text, Color color)
	{
		//IL_0033: Expected VT, but got F4
		_003CFadeForeverText_003Ed__54 obj = new _003CFadeForeverText_003Ed__54(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.text = text;
			obj.color = (Color)color.r;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CWaitForeverClick_003Ed__55))]
	private static IEnumerator WaitForeverClick(float lockSeconds)
	{
		_003CWaitForeverClick_003Ed__55 obj = new _003CWaitForeverClick_003Ed__55(0);
		if (obj != null)
		{
			obj.lockSeconds = lockSeconds;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private static bool ForeverClicked()
	{
		if (!Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.Space))
		{
			return Input.GetKeyDown(KeyCode.Return);
		}
		return true;
	}

	private unsafe static Image NewForeverImage(Transform parent, Color color)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_003a: Expected VT, but got Obj
		//IL_006d: Expected I, but got Obj
		//IL_007d: Expected Obj, but got I
		//IL_009e: Expected VT, but got Obj
		//IL_00ef: Expected VT, but got Obj
		//IL_011d: Expected I, but got Obj
		//IL_012d: Expected Obj, but got I
		//IL_01bf: Expected I, but got Obj
		//IL_01c8: Expected Obj, but got I4
		//IL_01d9: Expected VT, but got Obj
		//IL_020b: Expected I, but got Obj
		//IL_0214: Expected Obj, but got I4
		//IL_022a: Expected VT, but got Obj
		//IL_0362: Expected I, but got Obj
		//IL_036b: Expected Obj, but got I4
		//IL_0379: Expected I, but got Obj
		//IL_03b9: Expected I, but got Obj
		//IL_029f: Expected I, but got Obj
		//IL_02a8: Expected Obj, but got I4
		//IL_02ae: Expected Obj, but got I
		//IL_02b6: Expected VT, but got Obj
		//IL_02d1: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag)
		{
			goto IL_02d6;
		}
		if ((object)typeFromHandle != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v180 @ rdx_v29 (Il2CppClass<System.Type[]>)+40]");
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v374 @ rdx_v27 (Il2CppClass<System.Type[]>)+40]");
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
				GameObject gameObject = new GameObject("Black", array);
				bool flag4 = (object)gameObject == null;
				nint num3 = (nint)array;
				object obj5 = 0;
				text = "Black";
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
							goto IL_031b;
						}
						transform2.SetParent(parent, worldPositionStays: false);
						Vector2 vector = default;
						((RectTransform)transform2).anchorMin = vector;
						((RectTransform)transform2).anchorMax = vector;
						nint num5 = (nint)typeof(Vector2);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v539 @ rax_v33 (Il2CppClass<UnityEngine.Vector2>)+B8]");
						nint num6 = 0;
						((RectTransform)transform2).offsetMax = vector;
						((RectTransform)transform2).offsetMin = vector;
						Image component = gameObject.GetComponent<Image>();
						bool flag8 = (object)component == null;
						num3 = unchecked((nint)null);
						obj5 = 0;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag8)
						{
							object obj6 = default;
							component.color = (Color)(&obj6);
							return component;
						}
					}
				}
				goto IL_02d6;
			}
		}
		goto IL_031b;
		IL_02d6:
		throw new NullReferenceException();
		IL_031b:
		return (Image)(object)new IndexOutOfRangeException();
	}

	private unsafe static Text NewForeverText(Transform parent, string value, int size, Color color, Font font)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_0042: Expected VT, but got Obj
		//IL_0075: Expected I, but got Obj
		//IL_0085: Expected Obj, but got I
		//IL_00ae: Expected VT, but got Obj
		//IL_00ff: Expected VT, but got Obj
		//IL_012d: Expected I, but got Obj
		//IL_013d: Expected Obj, but got I
		//IL_01d7: Expected I4, but got Obj
		//IL_01e0: Expected VT, but got I4
		//IL_01f1: Expected VT, but got Obj
		//IL_0223: Expected I4, but got Obj
		//IL_022c: Expected VT, but got I4
		//IL_0239: Expected VT, but got Obj
		//IL_028c: Expected VT, but got I4
		//IL_0292: Expected Obj, but got I
		//IL_029a: Expected VT, but got Obj
		//IL_0331: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		int num = size;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v157 @ rdx_v29 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				num = size;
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
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
				if ((object)typeFromHandle2 != null)
				{
					nint num3 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v340 @ rdx_v27 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					num = size;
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
					GameObject gameObject = new GameObject("Line", array);
					bool flag4 = (object)gameObject == null;
					num = (int)array;
					Color color2 = (Color)0;
					text = "Line";
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						num = (int)array;
						color2 = (Color)0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							transform.SetParent(parent, worldPositionStays: false);
							Text component = gameObject.GetComponent<Text>();
							bool flag6 = (object)component == null;
							num = 0;
							color2 = (Color)0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag6)
							{
								Font font2 = default;
								component.font = font2;
								component.fontSize = size;
								component.alignment = TextAnchor.MiddleCenter;
								component.horizontalOverflow = HorizontalWrapMode.Wrap;
								component.verticalOverflow = VerticalWrapMode.Overflow;
								component.raycastTarget = false;
								component.supportRichText = true;
								component.text = value;
								object obj5 = default;
								component.color = (Color)(&obj5);
								return component;
							}
						}
					}
					goto IL_0336;
				}
			}
			return (Text)(object)new IndexOutOfRangeException();
		}
		goto IL_0336;
		IL_0336:
		throw new NullReferenceException();
	}

	private float ApplyTweetBonus(out XwitterFeed.Mood mood)
	{
		//IL_01bd: Expected F4, but got I4
		DataManager instance = DataManager.instance;
		float num2;
		float num3;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			XwitterFeed.Mood mood2 = (XwitterFeed.Mood)(mood.value__ = (int)XwitterFeed.TakeMassageMood(instance.nowPlayer));
			if (mood2 == XwitterFeed.Mood.Good)
			{
				if (instance.nowPlayer == null)
				{
					goto IL_01c2;
				}
				if (nowPlayer.s > startS)
				{
					float num = nowPlayer.s - startS;
					float amount = num * 0.20000005f;
					instance.nowPlayer.AddS(amount);
					num2 = nowPlayer.s;
					num3 = nowPlayer.s;
					goto IL_01d7;
				}
			}
			if (mood2 == XwitterFeed.Mood.Bad)
			{
				if (instance.nowPlayer == null)
				{
					goto IL_01c2;
				}
				if (nowPlayer.m > startM)
				{
					float num4 = nowPlayer.m - startM;
					float amount2 = num4 * 0.20000005f;
					instance.nowPlayer.AddM(amount2);
					num2 = nowPlayer.m;
					num3 = nowPlayer.m;
					goto IL_01d7;
				}
			}
			return 0f;
		}
		goto IL_01c2;
		IL_01c2:
		throw new NullReferenceException();
		IL_01d7:
		return num2 - num3;
	}

	private ResultPanel.Data BuildResult(EndReason reason)
	{
		//IL_0f75: Expected I, but got Obj
		//IL_0060: Expected I, but got Obj
		//IL_00a6: Expected I, but got Obj
		//IL_0116: Expected I, but got Obj
		//IL_0ac2: Expected Obj, but got I4
		//IL_016c: Expected I, but got Obj
		//IL_01f7: Expected Obj, but got I4
		//IL_0c46: Expected Obj, but got I4
		//IL_01a4: Expected Obj, but got I
		//IL_01ad: Expected Obj, but got I4
		//IL_0227: Expected Obj, but got I
		//IL_0230: Unknown result type (might be due to invalid IL or missing references)
		//IL_0235: Expected Obj, but got Unknown
		//IL_023d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0242: Expected Obj, but got Unknown
		//IL_024f: Expected I, but got Obj
		//IL_01bb: Unknown result type (might be due to invalid IL or missing references)
		//IL_01c0: Expected Obj, but got Unknown
		//IL_02d8: Expected Obj, but got I4
		//IL_0286: Expected Obj, but got I
		//IL_0d28: Unknown result type (might be due to invalid IL or missing references)
		//IL_0d2d: Expected Obj, but got Unknown
		//IL_0d42: Unknown result type (might be due to invalid IL or missing references)
		//IL_0d47: Expected Obj, but got Unknown
		//IL_0d69: Unknown result type (might be due to invalid IL or missing references)
		//IL_0d6e: Expected Obj, but got Unknown
		//IL_0d90: Unknown result type (might be due to invalid IL or missing references)
		//IL_0d95: Expected Obj, but got Unknown
		//IL_048a: Expected Obj, but got I
		//IL_0493: Unknown result type (might be due to invalid IL or missing references)
		//IL_0498: Expected Obj, but got Unknown
		//IL_04a0: Unknown result type (might be due to invalid IL or missing references)
		//IL_04a5: Expected Obj, but got Unknown
		//IL_029c: Unknown result type (might be due to invalid IL or missing references)
		//IL_02a1: Expected Obj, but got Unknown
		//IL_0505: Expected Obj, but got I4
		//IL_030a: Expected I, but got Obj
		//IL_0341: Expected Obj, but got I
		//IL_0cc2: Expected Obj, but got I4
		//IL_04cd: Expected Obj, but got I
		//IL_04d6: Unknown result type (might be due to invalid IL or missing references)
		//IL_04db: Expected Obj, but got Unknown
		//IL_04e3: Unknown result type (might be due to invalid IL or missing references)
		//IL_04e8: Expected Obj, but got Unknown
		//IL_05b8: Expected F4, but got I4
		//IL_0560: Expected F4, but got I4
		//IL_0357: Unknown result type (might be due to invalid IL or missing references)
		//IL_035c: Expected Obj, but got Unknown
		//IL_0e40: Unknown result type (might be due to invalid IL or missing references)
		//IL_0e45: Expected Obj, but got Unknown
		//IL_040f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0414: Expected I, but got Unknown
		//IL_0421: Expected I4, but got Obj
		//IL_08d7: Expected F4, but got I4
		//IL_08e6: Expected I4, but got VT
		//IL_0925: Expected I4, but got VT
		//IL_09b2: Expected I4, but got VT
		//IL_0964: Expected I4, but got VT
		//IL_09a3: Expected I4, but got VT
		nint num = (nint)typeof(MassageStateManager);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ rax_v4 (Il2CppClass<MassageStateManager>)+B8]");
		nint num2 = 0;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState;
		ResultPanel.Data data;
		object obj2;
		object obj9;
		if ((object)MassageStateManager.Instance != null)
		{
			massageState = massageStateManager.State;
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				PlayerData nowPlayer = instance.nowPlayer;
				data = new ResultPanel.Data();
				bool flag = data == null;
				num2 = (nint)data;
				if (!flag)
				{
					data.reason = reason;
					data.affectionBefore = startAffection;
					bool flag2 = instance.nowPlayer == null;
					num2 = (nint)data;
					if (!flag2)
					{
						float sGain = nowPlayer.s - startS;
						data.sGain = sGain;
						float mGain = nowPlayer.m - startM;
						data.mGain = mGain;
						bool flag3 = massageStateManager.State == null;
						num2 = (nint)data;
						if (!flag3)
						{
							bool flag4 = massageState.rageCount >= 3;
							num2 = 3;
							if (!flag4)
							{
								num2 = massageState.rageCount;
							}
							data.rageCount = (int)num2;
							data.actionsDone = massageState.actionsDone;
							int successfulActions = massageState.actionsDone - massageState.actionsRejected;
							data.successfulActions = successfulActions;
							data.stiffRelieved = massageState.stiffRelieved;
							data.stiffTotal = massageState.stiffTotal;
							data.requestsObeyed = massageState.requestsObeyed;
							data.requestsGiven = massageState.requestsGiven;
							data.refusals = massageState.refusals;
							object obj = massageState.actionsDone - massageState.actionsRejected;
							float actionPoints = (float)obj * pointsPerAction;
							data.actionPoints = actionPoints;
							float stiffPoints = (float)massageState.stiffRelieved * stiffBonus;
							data.stiffPoints = stiffPoints;
							int num3 = -massageState.rageCount;
							float ragePoints = (float)num3 * ragePenalty;
							data.ragePoints = ragePoints;
							int num4 = -massageState.refusals;
							float refusalPoints = (float)num4 * refusalPenalty;
							data.refusalPoints = refusalPoints;
							data.sStart = startS;
							data.mStart = startM;
							data.sNow = nowPlayer.s;
							data.mNow = nowPlayer.m;
							data.smChoice = nowPlayer.smChoice;
							ResultPanel.LevelUp startLevels = (ResultPanel.LevelUp)(object)massageState.startLevels;
							if (massageState.startLevels != null)
							{
								nint num5 = (nint)startLevels;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v561 @ r10_v6 (Il2CppClass<ResultPanel+LevelUp>)+12E]");
								if ((nint)0 >= (nint)0)
								{
									goto IL_01e4;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v561 @ r10_v6 (Il2CppClass<ResultPanel+LevelUp>)+B0]");
								obj2 = 0;
								object obj3 = 0;
								while (true)
								{
									object obj4 = obj3 + obj3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v646 @ r8_v6+v605 @ rax_v111*8]");
									if (0 == (nint)typeof(IEnumerable<KeyValuePair<string, int>>))
									{
										break;
									}
									obj3++;
									object obj5 = obj3;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v561 @ r10_v6 (Il2CppClass<ResultPanel+LevelUp>)+12E]");
									if ((nint)obj5 < 0)
									{
										continue;
									}
									goto IL_01e4;
								}
								object obj6 = obj3 + obj3;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v646 @ r8_v6+8+v641 @ rcx_v82*8]");
								object obj7 = (nint)0 << 4;
								object obj8 = obj7 + 312;
								obj9 = obj8 + num5;
								goto IL_0c32;
							}
						}
					}
				}
			}
		}
		goto IL_09b7;
		IL_09b7:
		throw new NullReferenceException();
		IL_0c32:
		Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v647 @ rdx_v8] (should have been resolved before IL gen)");
		object obj10 = 0;
		ResultPanel.LevelUp levelUp = default;
		object obj20 = default;
		object obj21 = default;
		object obj31 = default;
		object obj32 = default;
		while (true)
		{
			object obj12;
			object obj19;
			if (levelUp != null)
			{
				nint num6 = (nint)levelUp;
				object obj11 = obj10;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v116 @ r10_v8 (Il2CppClass<ResultPanel+LevelUp>)+12E]");
				if ((nint)obj11 >= 0)
				{
					goto IL_02c5;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v116 @ r10_v8 (Il2CppClass<ResultPanel+LevelUp>)+B0]");
				obj12 = 0;
				object obj13 = obj10;
				while (true)
				{
					object obj14 = obj13 + obj13;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v352 @ r8_v8+v739 @ rax_v106*8]");
					if (0 == (nint)typeof(IEnumerator))
					{
						break;
					}
					obj13++;
					object obj15 = obj13;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v116 @ r10_v8 (Il2CppClass<ResultPanel+LevelUp>)+12E]");
					if ((nint)obj15 < 0)
					{
						continue;
					}
					goto IL_02c5;
				}
				object obj16 = obj13 + obj13;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v352 @ r8_v8+8+v771 @ rcx_v76*8]");
				object obj17 = (nint)0 << 4;
				object obj18 = obj17 + 312;
				obj19 = obj18 + num6;
				goto IL_0cdd;
			}
			throw new NullReferenceException();
			IL_02c5:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
			obj12 = 0;
			obj19 = obj20;
			goto IL_0cdd;
			IL_0cdd:
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v776 @ rdx_v12] (should have been resolved before IL gen)");
			if (obj21 == null)
			{
				break;
			}
			object obj30;
			if (levelUp != null)
			{
				nint num7 = (nint)levelUp;
				object obj22 = obj10;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v248 @ r10_v9 (Il2CppClass<ResultPanel+LevelUp>)+12E]");
				if ((nint)obj22 >= 0)
				{
					goto IL_0380;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v248 @ r10_v9 (Il2CppClass<ResultPanel+LevelUp>)+B0]");
				object obj23 = 0;
				object obj24 = obj10;
				while (true)
				{
					object obj25 = obj24 + obj24;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v815 @ r8_v33+v842 @ rax_v101*8]");
					if (0 == (nint)typeof(IEnumerator<KeyValuePair<string, int>>))
					{
						break;
					}
					obj24++;
					object obj26 = obj24;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v248 @ r10_v9 (Il2CppClass<ResultPanel+LevelUp>)+12E]");
					if ((nint)obj26 < 0)
					{
						continue;
					}
					goto IL_0380;
				}
				object obj27 = obj24 + obj24;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v815 @ r8_v33+8+v908 @ rcx_v70*8]");
				object obj28 = (nint)0 << 4;
				object obj29 = obj28 + 312;
				obj30 = obj29 + num7;
				goto IL_0d04;
			}
			throw new NullReferenceException();
			IL_0380:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
			obj30 = obj31;
			goto IL_0d04;
			IL_0d04:
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v913 @ r8_v26] (should have been resolved before IL gen)");
			int level = MassageProgress.GetLevel((string)obj32);
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
			if (level > (nint)obj32)
			{
				ResultPanel.LevelUp levelUp2 = new ResultPanel.LevelUp();
				if (levelUp2 == null)
				{
					throw new NullReferenceException();
				}
				levelUp2.part = (string)obj32;
				num2 = (nint)(levelUp2 + 16);
				levelUp2.from = (int)obj32;
				levelUp2.to = level;
				if (data.levelUps == null)
				{
					throw new NullReferenceException();
				}
				data.levelUps.Add(levelUp2);
			}
			obj10 = 0;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180566280");
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm6,dword ptr [r15+60h]\"");
		object obj33 = 0 * stiffBonus;
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm0,dword ptr [rdi+38h]\"");
		object obj34 = 0 * pointsPerAction;
		object obj35 = obj33 + obj34;
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm1,dword ptr [r15+4Ch]\"");
		object obj36 = 0 * ragePenalty;
		object obj37 = obj35 - obj36;
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm0,dword ptr [r15+6Ch]\"");
		object obj38 = 0 * refusalPenalty;
		object obj39 = obj37 - obj38;
		if (0 > (nint)obj39)
		{
			obj39 = 0;
		}
		float num8;
		if (!(ActionOrderManager.Instance != null))
		{
			num8 = 40f;
		}
		else
		{
			ActionOrderManager actionOrderManager = ActionOrderManager.Instance;
			if ((object)ActionOrderManager.Instance == null)
			{
				goto IL_09b7;
			}
			num8 = actionOrderManager.actionCostSeconds;
		}
		float num9 = massageState.totalTime - massageState.otherMinutes;
		if (0f > num9)
		{
			num9 = 0f;
		}
		float num10 = num9 * 60f;
		float num11 = num10 / num8;
		float num12 = num11 * pointsPerAction;
		float num14;
		if (num12 > 0f)
		{
			float num13 = (float)obj39 / num12;
			num14 = num13 * 100f;
			if (!(100f > num14))
			{
				num14 = 100f;
			}
		}
		else
		{
			num14 = 0f;
		}
		data.scorePercent = num14;
		object obj41 = default;
		object obj40 = obj41 + -2;
		if ((nint)obj40 > 1 && 0 < (nint)obj39)
		{
			if (!(num14 < rankS))
			{
				data.rank = "S";
			}
			else if (!(num14 < rankA))
			{
				data.rank = "A";
			}
			else
			{
				bool flag5 = num14 < rankB;
				string rank = "C";
				if (!flag5)
				{
					rank = "B";
				}
				data.rank = rank;
			}
		}
		else
		{
			data.rank = "F";
		}
		data.late = massageState.lateForMassage;
		if (~(massageState.lateForMassage ? 1u : 0u) == 0)
		{
			bool flag6 = data.rank != "S";
			string rank2 = "A";
			if (flag6)
			{
				bool flag7 = data.rank != "A";
				rank2 = "B";
				if (flag7)
				{
					bool flag8 = data.rank != "B";
					rank2 = "C";
					if (flag8)
					{
						rank2 = data.rank;
					}
				}
			}
			data.rank = rank2;
		}
		float delta;
		if (data.rank == "S")
		{
			delta = affectionS;
		}
		else if (data.rank == "A")
		{
			delta = affectionA;
		}
		else if (data.rank == "B")
		{
			delta = affectionB;
		}
		else
		{
			delta = ((!(data.rank == "C")) ? affectionF : affectionC);
		}
		float num15 = FertilityCycle.ScaleAffection(delta);
		bool isDemo = DataManager.IsDemo;
		bool flag9 = !isDemo;
		float num16 = 100f;
		if (!flag9)
		{
			bool flag10 = 20f > startAffection;
			num16 = 20f;
			if (!flag10)
			{
				num16 = startAffection;
			}
		}
		float num17 = num15 + startAffection;
		if (!(0f > num17))
		{
			if (num17 > num16)
			{
				num17 = num16;
			}
		}
		else
		{
			num17 = 0f;
		}
		data.affectionAfter = num17;
		int num18;
		if (data.rank == "S")
		{
			num18 = (int)visitS;
		}
		else if (data.rank == "A")
		{
			num18 = (int)visitA;
		}
		else if (data.rank == "B")
		{
			num18 = (int)visitB;
		}
		else
		{
			num18 = ((!(data.rank == "C")) ? ((int)visitF) : ((int)visitC));
		}
		int num19 = num18 >> 32;
		int maxExclusive = num19 + 1;
		int nextVisitDays = UnityEngine.Random.Range(num18, maxExclusive);
		data.nextVisitDays = nextVisitDays;
		return data;
		IL_01e4:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
		obj2 = 0;
		object obj42 = default;
		obj9 = obj42;
		goto IL_0c32;
	}

	[IteratorStateMachine(typeof(_003CFadeOutArin_003Ed__61))]
	private IEnumerator FadeOutArin()
	{
		_003CFadeOutArin_003Ed__61 obj = new _003CFadeOutArin_003Ed__61(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private void AddFader(SkeletonGraphic skeleton)
	{
		if (!(skeleton != null))
		{
			return;
		}
		Skeleton skeleton2 = skeleton.Skeleton;
		if (skeleton2 != null)
		{
			List<object> list = (List<object>)(object)faders;
			ArinFader arinFader = new ArinFader(skeleton);
			int version = list._version + 1;
			list._version = version;
			object[] items = list._items;
			if (list._size >= items.Length)
			{
				list.AddWithResize((object)arinFader);
				return;
			}
			int size = list._size + 1;
			list._size = size;
			int num = default;
			items[num] = arinFader;
		}
	}

	private void SetFadeFactor(float factor)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		object obj = default;
		do
		{
			if (!enumerator.MoveNext())
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
				return;
			}
		}
		while (obj != null);
		throw new NullReferenceException();
	}

	public MassageEnding()
	{
		//IL_0056: Expected VT, but got I4
		//IL_0061: Expected VT, but got I4
		//IL_006c: Expected VT, but got I4
		//IL_0077: Expected VT, but got I4
		//IL_0106: Expected VT, but got I4
		List<ArinFader> list = new List<ArinFader>();
		faders = list;
		foreverFadeSeconds = 1.5f;
		foreverLineFadeSeconds = 1.2f;
		foreverLineLockSeconds = 1f;
		Color color = default;
		foreverTextColor = color;
		foreverGameOverColor = color;
		foreverHintColor = color;
	}
}
