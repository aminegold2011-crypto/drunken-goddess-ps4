using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using WRMY.Lobby;

public class DialogueTrigger : MonoBehaviour
{
	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Action _003C_003E9__18_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal void _003COpeningDialogue_003Eb__18_0()
		{
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			nowPlayer.opening = true;
			DataManager.instance.AutoSave();
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass22_0
	{
		public PlayerData p;

		internal void _003CFirstMassageReview_003Eb__0()
		{
			PlayerData playerData = p;
			if (playerData.seenTutorials == null)
			{
				List<string> seenTutorials = new List<string>();
				playerData.seenTutorials = seenTutorials;
			}
			PlayerData playerData2 = p;
			if (!((List<object>)(object)playerData2.seenTutorials).Contains((object)"event:arin_first_massage_review"))
			{
				PlayerData playerData3 = p;
				playerData3.seenTutorials.Add("event:arin_first_massage_review");
			}
			DataManager.instance.AutoSave();
		}
	}

	[CompilerGenerated]
	private sealed class _003CAfterTimeSlotCard_003Ed__21 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Action start;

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
		public _003CAfterTimeSlotCard_003Ed__21(int _003C_003E1__state)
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
			//IL_009a: Expected I4, but got Obj
			if (_003C_003E1__state <= 1)
			{
				_003C_003E1__state = -1;
				if (TimeSlotCard.IsShowing)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				Action action = start;
				if (start == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v102.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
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
	private sealed class _003CFadeCharacterCoroutine_003Ed__41 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public bool fadeIn;

		public GameObject character;

		public DialogueTrigger _003C_003E4__this;

		private CanvasGroup _003CcanvasGroup_003E5__2;

		private float _003CelapsedTime_003E5__3;

		private float _003CstartAlpha_003E5__4;

		private float _003CtargetAlpha_003E5__5;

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
		public _003CFadeCharacterCoroutine_003Ed__41(int _003C_003E1__state)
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
			//IL_01f5: Expected I4, but got I8
			//IL_03ea: Expected I4, but got Obj
			//IL_02dc: Expected F4, but got I4
			//IL_017f: Expected F4, but got I4
			//IL_01a9: Expected F4, but got I4
			DialogueTrigger dialogueTrigger = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((fadeIn ? 1 : 0) != _003C_003E1__state)
				{
					if ((object)character == null)
					{
						goto IL_03dc;
					}
					if (!character.activeInHierarchy)
					{
						if ((object)character == null)
						{
							goto IL_03dc;
						}
						character.SetActive(value: true);
					}
				}
				if ((object)character != null)
				{
					CanvasGroup component = character.GetComponent<CanvasGroup>();
					_003CcanvasGroup_003E5__2 = component;
					if (_003CcanvasGroup_003E5__2 == null)
					{
						if ((object)character == null)
						{
							goto IL_03dc;
						}
						CanvasGroup canvasGroup = character.AddComponent<CanvasGroup>();
						_003CcanvasGroup_003E5__2 = canvasGroup;
					}
					bool flag = !fadeIn;
					_003CelapsedTime_003E5__3 = 0f;
					float num = (flag ? 1f : 0f);
					_003CstartAlpha_003E5__4 = num;
					float num2 = (flag ? 0f : 1f);
					_003CtargetAlpha_003E5__5 = num2;
					if ((object)_003CcanvasGroup_003E5__2 != null)
					{
						_003CcanvasGroup_003E5__2.alpha = _003CstartAlpha_003E5__4;
						goto IL_0457;
					}
				}
				goto IL_03dc;
			}
			if (_003C_003E1__state != 1)
			{
				goto IL_03ce;
			}
			_003C_003E1__state = -1;
			goto IL_0457;
			IL_0457:
			if ((object)_003C_003E4__this != null)
			{
				if (dialogueTrigger.fadeDuration > _003CelapsedTime_003E5__3)
				{
					float deltaTime = Time.deltaTime;
					float num3 = (_003CelapsedTime_003E5__3 = deltaTime + _003CelapsedTime_003E5__3) / dialogueTrigger.fadeDuration;
					float num4 = 1f - num3;
					float num5 = num4 * num4;
					float num6 = 1f - num5;
					if (!(0f > num6))
					{
						if (num6 > 1f)
						{
							num6 = 1f;
						}
					}
					else
					{
						num6 = 0f;
					}
					if ((object)_003CcanvasGroup_003E5__2 != null)
					{
						float num7 = _003CtargetAlpha_003E5__5 - _003CstartAlpha_003E5__4;
						float num8 = num7 * num6;
						float alpha = num8 + _003CstartAlpha_003E5__4;
						_003CcanvasGroup_003E5__2.alpha = alpha;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)_003CcanvasGroup_003E5__2 != null)
				{
					_003CcanvasGroup_003E5__2.alpha = _003CtargetAlpha_003E5__5;
					if (!fadeIn)
					{
						if ((object)character == null)
						{
							goto IL_03dc;
						}
						character.SetActive(value: false);
					}
					goto IL_03ce;
				}
			}
			goto IL_03dc;
			IL_03dc:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_03ce:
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
	private sealed class _003CLockedLockerSequence_003Ed__17 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public LockerData locker;

		public DialogueTrigger _003C_003E4__this;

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
		public _003CLockedLockerSequence_003Ed__17(int _003C_003E1__state)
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
			//IL_007e: Expected I4, but got I8
			//IL_012b: Expected I4, but got Obj
			DialogueTrigger dialogueTrigger = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				WaitForSeconds waitForSeconds = new WaitForSeconds(0.75f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E1__state == 1)
			{
				LockerData lockerData = locker;
				_003C_003E1__state = -1;
				if (locker == null || (object)_003C_003E4__this == null || (object)dialogueTrigger.soundManager == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				bool flag = lockerData.lockerType == LockerType.Metal;
				int index = 2;
				if (!flag)
				{
					index = 4;
				}
				dialogueTrigger.soundManager.PlaySE(index);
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
	private sealed class _003COpenableLockerSequence_003Ed__16 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public LockerData locker;

		public DialogueTrigger _003C_003E4__this;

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
		public _003COpenableLockerSequence_003Ed__16(int _003C_003E1__state)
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
			//IL_01fd: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_00d8: Expected I4, but got I8
			//IL_023a: Expected I4, but got Obj
			//IL_005c: Expected I4, but got I8
			DialogueTrigger dialogueTrigger = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj == 1)
					{
						LockerData lockerData = locker;
						_003C_003E1__state = -1;
						if (locker == null || (object)lockerData.lockerImage == null)
						{
							goto IL_022c;
						}
						lockerData.lockerImage.sprite = lockerData.closedSprite;
					}
					return false;
				}
				LockerData lockerData2 = locker;
				_003C_003E1__state = -1;
				if (locker != null && (object)lockerData2.lockerImage != null)
				{
					lockerData2.lockerImage.sprite = lockerData2.openSprite;
					LockerData lockerData3 = locker;
					if (locker != null && (object)_003C_003E4__this != null && (object)dialogueTrigger.soundManager != null)
					{
						bool flag2 = lockerData3.lockerType == LockerType.Metal;
						int index = 3;
						if (!flag2)
						{
							index = 5;
						}
						dialogueTrigger.soundManager.PlaySE(index);
						WaitForSeconds waitForSeconds = new WaitForSeconds(1.5f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
						return true;
					}
				}
				goto IL_022c;
			}
			_003C_003E1__state = -1;
			WaitForSeconds waitForSeconds2 = new WaitForSeconds(0.75f);
			_003C_003E2__current = waitForSeconds2;
			_003C_003E1__state = 1;
			return true;
			IL_022c:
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
	private sealed class _003CPlayBasketSoundDelayed_003Ed__45 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public DialogueTrigger _003C_003E4__this;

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
		public _003CPlayBasketSoundDelayed_003Ed__45(int _003C_003E1__state)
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
			//IL_0074: Expected I4, but got I8
			//IL_00e1: Expected I4, but got Obj
			DialogueTrigger dialogueTrigger = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				WaitForSeconds waitForSeconds = new WaitForSeconds(0.75f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null || (object)dialogueTrigger.soundManager == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				dialogueTrigger.soundManager.PlaySE(1);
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

	[Header("Standing CG")]
	[SerializeField]
	private GameObject Manager;

	[SerializeField]
	private GameObject Dana;

	[SerializeField]
	private GameObject Arin;

	[SerializeField]
	private GameObject Arin_SD;

	[Header("Locker System")]
	[SerializeField]
	private List<LockerData> lockers;

	[Header("Other Script References")]
	[SerializeField]
	private DialogueManager dialogueManager;

	[SerializeField]
	private FadeInOut fadeInOut;

	[SerializeField]
	private ArinController arinController;

	[SerializeField]
	private SoundManager soundManager;

	[Header("Fade Settings")]
	[SerializeField]
	private float fadeDuration;

	[Header("Stage Sounds (Loop / SE columns of Resources/Dialogue/*_stage.csv, by clip name)")]
	[SerializeField]
	private AudioClip[] stageSounds;

	private const string FirstMassageReviewKey = "event:arin_first_massage_review";

	[Header("Chat faces (StandingFace: eyebrow/eye/mouth/blush/contempt/angry)")]
	[SerializeField]
	private string danaChatFace;

	public AudioSource StageSESource
	{
		get
		{
			if (this.soundManager != null)
			{
				SoundManager soundManager = this.soundManager;
				if ((object)this.soundManager != null)
				{
					return soundManager.SE;
				}
				return (AudioSource)(object)new NullReferenceException();
			}
			return null;
		}
	}

	public AudioClip GetStageSound(string clipName)
	{
		//IL_0044: Expected Obj, but got I4
		//IL_004d: Expected Obj, but got I4
		//IL_0129: Unknown result type (might be due to invalid IL or missing references)
		//IL_012e: Expected Obj, but got Unknown
		if (stageSounds != null && !string.IsNullOrEmpty(clipName))
		{
			AudioClip[] array = stageSounds;
			bool flag = stageSounds == null;
			object obj = 0;
			object obj2 = 0;
			if (flag)
			{
				goto IL_017a;
			}
			for (; (nint)obj2 < array.Length; obj++, obj2 = obj)
			{
				if (!(array[obj] != null))
				{
					continue;
				}
				if ((object)array[obj] != null)
				{
					string a = array[obj].name;
					if (clipName != null)
					{
						string b = clipName.Trim();
						if (!string.Equals(a, b, StringComparison.OrdinalIgnoreCase))
						{
							continue;
						}
						return array[obj];
					}
				}
				goto IL_017a;
			}
		}
		return null;
		IL_017a:
		return (AudioClip)(object)new NullReferenceException();
	}

	public void Start()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (nowPlayer.opening)
		{
			DataManager instance2 = DataManager.instance;
			PlayerData nowPlayer2 = instance2.nowPlayer;
			if (nowPlayer2._shopState == 1 && nowPlayer2.lastMassageDay == nowPlayer2.daysSinceArinArrived && nowPlayer2.arinWentHomeDay != nowPlayer2.daysSinceArinArrived && (nowPlayer2.seenTutorials == null || !((List<object>)(object)nowPlayer2.seenTutorials).Contains((object)"event:arin_first_massage_review")))
			{
				Action start = FirstMassageReview;
				_003CAfterTimeSlotCard_003Ed__21 obj = new _003CAfterTimeSlotCard_003Ed__21(0);
				obj._003C_003E1__state = 0;
				obj.start = start;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}
		else
		{
			OpeningDialogue();
		}
	}

	private void OnLockerClicked(int lockerIndex)
	{
		//IL_0086: Expected I, but got Obj
		//IL_0073: Expected I, but got Obj
		LockerData lockerData = lockers[lockerIndex];
		if (!lockerData.canOpen)
		{
			nint num = (nint)typeof(_003CLockedLockerSequence_003Ed__17);
		}
		else
		{
			nint num = (nint)typeof(_003COpenableLockerSequence_003Ed__16);
		}
		IEnumerator routine = null;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		_ = 0;
		Coroutine coroutine = StartCoroutine(routine);
	}

	[IteratorStateMachine(typeof(_003COpenableLockerSequence_003Ed__16))]
	private IEnumerator OpenableLockerSequence(LockerData locker)
	{
		_003COpenableLockerSequence_003Ed__16 obj = new _003COpenableLockerSequence_003Ed__16(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.locker = locker;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CLockedLockerSequence_003Ed__17))]
	private IEnumerator LockedLockerSequence(LockerData locker)
	{
		_003CLockedLockerSequence_003Ed__17 obj = new _003CLockedLockerSequence_003Ed__17(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.locker = locker;
		return obj;
	}

	public unsafe void OpeningDialogue()
	{
		//IL_0653: Expected I, but got Obj
		//IL_065b: Expected I, but got Obj
		//IL_0562: Expected Obj, but got I
		//IL_0815: Expected I, but got Obj
		//IL_082b: Expected Obj, but got I
		//IL_083e: Expected Obj, but got I
		//IL_0451: Expected Obj, but got Ref
		//IL_046d: Expected Obj, but got Ref
		//IL_04a9: Expected Obj, but got Ref
		//IL_02d4: Expected Obj, but got I4
		//IL_072b: Expected I, but got Obj
		//IL_0748: Expected I, but got Obj
		//IL_0750: Expected Obj, but got Ref
		//IL_0766: Expected I, but got Obj
		//IL_027d: Expected Obj, but got I
		//IL_0708: Expected Obj, but got I
		//IL_0301: Expected Obj, but got I
		//IL_0318: Unknown result type (might be due to invalid IL or missing references)
		//IL_031d: Expected Obj, but got Unknown
		//IL_0337: Expected I, but got Obj
		//IL_0347: Expected Obj, but got I
		//IL_036d: Expected Obj, but got Ref
		//IL_0290: Unknown result type (might be due to invalid IL or missing references)
		//IL_0295: Expected Obj, but got Unknown
		//IL_03a1: Expected Obj, but got I
		//IL_03c8: Expected Obj, but got Ref
		//IL_0410: Expected Obj, but got Ref
		//IL_0444: Expected Obj, but got I
		UnityEngine.Object obj = ArinLobbyFlow.Instance;
		UnityEngine.Object obj2;
		Transform transform;
		if (ArinLobbyFlow.Instance != null)
		{
			bool flag = (object)ArinLobbyFlow.Instance == null;
			transform = null;
			obj2 = ArinLobbyFlow.Instance;
			if (flag)
			{
				goto IL_064b;
			}
			ArinLobbyFlow.Instance.PrepareDailyLook();
		}
		bool flag2 = Arin != null;
		bool flag3 = !flag2;
		transform = null;
		ArinStandingLook arinStandingLook3 = default;
		nint num2;
		nint num3;
		if (!flag3)
		{
			bool flag4 = (object)Arin == null;
			transform = null;
			obj2 = Arin;
			if (!flag4)
			{
				Transform transform2 = Arin.transform;
				bool flag5 = (object)transform2 == null;
				transform = null;
				obj2 = Arin;
				if (!flag5)
				{
					Transform parent = transform2.parent;
					bool flag6 = parent != null;
					bool flag7 = !flag6;
					transform = null;
					if (flag7)
					{
						goto IL_0696;
					}
					bool flag8 = (object)Arin == null;
					transform = null;
					obj2 = Arin;
					if (!flag8)
					{
						Transform transform3 = Arin.transform;
						bool flag9 = (object)transform3 == null;
						transform = null;
						obj2 = Arin;
						if (!flag9)
						{
							Transform parent2 = transform3.parent;
							bool flag10 = (object)parent2 == null;
							transform = null;
							obj2 = transform3;
							if (!flag10)
							{
								IEnumerator enumerator = parent2.GetEnumerator();
								object obj3 = default;
								object obj4 = default;
								Transform transform5 = default;
								object obj16 = default;
								object obj13;
								while (true)
								{
									object obj12;
									object obj6;
									if (obj3 != null)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
										if (obj4 == null)
										{
											break;
										}
										bool flag11 = obj3 == null;
										Transform transform4 = null;
										if (flag11)
										{
											goto IL_0675;
										}
										object obj5 = obj3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ r10_v9+12E]");
										if ((nint)0 >= (nint)0)
										{
											goto IL_02b9;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ r10_v9+B0]");
										obj6 = 0;
										ArinStandingLook arinStandingLook = null;
										while (true)
										{
											object obj7 = (object)arinStandingLook + (object)arinStandingLook;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v968 @ r8_v19+v901 @ rax_v73*8]");
											if (0 == (nint)typeof(IEnumerator))
											{
												break;
											}
											arinStandingLook = (ArinStandingLook)(arinStandingLook + 1);
											ArinStandingLook arinStandingLook2 = arinStandingLook;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ r10_v9+12E]");
											if ((nint)arinStandingLook2 < 0)
											{
												continue;
											}
											goto IL_02b9;
										}
										object obj8 = (object)arinStandingLook + (object)arinStandingLook;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v968 @ r8_v19+8+v960 @ rcx_v59*8]");
										object obj9 = (nint)0 + (nint)1;
										object obj10 = obj9 << 4;
										object obj11 = obj10 + 312;
										obj12 = obj11 + obj5;
										goto IL_0713;
									}
									throw new NullReferenceException();
									IL_0713:
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v967 @ rdx_v34] (should have been resolved before IL gen)");
									nint num = (nint)typeof(Transform);
									bool flag12 = (object)transform5 == null;
									num2 = (nint)typeof(IEnumerator);
									obj13 = (object)(&obj3);
									transform = transform5;
									num3 = (nint)typeof(Transform);
									Component typeFromHandle;
									if (!flag12)
									{
										num2 = (nint)transform5;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v389 @ rcx_v52 (Il2CppClass<UnityEngine.Transform>)+130]");
										object obj14 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v522 @ r9_v5 (Il2CppClass<System.Collections.IEnumerator>)+130]");
										nint num4 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v389 @ rcx_v52 (Il2CppClass<UnityEngine.Transform>)+130]");
										bool flag13 = num4 < 0;
										obj13 = (object)(&obj3);
										transform = transform5;
										typeFromHandle = (Component)(object)typeof(Transform);
										if (!flag13)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v522 @ r9_v5 (Il2CppClass<System.Collections.IEnumerator>)+C8]");
											object obj15 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v535 @ rax_v66+FFFFFFF8+v534 @ rax_v65*8]");
											bool flag14 = 0 != (nint)typeof(Transform);
											obj13 = (object)(&obj3);
											transform = transform5;
											typeFromHandle = (Component)(object)typeof(Transform);
											if (!flag14)
											{
												GameObject gameObject = transform5.gameObject;
												bool flag15 = (object)gameObject == null;
												obj13 = (object)(&obj3);
												transform = transform5;
												typeFromHandle = transform5;
												if (!flag15)
												{
													gameObject.SetActive(value: false);
													arinStandingLook3 = (ArinStandingLook)num2;
													continue;
												}
												throw new NullReferenceException();
											}
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
										goto IL_0675;
									}
									typeFromHandle = (Component)num3;
									throw new NullReferenceException();
									IL_0675:
									throw new NullReferenceException();
									IL_02b9:
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
									obj12 = obj16;
									obj6 = 1;
									goto IL_0713;
								}
								object obj17 = (object)(&obj3);
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
								object obj18 = (object)(&obj3);
								Transform transform6 = default;
								obj18 = transform6;
								if ((object)transform6 != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
								}
								obj13 = (object)(&obj3);
								transform = transform6;
								goto IL_0696;
							}
						}
					}
				}
			}
			goto IL_064b;
		}
		goto IL_0696;
		IL_064b:
		num2 = (nint)arinStandingLook3;
		num3 = (nint)obj2;
		throw new NullReferenceException();
		IL_0696:
		DialogueManager dialogueManager = this.dialogueManager;
		bool flag16 = (object)Arin == null;
		obj2 = Arin;
		if (!flag16)
		{
			Transform transform7 = Arin.transform;
			bool flag17 = (object)transform7 == null;
			obj2 = Arin;
			if (!flag17)
			{
				Transform parent3 = transform7.parent;
				ArinStandingLook arinStandingLook4;
				if (ArinLobbyFlow.Instance != null)
				{
					bool flag18 = (object)ArinLobbyFlow.Instance == null;
					transform = null;
					obj2 = ArinLobbyFlow.Instance;
					if (flag18)
					{
						goto IL_064b;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v64 @ rsi_v1 (UnityEngine.Object)+40]");
					arinStandingLook4 = (ArinStandingLook)0;
				}
				else
				{
					arinStandingLook4 = null;
				}
				GameObject arinSD = default;
				Action<int> onDialogueLineStart = OpeningStageScript.Events("Arin_opening_lobby", this, parent3, arinStandingLook4, arinSD);
				bool flag19 = (object)this.dialogueManager == null;
				arinStandingLook3 = arinStandingLook4;
				transform = parent3;
				obj2 = (UnityEngine.Object)(object)"Arin_opening_lobby";
				if (!flag19)
				{
					dialogueManager.OnDialogueLineStart = onDialogueLineStart;
					DialogueManager dialogueManager2 = this.dialogueManager;
					Action onDialogueEnd = _003C_003Ec._003C_003E9__18_0;
					bool flag20 = _003C_003Ec._003C_003E9__18_0 != null;
					arinStandingLook3 = arinStandingLook4;
					transform = parent3;
					obj2 = (UnityEngine.Object)(object)typeof(_003C_003Ec);
					if (!flag20)
					{
						Action action = (_003C_003Ec._003C_003E9__18_0 = () =>
						{
							DataManager instance = DataManager.instance;
							PlayerData nowPlayer = instance.nowPlayer;
							nowPlayer.opening = true;
							DataManager.instance.AutoSave();
						});
						nint num5 = (nint)typeof(_003C_003Ec);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v882 @ rax_v40 (Il2CppClass<DialogueTrigger+<>c>)+B8]");
						obj2 = (UnityEngine.Object)((nint)0 + (nint)8);
						onDialogueEnd = action;
						arinStandingLook3 = null;
						transform = (Transform)0;
					}
					if ((object)this.dialogueManager != null)
					{
						dialogueManager2.OnDialogueEnd = onDialogueEnd;
						bool flag21 = (object)this.dialogueManager == null;
						obj2 = this.dialogueManager;
						if (!flag21)
						{
							this.dialogueManager.ShowDialogue("Arin_opening_lobby");
							return;
						}
					}
				}
			}
		}
		goto IL_064b;
	}

	private bool FirstMassageReviewDue()
	{
		//IL_0111: Expected I4, but got Obj
		DataManager instance = DataManager.instance;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				if (nowPlayer._shopState == 1 && nowPlayer.lastMassageDay == nowPlayer.daysSinceArinArrived && nowPlayer.arinWentHomeDay != nowPlayer.daysSinceArinArrived)
				{
					if (nowPlayer.seenTutorials == null)
					{
						return true;
					}
					bool flag = ((List<object>)(object)nowPlayer.seenTutorials).Contains((object)"event:arin_first_massage_review");
					return (byte)((flag ? 1u : 0u) ^ 1u) != 0;
				}
				return false;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	[IteratorStateMachine(typeof(_003CAfterTimeSlotCard_003Ed__21))]
	private IEnumerator AfterTimeSlotCard(Action start)
	{
		_003CAfterTimeSlotCard_003Ed__21 obj = new _003CAfterTimeSlotCard_003Ed__21(0);
		obj._003C_003E1__state = 0;
		obj.start = start;
		return obj;
	}

	private unsafe void FirstMassageReview()
	{
		//IL_0669: Expected I, but got Obj
		//IL_06a4: Expected Obj, but got I
		//IL_0029: Expected Obj, but got I
		//IL_00b9: Expected Obj, but got I4
		//IL_0104: Expected Obj, but got I4
		//IL_0164: Expected Obj, but got I4
		//IL_0169: Expected I, but got Obj
		//IL_01a3: Expected Ref, but got F4
		//IL_01d1: Expected Obj, but got I4
		//IL_01d6: Expected I, but got Obj
		//IL_0210: Expected Ref, but got F4
		//IL_023b: Expected I, but got Obj
		//IL_039b: Expected Obj, but got I4
		//IL_03a4: Expected Obj, but got I4
		//IL_026b: Expected I, but got Obj
		//IL_02ab: Expected Obj, but got I4
		//IL_02b0: Expected I, but got Obj
		//IL_04b5: Unknown result type (might be due to invalid IL or missing references)
		//IL_04ba: Expected Obj, but got Unknown
		//IL_04e6: Expected Obj, but got I4
		//IL_03e5: Expected I, but got Obj
		//IL_03f5: Expected Obj, but got I
		//IL_0417: Expected Obj, but got I4
		//IL_0464: Expected I, but got Obj
		//IL_0474: Expected Obj, but got I
		//IL_0496: Expected Obj, but got I4
		//IL_06dc: Expected Obj, but got I4
		//IL_06e1: Expected I, but got Obj
		//IL_0760: Expected Obj, but got I4
		//IL_032e: Expected Obj, but got I4
		//IL_033d: Expected Obj, but got I4
		//IL_055a: Expected Obj, but got I4
		//IL_0569: Expected Obj, but got I4
		//IL_05b3: Expected Obj, but got I4
		//IL_05c2: Expected Obj, but got I4
		//IL_060b: Expected Obj, but got I4
		//IL_0610: Expected I, but got Obj
		_003C_003Ec__DisplayClass22_0 CS_0024_003C_003E8__locals12 = new _003C_003Ec__DisplayClass22_0();
		nint num = (nint)typeof(DataManager);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v58 @ rcx_v5 (Il2CppClass<DataManager>)+B8]");
		nint num2 = 0;
		DataManager instance = DataManager.instance;
		bool flag = (object)DataManager.instance == null;
		object obj = null;
		Action action = (Action)num2;
		if (!flag)
		{
			obj = instance.nowPlayer;
			bool flag2 = CS_0024_003C_003E8__locals12 == null;
			action = (Action)num2;
			if (!flag2)
			{
				CS_0024_003C_003E8__locals12.p = instance.nowPlayer;
				action = (Action)(object)this.dialogueManager;
				if ((object)this.dialogueManager != null)
				{
					((MulticastDelegate)action).delegates = null;
					DialogueManager dialogueManager = this.dialogueManager;
					Action action2 = () =>
					{
						PlayerData playerData = CS_0024_003C_003E8__locals12.p;
						if (playerData.seenTutorials == null)
						{
							List<string> seenTutorials = new List<string>();
							playerData.seenTutorials = seenTutorials;
						}
						PlayerData playerData2 = CS_0024_003C_003E8__locals12.p;
						if (!((List<object>)(object)playerData2.seenTutorials).Contains((object)"event:arin_first_massage_review"))
						{
							PlayerData playerData3 = CS_0024_003C_003E8__locals12.p;
							playerData3.seenTutorials.Add("event:arin_first_massage_review");
						}
						DataManager.instance.AutoSave();
					};
					bool flag3 = (object)this.dialogueManager == null;
					object obj2 = 0;
					nint num3 = 0;
					obj = CS_0024_003C_003E8__locals12;
					action = action2;
					if (!flag3)
					{
						dialogueManager.OnDialogueEnd = action2;
						bool flag4 = (object)this.dialogueManager == null;
						obj2 = 0;
						num3 = 0;
						obj = action2;
						action = (Action)(object)this.dialogueManager;
						if (!flag4)
						{
							this.dialogueManager.ShowDialogue("Arin/first_massage_review");
							action = (Action)(object)CS_0024_003C_003E8__locals12.p;
							bool flag5 = CS_0024_003C_003E8__locals12.p == null;
							obj2 = 0;
							num3 = unchecked((nint)null);
							obj = "Arin/first_massage_review";
							if (!flag5)
							{
								float num4 = (float)CS_0024_003C_003E8__locals12.p + 104f;
								string text = ((float*)num4)->ToString("0.#");
								action = (Action)(object)CS_0024_003C_003E8__locals12.p;
								bool flag6 = CS_0024_003C_003E8__locals12.p == null;
								obj2 = 0;
								num3 = unchecked((nint)null);
								obj = "0.#";
								if (!flag6)
								{
									float num5 = (float)CS_0024_003C_003E8__locals12.p + 108f;
									string text2 = ((float*)num5)->ToString("0.#");
									bool flag7 = text == "0";
									bool flag8 = !flag7;
									num3 = unchecked((nint)null);
									if (!flag8)
									{
										bool flag9 = text2 == "0";
										bool flag10 = !flag9;
										num3 = unchecked((nint)null);
										if (!flag10)
										{
											DialogueManager dialogueManager2 = this.dialogueManager;
											string dialogue = UIText.Get("dialogue.first_massage_review.zero");
											bool flag11 = (object)this.dialogueManager == null;
											obj2 = 0;
											num3 = unchecked((nint)null);
											obj = null;
											action = (Action)(object)"dialogue.first_massage_review.zero";
											if (!flag11)
											{
												action = (Action)(object)"dialogue.first_massage_review.zero";
												List<Dialogue> dialogues = dialogueManager2.dialogues;
												bool flag12 = dialogueManager2.dialogues == null;
												obj2 = 0;
												num3 = unchecked((nint)null);
												obj = null;
												if (!flag12)
												{
													if (dialogues._size <= 3)
													{
														return;
													}
													Dialogue dialogue2 = dialogueManager2.dialogues[3];
													bool flag13 = dialogue2 == null;
													obj2 = 0;
													num3 = 0;
													obj = 3;
													action = (Action)(object)dialogueManager2.dialogues;
													if (!flag13)
													{
														dialogue2.dialogue = dialogue;
														return;
													}
												}
											}
											goto IL_0645;
										}
									}
									DialogueManager dialogueManager3 = this.dialogueManager;
									object[] array = new object[2];
									bool flag14 = array == null;
									obj2 = 0;
									obj = 2;
									action = (Action)(object)typeof(object[]);
									if (!flag14)
									{
										if (text != null)
										{
											nint num6 = (nint)array;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v540 @ rdx_v29 (Il2CppClass<System.Object[]>)+40]");
											obj = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj3 = default;
											bool flag15 = obj3 == null;
											obj2 = 0;
											action = (Action)(object)text;
											if (flag15)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												string text3 = default;
												throw text3;
											}
										}
										array[0] = text;
										if (text2 != null)
										{
											nint num7 = (nint)array;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v592 @ rdx_v27 (Il2CppClass<System.Object[]>)+40]");
											object obj4 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj5 = default;
											bool flag16 = obj5 == null;
											obj2 = 0;
											string text4 = text2;
											if (flag16)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												object obj6 = default;
												throw obj6;
											}
										}
										action = (Action)(array + 40);
										array[1] = text2;
										bool flag17 = (object)this.dialogueManager == null;
										obj2 = 0;
										obj = text2;
										if (!flag17)
										{
											List<Dialogue> dialogues2 = dialogueManager3.dialogues;
											bool flag18 = dialogueManager3.dialogues == null;
											obj2 = 0;
											obj = text2;
											if (!flag18)
											{
												if (dialogues2._size <= 3)
												{
													return;
												}
												Dialogue dialogue3 = dialogueManager3.dialogues[3];
												bool flag19 = dialogueManager3.dialogues == null;
												obj2 = 0;
												num3 = 0;
												obj = 3;
												action = (Action)(object)dialogueManager3.dialogues;
												if (!flag19)
												{
													Dialogue dialogue4 = dialogueManager3.dialogues[3];
													bool flag20 = dialogue4 == null;
													obj2 = 0;
													num3 = 0;
													obj = 3;
													action = (Action)(object)dialogueManager3.dialogues;
													if (!flag20)
													{
														string dialogue5 = string.Format(dialogue4.dialogue, array);
														bool flag21 = dialogue3 == null;
														obj2 = 0;
														num3 = unchecked((nint)null);
														obj = array;
														action = (Action)(object)dialogue4.dialogue;
														if (!flag21)
														{
															dialogue3.dialogue = dialogue5;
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
		goto IL_0645;
		IL_0645:
		throw new NullReferenceException();
	}

	public void OpeningDanaDialogue()
	{
		FadeCharacter(Dana, fadeIn: true);
		DialogueManager dialogueManager = this.dialogueManager;
		Action<int> onDialogueLineStart = (int lineNumber) =>
		{
			if (lineNumber == 2)
			{
				FadeCharacter(Dana, fadeIn: false);
			}
		};
		dialogueManager.OnDialogueLineStart = onDialogueLineStart;
		this.dialogueManager.ShowDialogue("dana_washingMachine");
	}

	public void Chat_Dana()
	{
		ChatTable.Pick pick = ChatTable.Next("Dana");
		string text = pick.file;
		if (pick.file == null)
		{
			text = "Chat/Dana/1";
		}
		if (~(pick.showCharacter ? 1u : 0u) == 0)
		{
			StandingFace standingFace;
			if (Dana != null)
			{
				StandingFace component = Dana.GetComponent<StandingFace>();
				standingFace = component;
			}
			else
			{
				standingFace = null;
			}
			if (standingFace != null)
			{
				standingFace.SetFace(danaChatFace);
			}
			ChatStage.Begin("Dana");
			SpeakerFocus.Suspended = true;
			ShowCharacterFor(text, Dana);
			DialogueManager dialogueManager = this.dialogueManager;
			Transform transform = Dana.transform;
			Transform parent = transform.parent;
			GameObject arinSD = default;
			Action<int> onDialogueLineStart = OpeningStageScript.Events(text, this, parent, null, arinSD);
			dialogueManager.OnDialogueLineStart = onDialogueLineStart;
			DialogueManager dialogueManager2 = this.dialogueManager;
			Action onDialogueEnd = () =>
			{
				FadeCharacter(Dana, fadeIn: false);
			};
			dialogueManager2.OnDialogueEnd = onDialogueEnd;
		}
		else
		{
			DialogueManager dialogueManager3 = this.dialogueManager;
			dialogueManager3.OnDialogueLineStart = null;
			DialogueManager dialogueManager4 = this.dialogueManager;
			dialogueManager4.OnDialogueEnd = null;
		}
		this.dialogueManager.ShowDialogue(text);
	}

	public void Approach_Dana_Intro(Action onEnd)
	{
		SpeakerFocus.Suspended = true;
		ShowCharacterFor("Approach/Dana/intro", Dana);
		DialogueManager dialogueManager = this.dialogueManager;
		Transform transform = Dana.transform;
		Transform parent = transform.parent;
		GameObject arinSD = default;
		Action<int> onDialogueLineStart = OpeningStageScript.Events("Approach/Dana/intro", this, parent, null, arinSD);
		dialogueManager.OnDialogueLineStart = onDialogueLineStart;
		DialogueManager dialogueManager2 = this.dialogueManager;
		Action onDialogueEnd = () =>
		{
			DialogueTrigger dialogueTrigger = this;
			FadeCharacter(dialogueTrigger.Dana, fadeIn: false);
			Action action = onEnd;
			if (onEnd != null)
			{
				IntPtr invoke_impl = ((Delegate)action).invoke_impl;
				IntPtr method = ((Delegate)action).method;
				IntPtr method_code = ((Delegate)action).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v37 @ rax_v3 (System.IntPtr) (should have been resolved before IL gen)");
			}
		};
		dialogueManager2.OnDialogueEnd = onDialogueEnd;
		this.dialogueManager.ShowDialogue("Approach/Dana/intro");
	}

	public void Dana_PotBroken(Action onEnd)
	{
		SpeakerFocus.Suspended = true;
		ShowCharacterFor("Lobby/pot_broken", Dana);
		DialogueManager dialogueManager = this.dialogueManager;
		Transform transform = Dana.transform;
		Transform parent = transform.parent;
		GameObject arinSD = default;
		Action<int> onDialogueLineStart = OpeningStageScript.Events("Lobby/pot_broken", this, parent, null, arinSD);
		dialogueManager.OnDialogueLineStart = onDialogueLineStart;
		DialogueManager dialogueManager2 = this.dialogueManager;
		Action onDialogueEnd = () =>
		{
			DialogueTrigger dialogueTrigger = this;
			FadeCharacter(dialogueTrigger.Dana, fadeIn: false);
			Action action = onEnd;
			if (onEnd != null)
			{
				IntPtr invoke_impl = ((Delegate)action).invoke_impl;
				IntPtr method = ((Delegate)action).method;
				IntPtr method_code = ((Delegate)action).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v37 @ rax_v3 (System.IntPtr) (should have been resolved before IL gen)");
			}
		};
		dialogueManager2.OnDialogueEnd = onDialogueEnd;
		this.dialogueManager.ShowDialogue("Lobby/pot_broken");
	}

	public void Arin_LobbyTalk(string file)
	{
		//IL_00a9: Expected Obj, but got I
		UnityEngine.Object obj = ArinLobbyFlow.Instance;
		if (ArinLobbyFlow.Instance != null)
		{
			ArinLobbyFlow.Instance.PrepareLobbyTalk();
		}
		DialogueManager dialogueManager = this.dialogueManager;
		Transform transform = Arin.transform;
		Transform parent = transform.parent;
		ArinStandingLook arinLook;
		if (ArinLobbyFlow.Instance != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v53 @ rbx_v1 (UnityEngine.Object)+40]");
			arinLook = (ArinStandingLook)0;
		}
		else
		{
			arinLook = null;
		}
		GameObject arinSD = default;
		Action<int> onDialogueLineStart = OpeningStageScript.Events(file, this, parent, arinLook, arinSD);
		dialogueManager.OnDialogueLineStart = onDialogueLineStart;
		ShowCharacterFor(file, Arin);
		DialogueManager dialogueManager2 = this.dialogueManager;
		Action onDialogueEnd = () =>
		{
			FadeCharacter(Arin, fadeIn: false);
		};
		dialogueManager2.OnDialogueEnd = onDialogueEnd;
		this.dialogueManager.ShowDialogue(file);
	}

	public void Dana_LobbyTalk(string file)
	{
		SpeakerFocus.Suspended = true;
		ShowCharacterFor(file, Dana);
		DialogueManager dialogueManager = this.dialogueManager;
		Transform transform = Dana.transform;
		Transform parent = transform.parent;
		GameObject arinSD = default;
		Action<int> onDialogueLineStart = OpeningStageScript.Events(file, this, parent, null, arinSD);
		dialogueManager.OnDialogueLineStart = onDialogueLineStart;
		DialogueManager dialogueManager2 = this.dialogueManager;
		Action onDialogueEnd = () =>
		{
			FadeCharacter(Dana, fadeIn: false);
		};
		dialogueManager2.OnDialogueEnd = onDialogueEnd;
		this.dialogueManager.ShowDialogue(file);
	}

	public void Dana_LaundryTalk(string file, Action onEnd = null, bool snapOut = false)
	{
		Transform transform = Dana.transform;
		Transform parent = transform.parent;
		Transform cgRoot = parent;
		Transform transform2 = cgRoot.Find("DanaLaundry");
		GameObject gameObject = ((!(transform2 != null)) ? Dana : transform2.gameObject);
		GameObject who = gameObject;
		SpeakerFocus.Suspended = true;
		Transform parent2 = cgRoot.parent;
		DialogueSideLayout.Begin(parent2);
		ShowCharacterFor(file, who);
		DialogueManager dialogueManager = this.dialogueManager;
		GameObject arinSD = default;
		Action<int> onDialogueLineStart = OpeningStageScript.Events(file, this, cgRoot, null, arinSD);
		dialogueManager.OnDialogueLineStart = onDialogueLineStart;
		DialogueManager dialogueManager2 = this.dialogueManager;
		Action onDialogueEnd = () =>
		{
			Transform parent3 = cgRoot.parent;
			DialogueSideLayout.End(parent3);
			if (!snapOut)
			{
				FadeCharacter(who, fadeIn: false);
				bool flag = false;
			}
			else
			{
				CanvasGroup component = who.GetComponent<CanvasGroup>();
				if (component != null)
				{
					component.alpha = 0f;
				}
				who.SetActive(value: false);
				bool flag = false;
			}
			Action action = onEnd;
			if (onEnd != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v217.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		};
		dialogueManager2.OnDialogueEnd = onDialogueEnd;
		this.dialogueManager.ShowDialogue(file);
	}

	public void Dana_OrgasmResult()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		FadeCharacter(Dana, fadeIn: true);
		DialogueManager dialogueManager = this.dialogueManager;
		Action onDialogueEnd = () =>
		{
			FadeCharacter(Dana, fadeIn: false);
		};
		dialogueManager.OnDialogueEnd = onDialogueEnd;
		this.dialogueManager.ShowDialogue("Dana/orgasm_result");
		bool flag = nowPlayer.receptionOrgasmCountToday != 1;
		string key = "ui.dana.orgasm_count";
		if (!flag)
		{
			key = "ui.dana.orgasm_count_one";
		}
		string format = UIText.Get(key);
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg = default;
		string dialogue = string.Format(format, arg);
		DialogueManager dialogueManager2 = this.dialogueManager;
		List<Dialogue> dialogues = dialogueManager2.dialogues;
		if (dialogues._size > 1)
		{
			Dialogue dialogue2 = dialogues[1];
			dialogue2.dialogue = dialogue;
		}
	}

	public void Approach_Dana_ArinWaiting()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6777]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		DialogueManager dialogueManager = this.dialogueManager;
		dialogueManager.OnDialogueLineStart = null;
		DialogueManager dialogueManager2 = this.dialogueManager;
		dialogueManager2.OnDialogueEnd = null;
		this.dialogueManager.ShowDialogue("Approach/Dana/arin_waiting");
	}

	public void Approach_Dana_RageBlocked()
	{
		FadeCharacter(Dana, fadeIn: true);
		DialogueManager dialogueManager = this.dialogueManager;
		Action onDialogueEnd = () =>
		{
			FadeCharacter(Dana, fadeIn: false);
		};
		dialogueManager.OnDialogueEnd = onDialogueEnd;
		this.dialogueManager.ShowDialogue("Approach/Dana/rage_blocked");
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		bool flag = nowPlayer.receptionRageDaysLeft != 1;
		string key = "ui.dana.blocked_days";
		if (!flag)
		{
			key = "ui.dana.blocked_days_one";
		}
		string format = UIText.Get(key);
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg = default;
		string dialogue = string.Format(format, arg);
		DialogueManager dialogueManager2 = this.dialogueManager;
		List<Dialogue> dialogues = dialogueManager2.dialogues;
		if (dialogues._size > 2)
		{
			Dialogue dialogue2 = dialogues[2];
			dialogue2.dialogue = dialogue;
		}
	}

	public void Chat_Arin()
	{
		//IL_0025: Expected I, but got Obj
		//IL_0066: Expected Obj, but got I4
		//IL_0166: Expected Obj, but got I4
		//IL_007d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0082: Expected Obj, but got Unknown
		//IL_0148: Expected Obj, but got I4
		DataManager instance = DataManager.instance;
		PlayerData player = instance.nowPlayer;
		nint num = (nint)typeof(ArinChat);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rcx_v8 (Il2CppClass<WRMY.Lobby.ArinChat>)+E4]");
		bool flag = (nint)0 == 0;
		ArinChat.Pick pick = ArinChat.Next(player);
		object obj = pick.kind - 1;
		Action onEnd2;
		if (!flag)
		{
			object obj2 = obj - 1;
			if (!flag)
			{
				Action onEnd;
				if ((nint)obj2 != 1)
				{
					onEnd = null;
				}
				else
				{
					Action action = () =>
					{
						ArinChat.ApplyWentHome(player);
						TimeSlotCard.GoToLobby();
					};
					onEnd = action;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
				ArinTalk((string)pick.kind, onEnd);
				return;
			}
			Action action2 = ShowArinPesterChoice;
			onEnd2 = action2;
		}
		else
		{
			onEnd2 = null;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
		ArinMonologue((string)pick.kind, onEnd2);
	}

	private void ArinTalk(string file, Action onEnd)
	{
		//IL_011a: Expected Obj, but got I
		UnityEngine.Object obj = ArinLobbyFlow.Instance;
		if (ArinLobbyFlow.Instance != null)
		{
			ArinLobbyFlow.Instance.PrepareLobbyTalk();
		}
		ChatStage.Begin("Arin");
		string path = "Dialogue/" + file + "_stage";
		TextAsset textAsset = Resources.Load<TextAsset>(path);
		Action<int> action2;
		if (textAsset != null)
		{
			Transform transform = Arin.transform;
			Transform parent = transform.parent;
			ArinStandingLook arinLook;
			if (ArinLobbyFlow.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v124 @ rbx_v3 (UnityEngine.Object)+40]");
				arinLook = (ArinStandingLook)0;
			}
			else
			{
				arinLook = null;
			}
			GameObject arinSD = default;
			Action<int> action = OpeningStageScript.Events(file, this, parent, arinLook, arinSD);
			action2 = action;
		}
		else if (ArinLobbyFlow.Instance != null)
		{
			Action<int> action3 = ArinLobbyFlow.Instance.FaceEvents(file);
			action2 = action3;
		}
		else
		{
			action2 = null;
		}
		Action<int> faces = action2;
		Action<int> action4 = ArinChat.AffectionEvents(file);
		Action<int> affection = action4;
		DialogueManager dialogueManager = this.dialogueManager;
		Action<int> onDialogueLineStart = (int line) =>
		{
			Action<int> action5 = faces;
			if (faces != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v8 @ rcx_v1 (System.Action`1<System.Int32>)+18] (should have been resolved before IL gen)");
			}
			Action<int> action6 = affection;
			if (affection != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v33 @ rcx_v3 (System.Action`1<System.Int32>)+18] (should have been resolved before IL gen)");
			}
		};
		dialogueManager.OnDialogueLineStart = onDialogueLineStart;
		FadeCharacter(Arin, fadeIn: true);
		DialogueManager dialogueManager2 = this.dialogueManager;
		Action onDialogueEnd = () =>
		{
			DialogueTrigger dialogueTrigger = this;
			FadeCharacter(dialogueTrigger.Arin, fadeIn: false);
			Action action5 = onEnd;
			if (onEnd != null)
			{
				IntPtr invoke_impl = ((Delegate)action5).invoke_impl;
				IntPtr method = ((Delegate)action5).method;
				IntPtr method_code = ((Delegate)action5).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v37 @ rax_v3 (System.IntPtr) (should have been resolved before IL gen)");
			}
		};
		dialogueManager2.OnDialogueEnd = onDialogueEnd;
		this.dialogueManager.ShowDialogue(file);
	}

	private void ArinMonologue(string file, Action onEnd)
	{
		DialogueManager dialogueManager = this.dialogueManager;
		dialogueManager.OnDialogueLineStart = null;
		DialogueManager dialogueManager2 = this.dialogueManager;
		dialogueManager2.OnDialogueEnd = onEnd;
		this.dialogueManager.ShowDialogue(file);
	}

	private void ShowArinPesterChoice()
	{
		List<string> list = new List<string>();
		string text = UIText.Get("ui.arin_chat.choice_stop");
		int version = list._version + 1;
		list._version = version;
		string[] items = list._items;
		if (list._size >= items.Length)
		{
			((List<object>)(object)list).AddWithResize((object)text);
		}
		else
		{
			int size = list._size + 1;
			list._size = size;
			int num = default;
			items[num] = text;
		}
		string text2 = UIText.Get("ui.arin_chat.choice_push");
		string[] items2 = list._items;
		int version2 = list._version + 1;
		list._version = version2;
		if (list._size >= items2.Length)
		{
			((List<object>)(object)list).AddWithResize((object)text2);
		}
		else
		{
			int size2 = list._size + 1;
			list._size = size2;
			int num2 = default;
			items2[num2] = text2;
		}
		CharacterInteractionMenu characterInteractionMenu = UnityEngine.Object.FindAnyObjectByType<CharacterInteractionMenu>(FindObjectsInactive.Include);
		DataManager instance = DataManager.instance;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6726]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		int num3 = PlayerPrefs.GetInt("Language", 1);
		Font font;
		if (instance.fonts != null)
		{
			Font[] fonts = instance.fonts;
			if (num3 < fonts.Length)
			{
				font = fonts[num3];
				goto IL_01f0;
			}
		}
		font = null;
		goto IL_01f0;
		IL_01f0:
		Transform transform = Arin.transform;
		Transform parent = transform.parent;
		Transform parent2 = parent.parent;
		Sprite rowSprite = ((!(characterInteractionMenu != null)) ? null : characterInteractionMenu.choiceRowSprite);
		Action<int> action = (int picked) =>
		{
			if (picked == 1)
			{
				DataManager instance2 = DataManager.instance;
				PlayerData nowPlayer = instance2.nowPlayer;
				int arinPesterCount = nowPlayer.arinPesterCount + 1;
				nowPlayer.arinPesterCount = arinPesterCount;
				nowPlayer.arinPesterDay = nowPlayer.daysSinceArinArrived;
				bool flag = nowPlayer.arinPesterCount < 2;
				string file = "Chat/Arin/pester_first";
				if (!flag)
				{
					file = "Chat/Arin/pester_again";
				}
				ArinTalk(file, null);
			}
		};
		Action<int> onPick = default;
		string title = default;
		IList<bool> list2 = default;
		ChoiceOverlay choiceOverlay = ChoiceOverlay.Show(parent2, rowSprite, font, list, onPick, title, list2);
	}

	public void NextStep(string dialogueID)
	{
		dialogueManager.ShowDialogue(dialogueID);
	}

	private void ShowCharacterFor(string file, GameObject character)
	{
		if (!(character != null))
		{
			return;
		}
		string member = character.name;
		if (!OpeningStageScript.ShakesOnEntry(file, member))
		{
			FadeCharacter(character, fadeIn: true);
			return;
		}
		CanvasGroup component = character.GetComponent<CanvasGroup>();
		if (component != null)
		{
			component.alpha = 1f;
		}
		character.SetActive(value: true);
	}

	public void FadeCharacter(GameObject character, bool fadeIn)
	{
		if (character != null)
		{
			_003CFadeCharacterCoroutine_003Ed__41 obj = new _003CFadeCharacterCoroutine_003Ed__41(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.character = character;
			obj.fadeIn = fadeIn;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	[IteratorStateMachine(typeof(_003CFadeCharacterCoroutine_003Ed__41))]
	private IEnumerator FadeCharacterCoroutine(GameObject character, bool fadeIn)
	{
		_003CFadeCharacterCoroutine_003Ed__41 obj = new _003CFadeCharacterCoroutine_003Ed__41(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.character = character;
		obj.fadeIn = fadeIn;
		return obj;
	}

	public void BasketDialogue()
	{
		DialogueManager dialogueManager;
		string fileName;
		if (DataManager.instance != null)
		{
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				dialogueManager = this.dialogueManager;
				if (nowPlayer._shopState == 1)
				{
					fileName = "basket_used";
					goto IL_00ad;
				}
				goto IL_00e1;
			}
		}
		dialogueManager = this.dialogueManager;
		goto IL_00e1;
		IL_00e1:
		fileName = "basket_empty";
		goto IL_00ad;
		IL_00ad:
		dialogueManager.ShowDialogue(fileName);
		_003CPlayBasketSoundDelayed_003Ed__45 obj = new _003CPlayBasketSoundDelayed_003Ed__45(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		Coroutine coroutine = StartCoroutine(obj);
	}

	public void LockerDialogue(string locker, bool open)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6780]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		dialogueManager.ShowDialogue("cabinet_maintenance");
		_003CPlayBasketSoundDelayed_003Ed__45 obj = new _003CPlayBasketSoundDelayed_003Ed__45(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		Coroutine coroutine = StartCoroutine(obj);
	}

	public void Dialogue(string dialogueID)
	{
		dialogueManager.ShowDialogue(dialogueID);
	}

	[IteratorStateMachine(typeof(_003CPlayBasketSoundDelayed_003Ed__45))]
	private IEnumerator PlayBasketSoundDelayed()
	{
		_003CPlayBasketSoundDelayed_003Ed__45 obj = new _003CPlayBasketSoundDelayed_003Ed__45(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	public DialogueTrigger()
	{
		List<LockerData> list = new List<LockerData>();
		lockers = list;
		fadeDuration = 1f;
		danaChatFace = "7/1/6/off/off/off";
	}
}
