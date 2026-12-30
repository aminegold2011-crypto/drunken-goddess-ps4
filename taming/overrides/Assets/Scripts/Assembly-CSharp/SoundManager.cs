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
		float num = PlayerPrefs.GetFloat("BGM", 0.5f);
		float num2 = PlayerPrefs.GetFloat("SE", 0.5f);
		float num3 = PlayerPrefs.GetFloat("Voice", 0.5f);
		bgmVolume = num;
		BGM.volume = num;
		SE.volume = num2;
		Voice.volume = num3;
	}

	private void Update()
	{
		if (!(BGM != null))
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
		duck = Mathf.MoveTowards(duck, target, Time.unscaledDeltaTime * speed);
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
		if (index >= 0 && index < bgmClips.Length)
		{
			BGM.clip = bgmClips[index];
			BGM.Play();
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
		if (index >= 0 && index < seClips.Length)
		{
			SE.clip = seClips[index];
			SE.Play();
		}
	}

	public void OnConfirmButtonClick()
	{
		PlayerPrefs.SetFloat("BGM", bgmVolume);
		PlayerPrefs.SetFloat("SE", SE.volume);
		PlayerPrefs.SetFloat("Voice", Voice.volume);
		PlayerPrefs.Save();
	}

	public void PlayComputerBGM()
	{
		if (bgmClips.Length > 7)
		{
			BGM.clip = bgmClips[7];
			BGM.Play();
		}
	}

	public void PlayLobbyBGM()
	{
		DataManager dataManager = DataManager.instance;
		PlayerData nowPlayer = dataManager.nowPlayer;
		int num = ((nowPlayer._shopState == 2) ? 1 : 2);
		if (num < bgmClips.Length)
		{
			BGM.clip = bgmClips[num];
			BGM.Play();
		}
	}
}
