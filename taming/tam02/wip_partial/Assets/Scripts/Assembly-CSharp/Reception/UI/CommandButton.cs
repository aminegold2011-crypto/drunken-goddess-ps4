using System;
using Cpp2ILInjected;
using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using Reception.Controllers;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class CommandButton : MonoBehaviour
	{
		[Header("Visual Components")]
		public Image background;

		public Text labelText;

		public Text costText;

		public GameObject arrowIndicator;

		[Header("Selection Style")]
		public Color normalBgColor;

		public Color selectedBgColor;

		[Tooltip("Button content wrapper - only this moves right when selected. No movement if unassigned")]
		public RectTransform contentRoot;

		public float selectedShiftX;

		public float shiftDuration;

		public Action OnClick;

		private RectTransform rt;

		private Vector2 baseAnchoredPos;

		private bool isSelected;

		private Tween shiftTween;

		private Tween colorTween;

		private bool hasAppliedOnce;

		public string LabelKey { get; private set; }

		public int CostSeconds { get; private set; }

		public bool IsContinuous { get; private set; }

		private void Awake()
		{
			RectTransform component = GetComponent<RectTransform>();
			rt = component;
		}

		private void OnEnable()
		{
			RefreshLabels();
			TrySubscribeLanguageEvent();
		}

		private void OnDisable()
		{
			if (LangManager.Instance != null)
			{
				Action value = RefreshLabels;
				LangManager.Instance.OnLanguageChanged -= value;
			}
		}

		private void Start()
		{
			RefreshLabels();
			TrySubscribeLanguageEvent();
		}

		private void TrySubscribeLanguageEvent()
		{
			if (LangManager.Instance != null)
			{
				Action value = RefreshLabels;
				LangManager.Instance.OnLanguageChanged -= value;
				Action value2 = RefreshLabels;
				LangManager.Instance.OnLanguageChanged += value2;
			}
		}

		public void SetData(string labelKey, int costSeconds, bool isContinuous = false)
		{
			LabelKey = labelKey;
			CostSeconds = costSeconds;
			IsContinuous = isContinuous;
			RefreshLabels();
		}

		public void RefreshLabels()
		{
			//IL_009f: Expected I, but got Obj
			//IL_00af: Expected Obj, but got I
			//IL_0277: Expected I, but got Obj
			//IL_08fb: Expected Obj, but got I
			//IL_090b: Expected Obj, but got I
			//IL_0206: Expected I, but got Obj
			//IL_0216: Expected Obj, but got I
			//IL_01b2: Expected I, but got Obj
			//IL_02df: Expected I, but got Obj
			//IL_02ef: Expected Obj, but got I
			//IL_036d: Expected I, but got Obj
			//IL_037d: Expected Obj, but got I
			//IL_0418: Expected I, but got Obj
			//IL_0428: Expected Obj, but got I
			//IL_04c3: Expected I, but got Obj
			//IL_04d3: Expected Obj, but got I
			//IL_055c: Expected I, but got Obj
			//IL_056c: Expected Obj, but got I
			//IL_06fd: Expected I, but got Obj
			//IL_070d: Expected Obj, but got I
			//IL_0690: Expected I, but got Obj
			//IL_06a0: Expected Obj, but got I
			//IL_0756: Expected I, but got Obj
			//IL_0766: Expected Obj, but got I
			//IL_0ab0: Expected I, but got Obj
			//IL_0ad4: Expected VT, but got Obj
			//IL_0840: Expected I, but got Obj
			//IL_0850: Expected Obj, but got I
			Transform transform;
			object obj2;
			if (labelText != null && !string.IsNullOrEmpty(LabelKey))
			{
				string text = LabelKey;
				Text text2 = labelText;
				string text3 = LangManager.T(LabelKey);
				bool flag = (object)labelText == null;
				UnityEngine.Object obj = null;
				obj2 = null;
				if (flag)
				{
					goto IL_08c9;
				}
				nint num = (nint)text2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v262 @ r8_v33 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
				transform = (Transform)0;
				labelText.text = text3;
			}
			if (!(costText != null))
			{
				return;
			}
			string text6;
			Text text7;
			if (!IsContinuous)
			{
				UnityEngine.Object obj;
				string text;
				if (CostSeconds <= 0)
				{
					text = (string)(object)costText;
					bool flag2 = (object)costText == null;
					obj = null;
					obj2 = null;
					if (flag2)
					{
						goto IL_08c9;
					}
					nint num2 = (nint)text;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v467 @ r8_v28 (Il2CppClass<System.String>)+5F0]");
					obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v467 @ r8_v28 (Il2CppClass<System.String>)+5E8] (should have been resolved before IL gen)");
					goto IL_091d;
				}
				string text4 = LangManager.T("ui.seconds_suffix");
				Text text5 = costText;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object obj3 = default;
				text6 = $"{obj3}{text4}";
				bool flag3 = (object)costText == null;
				transform = null;
				obj = (UnityEngine.Object)obj3;
				obj2 = text4;
				text = "{0}{1}";
				if (flag3)
				{
					throw new NullReferenceException();
				}
				nint num3 = (nint)text5;
				int num4 = CostSeconds;
				text7 = costText;
			}
			else
			{
				Text text8 = costText;
				text6 = LangManager.T("ui.cost.continuous");
				bool flag4 = (object)costText == null;
				UnityEngine.Object obj = null;
				obj2 = null;
				string text = "ui.cost.continuous";
				if (flag4)
				{
					goto IL_08c9;
				}
				nint num3 = (nint)text8;
				text7 = costText;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ r8_v25 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
			transform = (Transform)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ r8_v25 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
			obj2 = 0;
			text7.text = text6;
			goto IL_091d;
			IL_0a0d:
			string text9;
			object[] array;
			if (text9 != null)
			{
				nint num5 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1455 @ rdx_v70 (Il2CppClass<System.Object[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag5 = obj5 == null;
				obj2 = null;
				string text10 = text9;
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj6 = default;
					throw obj6;
				}
			}
			array[5] = text9;
			Text text11 = costText;
			nint num6 = (nint)text11;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1469 @ r8_v21 (Il2CppClass<UnityEngine.UI.Text>)+2A0]");
			obj2 = 0;
			float a = text11.color.a;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj7 = default;
			if (obj7 != null)
			{
				nint num7 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1487 @ rdx_v68 (Il2CppClass<System.Object[]>)+40]");
				object obj8 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj9 = default;
				bool flag6 = obj9 == null;
				object obj10 = obj7;
				if (flag6)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj11 = default;
					throw obj11;
				}
			}
			array[6] = obj7;
			Transform transform2 = costText.transform;
			bool flag7 = (object)transform2.GetType() != typeof(RectTransform);
			Transform transform3 = null;
			if (!flag7)
			{
				transform3 = transform2;
			}
			bool flag8 = (object)transform3 == null;
			transform = null;
			nint num8 = (nint)typeof(RectTransform);
			if (!flag8)
			{
				bool flag9 = (object)transform2.GetType() != typeof(RectTransform);
				transform = null;
				if (!flag9)
				{
					transform = transform2;
				}
				Rect rect = ((RectTransform)transform).rect;
				object obj13 = default;
				object obj12 = (Vector2)obj13;
				if (obj12 != null)
				{
					nint num9 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1560 @ rdx_v66 (Il2CppClass<System.Object[]>)+40]");
					object obj14 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj15 = default;
					bool flag10 = obj15 == null;
					float num10 = default;
					a = num10;
					obj2 = null;
					object obj16 = obj12;
					if (flag10)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj17 = default;
						throw obj17;
					}
				}
				array[7] = obj12;
				string message = string.Format("[CostDiag] {0}: text='{1}' active={2}/{3} enabled={4} font={5} alpha={6:F2} rect={7}", array);
				Debug.Log(message);
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			throw new NullReferenceException();
			IL_091d:
			if (CostSeconds <= 0 && !IsContinuous)
			{
				return;
			}
			array = new object[8];
			if (LabelKey != null)
			{
				nint num11 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v761 @ rdx_v82 (Il2CppClass<System.Object[]>)+40]");
				UnityEngine.Object obj = (UnityEngine.Object)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj18 = default;
				bool flag11 = obj18 == null;
				string text = LabelKey;
				if (flag11)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					string text12 = default;
					throw text12;
				}
			}
			array[0] = LabelKey;
			string text13 = costText.text;
			if (text13 != null)
			{
				nint num12 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v928 @ rdx_v80 (Il2CppClass<System.Object[]>)+40]");
				object obj19 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj20 = default;
				bool flag12 = obj20 == null;
				string text14 = text13;
				if (flag12)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj21 = default;
					throw obj21;
				}
			}
			array[1] = text13;
			GameObject gameObject = costText.gameObject;
			bool activeInHierarchy = gameObject.activeInHierarchy;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj22 = default;
			if (obj22 != null)
			{
				nint num13 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1073 @ rdx_v78 (Il2CppClass<System.Object[]>)+40]");
				object obj23 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj24 = default;
				bool flag13 = obj24 == null;
				object obj25 = obj22;
				if (flag13)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj26 = default;
					throw obj26;
				}
			}
			array[2] = obj22;
			GameObject gameObject2 = costText.gameObject;
			bool activeSelf = gameObject2.activeSelf;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj27 = default;
			if (obj27 != null)
			{
				nint num14 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1200 @ rdx_v76 (Il2CppClass<System.Object[]>)+40]");
				object obj28 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj29 = default;
				bool flag14 = obj29 == null;
				object obj30 = obj27;
				if (flag14)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj31 = default;
					throw obj31;
				}
			}
			array[3] = obj27;
			bool flag15 = costText.enabled;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj32 = default;
			if (obj32 != null)
			{
				nint num15 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1387 @ rdx_v74 (Il2CppClass<System.Object[]>)+40]");
				object obj33 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj34 = default;
				bool flag16 = obj34 == null;
				object obj35 = obj32;
				if (flag16)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					string text15 = default;
					throw text15;
				}
			}
			array[4] = obj32;
			Font font = costText.font;
			if (font != null)
			{
				bool flag17 = (object)costText == null;
				UnityEngine.Object obj = null;
				obj2 = null;
				string text = (string)(object)costText;
				if (!flag17)
				{
					Font font2 = costText.font;
					bool flag18 = (object)font2 == null;
					obj = null;
					obj2 = null;
					text = (string)(object)costText;
					if (!flag18)
					{
						string text16 = font2.name;
						text9 = text16;
						goto IL_0a0d;
					}
				}
				goto IL_08c9;
			}
			text9 = "none";
			goto IL_0a0d;
			IL_08c9:
			throw new NullReferenceException();
		}

		public void SetSelected(bool selected)
		{
			bool instant = !hasAppliedOnce;
			hasAppliedOnce = true;
			if (isSelected != selected || !hasAppliedOnce)
			{
				isSelected = selected;
				ApplyVisual(selected, instant);
			}
		}

		private unsafe void ApplyVisual(bool selected, bool instant)
		{
			//IL_00d5: Expected F4, but got I4
			//IL_0227: Expected VT, but got Ref
			//IL_0204: Expected VT, but got Ref
			if (arrowIndicator != null)
			{
				arrowIndicator.SetActive(selected);
			}
			if (contentRoot != null)
			{
				if (shiftTween != null)
				{
					shiftTween.Kill();
				}
				float endValue = ((!selected) ? 0f : selectedShiftX);
				if (!instant)
				{
					DOGetter<float> getter = () =>
					{
						//IL_0014: Expected F4, but got VT
						Vector2 anchoredPosition3 = contentRoot.anchoredPosition;
						return (float)anchoredPosition3;
					};
					DOSetter<float> setter = (float x) =>
					{
						Vector2 anchoredPosition3 = contentRoot.anchoredPosition;
						Vector2 anchoredPosition4 = default;
						contentRoot.anchoredPosition = anchoredPosition4;
					};
					TweenerCore<float, float, FloatOptions> t = DOTween.To(getter, setter, endValue, shiftDuration);
					TweenerCore<float, float, FloatOptions> tweenerCore = t.SetEase(Ease.OutQuad);
					shiftTween = tweenerCore;
				}
				else
				{
					Vector2 anchoredPosition = contentRoot.anchoredPosition;
					Vector2 anchoredPosition2 = default;
					contentRoot.anchoredPosition = anchoredPosition2;
				}
			}
			if (colorTween != null)
			{
				colorTween.Kill();
			}
			if (background != null)
			{
				if (selected)
				{
				}
				object obj = default;
				if (!instant)
				{
					TweenerCore<Color, Color, ColorOptions> tweenerCore2 = background.DOColor((Color)(&obj), shiftDuration);
					colorTween = tweenerCore2;
				}
				else
				{
					background.color = (Color)(&obj);
				}
			}
		}

		public void TriggerClick()
		{
			Action onClick = OnClick;
			if (OnClick != null)
			{
				IntPtr invoke_impl = ((Delegate)onClick).invoke_impl;
				IntPtr method = ((Delegate)onClick).method;
				IntPtr method_code = ((Delegate)onClick).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v12 @ rax_v1 (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		private void OnDestroy()
		{
			if (shiftTween != null)
			{
				shiftTween.Kill();
			}
			if (colorTween != null)
			{
				colorTween.Kill();
			}
		}

		public CommandButton()
		{
			//IL_0012: Expected VT, but got I
			//IL_002f: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DE0]");
			normalBgColor = (Color)0;
			selectedShiftX = 8f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44E00]");
			selectedBgColor = (Color)0;
			shiftDuration = 0.1f;
		}
	}
}
