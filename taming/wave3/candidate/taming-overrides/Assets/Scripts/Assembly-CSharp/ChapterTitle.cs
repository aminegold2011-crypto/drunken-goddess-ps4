using System;
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Text), typeof(CanvasGroup))]
public class ChapterTitle : MonoBehaviour
{
	public const int ChapterCount = 3;

	private Text text;

	public CanvasGroup Group { get; private set; }

	public static string Title(int chapter, int smChoice, int lang = -1)
	{
		string key = "ui.chapter." + chapter.ToString();
		string suffix = null;
		if (smChoice == 1)
		{
			suffix = ".s";
		}
		else if (smChoice == 2)
		{
			suffix = ".m";
		}
		if (suffix != null && UIText.Has(key + suffix))
		{
			key += suffix;
		}
		if (lang < 0)
		{
			return UIText.Get(key);
		}
		return UIText.Get(key, lang);
	}

	private void Awake()
	{
		text = GetComponent<Text>();
		Group = GetComponent<CanvasGroup>();
	}

	private void OnEnable()
	{
		DataManager.OnLanguageChanged += Refresh;
	}

	private void OnDisable()
	{
		DataManager.OnLanguageChanged -= Refresh;
	}

	private void Start()
	{
		Refresh();
	}

	public void Refresh()
	{
		int language = PlayerPrefs.GetInt("Language", 1);
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		int chapter = nowPlayer.currentChapter;
		if (chapter < 1)
		{
			chapter = 1;
		}
		else if (chapter > ChapterCount)
		{
			chapter = ChapterCount;
		}
		string label = string.Format(UIText.Get("ui.chapter.label", language), chapter);
		string chapterName = Title(chapter, nowPlayer.smChoice, language);
		Font font = DataManager.instance.GetCurrentFont();
		if (font != null)
		{
			text.font = font;
		}
		text.text = "<size=22><color=#B8AFA0>" + label + "</color></size>  <size=27><color=#FFDFA0>" + chapterName + "</color></size>";
	}
}
