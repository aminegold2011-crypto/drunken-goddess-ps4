using System;
using System.Collections.Generic;
using Cpp2ILInjected;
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

		private unsafe void Awake()
		{
			//IL_0304: Expected Obj, but got I
			//IL_032d: Expected Obj, but got I
			//IL_038c: Expected Obj, but got I
			//IL_038c: Expected Obj, but got I
			//IL_03b3: Expected Obj, but got I
			//IL_03d7: Expected Obj, but got I
			//IL_0438: Expected Obj, but got I
			//IL_0438: Expected Obj, but got I
			if (Instance != null && Instance != this)
			{
				GameObject obj = base.gameObject;
				UnityEngine.Object.Destroy(obj);
				return;
			}
			Instance = this;
			AudioSource component = GetComponent<AudioSource>();
			src = component;
			if ((object)src != null)
			{
				src.playOnAwake = false;
				if ((object)src != null)
				{
					src.loop = false;
					if ((object)src != null)
					{
						src.spatialBlend = 0f;
						float volume = PlayerPrefs.GetFloat("SE", 0.5f);
						if ((object)src != null)
						{
							src.volume = volume;
							GameObject gameObject = base.gameObject;
							if ((object)gameObject != null)
							{
								AudioSource audioSource = gameObject.AddComponent<AudioSource>();
								loopSrc = audioSource;
								if ((object)loopSrc != null)
								{
									loopSrc.playOnAwake = false;
									if ((object)loopSrc != null)
									{
										loopSrc.loop = true;
										if ((object)loopSrc != null)
										{
											loopSrc.spatialBlend = 0f;
											if ((object)src != null)
											{
												float volume2 = src.volume;
												if ((object)loopSrc != null)
												{
													loopSrc.volume = volume2;
													clipMap = new Dictionary<string, AudioClip>();
													if (voiceClips != null)
													{
														foreach (VoiceEntry entry in voiceClips)
														{
															if (entry == null)
															{
																continue;
															}
															if (string.IsNullOrEmpty(entry.key))
															{
																continue;
															}
															if (entry.clip != null)
															{
																clipMap[entry.key] = entry.clip;
																if (entry.key.StartsWith("dana.customer_touch"))
																{
																	customerTouchKeys.Add(entry.key);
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
			if (src != null && clipMap != null && !string.IsNullOrEmpty(key) && ((Dictionary<object, object>)(object)clipMap).TryGetValue((object)key, out object value) && (UnityEngine.Object)value != null)
			{
				src.Stop();
				src.PlayOneShot((AudioClip)value);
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
				if (((Dictionary<object, object>)(object)clipMap).TryGetValue((object)key, out object value) && (UnityEngine.Object)value != null)
				{
					src.Stop();
					src.PlayOneShot((AudioClip)value);
				}
			}
		}

		private void Update()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A68C1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			bool flag = (object)GameStateManager.Instance == null;
			string key = null;
			if (!flag)
			{
				GameState gameState = gameStateManager.State;
				bool flag2 = gameStateManager.State == null;
				key = null;
				if (!flag2)
				{
					bool flag3 = !gameState.isInBlowjob;
					key = null;
					if (!flag3)
					{
						if (gameState.blowjobCountThisSession <= 1)
						{
							SyncFellatioLoop("dana.fellatio.loop.weak");
							return;
						}
						bool flag4 = gameState.blowjobCountThisSession != 2;
						key = "dana.fellatio.loop.strong";
						if (!flag4)
						{
							key = "dana.fellatio.loop.mid";
						}
					}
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
			bool flag = key == null;
			UnityEngine.Object obj = null;
			if (!flag)
			{
				bool flag2 = clipMap == null;
				obj = null;
				if (!flag2)
				{
					bool flag3 = ((Dictionary<object, object>)(object)clipMap).TryGetValue((object)key, out object value);
					bool flag4 = !flag3;
					obj = null;
					if (!flag4)
					{
						obj = (UnityEngine.Object)value;
					}
				}
			}
			if (obj != null)
			{
				// @181B31120 is AudioSource.set_clip (unresolved native-call target in Cpp2IL output).
				if (loopSrc.clip != (AudioClip)obj)
				{
					loopSrc.clip = (AudioClip)obj;
				}
				else if (loopSrc.isPlaying)
				{
					return;
				}
				loopSrc.Play();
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
