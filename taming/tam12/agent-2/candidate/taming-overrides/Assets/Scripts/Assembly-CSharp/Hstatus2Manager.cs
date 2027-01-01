using System;
using System.Collections.Generic;
using UnityEngine;

public class Hstatus2Manager : MonoBehaviour
{
	[Header("Per-Language Objects")]
	public GameObject textJP;

	public GameObject textEN;

	public GameObject textKR;

	public GameObject textTW;

	public GameObject textCN;

	[Header("Row Layout")]
	[SerializeField]
	private float[] labelColumnWidth = new float[5] { 340f, 420f, 270f, 270f, 270f };

	[SerializeField]
	private float contentWidth = 600f;

	[SerializeField]
	private float viewportHeight = 670f;

	[SerializeField]
	private float rowSpacing = 8f;

	[Header("Debug")]
	[SerializeField]
	private List<Fetish> debugUnlockedFetishes = new List<Fetish>();

	private const string LabelTemplateName = "PTL";

	private const string ValueTemplateName = "STAR";

	private const string TitleName = "H-Status2";

	private const string FetishTitleColor = "#E0538E";

	private GameObject rowsRoot;

	private static string[][] InnerDesire1Texts
	{
		get
		{
			string[][] array = new string[1][];
			string[] array2 = StatusText.S("hstatus2.inner_desire1_texts.0");
			if (array.Length > 0)
			{
				array[0] = array2;
				return array;
			}
			return (string[][])(object)new IndexOutOfRangeException();
		}
	}

	private static string[][] InnerDesire2Texts
	{
		get
		{
			string[][] array = new string[1][];
			string[] array2 = StatusText.S("hstatus2.inner_desire2_texts.0");
			if (array.Length > 0)
			{
				array[0] = array2;
				return array;
			}
			return (string[][])(object)new IndexOutOfRangeException();
		}
	}

	private static string[][] SexualFantasyTexts
	{
		get
		{
			string[][] array = new string[1][];
			string[] array2 = StatusText.S("hstatus2.sexual_fantasy_texts.0");
			if (array.Length > 0)
			{
				array[0] = array2;
				return array;
			}
			return (string[][])(object)new IndexOutOfRangeException();
		}
	}

	private static string[][] FetishTitles
	{
		get
		{
			string[][] array = new string[6][];
			string[] array2 = StatusText.S("hstatus2.fetish_titles.0");
			if (array.Length > 0)
			{
				array[0] = array2;
				string[] array3 = StatusText.S("hstatus2.fetish_titles.1");
				if (array.Length > 1)
				{
					array[1] = array3;
					string[] array4 = StatusText.S("hstatus2.fetish_titles.2");
					if (array.Length > 2)
					{
						array[2] = array4;
						string[] array5 = StatusText.S("hstatus2.fetish_titles.3");
						if (array.Length > 3)
						{
							array[3] = array5;
							string[] array6 = StatusText.S("hstatus2.fetish_titles.4");
							if (array.Length > 4)
							{
								array[4] = array6;
								string[] array7 = StatusText.S("hstatus2.fetish_titles.5");
								if (array.Length > 5)
								{
									array[5] = array7;
									return array;
								}
							}
						}
					}
				}
			}
			return (string[][])(object)new IndexOutOfRangeException();
		}
	}

	private static string[][] FetishDescriptions
	{
		get
		{
			string[][] array = new string[6][];
			string[] array2 = StatusText.S("hstatus2.fetish_descriptions.0");
			if (array.Length > 0)
			{
				array[0] = array2;
				string[] array3 = StatusText.S("hstatus2.fetish_descriptions.1");
				if (array.Length > 1)
				{
					array[1] = array3;
					string[] array4 = StatusText.S("hstatus2.fetish_descriptions.2");
					if (array.Length > 2)
					{
						array[2] = array4;
						string[] array5 = StatusText.S("hstatus2.fetish_descriptions.3");
						if (array.Length > 3)
						{
							array[3] = array5;
							string[] array6 = StatusText.S("hstatus2.fetish_descriptions.4");
							if (array.Length > 4)
							{
								array[4] = array6;
								string[] array7 = StatusText.S("hstatus2.fetish_descriptions.5");
								if (array.Length > 5)
								{
									array[5] = array7;
									return array;
								}
							}
						}
					}
				}
			}
			return (string[][])(object)new IndexOutOfRangeException();
		}
	}

	public void UpdateHstatus2()
	{
		//IL_0036: Expected Obj, but got I4
		//IL_0067: Expected Obj, but got I4
		//IL_0098: Expected Obj, but got I4
		//IL_00c9: Expected Obj, but got I4
		int num = PlayerPrefs.GetInt("Language", 1);
		bool active = num == 0;
		textJP.SetActive(active);
		object obj = num - 1;
		bool active2 = obj == null;
		textEN.SetActive(active2);
		object obj2 = num - 2;
		bool active3 = obj2 == null;
		textKR.SetActive(active3);
		object obj3 = num - 3;
		bool active4 = obj3 == null;
		textTW.SetActive(active4);
		object obj4 = num - 4;
		bool active5 = obj4 == null;
		textCN.SetActive(active5);
		Transform transform = base.transform;
		Transform transform2 = transform.Find("Contents/text_global");
		if (transform2 != null)
		{
			GameObject gameObject = transform2.gameObject;
			gameObject.SetActive(value: false);
		}
		BuildRows((new GameObject[5] { textJP, textEN, textKR, textTW, textCN })[num], num);
	}

	private List<StatusRow> CollectRows(int lang)
	{
		DataManager dataManager = DataManager.instance;
		PlayerData p = (dataManager != null) ? dataManager.nowPlayer : null;
		List<StatusRow> rows = new List<StatusRow>();
		AddSexTables(rows, p, lang);
		rows.Add(new StatusRow
		{
			style = StatusRowStyle.Divider
		});
		Add(rows, lang, StatusRowStyle.Header, StatusText.S("hstatus2.label.fetishism"), null, 14f);
		HashSet<int> seen = new HashSet<int>();
		if (p != null && p.unlockedFetishes != null)
		{
			string[][] titles = FetishTitles;
			string[][] descriptions = FetishDescriptions;
			for (int i = 0; i < p.unlockedFetishes.Count; i++)
			{
				int id = p.unlockedFetishes[i];
				if (id < 0 || id >= titles.Length || !seen.Add(id) || id >= descriptions.Length)
				{
					continue;
				}
				string[] titleLang = titles[id];
				string title = (!string.IsNullOrEmpty(titleLang[lang])) ? titleLang[lang] : titleLang[2];
				string[] descLang = descriptions[id];
				string desc = (!string.IsNullOrEmpty(descLang[lang])) ? descLang[lang] : descLang[2];
				string label = "<color=" + FetishTitleColor + "><size=26>" + title + "</size></color>";
				rows.Add(new StatusRow
				{
					style = StatusRowStyle.Entry,
					label = label,
					value = desc
				});
			}
		}
		return rows;
	}

	private static void Add(List<StatusRow> rows, int lang, StatusRowStyle style, string[] label, string value, float topGap = 0f)
	{
		if (label == null)
		{
			return;
		}
		string text = !string.IsNullOrEmpty(label[lang]) ? label[lang] : ((label.Length > 2) ? label[2] : label[lang]);
		rows.Add(new StatusRow
		{
			style = style,
			label = text,
			value = value,
			topGap = topGap
		});
	}

	private static void AddSexTables(List<StatusRow> rows, PlayerData p, int lang)
	{
		if (p == null)
		{
			return;
		}
		WRMY.Lobby.HStatus.Ensure(p);
		int li = ((lang < 0) ? 0 : ((lang > 4) ? 4 : lang));
		float[] labelWidths1 = new float[5] { 140f, 230f, 190f, 110f, 110f };
		float[] labelWidths2 = new float[5] { 170f, 140f, 120f, 120f, 120f };
		float label1 = labelWidths1[li];
		float label2 = labelWidths2[li];
		float cell = (590f - label1 - 100f) * 0.5f;
		float[] widths1 = new float[3] { cell, cell, 100f };
		string[] head1 = new string[3]
		{
			UIText.Get("hs.col.first", lang),
			UIText.Get("hs.col.recent", lang),
			UIText.Get("hs.col.total", lang)
		};
		Cols(rows, "", label1, widths1, true, 1f, head1);
		Cols(rows, UIText.Get("hs.oral", lang), label1, widths1, false, 0f, new string[3] { "-", "-", WRMY.Lobby.HStatusPage.Times(p.oralCount) });
		Cols(rows, UIText.Get("hs.sex", lang), label1, widths1, false, 0f, new string[3] { "-", "-", WRMY.Lobby.HStatusPage.Times(p.sexCount) });
		Cols(rows, UIText.Get("hs.anal", lang), label1, widths1, false, 0f, new string[3] { "-", "-", WRMY.Lobby.HStatusPage.Times(p.analExperience) });
		rows.Add(new StatusRow
		{
			style = StatusRowStyle.Divider
		});
		float recentWidth = 590f - label2 - 100f;
		float[] widths2 = new float[2] { 100f, recentWidth };
		Cols(rows, "", label2, widths2, true, 1f, new string[2]
		{
			UIText.Get("hs.col.total", lang),
			UIText.Get("hs.col.recent", lang)
		});
		string recent = (p.orgasms > 0) ? UIText.Get("hs.orgasm.recent", lang) : "-";
		Cols(rows, UIText.Get("hs.orgasm", lang), label2, widths2, false, 0f, new string[2] { WRMY.Lobby.HStatusPage.Times(p.orgasms), recent });
		rows.Add(new StatusRow
		{
			style = StatusRowStyle.Divider
		});
		float half = (590f - label2) * 0.5f;
		float[] widths3 = new float[2] { half, half };
		Cols(rows, "", label2, widths3, true, 1f, new string[2]
		{
			UIText.Get("hs.col.count", lang),
			UIText.Get("hs.col.amount", lang)
		});
		string[] keys = new string[4] { "hs.cum.mouth", "hs.cum.pussy", "hs.cum.anal", "hs.cum.skin" };
		for (int i = 0; i < keys.Length; i++)
		{
			string name = UIText.Get(keys[i], lang);
			string count = WRMY.Lobby.HStatusPage.Times(p.hsCumCount[i]);
			string amount = p.hsCumMl[i].ToString() + "ml";
			Cols(rows, name, label2, widths3, false, 0f, new string[2] { count, amount });
		}
	}

	private static void Cols(List<StatusRow> rows, string label, float labelWidth, float[] widths, bool headings, float headingGap, string[] cells)
	{
		rows.Add(new StatusRow
		{
			style = StatusRowStyle.Columns,
			label = label,
			labelWidth = labelWidth,
			cells = cells,
			cellWidths = widths,
			cellsAreHeadings = headings,
			topGap = headingGap
		});
	}

	private void BuildRows(GameObject group, int lang)
	{
		if (rowsRoot != null)
		{
			rowsRoot.SetActive(value: false);
			UnityEngine.Object.Destroy(rowsRoot);
		}
		List<StatusRow> rows = CollectRows(lang);
		StatusPageOptions statusPageOptions = new StatusPageOptions();
		statusPageOptions.scrollbarInset = 16f;
		statusPageOptions.labelTemplateName = "PTL";
		statusPageOptions.valueTemplateName = "STAR";
		statusPageOptions.titleName = "H-Status2";
		statusPageOptions.contentWidth = contentWidth;
		statusPageOptions.scrollbarOutsideContent = true;
		float[] array = labelColumnWidth;
		statusPageOptions.labelColumnWidth = array[lang];
		statusPageOptions.rowSpacing = rowSpacing;
		statusPageOptions.viewportHeight = viewportHeight;
		GameObject gameObject = StatusPageBuilder.Build(group, rows, statusPageOptions);
		rowsRoot = gameObject;
	}
}
