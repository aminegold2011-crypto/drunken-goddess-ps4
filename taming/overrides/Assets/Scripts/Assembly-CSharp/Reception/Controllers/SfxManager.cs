using Cpp2ILInjected;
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
				GameObject obj = gameObject;
				Object.Destroy(obj);
				return;
			}
			Instance = this;
			if (source == null)
			{
				AudioSource component = GetComponent<AudioSource>();
				source = component;
			}
			if (source != null)
			{
				float volume = PlayerPrefs.GetFloat("SE", 0.5f);
				source.volume = volume;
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
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 2 Invalid \"Jump target not found in method: 0x180486E30\"");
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
