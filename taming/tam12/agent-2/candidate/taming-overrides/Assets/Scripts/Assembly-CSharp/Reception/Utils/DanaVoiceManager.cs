using System;
using System.Collections.Generic;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;

namespace Reception.Utils
{
	[RequireComponent(typeof(AudioSource))]
	public class DanaVoiceManager : MonoBehaviour
	{
		[Serializable]
		public class VoiceEntry
		{
			public string key;

			public AudioClip clip;
		}

		[Tooltip("Auto-filled via Tools > Reception > Auto-Fill Dana Voice Clips - no need to drag manually")]
		public List<VoiceEntry> voiceClips;

		private AudioSource src;

		private AudioSource loopSrc;

		private Dictionary<string, AudioClip> clipMap;

		private List<string> customerTouchKeys;

		public static DanaVoiceManager Instance { get; private set; }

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
			loopSrc = base.gameObject.AddComponent<AudioSource>();
			loopSrc.playOnAwake = false;
			loopSrc.loop = true;
			loopSrc.spatialBlend = 0f;
			loopSrc.volume = src.volume;
			clipMap = new Dictionary<string, AudioClip>();
			if (voiceClips != null)
			{
				foreach (VoiceEntry item in voiceClips)
				{
					if (item != null && !string.IsNullOrEmpty(item.key) && item.clip != null)
					{
						clipMap[item.key] = item.clip;
						if (item.key.StartsWith("dana.customer_touch"))
						{
							customerTouchKeys.Add(item.key);
						}
					}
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
			if (src != null)
			{
				src.volume = v;
			}
			if (loopSrc != null)
			{
				loopSrc.volume = v;
			}
			PlayerPrefs.SetFloat("SE", v);
			PlayerPrefs.Save();
		}

		public void PlayVoice(string key)
		{
			if (src != null && clipMap != null && !string.IsNullOrEmpty(key) && clipMap.TryGetValue(key, out AudioClip value) && value != null)
			{
				src.Stop();
				src.PlayOneShot(value);
			}
		}

		public void PlayRandomCustomerTouch()
		{
			if (!(src != null))
			{
				return;
			}
			List<string> list = customerTouchKeys;
			if (list.Count != 0)
			{
				int index = UnityEngine.Random.Range(0, list.Count);
				string key = list[index];
				if (clipMap.TryGetValue(key, out AudioClip value) && value != null)
				{
					src.Stop();
					src.PlayOneShot(value);
				}
			}
		}

		private void Update()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			string key = null;
			if (gameStateManager != null && gameStateManager.State != null)
			{
				GameState state = gameStateManager.State;
				if (state.isInBlowjob)
				{
					if (state.blowjobCountThisSession <= 1)
					{
						SyncFellatioLoop("dana.fellatio.loop.weak");
						return;
					}
					key = ((state.blowjobCountThisSession == 2) ? "dana.fellatio.loop.mid" : "dana.fellatio.loop.strong");
				}
			}
			SyncFellatioLoop(key);
		}

		private void SyncFellatioLoop(string key)
		{
			if (!(loopSrc != null))
			{
				return;
			}
			AudioClip audioClip = null;
			if (key != null && clipMap != null && clipMap.TryGetValue(key, out AudioClip value))
			{
				audioClip = value;
			}
			if (audioClip != null)
			{
				if (loopSrc.clip != audioClip)
				{
					loopSrc.clip = audioClip;
					loopSrc.Play();
				}
				else if (!loopSrc.isPlaying)
				{
					loopSrc.Play();
				}
			}
			else
			{
				if (loopSrc.isPlaying)
				{
					loopSrc.Stop();
				}
				loopSrc.clip = null;
			}
		}

		public DanaVoiceManager()
		{
			List<VoiceEntry> list = new List<VoiceEntry>();
			voiceClips = list;
			customerTouchKeys = new List<string>();
		}
	}
}
