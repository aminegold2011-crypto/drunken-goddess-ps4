using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Spine;
using Spine.Unity;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Opening;
using AnimationState = Spine.AnimationState;

public class OpeningManager : MonoBehaviour
{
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
				_003CelapsedTime_003E5__2 = 0f;
			}
			else if (_003C_003E1__state != 1)
			{
				return false;
			}
			_003C_003E1__state = -1;
			if (duration > _003CelapsedTime_003E5__2)
			{
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003CelapsedTime_003E5__2;
				_003CelapsedTime_003E5__2 = num;
				_003C_003E4__this.SetImageAlpha(targetImage, _003CelapsedTime_003E5__2 / duration);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			_003C_003E4__this.SetImageAlpha(targetImage, 1f);
			return false;
		}

		bool IEnumerator.MoveNext()
		{
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
		}
	}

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
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			OpeningManager openingManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (openingManager.doorOpenSEDelay > 0f)
				{
					WaitForSeconds waitForSeconds = new WaitForSeconds(openingManager.doorOpenSEDelay);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					return false;
				}
				_003C_003E1__state = -1;
			}
			AudioSource audioSource;
			if (openingManager.SE != null)
			{
				audioSource = openingManager.SE;
			}
			else if (openingManager.soundManager != null)
			{
				audioSource = openingManager.soundManager.SE;
			}
			else
			{
				audioSource = null;
			}
			if (audioSource != null)
			{
				audioSource.PlayOneShot(openingManager.doorOpenSE);
			}
			return false;
		}

		bool IEnumerator.MoveNext()
		{
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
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
			cuts = gameObject.AddComponent<OpeningCuts>();
		}
		cuts.Build(fadeInOut.transform, soundManager);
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
			intro = gameObject.AddComponent<OpeningIntro>();
		}
		intro.Play(fadeInOut.transform, Voice, OpeningDialogue);
	}

	public void OpeningDialogue()
	{
		dialogueManager.OnDialogueLineStart = delegate(int lineNumber)
		{
			if (intro != null)
			{
				intro.OnDialogueLine(lineNumber);
			}
			if (cuts != null)
			{
				cuts.OnLine(lineNumber);
			}
			switch (lineNumber)
			{
			case 0:
				if (BGM != null && !BGM.isPlaying)
				{
					SoundManager soundManager = this.soundManager;
					AudioClip[] bgmClips = soundManager.bgmClips;
					if (bgmClips.Length > 0)
					{
						soundManager.BGM.clip = bgmClips[0];
						soundManager.BGM.Play();
					}
				}
				break;
			case 4:
				StartCoroutine(fadeInOut.FadeIn());
				break;
			case 23:
			{
				SoundManager soundManager2 = this.soundManager;
				AudioClip[] bgmClips2 = soundManager2.bgmClips;
				if (bgmClips2.Length > 1)
				{
					soundManager2.BGM.clip = bgmClips2[1];
					soundManager2.BGM.Play();
				}
				break;
			}
			}
		};
		dialogueManager.OnDialogueEnd = delegate
		{
			cut_4.gameObject.SetActive(value: true);
			cut_4.AnimationState.SetAnimation(0, "animation", loop: false);
			if (doorOpenSE != null)
			{
				StartCoroutine(PlayDoorOpenSE());
			}
			Invoke("LoadLobbyScene", lobbyLoadDelay);
		};
		dialogueManager.ShowDialogue("Arin_opening_opening");
	}

	[IteratorStateMachine(typeof(_003CPlayDoorOpenSE_003Ed__17))]
	private IEnumerator PlayDoorOpenSE()
	{
		_003CPlayDoorOpenSE_003Ed__17 obj = new _003CPlayDoorOpenSE_003Ed__17(0);
		obj._003C_003E4__this = this;
		return obj;
	}

	private void LoadLobbyScene()
	{
		fadeInOut.FadeOutAndLoadScene("Scenes/Lobby");
	}

	[IteratorStateMachine(typeof(_003CFadeInImage_003Ed__19))]
	private IEnumerator FadeInImage(Image targetImage, float duration = 2f)
	{
		_003CFadeInImage_003Ed__19 obj = new _003CFadeInImage_003Ed__19(0);
		obj._003C_003E4__this = this;
		obj.targetImage = targetImage;
		obj.duration = duration;
		return obj;
	}

	private void SetImageAlpha(Image image, float alpha)
	{
		Color color = image.color;
		color.a = alpha;
		image.color = color;
	}
}
