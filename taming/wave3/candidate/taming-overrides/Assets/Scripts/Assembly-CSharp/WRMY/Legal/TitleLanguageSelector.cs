using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Legal
{
	public class TitleLanguageSelector : MonoBehaviour
	{
		public Button left;

		public Button right;

		public Image label;

		[Tooltip("Language names, PlayerPrefs \"Language\" order: JP, EN, KR, TC, SC")]
		public Sprite[] names = new Sprite[5];

		[Tooltip("Settings > Language toggles, same order: JP, EN, KR, TC, SC")]
		public Toggle[] languageToggles = new Toggle[5];

		private const int Count = 5;

		private int _shown = -1;

		private static int Language => PlayerPrefs.GetInt("Language", 0);

		private void Awake()
		{
			if (left != null)
			{
				left.onClick.AddListener(() => Step(-1));
			}
			if (right != null)
			{
				right.onClick.AddListener(() => Step(1));
			}
		}

		private void Update()
		{
			int language = PlayerPrefs.GetInt("Language", 0);
			if (language != _shown)
			{
				Show(language);
			}
		}

		private void Show(int lang)
		{
			_shown = lang;
			if (label != null && names != null && lang >= 0 && lang < names.Length && names[lang] != null)
			{
				label.sprite = names[lang];
				label.SetNativeSize();
			}
		}

		public void Step(int direction)
		{
			int current = PlayerPrefs.GetInt("Language", 0);
			// The recovered IL lost the idiv/imul sequence for the wrap; the constants
			// (+4, +1 => +Count) show it reduces modulo Count into 0..Count-1.
			int next = ((current + direction) % Count + Count) % Count;
			if (languageToggles != null && next < languageToggles.Length)
			{
				Toggle toggle = languageToggles[next];
				if (toggle != null)
				{
					if (toggle.isOn)
					{
						toggle.isOn = false;
					}
					toggle.isOn = true;
				}
			}
			if (PlayerPrefs.GetInt("Language", 0) != next)
			{
				PlayerPrefs.SetInt("Language", next);
				PlayerPrefs.Save();
				DataManager.NotifyLanguageChanged();
			}
		}

		public void Select(int lang)
		{
			Toggle toggle = null;
			if (languageToggles != null && lang < languageToggles.Length)
			{
				toggle = languageToggles[lang];
			}
			if (toggle != null)
			{
				if (toggle.isOn)
				{
					toggle.isOn = false;
				}
				toggle.isOn = true;
			}
			if (PlayerPrefs.GetInt("Language", 0) != lang)
			{
				PlayerPrefs.SetInt("Language", lang);
				PlayerPrefs.Save();
				DataManager.NotifyLanguageChanged();
			}
		}
	}
}
