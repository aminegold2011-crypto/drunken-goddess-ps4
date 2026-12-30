using Cpp2ILInjected;
using UnityEngine;

public class LanguageSetting : MonoBehaviour
{
	private void Start()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A679D]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (!PlayerPrefs.HasKey("Language"))
		{
			PlayerPrefs.SetInt("Language", 1);
			PlayerPrefs.Save();
		}
	}
}
