using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.UI;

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
			//IL_00d1: Expected F4, but got I4
			//IL_00da: Expected F4, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A74DB]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			root.SetActive(visible);
			if (!visible)
			{
				return;
			}
			float num = stat / max;
			if (!(0f > num))
			{
				bool flag = !(num > 1f);
				float num2 = 1f;
				if (!flag)
				{
					num2 = 1f;
					num = 1f;
				}
			}
			else
			{
				float num2 = 0f;
				num = 0f;
			}
			fill.fillAmount = num;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			object arg2 = default;
			string text = $"{arg:0.#}/{arg2}";
			value.text = text;
		}
	}

	[CompilerGenerated]
	private sealed class _003CShakeRoutine_003Ed__39 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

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
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private unsafe bool MoveNext()
		{
			//IL_003b: Expected I4, but got I8
			//IL_0106: Expected I4, but got I8
			//IL_0248: Expected I4, but got Obj
			//IL_011d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0122: Expected F4, but got Unknown
			//IL_00b0: Expected VT, but got F4
			//IL_0227: Expected VT, but got Ref
			//IL_018e: Expected VT, but got Ref
			SaveSlot saveSlot = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					saveSlot.IsShaking = true;
					Transform transform = _003C_003E4__this.transform;
					if ((object)transform != null)
					{
						Vector3 localPosition = transform.localPosition;
						_003CoriginalPosition_003E5__2 = (Vector3)localPosition.x;
						_ = localPosition.z;
						_003CshakeIntensity_003E5__3 = 3f;
						_003CshakeDuration_003E5__4 = 0.3f;
						goto IL_0248;
					}
				}
				goto IL_023a;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				goto IL_0248;
			}
			goto IL_026b;
			IL_026b:
			return false;
			IL_023a:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0248:
			Vector3 vector = default;
			if (_003CshakeDuration_003E5__4 > _003Celapsed_003E5__5)
			{
				float num = _003CshakeIntensity_003E5__3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
				float minInclusive = num ^ 0;
				float num2 = UnityEngine.Random.Range(minInclusive, _003CshakeIntensity_003E5__3);
				if ((object)_003C_003E4__this != null)
				{
					Transform transform2 = _003C_003E4__this.transform;
					if ((object)transform2 != null)
					{
						transform2.localPosition = (Vector3)(&vector);
						float deltaTime = Time.deltaTime;
						float num3 = deltaTime + _003Celapsed_003E5__5;
						_003C_003E2__current = null;
						_003Celapsed_003E5__5 = num3;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)_003C_003E4__this != null)
			{
				Transform transform3 = _003C_003E4__this.transform;
				if ((object)transform3 != null)
				{
					transform3.localPosition = (Vector3)(&vector);
					saveSlot.IsShaking = false;
					goto IL_026b;
				}
			}
			goto IL_023a;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			NotSupportedException ex = new NotSupportedException();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			throw ex;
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

	private bool selected;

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
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			text = $"Save Data{arg}";
		}
		title.text = text;
		Button button = this.button;
		UnityAction call = () =>
		{
			SaveLoadPanel saveLoadPanel = panel;
			int num = index;
			SaveSlot[] slots = saveLoadPanel.slots;
			SaveSlot saveSlot = slots[num];
			if (saveSlot.Available)
			{
				saveLoadPanel.Select(num);
			}
			else
			{
				saveSlot.Shake();
			}
		};
		button.onClick.AddListener(call);
		CanvasGroup component = GetComponent<CanvasGroup>();
		this.canvasGroup = component;
		if (this.canvasGroup == null)
		{
			GameObject gameObject = base.gameObject;
			CanvasGroup canvasGroup = gameObject.AddComponent<CanvasGroup>();
			this.canvasGroup = canvasGroup;
		}
	}

	private unsafe void OnDisable()
	{
		//IL_0061: Expected VT, but got Ref
		hovered = false;
		Transform target = base.transform;
		int num = target.DOKill();
		int num2 = background.DOKill();
		Transform transform = base.transform;
		object obj = default;
		transform.localScale = (Vector3)(&obj);
	}

	public unsafe void Show(PlayerData data, Font font)
	{
		//IL_061f: Expected I4, but got Obj
		//IL_013a: Expected I4, but got Obj
		//IL_014e: Expected Obj, but got I4
		//IL_0124: Expected I4, but got Obj
		//IL_012c: Expected Obj, but got Ref
		//IL_02b9: Expected I4, but got I8
		//IL_0202: Expected I4, but got Obj
		//IL_06ae: Expected Obj, but got I4
		//IL_031a: Expected Obj, but got I4
		//IL_0372: Unknown result type (might be due to invalid IL or missing references)
		//IL_0377: Expected I4, but got Unknown
		//IL_041d: Expected I, but got Obj
		//IL_04b0: Expected I, but got Obj
		//IL_052e: Expected Obj, but got I4
		//IL_0589: Expected Obj, but got I4
		GameObject gameObject = noData;
		bool flag = data == null;
		bool flag2 = !flag;
		HasData = flag2;
		bool flag3 = (object)noData == null;
		Font font2 = font;
		bool flag4 = (byte)(int)data != 0;
		if (!flag3)
		{
			bool flag5 = data == null;
			noData.SetActive(flag5);
			gameObject = info;
			bool flag6 = (object)info == null;
			font2 = null;
			flag4 = flag5;
			if (!flag6)
			{
				flag4 = HasData;
				info.SetActive(HasData);
				bool flag7 = !HasData;
				font2 = null;
				if (!flag7)
				{
					bool flag8 = data == null;
					font2 = null;
					if (flag8)
					{
						goto IL_05c4;
					}
					bool flag9 = DateTime.TryParse(data.lastSaveTime, out var result);
					bool flag10 = !flag9;
					font2 = null;
					gameObject = (GameObject)(object)data.lastSaveTime;
					if (!flag10)
					{
						string text = result.ToString("yyyy-MM-dd HH:mm");
						font2 = null;
						flag4 = (byte)(int)text != 0;
						gameObject = (GameObject)(&result);
						goto IL_062d;
					}
				}
				flag4 = (byte)(int)"" != 0;
				goto IL_062d;
			}
		}
		goto IL_05c4;
		IL_062d:
		if ((object)lastSaveTime != null)
		{
			lastSaveTime.text = (string)flag4;
			if (!HasData)
			{
				return;
			}
			bool flag11 = font != null;
			bool flag12 = !flag11;
			Font font3 = null;
			if (flag12)
			{
				goto IL_0233;
			}
			bool flag13 = (object)chapter == null;
			font2 = null;
			flag4 = false;
			gameObject = (GameObject)(object)chapter;
			if (!flag13)
			{
				chapter.font = font;
				bool flag14 = (object)dateVisit == null;
				font2 = null;
				flag4 = (byte)(int)font != 0;
				gameObject = (GameObject)(object)dateVisit;
				if (!flag14)
				{
					dateVisit.font = font;
					font3 = null;
					goto IL_0233;
				}
			}
		}
		goto IL_05c4;
		IL_034c:
		string text2;
		chapter.text = text2;
		string format = UIText.Get("ui.date.month_day");
		int num = data + 28;
		string text3 = ((int*)num)->ToString();
		string key = "ui.month." + text3;
		string arg = UIText.Get(key);
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj = default;
		string text4 = string.Format(format, arg, obj);
		Text text5 = dateVisit;
		object[] array = new object[1];
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		GameObject gameObject2 = default;
		if ((object)gameObject2 != null)
		{
			nint num2 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v855 @ rdx_v43 (Il2CppClass<System.Object[]>)+40]");
			flag4 = false;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj2 = default;
			bool flag15 = obj2 == null;
			font2 = (Font)obj;
			gameObject = gameObject2;
			if (flag15)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj3 = default;
				throw obj3;
			}
		}
		array[0] = gameObject2;
		string text6 = LockerTexts.Format("lobby.visit", array);
		string text7 = text4 + " · " + text6;
		nint num3 = (nint)text5;
		text5.text = text7;
		int num4 = MassageState.GetAffectionLevel(data.affection);
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg2 = default;
		string text8 = $"Lv.{arg2}";
		affectionLevel.text = text8;
		float sMMax = data.SMMax;
		object obj4 = data.smChoice - 2;
		bool flag16 = obj4 == null;
		bool visible = !flag16;
		sRow.Show(visible, data.s, sMMax);
		float sMMax2 = data.SMMax;
		object obj5 = data.smChoice - 1;
		bool flag17 = obj5 == null;
		bool visible2 = !flag17;
		mRow.Show(visible2, data.m, sMMax2);
		return;
		IL_0233:
		int num5 = data.currentChapter;
		if (data.currentChapter >= 1)
		{
			if (num5 > 3)
			{
				num5 = 3;
			}
		}
		else
		{
			num5 = 1;
		}
		string format2 = UIText.Get("ui.chapter.label");
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg3 = default;
		string text9 = string.Format(format2, arg3);
		string text10 = ChapterTitle.Title(num5, data.smChoice, -1);
		string text11 = text9 + " " + text10;
		string key2;
		object obj6;
		if (data.smChoice != 1)
		{
			bool flag18 = data.smChoice != 2;
			obj6 = 0;
			text2 = text11;
			if (flag18)
			{
				goto IL_034c;
			}
			key2 = "ui.route.m";
		}
		else
		{
			key2 = "ui.route.s";
		}
		string text12 = UIText.Get(key2);
		string text13 = text11 + " · " + text12;
		obj6 = 0;
		text2 = text13;
		goto IL_034c;
		IL_05c4:
		throw new NullReferenceException();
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
			SaveLoadPanel saveLoadPanel = panel;
			if (index == saveLoadPanel.selected)
			{
				saveLoadPanel.OnConfirmClicked();
			}
		}
	}

	private unsafe void UpdateLook()
	{
		//IL_00fd: Expected I, but got Obj
		//IL_0090: Expected VT, but got Ref
		bool flag = hovered && Available;
		if (selected || flag)
		{
		}
		bool flag2 = isActiveAndEnabled;
		Component component = background;
		if (flag2)
		{
			int num = component.DOKill();
			float num2 = default;
			TweenerCore<Color, Color, ColorOptions> tweenerCore = background.DOColor((Color)(&num2), 0.1f);
			Transform target = transform;
			int num3 = target.DOKill();
			Transform target2 = transform;
			bool flag3 = !flag;
			float endValue = 1f;
			if (!flag3)
			{
				endValue = 1.01f;
			}
			TweenerCore<Vector3, Vector3, VectorOptions> tweenerCore2 = target2.DOScale(endValue, 0.1f);
		}
		else
		{
			nint num4 = (nint)component;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v108 @ r8_v1 (Il2CppClass<UnityEngine.Component>)+2A8] (should have been resolved before IL gen)");
		}
	}

	public void Shake()
	{
		if (!IsShaking)
		{
			_003CShakeRoutine_003Ed__39 obj = new _003CShakeRoutine_003Ed__39(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	[IteratorStateMachine(typeof(_003CShakeRoutine_003Ed__39))]
	private IEnumerator ShakeRoutine()
	{
		_003CShakeRoutine_003Ed__39 obj = new _003CShakeRoutine_003Ed__39(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}
}
