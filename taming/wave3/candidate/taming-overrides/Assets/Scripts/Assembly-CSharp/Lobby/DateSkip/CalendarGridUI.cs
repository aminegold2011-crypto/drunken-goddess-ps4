using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace Lobby.DateSkip
{
	public class CalendarGridUI : MonoBehaviour
	{
		public struct Style
		{
			public Font font;

			public Sprite arinSprite;

			public Color normalTextColor;

			public Color dimTextColor;

			public Color saturdayTextColor;

			public Color sundayTextColor;

			public Color normalCellColor;

			public Color highlightCellColor;

			public Vector2 cellSize;

			public float cellSpacing;

			public float verticalOffset;

			public float horizontalOffset;

			public bool paper;

			public Color cardColor;

			public Color lineColor;

			public Color bandColor;

			public Color bandTextColor;

			public Sprite cardSprite;

			public Sprite bandSprite;

			public float bandOverhang;
		}

		private const int Columns = 7;

		private const int Rows = 6;

		private const int CellCount = 42;

		private const int CellFontSize = 32;

		private const float DefaultBandHeight = 110f;

		private const float WeekdayRowHeight = 50f;

		private const float HeaderGap = 10f;

		private const float PaperBottomMargin = 24f;

		private const float CardHorizontalPadding = 48f;

		private const float ShadowOffset = -8f;

		private static readonly Color CardShadowColor = new Color(0f, 0f, 0f, 0.35f);

		private RectTransform gridRoot;

		private Text monthLabelText;

		private readonly Image[] cellBackgrounds;

		private readonly Text[] cellTexts;

		private Style style;

		private int language;

		private float gridWidth;

		private int monthStartWeekday;

		private RectTransform panelRoot;

		public Vector2Int[] arinVisits;

		private readonly List<Image> arinMarkers;

		private readonly List<int> arinCellIndices;

		public float CardWidth { get; private set; }

		public void Init(RectTransform parent, Style calendarStyle)
		{
			style = calendarStyle;
			language = PlayerPrefs.GetInt("Language", 1);

			GameObject panelObject = new GameObject("CalendarPanel", typeof(RectTransform));
			RectTransform panelRect = panelObject.GetComponent<RectTransform>();
			panelRect.SetParent(parent, false);
			panelRect.anchorMin = new Vector2(0.5f, 0.5f);
			panelRect.anchorMax = new Vector2(0.5f, 0.5f);
			panelRect.pivot = new Vector2(0.5f, 0.5f);
			panelRect.anchoredPosition = Vector2.zero;
			panelRect.sizeDelta = Vector2.zero;
			panelRoot = panelRect;

			float cellWidth = style.cellSize.x;
			float cellHeight = style.cellSize.y;
			float cellSpacing = style.cellSpacing;

			float gridHeight = cellSpacing * 5f + cellHeight * 6f;
			gridWidth = cellWidth * 7f + cellSpacing * 6f;
			CardWidth = gridWidth;

			bool usePaperCardSprite = style.paper && style.cardSprite != null;
			bool usePaperBandSprite = style.paper && style.bandSprite != null;

			float bandHeight = DefaultBandHeight;
			if (usePaperBandSprite)
			{
				bandHeight = style.bandSprite.rect.height - style.bandOverhang;
			}

			float padding = style.paper ? cellSpacing : 0f;

			float totalHeight = bandHeight + HeaderGap + WeekdayRowHeight + HeaderGap + gridHeight + padding * 2f;
			if (style.paper)
			{
				totalHeight += PaperBottomMargin;
			}

			if (usePaperCardSprite)
			{
				totalHeight = style.cardSprite.rect.height;
			}

			float halfHeight = totalHeight * 0.5f;

			float cardWidth;
			float cardHeight;
			Color cardColor;
			if (usePaperCardSprite)
			{
				Rect cardRect = style.cardSprite.rect;
				CardWidth = cardRect.width;
				cardWidth = cardRect.width;
				cardHeight = cardRect.height;
				cardColor = Color.white;
			}
			else
			{
				CardWidth = gridWidth + CardHorizontalPadding;
				cardWidth = CardWidth;
				cardHeight = totalHeight;
				cardColor = style.cardColor;
			}

			Image card = CreatePanel(panelRoot, "Card", cardWidth, cardHeight, halfHeight, cardColor);
			if (card != null)
			{
				if (usePaperCardSprite)
				{
					card.sprite = style.cardSprite;
				}
				else
				{
					Shadow shadow = card.gameObject.AddComponent<Shadow>();
					if (shadow != null)
					{
						shadow.effectDistance = new Vector2(ShadowOffset, ShadowOffset);
						shadow.effectColor = CardShadowColor;
					}
				}
			}

			float bandTop = halfHeight;
			float bandRectHeight = bandHeight;
			if (!usePaperBandSprite)
			{
				CreatePanel(panelRoot, "MonthBand", cardWidth, bandHeight, bandTop, style.bandColor);
			}
			else
			{
				Rect bandRect = style.bandSprite.rect;
				bandTop = halfHeight + style.bandOverhang;
				bandRectHeight = bandRect.height;
				Image band = CreatePanel(panelRoot, "MonthBand", bandRect.width, bandRect.height, bandTop, Color.white);
				if (band != null)
				{
					band.sprite = style.bandSprite;
				}
			}

			Color monthLabelColor = style.paper ? style.bandTextColor : style.normalTextColor;
			monthLabelText = CreateLabel(panelRoot, "MonthLabel", 50, monthLabelColor);
			if (monthLabelText != null)
			{
				RectTransform labelRect = monthLabelText.rectTransform;
				labelRect.anchorMin = new Vector2(0.5f, 0.5f);
				labelRect.anchorMax = new Vector2(0.5f, 0.5f);
				labelRect.pivot = new Vector2(0.5f, 1f);
				labelRect.anchoredPosition = new Vector2(0f, bandTop);
				labelRect.sizeDelta = new Vector2(gridWidth, bandRectHeight);
			}

			GameObject weekdayObject = new GameObject("WeekdayHeader", typeof(RectTransform));
			RectTransform weekdayRect = weekdayObject.GetComponent<RectTransform>();
			weekdayRect.SetParent(panelRoot, false);
			weekdayRect.anchorMin = new Vector2(0.5f, 0.5f);
			weekdayRect.anchorMax = new Vector2(0.5f, 0.5f);
			weekdayRect.pivot = new Vector2(0.5f, 1f);
			weekdayRect.anchoredPosition = new Vector2(0f, halfHeight - bandHeight - HeaderGap);
			weekdayRect.sizeDelta = new Vector2(gridWidth, WeekdayRowHeight);

			HorizontalLayoutGroup weekdayLayout = weekdayObject.AddComponent<HorizontalLayoutGroup>();
			weekdayLayout.spacing = cellSpacing;
			weekdayLayout.childAlignment = TextAnchor.MiddleCenter;
			weekdayLayout.childControlWidth = true;
			weekdayLayout.childControlHeight = true;
			weekdayLayout.childForceExpandWidth = false;
			weekdayLayout.childForceExpandHeight = false;

			for (int i = 0; i < Columns; i++)
			{
				string weekdayName = "Weekday_" + i;
				Color weekdayColor;
				if (style.paper)
				{
					weekdayColor = style.normalTextColor;
				}
				else
				{
					weekdayColor = style.dimTextColor;
				}
				if (i == 0)
				{
					weekdayColor = style.sundayTextColor;
				}
				else if (i == Columns - 1)
				{
					weekdayColor = style.saturdayTextColor;
				}
				Text weekdayText = CreateLabel(weekdayRect, weekdayName, 28, weekdayColor);
				if (weekdayText != null)
				{
					weekdayText.text = UIText.Get("ui.weekday." + i, language);
					LayoutElement element = weekdayText.gameObject.AddComponent<LayoutElement>();
					if (element != null)
					{
						element.preferredWidth = cellWidth;
						element.preferredHeight = WeekdayRowHeight;
					}
				}
			}

			GameObject gridObject = new GameObject("Grid", typeof(RectTransform));
			RectTransform gridRect = gridObject.GetComponent<RectTransform>();
			gridRoot = gridRect;
			gridRect.SetParent(panelRoot, false);
			gridRect.anchorMin = new Vector2(0.5f, 0.5f);
			gridRect.anchorMax = new Vector2(0.5f, 0.5f);
			gridRect.pivot = new Vector2(0.5f, 1f);
			gridRect.anchoredPosition = new Vector2(0f, halfHeight - bandHeight - HeaderGap - WeekdayRowHeight - HeaderGap);
			gridRect.sizeDelta = new Vector2(gridWidth + padding * 2f, gridHeight + padding * 2f);

			if (style.paper)
			{
				Image gridImage = gridObject.AddComponent<Image>();
				if (gridImage != null)
				{
					gridImage.color = style.lineColor;
				}
			}

			GridLayoutGroup gridLayout = gridObject.AddComponent<GridLayoutGroup>();
			int gridPadding = (int)padding;
			gridLayout.padding = new RectOffset(gridPadding, gridPadding, gridPadding, gridPadding);
			gridLayout.cellSize = style.cellSize;
			gridLayout.spacing = new Vector2(cellSpacing, cellSpacing);
			gridLayout.constraint = GridLayoutGroup.Constraint.FixedColumnCount;
			gridLayout.constraintCount = Columns;
			gridLayout.childAlignment = TextAnchor.UpperCenter;

			for (int i = 0; i < CellCount; i++)
			{
				GameObject cellObject = new GameObject("Cell_" + i, typeof(RectTransform), typeof(Image));
				cellObject.transform.SetParent(gridRoot, false);
				Image cellBackground = cellObject.GetComponent<Image>();
				cellBackground.color = style.normalCellColor;
				cellBackgrounds[i] = cellBackground;

				RectTransform cellRect = cellObject.GetComponent<RectTransform>();
				Text cellText = CreateLabel(cellRect, "Number", CellFontSize, style.normalTextColor);
				if (cellText != null)
				{
					RectTransform cellTextRect = cellText.rectTransform;
					cellTextRect.anchorMin = Vector2.zero;
					cellTextRect.anchorMax = Vector2.one;
					cellTextRect.offsetMin = Vector2.zero;
					cellTextRect.offsetMax = Vector2.zero;
				}
				cellTexts[i] = cellText;
			}
		}

		public void SetArinVisitDays(params Vector2Int[] visits)
		{
			arinVisits = visits;
		}

		private Image GetArinMarker(int n)
		{
			if (arinMarkers.Count <= n)
			{
				GameObject markerObject = new GameObject("ArinMarker", typeof(RectTransform), typeof(Image));
				markerObject.transform.SetParent(panelRoot, false);
				Image markerImage = markerObject.GetComponent<Image>();
				markerImage.sprite = style.arinSprite;
				markerImage.raycastTarget = false;
				markerObject.SetActive(false);
				arinMarkers.Add(markerImage);
			}
			return arinMarkers[n];
		}

		private void SetCellTextCorner(int index, bool corner)
		{
			RectTransform rectTransform = cellTexts[index].rectTransform;
			if (!corner)
			{
				rectTransform.pivot = new Vector2(0.5f, 0.5f);
				rectTransform.anchorMin = Vector2.zero;
				rectTransform.anchorMax = Vector2.one;
				rectTransform.offsetMin = Vector2.zero;
				rectTransform.offsetMax = Vector2.zero;
				cellTexts[index].alignment = TextAnchor.MiddleCenter;
				cellTexts[index].fontSize = CellFontSize;
			}
			else
			{
				rectTransform.anchorMin = new Vector2(0f, 1f);
				rectTransform.anchorMax = new Vector2(0f, 1f);
				rectTransform.pivot = new Vector2(0f, 1f);
				rectTransform.anchoredPosition = new Vector2(4f, -2f);
				rectTransform.sizeDelta = new Vector2(style.cellSize.x, 24f);
				cellTexts[index].alignment = TextAnchor.UpperLeft;
				cellTexts[index].fontSize = 18;
			}
		}

		private void UpdateArinMarkers(int month)
		{
			foreach (int cellIndex in arinCellIndices)
			{
				SetCellTextCorner(cellIndex, false);
			}
			arinCellIndices.Clear();

			foreach (Image marker in arinMarkers)
			{
				if (marker != null)
				{
					marker.gameObject.SetActive(false);
				}
			}

			if (style.arinSprite == null)
			{
				return;
			}

			Vector2Int[] visits = arinVisits;
			int markerIndex = 0;
			for (int i = 0; i < visits.Length; i++)
			{
				Vector2Int visit = visits[i];
				int cellIndex = visit.y + monthStartWeekday - 1;
				if (visit.x != month || cellIndex > 41 || arinCellIndices.Contains(cellIndex))
				{
					continue;
				}

				Image marker = GetArinMarker(markerIndex);
				RectTransform markerRect = marker.rectTransform;
				markerRect.SetParent(cellBackgrounds[cellIndex].transform, false);
				markerRect.SetSiblingIndex(0);
				markerRect.anchorMin = new Vector2(0.5f, 0.5f);
				markerRect.anchorMax = new Vector2(0.5f, 0.5f);
				markerRect.pivot = new Vector2(0.5f, 0.5f);
				markerRect.anchoredPosition = Vector2.zero;
				Rect spriteRect = style.arinSprite.rect;
				markerRect.sizeDelta = new Vector2(spriteRect.width, spriteRect.height);
				marker.gameObject.SetActive(true);
				SetCellTextCorner(cellIndex, true);
				arinCellIndices.Add(cellIndex);
				markerIndex++;
			}
		}

		private Image CreatePanel(RectTransform parent, string name, float width, float height, float topY, Color color)
		{
			GameObject panelObject = new GameObject(name, typeof(RectTransform), typeof(Image));
			RectTransform rectTransform = panelObject.GetComponent<RectTransform>();
			rectTransform.SetParent(parent, false);
			rectTransform.anchorMin = new Vector2(0.5f, 0.5f);
			rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
			rectTransform.pivot = new Vector2(0.5f, 1f);
			rectTransform.anchoredPosition = new Vector2(0f, topY);
			rectTransform.sizeDelta = new Vector2(width, height);
			Image image = panelObject.GetComponent<Image>();
			image.color = color;
			image.raycastTarget = false;
			return image;
		}

		private Text CreateLabel(Transform parent, string name, int fontSize, Color color)
		{
			GameObject labelObject = new GameObject(name, typeof(RectTransform));
			labelObject.transform.SetParent(parent, false);
			Text text = labelObject.AddComponent<Text>();
			if (style.font != null)
			{
				text.font = style.font;
			}
			else
			{
				text.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			}
			text.fontSize = fontSize;
			text.color = color;
			text.alignment = TextAnchor.MiddleCenter;
			text.raycastTarget = false;
			return text;
		}

		private Color GetColumnTextColor(int column, Color defaultColor)
		{
			switch (column)
			{
			case 0:
				return style.sundayTextColor;
			case 6:
				return style.saturdayTextColor;
			default:
				return defaultColor;
			}
		}

		private string GetMonthLabel(int month)
		{
			return UIText.Get("ui.month." + month.ToString(), language);
		}

		public void Populate(int year, int month, int highlightDay)
		{
			monthLabelText.text = GetMonthLabel(month);
			monthStartWeekday = GameCalendar.GetWeekdayIndex(year, month, 1);
			int daysInMonth = GameCalendar.GetDaysInMonth(month);
			int previousMonth = (month == 1) ? 12 : (month - 1);
			int daysInPreviousMonth = GameCalendar.GetDaysInMonth(previousMonth);

			for (int i = 0; i < CellCount; i++)
			{
				bool isCurrentMonth = i >= monthStartWeekday && i < monthStartWeekday + daysInMonth;
				int day;
				if (isCurrentMonth)
				{
					day = i - monthStartWeekday + 1;
				}
				else if (i < monthStartWeekday)
				{
					day = daysInPreviousMonth - monthStartWeekday + 1 + i;
				}
				else
				{
					day = i - (monthStartWeekday + daysInMonth) + 1;
				}

				cellTexts[i].text = day.ToString();
				int column = i % 7;
				Color defaultTextColor = isCurrentMonth ? style.normalTextColor : style.dimTextColor;
				cellTexts[i].color = GetColumnTextColor(column, defaultTextColor);
				cellBackgrounds[i].color = style.normalCellColor;
			}

			UpdateArinMarkers(month);
			HighlightDay(highlightDay);
		}

		public void HighlightDay(int day)
		{
			int index = monthStartWeekday + day - 1;
			if (index > 41)
			{
				return;
			}
			for (int i = 0; i < CellCount; i++)
			{
				cellBackgrounds[i].color = style.normalCellColor;
			}
			cellBackgrounds[index].color = style.highlightCellColor;
		}

		public CalendarGridUI()
		{
			cellBackgrounds = new Image[CellCount];
			cellTexts = new Text[CellCount];
			arinVisits = new Vector2Int[0];
			arinMarkers = new List<Image>();
			arinCellIndices = new List<int>();
		}
	}
}
