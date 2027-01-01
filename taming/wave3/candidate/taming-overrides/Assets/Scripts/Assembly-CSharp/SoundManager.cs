using System;
using UnityEngine;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   SoundManager::Start (RVA 0xb9248), Update (0xb930c), SetBgmVolume (0xb9514),
//   SetSeVolume (0xb9564), SetVoiceVolume (0xb9580), PlayBGM(int) (0xb959c),
//   PlayBGM(AudioClip) (0xb9620), StopBGM (0xb9648), PauseBGM (0xb9660),
//   ResumeBGM (0xb9678), PlaySE(int) (0xb9690), OnConfirmButtonClick (0xb9714),
//   PlayComputerBGM (0xb97b4), PlayLobbyBGM (0xb9810), .ctor (0xb98e4).
// Start reads PlayerPrefs "BGM"/"SE"/"Voice" (default 0.5) and applies them to
// bgmVolume/BGM/SE/Voice; Update returns when BGM is null, otherwise chooses the duck
// target/speed (voice playing: 0.5f at 3.3333333f/s; else 1f at 1.25f/s), moves duck
// toward the target with the unscaled delta time (MoveTowards), then sets
// BGM.volume = duck * bgmVolume * bgmFade. OnConfirmButtonClick writes the three
// PlayerPrefs values and saves.
// HYPOTHESIS: each Play* method contains an unresolved native call at 0x181B31120 in
// the lifted IL just before AudioSource.Play(); it is restored as the AudioSource.clip
// setter with the checked clip (bgmClips[index] / seClips[index] / newClip). The
// lifted PlayComputerBGM lost the array element load after the length > 7 guard;
// restored as bgmClips[7]. The lifted PlayLobbyBGM computes
// (shopState == 2) ? 1 : 2 as the clip index (same idiom as MapManager.cs:910) and
// then plays if the index is within bgmClips. The lifted Update lost the
// Mathf.Abs/Mathf.Sign operands in its move step; restored with Mathf.MoveTowards.
// The always-true constant placeholder branches in Start/OnConfirmButtonClick are
// dead and omitted.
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
		float volume = PlayerPrefs.GetFloat("BGM", 0.5f);
		float volume2 = PlayerPrefs.GetFloat("SE", 0.5f);
		float volume3 = PlayerPrefs.GetFloat("Voice", 0.5f);
		bgmVolume = volume;
		BGM.volume = volume;
		SE.volume = volume2;
		Voice.volume = volume3;
	}

	private void Update()
	{
		if (!(BGM != null))
		{
			return;
		}
		float speed;
		float target;
		if (Voice != null && Voice.isPlaying)
		{
			speed = 3.3333333f;
			target = 0.5f;
		}
		else
		{
			speed = 1.25f;
			target = 1f;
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
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		int num = ((nowPlayer._shopState == 2) ? 1 : 2);
		if (num < bgmClips.Length)
		{
			BGM.clip = bgmClips[num];
			BGM.Play();
		}
	}
}
