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
			//IL_016d: Expected Obj, but got I4
			//IL_0176: Expected Obj, but got I4
			//IL_01ea: Unknown result type (might be due to invalid IL or missing references)
			//IL_01ef: Expected Obj, but got Unknown
			//IL_033f: Expected F4, but got I4
			//IL_0361: Expected F4, but got I4
			//IL_0383: Expected F4, but got I4
			float num = PlayerPrefs.GetFloat("BGM", 0.5f);
			AudioSource[] array = srcs;
			bgmVolume = num;
			AudioSource component = GetComponent<AudioSource>();
			array[0] = component;
			AudioSource[] array2 = srcs;
			GameObject gameObject = base.gameObject;
			AudioSource audioSource = gameObject.AddComponent<AudioSource>();
			array2[1] = audioSource;
			AudioSource[] array3 = srcs;
			GameObject gameObject2 = base.gameObject;
			AudioSource audioSource2 = gameObject2.AddComponent<AudioSource>();
			array3[2] = audioSource2;
			GameObject gameObject3 = base.gameObject;
			AudioSource audioSource3 = gameObject3.AddComponent<AudioSource>();
			ambienceSrc = audioSource3;
			AudioSource[] array4 = new AudioSource[4];
			AudioSource[] array5 = srcs;
			array4[0] = array5[0];
			AudioSource[] array6 = srcs;
			array4[1] = array6[1];
			AudioSource[] array7 = srcs;
			array4[2] = array7[2];
			array4[3] = ambienceSrc;
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj2 < array4.Length)
			{
				array4[obj].loop = true;
				array4[obj].playOnAwake = false;
				array4[obj].spatialBlend = 0f;
				array4[obj].volume = 0f;
				obj++;
				obj2 = obj;
			}
			if (bgmClip != null)
			{
				AudioSource[] array8 = srcs;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
			}
			if (bgmTense50 != null)
			{
				AudioSource[] array9 = srcs;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
			}
			if (bgmDanger90 != null)
			{
				AudioSource[] array10 = srcs;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
			}
			if (ambienceClip != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
			}
			float[] array11 = w;
			array11[0] = 1.0653532E+09f;
			float[] array12 = w;
			array12[1] = 0f;
			float[] array13 = w;
			array13[2] = 0f;
			AudioSource[] array14 = srcs;
			array14[0].volume = bgmVolume;
		}

		private void Start()
		{
			//IL_0120: Expected Obj, but got I4
			//IL_00a9: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ae: Expected Obj, but got Unknown
			object obj = 0;
			do
			{
				AudioSource[] array = srcs;
				AudioClip clip = array[obj].clip;
				if (clip != null)
				{
					AudioSource[] array2 = srcs;
					if (!array2[obj].isPlaying)
					{
						AudioSource[] array3 = srcs;
						array3[obj].Play();
					}
				}
				obj++;
			}
			while ((nint)obj < 3);
			AudioClip clip2 = ambienceSrc.clip;
			if (clip2 != null)
			{
				ambienceSrc.Play();
			}
		}

		private void Update()
		{
			//IL_004f: Expected Obj, but got I4
			//IL_0058: Expected Obj, but got I4
			//IL_0061: Expected Obj, but got I4
			//IL_006a: Expected Obj, but got I4
			//IL_012a: Expected F4, but got I4
			//IL_0379: Unknown result type (might be due to invalid IL or missing references)
			//IL_037e: Expected Obj, but got Unknown
			//IL_0210: Expected Obj, but got I4
			//IL_03ca: Expected Obj, but got I4
			//IL_00d5: Unknown result type (might be due to invalid IL or missing references)
			//IL_00da: Expected Obj, but got Unknown
			//IL_00e3: Unknown result type (might be due to invalid IL or missing references)
			//IL_00e8: Expected Obj, but got Unknown
			//IL_017c: Expected Obj, but got I4
			//IL_01f9: Expected Obj, but got I4
			//IL_024b: Expected F4, but got I4
			//IL_0298: Unknown result type (might be due to invalid IL or missing references)
			//IL_029d: Expected Obj, but got Unknown
			//IL_032f: Expected F4, but got I4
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
			GuestGameState[] guests = gameState.guests;
			object obj = 0;
			object obj2 = 0;
			object obj3 = 0;
			object obj4 = 0;
			while ((nint)obj3 < guests.Length)
			{
				GuestGameState guestGameState = guests[obj4];
				if (guests[obj4] != null && guestGameState.isOccupied)
				{
					obj2 += guestGameState.suspicion;
					obj++;
				}
				obj4++;
				obj3 = obj4;
			}
			float num = (((nint)obj <= 0) ? 0f : ((float)obj2 / (float)obj));
			object obj5;
			if (!(num < 90f))
			{
				AudioSource[] array = srcs;
				AudioClip clip = array[2].clip;
				bool flag = clip == null;
				bool flag2 = !flag;
				obj5 = 2;
				if (flag2)
				{
					goto IL_03a8;
				}
			}
			else if (num < 50f)
			{
				goto IL_0207;
			}
			AudioSource[] array2 = srcs;
			AudioClip clip2 = array2[1].clip;
			bool flag3 = clip2 == null;
			bool flag4 = !flag3;
			obj5 = 1;
			if (!flag4)
			{
				goto IL_0207;
			}
			goto IL_03a8;
			IL_0207:
			obj5 = 0;
			goto IL_03a8;
			IL_03a8:
			float deltaTime = Time.deltaTime;
			float maxDelta = deltaTime / 5f;
			object obj6 = 0;
			do
			{
				float[] array3 = w;
				float target = ((obj6 != obj5) ? 0f : 1f);
				float num2 = Mathf.MoveTowards(array3[obj6], target, maxDelta);
				array3[obj6] = num2;
				AudioSource[] array4 = srcs;
				float[] array5 = w;
				float volume = array5[obj6] * bgmVolume;
				array4[obj6].volume = volume;
				obj6++;
			}
			while ((nint)obj6 < 3);
			float num3 = num - 50f;
			float num4 = num3 / 40f;
			if (!(0f > num4))
			{
				if (num4 > 1f)
				{
					num4 = 1f;
				}
			}
			else
			{
				num4 = 0f;
			}
			float num5 = num4 * bgmVolume;
			float volume2 = num5 * ambienceVolumeScale;
			ambienceSrc.volume = volume2;
		}

		private float GetAverageSuspicion(GameState state)
		{
			//IL_001b: Expected Obj, but got I4
			//IL_0024: Expected Obj, but got I4
			//IL_002d: Expected Obj, but got I4
			//IL_0036: Expected Obj, but got I4
			//IL_00f3: Expected F4, but got I4
			//IL_00fc: Unknown result type (might be due to invalid IL or missing references)
			//IL_0101: Expected Obj, but got Unknown
			//IL_00a1: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a6: Expected Obj, but got Unknown
			//IL_00af: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b4: Expected Obj, but got Unknown
			GuestGameState[] guests = state.guests;
			object obj = 0;
			object obj2 = 0;
			object obj3 = 0;
			object obj4 = 0;
			while ((nint)obj < guests.Length)
			{
				GuestGameState guestGameState = guests[obj2];
				if (guests[obj2] != null && guestGameState.isOccupied)
				{
					obj3 += guestGameState.suspicion;
					obj4++;
				}
				obj2++;
				obj = obj2;
			}
			if ((nint)obj4 > 0)
			{
				return (float)obj3 / (float)obj4;
			}
			return 0f;
		}

		public void SetVolume(float v)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A68DE]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bgmVolume = v;
			PlayerPrefs.SetFloat("BGM", v);
			PlayerPrefs.Save();
		}

		public ReceptionBgmManager()
		{
			AudioSource[] array = new AudioSource[3];
			srcs = array;
			float[] array2 = new float[3];
			w = array2;
		}
	}
}
