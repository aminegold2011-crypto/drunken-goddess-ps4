using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.UI;

[RequireComponent(typeof(Button))]
public class ActionEntryButton : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerDownHandler, IPointerUpHandler
{
	[CompilerGenerated]
	private sealed class _003CAnimateMarkerRoutine_003Ed__47 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ActionEntryButton _003C_003E4__this;

		public bool show;

		private float _003CstartAlpha_003E5__2;

		private float _003CtargetAlpha_003E5__3;

		private float _003CstartLabelX_003E5__4;

		private float _003CtargetLabelX_003E5__5;

		private float _003Ctimer_003E5__6;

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
		public _003CAnimateMarkerRoutine_003Ed__47(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			//IL_005e: Expected I4, but got I8
			//IL_01bc: Expected I4, but got I8
			//IL_0435: Expected I4, but got Obj
			//IL_0298: Expected F4, but got I4
			//IL_0125: Expected F4, but got I4
			//IL_0157: Expected F4, but got VT
			ActionEntryButton actionEntryButton = _003C_003E4__this;
			Vector2 anchoredPosition = default;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null && (object)actionEntryButton.markerRect != null)
				{
					actionEntryButton.markerRect.anchoredPosition = anchoredPosition;
					if ((object)actionEntryButton.markerCanvasGroup != null)
					{
						float alpha = actionEntryButton.markerCanvasGroup.alpha;
						bool flag = !show;
						_003CstartAlpha_003E5__2 = alpha;
						float num = (flag ? 0f : 1f);
						_003CtargetAlpha_003E5__3 = num;
						if ((object)actionEntryButton.labelRect != null)
						{
							Vector2 anchoredPosition2 = actionEntryButton.labelRect.anchoredPosition;
							bool flag2 = !show;
							_003CstartLabelX_003E5__4 = (float)anchoredPosition2;
							float num2 = actionEntryButton.labelRestX;
							if (!flag2)
							{
								num2 += actionEntryButton.labelIndentDistance;
							}
							_003CtargetLabelX_003E5__5 = num2;
							_003Ctimer_003E5__6 = 0f;
							goto IL_01db;
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0419;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_01db;
				}
			}
			goto IL_0427;
			IL_0419:
			return false;
			IL_0427:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_01db:
			if (actionEntryButton.markerFadeDuration > _003Ctimer_003E5__6)
			{
				float deltaTime = Time.deltaTime;
				float num3 = (_003Ctimer_003E5__6 = deltaTime + _003Ctimer_003E5__6) / actionEntryButton.markerFadeDuration;
				float num4;
				if (0f > num3)
				{
					num4 = 0f;
				}
				else
				{
					num4 = ((num3 > 1f) ? 1f : num3);
				}
				if ((object)actionEntryButton.markerCanvasGroup != null)
				{
					float num5 = _003CtargetAlpha_003E5__3 - _003CstartAlpha_003E5__2;
					float num6 = num5 * num4;
					float alpha2 = num6 + _003CstartAlpha_003E5__2;
					actionEntryButton.markerCanvasGroup.alpha = alpha2;
					if (0f > num3 || num3 > 1f)
					{
					}
					if ((object)actionEntryButton.labelRect != null)
					{
						Vector2 anchoredPosition3 = actionEntryButton.labelRect.anchoredPosition;
						actionEntryButton.labelRect.anchoredPosition = anchoredPosition;
						_003C_003E4__this.KeepHitAreaInPlace();
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)actionEntryButton.markerCanvasGroup != null)
			{
				actionEntryButton.markerCanvasGroup.alpha = _003CtargetAlpha_003E5__3;
				if ((object)actionEntryButton.labelRect != null)
				{
					Vector2 anchoredPosition4 = actionEntryButton.labelRect.anchoredPosition;
					actionEntryButton.labelRect.anchoredPosition = anchoredPosition;
					_003C_003E4__this.KeepHitAreaInPlace();
					actionEntryButton.markerRoutine = null;
					goto IL_0419;
				}
			}
			goto IL_0427;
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
	private LocalizedText label;

	[SerializeField]
	private MSGInfoController.Direction infoDirection;

	[Header("Hover Marker")]
	[SerializeField]
	private string markerGlyph;

	[SerializeField]
	private float markerWidth;

	[SerializeField]
	private float markerGap;

	[SerializeField]
	private float labelIndentDistance;

	[SerializeField]
	private float markerFadeDuration;

	[SerializeField]
	private Color markerColor;

	private Button button;

	private string actionKey;

	private Action customClick;

	private bool isHovering;

	private Action customPress;

	private Action customRelease;

	private bool isPressed;

	private RectTransform labelRect;

	private float labelRestX;

	private RectTransform markerRect;

	private Text markerText;

	private CanvasGroup markerCanvasGroup;

	private Vector2 markerRestLocalPos;

	private Coroutine markerRoutine;

	private RectTransform hitAreaRect;

	private RectTransform intensityBadge;

	private string badgeForText;

	private string lewdSuffix;

	private string newOfPart;

	private int newNumber;

	private bool IsCustom
	{
		get
		{
			if (customClick != null)
			{
				return true;
			}
			bool flag = (nint)customPress < 0;
			bool flag2 = customPress == null;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			return flag4 & flag3;
		}
	}

	private void Awake()
	{
		Button component = GetComponent<Button>();
		this.button = component;
		Button button = this.button;
		UnityAction call = HandleClick;
		button.m_OnClick.AddListener(call);
		BuildHoverMarker();
	}

	private void OnDisable()
	{
		//IL_006e: Expected Obj, but got I4
		//IL_0094: Expected Obj, but got I4
		if (isHovering && customClick == null && (nint)customPress <= 0)
		{
			bool flag = MSGInfoController.Instance != null;
			bool flag2 = !flag;
			object obj = 0;
			if (!flag2)
			{
				MSGInfoController.Instance.Hide();
				obj = 0;
			}
		}
		bool flag3 = !isPressed;
		isHovering = false;
		if (!flag3)
		{
			Action action = customRelease;
			isPressed = false;
			if (customRelease != null)
			{
				IntPtr invoke_impl = ((Delegate)action).invoke_impl;
				IntPtr method = ((Delegate)action).method;
				IntPtr method_code = ((Delegate)action).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v155 @ rax_v3 (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
	}

	public void Setup(string key, bool unlocked, int level, string newPart = null, int number = 0, bool demoLocked = false)
	{
		//IL_003b: Expected Obj, but got I4
		//IL_0060: Expected Obj, but got I4
		//IL_020e: Expected F4, but got I4
		actionKey = key;
		string text = default;
		newOfPart = text;
		int num = default;
		newNumber = num;
		Text component = label.GetComponent<Text>();
		bool flag = component != null;
		bool flag2 = !flag;
		object obj = 0;
		if (!flag2)
		{
			component.supportRichText = true;
			obj = 0;
		}
		object obj2 = default;
		string text2;
		if (obj2 == null)
		{
			if (MRouteMassage.IsOn)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				text2 = $" <color=#8FB3F0><size=18>Lv.{arg}</size></color>";
			}
			else
			{
				bool flag3 = level < 7;
				text2 = "";
				if (!flag3)
				{
					text2 = " <color=#E8709E>(H)</color>";
				}
			}
		}
		else
		{
			string text3 = LanguageManager.GetText("action_demo_locked");
			text2 = " <color=#E8709E><size=18>" + text3 + "</size></color>";
		}
		lewdSuffix = text2;
		ApplyLabel();
		SetInteractableInstant(unlocked);
		if (!MRouteMassage.IsOn && component != null)
		{
			if (intensityBadge == null)
			{
				Transform parent = label.transform;
				int fontSize = component.fontSize;
				Font font = component.font;
				RectTransform rectTransform = IntensityBadge.Create(parent, fontSize, font);
				intensityBadge = rectTransform;
				Vector2 vector = default;
				intensityBadge.anchorMax = vector;
				intensityBadge.anchorMin = vector;
				intensityBadge.pivot = vector;
			}
			IntensityBadge.Set(intensityBadge, level);
			badgeForText = null;
		}
	}

	private void LateUpdate()
	{
		if (!(intensityBadge != null))
		{
			return;
		}
		GameObject gameObject = intensityBadge.gameObject;
		if (!gameObject.activeSelf)
		{
			return;
		}
		Text component = label.GetComponent<Text>();
		if (component != null)
		{
			string text = component.text;
			if (text != badgeForText)
			{
				string text2 = component.text;
				badgeForText = text2;
				float preferredWidth = component.preferredWidth;
				int fontSize = component.fontSize;
				Vector2 anchoredPosition = default;
				intensityBadge.anchoredPosition = anchoredPosition;
			}
		}
	}

	private void ApplyLabel()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EF4]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		bool flag = newOfPart == null;
		string text = "";
		if (!flag)
		{
			text = " <color=#FFC86B><size=18>NEW</size></color>";
		}
		string newKey = "action_" + actionKey;
		string newSuffix = lewdSuffix + text;
		label.SetKey(newKey, newSuffix);
	}

	private unsafe void SetInteractableInstant(bool interactable)
	{
		//IL_0018: Expected VT, but got Ref
		//IL_0037: Expected VT, but got Ref
		Button component = GetComponent<Button>();
		ColorBlock colorBlock = default;
		component.colors = (ColorBlock)(&colorBlock);
		component.interactable = interactable;
		component.colors = (ColorBlock)(&colorBlock);
	}

	public void SetupCustom(string key, Action onClick, bool interactable, string suffix = null, Action onPress = null, Action onRelease = null)
	{
		actionKey = key;
		customClick = onClick;
		Action action = default;
		customPress = action;
		Action action2 = default;
		customRelease = action2;
		Text component = label.GetComponent<Text>();
		if (component != null)
		{
			component.supportRichText = true;
		}
		string newKey = "action_" + key;
		string text = default;
		bool flag = text == null;
		string newSuffix = "";
		if (!flag)
		{
			newSuffix = text;
		}
		label.SetKey(newKey, newSuffix);
		SetInteractableInstant(interactable);
	}

	private void HandleClick()
	{
		// tam12 IL evidence: RVA 0x2acec (code size 0x9b). customPress != null
		// returns immediately (IL_0018 brtrue IL_005a -> ret); otherwise
		// customClick != null invokes the delegate (IL_005b; Cpp2IL lost the
		// indirect call and trailing ret) and returns; customClick == null
		// falls through to SelectAction(actionKey) (IL_0049).
		if (customPress != null)
		{
			return;
		}
		if (customClick != null)
		{
			customClick();
			return;
		}
		ActionOrderManager.Instance.SelectAction(actionKey);
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EF7]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		Button button = this.button;
		if (((Selectable)button).m_Interactable)
		{
			isHovering = true;
			if (customClick == null && (nint)customPress <= 0 && !actionKey.StartsWith("self_"))
			{
				MSGInfoController.Instance.Show(actionKey, infoDirection);
			}
			if (newOfPart != null)
			{
				MassageStateManager massageStateManager = MassageStateManager.Instance;
				massageStateManager.State.MarkActionSeen(newOfPart, newNumber);
				newOfPart = null;
				ApplyLabel();
			}
			AnimateMarker(show: true);
		}
	}

	public void OnPointerDown(PointerEventData eventData)
	{
		if (customPress != null)
		{
			Button button = this.button;
			if (((Selectable)button).m_Interactable && eventData.button == PointerEventData.InputButton.Left)
			{
				isPressed = true;
				Action action = customPress;
				IntPtr invoke_impl = ((Delegate)action).invoke_impl;
				IntPtr method = ((Delegate)action).method;
				IntPtr method_code = ((Delegate)action).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v104 @ rax_v4 (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
	}

	public void OnPointerUp(PointerEventData eventData)
	{
		if (eventData.button == PointerEventData.InputButton.Left && isPressed)
		{
			isPressed = false;
			Action action = customRelease;
			if (customRelease != null)
			{
				IntPtr invoke_impl = ((Delegate)action).invoke_impl;
				IntPtr method = ((Delegate)action).method;
				IntPtr method_code = ((Delegate)action).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v65 @ rax_v2 (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
	}

	private void Release()
	{
		if (isPressed)
		{
			isPressed = false;
			Action action = customRelease;
			if (customRelease != null)
			{
				IntPtr invoke_impl = ((Delegate)action).invoke_impl;
				IntPtr method = ((Delegate)action).method;
				IntPtr method_code = ((Delegate)action).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v33 @ rax_v1 (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (isHovering)
		{
			isHovering = false;
			if (customClick == null && (nint)customPress <= 0)
			{
				MSGInfoController.Instance.Hide();
			}
			AnimateMarker(show: false);
		}
	}

	private unsafe void BuildHoverMarker()
	{
		//IL_003c: Expected I, but got Obj
		//IL_006d: Expected F4, but got VT
		//IL_010b: Expected I, but got Obj
		//IL_01ca: Expected VT, but got Obj
		//IL_01ea: Expected I, but got Obj
		//IL_017a: Expected I, but got Obj
		//IL_0230: Expected I, but got Obj
		//IL_0269: Expected Obj, but got I
		//IL_02d2: Expected VT, but got Obj
		//IL_0305: Expected I, but got Obj
		//IL_0315: Expected Obj, but got I
		//IL_0346: Expected Obj, but got I
		//IL_03a7: Expected VT, but got Obj
		//IL_03da: Expected I, but got Obj
		//IL_03ea: Expected Obj, but got I
		//IL_041b: Expected Obj, but got I
		//IL_047c: Expected VT, but got Obj
		//IL_04af: Expected I, but got Obj
		//IL_04bf: Expected Obj, but got I
		//IL_04f0: Expected Obj, but got I
		//IL_0572: Expected Obj, but got I4
		//IL_058b: Expected I, but got Obj
		//IL_05e2: Expected Obj, but got I4
		//IL_05f7: Expected I, but got Obj
		//IL_0649: Expected Obj, but got I4
		//IL_067a: Expected I, but got Obj
		//IL_068a: Expected Obj, but got I
		//IL_069a: Expected Obj, but got I
		//IL_06cb: Expected I, but got Obj
		//IL_0712: Invalid comparison between F4 and I
		//IL_0fd4: Expected I, but got Obj
		//IL_0fdc: Expected Obj, but got Ref
		//IL_0739: Expected F4, but got I
		//IL_07d2: Expected I, but got Obj
		//IL_0868: Expected F4, but got I
		//IL_08bf: Expected I, but got Obj
		//IL_0930: Expected VT, but got Ref
		//IL_0969: Expected Obj, but got Ref
		//IL_0981: Expected I, but got VT
		//IL_09bd: Expected Obj, but got Ref
		//IL_09d2: Expected I, but got Obj
		//IL_0a24: Expected Obj, but got Ref
		//IL_0a39: Expected I, but got VT
		//IL_0a72: Unknown result type (might be due to invalid IL or missing references)
		//IL_0a77: Expected VT, but got Unknown
		//IL_0a90: Expected VT, but got F4
		//IL_0ab6: Expected Obj, but got Ref
		//IL_0ac3: Expected I, but got VT
		//IL_0b31: Expected Obj, but got Ref
		//IL_0b46: Expected I, but got Obj
		//IL_0b5c: Expected I, but got Obj
		//IL_0b66: Expected I, but got Obj
		//IL_0b76: Expected Obj, but got I
		//IL_0bab: Expected Obj, but got Ref
		//IL_0bc9: Expected I, but got Obj
		//IL_0be3: Expected Obj, but got I
		//IL_0c0e: Expected Obj, but got Ref
		//IL_0c5f: Expected Obj, but got Ref
		//IL_0cc0: Expected Obj, but got Ref
		//IL_0ce4: Expected I, but got Obj
		//IL_0e64: Expected Obj, but got Ref
		//IL_0e6c: Expected I, but got Obj
		//IL_0d3e: Expected Obj, but got Ref
		//IL_0d48: Expected I, but got Obj
		//IL_0d8c: Expected Obj, but got Ref
		//IL_0d96: Expected I, but got Obj
		//IL_0dee: Expected Obj, but got Ref
		//IL_0df8: Expected I, but got Obj
		Canvas.ForceUpdateCanvases();
		Component component = label;
		Transform transform2;
		Text component2;
		GameObject gameObject;
		float num7 = default;
		Vector2 vector2 = default;
		Camera camera;
		IndexOutOfRangeException ex;
		Vector2 vector;
		Type[] array;
		object obj6;
		nint num;
		if ((object)label != null)
		{
			RectTransform rectTransform = (labelRect = label.GetComponent<RectTransform>());
			bool flag = (object)labelRect == null;
			num = (nint)rectTransform;
			component = labelRect;
			if (!flag)
			{
				Vector2 anchoredPosition = labelRect.anchoredPosition;
				labelRestX = (float)anchoredPosition;
				Transform transform = base.transform;
				bool flag2 = (object)transform == null;
				transform2 = null;
				if (!flag2)
				{
					bool flag3 = (object)transform.GetType() != typeof(RectTransform);
					transform2 = null;
					if (!flag3)
					{
						transform2 = transform;
					}
					bool flag4 = (object)transform2 == null;
					vector = anchoredPosition;
					Vector3[] typeFromHandle = (Vector3[])(object)typeof(RectTransform);
					ex = (IndexOutOfRangeException)(object)transform;
					if (flag4)
					{
						goto IL_0fef;
					}
				}
				component = label;
				bool flag5 = (object)label == null;
				vector = anchoredPosition;
				num = (nint)typeof(RectTransform);
				if (!flag5)
				{
					component2 = label.GetComponent<Text>();
					bool flag6 = component2 != null;
					bool flag7 = !flag6;
					array = null;
					if (!flag7)
					{
						bool flag8 = (object)component2 == null;
						array = null;
						vector = anchoredPosition;
						num = unchecked((nint)null);
						component = component2;
						if (flag8)
						{
							goto IL_0ea8;
						}
						component2.alignment = TextAnchor.MiddleLeft;
						array = null;
					}
					Type[] array2 = new Type[4];
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					bool flag9 = array2 == null;
					vector = anchoredPosition;
					num = unchecked((nint)null);
					component = (Component)(object)typeof(RectTransform);
					if (!flag9)
					{
						bool flag10 = (object)typeFromHandle2 == null;
						Vector3[] typeFromHandle = null;
						if (!flag10)
						{
							nint num2 = (nint)array2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1100 @ rdx_v79 (Il2CppClass<System.Type[]>)+40]");
							num = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj = default;
							bool flag11 = obj == null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1100 @ rdx_v79 (Il2CppClass<System.Type[]>)+40]");
							typeFromHandle = (Vector3[])0;
							vector = anchoredPosition;
							component = (Component)(object)typeFromHandle2;
							if (flag11)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								Type type = default;
								throw type;
							}
						}
						bool flag12 = array2.Length <= 0;
						vector = anchoredPosition;
						if (!flag12)
						{
							array2[0] = typeFromHandle2;
							Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
							bool flag13 = (object)typeFromHandle3 == null;
							typeFromHandle = null;
							if (!flag13)
							{
								nint num3 = (nint)array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1128 @ rdx_v77 (Il2CppClass<System.Type[]>)+40]");
								typeFromHandle = (Vector3[])0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj2 = default;
								bool flag14 = obj2 == null;
								vector = anchoredPosition;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1128 @ rdx_v77 (Il2CppClass<System.Type[]>)+40]");
								Vector3[] array3 = (Vector3[])0;
								Type type2 = typeFromHandle3;
								if (flag14)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									Type type3 = default;
									throw type3;
								}
							}
							bool flag15 = array2.Length <= 1;
							vector = anchoredPosition;
							if (!flag15)
							{
								array2[1] = typeFromHandle3;
								Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
								bool flag16 = (object)typeFromHandle4 == null;
								typeFromHandle = null;
								if (!flag16)
								{
									nint num4 = (nint)array2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1156 @ rdx_v75 (Il2CppClass<System.Type[]>)+40]");
									typeFromHandle = (Vector3[])0;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
									object obj3 = default;
									bool flag17 = obj3 == null;
									vector = anchoredPosition;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1156 @ rdx_v75 (Il2CppClass<System.Type[]>)+40]");
									Vector3[] array4 = (Vector3[])0;
									Type type4 = typeFromHandle4;
									if (flag17)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
										Type type5 = default;
										throw type5;
									}
								}
								bool flag18 = array2.Length <= 2;
								vector = anchoredPosition;
								if (!flag18)
								{
									array2[2] = typeFromHandle4;
									Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
									bool flag19 = (object)typeFromHandle5 == null;
									typeFromHandle = null;
									if (!flag19)
									{
										nint num5 = (nint)array2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1184 @ rdx_v73 (Il2CppClass<System.Type[]>)+40]");
										typeFromHandle = (Vector3[])0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										object obj4 = default;
										bool flag20 = obj4 == null;
										vector = anchoredPosition;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1184 @ rdx_v73 (Il2CppClass<System.Type[]>)+40]");
										Vector3[] array5 = (Vector3[])0;
										Type type6 = typeFromHandle5;
										if (flag20)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											object obj5 = default;
											throw obj5;
										}
									}
									bool flag21 = array2.Length <= 3;
									vector = anchoredPosition;
									if (!flag21)
									{
										array2[3] = typeFromHandle5;
										gameObject = new GameObject("HoverMarker", array2);
										bool flag22 = (object)gameObject == null;
										obj6 = 0;
										array = array2;
										vector = anchoredPosition;
										num = unchecked((nint)"HoverMarker");
										component = (Component)(object)gameObject;
										if (!flag22)
										{
											RectTransform component3 = gameObject.GetComponent<RectTransform>();
											markerRect = component3;
											Transform transform3 = gameObject.transform;
											bool flag23 = (object)transform3 == null;
											obj6 = 0;
											array = array2;
											vector = anchoredPosition;
											num = unchecked((nint)null);
											component = (Component)(object)gameObject;
											if (!flag23)
											{
												transform3.SetParent(transform2, worldPositionStays: false);
												LayoutElement component4 = gameObject.GetComponent<LayoutElement>();
												bool flag24 = (object)component4 == null;
												obj6 = 0;
												array = null;
												vector = anchoredPosition;
												num = 0;
												component = (Component)(object)gameObject;
												if (!flag24)
												{
													nint num6 = (nint)component4;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1208 @ r8_v12 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
													obj6 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1208 @ r8_v12 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300]");
													array = (Type[])0;
													component4.ignoreLayout = true;
													bool flag25 = (object)labelRect == null;
													vector = anchoredPosition;
													num = (nint)labelRect;
													component = component4;
													if (!flag25)
													{
														Rect rect = labelRect.rect;
														float height = rect.m_Height;
														float height2 = rect.m_Height;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44A6C]");
														if (height2 < 0f)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44A6C]");
															height = 0f;
														}
														bool flag26 = (object)markerRect == null;
														array = null;
														vector = anchoredPosition;
														num = (nint)labelRect;
														component = (Component)(&num7);
														if (!flag26)
														{
															markerRect.sizeDelta = vector2;
															Vector3[] array6 = new Vector3[4];
															bool flag27 = (object)labelRect == null;
															array = null;
															vector = anchoredPosition;
															num = 4;
															component = labelRect;
															if (!flag27)
															{
																labelRect.GetWorldCorners(array6);
																bool flag28 = array6 == null;
																array = null;
																vector = anchoredPosition;
																num = (nint)array6;
																component = labelRect;
																if (!flag28)
																{
																	bool flag29 = array6.Length <= 0;
																	array = null;
																	vector = anchoredPosition;
																	typeFromHandle = array6;
																	if (!flag29)
																	{
																		bool flag30 = array6.Length <= 1;
																		array = null;
																		vector = anchoredPosition;
																		typeFromHandle = array6;
																		if (!flag30)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v216 @ rax_v54 (UnityEngine.Vector3[])+20]");
																			height = 0f;
																			Canvas componentInParent = GetComponentInParent<Canvas>();
																			if (componentInParent != null)
																			{
																				bool flag31 = (object)componentInParent == null;
																				array = null;
																				vector = vector2;
																				num = unchecked((nint)null);
																				component = componentInParent;
																				if (flag31)
																				{
																					goto IL_0ea8;
																				}
																				if (componentInParent.renderMode != RenderMode.ScreenSpaceOverlay)
																				{
																					Camera worldCamera = componentInParent.worldCamera;
																					camera = worldCamera;
																					goto IL_0923;
																				}
																			}
																			camera = null;
																			goto IL_0923;
																		}
																	}
																	goto IL_0f3f;
																}
															}
														}
													}
												}
											}
										}
										goto IL_0ea8;
									}
								}
							}
						}
						goto IL_0f3f;
					}
				}
			}
		}
		goto IL_0ea8;
		IL_0ea8:
		throw new NullReferenceException();
		IL_0f3f:
		ex = new IndexOutOfRangeException();
		goto IL_0fef;
		IL_0fef:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		return;
		IL_0923:
		Vector2 vector3 = RectTransformUtility.WorldToScreenPoint(camera, (Vector3)(&num7));
		bool flag32 = RectTransformUtility.ScreenPointToLocalPointInRectangle((RectTransform)transform2, vector3, camera, out var localPoint);
		bool flag33 = (object)transform2 == null;
		obj6 = (object)(&localPoint);
		array = (Type[])(object)camera;
		vector = vector2;
		num = (nint)vector3;
		component = transform2;
		object obj8 = default;
		object obj7;
		if (!flag33)
		{
			Vector2 pivot = ((RectTransform)transform2).pivot;
			bool flag34 = (object)markerRect == null;
			obj6 = (object)(&localPoint);
			array = (Type[])(object)camera;
			vector = vector2;
			num = unchecked((nint)null);
			component = transform2;
			if (!flag34)
			{
				markerRect.anchorMax = pivot;
				markerRect.anchorMin = pivot;
				bool flag35 = (object)markerRect == null;
				obj6 = (object)(&localPoint);
				array = null;
				vector = vector2;
				num = (nint)pivot;
				component = markerRect;
				if (!flag35)
				{
					markerRect.pivot = vector2;
					float num8 = markerGap;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
					vector = (Vector2)(num8 ^ 0);
					float height = (float)localPoint + (float)vector;
					markerRestLocalPos = (Vector2)height;
					bool flag36 = (object)markerRect == null;
					obj7 = obj8;
					obj6 = (object)(&localPoint);
					array = null;
					num = (nint)vector2;
					component = markerRect;
					if (!flag36)
					{
						markerRect.anchoredPosition = vector2;
						Text text = (markerText = gameObject.GetComponent<Text>());
						component = markerText;
						bool flag37 = (object)markerText == null;
						obj7 = obj8;
						obj6 = (object)(&localPoint);
						array = null;
						vector = vector2;
						num = (nint)text;
						if (!flag37)
						{
							nint num9 = (nint)component;
							num = (nint)markerGlyph;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1361 @ r8_v24 (Il2CppClass<UnityEngine.Component>)+5F0]");
							array = (Type[])0;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1361 @ r8_v24 (Il2CppClass<UnityEngine.Component>)+5E8] (should have been resolved before IL gen)");
							component = markerText;
							bool flag38 = (object)markerText == null;
							obj7 = obj8;
							obj6 = (object)(&localPoint);
							vector = vector2;
							if (!flag38)
							{
								nint num10 = (nint)component;
								vector = (Vector2)markerColor;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1363 @ r8_v26 (Il2CppClass<UnityEngine.Component>)+2B0]");
								array = (Type[])0;
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1363 @ r8_v26 (Il2CppClass<UnityEngine.Component>)+2A8] (should have been resolved before IL gen)");
								bool flag39 = (object)markerText == null;
								obj7 = obj8;
								obj6 = (object)(&localPoint);
								Vector2 vector4 = default;
								num = (nint)(&vector4);
								component = markerText;
								if (!flag39)
								{
									markerText.fontStyle = FontStyle.Bold;
									bool flag40 = (object)markerText == null;
									obj7 = obj8;
									obj6 = (object)(&localPoint);
									array = null;
									num = 1;
									component = markerText;
									if (!flag40)
									{
										markerText.alignment = TextAnchor.MiddleCenter;
										component = markerText;
										bool flag41 = (object)markerText == null;
										obj7 = obj8;
										obj6 = (object)(&localPoint);
										array = null;
										num = 4;
										if (!flag41)
										{
											nint num11 = (nint)component;
											Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1365 @ r8_v30 (Il2CppClass<UnityEngine.Component>)+2C8] (should have been resolved before IL gen)");
											bool flag42 = component2 != null;
											bool flag43 = !flag42;
											array = null;
											if (flag43)
											{
												goto IL_0e27;
											}
											bool flag44 = (object)component2 == null;
											obj7 = obj8;
											obj6 = (object)(&localPoint);
											array = null;
											num = unchecked((nint)null);
											component = component2;
											if (!flag44)
											{
												Font font = component2.font;
												bool flag45 = (object)markerText == null;
												obj7 = obj8;
												obj6 = (object)(&localPoint);
												array = null;
												num = unchecked((nint)null);
												component = component2;
												if (!flag45)
												{
													markerText.font = font;
													int fontSize = component2.fontSize;
													bool flag46 = (object)markerText == null;
													obj7 = obj8;
													obj6 = (object)(&localPoint);
													array = null;
													num = unchecked((nint)null);
													component = component2;
													if (!flag46)
													{
														markerText.fontSize = fontSize;
														array = null;
														goto IL_0e27;
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_0ea8;
		IL_0e27:
		CanvasGroup canvasGroup = (markerCanvasGroup = gameObject.GetComponent<CanvasGroup>());
		bool flag47 = (object)markerCanvasGroup == null;
		obj7 = obj8;
		obj6 = (object)(&localPoint);
		num = (nint)canvasGroup;
		component = markerCanvasGroup;
		if (!flag47)
		{
			markerCanvasGroup.alpha = 0f;
			BuildHitArea((RectTransform)transform2, component2);
			return;
		}
		goto IL_0ea8;
	}

	private unsafe void BuildHitArea(RectTransform ownerRect, Text labelText)
	{
		//IL_009a: Expected VT, but got Obj
		//IL_0068: Expected I, but got Obj
		//IL_0078: Expected Obj, but got I
		//IL_0153: Expected VT, but got Obj
		//IL_00f3: Expected I, but got Obj
		//IL_0103: Expected Obj, but got I
		//IL_01e1: Expected VT, but got Obj
		//IL_0181: Expected I, but got Obj
		//IL_0191: Expected Obj, but got I
		//IL_028c: Expected I, but got Obj
		//IL_020f: Expected I, but got Obj
		//IL_021f: Expected Obj, but got I
		//IL_02e5: Expected I, but got Obj
		//IL_04f7: Expected I, but got Obj
		//IL_0517: Expected Obj, but got I
		//IL_052d: Expected I, but got Obj
		//IL_0535: Expected Obj, but got I
		//IL_0556: Expected I, but got Obj
		//IL_0576: Expected Obj, but got I
		//IL_0594: Expected I, but got Obj
		//IL_059c: Expected Obj, but got I
		//IL_05bd: Expected I, but got Obj
		//IL_05dd: Expected Obj, but got I
		//IL_05fb: Expected I, but got Obj
		//IL_0603: Expected Obj, but got I
		//IL_03b8: Expected I, but got Obj
		//IL_03be: Expected Obj, but got I
		//IL_03e1: Expected I, but got Obj
		//IL_0401: Expected Obj, but got I
		//IL_0439: Expected Obj, but got I
		//IL_045c: Expected VT, but got Ref
		bool flag = labelText != null;
		bool flag2 = !flag;
		Type[] array = null;
		UnityEngine.Object obj;
		UnityEngine.Object obj2;
		if (!flag2)
		{
			bool flag3 = (object)labelText == null;
			obj = null;
			array = null;
			obj2 = labelText;
			if (flag3)
			{
				goto IL_045d;
			}
			nint num = (nint)labelText;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v104 @ r8_v18 (Il2CppClass<UnityEngine.UI.Text>)+2D0]");
			array = (Type[])0;
			labelText.raycastTarget = false;
		}
		Type[] array2 = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag4 = array2 == null;
		obj = null;
		obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
		if (!flag4)
		{
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v359 @ rdx_v39 (Il2CppClass<System.Type[]>)+40]");
				obj = (UnityEngine.Object)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag5 = obj3 == null;
				obj2 = (UnityEngine.Object)(object)typeFromHandle;
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array2[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num3 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v587 @ rdx_v37 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag6 = obj5 == null;
				Type type2 = typeFromHandle2;
				if (flag6)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array2[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
			if ((object)typeFromHandle3 != null)
			{
				nint num4 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v615 @ rdx_v35 (Il2CppClass<System.Type[]>)+40]");
				object obj6 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj7 = default;
				bool flag7 = obj7 == null;
				Type type4 = typeFromHandle3;
				if (flag7)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj8 = default;
					throw obj8;
				}
			}
			array2[2] = typeFromHandle3;
			GameObject gameObject = new GameObject("HitArea", array2);
			bool flag8 = (object)gameObject == null;
			nint num5 = unchecked((nint)null);
			obj = (UnityEngine.Object)(object)"HitArea";
			array = array2;
			obj2 = gameObject;
			if (!flag8)
			{
				RectTransform rectTransform = (hitAreaRect = gameObject.GetComponent<RectTransform>());
				bool flag9 = (object)hitAreaRect == null;
				num5 = unchecked((nint)null);
				obj = rectTransform;
				array = array2;
				obj2 = hitAreaRect;
				if (!flag9)
				{
					hitAreaRect.SetParent(ownerRect, worldPositionStays: false);
					obj2 = hitAreaRect;
					nint num6 = (nint)typeof(Vector2);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v169 @ rax_v33 (Il2CppClass<UnityEngine.Vector2>)+B8]");
					nint num7 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v153 @ rdx_v24 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
					object obj9 = 0;
					bool flag10 = (object)hitAreaRect == null;
					num5 = unchecked((nint)null);
					obj = (UnityEngine.Object)num7;
					array = null;
					if (!flag10)
					{
						Vector2 vector = default;
						hitAreaRect.anchorMin = vector;
						obj2 = hitAreaRect;
						nint num8 = (nint)typeof(Vector2);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v170 @ rax_v36 (Il2CppClass<UnityEngine.Vector2>)+B8]");
						nint num9 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rdx_v26 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
						obj9 = 0;
						bool flag11 = (object)hitAreaRect == null;
						Vector2 vector2 = vector;
						num5 = unchecked((nint)null);
						obj = (UnityEngine.Object)num9;
						array = null;
						if (!flag11)
						{
							hitAreaRect.anchorMax = vector;
							obj2 = hitAreaRect;
							nint num10 = (nint)typeof(Vector2);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v171 @ rax_v39 (Il2CppClass<UnityEngine.Vector2>)+B8]");
							nint num11 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v155 @ rdx_v28 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
							obj9 = 0;
							bool flag12 = (object)hitAreaRect == null;
							vector2 = vector;
							num5 = unchecked((nint)null);
							obj = (UnityEngine.Object)num11;
							array = null;
							if (!flag12)
							{
								hitAreaRect.offsetMax = vector;
								hitAreaRect.offsetMin = vector;
								LayoutElement component = gameObject.GetComponent<LayoutElement>();
								bool flag13 = (object)component == null;
								vector2 = vector;
								num5 = unchecked((nint)null);
								obj = (UnityEngine.Object)0;
								array = null;
								obj2 = gameObject;
								if (!flag13)
								{
									nint num12 = (nint)component;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v699 @ r8_v13 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
									num5 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v699 @ r8_v13 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300]");
									array = (Type[])0;
									component.ignoreLayout = true;
									Image component2 = gameObject.GetComponent<Image>();
									bool flag14 = (object)component2 == null;
									vector2 = vector;
									obj = (UnityEngine.Object)0;
									obj2 = gameObject;
									if (!flag14)
									{
										object obj10 = default;
										component2.color = (Color)(&obj10);
										return;
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_045d;
		IL_045d:
		throw new NullReferenceException();
	}

	private void KeepHitAreaInPlace()
	{
		if (!(hitAreaRect != null))
		{
			return;
		}
		Transform transform = base.transform;
		bool flag = (object)transform == null;
		UnityEngine.Object obj = null;
		if (!flag)
		{
			bool flag2 = (object)transform.GetType() != typeof(RectTransform);
			obj = null;
			if (!flag2)
			{
				obj = transform;
			}
			if ((object)obj == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				throw new NullReferenceException();
			}
		}
		if (labelRect == obj)
		{
			Vector2 anchoredPosition = labelRect.anchoredPosition;
		}
		Vector2 anchoredPosition2 = default;
		hitAreaRect.anchoredPosition = anchoredPosition2;
	}

	private void AnimateMarker(bool show)
	{
		if (markerRoutine != null)
		{
			StopCoroutine(markerRoutine);
		}
		_003CAnimateMarkerRoutine_003Ed__47 obj = new _003CAnimateMarkerRoutine_003Ed__47(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.show = show;
		Coroutine coroutine = StartCoroutine(obj);
		markerRoutine = coroutine;
	}

	[IteratorStateMachine(typeof(_003CAnimateMarkerRoutine_003Ed__47))]
	private IEnumerator AnimateMarkerRoutine(bool show)
	{
		_003CAnimateMarkerRoutine_003Ed__47 obj = new _003CAnimateMarkerRoutine_003Ed__47(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.show = show;
		return obj;
	}

	public ActionEntryButton()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EFC]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		infoDirection = MSGInfoController.Direction.Right;
		markerGlyph = ">";
		markerWidth = 14f;
		markerGap = 4f;
		labelIndentDistance = 16f;
		markerFadeDuration = 0.12f;
		Color color = default;
		markerColor = color;
		lewdSuffix = "";
		base._002Ector();
	}
}
