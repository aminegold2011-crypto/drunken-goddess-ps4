using UnityEngine;

public class LanguageSetting : MonoBehaviour
{
	private void Start()
	{
		if (!PlayerPrefs.HasKey("Language"))
		{
			PlayerPrefs.SetInt("Language", 1);
			PlayerPrefs.Save();
		}
	}
}
