using UnityEngine;

namespace Reception.Controllers
{
	public class SfxManager : MonoBehaviour
	{
		[Header("Audio Source")]
		public AudioSource source;

		[Header("Clips")]
		public AudioClip cursorMove;

		public AudioClip confirm;

		public AudioClip back;

		public static SfxManager Instance { get; private set; }

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				Object.Destroy(gameObject);
				return;
			}
			Instance = this;
			if (source == null)
			{
				source = GetComponent<AudioSource>();
			}
			if (source != null)
			{
				source.volume = PlayerPrefs.GetFloat("SE", 0.5f);
			}
		}

		public void SetVolume(float v)
		{
			if (source != null)
			{
				source.volume = v;
			}
			PlayerPrefs.SetFloat("SE", v);
			PlayerPrefs.Save();
		}

		// HYPOTHESIS: the recovered IL for PlayCursor (RVA 0x2654) is only an 11-byte
		// "Invalid instruction: 2 Invalid Jump target not found in method: 0x180486E30" stub
		// (Cpp2IL lost the body). PlayConfirm/PlayBack (RVA 0x11bc60/0x11bc7c) are identical
		// 13-byte wrappers that call Play(field) with the matching clip field; cursorMove is the
		// only remaining clip field and has no other referenced playback path.
		public void PlayCursor()
		{
			Play(cursorMove);
		}

		public void PlayConfirm()
		{
			Play(confirm);
		}

		public void PlayBack()
		{
			Play(back);
		}

		private void Play(AudioClip clip)
		{
			if (source != null && clip != null)
			{
				source.PlayOneShot(clip);
			}
		}
	}
}
