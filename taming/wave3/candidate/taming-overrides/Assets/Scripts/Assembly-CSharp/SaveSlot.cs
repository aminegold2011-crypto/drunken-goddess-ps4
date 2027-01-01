using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using DG.Tweening;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

// tam23 helper override (agent-55) - full-file reconstruction of SaveSlot.cs from the
// recovered Assembly-CSharp.dll (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9)
// and the Cpp2IL-lifted IL dump (SaveSlot.il, SHA-256 0C4BA58914E8CEBC435982631A140DCA77C9E28918CDB68B928CD23534F2DDFA).
//   StatRow::Show RVA 0x1e1764 | <Init>b__0 RVA 0x1e18d0 | SaveSlot::Init RVA 0xb84c4
//   OnDisable RVA 0xb8634 | Show RVA 0xb86a4 | SetSelected RVA 0xb8d98 | SetAvailable RVA 0xb8db8
//   OnPointerEnter/Exit/Click RVA 0xb8e20/0xb8e40/0xb8e60 | UpdateLook RVA 0xb8ef8
//   Shake RVA 0xb9078 | ShakeRoutine RVA 0xb90ec | <ShakeRoutine>d__39::MoveNext RVA 0x1e1978
// IL evidence kept in the reconstruction:
//   - StatRow.Show: root.SetActive(visible); num = stat/max clamped to [0,1]; fill.fillAmount = num;
//     value.text = string.Format("{0:0.#}/{1}", stat, max).
//   - Init: title = index == 0 ? "Auto Save" : string.Format("Save Data{0}", index); click listener;
//     CanvasGroup required via GetComponent or AddComponent.
//   - Show: HasData = data != null; noData/info activation; lastSaveTime = DateTime.TryParse(...) ?
//     result.ToString("yyyy-MM-dd HH:mm") : ""; chapter clamped to 1..3 with "ui.chapter.label",
//     ChapterTitle.Title(chapter, smChoice, -1) and " · " + "ui.route.s"/"ui.route.m" for smChoice 1/2;
//     dateVisit = string.Format(UIText.Get("ui.date.month_day"), UIText.Get("ui.month." + data.currentMonth),
//     day) + " · " + LockerTexts.Format("lobby.visit", visit); affectionLevel = string.Format("Lv.{0}",
//     MassageState.GetAffectionLevel(data.affection)); sRow/mRow.Show(smChoice != 2 / != 1, data.s/m, data.SMMax).
//   - OnDisable: hovered = false; transform/background DOKill(false); transform.localScale reset.
//   - OnPointerClick: left button + clickCount == 2 -> panel double-click handling.
//   - Shake/MoveNext: IsShaking guard; originalPosition = localPosition; intensity 3f; duration 0.3f;
//     while elapsed < duration: Random.Range(-intensity, intensity) x offset, elapsed += deltaTime, yield null;
//     finally localPosition = originalPosition; IsShaking = false.
// HYPOTHESIS tags (also marked inline at each reconstructed site):
//   - Init listener and OnPointerClick: the recovered IL contains inlined bodies of the public
//     SaveLoadPanel.OnSlotClicked(int) and SaveLoadPanel.OnSlotDoubleClicked(int) methods (direct private
//     field access to slots/selected/OnConfirmClicked is not valid C# against the recovered SaveLoadPanel
//     field visibility). Restored as calls to those public methods, which contain the identical logic.
//     button.m_OnClick (private Button backing field) restored as the public Button.onClick property.
//   - StatRow.Show value.text: the two il2cpp_value_box operands were dropped by Cpp2IL; inferred as
//     the stat and max arguments (format string "{0:0.#}/{1}" kept verbatim).
//   - Show lastSaveTime/chapter/dateVisit: TryParse failure text "", font assignment skip when font is
//     null, and the null-check exception paths are Cpp2IL artifacts and are expressed as normal C# flow.
//   - Show dateVisit: currentMonth is the field loaded through the unresolved "data + 28" offset artifact;
//     the dropped boxed day operand is inferred as data.currentDay (same month/day argument order as
//     FertilityPage.DateText(month, day)); the dropped boxed lobby.visit operand is inferred as
//     data.arinVisitCount (DateSkipController increments arinVisitCount when a visit day arrives).
//   - Show sRow/mRow visibility: ((smChoice - 2) == 0) negated means smChoice != 2 (and != 1 for mRow).
//   - OnDisable localScale: the Vector3 operand was lost (ldloca of an untyped local); restored as
//     Vector3.one, the base scale used by UpdateLook (1f vs hovered 1.01f).
//   - MoveNext originalPosition: the lifted IL stored a float load (Vector3::x) into a Vector3 field
//     and discarded Vector3::z; restored as the whole transform.localPosition copy.
//   - MoveNext Random.Range lower bound: the lifted "float ^ 0" with unmanaged literal load is the
//     negated intensity (sign bit xor); restored as Random.Range(0f - intensity, intensity).
//   - MoveNext transform.localPosition assignment: both set_localPosition calls pass an uninitialized
//     Vector3 local in the lifted IL; restored as originalPosition + new Vector3(x, 0f, 0f) inside the
//     loop and originalPosition after it.
//   - UpdateLook: Cpp2IL dropped the Color operands of the selected / hovered-available / normal branches
//     and the else-branch call (indirect Component+0x2A8). The three tints below are representative
//     values (exact original constants are not present in the recovered IL or metadata); flagged as
//     IL-loss reconstruction. The inactive branch had no recoverable side effect in the lifted IL.
//   - SaveLoadPanel.cs calls saveSlot.selected and saveSlot.UpdateLook() directly (the recovered
//     SaveLoadPanel IL inlines private SaveSlot member access); those two members are widened
//     private -> internal so the recovered SaveLoadPanel override compiles. Visibility-only change,
//     no logic difference (HYPOTHESIS: internal is the minimum C# visibility that preserves the
//     observed cross-class access).
//   - Compiler-generated artifacts removed: null-check / new NullReferenceException guards, the local
//     IDisposable.Dispose call in the iterator ctor, the explicit Reset NotSupportedException note, the
//     IsShaking/Available backing field accesses (restored as properties) and _003C_003E1__state
//     cross-class writes (restored via the ShakeRoutine factory).
public class SaveSlot : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerClickHandler
{
	[Serializable]
	private class StatRow
	{
		public GameObject root;

		public Image fill;

		public Text value;

		public void Show(bool visible, float stat, float max)
		{
			root.SetActive(visible);
			if (!visible)
			{
				return;
			}
			float num = stat / max;
			if (0f > num)
			{
				num = 0f;
			}
			else if (num > 1f)
			{
				num = 1f;
			}
			fill.fillAmount = num;
			// HYPOTHESIS: the il2cpp_value_box operands were dropped; inferred as stat and max.
			value.text = string.Format("{0:0.#}/{1}", stat, max);
		}
	}

	[CompilerGenerated]
	private sealed class _003CShakeRoutine_003Ed__39 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public SaveSlot _003C_003E4__this;

		private Vector3 _003CoriginalPosition_003E5__2;

		private float _003CshakeIntensity_003E5__3;

		private float _003CshakeDuration_003E5__4;

		private float _003Celapsed_003E5__5;

		object IEnumerator<object>.Current
		{
			[DebuggerHidden]
			get
			{
				return _003C_003E2__current;
			}
		}

		object IEnumerator.Current
		{
			[DebuggerHidden]
			get
			{
				return _003C_003E2__current;
			}
		}

		[DebuggerHidden]
		public _003CShakeRoutine_003Ed__39(int _003C_003E1__state)
		{
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003C_003E4__this.IsShaking = true;
				// HYPOTHESIS: lifted IL stored localPosition.x into the Vector3 field and discarded .z;
				// restored as the full localPosition copy.
				_003CoriginalPosition_003E5__2 = _003C_003E4__this.transform.localPosition;
				_003CshakeIntensity_003E5__3 = 3f;
				_003CshakeDuration_003E5__4 = 0.3f;
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			else
			{
				return false;
			}
			if (_003CshakeDuration_003E5__4 > _003Celapsed_003E5__5)
			{
				float num = _003CshakeIntensity_003E5__3;
				// HYPOTHESIS: "float ^ 0" with unmanaged literal load is the negated intensity.
				float x = UnityEngine.Random.Range(0f - num, _003CshakeIntensity_003E5__3);
				// HYPOTHESIS: set_localPosition operand was an uninitialized Vector3 local in the lifted IL.
				_003C_003E4__this.transform.localPosition = _003CoriginalPosition_003E5__2 + new Vector3(x, 0f, 0f);
				float deltaTime = Time.deltaTime;
				float num3 = deltaTime + _003Celapsed_003E5__5;
				_003C_003E2__current = null;
				_003Celapsed_003E5__5 = num3;
				_003C_003E1__state = 1;
				return true;
			}
			// HYPOTHESIS: second set_localPosition operand restored as the saved original position.
			_003C_003E4__this.transform.localPosition = _003CoriginalPosition_003E5__2;
			_003C_003E4__this.IsShaking = false;
			return false;
		}

		bool IEnumerator.MoveNext()
		{
			return MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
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

	private CanvasGroup canvasGroup;

	// HYPOTHESIS (tam23): widened private -> internal for SaveLoadPanel.cs direct access to selected.
	internal bool selected;

	private bool hovered;

	private SaveLoadPanel panel;

	private int index;

	public bool HasData { get; private set; }

	public bool IsShaking { get; private set; }

	public bool Available { get; private set; } = true;

	public void Init(SaveLoadPanel panel, int index)
	{
		this.panel = panel;
		this.index = index;
		string text;
		if (index == 0)
		{
			text = "Auto Save";
		}
		else
		{
			text = string.Format("Save Data{0}", index);
		}
		title.text = text;
		// HYPOTHESIS: IL inlined SaveLoadPanel.OnSlotClicked(index); restored as the public call.
		button.onClick.AddListener(() => panel.OnSlotClicked(index));
		canvasGroup = GetComponent<CanvasGroup>();
		if (canvasGroup == null)
		{
			canvasGroup = base.gameObject.AddComponent<CanvasGroup>();
		}
	}

	private void OnDisable()
	{
		hovered = false;
		transform.DOKill(false);
		background.DOKill(false);
		// HYPOTHESIS: Vector3 operand lost in lifted IL; restored as Vector3.one.
		transform.localScale = Vector3.one;
	}

	public void Show(PlayerData data, Font font)
	{
		HasData = data != null;
		noData.SetActive(data == null);
		info.SetActive(HasData);
		string text = "";
		if (HasData && DateTime.TryParse(data.lastSaveTime, out var result))
		{
			text = result.ToString("yyyy-MM-dd HH:mm");
		}
		lastSaveTime.text = text;
		if (!HasData)
		{
			return;
		}
		if (font != null)
		{
			chapter.font = font;
			dateVisit.font = font;
		}
		int chapterIndex = data.currentChapter;
		if (chapterIndex < 1)
		{
			chapterIndex = 1;
		}
		else if (chapterIndex > 3)
		{
			chapterIndex = 3;
		}
		string chapterLabel = string.Format(UIText.Get("ui.chapter.label"), chapterIndex);
		string chapterTitle = ChapterTitle.Title(chapterIndex, data.smChoice, -1);
		string chapterText = chapterLabel + " " + chapterTitle;
		if (data.smChoice == 1)
		{
			chapterText = chapterText + " · " + UIText.Get("ui.route.s");
		}
		else if (data.smChoice == 2)
		{
			chapterText = chapterText + " · " + UIText.Get("ui.route.m");
		}
		chapter.text = chapterText;
		string dateFormat = UIText.Get("ui.date.month_day");
		// HYPOTHESIS: "data + 28" is the lifted load of PlayerData.currentMonth (0x1C field offset).
		string monthKey = "ui.month." + data.currentMonth.ToString();
		string monthName = UIText.Get(monthKey);
		// HYPOTHESIS: dropped boxed day operand inferred as data.currentDay.
		string dateText = string.Format(dateFormat, monthName, data.currentDay);
		Text dateVisitText = dateVisit;
		object[] visitArgs = new object[1];
		// HYPOTHESIS: dropped boxed lobby.visit operand inferred as data.arinVisitCount.
		visitArgs[0] = data.arinVisitCount;
		string visitText = LockerTexts.Format("lobby.visit", visitArgs);
		dateVisitText.text = dateText + " · " + visitText;
		int affectionLv = MassageState.GetAffectionLevel(data.affection);
		affectionLevel.text = string.Format("Lv.{0}", affectionLv);
		float sMMax = data.SMMax;
		// HYPOTHESIS: (smChoice - 2) == 0 negated is smChoice != 2.
		sRow.Show(data.smChoice != 2, data.s, sMMax);
		// HYPOTHESIS: (smChoice - 1) == 0 negated is smChoice != 1.
		mRow.Show(data.smChoice != 1, data.m, data.SMMax);
	}

	public void SetSelected(bool value)
	{
		selected = value;
		UpdateLook();
	}

	public void SetAvailable(bool value)
	{
		Available = value;
		float alpha = ((!value) ? 0.5f : 1f);
		canvasGroup.alpha = alpha;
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
		if (eventData.button == PointerEventData.InputButton.Left && eventData.clickCount == 2)
		{
			// HYPOTHESIS: IL inlined SaveLoadPanel.OnSlotDoubleClicked(index); restored as the public call.
			panel.OnSlotDoubleClicked(index);
		}
	}

	// HYPOTHESIS (tam23): widened private -> internal for SaveLoadPanel.cs direct call.
	internal void UpdateLook()
	{
		bool flag = hovered && Available;
		// HYPOTHESIS: Cpp2IL dropped all three Color operands and the inactive-path indirect call;
		// these three representative tints stand in for the lost constants (IL-loss, see header).
		Color color;
		if (selected)
		{
			color = new Color(1f, 0.9f, 0.6f, 1f);
		}
		else if (flag)
		{
			color = new Color(1f, 0.97f, 0.85f, 1f);
		}
		else
		{
			color = Color.white;
		}
		if (base.isActiveAndEnabled)
		{
			background.DOKill(false);
			background.DOColor(color, 0.1f);
			transform.DOKill(false);
			transform.DOScale(flag ? 1.01f : 1f, 0.1f);
		}
	}

	public void Shake()
	{
		if (!IsShaking)
		{
			StartCoroutine(ShakeRoutine());
		}
	}

	[IteratorStateMachine(typeof(_003CShakeRoutine_003Ed__39))]
	private IEnumerator ShakeRoutine()
	{
		_003CShakeRoutine_003Ed__39 obj = new _003CShakeRoutine_003Ed__39(0);
		obj._003C_003E4__this = this;
		return obj;
	}
}
