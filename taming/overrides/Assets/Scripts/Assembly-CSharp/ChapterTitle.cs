using System;
using Cpp2ILInjected;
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
		// Reconstructed from ChapterTitle.Title IL: base key ui.chapter.<chapter>,
		// then prefer .s (smChoice==1) or .m (smChoice==2) suffix variant when
		// UIText.Has reports it exists. Cpp2IL dropped the chapter argument use
		// (`ldloca 17` without storing chapter into local 17) and the null check
		// on the suffix local.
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
		if (suffix != null)
		{
			string variant = key + suffix;
			if (UIText.Has(variant))
			{
				key = variant;
			}
		}
		if (lang < 0)
		{
			return UIText.Get(key);
		}
		return UIText.Get(key, lang);
	}

	private void Awake()
	{
		Text component = GetComponent<Text>();
		text = component;
		CanvasGroup component2 = GetComponent<CanvasGroup>();
		Group = component2;
	}

	private void OnEnable()
	{
		Action value = Refresh;
		DataManager.OnLanguageChanged += value;
	}

	private void OnDisable()
	{
		Action value = Refresh;
		DataManager.OnLanguageChanged -= value;
	}

	private void Start()
	{
		Refresh();
	}

	public void Refresh()
	{
		// Reconstructed from ChapterTitle.Refresh IL. Cpp2IL lost the
		// `il2cpp_value_box` argument (currentChapter) in string.Format, dropped
		// the chapter number in the key construction, and cut the tail of the
		// method after the concatenation array (the final assignment of the
		// composed string to this.text.text). IL shows the 5-part Concat array:
		// "<size=22><color=#B8AFA0>", label, "</color></size>  <size=27><color=#FFDFA0>",
		// title, "</color></size>".
		int lang = PlayerPrefs.GetInt("Language", 1);
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		int chapter = nowPlayer.currentChapter;
		if (chapter < 1)
		{
			chapter = 1;
		}
		else if (chapter > 3)
		{
			chapter = 3;
		}
		string label = string.Format(UIText.Get("ui.chapter.label", lang), chapter);
		string key = "ui.chapter." + chapter.ToString();
		string suffix = null;
		if (nowPlayer.smChoice == 1)
		{
			suffix = ".s";
		}
		else if (nowPlayer.smChoice == 2)
		{
			suffix = ".m";
		}
		if (suffix != null)
		{
			string variant = key + suffix;
			if (UIText.Has(variant))
			{
				key = variant;
			}
		}
		string title = ((lang >= 0) ? UIText.Get(key, lang) : UIText.Get(key));
		Font[] fonts = DataManager.instance.fonts;
		Font font = null;
		if (fonts != null && lang < fonts.Length)
		{
			font = fonts[lang];
		}
		if (font != null)
		{
			this.text.font = font;
		}
		string markup = "<size=22><color=#B8AFA0>" + label + "</color></size>  <size=27><color=#FFDFA0>" + title + "</color></size>";
		this.text.text = markup;
	}
}
