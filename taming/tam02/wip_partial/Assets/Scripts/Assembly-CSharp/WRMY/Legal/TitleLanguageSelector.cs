using Cpp2ILInjected;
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

		private static int Language
		{
			get
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70F9]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				return PlayerPrefs.GetInt("Language", 0);
			}
		}

		private void Awake()
		{
			if (left != null)
			{
				Button button = left;
				UnityAction call = () =>
				{
					//IL_000f: Expected I4, but got I8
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
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70F9]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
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
			//IL_016b: Expected Obj, but got I4
			//IL_017e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0183: Expected Obj, but got Unknown
			//IL_018c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0191: Expected Obj, but got Unknown
			//IL_01aa: Expected Obj, but got I4
			//IL_01b7: Expected I4, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70F9]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			object obj = num + direction;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r9d\"");
			object obj2 = obj + 4;
			object obj3 = obj2 + 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul edi\"");
			object obj4 = 0 * 4;
			int num2 = obj3 - obj4;
			Object obj5;
			if (languageToggles != null)
			{
				Toggle[] array = languageToggles;
				if (num2 < array.Length)
				{
					obj5 = array[num2];
					goto IL_007e;
				}
			}
			obj5 = null;
			goto IL_007e;
			IL_007e:
			if (obj5 != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v112 @ rbx_v2 (UnityEngine.Object)+120]");
				if ((nint)0 != 0)
				{
					((Toggle)obj5).isOn = false;
				}
				((Toggle)obj5).isOn = true;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70F9]");
			if ((nint)0 == 0)
			{
				_ = 1;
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v72 @ rbx_v2 (UnityEngine.Object)+120]");
				if ((nint)0 != 0)
				{
					((Toggle)obj).isOn = false;
				}
				((Toggle)obj).isOn = true;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70F9]");
			if ((nint)0 == 0)
			{
				_ = 1;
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
			//IL_001e: Expected I4, but got I8
			Sprite[] array = new Sprite[5];
			names = array;
			Toggle[] array2 = new Toggle[5];
			languageToggles = array2;
			_shown = -1;
		}
	}
}
