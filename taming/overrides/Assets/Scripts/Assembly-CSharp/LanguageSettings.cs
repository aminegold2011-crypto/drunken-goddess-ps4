using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class LanguageSettings : MonoBehaviour
{
	[SerializeField]
	private GameObject krLogo;

	[SerializeField]
	private GameObject enLogo;

	[SerializeField]
	private GameObject jpLogo;

	[SerializeField]
	private GameObject cnLogo;

	[SerializeField]
	private GameObject twLogo;

	[SerializeField]
	private GameObject krMenu;

	[SerializeField]
	private GameObject enMenu;

	[SerializeField]
	private GameObject jpMenu;

	[SerializeField]
	private GameObject cnMenu;

	[SerializeField]
	private GameObject twMenu;

	[SerializeField]
	private Toggle japaneseToggle;

	[SerializeField]
	private Toggle englishToggle;

	[SerializeField]
	private Toggle koreanToggle;

	[SerializeField]
	private Toggle traditionalChineseToggle;

	[SerializeField]
	private Toggle simplifiedChineseToggle;

	[SerializeField]
	private Image titleImage;

	[SerializeField]
	private Image ConfirmImage;

	[SerializeField]
	private Image ConfirmImage2;

	[SerializeField]
	private Image LSImage;

	[SerializeField]
	private Sprite japaneseTitleSprite;

	[SerializeField]
	private Sprite englishTitleSprite;

	[SerializeField]
	private Sprite koreanTitleSprite;

	[SerializeField]
	private Sprite traditionalChineseTitleSprite;

	[SerializeField]
	private Sprite simplifiedChineseTitleSprite;

	[SerializeField]
	private Sprite japaneseConfirmSprite;

	[SerializeField]
	private Sprite englishConfirmSprite;

	[SerializeField]
	private Sprite koreanConfirmSprite;

	[SerializeField]
	private Sprite traditionalChineseConfirmSprite;

	[SerializeField]
	private Sprite simplifiedChineseConfirmSprite;

	[SerializeField]
	private Sprite japaneseLSSprite;

	[SerializeField]
	private Sprite englishLSSprite;

	[SerializeField]
	private Sprite koreanLSSprite;

	[SerializeField]
	private Sprite traditionalChineseLSSprite;

	[SerializeField]
	private Sprite simplifiedChineseLSSprite;

	private const int JAPANESE = 0;

	private const int ENGLISH = 1;

	private const int KOREAN = 2;

	private const int TRADITIONAL_CHINESE = 3;

	private const int SIMPLIFIED_CHINESE = 4;

	private void Start()
	{
		LoadLanguageSetting();
		Toggle toggle = japaneseToggle;
		UnityAction<bool> call = (bool isOn) =>
		{
			if (isOn)
			{
				PlayerPrefs.SetInt("Language", 0);
				PlayerPrefs.Save();
				DataManager.NotifyLanguageChanged();
				LoadLanguageSetting();
				jpLogo.SetActive(value: true);
				enLogo.SetActive(value: false);
				krLogo.SetActive(value: false);
				twLogo.SetActive(value: false);
				cnLogo.SetActive(value: false);
				jpMenu.SetActive(value: true);
				enMenu.SetActive(value: false);
				krMenu.SetActive(value: false);
				twMenu.SetActive(value: false);
				cnMenu.SetActive(value: false);
			}
		};
		toggle.onValueChanged.AddListener(call);
		Toggle toggle2 = englishToggle;
		UnityAction<bool> call2 = (bool isOn) =>
		{
			if (isOn)
			{
				PlayerPrefs.SetInt("Language", 1);
				PlayerPrefs.Save();
				DataManager.NotifyLanguageChanged();
				LoadLanguageSetting();
				jpLogo.SetActive(value: false);
				enLogo.SetActive(value: true);
				krLogo.SetActive(value: false);
				twLogo.SetActive(value: false);
				cnLogo.SetActive(value: false);
				jpMenu.SetActive(value: false);
				enMenu.SetActive(value: true);
				krMenu.SetActive(value: false);
				twMenu.SetActive(value: false);
				cnMenu.SetActive(value: false);
			}
		};
		toggle2.onValueChanged.AddListener(call2);
		Toggle toggle3 = koreanToggle;
		UnityAction<bool> call3 = (bool isOn) =>
		{
			if (isOn)
			{
				PlayerPrefs.SetInt("Language", 2);
				PlayerPrefs.Save();
				DataManager.NotifyLanguageChanged();
				LoadLanguageSetting();
				jpLogo.SetActive(value: false);
				enLogo.SetActive(value: false);
				krLogo.SetActive(value: true);
				twLogo.SetActive(value: false);
				cnLogo.SetActive(value: false);
				jpMenu.SetActive(value: false);
				enMenu.SetActive(value: false);
				krMenu.SetActive(value: true);
				twMenu.SetActive(value: false);
				cnMenu.SetActive(value: false);
			}
		};
		toggle3.onValueChanged.AddListener(call3);
		Toggle toggle4 = traditionalChineseToggle;
		UnityAction<bool> call4 = (bool isOn) =>
		{
			if (isOn)
			{
				PlayerPrefs.SetInt("Language", 3);
				PlayerPrefs.Save();
				DataManager.NotifyLanguageChanged();
				LoadLanguageSetting();
				jpLogo.SetActive(value: false);
				enLogo.SetActive(value: false);
				krLogo.SetActive(value: false);
				twLogo.SetActive(value: true);
				cnLogo.SetActive(value: false);
				jpMenu.SetActive(value: false);
				enMenu.SetActive(value: false);
				krMenu.SetActive(value: false);
				twMenu.SetActive(value: true);
				cnMenu.SetActive(value: false);
			}
		};
		toggle4.onValueChanged.AddListener(call4);
		Toggle toggle5 = simplifiedChineseToggle;
		UnityAction<bool> call5 = (bool isOn) =>
		{
			if (isOn)
			{
				PlayerPrefs.SetInt("Language", 4);
				PlayerPrefs.Save();
				DataManager.NotifyLanguageChanged();
				LoadLanguageSetting();
				jpLogo.SetActive(value: false);
				enLogo.SetActive(value: false);
				krLogo.SetActive(value: false);
				twLogo.SetActive(value: false);
				cnLogo.SetActive(value: true);
				jpMenu.SetActive(value: false);
				enMenu.SetActive(value: false);
				krMenu.SetActive(value: false);
				twMenu.SetActive(value: false);
				cnMenu.SetActive(value: true);
			}
		};
		toggle5.onValueChanged.AddListener(call5);
	}

	private void OnLanguageChanged(int languageCode)
	{
		PlayerPrefs.SetInt("Language", languageCode);
		PlayerPrefs.Save();
		DataManager.NotifyLanguageChanged();
		LoadLanguageSetting();
		jpLogo.SetActive(languageCode == 0);
		enLogo.SetActive(languageCode == 1);
		krLogo.SetActive(languageCode == 2);
		twLogo.SetActive(languageCode == 3);
		cnLogo.SetActive(languageCode == 4);
		jpMenu.SetActive(languageCode == 0);
		enMenu.SetActive(languageCode == 1);
		krMenu.SetActive(languageCode == 2);
		twMenu.SetActive(languageCode == 3);
		cnMenu.SetActive(languageCode == 4);
	}

	private void SetActiveByLanguage(int language, GameObject jp, GameObject en, GameObject kr, GameObject tw, GameObject cn)
	{
		jp.SetActive(language == 0);
		en.SetActive(language == 1);
		kr.SetActive(language == 2);
		tw.SetActive(language == 3);
		cn.SetActive(language == 4);
	}

	private void LoadLanguageSetting()
	{
		int num = PlayerPrefs.GetInt("Language", 0);
		japaneseToggle.isOn = num == 0;
		englishToggle.isOn = num == 1;
		koreanToggle.isOn = num == 2;
		traditionalChineseToggle.isOn = num == 3;
		simplifiedChineseToggle.isOn = num == 4;
		if (num == 0)
		{
			titleImage.sprite = japaneseTitleSprite;
			ConfirmImage.sprite = japaneseConfirmSprite;
			ConfirmImage2.sprite = japaneseConfirmSprite;
			LSImage.sprite = japaneseLSSprite;
		}
		else if (num == 1)
		{
			titleImage.sprite = englishTitleSprite;
			ConfirmImage.sprite = englishConfirmSprite;
			ConfirmImage2.sprite = englishConfirmSprite;
			LSImage.sprite = englishLSSprite;
		}
		else if (num == 2)
		{
			titleImage.sprite = koreanTitleSprite;
			ConfirmImage.sprite = koreanConfirmSprite;
			ConfirmImage2.sprite = koreanConfirmSprite;
			LSImage.sprite = koreanLSSprite;
		}
		else if (num == 3)
		{
			titleImage.sprite = traditionalChineseTitleSprite;
			ConfirmImage.sprite = traditionalChineseConfirmSprite;
			ConfirmImage2.sprite = traditionalChineseConfirmSprite;
			LSImage.sprite = traditionalChineseLSSprite;
		}
		else if (num == 4)
		{
			titleImage.sprite = simplifiedChineseTitleSprite;
			ConfirmImage.sprite = simplifiedChineseConfirmSprite;
			ConfirmImage2.sprite = simplifiedChineseConfirmSprite;
			LSImage.sprite = simplifiedChineseLSSprite;
		}
		titleImage.SetNativeSize();
		LSImage.SetNativeSize();
	}

	public void OnConfirmButtonClick()
	{
		Transform transform = base.transform;
		GameObject gameObject = transform.gameObject;
		gameObject.SetActive(value: false);
	}
}
