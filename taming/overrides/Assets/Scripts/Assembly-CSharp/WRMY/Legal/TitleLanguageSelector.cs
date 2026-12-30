using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Legal
{
	public class TitleLanguageSelector : MonoBehaviour
	{
		public Button left;

		public Button right;

		public Image label;

		[Tooltip("Language names, PlayerPrefs \"Language\" order: JP, EN, KR, TC, SC")]
		public Sprite[] names;

		[Tooltip("Settings > Language toggles, same order: JP, EN, KR, TC, SC")]
		public Toggle[] languageToggles;

		private const int Count = 5;

		private int _shown;

		private static int Language => PlayerPrefs.GetInt("Language", 0);

		private void Awake()
		{
			if (left != null)
			{
				Button button = left;
				UnityAction call = () =>
				{
					Step(-1);
				};
				button.onClick.AddListener(call);
			}
			if (right != null)
			{
				Button button2 = right;
				UnityAction call2 = () =>
				{
					Step(1);
				};
				button2.onClick.AddListener(call2);
			}
		}

		private void Update()
		{
			int num = PlayerPrefs.GetInt("Language", 0);
			if (num == _shown)
			{
				return;
			}
			_shown = num;
			if (label != null && names != null && num >= 0)
			{
				Sprite[] array = names;
				if (num < array.Length && array[num] != null)
				{
					Sprite[] array2 = names;
					label.sprite = array2[num];
					label.SetNativeSize();
				}
			}
		}

		private void Show(int lang)
		{
			_shown = lang;
			if (label != null && names != null && lang >= 0)
			{
				Sprite[] array = names;
				if (lang < array.Length && array[lang] != null)
				{
					Sprite[] array2 = names;
					label.sprite = array2[lang];
					label.SetNativeSize();
				}
			}
		}

		public void Step(int direction)
		{
			int num = PlayerPrefs.GetInt("Language", 0);
			int num2 = ((num + direction) % 5 + 5) % 5;
			Object obj;
			if (languageToggles != null)
			{
				Toggle[] array = languageToggles;
				if (num2 < array.Length)
				{
					obj = array[num2];
					goto IL_007e;
				}
			}
			obj = null;
			goto IL_007e;
			IL_007e:
			if (obj != null)
			{
				if (((Toggle)obj).isOn)
				{
					((Toggle)obj).isOn = false;
				}
				((Toggle)obj).isOn = true;
			}
			int num3 = PlayerPrefs.GetInt("Language", 0);
			if (num3 != num2)
			{
				PlayerPrefs.SetInt("Language", num2);
				PlayerPrefs.Save();
				DataManager.NotifyLanguageChanged();
			}
		}

		public void Select(int lang)
		{
			Object obj;
			if (languageToggles != null)
			{
				Toggle[] array = languageToggles;
				if (lang < array.Length)
				{
					obj = array[lang];
					goto IL_0050;
				}
			}
			obj = null;
			goto IL_0050;
			IL_0050:
			if (obj != null)
			{
				if (((Toggle)obj).isOn)
				{
					((Toggle)obj).isOn = false;
				}
				((Toggle)obj).isOn = true;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			if (num != lang)
			{
				PlayerPrefs.SetInt("Language", lang);
				PlayerPrefs.Save();
				DataManager.NotifyLanguageChanged();
			}
		}

		public TitleLanguageSelector()
		{
			Sprite[] array = new Sprite[5];
			names = array;
			Toggle[] array2 = new Toggle[5];
			languageToggles = array2;
			_shown = -1;
		}
	}
}
