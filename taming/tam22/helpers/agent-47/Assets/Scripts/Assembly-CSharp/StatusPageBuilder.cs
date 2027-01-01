using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

// StatusPageBuilder reconstructed from the recovered Taming Assembly-CSharp.dll
// (DLL sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9,
// ILSpy 11.3.0.10298 decompilation and method IL dumps).
//
// Method table (RVA / lifted code size):
//   Build             0x25bd8 / 3047
//   CreateStack       0x267cc /  671
//   CreateScrollView  0x26a78 / 3649
//   AddRow            0x278c8 /  233
//   CreateText        0x279c0 /  378
//   AddVerticalStack  0x27b48 /  193
//   NewUiObject       0x27c18 /  497
//   .cctor            0x27e18 /   57
//
// Reconstructed directly from the lifted IL structure (null guards, call order,
// field accesses, literals) for Build, CreateStack, CreateScrollView, CreateText,
// AddVerticalStack, NewUiObject and the shape of AddRow.
//
// HYPOTHESIS notes (operands the lifter dropped or blocks it did not lift):
//   HYPOTHESIS 1 - .cctor: the three Color constants were loaded from dropped
//      static field operands (same unresolved address repeated for all three
//      because the lifter flattened the Color struct stores). Values are inferred
//      from the field names and matching colors elsewhere in this assembly:
//      ScrollbarColor = translucent white, DividerColor = translucent white
//      (matches ActionListPanel.dividerColor = 1,1,1,0.35), MarkerColor =
//      #E0538E (matches Hstatus2Manager.FetishTitleColor, the entry title pink).
//   IL-confirmed note - Build: left/top are derived from the label template
//      RectTransform: left = anchoredPosition.x - pivot.x * sizeDelta.x;
//      top = (1 - pivot.y) * sizeDelta.y + anchoredPosition.y.
//   HYPOTHESIS 2 - CreateStack / CreateScrollView geometry: the lifter replaced
//      every Vector2 operand with one uninitialised local (zero) and dropped the
//      contentWidth / scrollbarInset loads. RectTransform layout below is a
//      top-left anchored model: the generated object is placed at anchoredPosition
//      (left, top) with anchorMin=anchorMax=pivot=(0,1), which reproduces the
//      Build formula. Scroll root size = (contentWidth + (scrollbarOutsideContent
//      ? ScrollbarGap + ScrollbarWidth : 0), viewportHeight); viewport =
//      contentWidth x viewportHeight; scrollbar sits outside at x = contentWidth +
//      ScrollbarGap or inside right-aligned with anchoredPosition.x =
//      -scrollbarInset. Rows stretch across the viewport top (anchorMin (0,1),
//      anchorMax (1,1), pivot (0.5,1)) with zero sizeDelta so ContentSizeFitter
//      grows it downward. Sliding Area stretches (0,0)-(1,1) with zero offsets;
//      Handle keeps default anchors with zero sizeDelta/anchoredPosition (Scrollbar
//      drives its anchors in UpdateVisuals, matching the surviving two stores on
//      the handle rect). CreateStack sizeDelta is reconstructed as
//      (contentWidth, 0).
//   HYPOTHESIS 3 - colors inside CreateScrollView: the transparent Viewport Image
//      and the quarter-alpha Scrollbar track tint are inferred; the original
//      static color load ([181F44C80]) was lost. Handle Image uses ScrollbarColor.
//   HYPOTHESIS 4 - AddRow: the lifter could not resolve the indirect jump over
//      StatusRowStyle (0..7), so only the prologue survived: NewUiObject("Row",
//      parent, layer), a new RectOffset(0, 0, top, bottom) and a switch on
//      row.style. top = Mathf.RoundToInt(row.topGap), bottom = 0. The eight case
//      bodies below are HYPOTHESIS, inferred from StatusRow's fields,
//      StatusPageOptions, the surviving constants (DividerThickness, MarkerSize,
//      MarkerGap, MarkerTopOffset, EntryTitleGap) and the rows produced by
//      Hstatus1Manager / Hstatus2Manager (Header labels with topGap 14, Entry
//      title + value, Columns with labelWidth/cells/cellWidths/cellsAreHeadings,
//      Divider rows):
//        Inline / InlineTop: horizontal label (labelColumnWidth) + value, top
//          vs middle alignment.
//        Stacked: label above value, full contentWidth.
//        Header: bold label at labelFontSize, topGap padding.
//        Body: body paragraph at valueFontSize in the label field.
//        Divider: DividerThickness-high Image in DividerColor.
//        Entry: title + EntryTitleGap + description, indented for a MarkerSize
//          MarkerColor square offset downward by MarkerTopOffset and gapped by
//          MarkerGap.
//        Columns: label cell (row.labelWidth, fallback labelColumnWidth) followed
//          by cells at row.cellWidths; cellsAreHeadings renders them bold at
//          labelFontSize.

public static class StatusPageBuilder
{
	private const float ScrollbarWidth = 8f;

	private const float ScrollbarGap = 6f;

	// HYPOTHESIS: color values reconstructed from lost static operands (.cctor).
	private static readonly Color ScrollbarColor = new Color(1f, 1f, 1f, 0.5f);

	private const float DividerThickness = 4f;

	private static readonly Color DividerColor = new Color(1f, 1f, 1f, 0.35f);

	private static readonly Color MarkerColor = new Color(0.8784314f, 0.3254902f, 0.5568628f, 1f);

	private const float MarkerSize = 10f;

	private const float MarkerGap = 8f;

	private const float MarkerTopOffset = 10f;

	private const float EntryTitleGap = 6f;

	public static GameObject Build(GameObject group, List<StatusRow> rows, StatusPageOptions options)
	{
		if (group == null)
		{
			return null;
		}
		Transform groupTransform = group.transform;
		if (options == null || groupTransform == null)
		{
			return null;
		}
		Transform labelTemplate = groupTransform.Find(options.labelTemplateName);
		Transform valueRoot = group.transform;
		if (valueRoot == null)
		{
			return null;
		}
		Transform valueTemplate = valueRoot.Find(options.valueTemplateName);
		if (labelTemplate == null || valueTemplate == null)
		{
			Debug.LogError("[StatusPage] '" + group.name + "' has no '" + options.labelTemplateName + "' / '" + options.valueTemplateName + "' objects not found.");
			return null;
		}
		Transform titleRoot = group.transform;
		if (titleRoot == null)
		{
			return null;
		}
		foreach (Transform child in titleRoot)
		{
			if (child != null && child.name == options.titleName)
			{
				GameObject titleObject = child.gameObject;
				if (titleObject != null)
				{
					titleObject.SetActive(false);
				}
			}
		}
		RectTransform labelRect = labelTemplate as RectTransform;
		if (labelRect == null)
		{
			return null;
		}
		float left = labelRect.anchoredPosition.x - labelRect.pivot.x * labelRect.sizeDelta.x;
		float top = (1f - labelRect.pivot.y) * labelRect.sizeDelta.y + labelRect.anchoredPosition.y;
		Transform rowParent;
		GameObject result = ((options.viewportHeight > 0f) ? CreateScrollView(group, left, top, options, out rowParent) : CreateStack(group, left, top, options, out rowParent));
		if (rows != null)
		{
			foreach (StatusRow row in rows)
			{
				AddRow(rowParent, row, labelTemplate, valueTemplate, options, group.layer);
			}
		}
		return result;
	}

	private static GameObject CreateStack(GameObject group, float left, float top, StatusPageOptions o, out Transform rowParent)
	{
		rowParent = null;
		if (group == null)
		{
			return null;
		}
		Transform groupTransform = group.transform;
		int layer = group.layer;
		GameObject rowsObject = NewUiObject("Rows", groupTransform, layer);
		if (rowsObject == null)
		{
			return null;
		}
		RectTransform rowsRect = rowsObject.transform as RectTransform;
		if (rowsRect == null)
		{
			return null;
		}
		rowsRect.anchorMax = new Vector2(0f, 1f);
		rowsRect.anchorMin = new Vector2(0f, 1f);
		rowsRect.pivot = new Vector2(0f, 1f);
		rowsRect.anchoredPosition = new Vector2(left, top);
		if (o == null)
		{
			return null;
		}
		// HYPOTHESIS: sizeDelta operands lost in the lift; width from options, height grown by the fitter.
		rowsRect.sizeDelta = new Vector2(o.contentWidth, 0f);
		AddVerticalStack(rowsObject, o.rowSpacing);
		ContentSizeFitter fitter = rowsObject.AddComponent<ContentSizeFitter>();
		if (fitter == null)
		{
			return null;
		}
		fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
		rowParent = rowsObject.transform;
		return rowsObject;
	}

	private static GameObject CreateScrollView(GameObject group, float left, float top, StatusPageOptions o, out Transform rowParent)
	{
		rowParent = null;
		if (group == null)
		{
			return null;
		}
		Transform groupTransform = group.transform;
		int layer = group.layer;
		GameObject scrollObject = NewUiObject("Scroll", groupTransform, layer);
		if (scrollObject == null)
		{
			return null;
		}
		RectTransform scrollRect = scrollObject.transform as RectTransform;
		if (scrollRect == null)
		{
			return null;
		}
		// HYPOTHESIS: all RectTransform geometry operands were lost in the lift; top-left anchored layout.
		scrollRect.anchorMax = new Vector2(0f, 1f);
		scrollRect.anchorMin = new Vector2(0f, 1f);
		scrollRect.pivot = new Vector2(0f, 1f);
		scrollRect.anchoredPosition = new Vector2(left, top);
		if (o == null)
		{
			return null;
		}
		float rootWidth = o.contentWidth + (o.scrollbarOutsideContent ? (ScrollbarGap + ScrollbarWidth) : 0f);
		scrollRect.sizeDelta = new Vector2(rootWidth, o.viewportHeight);

		GameObject viewportObject = NewUiObject("Viewport", scrollObject.transform, group.layer);
		if (viewportObject == null)
		{
			return null;
		}
		RectTransform viewportRect = viewportObject.transform as RectTransform;
		if (viewportRect == null)
		{
			return null;
		}
		viewportRect.anchorMin = new Vector2(0f, 1f);
		viewportRect.anchorMax = new Vector2(0f, 1f);
		viewportRect.pivot = new Vector2(0f, 1f);
		viewportRect.anchoredPosition = new Vector2(0f, 0f);
		viewportRect.sizeDelta = new Vector2(o.contentWidth, o.viewportHeight);
		viewportObject.AddComponent<RectMask2D>();
		Image viewportImage = viewportObject.AddComponent<Image>();
		if (viewportImage == null)
		{
			return null;
		}
		viewportImage.color = new Color(0f, 0f, 0f, 0f);

		GameObject rowsObject = NewUiObject("Rows", viewportObject.transform, group.layer);
		if (rowsObject == null)
		{
			return null;
		}
		RectTransform rowsRect = rowsObject.transform as RectTransform;
		if (rowsRect == null)
		{
			return null;
		}
		rowsRect.anchorMin = new Vector2(0f, 1f);
		rowsRect.anchorMax = new Vector2(1f, 1f);
		rowsRect.pivot = new Vector2(0.5f, 1f);
		rowsRect.anchoredPosition = new Vector2(0f, 0f);
		rowsRect.sizeDelta = new Vector2(0f, 0f);
		AddVerticalStack(rowsObject, o.rowSpacing);
		ContentSizeFitter rowsFitter = rowsObject.AddComponent<ContentSizeFitter>();
		if (rowsFitter == null)
		{
			return null;
		}
		rowsFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

		GameObject scrollbarObject = NewUiObject("Scrollbar", scrollObject.transform, group.layer);
		if (scrollbarObject == null)
		{
			return null;
		}
		RectTransform scrollbarRect = scrollbarObject.transform as RectTransform;
		if (scrollbarRect == null)
		{
			return null;
		}
		if (o.scrollbarOutsideContent)
		{
			scrollbarRect.anchorMin = new Vector2(0f, 1f);
			scrollbarRect.anchorMax = new Vector2(0f, 1f);
			scrollbarRect.pivot = new Vector2(0f, 1f);
			scrollbarRect.anchoredPosition = new Vector2(o.contentWidth + ScrollbarGap, 0f);
		}
		else
		{
			scrollbarRect.anchorMin = new Vector2(1f, 1f);
			scrollbarRect.anchorMax = new Vector2(1f, 1f);
			scrollbarRect.pivot = new Vector2(1f, 1f);
			scrollbarRect.anchoredPosition = new Vector2(0f - o.scrollbarInset, 0f);
		}
		scrollbarRect.sizeDelta = new Vector2(ScrollbarWidth, o.viewportHeight);
		Image scrollbarImage = scrollbarObject.AddComponent<Image>();
		if (scrollbarImage == null)
		{
			return null;
		}
		// HYPOTHESIS: original static color operand [181F44C80] lost; translucent tint of ScrollbarColor.
		scrollbarImage.color = new Color(ScrollbarColor.r, ScrollbarColor.g, ScrollbarColor.b, ScrollbarColor.a * 0.25f);

		GameObject slidingObject = NewUiObject("Sliding Area", scrollbarObject.transform, group.layer);
		if (slidingObject == null)
		{
			return null;
		}
		RectTransform slidingRect = slidingObject.transform as RectTransform;
		if (slidingRect == null)
		{
			return null;
		}
		slidingRect.anchorMin = new Vector2(0f, 0f);
		slidingRect.anchorMax = new Vector2(1f, 1f);
		slidingRect.offsetMin = new Vector2(0f, 0f);
		slidingRect.offsetMax = new Vector2(0f, 0f);

		GameObject handleObject = NewUiObject("Handle", slidingObject.transform, group.layer);
		if (handleObject == null)
		{
			return null;
		}
		RectTransform handleRect = handleObject.transform as RectTransform;
		if (handleRect == null)
		{
			return null;
		}
		handleRect.sizeDelta = new Vector2(0f, 0f);
		handleRect.anchoredPosition = new Vector2(0f, 0f);
		Image handleImage = handleObject.AddComponent<Image>();
		if (handleImage == null)
		{
			return null;
		}
		handleImage.color = ScrollbarColor;

		Scrollbar scrollbar = scrollbarObject.AddComponent<Scrollbar>();
		if (scrollbar == null)
		{
			return null;
		}
		scrollbar.direction = Scrollbar.Direction.BottomToTop;
		scrollbar.handleRect = handleRect;
		scrollbar.targetGraphic = handleImage;
		scrollbar.transition = Selectable.Transition.None;

		ScrollRect scroll = scrollObject.AddComponent<ScrollRect>();
		if (scroll == null)
		{
			return null;
		}
		scroll.viewport = viewportRect;
		scroll.content = rowsRect;
		scroll.horizontal = false;
		scroll.movementType = ScrollRect.MovementType.Clamped;
		scroll.scrollSensitivity = 30f;
		scroll.verticalScrollbar = scrollbar;
		scroll.verticalScrollbarVisibility = ScrollRect.ScrollbarVisibility.AutoHide;
		rowParent = rowsObject.transform;
		return scrollObject;
	}

	private static void AddRow(Transform parent, StatusRow row, Transform labelTemplate, Transform valueTemplate, StatusPageOptions o, int layer)
	{
		if (parent == null || o == null)
		{
			return;
		}
		GameObject rowObject = NewUiObject("Row", parent, layer);
		if (rowObject == null)
		{
			return;
		}
		RectOffset padding = new RectOffset(0, 0, Mathf.RoundToInt(row.topGap), 0);
		float contentWidth = o.contentWidth;
		// HYPOTHESIS: the 8-way switch body was dropped by the lifter; cases reconstructed from
		// StatusRow/StatusPageOptions fields, the surviving constants and the row builders.
		switch (row.style)
		{
		case StatusRowStyle.Inline:
		case StatusRowStyle.InlineTop:
		{
			HorizontalLayoutGroup group = rowObject.AddComponent<HorizontalLayoutGroup>();
			if (group != null)
			{
				group.padding = padding;
				group.spacing = 0f;
				group.childAlignment = ((row.style == StatusRowStyle.InlineTop) ? TextAnchor.UpperLeft : TextAnchor.MiddleLeft);
				group.childControlWidth = true;
				group.childControlHeight = true;
				group.childForceExpandWidth = false;
				group.childForceExpandHeight = false;
			}
			float labelWidth = Mathf.Max(0f, o.labelColumnWidth);
			float valueWidth = Mathf.Max(0f, contentWidth - labelWidth);
			CreateText(labelTemplate, rowObject.transform, "Label", row.label ?? string.Empty, labelWidth, 0f, o.labelFontSize);
			CreateText(valueTemplate, rowObject.transform, "Value", row.value ?? string.Empty, valueWidth, 0f, o.valueFontSize);
			break;
		}
		case StatusRowStyle.Stacked:
		{
			VerticalLayoutGroup group = AddVerticalStack(rowObject, 0f);
			if (group != null)
			{
				group.padding = padding;
			}
			CreateText(labelTemplate, rowObject.transform, "Label", row.label ?? string.Empty, contentWidth, 0f, o.labelFontSize);
			CreateText(valueTemplate, rowObject.transform, "Value", row.value ?? string.Empty, contentWidth, 0f, o.valueFontSize);
			break;
		}
		case StatusRowStyle.Header:
		{
			VerticalLayoutGroup group = AddVerticalStack(rowObject, 0f);
			if (group != null)
			{
				group.padding = padding;
			}
			Text header = CreateText(labelTemplate, rowObject.transform, "Label", row.label ?? string.Empty, contentWidth, 0f, o.labelFontSize);
			if (header != null)
			{
				header.fontStyle = FontStyle.Bold;
			}
			break;
		}
		case StatusRowStyle.Body:
		{
			VerticalLayoutGroup group = AddVerticalStack(rowObject, 0f);
			if (group != null)
			{
				group.padding = padding;
			}
			string body = row.label ?? row.value ?? string.Empty;
			CreateText(labelTemplate, rowObject.transform, "Body", body, contentWidth, 0f, o.valueFontSize);
			break;
		}
		case StatusRowStyle.Divider:
		{
			LayoutElement layout = rowObject.AddComponent<LayoutElement>();
			if (layout != null)
			{
				layout.minHeight = DividerThickness;
				layout.preferredHeight = DividerThickness;
				layout.flexibleWidth = 1f;
			}
			Image divider = rowObject.AddComponent<Image>();
			if (divider != null)
			{
				divider.color = DividerColor;
			}
			break;
		}
		case StatusRowStyle.Entry:
		{
			VerticalLayoutGroup group = AddVerticalStack(rowObject, EntryTitleGap);
			int indent = Mathf.RoundToInt(MarkerSize + MarkerGap);
			padding.left = indent;
			if (group != null)
			{
				group.padding = padding;
			}
			float textWidth = Mathf.Max(0f, contentWidth - indent);
			CreateText(labelTemplate, rowObject.transform, "Label", row.label ?? string.Empty, textWidth, 0f, o.labelFontSize);
			if (!string.IsNullOrEmpty(row.value))
			{
				CreateText(valueTemplate, rowObject.transform, "Value", row.value, textWidth, 0f, o.valueFontSize);
			}
			GameObject markerObject = NewUiObject("Marker", rowObject.transform, layer);
			if (markerObject != null)
			{
				LayoutElement markerLayout = markerObject.AddComponent<LayoutElement>();
				if (markerLayout != null)
				{
					markerLayout.ignoreLayout = true;
				}
				RectTransform markerRect = markerObject.transform as RectTransform;
				if (markerRect != null)
				{
					markerRect.anchorMin = new Vector2(0f, 1f);
					markerRect.anchorMax = new Vector2(0f, 1f);
					markerRect.pivot = new Vector2(0f, 1f);
					markerRect.anchoredPosition = new Vector2(0f, 0f - MarkerTopOffset);
					markerRect.sizeDelta = new Vector2(MarkerSize, MarkerSize);
				}
				Image markerImage = markerObject.AddComponent<Image>();
				if (markerImage != null)
				{
					markerImage.color = MarkerColor;
				}
			}
			break;
		}
		case StatusRowStyle.Columns:
		{
			HorizontalLayoutGroup group = rowObject.AddComponent<HorizontalLayoutGroup>();
			if (group != null)
			{
				group.padding = padding;
				group.spacing = 0f;
				group.childAlignment = TextAnchor.MiddleLeft;
				group.childControlWidth = true;
				group.childControlHeight = true;
				group.childForceExpandWidth = false;
				group.childForceExpandHeight = false;
			}
			float labelWidth = ((row.labelWidth > 0f) ? row.labelWidth : o.labelColumnWidth);
			Text label = CreateText(labelTemplate, rowObject.transform, "Label", row.label ?? string.Empty, labelWidth, 0f, o.labelFontSize);
			if (label != null && row.cellsAreHeadings)
			{
				label.fontStyle = FontStyle.Bold;
			}
			if (row.cells != null && row.cellWidths != null)
			{
				int count = Mathf.Min(row.cells.Length, row.cellWidths.Length);
				int cellFontSize = (row.cellsAreHeadings ? o.labelFontSize : o.valueFontSize);
				for (int i = 0; i < count; i++)
				{
					float cellWidth = Mathf.Max(0f, row.cellWidths[i]);
					Text cell = CreateText(valueTemplate, rowObject.transform, "Cell" + i, row.cells[i] ?? string.Empty, cellWidth, 0f, cellFontSize);
					if (cell != null && row.cellsAreHeadings)
					{
						cell.fontStyle = FontStyle.Bold;
					}
				}
			}
			break;
		}
		}
	}

	private static Text CreateText(Transform template, Transform parent, string objectName, string content, float fixedWidth, float flexibleWidth, int fontSize)
	{
		if (template == null)
		{
			return null;
		}
		GameObject templateObject = template.gameObject;
		if (templateObject == null)
		{
			return null;
		}
		GameObject gameObject = UnityEngine.Object.Instantiate(templateObject, parent, false);
		if (gameObject == null)
		{
			return null;
		}
		gameObject.name = objectName;
		gameObject.SetActive(true);
		Text component = gameObject.GetComponent<Text>();
		if (component == null)
		{
			return null;
		}
		component.text = content;
		if (fontSize > 0)
		{
			component.fontSize = fontSize;
		}
		LayoutElement layout = gameObject.AddComponent<LayoutElement>();
		if (layout == null)
		{
			return null;
		}
		if (fixedWidth > 0f)
		{
			layout.minWidth = fixedWidth;
			layout.preferredWidth = fixedWidth;
		}
		layout.flexibleWidth = flexibleWidth;
		return component;
	}

	private static VerticalLayoutGroup AddVerticalStack(GameObject go, float spacing)
	{
		if (go == null)
		{
			return null;
		}
		VerticalLayoutGroup group = go.AddComponent<VerticalLayoutGroup>();
		if (group == null)
		{
			return null;
		}
		group.spacing = spacing;
		group.childAlignment = TextAnchor.UpperLeft;
		group.childControlWidth = true;
		group.childControlHeight = true;
		group.childForceExpandWidth = true;
		group.childForceExpandHeight = false;
		return group;
	}

	private static GameObject NewUiObject(string name, Transform parent, int layer)
	{
		GameObject gameObject = new GameObject(name, new Type[1] { typeof(RectTransform) });
		if (gameObject == null)
		{
			return null;
		}
		gameObject.layer = layer;
		Transform transform = gameObject.transform;
		if (transform == null)
		{
			return null;
		}
		transform.SetParent(parent, false);
		return gameObject;
	}
}
