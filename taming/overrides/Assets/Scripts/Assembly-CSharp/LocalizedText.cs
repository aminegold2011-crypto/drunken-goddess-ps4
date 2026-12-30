using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class LocalizedText : MonoBehaviour
{
	[Header("Language setting")]
	[SerializeField]
	private string textKey;

	private Text textComponent;

	private string suffix;

	private void Awake()
	{
		Text component = GetComponent<Text>();
		textComponent = component;
	}

	private void Start()
	{
		UpdateText();
	}

	public void UpdateText()
	{
		if (textComponent != null)
		{
			string text = LanguageManager.GetText(textKey);
			string text2 = text + suffix;
			textComponent.text = text2;
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				textComponent.font = currentFont;
			}
		}
	}

	public void SetKey(string newKey, string newSuffix = "")
	{
		textKey = newKey;
		suffix = newSuffix;
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 19 Invalid \"Jump target not found in method: 0x18056EEA0\"");
	}

	public LocalizedText()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A71C7]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		textKey = "";
		suffix = "";
	}
}
