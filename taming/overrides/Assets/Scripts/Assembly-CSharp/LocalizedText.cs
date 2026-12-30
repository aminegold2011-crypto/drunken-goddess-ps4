using UnityEngine;
using UnityEngine.UI;

public class LocalizedText : MonoBehaviour
{
	[Header("Language setting")]
	[SerializeField]
	public string textKey;

	private Text textComponent;

	public string suffix;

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
		UpdateText();
	}

	public LocalizedText()
	{
		textKey = "";
		suffix = "";
	}
}
