using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class SensitivityPage : MonoBehaviour
	{
		[Header("Old texts (hidden)")]
		public GameObject oldContents;

		[Header("Arin layers")]
		public Image shirt;

		public GameObject pants;

		public GameObject legPants;

		public Sprite shirtPantsOn;

		public Sprite shirtPantsOff;

		public const float ClothesOffAbove = 50f;

		private const int KoreanLanguage = 2;

		private const float W = 1140f;

		private const float H = 972f;

		private const float LineCX = 862.5f;

		private const float LabelX = 698f;

		private const float ValueRight = 1024f;

		private const float TitleY = 164.5f;

		private const float LewdY = 474.5f;

		private const float TraitY = 558f;

		private static readonly float[] RowY = new float[5] { 252f, 294f, 336f, 378f, 420f };

		private static readonly Rect BoxRect;

		private const float BoxPadX = 24f;

		private const float BoxPadY = 20f;

		private static readonly string[] RowKeys;

		private static readonly Color Pink;

		private static readonly Color Value;

		private static readonly Color BoxInk;

		private RectTransform _root;

		private Font _font;

		private Text _title;

		private Text _lewd;

		private Text _trait;

		private Text _traitValue;

		private Text _desc;

		private readonly Text[] _labels;

		private readonly Text[] _values;

		private const int DescMaxSize = 24;

		private const int DescMinSize = 14;

		private void OnEnable()
		{
			if (oldContents != null)
			{
				oldContents.SetActive(value: false);
			}
			Build();
			Refresh();
		}

		private static int Pct(float v)
		{
			//IL_005a: Expected I4, but got F8
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtss2sd xmm0,xmm6\"");
			double num = Math.Floor(0.0);
			int result;
			if (!(num < 0.0))
			{
				bool flag = !(num > 100.0);
				result = (int)num;
				if (!flag)
				{
					return 100;
				}
			}
			else
			{
				result = 0;
			}
			return result;
		}

		private static float Avg(float a, float b)
		{
			float num = a + b;
			return num * 0.5f;
		}

		public static bool TopOff(PlayerData p)
		{
			//IL_008c: Expected I4, but got Obj
			if (p != null)
			{
				bool flag = p.boobsS < 50f;
				float num = p.boobsS - 50f;
				bool flag2 = num == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		public static bool BottomOff(PlayerData p)
		{
			//IL_00a3: Expected I4, but got Obj
			if (p == null)
			{
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			float num = p.buttS + p.pussyS;
			float num2 = num * 0.5f;
			if (num2 > 50f)
			{
				return true;
			}
			float num3 = p.analS + p.buttS;
			float num4 = num3 * 0.5f;
			bool flag = num4 < 50f;
			float num5 = num4 - 50f;
			bool flag2 = num5 == 0f;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			return flag4 & flag3;
		}

		public static int Lewdness(PlayerData p)
		{
			//IL_00db: Expected I4, but got Obj
			if (p != null)
			{
				float v;
				if (p.smChoice == 1)
				{
					v = p.s;
				}
				else if (p.smChoice == 2)
				{
					v = p.m;
				}
				else
				{
					v = p.s;
					if (p.s < p.m)
					{
						v = p.m;
					}
				}
				return Pct(v);
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}

		public static string TraitKey(PlayerData p)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7035]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (p != null)
			{
				if (p.smChoice == 1)
				{
					return "sens.trait.sadist";
				}
				bool flag = p.smChoice != 2;
				string result = "sens.trait.vanilla";
				if (!flag)
				{
					result = "sens.trait.masochist";
				}
				return result;
			}
			return (string)(object)new NullReferenceException();
		}

		public static string DescKey(PlayerData p)
		{
			if (p != null)
			{
				float v;
				if (p.smChoice == 1)
				{
					v = p.s;
				}
				else if (p.smChoice == 2)
				{
					v = p.m;
				}
				else
				{
					v = p.s;
					if (p.s < p.m)
					{
						v = p.m;
					}
				}
				int num = Pct(v);
				if (p.smChoice != 0 && num >= 20)
				{
					switch (num)
					{
					default:
					{
						bool flag = p.smChoice != 1;
						string text = "sens.desc.m";
						if (!flag)
						{
							text = "sens.desc.s";
						}
						int num2 = default;
						string text2 = num2.ToString();
						return text + text2;
					}
					}
				}
				return "sens.desc.vanilla";
			}
			return (string)(object)new NullReferenceException();
		}

		public void Refresh()
		{
			//IL_003d: Expected Obj, but got I
			//IL_0194: Expected F4, but got I
			//IL_01b3: Expected F4, but got I
			//IL_01d2: Expected F4, but got I
			//IL_01f1: Expected F4, but got I
			//IL_0210: Expected F4, but got I
			//IL_023b: Expected F8, but got I4
			//IL_0124: Expected F8, but got I4
			//IL_012d: Expected F8, but got I4
			//IL_0444: Expected F4, but got I
			//IL_0418: Expected F4, but got I
			//IL_0462: Expected F4, but got I
			//IL_04f9: Expected Obj, but got I
			//IL_049e: Expected F4, but got I
			//IL_0541: Expected Obj, but got I
			//IL_058c: Expected F4, but got I
			//IL_0560: Expected F4, but got I
			//IL_05aa: Expected F4, but got I
			//IL_0b19: Expected Obj, but got I4
			//IL_05e6: Expected F4, but got I
			//IL_0b55: Expected I, but got Obj
			//IL_0c11: Expected Obj, but got I
			//IL_078a: Expected Obj, but got I
			//IL_07ec: Expected Obj, but got I4
			//IL_0763: Expected Obj, but got I4
			//IL_083f: Invalid comparison between I and F4
			//IL_0934: Unknown result type (might be due to invalid IL or missing references)
			//IL_0939: Expected I4, but got Unknown
			//IL_0984: Unknown result type (might be due to invalid IL or missing references)
			//IL_0989: Expected I4, but got Unknown
			UnityEngine.Object instance = DataManager.instance;
			if (!(DataManager.instance != null))
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v56 @ rbx_v1 (UnityEngine.Object)+28]");
			object obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v56 @ rbx_v1 (UnityEngine.Object)+28]");
			if ((nint)0 == 0 || !(_root != null))
			{
				return;
			}
			Font currentFont = DataManager.instance.GetCurrentFont();
			if (currentFont != null && currentFont != _font)
			{
				_font = currentFont;
				Text[] componentsInChildren = _root.GetComponentsInChildren<Text>(includeInactive: true);
				double num = 0.0;
				double num2 = 0.0;
				while (num < (double)componentsInChildren.Length)
				{
					componentsInChildren[num2].font = currentFont;
					num2 = 0.0 + 1.0;
					num = num2;
				}
			}
			float[] array = new float[5];
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+88]");
			array[0] = 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+80]");
			array[1] = 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+8C]");
			array[2] = 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+94]");
			array[3] = 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+98]");
			array[4] = 0f;
			string text = UIText.Get("sens.title");
			_title.text = text;
			double num3 = 0.0;
			int num6 = default;
			do
			{
				Text[] labels = _labels;
				string[] rowKeys = RowKeys;
				string text2 = UIText.Get(rowKeys[num3]);
				labels[num3].text = text2;
				Text[] values = _values;
				float num4 = array[num3] + 0.0001f;
				double num5 = Math.Floor(num4);
				if (num5 < 0.0 || num5 > 100.0)
				{
				}
				string text3 = num6.ToString();
				string text4 = text3 + "%";
				values[num3].text = text4;
				num3++;
			}
			while (num3 < 5.0);
			string text5 = UIText.Get("sens.lewd");
			_lewd.text = text5;
			string text6 = UIText.Get("sens.trait");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7035]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+70]");
			string key;
			if ((nint)0 == 1)
			{
				key = "sens.trait.sadist";
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+70]");
				bool flag = (nint)0 != 2;
				key = "sens.trait.vanilla";
				if (!flag)
				{
					key = "sens.trait.masochist";
				}
			}
			string text7 = UIText.Get(key);
			string text8 = text6 + " : <color=#000000>" + text7 + "</color>";
			_trait.text = text8;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+70]");
			float v;
			if ((nint)0 == 1)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+68]");
				v = 0f;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+70]");
				bool flag2 = (nint)0 == 2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+6C]");
				v = 0f;
				if (!flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+68]");
					v = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+68]");
					nint num7 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+6C]");
					if (num7 <= 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+6C]");
						v = 0f;
					}
				}
			}
			int num8 = Pct(v);
			int num9 = default;
			string text9 = num9.ToString();
			string text10 = text9 + "%";
			_traitValue.text = text10;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+10]");
			string text12;
			if (string.IsNullOrEmpty((string)0))
			{
				string text11 = UIText.Get("sens.name_fallback");
				text12 = text11;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+10]");
				text12 = (string)0;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+70]");
			float num10;
			if ((nint)0 == 1)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+68]");
				num10 = 0f;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+70]");
				bool flag3 = (nint)0 == 2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+6C]");
				num10 = 0f;
				if (!flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+68]");
					num10 = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+68]");
					nint num11 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+6C]");
					if (num11 <= 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+6C]");
						num10 = 0f;
					}
				}
			}
			int num12 = Pct(num10);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+70]");
			string key2;
			if ((nint)0 != 0 && num12 >= 20)
			{
				switch (num12)
				{
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+70]");
				bool flag4 = (nint)0 != 1;
				string text13 = "sens.desc.m";
				if (!flag4)
				{
					text13 = "sens.desc.s";
				}
				int num13 = default;
				string text14 = num13.ToString();
				key2 = text13 + text14;
			}
			else
			{
				key2 = "sens.desc.vanilla";
			}
			string text15 = UIText.Get(key2);
			int language = UIText.Language;
			object obj2 = language - 2;
			bool korean = obj2 == null;
			string text16 = FillName(text15, text12, korean, bold: true);
			_desc.text = text16;
			nint num14 = (nint)typeof(SensitivityPage);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1565 @ rax_v67 (Il2CppClass<WRMY.Lobby.SensitivityPage>)+B8]");
			nint num15 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v360 @ rax_v68 (Il2CppStaticFields<WRMY.Lobby.SensitivityPage>)+14]");
			float num16 = 0f - 40f;
			_desc.fontSize = 24;
			Text desc = _desc;
			while (true)
			{
				int fontSize = desc.fontSize;
				if (fontSize > 14)
				{
					float preferredHeight = _desc.preferredHeight;
					if (num10 > num16)
					{
						int fontSize2 = _desc.fontSize;
						int fontSize3 = fontSize2 - 1;
						_desc.fontSize = fontSize3;
						desc = _desc;
						continue;
					}
					break;
				}
				break;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+94]");
			nint num17 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+8C]");
			object obj3 = num17 + 0;
			float num18 = (float)obj3 * 0.5f;
			object obj4;
			if (num18 > 50f)
			{
				obj4 = 1;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+98]");
				nint num19 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+94]");
				object obj5 = num19 + 0;
				float num20 = (float)obj5 * 0.5f;
				bool flag5 = num20 < 50f;
				float num21 = num20 - 50f;
				bool flag6 = num21 == 0f;
				bool flag7 = !flag5;
				bool flag8 = !flag6;
				obj4 = flag8 & flag7;
			}
			if (shirt != null)
			{
				GameObject gameObject = shirt.gameObject;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+80]");
				bool flag9 = 0f < 50f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r15_v4+80]");
				float num22 = 0f - 50f;
				bool flag10 = num22 == 0f;
				bool active = flag9 | flag10;
				gameObject.SetActive(active);
				UnityEngine.Object obj6 = ((obj4 == null) ? shirtPantsOn : shirtPantsOff);
				if (obj6 != null)
				{
					shirt.sprite = (Sprite)obj6;
				}
			}
			if (pants != null)
			{
				bool active2 = (byte)(obj4 ^ 1) != 0;
				pants.SetActive(active2);
			}
			if (legPants != null)
			{
				bool active3 = (byte)(obj4 ^ 1) != 0;
				legPants.SetActive(active3);
			}
		}

		public static string FillName(string text, string name, bool korean, bool bold = false)
		{
			//IL_01b2: Expected Obj, but got I4
			//IL_01e9: Expected Obj, but got I8
			//IL_01fc: Unknown result type (might be due to invalid IL or missing references)
			//IL_0201: Expected Obj, but got Unknown
			//IL_0233: Unknown result type (might be due to invalid IL or missing references)
			//IL_0238: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7038]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text2;
			string text4;
			if (!string.IsNullOrEmpty(text))
			{
				bool flag = name != null;
				text2 = name;
				if (!flag)
				{
					text2 = "";
				}
				if (bold)
				{
					if (text2 == null)
					{
						goto IL_03ae;
					}
					if (text2.Length > 0)
					{
						int num = text2.IndexOf('<');
						if (num < 0)
						{
							int num2 = text2.IndexOf('>');
							if (num2 < 0)
							{
								string text3 = "<b>" + text2 + "</b>";
								text4 = text3;
								goto IL_03f0;
							}
						}
					}
				}
				text4 = text2;
				goto IL_03f0;
			}
			return text;
			IL_03f0:
			bool flag2 = !korean;
			string text5 = text;
			if (!flag2)
			{
				bool flag3 = string.IsNullOrEmpty(text2);
				text5 = text;
				if (!flag3)
				{
					if (text2 != null)
					{
						int index = text2.Length - 1;
						char c = text2[index];
						object obj = 21504 + c;
						bool flag4 = (nint)obj > 11171;
						text5 = text;
						if (flag4)
						{
							goto IL_0411;
						}
						object obj2 = (int)c + 4294923264L;
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ebx\"");
						object obj3 = 11171 + obj2;
						object obj4 = obj3 >> 4;
						object obj5 = obj4 >> 31;
						object obj6 = obj4 + obj5;
						object obj7 = obj6 * 28;
						object obj8 = obj2 - obj7;
						bool flag5 = (nint)obj != 11171;
						string text6 = "은";
						if (!flag5)
						{
							text6 = "는";
						}
						string newValue = text4 + text6;
						if (text != null)
						{
							string text7 = text.Replace("{0}은(는)", newValue);
							bool flag6 = obj8 != null;
							string text8 = "이";
							if (!flag6)
							{
								text8 = "가";
							}
							string newValue2 = text4 + text8;
							if (text7 != null)
							{
								string text9 = text7.Replace("{0}이(가)", newValue2);
								bool flag7 = obj8 != null;
								string text10 = "을";
								if (!flag7)
								{
									text10 = "를";
								}
								string newValue3 = text4 + text10;
								if (text9 != null)
								{
									string text11 = text9.Replace("{0}을(를)", newValue3);
									bool flag8 = obj8 != null;
									string text12 = "과";
									if (!flag8)
									{
										text12 = "와";
									}
									string newValue4 = text4 + text12;
									if (text11 != null)
									{
										string text13 = text11.Replace("{0}과(와)", newValue4);
										text5 = text13;
										goto IL_0411;
									}
								}
							}
						}
					}
					goto IL_03ae;
				}
			}
			goto IL_0411;
			IL_03ae:
			return (string)(object)new NullReferenceException();
			IL_0411:
			if (text5 != null)
			{
				return text5.Replace("{0}", text4);
			}
			goto IL_03ae;
		}

		private unsafe void Build()
		{
			//IL_0081: Expected VT, but got Obj
			//IL_00ac: Expected VT, but got Obj
			//IL_0d29: Expected VT, but got Obj
			//IL_0161: Expected I, but got Obj
			//IL_017a: Expected VT, but got Obj
			//IL_00df: Expected I, but got Obj
			//IL_00ef: Expected Obj, but got I
			//IL_0115: Expected VT, but got Obj
			//IL_0d95: Expected I, but got Obj
			//IL_0da3: Expected I, but got Obj
			//IL_0268: Expected I, but got Obj
			//IL_027a: Expected VT, but got Obj
			//IL_0dcd: Expected I, but got Obj
			//IL_0de3: Expected I, but got Obj
			//IL_02bb: Expected I, but got Obj
			//IL_02d2: Expected VT, but got Obj
			//IL_02ef: Expected VT, but got F4
			//IL_02fe: Expected VT, but got F4
			//IL_0312: Expected VT, but got F4
			//IL_0331: Expected I, but got Obj
			//IL_0339: Expected Obj, but got F4
			//IL_0348: Expected VT, but got Obj
			//IL_0365: Expected VT, but got F4
			//IL_036f: Expected VT, but got Obj
			//IL_0dff: Expected I, but got Obj
			//IL_0e1f: Expected F4, but got I
			//IL_0e3d: Expected I, but got Obj
			//IL_0e45: Expected Obj, but got I
			//IL_0383: Expected VT, but got F4
			//IL_03cc: Expected I, but got Obj
			//IL_03db: Expected VT, but got Obj
			//IL_04e3: Expected I, but got Obj
			//IL_04f7: Expected VT, but got Obj
			//IL_0530: Expected I, but got Obj
			//IL_0544: Expected VT, but got Obj
			//IL_0e73: Expected F4, but got VT
			//IL_0ea2: Expected I4, but got F4
			//IL_0ea2: Expected I4, but got F4
			//IL_0ec7: Expected I, but got Obj
			//IL_0443: Expected I, but got Obj
			//IL_0455: Expected VT, but got Obj
			//IL_057d: Expected I, but got Obj
			//IL_058f: Expected VT, but got Obj
			//IL_0f9f: Expected I, but got Obj
			//IL_0eee: Expected Obj, but got I
			//IL_0f0f: Expected VT, but got I
			//IL_048e: Expected I, but got Obj
			//IL_04a0: Expected VT, but got Obj
			//IL_05e0: Expected F4, but got VT
			//IL_060d: Expected I4, but got F4
			//IL_060d: Expected I4, but got F4
			//IL_063d: Expected VT, but got Obj
			//IL_070a: Expected I, but got Obj
			//IL_074a: Expected I, but got Obj
			//IL_0757: Expected VT, but got I
			//IL_0670: Expected I, but got Obj
			//IL_0680: Expected Obj, but got I
			//IL_076e: Expected F4, but got VT
			//IL_07b3: Expected I4, but got F4
			//IL_07b3: Expected I4, but got F4
			//IL_07df: Expected I, but got Obj
			//IL_07ef: Expected Obj, but got I4
			//IL_07f4: Expected VT, but got Obj
			//IL_08a4: Expected Obj, but got I4
			//IL_08ca: Expected I, but got Obj
			//IL_0827: Expected I, but got Obj
			//IL_0837: Expected Obj, but got I
			//IL_0867: Expected I, but got Obj
			//IL_086f: Expected Obj, but got I4
			//IL_0fd3: Expected I4, but got F4
			//IL_0fd3: Expected I4, but got F4
			//IL_1010: Expected I4, but got F4
			//IL_1010: Expected I4, but got F4
			//IL_0921: Expected I, but got Obj
			//IL_0931: Expected Obj, but got I4
			//IL_093b: Expected VT, but got Obj
			//IL_09a1: Expected I4, but got F4
			//IL_09a1: Expected I4, but got F4
			//IL_09c2: Expected I, but got Obj
			//IL_09db: Expected F4, but got VT
			//IL_09eb: Expected F4, but got I
			//IL_09fb: Expected F4, but got I
			//IL_0a0b: Expected F4, but got I
			//IL_0a2f: Expected F4, but got I
			//IL_0a2f: Expected F4, but got VT
			//IL_0a50: Expected I, but got Obj
			//IL_0a63: Expected VT, but got Obj
			//IL_0a9b: Expected I, but got Obj
			//IL_0aad: Expected VT, but got Obj
			//IL_0af8: Expected I, but got Obj
			//IL_0afe: Expected Obj, but got I
			//IL_0b0c: Expected VT, but got Obj
			//IL_0b7a: Expected I, but got Obj
			//IL_0b99: Expected VT, but got Obj
			//IL_0c1a: Expected I, but got Obj
			//IL_1106: Expected F4, but got VT
			//IL_1182: Expected I4, but got F4
			//IL_1182: Expected I4, but got F4
			//IL_11af: Expected I, but got Obj
			//IL_11c6: Expected VT, but got Obj
			//IL_0c57: Expected I, but got Obj
			//IL_0c6e: Expected VT, but got Obj
			//IL_0cb4: Expected I, but got Obj
			//IL_0cbd: Expected Obj, but got I4
			//IL_0ccc: Expected VT, but got Obj
			if (!(_root == null))
			{
				return;
			}
			Font font;
			string text;
			Type[] array;
			RuntimeTypeHandle runtimeTypeHandle;
			if (!(DataManager.instance != null))
			{
				font = null;
			}
			else
			{
				bool flag = (object)DataManager.instance == null;
				text = null;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)DataManager.instance;
				if (flag)
				{
					goto IL_0cef;
				}
				font = DataManager.instance.GetCurrentFont();
			}
			_font = font;
			Type[] array2 = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag2 = array2 == null;
			text = null;
			array = null;
			runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			nint num2;
			if (!flag2)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1083 @ rdx_v92 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					array = null;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Text text2 = default;
						throw text2;
					}
				}
				array2[0] = typeFromHandle;
				GameObject gameObject = new GameObject("Layout", array2);
				bool flag4 = (object)gameObject == null;
				num2 = unchecked((nint)null);
				text = "Layout";
				array = array2;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					if ((object)transform == null)
					{
						_root = null;
						goto IL_0243;
					}
					bool flag5 = (object)transform.GetType() != typeof(RectTransform);
					Transform transform2 = null;
					if (!flag5)
					{
						transform2 = transform;
					}
					bool flag6 = (object)transform2 == null;
					num2 = unchecked((nint)null);
					nint num3 = (nint)typeof(RectTransform);
					array = array2;
					if (!flag6)
					{
						_root = (RectTransform)transform2;
						bool flag7 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform3 = null;
						if (!flag7)
						{
							transform3 = transform;
						}
						bool flag8 = (object)transform3 == null;
						num2 = unchecked((nint)null);
						array = array2;
						nint num4 = (nint)typeof(RectTransform);
						if (!flag8)
						{
							goto IL_0243;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						num3 = num4;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
					throw new IndexOutOfRangeException();
				}
			}
			goto IL_0cef;
			IL_0243:
			Transform transform4 = base.transform;
			bool flag9 = (object)_root == null;
			num2 = unchecked((nint)null);
			text = null;
			array = array2;
			runtimeTypeHandle = (RuntimeTypeHandle)this;
			float num6 = default;
			int siblingIndex2;
			Transform root;
			float num9;
			if (!flag9)
			{
				_root.SetParent(transform4, worldPositionStays: false);
				bool flag10 = (object)_root == null;
				float num5 = 0.5f;
				num2 = unchecked((nint)null);
				text = (string)(object)transform4;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)_root;
				if (!flag10)
				{
					_root.pivot = (Vector2)num6;
					_root.anchorMax = (Vector2)num6;
					_root.anchorMin = (Vector2)num6;
					bool flag11 = (object)_root == null;
					num5 = 972f;
					num2 = unchecked((nint)null);
					text = (string)num6;
					array = null;
					runtimeTypeHandle = (RuntimeTypeHandle)_root;
					if (!flag11)
					{
						_root.sizeDelta = (Vector2)num6;
						runtimeTypeHandle = (RuntimeTypeHandle)_root;
						nint num7 = (nint)typeof(Vector2);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v644 @ rax_v43 (Il2CppClass<UnityEngine.Vector2>)+B8]");
						nint num8 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v604 @ rdx_v30 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
						num5 = 0f;
						bool flag12 = (object)_root == null;
						num9 = num6;
						num2 = unchecked((nint)null);
						text = (string)num8;
						array = null;
						if (!flag12)
						{
							_root.anchoredPosition = (Vector2)num6;
							if (oldContents == null)
							{
								Transform transform5 = base.transform;
								bool flag13 = (object)transform5 == null;
								num9 = num6;
								num2 = unchecked((nint)null);
								text = null;
								array = null;
								runtimeTypeHandle = (RuntimeTypeHandle)this;
								if (!flag13)
								{
									Transform transform6 = transform5.Find("XButton");
									if (!(transform6 != null))
									{
										goto IL_0e6a;
									}
									bool flag14 = (object)transform6 == null;
									num9 = num6;
									num2 = unchecked((nint)null);
									text = null;
									array = null;
									runtimeTypeHandle = (RuntimeTypeHandle)transform6;
									if (!flag14)
									{
										int siblingIndex = transform6.GetSiblingIndex();
										bool flag15 = (object)_root == null;
										num9 = num6;
										num2 = unchecked((nint)null);
										text = null;
										array = null;
										runtimeTypeHandle = (RuntimeTypeHandle)transform6;
										if (!flag15)
										{
											siblingIndex2 = siblingIndex;
											root = _root;
											goto IL_0e58;
										}
									}
								}
							}
							else
							{
								bool flag16 = (object)oldContents == null;
								num9 = num6;
								num2 = unchecked((nint)null);
								text = null;
								array = null;
								runtimeTypeHandle = (RuntimeTypeHandle)oldContents;
								if (!flag16)
								{
									Transform transform7 = oldContents.transform;
									bool flag17 = (object)transform7 == null;
									num9 = num6;
									num2 = unchecked((nint)null);
									text = null;
									array = null;
									runtimeTypeHandle = (RuntimeTypeHandle)oldContents;
									if (!flag17)
									{
										int siblingIndex3 = transform7.GetSiblingIndex();
										bool flag18 = (object)_root == null;
										num9 = num6;
										num2 = unchecked((nint)null);
										text = null;
										array = null;
										runtimeTypeHandle = (RuntimeTypeHandle)transform7;
										if (!flag18)
										{
											siblingIndex2 = siblingIndex3 + 1;
											root = _root;
											goto IL_0e58;
										}
									}
								}
							}
						}
					}
				}
			}
			goto IL_0cef;
			IL_0e6a:
			num9 = (float)Pink;
			float w = default;
			float h = default;
			int size = default;
			Color color = default;
			Text title = NewText("Title", 632.5f, 138.5f, w, h, size, color, (TextAnchor)460, (FontStyle)52);
			_title = title;
			float num10 = 632.5f;
			float num11 = 138.5f;
			num2 = unchecked((nint)null);
			Font font2 = null;
			int num12 = default;
			object obj3 = default;
			Text text7 = default;
			object obj5 = default;
			IntPtr intPtr = default;
			while (true)
			{
				Text[] labels = _labels;
				string text3 = num12.ToString();
				string text4 = "Label" + text3;
				nint num13 = (nint)typeof(SensitivityPage);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v645 @ rax_v60 (Il2CppClass<WRMY.Lobby.SensitivityPage>)+B8]");
				nint num14 = 0;
				text = (string)(nint)((RuntimeTypeHandle*)num14)->value;
				bool flag19 = ((RuntimeTypeHandle*)num14)->value == (IntPtr)0;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)num14;
				if (flag19)
				{
					break;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v973 @ rdx_v12 (System.String)+20+v509 @ stack_8_v10 (System.Int32)*4]");
				num11 = 0f - 23f;
				num9 = (float)Pink;
				Text text5 = NewText(text4, 698f, num11, w, h, size, color, (TextAnchor)220, (FontStyle)46);
				bool flag20 = _labels == null;
				num10 = 698f;
				text = text4;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)this;
				if (flag20)
				{
					break;
				}
				if ((object)text5 != null)
				{
					nint num15 = (nint)labels;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1652 @ rdx_v78 (Il2CppClass<UnityEngine.UI.Text[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag21 = obj3 == null;
					num10 = 698f;
					array = null;
					Text text6 = text5;
					if (flag21)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						throw text7;
					}
				}
				labels[(object)font2] = text5;
				Text[] values = _values;
				string text8 = num12.ToString();
				string text9 = "Value" + text8;
				nint num16 = (nint)typeof(SensitivityPage);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v159 @ r9_v11 (Il2CppClass<WRMY.Lobby.SensitivityPage>)+B8]");
				nint num17 = 0;
				text = (string)(object)RowY;
				bool flag22 = RowY == null;
				num10 = 698f;
				num2 = (nint)typeof(SensitivityPage);
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)num17;
				if (flag22)
				{
					break;
				}
				num9 = (float)Value;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v973 @ rdx_v12 (System.String)+20+v509 @ stack_8_v10 (System.Int32)*4]");
				num11 = 0f - 23f;
				Text text10 = NewText(text9, 904f, num11, w, h, size, color, (TextAnchor)120, (FontStyle)46);
				bool flag23 = _values == null;
				num10 = 904f;
				num2 = (nint)typeof(SensitivityPage);
				text = text9;
				array = (Type[])num12;
				runtimeTypeHandle = (RuntimeTypeHandle)this;
				if (flag23)
				{
					break;
				}
				if ((object)text10 != null)
				{
					nint num18 = (nint)values;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1684 @ rdx_v76 (Il2CppClass<UnityEngine.UI.Text[]>)+40]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag24 = obj5 == null;
					num10 = 904f;
					num2 = (nint)typeof(SensitivityPage);
					array = (Type[])num12;
					Text text11 = text10;
					if (flag24)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						throw intPtr;
					}
				}
				values[num12] = text10;
				font2 = (Font)(num12 + 1);
				bool flag25 = (nint)font2 < 5;
				num10 = 904f;
				num2 = (nint)typeof(SensitivityPage);
				if (flag25)
				{
					continue;
				}
				Text lewd = NewText("Lewdness", 632.5f, 448.5f, w, h, size, color, (TextAnchor)460, (FontStyle)52);
				_lewd = lewd;
				Text text12 = (_trait = NewText("Tendency", 698f, 535f, w, h, size, color, (TextAnchor)238, (FontStyle)46));
				bool flag26 = (object)_trait == null;
				num10 = 698f;
				num11 = 535f;
				num9 = 238f;
				num2 = (nint)typeof(SensitivityPage);
				text = (string)(object)text12;
				array = (Type[])num12;
				runtimeTypeHandle = (RuntimeTypeHandle)_trait;
				if (flag26)
				{
					break;
				}
				_trait.supportRichText = true;
				FitOneLine fitOneLine = FitOneLine.Add(_trait, 18);
				Text traitValue = NewText("TendencyValue", 944f, 535f, w, h, size, color, (TextAnchor)80, (FontStyle)46);
				_traitValue = traitValue;
				nint num19 = (nint)typeof(SensitivityPage);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1762 @ rcx_v73 (Il2CppClass<WRMY.Lobby.SensitivityPage>)+B8]");
				nint num20 = 0;
				num10 = (float)BoxRect;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1763 @ rax_v91 (Il2CppStaticFields<WRMY.Lobby.SensitivityPage>)+C]");
				num11 = 0f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1763 @ rax_v91 (Il2CppStaticFields<WRMY.Lobby.SensitivityPage>)+10]");
				float num5 = 0f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1763 @ rax_v91 (Il2CppStaticFields<WRMY.Lobby.SensitivityPage>)+14]");
				num9 = 0f;
				Rect boxRect = BoxRect;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1763 @ rax_v91 (Il2CppStaticFields<WRMY.Lobby.SensitivityPage>)+C]");
				RectTransform rectTransform = Place("DescriptionBox", (float)boxRect, 0f, w, h);
				bool flag27 = (object)rectTransform == null;
				num2 = (nint)typeof(SensitivityPage);
				text = "DescriptionBox";
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)this;
				if (flag27)
				{
					break;
				}
				GameObject gameObject2 = rectTransform.gameObject;
				bool flag28 = (object)gameObject2 == null;
				num2 = (nint)typeof(SensitivityPage);
				text = null;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)rectTransform;
				if (flag28)
				{
					break;
				}
				Image image = gameObject2.AddComponent<Image>();
				Sprite sprite = Resources.Load<Sprite>("Sensitivity/SensitivityBox");
				bool flag29 = (object)image == null;
				num2 = (nint)typeof(SensitivityPage);
				text = (string)0;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)"Sensitivity/SensitivityBox";
				if (flag29)
				{
					break;
				}
				image.sprite = sprite;
				bool type;
				if (image.sprite != null)
				{
					bool flag30 = (object)image.sprite == null;
					num2 = (nint)typeof(SensitivityPage);
					text = (string)(object)image.sprite;
					array = null;
					runtimeTypeHandle = (RuntimeTypeHandle)image.sprite;
					if (flag30)
					{
						break;
					}
					float num21 = image.sprite.border.x - (float)Vector4.zero;
					float num22 = num6 - num6;
					float num23 = num6 - num6;
					float num24 = num6 - num6;
					float num25 = num22 * num22;
					float num26 = num21 * num21;
					float num27 = num23 * num23;
					float num28 = num25 + num26;
					float num29 = num24 * num24;
					float num30 = num28 + num27;
					float num31 = num30 + num29;
					bool flag31 = !(9.9999994E-11f > num31);
					type = true;
					if (flag31)
					{
						goto IL_11fc;
					}
				}
				type = false;
				goto IL_11fc;
				IL_11fc:
				image.type = (type ? Image.Type.Sliced : Image.Type.Simple);
				image.raycastTarget = false;
				if (image.sprite == null)
				{
					Debug.LogWarning("[Sensitivity] Missing Resources/Sensitivity/SensitivityBox.png");
				}
				nint num32 = (nint)typeof(SensitivityPage);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2015 @ rcx_v88 (Il2CppClass<WRMY.Lobby.SensitivityPage>)+B8]");
				nint num33 = 0;
				num9 = (float)BoxInk;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2017 @ rax_v107 (Il2CppStaticFields<WRMY.Lobby.SensitivityPage>)+10]");
				float num34 = 0f - 48f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2017 @ rax_v107 (Il2CppStaticFields<WRMY.Lobby.SensitivityPage>)+C]");
				num11 = 0f + 20f;
				num10 = (float)BoxRect + 24f;
				num5 = num6 - 40f;
				Text text13 = (_desc = NewText("Description", num10, num11, w, h, size, color, (TextAnchor)num34, (FontStyle)num5));
				bool flag32 = (object)_desc == null;
				num2 = (nint)typeof(SensitivityPage);
				text = (string)(object)text13;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)_desc;
				if (flag32)
				{
					break;
				}
				_desc.lineSpacing = 1.15f;
				bool flag33 = (object)_desc == null;
				num5 = 1.15f;
				num2 = (nint)typeof(SensitivityPage);
				text = (string)(object)text13;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)_desc;
				if (flag33)
				{
					break;
				}
				_desc.supportRichText = true;
				bool flag34 = (object)_desc == null;
				num5 = 1.15f;
				num2 = (nint)typeof(SensitivityPage);
				text = (string)1;
				array = null;
				runtimeTypeHandle = (RuntimeTypeHandle)_desc;
				if (flag34)
				{
					break;
				}
				_desc.resizeTextForBestFit = false;
				return;
			}
			goto IL_0cef;
			IL_0cef:
			throw new NullReferenceException();
			IL_0e58:
			root.SetSiblingIndex(siblingIndex2);
			goto IL_0e6a;
		}

		private void FitDescription()
		{
			//IL_00a6: Expected I, but got Obj
			//IL_003b: Invalid comparison between Obj and F4
			nint num = (nint)typeof(SensitivityPage);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v43 @ rax_v3 (Il2CppClass<WRMY.Lobby.SensitivityPage>)+B8]");
			nint num2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v46 @ rax_v4 (Il2CppStaticFields<WRMY.Lobby.SensitivityPage>)+14]");
			float num3 = 0f - 40f;
			_desc.fontSize = 24;
			Text desc = _desc;
			object obj = default;
			while (true)
			{
				int fontSize = desc.fontSize;
				if (fontSize > 14)
				{
					float preferredHeight = _desc.preferredHeight;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num3))
					{
						int fontSize2 = _desc.fontSize;
						int fontSize3 = fontSize2 - 1;
						_desc.fontSize = fontSize3;
						desc = _desc;
						continue;
					}
					break;
				}
				break;
			}
		}

		private RectTransform Place(string name, float x, float y, float w, float h)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00ab: Expected Obj, but got I
			//IL_00b3: Expected VT, but got Obj
			//IL_012c: Expected Obj, but got I4
			//IL_013c: Expected VT, but got Obj
			//IL_0177: Expected Obj, but got I4
			//IL_018d: Expected VT, but got Obj
			//IL_02a8: Expected Obj, but got I4
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				bool flag2 = (object)typeFromHandle == null;
				string text2 = null;
				if (!flag2)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					goto IL_02cc;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				Type[] array2 = array;
				object obj3 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					array2 = array;
					obj3 = 0;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						bool flag6 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag6)
						{
							transform2 = transform;
						}
						bool flag7 = (object)transform2 == null;
						array2 = array;
						obj3 = 0;
						text2 = (string)(object)typeof(RectTransform);
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						if (!flag7)
						{
							transform2.SetParent(_root, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).sizeDelta = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							return (RectTransform)transform2;
						}
						goto IL_02cc;
					}
				}
			}
			throw new NullReferenceException();
			IL_02cc:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			RectTransform result = default;
			return result;
		}

		private unsafe Text NewText(string name, float x, float y, float w, float h, int size, Color color, TextAnchor align, FontStyle style)
		{
			//IL_0094: Expected VT, but got Ref
			float w2 = default;
			float h2 = default;
			RectTransform rectTransform = Place(name, x, y, w2, h2);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Text text = gameObject.AddComponent<Text>();
					if ((object)text != null)
					{
						text.font = _font;
						int fontSize = default;
						text.fontSize = fontSize;
						FontStyle fontStyle = default;
						text.fontStyle = fontStyle;
						object obj = default;
						text.color = (Color)(&obj);
						TextAnchor alignment = default;
						text.alignment = alignment;
						text.horizontalOverflow = HorizontalWrapMode.Wrap;
						text.verticalOverflow = VerticalWrapMode.Truncate;
						text.supportRichText = false;
						text.raycastTarget = false;
						return text;
					}
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		public SensitivityPage()
		{
			Text[] labels = new Text[5];
			_labels = labels;
			Text[] values = new Text[5];
			_values = values;
		}

		static SensitivityPage()
		{
			//IL_0016: Expected VT, but got I
			//IL_00a7: Expected VT, but got I
			//IL_00b8: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45950]");
			BoxRect = (Rect)0;
			RowKeys = new string[5] { "sens.mouth", "sens.boobs", "sens.pussy", "sens.butt", "sens.anal" };
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CB0]");
			Pink = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44AA0]");
			Value = (Color)0;
			Color boxInk = default;
			BoxInk = boxInk;
		}
	}
}
