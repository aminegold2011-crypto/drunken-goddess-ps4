using System;
using LockerMiniGame;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class LobbyUIManager : MonoBehaviour
{
	public Font[] languageFonts = new Font[5];

	[Header("Sound Related")]
	[SerializeField]
	private Slider BGMSlider;

	[SerializeField]
	private Slider SESlider;

	[SerializeField]
	private Slider VoiceSlider;

	[SerializeField]
	private AudioSource BGM;

	[SerializeField]
	private AudioSource SE;

	[SerializeField]
	private AudioSource Voice;

	[SerializeField]
	private SoundManager soundManager;

	[Header("Calendar (Date/Day)")]
	public Text dateText;

	public Text dayText;

	[Header("Affection Bar")]
	public TMP_Text affectionLvText;

	public Image affectionFillImage;

	public TMP_Text affectionPercentText;

	private const int JAPANESE = 0;

	private const int ENGLISH = 1;

	private const int KOREAN = 2;

	private const int TRADITIONAL_CHINESE = 3;

	private const int SIMPLIFIED_CHINESE = 4;

	private const int AffectionMaxLevel = 5;

	private int dayTextBaseSize = -1;

	private void Start()
	{
		OnBarChanged();
		OnCalendarChanged();
		BGMSlider.value = PlayerPrefs.GetFloat("BGM", 0.5f);
		SESlider.value = PlayerPrefs.GetFloat("SE", 0.5f);
		VoiceSlider.value = PlayerPrefs.GetFloat("Voice", 0.5f);
	}

	public void UpdateAllUI()
	{
		OnBarChanged();
		OnCalendarChanged();
		BGMSlider.value = PlayerPrefs.GetFloat("BGM", 0.5f);
		SESlider.value = PlayerPrefs.GetFloat("SE", 0.5f);
		VoiceSlider.value = PlayerPrefs.GetFloat("Voice", 0.5f);
	}

	public void OnBarChanged()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		int affectionLevel = MassageState.GetAffectionLevel(nowPlayer.affection);
		affectionLvText.text = $"Lv.{affectionLevel}";
		if (affectionLevel < AffectionMaxLevel)
		{
			float start = MassageState.AffectionLevelStart(affectionLevel);
			float end = MassageState.AffectionLevelStart(affectionLevel + 1);
			float span = end - start;
			double filled = Math.Floor(nowPlayer.affection - start);
			double clamped = ((filled < 0.0) ? 0.0 : ((filled > span) ? span : filled));
			double ratio = clamped / span;
			float fillAmount = ((0.0 > ratio) ? 0f : ((ratio > 1.0) ? 1f : (float)ratio));
			affectionFillImage.fillAmount = fillAmount;
			affectionPercentText.text = string.Format("{0}/{1}", (int)clamped, (int)span);
		}
		else
		{
			affectionFillImage.fillAmount = 1f;
			affectionPercentText.text = "Max";
		}
	}

	private static void FitToWidth(Text text, ref int baseSize)
	{
		if (text == null)
		{
			return;
		}
		if (baseSize < 0)
		{
			baseSize = text.fontSize;
		}
		text.resizeTextForBestFit = false;
		text.horizontalOverflow = HorizontalWrapMode.Overflow;
		text.fontSize = baseSize;
		Rect rect = text.rectTransform.rect;
		float preferredWidth = text.preferredWidth;
		if (rect.width > 0f && preferredWidth > rect.width)
		{
			int num = (int)((float)baseSize * rect.width / preferredWidth);
			if (num < 8)
			{
				num = 8;
			}
			text.fontSize = num;
		}
	}

	public void OnCalendarChanged()
	{
		int language = PlayerPrefs.GetInt("Language", 1);
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		dateText.font = languageFonts[language];
		Font font = DataManager.instance.GetCurrentFont();
		if (font == null)
		{
			font = languageFonts[language];
		}
		dayText.font = font;
		dayText.text = LockerTexts.Format("lobby.visit", nowPlayer.arinVisitCount);
		FitToWidth(dayText, ref dayTextBaseSize);
		string format = UIText.Get("ui.date.month_day", language);
		string monthKey = "ui.month." + nowPlayer.currentMonth.ToString();
		string arg = UIText.Get(monthKey, language);
		dateText.text = string.Format(format, arg, nowPlayer.currentDay);
	}

	public void SoundSliderUpdate()
	{
		BGMSlider.value = PlayerPrefs.GetFloat("BGM", 0.5f);
		SESlider.value = PlayerPrefs.GetFloat("SE", 0.5f);
		VoiceSlider.value = PlayerPrefs.GetFloat("Voice", 0.5f);
	}
}
