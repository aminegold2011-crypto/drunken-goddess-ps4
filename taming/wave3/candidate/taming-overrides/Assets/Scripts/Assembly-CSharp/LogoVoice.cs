using System.Collections;
using UnityEngine;

public class LogoVoice : MonoBehaviour
{
	[SerializeField]
	private AudioClip clip;

	[Tooltip("Seconds after the scene starts (the logo takes 1 second to fade in, the clip starts with 0.7s of silence)")]
	[SerializeField]
	private float delay = 0.3f;

	private IEnumerator Start()
	{
		yield return new WaitForSeconds(delay);
		AudioSource audioSource = gameObject.AddComponent<AudioSource>();
		audioSource.PlayOneShot(clip, PlayerPrefs.GetFloat("Voice", 0.5f));
	}
}
