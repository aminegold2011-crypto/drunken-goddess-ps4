using UnityEngine;

public class LanguageSetting : MonoBehaviour
{
	// Reconstructed from recovered Assembly-CSharp.dll IL (LanguageSetting::Start).
	private void Start()
	{
		if (!PlayerPrefs.HasKey("Language"))
		{
			PlayerPrefs.SetInt("Language", 1);
			PlayerPrefs.Save();
		}
	}
}
