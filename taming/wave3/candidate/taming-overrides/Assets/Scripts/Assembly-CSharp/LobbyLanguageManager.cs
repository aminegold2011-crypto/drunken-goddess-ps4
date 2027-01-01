using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class LobbyLanguageManager : MonoBehaviour
{
	[Header("Toggles")]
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

	[Header("Menu Texts")]
	[SerializeField]
	private Text saveText;

	[SerializeField]
	private Text loadText;

	[SerializeField]
	private Text configText;

	[SerializeField]
	private Text titleText;

	[Header("Settings Window UI")]
	[SerializeField]
	private Image titleImage;

	[SerializeField]
	private Image LSImage;

	[SerializeField]
	private Image ConfirmImage;

	[SerializeField]
	private Image ConfirmImage2;

	[SerializeField]
	private Image ConfirmImage3;

	[Header("Settings Window Title Sprite")]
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

	[Header("Settings Window Language Sprite")]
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

	[Header("Settings Window Confirm Sprite")]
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

	[Header("Other Scripts")]
	[SerializeField]
	private LobbyUIManager LobbyUIManager;

	public Font[] languageFonts = new Font[5];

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
				OnLanguageChanged(0);
			}
		};
		toggle.onValueChanged.AddListener(call);
		Toggle toggle2 = englishToggle;
		UnityAction<bool> call2 = (bool isOn) =>
		{
			if (isOn)
			{
				OnLanguageChanged(1);
			}
		};
		toggle2.onValueChanged.AddListener(call2);
		Toggle toggle3 = koreanToggle;
		UnityAction<bool> call3 = (bool isOn) =>
		{
			if (isOn)
			{
				OnLanguageChanged(2);
			}
		};
		toggle3.onValueChanged.AddListener(call3);
		Toggle toggle4 = traditionalChineseToggle;
		UnityAction<bool> call4 = (bool isOn) =>
		{
			if (isOn)
			{
				OnLanguageChanged(3);
			}
		};
		toggle4.onValueChanged.AddListener(call4);
		Toggle toggle5 = simplifiedChineseToggle;
		UnityAction<bool> call5 = (bool isOn) =>
		{
			if (isOn)
			{
				OnLanguageChanged(4);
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
		LobbyUIManager.OnCalendarChanged();
	}

	private void LoadLanguageSetting()
	{
		// Reconstructed from LobbyLanguageManager.LoadLanguageSetting IL.
		// Cpp2IL turned the `num == N` toggle comparisons into boxed
		// `object obj = num - N; obj == null` checks (always false) and mangled
		// the switch chain into chained `obj - 1` temporaries; branch bodies still
		// identify each language case. The tail after titleImage.SetNativeSize()
		// lost a call on LSImage (memory loads + indirect jump); the only
		// sprite-assignment sibling that needs a layout refresh there is
		// LSImage.SetNativeSize(), restored here (noted as reconstruction).
		int num = PlayerPrefs.GetInt("Language", 1);
		japaneseToggle.isOn = num == 0;
		englishToggle.isOn = num == 1;
		koreanToggle.isOn = num == 2;
		traditionalChineseToggle.isOn = num == 3;
		simplifiedChineseToggle.isOn = num == 4;
		Font[] array = languageFonts;
		titleText.font = array[num];
		configText.font = array[num];
		loadText.font = array[num];
		saveText.font = array[num];
		Image confirmImage;
		Sprite sprite;
		switch (num)
		{
		case 0:
			titleImage.sprite = japaneseTitleSprite;
			LSImage.sprite = japaneseLSSprite;
			ConfirmImage.sprite = japaneseConfirmSprite;
			ConfirmImage2.sprite = japaneseConfirmSprite;
			confirmImage = ConfirmImage3;
			sprite = japaneseConfirmSprite;
			break;
		case 1:
			titleImage.sprite = englishTitleSprite;
			LSImage.sprite = englishLSSprite;
			ConfirmImage.sprite = englishConfirmSprite;
			ConfirmImage2.sprite = englishConfirmSprite;
			confirmImage = ConfirmImage3;
			sprite = englishConfirmSprite;
			break;
		case 2:
			titleImage.sprite = koreanTitleSprite;
			LSImage.sprite = koreanLSSprite;
			ConfirmImage.sprite = koreanConfirmSprite;
			ConfirmImage2.sprite = koreanConfirmSprite;
			confirmImage = ConfirmImage3;
			sprite = koreanConfirmSprite;
			break;
		case 3:
			titleImage.sprite = traditionalChineseTitleSprite;
			LSImage.sprite = traditionalChineseLSSprite;
			ConfirmImage.sprite = traditionalChineseConfirmSprite;
			ConfirmImage2.sprite = traditionalChineseConfirmSprite;
			confirmImage = ConfirmImage3;
			sprite = traditionalChineseConfirmSprite;
			break;
		case 4:
			titleImage.sprite = simplifiedChineseTitleSprite;
			LSImage.sprite = simplifiedChineseLSSprite;
			ConfirmImage.sprite = simplifiedChineseConfirmSprite;
			ConfirmImage2.sprite = simplifiedChineseConfirmSprite;
			confirmImage = ConfirmImage3;
			sprite = simplifiedChineseConfirmSprite;
			break;
		default:
			goto IL_0459;
		}
		confirmImage.sprite = sprite;
		IL_0459:
		string text = UIText.Get("ui.menu.config", num);
		configText.text = text;
		string text3 = UIText.Get("ui.menu.title", num);
		titleText.text = text3;
		titleImage.SetNativeSize();
		LSImage.SetNativeSize();
	}
}
