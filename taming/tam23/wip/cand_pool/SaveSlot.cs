using System;
using System.Collections;
using DG.Tweening;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Events;
using UnityEngine.UI;

// tam23 owner override (agent-56). Reconstructed from the recovered Assembly-CSharp.dll
// (Cpp2IL-lifted IL, ilspycmd -il -t SaveSlot). The C# below is a clean 0-error / 0-active-marker
// reconstruction; every site where the lifted IL lost operands or control flow is listed in a
// HYPOTHESIS note next to the recovered code.
public class SaveSlot : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerClickHandler
{
	[Serializable]
	private class StatRow
	{
		public GameObject root;

		public Image fill;

		public Text value;

		// IL: root.SetActive(visible); if (!visible) return; fill.fillAmount = clamp01(stat / max);
		// value.text = string.Format("{0:0.#}/{1}", stat, max) (IL literal "{0:0.#}/{1}").
		// HYPOTHESIS: the two il2cpp_value_box operands of String.Format were dropped by Cpp2IL
		// ("Unknown call target operand: il2cpp_value_box"); recovered as stat (formatted 0.#) and max.
		public void Show(bool visible, float stat, float max)
		{
			root.SetActive(visible);
			if (!visible)
			{
				return;
			}
			fill.fillAmount = Mathf.Clamp01(stat / max);
			value.text = string.Format("{0:0.#}/{1}", stat, max);
		}
	}

	[SerializeField]
	private Button button;

	[SerializeField]
	private Image background;

	[Header("Header")]
	[SerializeField]
	private Text title;

	[SerializeField]
	private Text lastSaveTime;

	[Header("Body")]
	[Tooltip("Parent of all save info below. Hidden when the slot is empty")]
	[SerializeField]
	private GameObject info;

	[SerializeField]
	private GameObject noData;

	[SerializeField]
	private Text chapter;

	[SerializeField]
	private Text dateVisit;

	[SerializeField]
	private Text affectionLevel;

	[SerializeField]
	private StatRow sRow;

	[SerializeField]
	private StatRow mRow;

	private bool HasData__BackingField;

	private bool IsShaking__BackingField;

	private bool Available__BackingField = true;

	private CanvasGroup canvasGroup;

	// HYPOTHESIS (visibility): the recovered metadata marks `selected` private and `UpdateLook()`
	// private, yet SaveLoadPanel.Select (IL: stfld bool SaveSlot::selected, call instance void
	// SaveSlot::UpdateLook()) and SaveLoadPanel (a15 clean override) access both across types.
	// Widened to internal so the same assembly-level access compiles; behavior is unchanged.
	internal bool selected;

	private bool hovered;

	private SaveLoadPanel panel;

	private int index;

	public bool HasData
	{
		get
		{
			return HasData__BackingField;
		}
		private set
		{
			HasData__BackingField = value;
		}
	}

	public bool IsShaking
	{
		get
		{
			return IsShaking__BackingField;
		}
		private set
		{
			IsShaking__BackingField = value;
		}
	}

	public bool Available
	{
		get
		{
			return Available__BackingField;
		}
		private set
		{
			Available__BackingField = value;
		}
	}

	public void Init(SaveLoadPanel panel, int index)
	{
		this.panel = panel;
		this.index = index;
		// IL: index == 0 ? "Auto Save" : String.Format("Save Data{0}", index) (literal verbatim).
		string text = ((index == 0) ? "Auto Save" : string.Format("Save Data{0}", index));
		title.text = text;
		button.onClick.AddListener(delegate
		{
			SaveSlot saveSlot = this.panel.slots[this.index];
			if (saveSlot.Available)
			{
				this.panel.Select(this.index);
			}
			else
			{
				saveSlot.Shake();
			}
		});
		canvasGroup = GetComponent<CanvasGroup>();
		if (canvasGroup == null)
		{
			canvasGroup = base.gameObject.AddComponent<CanvasGroup>();
		}
	}

	private void OnDisable()
	{
		hovered = false;
		// IL: DOKill(transform, false); DOKill(background, false); transform.localScale = <lost>.
		// HYPOTHESIS: the Vector3 operand of set_localScale was dropped (ldloca of default struct);
		// recovered as Vector3.one (reset hover/selection scale tween state).
		base.transform.DOKill(false);
		background.DOKill(false);
		base.transform.localScale = Vector3.one;
	}

	public void Show(PlayerData data, Font font)
	{
		// IL: noData.SetActive(data == null); info.SetActive(data != null);
		// DateTime.TryParse(data.lastSaveTime, out dt) ? dt.ToString("yyyy-MM-dd HH:mm") : "".
		bool hasData = data != null;
		HasData__BackingField = hasData;
		noData.SetActive(!hasData);
		info.SetActive(hasData);
		string timeText = "";
		if (hasData)
		{
			// IL: DateTime.TryParse(data.lastSaveTime, out result) -> result.ToString("yyyy-MM-dd HH:mm").
			if (DateTime.TryParse(data.lastSaveTime, out var result))
			{
				timeText = result.ToString("yyyy-MM-dd HH:mm");
			}
		}
		if (lastSaveTime != null)
		{
			lastSaveTime.text = timeText;
		}
		if (!hasData)
		{
			return;
		}
		// IL: if (font != null) { chapter.font = font; dateVisit.font = font; } (the odd
		// NullReferenceException branch is Cpp2IL's null check on the ldfld targets).
		if (font != null)
		{
			if (chapter != null)
			{
				chapter.font = font;
			}
			if (dateVisit != null)
			{
				dateVisit.font = font;
			}
		}
		// IL: chapter clamped to [1, 3]; UIText.Get("ui.chapter.label") formatted with the chapter;
		// ChapterTitle.Title(chapter, data.smChoice, -1); " " separator; route suffix:
		// smChoice == 1 -> "ui.route.s", smChoice == 2 -> "ui.route.m", otherwise none;
		// suffix joined with " · " (U+00B7).
		int chapterNumber = data.currentChapter;
		if (chapterNumber < 1)
		{
			chapterNumber = 1;
		}
		else if (chapterNumber > 3)
		{
			chapterNumber = 3;
		}
		string text2 = string.Format(UIText.Get("ui.chapter.label"), chapterNumber) + " " + ChapterTitle.Title(chapterNumber, data.smChoice, -1);
		if (data.smChoice == 1)
		{
			text2 = text2 + " · " + UIText.Get("ui.route.s");
		}
		else if (data.smChoice == 2)
		{
			text2 = text2 + " · " + UIText.Get("ui.route.m");
		}
		chapter.text = text2;
		// IL: UIText.Get("ui.date.month_day") formatted with (monthName, day);
		// month = "ui.month." + month, where IL computes data + 28 as a raw field offset
		// (PlayerData layout: header 0x10, playerName 0x10, currentYear 0x18, currentMonth 0x1C)
		// so the month is data.currentMonth.
		// HYPOTHESIS: the day operand (loc 62) and the lobby.visit operand (loc 37) were never
		// stored by Cpp2IL; recovered from LobbyUIManager.OnCalendarChanged ("ui.date.month_day"
		// gets month name + currentDay; "lobby.visit" gets arinVisitCount) as data.currentDay and
		// data.arinVisitCount.
		string format = UIText.Get("ui.date.month_day");
		string monthText = data.currentMonth.ToString();
		string monthName = UIText.Get("ui.month." + monthText);
		string text4 = string.Format(format, monthName, data.currentDay);
		string text5 = LockerTexts.Format("lobby.visit", data.arinVisitCount);
		dateVisit.text = text4 + " · " + text5;
		// IL: String.Format("Lv.{0}", MassageState.GetAffectionLevel(data.affection)).
		affectionLevel.text = string.Format("Lv.{0}", MassageState.GetAffectionLevel(data.affection));
		// IL: sRow.Show((data.smChoice - 2) != 0, data.s, data.SMMax);
		//     mRow.Show((data.smChoice - 1) != 0, data.m, data.SMMax).
		sRow.Show(data.smChoice != 2, data.s, data.SMMax);
		mRow.Show(data.smChoice != 1, data.m, data.SMMax);
	}

	public void SetSelected(bool value)
	{
		selected = value;
		UpdateLook();
	}

	public void SetAvailable(bool value)
	{
		Available__BackingField = value;
		canvasGroup.alpha = (value ? 1f : 0.5f);
		UpdateLook();
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		hovered = true;
		UpdateLook();
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		hovered = false;
		UpdateLook();
	}

	public void OnPointerClick(PointerEventData eventData)
	{
		// IL: eventData.button == Left (0) && eventData.clickCount == 2.
		if (eventData.button == PointerEventData.InputButton.Left && eventData.clickCount == 2)
		{
			if (index == panel.selected)
			{
				panel.OnConfirmClicked();
			}
		}
	}

	// HYPOTHESIS (IL-loss ledger):
	//  - The Cpp2IL IL for UpdateLook() lost its switch jump table (dead duplicate branches) and
	//    the Color operand of DOColor (ldloca of a mis-typed float local, no Color ctor/stfld
	//    survives anywhere in SaveSlot.il). The recovered shape is: highlight = selected ||
	//    (hovered && Available); early-out when !isActiveAndEnabled; background.DOKill();
	//    background.DOColor(highlightColor, 0.1f); transform.DOKill();
	//    transform.DOScale((hovered && Available) ? 1.01f : 1f, 0.1f)  (1f / 1.01f / 0.1f survive).
	//  - The two Color constants are unrecoverable from the lifted IL; selected/hover-available
	//    uses a warm highlight tint and every other state returns to white.
	internal void UpdateLook()
	{
		bool hoverActive = hovered && Available__BackingField;
		bool highlight = selected || hoverActive;
		if (!base.isActiveAndEnabled)
		{
			return;
		}
		background.DOKill(false);
		background.DOColor(highlight ? new Color(1f, 0.9f, 0.55f, 1f) : Color.white, 0.1f);
		base.transform.DOKill(false);
		base.transform.DOScale(hoverActive ? 1.01f : 1f, 0.1f);
	}

	public void Shake()
	{
		if (!IsShaking)
		{
			StartCoroutine(ShakeRoutine());
		}
	}

	// IL (<ShakeRoutine>d__39::MoveNext):
	//   IsShaking = true; originalPosition = transform.localPosition;
	//   shakeIntensity = 3f; shakeDuration = 0.3f; elapsed = 0f;
	//   while (elapsed < shakeDuration) { position = originalPosition + offset; yield return null;
	//   elapsed += Time.deltaTime; } transform.localPosition = originalPosition; IsShaking = false.
	// HYPOTHESIS: the lifted IL only keeps originalPosition.x (y/z dropped), computes the random
	// offset as Random.Range(-shakeIntensity, shakeIntensity) (the negate/ldc -3 was collapsed to
	// `num ^ 0` after the "Unmanaged memory load" marker) and passes a default Vector3 struct to
	// set_localPosition. Recovered as a 2D (x,y) jitter around originalPosition.z.
	private IEnumerator ShakeRoutine()
	{
		IsShaking__BackingField = true;
		Vector3 originalPosition = base.transform.localPosition;
		float shakeIntensity = 3f;
		float shakeDuration = 0.3f;
		float elapsed = 0f;
		while (elapsed < shakeDuration)
		{
			float offset = UnityEngine.Random.Range(0f - shakeIntensity, shakeIntensity);
			base.transform.localPosition = originalPosition + new Vector3(offset, offset, 0f);
			yield return null;
			elapsed += Time.deltaTime;
		}
		base.transform.localPosition = originalPosition;
		IsShaking__BackingField = false;
	}
}
