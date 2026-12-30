using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class ArinNextPanel : MonoBehaviour
{
	private const int RowCount = 3;

	[Header("Title")]
	[Tooltip("Copy the title look (font size, color, outline/shadow) from this Text, e.g. the gauge label. Empty = defaults below")]
	[SerializeField]
	private Text titleStyleFrom;

	[SerializeField]
	private int titleFontSize = 34;

	[SerializeField]
	private Color titleColor;

	[Header("Rows")]
	[SerializeField]
	private float titleSpacing;

	[SerializeField]
	private float rowSpacing;

	[Tooltip("Row background height. 0 = split the box height between the 3 rows")]
	[SerializeField]
	private float rowHeight;

	[Tooltip("Number badge diameter. 0 = 68% of the row height")]
	[SerializeField]
	private float badgeSize;

	[SerializeField]
	private int rowFontSize;

	[SerializeField]
	private Color rowColor;

	[SerializeField]
	private Color rowTextColor;

	[Tooltip("Number badge color (row 1). Rows 2 and 3 use it faded")]
	[SerializeField]
	private Color badgeColor;

	[Tooltip("Alpha of rows 2 and 3 (row 1 is the very next action)")]
	[Range(0f, 1f)]
	[SerializeField]
	private float laterRowAlpha;

	[Tooltip("Color of the player's pick shown at the right end of each row")]
	[SerializeField]
	private Color pickColor;

	private Text title;

	private readonly List<Text> rowTexts;

	private readonly List<Text> pickTexts;

	private readonly List<Image> rowBackgrounds;

	private readonly List<Image> badges;

	private readonly List<string> keys;

	private readonly List<string> picks;

	private void Awake()
	{
		Build();
		Action value = ApplyTexts;
		LanguageManager.OnLanguageChanged += value;
	}

	private void OnDestroy()
	{
		Action value = ApplyTexts;
		LanguageManager.OnLanguageChanged -= value;
	}

	public void SetActions(IList<string> actionKeys)
	{
		List<string> list = keys;
		int version = list._version + 1;
		list._version = version;
		list._size = 0;
		if (list._size > 0)
		{
			Array.Clear(list._items, 0, list._size);
		}
		if (actionKeys != null)
		{
			((List<object>)(object)keys).AddRange((IEnumerable<object>)actionKeys);
		}
		ApplyTexts();
	}

	public void SetPicks(IList<string> pickKeys)
	{
		List<string> list = picks;
		int version = list._version + 1;
		list._version = version;
		list._size = 0;
		if (list._size > 0)
		{
			Array.Clear(list._items, 0, list._size);
		}
		if (pickKeys != null)
		{
			((List<object>)(object)picks).AddRange((IEnumerable<object>)pickKeys);
		}
		ApplyTexts();
	}

	public unsafe void SetActiveRow(int index)
	{
		//IL_0072: Expected VT, but got Ref
		//IL_009c: Expected VT, but got Ref
		//IL_00e5: Expected VT, but got Ref
		List<Image> list = rowBackgrounds;
		bool flag = index < 0;
		int num = 0;
		if (!flag)
		{
			num = index;
		}
		int num2 = 0;
		object obj = default;
		object obj2 = default;
		for (int num3 = 0; num3 < list._size; num3 = num2)
		{
			if (num2 == num)
			{
			}
			Image image = rowBackgrounds[num2];
			image.color = (Color)(&obj);
			Image image2 = badges[num2];
			image2.color = (Color)(&obj);
			Text text = rowTexts[num2];
			if (num2 == num)
			{
			}
			text.color = (Color)(&obj);
			list = rowBackgrounds;
			num2++;
			obj = obj2;
		}
	}

	private unsafe void Build()
	{
		//IL_0a7a: Expected I, but got Obj
		//IL_0127: Expected VT, but got Ref
		//IL_01ff: Expected I, but got Obj
		//IL_02fe: Expected I, but got Obj
		//IL_0319: Expected I, but got Obj
		//IL_0b27: Expected VT, but got Ref
		//IL_0b35: Unknown result type (might be due to invalid IL or missing references)
		//IL_0b3a: Expected Obj, but got Unknown
		//IL_035b: Expected VT, but got Obj
		//IL_03ee: Expected VT, but got Obj
		//IL_0389: Expected I, but got Obj
		//IL_041c: Expected I, but got Obj
		//IL_042c: Expected Obj, but got I
		//IL_04e7: Expected F4, but got I
		//IL_04f7: Expected F4, but got I
		//IL_0509: Expected VT, but got Ref
		//IL_055a: Expected VT, but got Obj
		//IL_060e: Expected VT, but got Obj
		//IL_0588: Expected I, but got Obj
		//IL_0598: Expected Obj, but got I
		//IL_05c2: Expected VT, but got I4
		//IL_05ca: Expected F4, but got VT
		//IL_063c: Expected I, but got Obj
		//IL_064c: Expected Obj, but got I
		//IL_0676: Expected VT, but got I4
		//IL_067e: Expected F4, but got VT
		//IL_0c3b: Expected VT, but got I4
		//IL_0c43: Expected F4, but got VT
		//IL_0c61: Expected I, but got Obj
		//IL_07f3: Expected VT, but got Ref
		//IL_0841: Expected VT, but got Ref
		//IL_0ca2: Expected VT, but got Ref
		//IL_0983: Expected F4, but got VT
		//IL_09ad: Expected VT, but got Ref
		//IL_09f3: Unknown result type (might be due to invalid IL or missing references)
		//IL_09f8: Expected Obj, but got Unknown
		//IL_0a3d: Expected VT, but got I4
		Transform transform = base.transform;
		bool flag = (object)transform == null;
		Transform transform2 = null;
		if (!flag)
		{
			bool flag2 = (object)transform.GetType() != typeof(RectTransform);
			transform2 = null;
			if (!flag2)
			{
				transform2 = transform;
			}
			if ((object)transform2 == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				nint num = (nint)typeof(RectTransform);
				Transform transform3 = transform;
				goto IL_0b69;
			}
		}
		GameObject gameObject = base.gameObject;
		VerticalLayoutGroup component = gameObject.GetComponent<VerticalLayoutGroup>();
		bool flag3 = component == null;
		bool flag4 = !flag3;
		VerticalLayoutGroup verticalLayoutGroup = component;
		if (!flag4)
		{
			GameObject gameObject2 = base.gameObject;
			VerticalLayoutGroup verticalLayoutGroup2 = gameObject2.AddComponent<VerticalLayoutGroup>();
			verticalLayoutGroup = verticalLayoutGroup2;
		}
		verticalLayoutGroup.childControlWidth = true;
		verticalLayoutGroup.childControlHeight = true;
		verticalLayoutGroup.childForceExpandWidth = true;
		verticalLayoutGroup.childForceExpandHeight = false;
		verticalLayoutGroup.spacing = rowSpacing;
		Color color = default;
		TextAnchor alignment = default;
		Text text = NewText("Title", transform2, titleFontSize, (Color)(&color), alignment);
		title = text;
		if (titleStyleFrom != null)
		{
			CopyStyle(titleStyleFrom, title);
		}
		GameObject gameObject3 = title.gameObject;
		int fontSize = title.fontSize;
		float num2 = (float)fontSize * 1.3f;
		float num3 = num2 + titleSpacing;
		float num4 = num3 - rowSpacing;
		LayoutElement layoutElement = gameObject3.AddComponent<LayoutElement>();
		layoutElement.minHeight = num4;
		nint num5 = (nint)layoutElement;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1562 @ r8_v21 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
		nint num6 = 0;
		layoutElement.preferredHeight = num4;
		int fontSize2 = title.fontSize;
		float num7 = (float)fontSize2 * 1.3f;
		float num8 = num7 + titleSpacing;
		float num9;
		Vector2 vector = default;
		if (rowHeight > 0f)
		{
			num9 = rowHeight;
			float num10 = num4;
		}
		else
		{
			Rect rect = ((RectTransform)transform2).rect;
			float num11 = rowSpacing + rowSpacing;
			float num12 = (float)vector - num8;
			float num13 = num12 - num11;
			num9 = (float)rowFontSize * 1.6f;
			float num10 = num13 / 3f;
			bool flag5 = num9 > num10;
			num6 = unchecked((nint)null);
			if (!flag5)
			{
				num9 = num10;
				num6 = unchecked((nint)null);
			}
		}
		float num14 = badgeSize;
		float num15 = ((!(badgeSize > 0f)) ? (num9 * 0.68f) : badgeSize);
		Transform transform4 = null;
		color = titleColor;
		Color color2 = (Color)(&color);
		object arg = default;
		object obj2 = default;
		object obj4 = default;
		Type type2 = default;
		object obj6 = default;
		Type type4 = default;
		object obj8 = default;
		object obj9 = default;
		float num23 = default;
		int size = default;
		Vector2 vector2 = default;
		int num24 = default;
		Color color3 = default;
		while (true)
		{
			if ((object)transform4 == null)
			{
			}
			object obj = transform4 + 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string text2 = $"Row{arg}";
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			if ((object)typeFromHandle != null)
			{
				nint num16 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1725 @ rdx_v94 (Il2CppClass<System.Type[]>)+40]");
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				bool flag6 = obj2 == null;
				Type[] array2 = null;
				Transform transform3 = (Transform)(object)typeFromHandle;
				if (flag6)
				{
					break;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num17 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1753 @ rdx_v92 (Il2CppClass<System.Type[]>)+40]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				bool flag7 = obj4 == null;
				Type[] array2 = null;
				Type type = typeFromHandle2;
				if (flag7)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					throw type2;
				}
			}
			array[1] = typeFromHandle2;
			GameObject gameObject4 = new GameObject(text2, array);
			Transform transform5 = gameObject4.transform;
			transform5.SetParent(transform2, worldPositionStays: false);
			Image component2 = gameObject4.GetComponent<Image>();
			RoundedSprite.Apply(component2, 12f);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ArinNextPanel)+54]");
			float num18 = 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ArinNextPanel)+58]");
			float num19 = 0f;
			component2.color = (Color)(&color);
			component2.raycastTarget = false;
			rowBackgrounds.Add(component2);
			AddLayoutHeight(gameObject4, num9);
			Type[] array3 = new Type[2];
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			GameObject gameObject5;
			if ((object)typeFromHandle3 != null)
			{
				nint num20 = (nint)array3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1827 @ rdx_v90 (Il2CppClass<System.Type[]>)+40]");
				object obj5 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				bool flag8 = obj6 == null;
				gameObject5 = gameObject4;
				color2 = (Color)0;
				num14 = (float)vector;
				float num10 = num9;
				Type[] array2 = null;
				Type type3 = typeFromHandle3;
				if (flag8)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					throw type4;
				}
			}
			array3[0] = typeFromHandle3;
			Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle4 != null)
			{
				nint num21 = (nint)array3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1855 @ rdx_v88 (Il2CppClass<System.Type[]>)+40]");
				object obj7 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				bool flag9 = obj8 == null;
				gameObject5 = gameObject4;
				color2 = (Color)0;
				num14 = (float)vector;
				float num10 = num9;
				Type[] array2 = null;
				Type type5 = typeFromHandle4;
				if (flag9)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					throw obj9;
				}
			}
			array3[1] = typeFromHandle4;
			GameObject gameObject6 = new GameObject("Badge", array3);
			Transform transform6 = gameObject6.transform;
			bool flag10 = (object)transform6 == null;
			gameObject5 = gameObject4;
			if (!flag10)
			{
				bool flag11 = (object)transform6.GetType() != typeof(RectTransform);
				Transform transform7 = null;
				if (!flag11)
				{
					transform7 = transform6;
				}
				bool flag12 = (object)transform7 == null;
				gameObject5 = gameObject4;
				color2 = (Color)0;
				num14 = (float)vector;
				float num10 = num9;
				Type[] array2 = array3;
				nint num22 = (nint)typeof(RectTransform);
				if (!flag12)
				{
					Transform parent = gameObject4.transform;
					transform7.SetParent(parent, worldPositionStays: false);
					((RectTransform)transform7).anchorMax = vector;
					((RectTransform)transform7).anchorMin = vector;
					((RectTransform)transform7).pivot = vector;
					((RectTransform)transform7).sizeDelta = vector;
					((RectTransform)transform7).anchoredPosition = vector;
					Image component3 = gameObject6.GetComponent<Image>();
					float radius = num15 * 0.5f;
					RoundedSprite.Apply(component3, radius);
					component3.color = (Color)(&num23);
					component3.raycastTarget = false;
					badges.Add(component3);
					badges.Add(null);
					Text text3 = NewText("Number", transform7, size, (Color)(&vector2), alignment);
					text3.fontStyle = FontStyle.Bold;
					string text4 = num24.ToString();
					text3.text = text4;
					RectTransform rectTransform = text3.rectTransform;
					Stretch(rectTransform, 0f, 0f);
					Transform parent2 = gameObject4.transform;
					float num25 = (((object)transform4 != null) ? 0.8f : 1f);
					float num26 = num25;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ArinNextPanel)+6C]");
					num19 = num26 * 0f;
					Text text5 = NewText("Label", parent2, rowFontSize, (Color)(&color3), alignment);
					RectTransform rectTransform2 = text5.rectTransform;
					float num27 = num9 - num15;
					float num28 = num27 * 0.5f;
					float num29 = num28 + 4f;
					float num30 = num29 + num15;
					float left = num30 + 12f;
					Stretch(rectTransform2, left, 12f);
					rowTexts.Add(text5);
					Transform parent3 = gameObject4.transform;
					num14 = (float)pickColor;
					int size2 = rowFontSize - 2;
					Text text6 = NewText("Pick", parent3, size2, (Color)(&color), alignment);
					RectTransform rectTransform3 = text6.rectTransform;
					Stretch(rectTransform3, 12f, 14f);
					pickTexts.Add(text6);
					transform4 = (Transform)(transform4 + 1);
					bool flag13 = (nint)transform4 < 3;
					color3 = rowTextColor;
					object obj10 = obj;
					num18 = 14f;
					gameObject5 = gameObject4;
					color = pickColor;
					color2 = (Color)0;
					num10 = 12f;
					num6 = 0;
					if (!flag13)
					{
						ApplyTexts();
						return;
					}
					continue;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			}
			Transform transform8 = gameObject5.transform;
			throw new NullReferenceException();
		}
		goto IL_0b69;
		IL_0b69:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
		Type type6 = default;
		throw type6;
	}

	private void ApplyTexts()
	{
		if (!(title != null))
		{
			return;
		}
		Font currentFont = LanguageManager.GetCurrentFont();
		if (currentFont != null)
		{
			title.font = currentFont;
			Text[] componentsInChildren = GetComponentsInChildren<Text>(includeInactive: true);
			int num = 0;
			for (int num2 = 0; num2 < componentsInChildren.Length; num2 = num)
			{
				componentsInChildren[num].font = currentFont;
				num++;
			}
		}
		string text = LanguageManager.GetText("sm_arin_next");
		title.text = text;
		List<Text> list = rowTexts;
		int num3 = 0;
		int num4 = 0;
		bool flag;
		do
		{
			Text text2;
			string text4;
			if (num4 < list._size)
			{
				text2 = rowTexts[num3];
				List<string> list2 = keys;
				if (num3 < list2._size)
				{
					string value = list2[num3];
					if (!string.IsNullOrEmpty(value))
					{
						string key = keys[num3];
						string text3 = LanguageManager.GetText(key);
						text4 = text3;
						goto IL_01e8;
					}
				}
				text4 = "—";
				goto IL_01e8;
			}
			List<Text> list3 = pickTexts;
			int i = 0;
			Text text5;
			string text7;
			for (int num5 = 0; num5 < list3._size; text5.text = text7, list3 = pickTexts, i++, num5 = i)
			{
				text5 = pickTexts[i];
				List<string> list4 = picks;
				if (i < list4._size)
				{
					string value2 = list4[i];
					if (!string.IsNullOrEmpty(value2))
					{
						string key2 = picks[i];
						string text6 = LanguageManager.GetText(key2);
						text7 = text6;
						continue;
					}
				}
				text7 = "";
			}
			return;
			IL_01e8:
			text2.text = text4;
			list = rowTexts;
			num3++;
			flag = rowTexts != null;
			num4 = num3;
		}
		while (flag);
		throw new NullReferenceException();
	}

	private unsafe static Text NewText(string name, Transform parent, int size, Color color, TextAnchor alignment)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_0042: Expected VT, but got Obj
		//IL_0075: Expected I, but got Obj
		//IL_0085: Expected Obj, but got I
		//IL_00ae: Expected VT, but got Obj
		//IL_00ff: Expected VT, but got Obj
		//IL_012d: Expected I, but got Obj
		//IL_013d: Expected Obj, but got I
		//IL_01d6: Expected I4, but got Obj
		//IL_01df: Expected VT, but got I4
		//IL_01ef: Expected VT, but got Obj
		//IL_0221: Expected I4, but got Obj
		//IL_022a: Expected VT, but got I4
		//IL_0237: Expected VT, but got Obj
		//IL_028a: Expected VT, but got I4
		//IL_0290: Expected Obj, but got I
		//IL_0298: Expected VT, but got Obj
		//IL_02c0: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		int num = size;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v155 @ rdx_v26 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				num = size;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
				if ((object)typeFromHandle2 != null)
				{
					nint num3 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v318 @ rdx_v24 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					num = size;
					Type type2 = typeFromHandle2;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj4 = default;
						throw obj4;
					}
				}
				if (array.Length > 1)
				{
					array[1] = typeFromHandle2;
					GameObject gameObject = new GameObject(name, array);
					bool flag4 = (object)gameObject == null;
					num = (int)array;
					Color color2 = (Color)0;
					text = name;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						num = (int)array;
						color2 = (Color)0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							transform.SetParent(parent, worldPositionStays: false);
							Text component = gameObject.GetComponent<Text>();
							bool flag6 = (object)component == null;
							num = 0;
							color2 = (Color)0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag6)
							{
								component.fontSize = size;
								object obj5 = default;
								component.color = (Color)(&obj5);
								TextAnchor alignment2 = default;
								component.alignment = alignment2;
								component.horizontalOverflow = HorizontalWrapMode.Overflow;
								component.verticalOverflow = VerticalWrapMode.Overflow;
								component.raycastTarget = false;
								return component;
							}
						}
					}
					goto IL_0306;
				}
			}
			return (Text)(object)new IndexOutOfRangeException();
		}
		goto IL_0306;
		IL_0306:
		throw new NullReferenceException();
	}

	private unsafe static void CopyStyle(Text from, Text to)
	{
		//IL_006a: Expected VT, but got Ref
		//IL_0085: Expected Obj, but got I4
		//IL_009b: Expected Obj, but got I4
		//IL_0112: Expected I, but got Obj
		//IL_011f: Expected I, but got Obj
		//IL_012f: Expected Obj, but got I
		//IL_016b: Expected Obj, but got I
		//IL_01a5: Expected VT, but got Ref
		//IL_01d2: Unknown result type (might be due to invalid IL or missing references)
		//IL_01d7: Expected Obj, but got Unknown
		//IL_01e4: Expected F4, but got VT
		//IL_01ec: Expected F4, but got VT
		int fontSize = from.fontSize;
		to.fontSize = fontSize;
		FontStyle fontStyle = from.fontStyle;
		to.fontStyle = fontStyle;
		Color color = from.color;
		float r = color.r;
		float num = default;
		to.color = (Color)(&num);
		Shadow[] components = from.GetComponents<Shadow>();
		object obj = 0;
		num = color.r;
		object obj2 = 0;
		Type componentType = default;
		Vector2 vector = default;
		while (true)
		{
			if ((nint)obj2 < components.Length)
			{
				Shadow shadow = components[obj];
				GameObject gameObject = to.gameObject;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_vm_object_is_inst\"");
				Component component = gameObject.Internal_AddComponentWithType(componentType);
				nint num2 = (nint)typeof(Shadow);
				nint num3 = (nint)component;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v91 @ rdx_v14 (Il2CppClass<UnityEngine.UI.Shadow>)+130]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v295 @ r8_v11 (Il2CppClass<UnityEngine.Component>)+130]");
				nint num4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v91 @ rdx_v14 (Il2CppClass<UnityEngine.UI.Shadow>)+130]");
				if (num4 < 0)
				{
					break;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v295 @ r8_v11 (Il2CppClass<UnityEngine.Component>)+C8]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v325 @ rax_v23+FFFFFFF8+v311 @ rax_v20*8]");
				if (0 != (nint)typeof(Shadow))
				{
					break;
				}
				((Shadow)component).effectColor = (Color)(&num);
				((Shadow)component).effectDistance = vector;
				((Shadow)component).useGraphicAlpha = shadow.m_UseGraphicAlpha;
				obj++;
				num = (float)shadow.m_EffectColor;
				r = (float)vector;
				obj2 = obj;
				continue;
			}
			return;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		throw new IndexOutOfRangeException();
	}

	private static void AddLayoutHeight(GameObject go, float height)
	{
		//IL_001f: Expected I, but got Obj
		//IL_002f: Expected Obj, but got I
		//IL_0044: Expected I, but got Obj
		//IL_0054: Expected Obj, but got I
		//IL_0064: Expected Obj, but got I
		LayoutElement layoutElement = go.AddComponent<LayoutElement>();
		nint num = (nint)layoutElement;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v69 @ r8_v1 (Il2CppClass<UnityEngine.UI.LayoutElement>)+358]");
		object obj = 0;
		layoutElement.minHeight = height;
		nint num2 = (nint)layoutElement;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ r8_v3 (Il2CppClass<UnityEngine.UI.LayoutElement>)+398]");
		object obj2 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ r8_v3 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
		object obj3 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v78 @ rax_v6 (should have been resolved before IL gen)");
		/*Error: End of method reached without returning.*/;
	}

	private static void Stretch(RectTransform rect, float left, float right)
	{
		Vector2 vector = default;
		rect.anchorMin = vector;
		rect.anchorMax = vector;
		rect.pivot = vector;
		rect.offsetMin = vector;
		rect.offsetMax = vector;
	}

	public ArinNextPanel()
	{
		//IL_00b5: Expected VT, but got I
		//IL_00f2: Expected VT, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		titleColor = (Color)0;
		titleSpacing = 8f;
		rowSpacing = 8f;
		rowFontSize = 24;
		Color color = default;
		rowColor = color;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		rowTextColor = (Color)0;
		laterRowAlpha = 0.55f;
		badgeColor = color;
		pickColor = color;
		List<Text> list = new List<Text>();
		rowTexts = list;
		pickTexts = new List<Text>();
		rowBackgrounds = new List<Image>();
		badges = new List<Image>();
		keys = new List<string>();
		picks = new List<string>();
	}
}
