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
