using UnityEngine;

public static class LanguageDefault
{
	public const string Key = "Language";

	public const int Default = 0;

	private const int Count = 5;

	// Reconstructed from recovered Assembly-CSharp.dll IL (LanguageDefault::Ensure RVA 0x296b0).
	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
	private static void Ensure()
	{
		if (!PlayerPrefs.HasKey(Key))
		{
			PlayerPrefs.SetInt(Key, Default);
			PlayerPrefs.Save();
			return;
		}
		int value = PlayerPrefs.GetInt(Key, Default);
		if (value > Count - 1)
		{
			PlayerPrefs.SetInt(Key, Default);
			PlayerPrefs.Save();
		}
	}
}
