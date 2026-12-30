using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;

namespace Reception.Utils
{
	[RequireComponent(typeof(AudioSource))]
	public class ReceptionSfxManager : MonoBehaviour
	{
		[Serializable]
		public class TouchSfx
		{
			public string commandId;

			public AudioClip clip;
		}

		[CompilerGenerated]
		private sealed class _003CPlayAfterRoutine_003Ed__49 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public float delay;

			public AudioClip clip;

			public ReceptionSfxManager _003C_003E4__this;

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
			public _003CPlayAfterRoutine_003Ed__49(int _003C_003E1__state)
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
				//IL_0098: Expected I4, but got I8
				//IL_0175: Expected I4, but got Obj
				ReceptionSfxManager receptionSfxManager = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (delay > 0f)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(delay);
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
				bool flag = clip != null;
				if ((object)_003C_003E4__this != null)
				{
					if (flag && receptionSfxManager.src != null)
					{
						if ((object)receptionSfxManager.src == null)
						{
							goto IL_0167;
						}
						receptionSfxManager.src.PlayOneShot(clip);
					}
					receptionSfxManager.orderReactionCo = null;
					return false;
				}
				goto IL_0167;
				IL_0167:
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

		[Header("Common (existing)")]
		public AudioClip playerOrderSound;

		public AudioClip clothesOnOff;

		[Header("P2-1: Dana Reaction Judgement SFX (refuse/too-much/ok - for command/outfit judgement)")]
		public AudioClip reactionOkSfx;

		public AudioClip reactionRefuseSfx;

		public AudioClip reactionStrainPanelSfx;

		public AudioClip reactionStrainOkSfx;

		[Header("P2-1: Dana Reaction SFX Pool (touch-concurrent layer only - picks 1 at random)")]
		public AudioClip[] danaReactions;

		[Header("P2-1: Per-Touch-Command Clips (commandId e.g. touch.spank, touch.dildo_in, touch.pussy_lick)")]
		public TouchSfx[] touchClips;

		[Header("P2-1: Individual One-Shots")]
		public AudioClip poseChangeChair;

		public AudioClip fellatioRound;

		public AudioClip detectSting;

		public AudioClip playerMasturbationSfx;

		public AudioClip cumshotSfx;

		public AudioClip guestMoveSfx;

		public AudioClip myDickSfx;

		public AudioClip danaOrgasmSfx;

		[Header("P2-1: Loops (auto state polling)")]
		public AudioClip vibeLoop;

		public AudioClip masturbationLoop;

		public AudioClip sexLoopSlow;

		public AudioClip sexLoopNormal;

		public AudioClip sexLoopFast;

		[Range(0f, 1f)]
		public float loopVolumeScale = 1f;

		[Header("Time Rolling SFX (2026-08-02 - loops during TopInfoUI's one-shot rolling)")]
		public AudioClip timeRollLoop;

		private AudioSource src;

		private AudioSource vibeSrc;

		private AudioSource actionSrc;

		private AudioSource timeSrc;

		private Dictionary<string, AudioClip> touchMap;

		private Coroutine orderReactionCo;

		private bool strainSuccessPending;

		private float strainSuccessMarkTime;

		public static ReceptionSfxManager Instance { get; private set; }

		private void Awake()
		{
			//IL_0256: Unknown result type (might be due to invalid IL or missing references)
			//IL_025b: Expected Obj, but got Unknown
			//IL_0375: Unknown result type (might be due to invalid IL or missing references)
			//IL_037a: Expected Obj, but got Unknown
			if (Instance != null && Instance != this)
			{
				GameObject obj = base.gameObject;
				UnityEngine.Object.Destroy(obj);
				return;
			}
			Instance = this;
			AudioSource component = GetComponent<AudioSource>();
			src = component;
			src.playOnAwake = false;
			src.loop = false;
			src.spatialBlend = 0f;
			float volume = PlayerPrefs.GetFloat("SE", 0.5f);
			src.volume = volume;
			GameObject gameObject = base.gameObject;
			AudioSource audioSource = gameObject.AddComponent<AudioSource>();
			vibeSrc = audioSource;
			GameObject gameObject2 = base.gameObject;
			AudioSource audioSource2 = gameObject2.AddComponent<AudioSource>();
			actionSrc = audioSource2;
			GameObject gameObject3 = base.gameObject;
			AudioSource audioSource3 = gameObject3.AddComponent<AudioSource>();
			timeSrc = audioSource3;
			AudioSource[] array = new AudioSource[3] { vibeSrc, actionSrc, timeSrc };
			UnityEngine.Object obj2 = null;
			UnityEngine.Object obj3 = null;
			while ((nint)obj3 < array.Length)
			{
				array[(object)obj2].playOnAwake = false;
				array[(object)obj2].loop = true;
				array[(object)obj2].spatialBlend = 0f;
				float volume2 = src.volume;
				float volume3 = volume2 * loopVolumeScale;
				array[(object)obj2].volume = volume3;
				obj2 = (UnityEngine.Object)(obj2 + 1);
				obj3 = obj2;
			}
			Dictionary<string, AudioClip> dictionary = new Dictionary<string, AudioClip>();
			touchMap = dictionary;
			if (touchClips == null)
			{
				return;
			}
			TouchSfx[] array2 = touchClips;
			UnityEngine.Object obj4 = null;
			while ((nint)obj4 < array2.Length)
			{
				TouchSfx touchSfx = array2[(object)obj4];
				if (array2[(object)obj4] != null && !string.IsNullOrEmpty(touchSfx.commandId) && touchSfx.clip != null)
				{
					((Dictionary<object, object>)(object)touchMap)[(object)touchSfx.commandId] = touchSfx.clip;
				}
				obj4 = (UnityEngine.Object)(obj4 + 1);
			}
		}

		private void OnDestroy()
		{
			if (Instance == this)
			{
				Instance = null;
			}
		}

		public void SetVolume(float v)
		{
			src.volume = v;
			if (vibeSrc != null)
			{
				float volume = v * loopVolumeScale;
				vibeSrc.volume = volume;
			}
			if (actionSrc != null)
			{
				float volume2 = v * loopVolumeScale;
				actionSrc.volume = volume2;
			}
			if (timeSrc != null)
			{
				float volume3 = v * loopVolumeScale;
				timeSrc.volume = volume3;
			}
			PlayerPrefs.SetFloat("SE", v);
			PlayerPrefs.Save();
		}

		private void Update()
		{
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
			SyncLoop(target: (!gameState.vibeOn || !gameState.vibeAttached) ? null : vibeLoop, s: vibeSrc);
			AudioClip target;
			if (!gameState.isInSex)
			{
				bool isMasturbating = gameStateManager.State.IsMasturbating;
				bool flag = !isMasturbating;
				target = null;
				if (!flag)
				{
					target = masturbationLoop;
				}
			}
			else
			{
				if (gameState.currentSexTempo != SexTempo.Normal)
				{
					if (gameState.currentSexTempo != SexTempo.Fast)
					{
						goto IL_0135;
					}
					if (sexLoopFast != null)
					{
						target = sexLoopFast;
						goto IL_0202;
					}
				}
				if (!(sexLoopNormal != null))
				{
					goto IL_0135;
				}
				target = sexLoopNormal;
			}
			goto IL_0202;
			IL_0135:
			target = sexLoopSlow;
			goto IL_0202;
			IL_0202:
			SyncLoop(actionSrc, target);
		}

		private AudioClip GetSexLoopClip(SexTempo tempo)
		{
			if (tempo != SexTempo.Normal)
			{
				if (tempo != SexTempo.Fast)
				{
					goto IL_008f;
				}
				if (sexLoopFast != null)
				{
					return sexLoopFast;
				}
			}
			if (sexLoopNormal != null)
			{
				return sexLoopNormal;
			}
			goto IL_008f;
			IL_008f:
			return sexLoopSlow;
		}

		private void SyncLoop(AudioSource s, AudioClip target)
		{
			if (!(s != null))
			{
				return;
			}
			if (target != null)
			{
				AudioClip clip = s.clip;
				if (!(clip != target))
				{
					if (s.isPlaying)
					{
						return;
					}
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
				}
				s.Play();
			}
			else
			{
				if (s.isPlaying)
				{
					s.Stop();
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
			}
		}

		public void MarkStrainSuccess()
		{
			strainSuccessPending = true;
			float time = Time.time;
			strainSuccessMarkTime = time;
		}

		private bool ConsumeStrainSuccess()
		{
			if (!strainSuccessPending)
			{
				strainSuccessPending = false;
				return false;
			}
			float time = Time.time;
			float num = time - strainSuccessMarkTime;
			bool flag = 10f < num;
			float num2 = 10f - num;
			bool flag2 = num2 == 0f;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			bool result = flag4 & flag3;
			strainSuccessPending = false;
			return result;
		}

		public void PlayOrderMurmurWithReaction()
		{
			//IL_0142: Expected Obj, but got I4
			//IL_0182: Expected F4, but got I4
			if (!(src != null))
			{
				return;
			}
			if (playerOrderSound != null)
			{
				src.PlayOneShot(playerOrderSound);
			}
			AudioClip clip;
			if (!strainSuccessPending)
			{
				strainSuccessPending = false;
			}
			else
			{
				float time = Time.time;
				float num = time - strainSuccessMarkTime;
				bool flag = 10f < num;
				float num2 = 10f - num;
				bool flag2 = num2 == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				object obj = flag4 & flag3;
				strainSuccessPending = false;
				if (obj != null)
				{
					clip = reactionStrainOkSfx;
					goto IL_0099;
				}
			}
			clip = reactionOkSfx;
			goto IL_0099;
			IL_0099:
			float delay = ((!(playerOrderSound != null)) ? 0f : playerOrderSound.length);
			QueueAfterDelay(clip, delay);
		}

		public void PlayOrderMurmurWithRefuse()
		{
			//IL_00b2: Expected F4, but got I4
			if (src != null)
			{
				if (playerOrderSound != null)
				{
					src.PlayOneShot(playerOrderSound);
				}
				QueueAfterDelay(delay: (!(playerOrderSound != null)) ? 0f : playerOrderSound.length, clip: reactionRefuseSfx);
			}
		}

		public void PlayReactionRefuse()
		{
			PlayOne(reactionRefuseSfx);
		}

		public void PlayReactionStrainPanel()
		{
			PlayOne(reactionStrainPanelSfx);
		}

		private void QueueAfterDelay(AudioClip clip, float delay)
		{
			if (orderReactionCo != null)
			{
				StopCoroutine(orderReactionCo);
			}
			_003CPlayAfterRoutine_003Ed__49 obj = new _003CPlayAfterRoutine_003Ed__49(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.clip = clip;
			obj.delay = delay;
			Coroutine coroutine = StartCoroutine(obj);
			orderReactionCo = coroutine;
		}

		[IteratorStateMachine(typeof(_003CPlayAfterRoutine_003Ed__49))]
		private IEnumerator PlayAfterRoutine(AudioClip clip, float delay)
		{
			_003CPlayAfterRoutine_003Ed__49 obj = new _003CPlayAfterRoutine_003Ed__49(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.clip = clip;
			obj.delay = delay;
			return obj;
		}

		public void PlayPlayerOrderSound()
		{
			if (src != null && playerOrderSound != null)
			{
				src.PlayOneShot(playerOrderSound);
			}
		}

		public void PlayClothesOnOff()
		{
			//IL_0101: Expected Obj, but got I4
			//IL_0174: Expected F4, but got I4
			if (!(src != null))
			{
				return;
			}
			if (clothesOnOff != null)
			{
				src.PlayOneShot(clothesOnOff);
			}
			if (!strainSuccessPending)
			{
				strainSuccessPending = false;
				return;
			}
			float time = Time.time;
			float num = time - strainSuccessMarkTime;
			bool flag = 10f < num;
			float num2 = 10f - num;
			bool flag2 = num2 == 0f;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			object obj = flag4 & flag3;
			strainSuccessPending = false;
			if (obj != null)
			{
				QueueAfterDelay(delay: (!(clothesOnOff != null)) ? 0f : clothesOnOff.length, clip: reactionStrainOkSfx);
			}
		}

		public void PlayTouch(string commandId)
		{
			if (!(src != null))
			{
				return;
			}
			if (touchMap != null && ((Dictionary<object, object>)(object)touchMap).TryGetValue((object)commandId, out object value) && (UnityEngine.Object)value != null)
			{
				src.PlayOneShot((AudioClip)value);
			}
			if (!(src != null) || danaReactions == null)
			{
				return;
			}
			AudioClip[] array = danaReactions;
			if (array.Length != 0)
			{
				int num = UnityEngine.Random.Range(0, array.Length);
				if (array[num] != null)
				{
					src.PlayOneShot(array[num]);
				}
			}
		}

		private void PlayRandomReaction()
		{
			if (!(src != null) || danaReactions == null)
			{
				return;
			}
			AudioClip[] array = danaReactions;
			if (array.Length != 0)
			{
				int num = UnityEngine.Random.Range(0, array.Length);
				if (array[num] != null)
				{
					src.PlayOneShot(array[num]);
				}
			}
		}

		public void PlayPoseChangeChair()
		{
			PlayOne(poseChangeChair);
		}

		public void PlayFellatioRound()
		{
			PlayOne(fellatioRound);
		}

		public void PlayDetectSting()
		{
			PlayOne(detectSting);
		}

		public void PlayPlayerMasturbation()
		{
			PlayOne(playerMasturbationSfx);
		}

		public void PlayCumshot()
		{
			PlayOne(cumshotSfx);
		}

		public void PlayGuestMove()
		{
			PlayOne(guestMoveSfx);
		}

		public void PlayMyDick()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 2 Invalid \"Jump target not found in method: 0x180425810\"");
		}

		public void PlayDanaOrgasm()
		{
			PlayOne(danaOrgasmSfx);
		}

		public void SetTimeRollActive(bool active)
		{
			if (timeSrc != null)
			{
				SyncLoop(target: (!active) ? null : timeRollLoop, s: timeSrc);
			}
		}

		private void PlayOne(AudioClip clip)
		{
			if (src != null && clip != null)
			{
				src.PlayOneShot(clip);
			}
		}
	}
}
