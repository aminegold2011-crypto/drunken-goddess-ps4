using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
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
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				ReceptionSfxManager receptionSfxManager = _003C_003E4__this;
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
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
				}
				bool flag = clip != null;
				if ((object)receptionSfxManager == null)
				{
					throw new NullReferenceException();
				}
				if (flag && receptionSfxManager.src != null)
				{
					receptionSfxManager.src.PlayOneShot(clip);
				}
				receptionSfxManager.orderReactionCo = null;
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
			if (Instance != null && Instance != this)
			{
				UnityEngine.Object.Destroy(base.gameObject);
				return;
			}
			Instance = this;
			src = GetComponent<AudioSource>();
			src.playOnAwake = false;
			src.loop = false;
			src.spatialBlend = 0f;
			src.volume = PlayerPrefs.GetFloat("SE", 0.5f);
			vibeSrc = base.gameObject.AddComponent<AudioSource>();
			actionSrc = base.gameObject.AddComponent<AudioSource>();
			timeSrc = base.gameObject.AddComponent<AudioSource>();
			AudioSource[] array = new AudioSource[3] { vibeSrc, actionSrc, timeSrc };
			for (int i = 0; i < array.Length; i++)
			{
				array[i].playOnAwake = false;
				array[i].loop = true;
				array[i].spatialBlend = 0f;
				array[i].volume = src.volume * loopVolumeScale;
			}
			touchMap = new Dictionary<string, AudioClip>();
			if (touchClips == null)
			{
				return;
			}
			TouchSfx[] array2 = touchClips;
			for (int j = 0; j < array2.Length; j++)
			{
				TouchSfx touchSfx = array2[j];
				if (array2[j] != null && !string.IsNullOrEmpty(touchSfx.commandId) && touchSfx.clip != null)
				{
					touchMap[touchSfx.commandId] = touchSfx.clip;
				}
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
				vibeSrc.volume = v * loopVolumeScale;
			}
			if (actionSrc != null)
			{
				actionSrc.volume = v * loopVolumeScale;
			}
			if (timeSrc != null)
			{
				timeSrc.volume = v * loopVolumeScale;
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
			SyncLoop(vibeSrc, (gameState.vibeOn && gameState.vibeAttached) ? vibeLoop : null);
			AudioClip target;
			if (!gameState.isInSex)
			{
				target = (gameStateManager.State.IsMasturbating ? masturbationLoop : null);
			}
			else
			{
				target = GetSexLoopClip(gameState.currentSexTempo);
			}
			SyncLoop(actionSrc, target);
		}

		private AudioClip GetSexLoopClip(SexTempo tempo)
		{
			if (tempo != SexTempo.Normal)
			{
				if (tempo != SexTempo.Fast)
				{
					return sexLoopSlow;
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
				if (s.clip != target)
				{
					s.clip = target;
				}
				else if (s.isPlaying)
				{
					return;
				}
				s.Play();
			}
			else
			{
				if (s.isPlaying)
				{
					s.Stop();
				}
				s.clip = null;
			}
		}

		public void MarkStrainSuccess()
		{
			strainSuccessPending = true;
			strainSuccessMarkTime = Time.time;
		}

		private bool ConsumeStrainSuccess()
		{
			if (!strainSuccessPending)
			{
				strainSuccessPending = false;
				return false;
			}
			float num = Time.time - strainSuccessMarkTime;
			bool flag = 10f < num;
			bool flag2 = (10f - num) == 0f;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			bool result = flag4 & flag3;
			strainSuccessPending = false;
			return result;
		}

		public void PlayOrderMurmurWithReaction()
		{
			if (!(src != null))
			{
				return;
			}
			if (playerOrderSound != null)
			{
				src.PlayOneShot(playerOrderSound);
			}
			AudioClip clip;
			if (!ConsumeStrainSuccess())
			{
				clip = reactionOkSfx;
			}
			else
			{
				clip = reactionStrainOkSfx;
			}
			float delay = ((playerOrderSound != null) ? playerOrderSound.length : 0f);
			QueueAfterDelay(clip, delay);
		}

		public void PlayOrderMurmurWithRefuse()
		{
			if (src != null)
			{
				if (playerOrderSound != null)
				{
					src.PlayOneShot(playerOrderSound);
				}
				QueueAfterDelay(reactionRefuseSfx, (playerOrderSound != null) ? playerOrderSound.length : 0f);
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
			orderReactionCo = StartCoroutine(PlayAfterRoutine(clip, delay));
		}

		[IteratorStateMachine(typeof(_003CPlayAfterRoutine_003Ed__49))]
		private IEnumerator PlayAfterRoutine(AudioClip clip, float delay)
		{
			_003CPlayAfterRoutine_003Ed__49 obj = new _003CPlayAfterRoutine_003Ed__49(0);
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
			if (!(src != null))
			{
				return;
			}
			if (clothesOnOff != null)
			{
				src.PlayOneShot(clothesOnOff);
			}
			if (!ConsumeStrainSuccess())
			{
				return;
			}
			QueueAfterDelay(reactionStrainOkSfx, (clothesOnOff != null) ? clothesOnOff.length : 0f);
		}

		public void PlayTouch(string commandId)
		{
			if (!(src != null))
			{
				return;
			}
			if (touchMap != null && touchMap.TryGetValue(commandId, out AudioClip value) && value != null)
			{
				src.PlayOneShot(value);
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
			PlayOne(myDickSfx);
		}

		public void PlayDanaOrgasm()
		{
			PlayOne(danaOrgasmSfx);
		}

		public void SetTimeRollActive(bool active)
		{
			if (timeSrc != null)
			{
				SyncLoop(timeSrc, active ? timeRollLoop : null);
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
