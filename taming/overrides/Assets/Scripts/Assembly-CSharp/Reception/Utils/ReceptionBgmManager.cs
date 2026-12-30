using Cpp2ILInjected;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;

namespace Reception.Utils
{
	[RequireComponent(typeof(AudioSource))]
	public class ReceptionBgmManager : MonoBehaviour
	{
		[Tooltip("Idle BGM - average attention below 50% (keeps the existing Stealthy Touch.ogg wired)")]
		public AudioClip bgmClip;

		[Header("P2-2: Attention-Level BGM (unwired tiers keep the lower tier's clip)")]
		public AudioClip bgmTense50;

		public AudioClip bgmDanger90;

		[Header("P2-2: Murmur Ambience (ON from 50%, ramps 50->90)")]
		public AudioClip ambienceClip;

		[Range(0f, 1f)]
		public float ambienceVolumeScale = 1f;

		private const float CrossfadeSeconds = 5f;

		private AudioSource[] srcs;

		private float[] w;

		private AudioSource ambienceSrc;

		private float bgmVolume;

		private void Awake()
		{
			float num = PlayerPrefs.GetFloat("BGM", 0.5f);
			bgmVolume = num;
			srcs[0] = GetComponent<AudioSource>();
			srcs[1] = base.gameObject.AddComponent<AudioSource>();
			srcs[2] = base.gameObject.AddComponent<AudioSource>();
			ambienceSrc = base.gameObject.AddComponent<AudioSource>();
			AudioSource[] array = new AudioSource[4] { srcs[0], srcs[1], srcs[2], ambienceSrc };
			for (int i = 0; i < array.Length; i++)
			{
				array[i].loop = true;
				array[i].playOnAwake = false;
				array[i].spatialBlend = 0f;
				array[i].volume = 0f;
			}
			if (bgmClip != null)
			{
				srcs[0].clip = bgmClip;
			}
			if (bgmTense50 != null)
			{
				srcs[1].clip = bgmTense50;
			}
			if (bgmDanger90 != null)
			{
				srcs[2].clip = bgmDanger90;
			}
			if (ambienceClip != null)
			{
				ambienceSrc.clip = ambienceClip;
			}
			w[0] = 1f;
			w[1] = 0f;
			w[2] = 0f;
			srcs[0].volume = bgmVolume;
		}

		private void Start()
		{
			for (int i = 0; i < 3; i++)
			{
				if (srcs[i].clip != null && !srcs[i].isPlaying)
				{
					srcs[i].Play();
				}
			}
			if (ambienceSrc.clip != null)
			{
				ambienceSrc.Play();
			}
		}

		private void Update()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if (GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			GuestGameState[] guests = gameState.guests;
			float sum = 0f;
			int count = 0;
			for (int i = 0; i < guests.Length; i++)
			{
				GuestGameState guestGameState = guests[i];
				if (guests[i] != null && guestGameState.isOccupied)
				{
					sum += guestGameState.suspicion;
					count++;
				}
			}
			float num = ((count <= 0) ? 0f : (sum / (float)count));
			int tier = 0;
			if (num >= 90f && srcs[2].clip != null)
			{
				tier = 2;
			}
			else if (num >= 50f && srcs[1].clip != null)
			{
				tier = 1;
			}
			float maxDelta = Time.deltaTime / 5f;
			for (int j = 0; j < 3; j++)
			{
				float target = ((j == tier) ? 1f : 0f);
				w[j] = Mathf.MoveTowards(w[j], target, maxDelta);
				srcs[j].volume = w[j] * bgmVolume;
			}
			float num2 = (num - 50f) / 40f;
			if (0f > num2)
			{
				num2 = 0f;
			}
			else if (num2 > 1f)
			{
				num2 = 1f;
			}
			ambienceSrc.volume = num2 * bgmVolume * ambienceVolumeScale;
		}

		private float GetAverageSuspicion(GameState state)
		{
			GuestGameState[] guests = state.guests;
			float sum = 0f;
			int count = 0;
			for (int i = 0; i < guests.Length; i++)
			{
				GuestGameState guestGameState = guests[i];
				if (guests[i] != null && guestGameState.isOccupied)
				{
					sum += guestGameState.suspicion;
					count++;
				}
			}
			if (count > 0)
			{
				return sum / (float)count;
			}
			return 0f;
		}

		public void SetVolume(float v)
		{
			bgmVolume = v;
			PlayerPrefs.SetFloat("BGM", v);
			PlayerPrefs.Save();
		}

		public ReceptionBgmManager()
		{
			srcs = new AudioSource[3];
			w = new float[3];
		}
	}
}
