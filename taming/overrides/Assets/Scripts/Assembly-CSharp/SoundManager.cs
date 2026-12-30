using System;
using UnityEngine;

public class SoundManager : MonoBehaviour
{
	public AudioSource BGM;

	public AudioSource SE;

	public AudioSource Voice;

	[Header("BGM List")]
	public AudioClip[] bgmClips;

	public AudioClip[] seClips;

	private float bgmVolume = 0.5f;

	private float duck = 1f;

	[NonSerialized]
	public float bgmFade = 1f;

	private void Start()
	{
		float bgm = PlayerPrefs.GetFloat("BGM", 0.5f);
		float se = PlayerPrefs.GetFloat("SE", 0.5f);
		float voice = PlayerPrefs.GetFloat("Voice", 0.5f);
		bgmVolume = bgm;
		BGM.volume = bgm;
		SE.volume = se;
		Voice.volume = voice;
	}

	private void Update()
	{
		if (BGM == null)
		{
			return;
		}
		float target;
		float speed;
		if (Voice != null && Voice.isPlaying)
		{
			target = 0.5f;
			speed = 3.3333333f;
		}
		else
		{
			target = 1f;
			speed = 1.25f;
		}
		float step = Time.unscaledDeltaTime * speed;
		duck = Mathf.MoveTowards(duck, target, step);
		BGM.volume = duck * bgmVolume * bgmFade;
	}

	public void SetBgmVolume(float volume)
	{
		bgmVolume = volume;
		BGM.volume = volume * duck * bgmFade;
	}

	public void SetSeVolume(float volume)
	{
		SE.volume = volume;
	}

	public void SetVoiceVolume(float volume)
	{
		Voice.volume = volume;
	}

	public void PlayBGM(int index)
	{
		if (index >= 0)
		{
			AudioClip[] array = bgmClips;
			if (index < array.Length)
			{
				BGM.clip = array[index];
				BGM.Play();
			}
		}
	}

	public void PlayBGM(AudioClip newClip)
	{
		BGM.clip = newClip;
		BGM.Play();
	}

	public void StopBGM()
	{
		BGM.Stop();
	}

	public void PauseBGM()
	{
		BGM.Pause();
	}

	public void ResumeBGM()
	{
		BGM.UnPause();
	}

	public void PlaySE(int index)
	{
		if (index >= 0)
		{
			AudioClip[] array = seClips;
			if (index < array.Length)
			{
				SE.clip = array[index];
				SE.Play();
			}
		}
	}

	public void OnConfirmButtonClick()
	{
		PlayerPrefs.SetFloat("BGM", bgmVolume);
		float volume = SE.volume;
		PlayerPrefs.SetFloat("SE", volume);
		float volume2 = Voice.volume;
		PlayerPrefs.SetFloat("Voice", volume2);
		PlayerPrefs.Save();
	}

	public void PlayComputerBGM()
	{
		AudioClip[] array = bgmClips;
		if (array.Length > 7)
		{
			BGM.clip = array[7];
			BGM.Play();
		}
	}

	public void PlayLobbyBGM()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		int index = ((nowPlayer._shopState == 2) ? 1 : 2);
		AudioClip[] array = bgmClips;
		if (index < array.Length)
		{
			BGM.clip = array[index];
			BGM.Play();
		}
	}
}
