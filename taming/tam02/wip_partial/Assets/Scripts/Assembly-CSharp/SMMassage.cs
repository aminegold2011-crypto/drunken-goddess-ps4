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
using Debug = UnityEngine.Debug;
using Animation = Spine.Animation;
using AnimationState = Spine.AnimationState;

public class SMMassage : MonoBehaviour
{
	[Serializable]
	public class SMCut
	{
		[Tooltip("1, 2 (used for both 2-1 and 2-2) or 3")]
		public int pose = 1;

		public GameObject s1;

		public GameObject m1;
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass43_0
	{
		public SMMassage _003C_003E4__this;

		public bool sRoute;

		internal void _003CExitRoutine_003Eb__0()
		{
			if ((object)ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
			_003C_003E4__this.HideSMCut();
			if (!sRoute)
			{
				return;
			}
			SRouteMassage sRouteMassage = SRouteMassage.Instance;
			bool flag;
			if (sRouteMassage.uiManager != null)
			{
				MassageStateManager massageStateManager = MassageStateManager.Instance;
				if (!massageStateManager.State.IsSessionOver)
				{
					flag = sRouteMassage.uiManager.ChangePoseInstant();
					goto IL_0140;
				}
			}
			flag = false;
			goto IL_0140;
			IL_0140:
			sRouteMassage.movedPoseInSM = flag;
			string text;
			if (flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				text = $"moved to pose {arg}";
			}
			else
			{
				text = "last pose, session ends";
			}
			string message = "[SRoute] After S1: " + text;
			Debug.Log(message);
		}
	}

	[CompilerGenerated]
	private sealed class _003CEnterRoutine_003Ed__35 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SMMassage _003C_003E4__this;

		private RageReaction _003Crage_003E5__2;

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
		public _003CEnterRoutine_003Ed__35(int _003C_003E1__state)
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
				if (_003C_003E1__state > 7)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rdx_v1+5BC444+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v52 @ rcx_v3 (should have been resolved before IL gen)");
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
	private sealed class _003CExitRoutine_003Ed__43 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SMMassage _003C_003E4__this;

		private _003C_003Ec__DisplayClass43_0 _003C_003E8__1;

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
		public _003CExitRoutine_003Ed__43(int _003C_003E1__state)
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
			//IL_0278: Expected I4, but got I8
			//IL_0396: Expected I4, but got Obj
			SMMassage sMMassage = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass43_0 obj = new _003C_003Ec__DisplayClass43_0();
				_003C_003E8__1 = obj;
				_003C_003Ec__DisplayClass43_0 obj2 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					obj2._003C_003E4__this = _003C_003E4__this;
					S1Massage s1Massage = S1Massage.Instance;
					if ((object)S1Massage.Instance != null)
					{
						if (s1Massage.routine != null)
						{
							MonoBehaviour runner = S1Massage.Instance.Runner;
							if ((object)runner == null)
							{
								goto IL_0388;
							}
							runner.StopCoroutine(s1Massage.routine);
						}
						s1Massage.routine = null;
						List<string> picks = s1Massage.picks;
						s1Massage.playing = false;
						if (s1Massage.picks == null)
						{
							goto IL_0388;
						}
						int version = picks._version + 1;
						picks._version = version;
						picks._size = 0;
						if (picks._size > 0)
						{
							Array.Clear(picks._items, 0, picks._size);
						}
					}
					if ((object)M1Massage.Instance != null)
					{
						M1Massage.Instance.Stop();
					}
					_003C_003Ec__DisplayClass43_0 obj3 = _003C_003E8__1;
					bool isOn = SRouteMassage.IsOn;
					if (_003C_003E8__1 != null)
					{
						obj3.sRoute = isOn;
						Action swap = () =>
						{
							if ((object)ActionListPanel.Instance != null)
							{
								ActionListPanel.Instance.Hide();
							}
							_003C_003E8__1._003C_003E4__this.HideSMCut();
							if (!_003C_003E8__1.sRoute)
							{
								return;
							}
							SRouteMassage sRouteMassage = SRouteMassage.Instance;
							bool flag;
							if (sRouteMassage.uiManager != null)
							{
								MassageStateManager massageStateManager = MassageStateManager.Instance;
								if (!massageStateManager.State.IsSessionOver)
								{
									flag = sRouteMassage.uiManager.ChangePoseInstant();
									goto IL_0140;
								}
							}
							flag = false;
							goto IL_0140;
							IL_0140:
							sRouteMassage.movedPoseInSM = flag;
							string text;
							if (flag)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								object arg = default;
								text = $"moved to pose {arg}";
							}
							else
							{
								text = "last pose, session ends";
							}
							string message = "[SRoute] After S1: " + text;
							Debug.Log(message);
						};
						if ((object)_003C_003E4__this != null)
						{
							IEnumerator routine = _003C_003E4__this.Transition(swap);
							Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
							_003C_003E2__current = coroutine;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0359;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					sMMassage.IsActive = false;
					_003C_003Ec__DisplayClass43_0 obj4 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						if (!obj4.sRoute)
						{
							if (sMMassage.actionOrderManager != null)
							{
								if ((object)sMMassage.actionOrderManager == null)
								{
									goto IL_0388;
								}
								sMMassage.actionOrderManager.RestoreControls();
							}
						}
						else
						{
							if ((object)SRouteMassage.Instance == null)
							{
								goto IL_0388;
							}
							SRouteMassage._003CAfterSMRoutine_003Ed__61 routine2 = new SRouteMassage._003CAfterSMRoutine_003Ed__61(0)
							{
								_003C_003E4__this = SRouteMassage.Instance,
								_003C_003E1__state = 0
							};
							Coroutine coroutine2 = SRouteMassage.Instance.StartCoroutine(routine2);
						}
						goto IL_0359;
					}
				}
			}
			goto IL_0388;
			IL_0359:
			return false;
			IL_0388:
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
	private sealed class _003CFadeOverlay_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Image overlay;

		public float from;

		public float to;

		public SMMassage _003C_003E4__this;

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
		public _003CFadeOverlay_003Ed__54(int _003C_003E1__state)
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
			//IL_0100: Expected I4, but got I8
			//IL_02bd: Expected I4, but got Obj
			//IL_0223: Expected VT, but got Ref
			//IL_01c6: Expected VT, but got Ref
			SMMassage sMMassage = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (overlay != null)
				{
					if ((object)overlay != null)
					{
						GameObject gameObject = overlay.gameObject;
						if ((object)gameObject != null)
						{
							gameObject.SetActive(value: true);
							if ((object)overlay != null)
							{
								overlay.raycastTarget = true;
								_003Ct_003E5__2 = 0f;
								goto IL_02e9;
							}
						}
					}
					goto IL_02af;
				}
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
				goto IL_02e9;
			}
			goto IL_02a1;
			IL_02a1:
			return false;
			IL_02af:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_02e9:
			if ((object)_003C_003E4__this != null)
			{
				object obj = default;
				if (sMMassage.fadeDuration > _003Ct_003E5__2)
				{
					float num2 = _003Ct_003E5__2 / sMMassage.fadeDuration;
					if (0f > num2 || num2 > 1f)
					{
					}
					if ((object)overlay != null)
					{
						Color color = overlay.color;
						overlay.color = (Color)(&obj);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)overlay != null)
				{
					Color color2 = overlay.color;
					overlay.color = (Color)(&obj);
					if (0f < to)
					{
						goto IL_02a1;
					}
					if ((object)overlay != null)
					{
						GameObject gameObject2 = overlay.gameObject;
						if ((object)gameObject2 != null)
						{
							gameObject2.SetActive(value: false);
							goto IL_02a1;
						}
					}
				}
			}
			goto IL_02af;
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
	private sealed class _003CSayOnCut_003Ed__37 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SMMassage _003C_003E4__this;

		public string key;

		private string _003Cline_003E5__2;

		private int _003Cshown_003E5__3;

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
		public _003CSayOnCut_003Ed__37(int _003C_003E1__state)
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
			//IL_00e8: Expected I4, but got I8
			//IL_0394: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_00d4: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			SMMassage sMMassage = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj == 1)
					{
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this == null || (object)sMMassage.smLineText == null)
						{
							goto IL_0386;
						}
						sMMassage.smLineText.text = "";
					}
					goto IL_03bd;
				}
				int num = _003Cshown_003E5__3 + 1;
				_003Cshown_003E5__3 = num;
				_003C_003E1__state = -1;
				goto IL_03cb;
			}
			_003C_003E1__state = -1;
			if ((object)_003C_003E4__this != null)
			{
				if (!(sMMassage.smLineText != null))
				{
					goto IL_03bd;
				}
				string text = LanguageManager.GetText(key);
				_003Cline_003E5__2 = text;
				Font currentFont = LanguageManager.GetCurrentFont();
				if (currentFont != null)
				{
					if ((object)sMMassage.smLineText == null)
					{
						goto IL_0386;
					}
					sMMassage.smLineText.font = currentFont;
				}
				if ((object)sMMassage.smLineText != null)
				{
					GameObject gameObject = sMMassage.smLineText.gameObject;
					if ((object)gameObject != null)
					{
						gameObject.SetActive(value: true);
						_003Cshown_003E5__3 = 0;
						goto IL_03cb;
					}
				}
			}
			goto IL_0386;
			IL_03bd:
			return false;
			IL_03cb:
			string text2 = _003Cline_003E5__2;
			if (_003Cline_003E5__2 != null && (object)_003C_003E4__this != null)
			{
				if (_003Cshown_003E5__3 <= text2.Length)
				{
					string text3 = _003Cline_003E5__2.Substring(0, _003Cshown_003E5__3);
					if ((object)sMMassage.smLineText == null)
					{
						goto IL_0386;
					}
					sMMassage.smLineText.text = text3;
					bool flag2 = !(1f < sMMassage.smLineTypingSpeed);
					float num2 = 1f;
					if (!flag2)
					{
						num2 = sMMassage.smLineTypingSpeed;
					}
					float seconds = default;
					WaitForSeconds waitForSeconds = new WaitForSeconds(seconds);
					seconds = 1f / num2;
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
				}
				else
				{
					if (_003Cline_003E5__2 == null)
					{
						goto IL_0386;
					}
					float seconds2 = default;
					WaitForSeconds waitForSeconds2 = new WaitForSeconds(seconds2);
					float num3 = (float)text2.Length * sMMassage.smLineSecondsPerCharacter;
					seconds2 = num3 + sMMassage.smLineMinSeconds;
					_003C_003E2__current = waitForSeconds2;
					_003C_003E1__state = 2;
				}
				return true;
			}
			goto IL_0386;
			IL_0386:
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
	private sealed class _003CTransition_003Ed__44 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SMMassage _003C_003E4__this;

		public Action swap;

		private Image _003Coverlay_003E5__2;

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
		public _003CTransition_003Ed__44(int _003C_003E1__state)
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
			//IL_01eb: Expected I4, but got I8
			//IL_0296: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_00cd: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_00af: Expected I4, but got I8
			//IL_006e: Expected I4, but got I8
			SMMassage sMMassage = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						if ((nint)obj2 == 1)
						{
							_003C_003E1__state = -1;
							if ((object)_003C_003E4__this == null)
							{
								goto IL_0288;
							}
							sMMassage.isTransitioning = false;
						}
						return false;
					}
					_003C_003E1__state = -1;
					goto IL_0138;
				}
				Action action = swap;
				_003C_003E1__state = -1;
				if (swap != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v56.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					if ((object)_003C_003E4__this != null)
					{
						if (!(sMMassage.blackHoldDuration > 0f))
						{
							goto IL_0138;
						}
						WaitForSeconds waitForSeconds = new WaitForSeconds(sMMassage.blackHoldDuration);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
						return true;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					sMMassage.isTransitioning = true;
					Image overlay = _003C_003E4__this.GetOverlay();
					_003Coverlay_003E5__2 = overlay;
					IEnumerator routine = _003C_003E4__this.FadeOverlay(_003Coverlay_003E5__2, 0f, 1f);
					Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
					_003C_003E2__current = coroutine;
					_003C_003E1__state = 1;
					return true;
				}
			}
			goto IL_0288;
			IL_0138:
			if ((object)_003C_003E4__this != null)
			{
				IEnumerator routine2 = _003C_003E4__this.FadeOverlay(_003Coverlay_003E5__2, 1f, 0f);
				Coroutine coroutine2 = _003C_003E4__this.StartCoroutine(routine2);
				_003C_003E2__current = coroutine2;
				_003C_003E1__state = 3;
				return true;
			}
			goto IL_0288;
			IL_0288:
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

	[Header("References")]
	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private FaceController faceController;

	[SerializeField]
	private ActionOrderManager actionOrderManager;

	[Header("SM Cuts")]
	[SerializeField]
	private SMCut[] cuts;

	[Tooltip("Objects hidden while in SM massage (Face panel, gauges, talk bubbles, main body, ...)")]
	[SerializeField]
	private GameObject[] hideInSM;

	[Tooltip("Objects shown only while in SM massage (SM root, SM area, ...)")]
	[SerializeField]
	private GameObject[] showInSM;

	[Header("SM Line")]
	[Tooltip("Text for Arin's lines on the SM cut (no talk bubble there). Hidden when empty")]
	[SerializeField]
	private Text smLineText;

	[SerializeField]
	private float smLineTypingSpeed = 40f;

	[SerializeField]
	private float smLineMinSeconds = 2.2f;

	[SerializeField]
	private float smLineSecondsPerCharacter = 0.06f;

	[Header("Entry Faces")]
	[SerializeField]
	private string sEntryFace = "Aroused";

	[SerializeField]
	private string mEntryFace = "Flinch";

	[Header("List Title")]
	[SerializeField]
	private Color sTitleColor;

	[SerializeField]
	private Color mTitleColor;

	[Header("Fade")]
	[Tooltip("Full-screen black image for the transition. Created automatically under the main canvas if empty")]
	[SerializeField]
	private Image fadeOverlay;

	[SerializeField]
	private float fadeDuration;

	[SerializeField]
	private float blackHoldDuration;

	[Header("Demo")]
	[Tooltip("SM actions shown in the list. Locked in the demo (and until the actions exist)")]
	[SerializeField]
	private string[] actionKeys;

	private bool isS;

	private GameObject activeCut;

	private bool isTransitioning;

	private readonly List<GameObject> hiddenBySM;

	public static SMMassage Instance { get; private set; }

	public bool IsActive { get; private set; }

	public SkeletonGraphic CutSkeleton
	{
		get
		{
			if (activeCut != null)
			{
				if ((object)activeCut != null)
				{
					return activeCut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
				}
				return (SkeletonGraphic)(object)new NullReferenceException();
			}
			return null;
		}
	}

	private void Awake()
	{
		Instance = this;
		HideAllCuts();
		if (smLineText != null)
		{
			smLineText.text = "";
		}
	}

	private void HideAllCuts()
	{
		//IL_0018: Expected Obj, but got I4
		//IL_00ce: Unknown result type (might be due to invalid IL or missing references)
		//IL_00d3: Expected Obj, but got Unknown
		if (cuts == null)
		{
			return;
		}
		SMCut[] array = cuts;
		object obj = 0;
		while ((nint)obj < array.Length)
		{
			SMCut sMCut = array[obj];
			if (sMCut.s1 != null)
			{
				sMCut.s1.SetActive(value: false);
			}
			if (sMCut.m1 != null)
			{
				sMCut.m1.SetActive(value: false);
			}
			obj++;
		}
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
		if (MassageStateManager.Instance != null)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			if (massageStateManager.State != null && massageState.smDeclined && 100f > massageState.arousal)
			{
				massageState.smDeclined = false;
			}
		}
	}

	public bool ShouldEnter()
	{
		//IL_051a: Expected I, but got Obj
		//IL_0453: Expected I4, but got Obj
		//IL_0170: Expected Obj, but got I
		//IL_012f: Expected I, but got Obj
		//IL_01a4: Expected I, but got Obj
		//IL_01b4: Expected Obj, but got I
		//IL_0253: Expected I, but got Obj
		//IL_0263: Expected Obj, but got I
		//IL_02d8: Expected I, but got Obj
		//IL_02e8: Expected Obj, but got I
		//IL_035d: Expected I, but got Obj
		//IL_036d: Expected Obj, but got I
		nint num = (nint)typeof(MassageStateManager);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v48 @ rax_v3 (Il2CppClass<MassageStateManager>)+B8]");
		nint num2 = 0;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState;
		bool result;
		if ((object)MassageStateManager.Instance != null)
		{
			massageState = massageStateManager.State;
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					if (!IsActive && nowPlayer.smChoice != 0)
					{
						if (massageStateManager.State == null)
						{
							goto IL_03d8;
						}
						float arousal = massageState.arousal;
						if (!(massageState.arousal < 100f))
						{
							bool flag = !massageState.smDeclined;
							result = flag;
							goto IL_0410;
						}
					}
					result = false;
					goto IL_0410;
				}
			}
		}
		goto IL_03d8;
		IL_03d8:
		throw new NullReferenceException();
		IL_0410:
		object[] array = new object[5];
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		if (array != null)
		{
			IntPtr intPtr = default;
			if (intPtr != (IntPtr)0)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				num2 = intPtr;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj2 = default;
					throw obj2;
				}
			}
			array[0] = (nint)intPtr;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj3 = default;
			if (obj3 != null)
			{
				nint num4 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v666 @ rdx_v37 (Il2CppClass<System.Object[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag3 = obj5 == null;
				object obj6 = obj3;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj7 = default;
					throw obj7;
				}
			}
			array[1] = obj3;
			if (massageStateManager.State != null)
			{
				float arousal = massageState.arousal;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object obj8 = default;
				if (obj8 != null)
				{
					nint num5 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v709 @ rdx_v35 (Il2CppClass<System.Object[]>)+40]");
					object obj9 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj10 = default;
					bool flag4 = obj10 == null;
					object obj11 = obj8;
					if (flag4)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj12 = default;
						throw obj12;
					}
				}
				array[2] = obj8;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object obj13 = default;
				if (obj13 != null)
				{
					nint num6 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v738 @ rdx_v33 (Il2CppClass<System.Object[]>)+40]");
					object obj14 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj15 = default;
					bool flag5 = obj15 == null;
					object obj16 = obj13;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj17 = default;
						throw obj17;
					}
				}
				array[3] = obj13;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object obj18 = default;
				if (obj18 != null)
				{
					nint num7 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v767 @ rdx_v31 (Il2CppClass<System.Object[]>)+40]");
					object obj19 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj20 = default;
					bool flag6 = obj20 == null;
					object obj21 = obj18;
					if (flag6)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj22 = default;
						throw obj22;
					}
				}
				array[4] = obj18;
				string message = string.Format("[SMMassage] ShouldEnter={0} (smChoice={1}, arousal={2}, declined={3}, active={4})", array);
				Debug.Log(message);
				return result;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	[IteratorStateMachine(typeof(_003CEnterRoutine_003Ed__35))]
	public IEnumerator EnterRoutine()
	{
		_003CEnterRoutine_003Ed__35 obj = new _003CEnterRoutine_003Ed__35(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private static IEnumerator Wait(RageReaction rage)
	{
		if (rage != null)
		{
			if ((object)rage != null)
			{
				return rage.WaitLine();
			}
			return (IEnumerator)new NullReferenceException();
		}
		return null;
	}

	[IteratorStateMachine(typeof(_003CSayOnCut_003Ed__37))]
	public IEnumerator SayOnCut(string key)
	{
		_003CSayOnCut_003Ed__37 obj = new _003CSayOnCut_003Ed__37(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.key = key;
		return obj;
	}

	public void RequestExit()
	{
		if (IsActive && !isTransitioning)
		{
			_003CExitRoutine_003Ed__43 obj = new _003CExitRoutine_003Ed__43(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	public void RefreshCutBody()
	{
		SkeletonGraphic cutSkeleton = CutSkeleton;
		ApplyBody(cutSkeleton);
	}

	private void Exit()
	{
		if (IsActive && !isTransitioning)
		{
			_003CExitRoutine_003Ed__43 obj = new _003CExitRoutine_003Ed__43(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	[IteratorStateMachine(typeof(_003CExitRoutine_003Ed__43))]
	private IEnumerator ExitRoutine()
	{
		_003CExitRoutine_003Ed__43 obj = new _003CExitRoutine_003Ed__43(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CTransition_003Ed__44))]
	private IEnumerator Transition(Action swap)
	{
		_003CTransition_003Ed__44 obj = new _003CTransition_003Ed__44(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.swap = swap;
		return obj;
	}

	private void ShowSMCut()
	{
		//IL_0095: Expected Obj, but got I4
		//IL_009e: Expected Obj, but got I4
		//IL_007d: Expected Obj, but got I4
		//IL_017f: Expected Obj, but got I4
		//IL_0188: Expected Obj, but got I4
		//IL_015a: Unknown result type (might be due to invalid IL or missing references)
		//IL_015f: Expected Obj, but got Unknown
		//IL_0208: Unknown result type (might be due to invalid IL or missing references)
		//IL_020d: Expected Obj, but got Unknown
		//IL_027c: Expected Obj, but got I4
		//IL_0285: Expected Obj, but got I4
		//IL_028e: Expected Obj, but got I4
		//IL_02d3: Unknown result type (might be due to invalid IL or missing references)
		//IL_02d8: Expected Obj, but got Unknown
		List<GameObject> list = hiddenBySM;
		int version = list._version + 1;
		list._version = version;
		list._size = 0;
		if (list._size > 0)
		{
			Array.Clear(list._items, 0, list._size);
			object obj = 0;
		}
		GameObject[] array = hideInSM;
		object obj2 = 0;
		object obj3 = 0;
		while ((nint)obj3 < array.Length)
		{
			if (array[obj2] != null && array[obj2].activeSelf)
			{
				hiddenBySM.Add(array[obj2]);
				array[obj2].SetActive(value: false);
			}
			obj2++;
			obj3 = obj2;
		}
		GameObject[] array2 = showInSM;
		object obj4 = 0;
		object obj5 = 0;
		while ((nint)obj5 < array2.Length)
		{
			if (array2[obj4] != null)
			{
				array2[obj4].SetActive(value: true);
			}
			obj4++;
			obj5 = obj4;
		}
		if ((object)MassageModeUI.Instance != null)
		{
			MassageModeUI.Instance.EnterSM(isS);
		}
		HideAllCuts();
		int poseNumber = GetPoseNumber();
		SMCut sMCut;
		if (cuts != null)
		{
			SMCut[] array3 = cuts;
			object obj = array3.Length;
			object obj6 = 0;
			object obj7 = 0;
			while (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
			{
				sMCut = array3[obj7];
				if (sMCut.pose != poseNumber)
				{
					obj7++;
					obj6 = obj7;
					continue;
				}
				goto IL_02e5;
			}
		}
		GameObject gameObject = null;
		goto IL_04f0;
		IL_04f0:
		activeCut = gameObject;
		if (activeCut != null)
		{
			activeCut.SetActive(value: true);
			SkeletonGraphic componentInChildren = activeCut.GetComponentInChildren<SkeletonGraphic>(includeInactive: true);
			if (componentInChildren != null)
			{
				Skeleton skeleton = componentInChildren.Skeleton;
				if (skeleton != null)
				{
					Skeleton skeleton2 = componentInChildren.Skeleton;
					Animation animation = skeleton2.data.FindAnimation("idle");
					if (animation != null)
					{
						AnimationState animationState = componentInChildren.AnimationState;
						TrackEntry trackEntry = animationState.SetAnimation(0, "idle", loop: true);
					}
				}
			}
			ApplyBody(componentInChildren);
		}
		else
		{
			bool flag = isS;
			object arg = "S1";
			if (!flag)
			{
				arg = "M1";
			}
			int poseNumber2 = GetPoseNumber();
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			string message = $"[SMMassage] No {arg} cut assigned for pose {arg2}";
			Debug.LogWarning(message);
		}
		return;
		IL_02e5:
		gameObject = ((!isS) ? sMCut.m1 : sMCut.s1);
		goto IL_04f0;
	}

	private void ApplyBody(SkeletonGraphic skeleton)
	{
		//IL_0140: Expected Obj, but got I4
		//IL_0129: Expected Obj, but got I4
		//IL_01a1: Expected Obj, but got I4
		//IL_01e6: Expected Obj, but got I4
		//IL_022b: Expected Obj, but got I4
		//IL_0290: Expected Obj, but got I4
		if (!(skeleton != null))
		{
			return;
		}
		Skeleton skeleton2 = skeleton.Skeleton;
		if (skeleton2 != null)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			bool isNippleUp = bodyPoseController.IsNippleUp;
			int num;
			if (~(massageState.arinPantyOn ? 1u : 0u) == 0)
			{
				int pussyWetLevel = bodyPoseController.PussyWetLevel;
				num = pussyWetLevel;
			}
			else
			{
				num = 0;
			}
			Skeleton skeleton3 = skeleton.Skeleton;
			string slotName;
			string attachmentName;
			if (~(massageState.arinBraOn ? 1u : 0u) == 0)
			{
				slotName = "Bra";
				attachmentName = "Bra";
			}
			else
			{
				slotName = "Bra";
				attachmentName = null;
			}
			Slot slot = skeleton3.FindSlot(slotName);
			if (slot != null)
			{
				skeleton3.SetAttachment(slotName, attachmentName);
				object obj = 0;
			}
			object obj2 = massageState.arinBraOn & isNippleUp;
			string slotName2;
			string attachmentName2;
			if (obj2 != null)
			{
				slotName2 = "Bra_up";
				attachmentName2 = "Bra_up";
			}
			else
			{
				slotName2 = "Bra_up";
				attachmentName2 = null;
			}
			Slot slot2 = skeleton3.FindSlot(slotName2);
			if (slot2 != null)
			{
				skeleton3.SetAttachment(slotName2, attachmentName2);
				object obj = 0;
			}
			string attachmentName3 = "Nipple_2";
			if (!isNippleUp)
			{
				attachmentName3 = "Nipple_1";
			}
			Slot slot3 = skeleton3.FindSlot("Nipple");
			if (slot3 != null)
			{
				skeleton3.SetAttachment("Nipple", attachmentName3);
				object obj = 0;
			}
			string attachmentName4 = "Areolae_2";
			if (!isNippleUp)
			{
				attachmentName4 = "Areolae_1";
			}
			Slot slot4 = skeleton3.FindSlot("Areolae");
			if (slot4 != null)
			{
				skeleton3.SetAttachment("Areolae", attachmentName4);
				object obj = 0;
			}
			string slotName3;
			string text;
			if (~(massageState.arinPantyOn ? 1u : 0u) == 0)
			{
				slotName3 = "Panty";
				text = "Panty";
			}
			else
			{
				slotName3 = "Panty";
				text = null;
			}
			Slot slot5 = skeleton3.FindSlot(slotName3);
			bool flag = slot5 == null;
			string text2 = null;
			if (!flag)
			{
				skeleton3.SetAttachment(slotName3, text);
				object obj = 0;
				text2 = text;
			}
			bool flag2 = num <= 0;
			string attachmentName5 = null;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string text3 = $"Panty_wet_{arg}";
				attachmentName5 = text3;
			}
			Slot slot6 = skeleton3.FindSlot("Panty_wet");
			if (slot6 != null)
			{
				skeleton3.SetAttachment("Panty_wet", attachmentName5);
			}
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

	private unsafe void HideSMCut()
	{
		//IL_01b4: Expected Obj, but got I4
		//IL_01bd: Expected Obj, but got I4
		//IL_018b: Expected Obj, but got I
		//IL_024b: Unknown result type (might be due to invalid IL or missing references)
		//IL_0250: Expected Obj, but got Unknown
		GameObject gameObject;
		if (activeCut != null)
		{
			gameObject = activeCut;
			if ((object)activeCut == null)
			{
				goto IL_03a2;
			}
			activeCut.SetActive(value: false);
		}
		activeCut = null;
		if ((object)MassageModeUI.Instance != null)
		{
			MassageModeUI.Instance.ExitSM();
		}
		bool flag = hiddenBySM == null;
		gameObject = (GameObject)(object)MassageModeUI.Instance;
		if (!flag)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			UnityEngine.Object obj = default;
			while (enumerator.MoveNext())
			{
				if (obj != null)
				{
					if ((object)obj == null)
					{
						throw new NullReferenceException();
					}
					((GameObject)obj).SetActive(true);
				}
			}
			((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
			gameObject = (GameObject)(object)hiddenBySM;
			if (hiddenBySM != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v164 @ rcx_v17 (UnityEngine.GameObject)+1C]");
				_ = (nint)0 + (nint)1;
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v164 @ rcx_v17 (UnityEngine.GameObject)+18]");
				if ((nint)0 > (nint)0)
				{
					IntPtr cachedPtr = ((UnityEngine.Object)gameObject).m_CachedPtr;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v164 @ rcx_v17 (UnityEngine.GameObject)+18]");
					Array.Clear((Array)(nint)cachedPtr, 0, 0);
				}
				GameObject[] array = showInSM;
				bool flag2 = showInSM == null;
				object obj2 = 0;
				object obj3 = 0;
				if (!flag2)
				{
					while (true)
					{
						if ((nint)obj3 < array.Length)
						{
							if (array[obj2] != null)
							{
								if ((object)array[obj2] == null)
								{
									break;
								}
								array[obj2].SetActive(value: false);
							}
							obj2++;
							obj3 = obj2;
							continue;
						}
						MassageStateManager massageStateManager = MassageStateManager.Instance;
						if ((object)MassageStateManager.Instance == null)
						{
							break;
						}
						MassageState massageState = massageStateManager.State;
						if (massageStateManager.State == null)
						{
							break;
						}
						massageState.arousal = 0f;
						if ((object)MassageGaugeUI.Instance != null)
						{
							MassageGaugeUI.Instance.RefreshAll(immediate: true);
						}
						if (bodyPoseController != null)
						{
							if ((object)bodyPoseController == null)
							{
								break;
							}
							bodyPoseController.ApplyArousalBody();
							if ((object)bodyPoseController == null)
							{
								break;
							}
							bodyPoseController.RefreshComfortIdle();
						}
						if (faceController != null)
						{
							if ((object)faceController == null)
							{
								break;
							}
							faceController.ReturnToIdle();
						}
						return;
					}
				}
			}
		}
		goto IL_03a2;
		IL_03a2:
		throw new NullReferenceException();
	}

	private unsafe void ShowList()
	{
		//IL_0008: Expected Obj, but got Ref
		//IL_018e: Expected Obj, but got I4
		//IL_0197: Expected Obj, but got I4
		//IL_01cd: Expected Obj, but got I
		//IL_031c: Expected VT, but got Ref
		//IL_027d: Expected Obj, but got I
		//IL_0443: Expected VT, but got Ref
		//IL_045c: Expected VT, but got Ref
		//IL_0457: Expected native int or pointer, but got VT
		//IL_029d: Expected Obj, but got I
		//IL_02c6: Unknown result type (might be due to invalid IL or missing references)
		//IL_02cb: Expected Obj, but got Unknown
		//IL_021f: Expected VT, but got Ref
		//IL_0255: Unknown result type (might be due to invalid IL or missing references)
		//IL_025a: Expected Obj, but got Unknown
		//IL_0145: Expected VT, but got Ref
		//IL_03a3: Expected VT, but got Ref
		//IL_00a4: Expected VT, but got Ref
		object obj2 = default;
		object obj = (object)(&obj2);
		Color color = default;
		if (isS && S1Massage.Instance != null)
		{
			S1Massage s1Massage = S1Massage.Instance;
			if (!DataManager.IsDemo || s1Massage.playableInDemo)
			{
				Action onExit = Exit;
				S1Massage.Instance.Begin("sm_s_exit", (Color)(&color), onExit);
				return;
			}
		}
		Action action2 = default;
		if (!isS && M1Massage.Instance != null && M1Massage.Instance.Playable)
		{
			int poseNumber = GetPoseNumber();
			Action action = Exit;
			M1Massage.Instance.Begin(poseNumber, "sm_m_exit", (Color)(&color), action2);
		}
		else
		{
			if (!(ActionListPanel.Instance != null))
			{
				return;
			}
			List<ActionListPanel.CustomEntry> list = new List<ActionListPanel.CustomEntry>();
			string[] array = actionKeys;
			object obj3 = 0;
			object obj4 = 0;
			while ((nint)obj4 < array.Length)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v321 @ rax_v15 (System.Collections.Generic.List`1<ActionListPanel+CustomEntry>)+10]");
				object obj5 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v321 @ rax_v15 (System.Collections.Generic.List`1<ActionListPanel+CustomEntry>)+1C]");
				_ = (nint)0 + (nint)1;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v321 @ rax_v15 (System.Collections.Generic.List`1<ActionListPanel+CustomEntry>)+18]");
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v502 @ rdx_v20+18]");
				if (num >= 0)
				{
					ActionListPanel.CustomEntry item = (ActionListPanel.CustomEntry)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
					_ = array[obj3];
					_ = 0;
					_ = 0;
					_ = 0;
					list.AddWithResize(item);
					obj3++;
					obj4 = obj3;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v321 @ rax_v15 (System.Collections.Generic.List`1<ActionListPanel+CustomEntry>)+18]");
					object obj6 = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v321 @ rax_v15 (System.Collections.Generic.List`1<ActionListPanel+CustomEntry>)+18]");
					object obj7 = (nint)0 * (nint)56;
					_ = array[obj3];
					_ = 0;
					_ = 0;
					_ = 0;
					obj3++;
					obj4 = obj3;
				}
			}
			bool flag = !isS;
			object obj8 = "sm_m_exit";
			if (!flag)
			{
				obj8 = "sm_s_exit";
			}
			Action action3 = Exit;
			ActionListPanel.CustomEntry item2 = (ActionListPanel.CustomEntry)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 80));
			_ = 0;
			_ = 0;
			list.Add(item2);
			string titleKey = ((!isS) ? "sm_m_list_title" : "sm_s_list_title");
			Color? color2 = (Color?)(object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 112));
			_ = 0;
			_ = 0;
			*(Color?*)(nint)color2 = (Color)(&color);
			Action action4 = ResetPicks;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-60]");
			_ = 0;
			ActionListPanel.Instance.ShowCustomEntries(titleKey, list, (Color?)(object)(&color), action2);
		}
	}

	private void ResetPicks()
	{
		if ((object)ActionListPanel.Instance != null)
		{
			ActionListPanel.Instance.SetResetInteractable(interactable: false);
		}
	}

	private GameObject FindCut()
	{
		//IL_003c: Expected Obj, but got I4
		//IL_00a2: Unknown result type (might be due to invalid IL or missing references)
		//IL_00a7: Expected Obj, but got Unknown
		int poseNumber = GetPoseNumber();
		if (cuts != null)
		{
			SMCut[] array = cuts;
			object obj = 0;
			while ((nint)obj < array.Length)
			{
				if ((nint)obj < array.Length)
				{
					SMCut sMCut = array[obj];
					if (sMCut.pose != poseNumber)
					{
						obj++;
						continue;
					}
					if (isS)
					{
						return sMCut.s1;
					}
					return sMCut.m1;
				}
				return (GameObject)(object)new IndexOutOfRangeException();
			}
		}
		return null;
	}

	private int GetPoseNumber()
	{
		//IL_00c5: Expected I4, but got Obj
		//IL_005f: Expected Obj, but got I4
		if (this.bodyPoseController != null)
		{
			BodyPoseController bodyPoseController = this.bodyPoseController;
			if ((object)this.bodyPoseController == null)
			{
				NullReferenceException ex = new NullReferenceException();
				return (int)ex;
			}
			object obj = bodyPoseController.CurrentPoseKind - 1;
			if ((nint)obj <= 1)
			{
				return 2;
			}
			if (bodyPoseController.CurrentPoseKind == BodyPoseController.PoseKind.Pose3)
			{
				return (int)bodyPoseController.CurrentPoseKind;
			}
		}
		return 1;
	}

	[IteratorStateMachine(typeof(_003CFadeOverlay_003Ed__54))]
	private IEnumerator FadeOverlay(Image overlay, float from, float to)
	{
		_003CFadeOverlay_003Ed__54 obj = new _003CFadeOverlay_003Ed__54(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.overlay = overlay;
		obj.from = from;
		obj.to = to;
		return obj;
	}

	private unsafe static void SetOverlayAlpha(Image overlay, float alpha)
	{
		//IL_001a: Expected VT, but got Ref
		Color color = overlay.color;
		object obj = default;
		overlay.color = (Color)(&obj);
	}

	private unsafe Image GetOverlay()
	{
		//IL_00b5: Expected VT, but got Obj
		//IL_0143: Expected VT, but got Obj
		//IL_00fb: Expected I, but got Obj
		//IL_0171: Expected I, but got Obj
		//IL_0181: Expected Obj, but got I
		//IL_03cb: Expected I, but got Obj
		//IL_0322: Expected VT, but got Ref
		if (fadeOverlay == null)
		{
			Canvas componentInParent = GetComponentInParent<Canvas>();
			bool flag = componentInParent == null;
			bool flag2 = !flag;
			Canvas canvas = componentInParent;
			if (!flag2)
			{
				Canvas canvas2 = Letterbox16x9.MainCanvas();
				canvas = canvas2;
			}
			if (canvas != null)
			{
				Type[] array = new Type[2];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				if (array != null)
				{
					if ((object)typeFromHandle != null)
					{
						nint num = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj = default;
						if (obj == null)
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
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v463 @ rdx_v34 (Il2CppClass<System.Type[]>)+40]");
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
					array[1] = typeFromHandle2;
					GameObject gameObject = new GameObject("SMFadeOverlay", array);
					if ((object)gameObject != null)
					{
						Transform transform = gameObject.transform;
						bool flag4 = (object)transform == null;
						Transform transform2 = null;
						if (!flag4)
						{
							bool flag5 = (object)transform.GetType() != typeof(RectTransform);
							transform2 = null;
							if (!flag5)
							{
								transform2 = transform;
							}
							bool flag6 = (object)transform2 == null;
							nint num3 = (nint)typeof(RectTransform);
							Type[] array2 = array;
							if (flag6)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								throw new IndexOutOfRangeException();
							}
						}
						if ((object)canvas != null)
						{
							Canvas rootCanvas = canvas.rootCanvas;
							if ((object)rootCanvas != null)
							{
								Transform parent = rootCanvas.transform;
								if ((object)transform2 != null)
								{
									transform2.SetParent(parent, worldPositionStays: false);
									Vector2 vector = default;
									((RectTransform)transform2).anchorMin = vector;
									((RectTransform)transform2).anchorMax = vector;
									((RectTransform)transform2).offsetMin = vector;
									((RectTransform)transform2).offsetMax = vector;
									transform2.SetAsLastSibling();
									Image component = gameObject.GetComponent<Image>();
									fadeOverlay = component;
									if ((object)fadeOverlay != null)
									{
										object obj5 = default;
										fadeOverlay.color = (Color)(&obj5);
										gameObject.SetActive(value: false);
										return fadeOverlay;
									}
								}
							}
						}
					}
				}
				return (Image)(object)new NullReferenceException();
			}
			return null;
		}
		return fadeOverlay;
	}

	public SMMassage()
	{
		Color color = default;
		sTitleColor = color;
		fadeDuration = 0.6f;
		blackHoldDuration = 1.2f;
		mTitleColor = color;
		actionKeys = new string[4] { "sm_hand", "sm_mouth", "sm_cock", "sm_nose" };
		hiddenBySM = new List<GameObject>();
	}
}
