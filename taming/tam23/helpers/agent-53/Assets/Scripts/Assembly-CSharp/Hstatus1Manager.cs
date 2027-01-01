using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class Hstatus1Manager : MonoBehaviour
{
	[Header("BG Image, X Button, Arin Position")]
	public Image bgImage;

	public Sprite global;

	public Sprite en;

	public GameObject xBTN;

	public GameObject arin;

	[Header("Per-Language Objects")]
	public GameObject textJP;

	public GameObject textEN;

	public GameObject textKR;

	public GameObject textTW;

	public GameObject textCN;

	[Header("Row Layout")]
	[SerializeField]
	private float[] labelColumnWidth = new float[5] { 245f, 300f, 235f, 235f, 235f };

	[SerializeField]
	private float[] contentWidth = new float[5] { 686f, 866f, 686f, 686f, 686f };

	[SerializeField]
	private float[] scrollbarInset = new float[5] { 16f, -4f, 16f, 16f, 16f };

	[SerializeField]
	private float viewportHeight = 670f;

	[SerializeField]
	private float rowSpacing = 6f;

	[SerializeField]
	private int labelFontSize = 27;

	[SerializeField]
	private int valueFontSize = 22;

	private const string LabelTemplateName = "FE";

	private const string ValueTemplateName = "FE_";

	private const string TitleName = "h-status";

	private GameObject rowsRoot;

	private static string[][] LibidoTexts
	{
		get
		{
			// IL: bounds check (array.Length > 0) is always true for new string[1][];
			// the fallback `(string[][])(object)new IndexOutOfRangeException()` was a
			// Cpp2IL exception-cast artifact and was removed.
			string[][] array = new string[1][];
			array[0] = StatusText.S("hstatus1.libido_texts.0");
			return array;
		}
	}

	private static string[][] SexThoughtTexts
	{
		get
		{
			// IL: bounds check (array.Length > 0) is always true for new string[1][];
			// the fallback `(string[][])(object)new IndexOutOfRangeException()` was a
			// Cpp2IL exception-cast artifact and was removed.
			string[][] array = new string[1][];
			array[0] = StatusText.S("hstatus1.sex_thought_texts.0");
			return array;
		}
	}

	private static string[][] MasturbationPlaces
	{
		get
		{
			// IL: bounds check (array.Length > 0) is always true for new string[1][];
			// the fallback `(string[][])(object)new IndexOutOfRangeException()` was a
			// Cpp2IL exception-cast artifact and was removed.
			string[][] array = new string[1][];
			array[0] = StatusText.S("hstatus1.masturbation_places.0");
			return array;
		}
	}

	private static string[][] MasturbationMethods
	{
		get
		{
			// IL: bounds check (array.Length > 0) is always true for new string[1][];
			// the fallback `(string[][])(object)new IndexOutOfRangeException()` was a
			// Cpp2IL exception-cast artifact and was removed.
			string[][] array = new string[1][];
			array[0] = StatusText.S("hstatus1.masturbation_methods.0");
			return array;
		}
	}

	private static string[] DaysAgoText
	{
		get
		{
			return StatusText.S("hstatus1.days_ago_text");
		}
	}

	private static string[] OneDayAgoText
	{
		get
		{
			return StatusText.S("hstatus1.one_day_ago_text");
		}
	}

	private static string[] TodayText
	{
		get
		{
			return StatusText.S("hstatus1.today_text");
		}
	}

	private static string[] LastMasturbationFormat
	{
		get
		{
			return StatusText.S("hstatus1.last_masturbation_format");
		}
	}

	private static string[] VirginText
	{
		get
		{
			return StatusText.S("hstatus1.virgin_text");
		}
	}

	private static string[] ExperiencedText
	{
		get
		{
			return StatusText.S("hstatus1.experienced_text");
		}
	}

	public void UpdateHstatus1()
	{
		int num = PlayerPrefs.GetInt("Language", 1);
		// IL UpdateHstatus1 (RVA 0x1fbb4): textJP checks num == 0, then textEN/KR/TW/CN
		// use integer compare chains `ldloc num; ldc.i4 k; sub; stloc; ldloc; ldc.i4 0; ceq`
		// for k = 1..4. Cpp2IL mis-typed those locals as object; the owner candidate
		// emitted `object obj = num - k; obj == null`, which boxes the int and is always
		// false, so the EN/KR/TW/CN GameObject groups were never activated.
		bool active = num == 0;
		textJP.SetActive(active);
		bool active2 = num == 1;
		textEN.SetActive(active2);
		bool active3 = num == 2;
		textKR.SetActive(active3);
		bool active4 = num == 3;
		textTW.SetActive(active4);
		bool active5 = num == 4;
		textCN.SetActive(active5);
		// HYPOTHESIS: IL local 14 (Vector2) is read 3 times for xBTN/arin anchoredPosition
		// but never stored anywhere in UpdateHstatus1 (lost unmanaged-memory constant);
		// default Vector2(0,0) is the owner's compiled fallback and needs runtime/scene check.
		Vector2 anchoredPosition = default;
		RectTransform component2;
		if (num != 1)
		{
			bgImage.sprite = global;
			RectTransform component = xBTN.GetComponent<RectTransform>();
			component.anchoredPosition = anchoredPosition;
			component2 = arin.GetComponent<RectTransform>();
		}
		else
		{
			bgImage.sprite = en;
			RectTransform component3 = xBTN.GetComponent<RectTransform>();
			component3.anchoredPosition = anchoredPosition;
			component2 = arin.GetComponent<RectTransform>();
		}
		component2.anchoredPosition = anchoredPosition;
		bgImage.SetNativeSize();
		BuildRows((new GameObject[5] { textJP, textEN, textKR, textTW, textCN })[num], num);
	}

	// HYPOTHESIS: the raw CollectRows IL (RVA 0x1fe34) is heavily corrupted (ILSpy failed on
	// it and Cpp2IL left uninitialized locals 58, 45 in LastMasturbation, and closure
	// g__Add|42_0 locals 0-4/10 for value/paragraph/topGap). Row composition below is
	// reconstructed from the 14 recovered StatusText keys, PlayerData field order,
	// and StatusRow/StatusPageBuilder contracts; row order, topGap values and paragraph
	// flags remain unverified against the native binary.
	private List<StatusRow> CollectRows(int lang)
	{
		DataManager dataManager = DataManager.instance;
		PlayerData p = dataManager.nowPlayer;
		List<StatusRow> rows = new List<StatusRow>();
		string[] libidoLabel = StatusText.S("hstatus1.label.libido");
		string[][] libidoTexts = new string[1][];
		libidoTexts[0] = StatusText.S("hstatus1.libido_texts.0");
		int libidoIndex = p.libidoLevel;
		if (libidoIndex < 0)
		{
			libidoIndex = 0;
		}
		else if (libidoIndex > libidoTexts.Length - 1)
		{
			libidoIndex = libidoTexts.Length - 1;
		}
		string[] libidoEntry = libidoTexts[libidoIndex];
		string libidoValue = libidoEntry[lang];
		if (string.IsNullOrEmpty(libidoValue))
		{
			libidoValue = libidoEntry[2];
		}
		Add(rows, lang, libidoLabel, libidoValue, paragraph: true, 0f);
		Add(rows, lang, StatusText.S("hstatus1.label.masturbation_count"), Count(p.masturbation, lang), paragraph: false, 0f);
		Add(rows, lang, StatusText.S("hstatus1.label.last_masturbation"), LastMasturbation(p, lang), paragraph: false, 0f);
		string[] firstLabel = StatusText.S("hstatus1.label.first_experience");
		string[] firstTexts = StatusText.S((p.sexCount > 0) ? "hstatus1.experienced_text" : "hstatus1.virgin_text");
		string firstValue = firstTexts[lang];
		if (string.IsNullOrEmpty(firstValue))
		{
			firstValue = firstTexts[2];
		}
		Add(rows, lang, firstLabel, firstValue, paragraph: false, 14f);
		Add(rows, lang, StatusText.S("hstatus1.label.sex_count"), Count(p.sexCount, lang), paragraph: false, 0f);
		Add(rows, lang, StatusText.S("hstatus1.label.orgasm_count"), Count(p.orgasms, lang), paragraph: false, 0f);
		Add(rows, lang, StatusText.S("hstatus1.label.creampie_count"), Count(p.creampieCount, lang), paragraph: false, 0f);
		Add(rows, lang, StatusText.S("hstatus1.label.oral_sex_count"), Count(p.oralCount, lang), paragraph: false, 0f);
		Add(rows, lang, StatusText.S("hstatus1.label.oral_cum_count"), Count(p.oralCumCount, lang), paragraph: false, 0f);
		Add(rows, lang, StatusText.S("hstatus1.label.cum_swallowing_count"), Count(p.cumSwallowing, lang), paragraph: false, 0f);
		Add(rows, lang, StatusText.S("hstatus1.label.anal_sex_count"), Count(p.analExperience, lang), paragraph: false, 0f);
		Add(rows, lang, StatusText.S("hstatus1.label.anal_creampie_count"), Count(p.analCumCount, lang), paragraph: false, 0f);
		rows.Add(new StatusRow
		{
			style = StatusRowStyle.Divider,
			topGap = 12f
		});
		string[] thoughtsLabel = StatusText.S("hstatus1.label.thoughts_on_sex");
		string[][] thoughtTexts = new string[1][];
		thoughtTexts[0] = StatusText.S("hstatus1.sex_thought_texts.0");
		int thoughtIndex = p.sexThoughtStage;
		if (thoughtIndex < 0)
		{
			thoughtIndex = 0;
		}
		else if (thoughtIndex > thoughtTexts.Length - 1)
		{
			thoughtIndex = thoughtTexts.Length - 1;
		}
		string[] thoughtEntry = thoughtTexts[thoughtIndex];
		string thoughtValue = thoughtEntry[lang];
		if (string.IsNullOrEmpty(thoughtValue))
		{
			thoughtValue = thoughtEntry[2];
		}
		Add(rows, lang, thoughtsLabel, thoughtValue, paragraph: true, 12f);
		return rows;
	}

	// HYPOTHESIS: reconstructed; raw IL g__Add|42_0 loses its value/paragraph/topGap
	// locals (0-4/10), retaining only label[lang] fallback and List<StatusRow>::Add.
	private static void Add(List<StatusRow> rows, int lang, string[] label, string value, bool paragraph = false, float topGap = 0f)
	{
		if (label == null)
		{
			return;
		}
		string text = label[lang];
		if (string.IsNullOrEmpty(text))
		{
			text = label[2];
		}
		rows.Add(new StatusRow
		{
			label = text,
			value = value,
			style = paragraph ? StatusRowStyle.Stacked : StatusRowStyle.Inline,
			topGap = topGap
		});
	}

	private static string Count(int n, int lang)
	{
		string text = n.ToString();
		string[] array = StatusText.S("status.times");
		return text + array[lang];
	}

	// HYPOTHESIS: raw IL (RVA 0x20cb0) has 58 locals and uninitialized local 45; the
	// recovered field sequence (daysSinceArinArrived-lastMasturbationDay,
	// lastMasturbationPlace, lastMasturbationMethod) and format keys are used, but the
	// exact formatting/fallback path is inferred.
	private static string LastMasturbation(PlayerData p, int lang)
	{
		int days = p.daysSinceArinArrived - p.lastMasturbationDay;
		string arg;
		if (days == 0)
		{
			string[] array = StatusText.S("hstatus1.today_text");
			arg = (string.IsNullOrEmpty(array[lang]) ? array[2] : array[lang]);
		}
		else if (days == 1)
		{
			string[] array2 = StatusText.S("hstatus1.one_day_ago_text");
			arg = (string.IsNullOrEmpty(array2[lang]) ? array2[2] : array2[lang]);
		}
		else
		{
			string[] array3 = StatusText.S("hstatus1.days_ago_text");
			string format = ((!string.IsNullOrEmpty(array3[lang])) ? array3[lang] : array3[2]);
			arg = string.Format(format, days);
		}
		string[] array4 = StatusText.S("hstatus1.last_masturbation_format");
		string format2 = ((!string.IsNullOrEmpty(array4[lang])) ? array4[lang] : array4[2]);
		string[][] array5 = new string[1][];
		array5[0] = StatusText.S("hstatus1.masturbation_places.0");
		int num = p.lastMasturbationPlace;
		if (p.lastMasturbationPlace < 0)
		{
			num = 0;
		}
		else if (num > array5.Length - 1)
		{
			num = array5.Length - 1;
		}
		string[] array6 = array5[num];
		string arg2 = (string.IsNullOrEmpty(array6[lang]) ? array6[2] : array6[lang]);
		string[][] array7 = new string[1][];
		array7[0] = StatusText.S("hstatus1.masturbation_methods.0");
		int num2 = p.lastMasturbationMethod;
		if (p.lastMasturbationMethod < 0)
		{
			num2 = 0;
		}
		else if (num2 > array7.Length - 1)
		{
			num2 = array7.Length - 1;
		}
		string[] array8 = array7[num2];
		string arg3 = (string.IsNullOrEmpty(array8[lang]) ? array8[2] : array8[lang]);
		return string.Format(format2, arg, arg2, arg3);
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
		statusPageOptions.labelTemplateName = "FE";
		statusPageOptions.valueTemplateName = "FE_";
		statusPageOptions.titleName = "h-status";
		float[] array = contentWidth;
		statusPageOptions.contentWidth = array[lang];
		float[] array2 = scrollbarInset;
		statusPageOptions.scrollbarInset = array2[lang];
		float[] array3 = labelColumnWidth;
		statusPageOptions.labelColumnWidth = array3[lang];
		statusPageOptions.rowSpacing = rowSpacing;
		statusPageOptions.viewportHeight = viewportHeight;
		statusPageOptions.labelFontSize = labelFontSize;
		statusPageOptions.valueFontSize = valueFontSize;
		GameObject gameObject = StatusPageBuilder.Build(group, rows, statusPageOptions);
		rowsRoot = gameObject;
	}
}
