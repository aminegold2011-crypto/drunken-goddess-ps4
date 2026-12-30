using Cpp2ILInjected;
using UnityEngine;

public static class LanguageDefault
{
	public const string Key = "Language";

	public const int Default = 0;

	private const int Count = 5;

	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
	private static void Ensure()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EE7]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (PlayerPrefs.HasKey("Language"))
		{
			int num = PlayerPrefs.GetInt("Language", 0);
			if (num <= 4)
			{
				return;
			}
		}
		PlayerPrefs.SetInt("Language", 0);
		PlayerPrefs.Save();
	}
}
