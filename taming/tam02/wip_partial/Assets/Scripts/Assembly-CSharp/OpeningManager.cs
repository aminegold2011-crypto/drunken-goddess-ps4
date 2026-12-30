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
using WRMY.Opening;
using AnimationState = Spine.AnimationState;

public class OpeningManager : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CFadeInImage_003Ed__19 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public float duration;

		public OpeningManager _003C_003E4__this;

		public Image targetImage;

		private float _003CelapsedTime_003E5__2;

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
		public _003CFadeInImage_003Ed__19(int _003C_003E1__state)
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
			//IL_002e: Expected F4, but got I4
			//IL_0064: Expected I4, but got I8
			//IL_01a5: Expected I4, but got Obj
			//IL_0183: Expected VT, but got Ref
			//IL_0107: Expected VT, but got Ref
			if (_003C_003E1__state == 0)
			{
				_003CelapsedTime_003E5__2 = _003C_003E1__state;
			}
			else if (_003C_003E1__state != 1)
			{
				return false;
			}
			_003C_003E1__state = -1;
			object obj = default;
			if (duration > _003CelapsedTime_003E5__2)
			{
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003CelapsedTime_003E5__2;
				_003CelapsedTime_003E5__2 = num;
				if ((object)_003C_003E4__this != null && (object)targetImage != null)
				{
					Color color = targetImage.color;
					targetImage.color = (Color)(&obj);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)_003C_003E4__this != null && (object)targetImage != null)
			{
				Color color2 = targetImage.color;
				targetImage.color = (Color)(&obj);
				return false;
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
	private sealed class _003CPlayDoorOpenSE_003Ed__17 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public OpeningManager _003C_003E4__this;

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
		public _003CPlayDoorOpenSE_003Ed__17(int _003C_003E1__state)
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
			//IL_00bd: Expected I4, but got I8
			//IL_020a: Expected I4, but got Obj
			OpeningManager openingManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (openingManager.doorOpenSEDelay > 0f)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(openingManager.doorOpenSEDelay);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_00e1;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_01f6;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_00e1;
				}
			}
			goto IL_01fc;
			IL_00e1:
			UnityEngine.Object obj;
			if (openingManager.SE != null)
			{
				obj = openingManager.SE;
			}
			else if (openingManager.soundManager != null)
			{
				SoundManager soundManager = openingManager.soundManager;
				if ((object)openingManager.soundManager == null)
				{
					goto IL_01fc;
				}
				obj = soundManager.SE;
			}
			else
			{
				obj = null;
			}
			if (obj != null)
			{
				if ((object)obj == null)
				{
					goto IL_01fc;
				}
				((AudioSource)obj).PlayOneShot(openingManager.doorOpenSE);
			}
			goto IL_01f6;
			IL_01f6:
			return false;
			IL_01fc:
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

	[Header("Images")]
	[SerializeField]
	private Image cut_2;

	[SerializeField]
	private Image cut_3;

	[SerializeField]
	private SkeletonGraphic cut_4;

	[Header("Other Script References")]
	[SerializeField]
	private DialogueManager dialogueManager;

	[SerializeField]
	private FadeInOut fadeInOut;

	[SerializeField]
	private SoundManager soundManager;

	[Header("Door (end of the opening)")]
	[Tooltip("Door-open sound played with the cut_4 door animation")]
	[SerializeField]
	private AudioClip doorOpenSE;

	[Tooltip("Seconds after the door animation starts")]
	[SerializeField]
	private float doorOpenSEDelay;

	[Tooltip("Seconds after the door animation starts until the lobby fade-out (was 2)")]
	[SerializeField]
	private float lobbyLoadDelay = 2f;

	[Header("Intro")]
	[SerializeField]
	private bool playIntro = true;

	private OpeningIntro intro;

	private OpeningCuts cuts;

	public AudioSource BGM;

	public AudioSource SE;

	public AudioSource Voice;

	public void Start()
	{
		OpeningCuts component = GetComponent<OpeningCuts>();
		cuts = component;
		if (cuts == null)
		{
			GameObject gameObject = base.gameObject;
			OpeningCuts openingCuts = gameObject.AddComponent<OpeningCuts>();
			cuts = openingCuts;
		}
		Transform canvas = fadeInOut.transform;
		cuts.Build(canvas, soundManager);
		if (!playIntro)
		{
			Invoke("OpeningDialogue", 1f);
			return;
		}
		if (BGM != null)
		{
			BGM.Stop();
		}
		OpeningIntro component2 = GetComponent<OpeningIntro>();
		intro = component2;
		if (intro == null)
		{
			GameObject gameObject2 = base.gameObject;
			OpeningIntro openingIntro = gameObject2.AddComponent<OpeningIntro>();
			intro = openingIntro;
		}
		Transform canvas2 = fadeInOut.transform;
		Action onDone = OpeningDialogue;
		intro.Play(canvas2, Voice, onDone);
	}

	public void OpeningDialogue()
	{
		DialogueManager dialogueManager = this.dialogueManager;
		Action<int> onDialogueLineStart = (int lineNumber) =>
		{
			if (intro != null)
			{
				intro.OnDialogueLine(lineNumber);
			}
			if (cuts != null)
			{
				cuts.OnLine(lineNumber);
			}
			SoundManager soundManager;
			switch (lineNumber)
			{
			case 0:
			{
				if (!(BGM != null) || BGM.isPlaying)
				{
					return;
				}
				soundManager = this.soundManager;
				AudioClip[] bgmClips2 = soundManager.bgmClips;
				if (bgmClips2.Length <= 0)
				{
					return;
				}
				AudioSource bGM = soundManager.BGM;
				AudioClip audioClip = bgmClips2[0];
				break;
			}
			case 4:
			{
				IEnumerator routine = fadeInOut.FadeIn();
				Coroutine coroutine = StartCoroutine(routine);
				return;
			}
			default:
				return;
			case 23:
			{
				soundManager = this.soundManager;
				AudioClip[] bgmClips = soundManager.bgmClips;
				if (bgmClips.Length <= 1)
				{
					return;
				}
				AudioSource bGM = soundManager.BGM;
				AudioClip audioClip = bgmClips[1];
				break;
			}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
			soundManager.BGM.Play();
		};
		dialogueManager.OnDialogueLineStart = onDialogueLineStart;
		DialogueManager dialogueManager2 = this.dialogueManager;
		Action onDialogueEnd = () =>
		{
			GameObject gameObject = cut_4.gameObject;
			gameObject.SetActive(value: true);
			AnimationState animationState = cut_4.AnimationState;
			TrackEntry trackEntry = animationState.SetAnimation(0, "animation", loop: false);
			if (doorOpenSE != null)
			{
				Coroutine coroutine = StartCoroutine(new _003CPlayDoorOpenSE_003Ed__17(0)
				{
					_003C_003E1__state = 0,
					_003C_003E4__this = this
				});
			}
			Invoke("LoadLobbyScene", lobbyLoadDelay);
		};
		dialogueManager2.OnDialogueEnd = onDialogueEnd;
		this.dialogueManager.ShowDialogue("Arin_opening_opening");
	}

	[IteratorStateMachine(typeof(_003CPlayDoorOpenSE_003Ed__17))]
	private IEnumerator PlayDoorOpenSE()
	{
		_003CPlayDoorOpenSE_003Ed__17 obj = new _003CPlayDoorOpenSE_003Ed__17(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private void LoadLobbyScene()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A74BA]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		fadeInOut.FadeOutAndLoadScene("Scenes/Lobby");
	}

	[IteratorStateMachine(typeof(_003CFadeInImage_003Ed__19))]
	private IEnumerator FadeInImage(Image targetImage, float duration = 2f)
	{
		_003CFadeInImage_003Ed__19 obj = new _003CFadeInImage_003Ed__19(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.targetImage = targetImage;
		obj.duration = duration;
		return obj;
	}

	private unsafe void SetImageAlpha(Image image, float alpha)
	{
		//IL_001a: Expected VT, but got Ref
		Color color = image.color;
		object obj = default;
		image.color = (Color)(&obj);
	}
}
