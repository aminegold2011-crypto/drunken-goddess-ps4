using System;
using System.Collections.Generic;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class MeasureDetailPage : MonoBehaviour
	{
		private enum Part
		{
			BreastLeft = 0,
			BreastRight = 1,
			Pussy = 2,
			Anal = 3
		}

		private class Marker
		{
			public RectTransform root;

			public Image ring;

			public Image dot;
		}

		public enum Shape
		{
			Circle = 0,
			Ring = 1,
			Triangle = 2
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass75_0
		{
			public Part part;

			public MeasureDetailPage _003C_003E4__this;

			internal void _003CBind_003Eb__2()
			{
				_003C_003E4__this._hover = part;
			}

			internal void _003CBind_003Eb__3()
			{
				if (_003C_003E4__this._hover.HasValue && _003C_003E4__this._hover.Value == part)
				{
					_003C_003E4__this._hover = null;
				}
			}

			internal void _003CBind_003Eb__4()
			{
				MeasureDetailPage measureDetailPage = _003C_003E4__this;
				measureDetailPage._part = part;
				float unscaledTime = Time.unscaledTime;
				measureDetailPage._popTime = unscaledTime;
				float unscaledTime2 = Time.unscaledTime;
				measureDetailPage._swapTime = unscaledTime2;
				measureDetailPage.Refresh();
			}
		}

		[Header("Pictures")]
		public Sprite popupUpper;

		public Sprite popupLower;

		public Sprite zoomBreastLeft;

		public Sprite zoomBreastRight;

		public Sprite zoomPussy;

		public Sprite zoomAnal;

		public Sprite photoLarge;

		public Sprite table;

		public Sprite circle;

		public Sprite ring;

		public Sprite triangle;

		public const string LayoutName = "Detail";

		private const float W = 1197f;

		private const float H = 972f;

		private static readonly Color Navy;

		private static readonly Color Pink;

		private static readonly Color Cream;

		private static readonly Color RingPink;

		private const float RingSize = 1.5f;

		private static readonly Part[][] Pages;

		private static readonly string[] PartIds;

		private static readonly string[] PartKeys;

		private static readonly Vector2[] DefaultSpots;

		private static readonly string[] BreastRows;

		private static readonly string[] PussyRows;

		private static readonly string[] AnalRows;

		private MeasureDatabasePage _list;

		private RectTransform _root;

		private Font _font;

		private int _page;

		private Part _part;

		private Part? _hover;

		private float _popTime = -1f;

		private float _swapTime = -1f;

		private Image _popupUpper;

		private Image _popupLower;

		private Image _zoom;

		private Image _pagePrev;

		private Image _pageNext;

		private AnalPulse _analPulse;

		private RectTransform _lineDiag;

		private RectTransform _lineFlat;

		private Text _fileName;

		private Text _name;

		private Text _age;

		private Text _partName;

		private Text _pageText;

		private readonly Text[] _head;

		private readonly Text[,] _cells;

		private readonly Dictionary<Text, float> _baseX;

		private readonly Marker[] _markers;

		private static string[] Rows(Part p)
		{
			return p switch
			{
				Part.Pussy => PussyRows, 
				Part.Anal => AnalRows, 
				_ => BreastRows, 
			};
		}

		private static float Value(Part part, int row, bool now, out string unit)
		{
			unit = "mm";
			switch (part)
			{
				case Part.BreastLeft:
					return Breast(MeasureBody.BreastLeftFirst[row], row, now);
				case Part.BreastRight:
					return Breast(MeasureBody.BreastRightFirst[row], row, now);
				case Part.Pussy:
				{
					if (row >= 2)
					{
						unit = "cm";
					}
					PlayerData p = ((DataManager.instance != null) ? DataManager.instance.nowPlayer : null);
					switch (row)
					{
						case 0:
							return now ? MeasureBody.VaginaEntrance(p) : 9f;
						case 1:
							return now ? MeasureBody.VaginaInner(p) : 18f;
						case 2:
							return now ? MeasureBody.DepthNormal(p) : 7f;
						default:
							return now ? MeasureBody.DepthAroused(p) : 10.5f;
					}
				}
				case Part.Anal:
				{
					if (!now)
					{
						return 24f;
					}
					PlayerData p2 = ((DataManager.instance != null) ? DataManager.instance.nowPlayer : null);
					return MeasureBody.AnalDiameter(p2);
				}
				default:
					return 0f;
			}
		}

		private static float Breast(float first, int row, bool now)
		{
			float num = first;
			if (now && EroUnlocks.MeasureSnapshot(out var _, out var _, out var boobs, out var nipples))
			{
				int nippleMasturbations = 0;
				if (DataManager.instance != null)
				{
					PlayerData nowPlayer = DataManager.instance.nowPlayer;
					if (nowPlayer != null)
					{
						nippleMasturbations = nowPlayer.measureUpperNippleMasturbation;
					}
				}
				num += MeasureBody.BreastGain(row, boobs, nipples, nippleMasturbations);
			}
			return num;
		}

		private static string WithSize(Part part, int row, float value, string text)
		{
			string text2;
			if (part == Part.Pussy && row <= 1)
			{
				float num;
				if (row != 0)
				{
					if (23f > value)
					{
						goto IL_00c2;
					}
					if (26f > value)
					{
						goto IL_00f0;
					}
					num = 29f;
				}
				else
				{
					if (14f > value)
					{
						goto IL_00c2;
					}
					if (18f > value)
					{
						goto IL_00f0;
					}
					num = 22f;
				}
				bool flag = !(num > value);
				text2 = "XL";
				if (!flag)
				{
					text2 = "L";
				}
				goto IL_018c;
			}
			return text;
			IL_00c2:
			text2 = "S";
			goto IL_018c;
			IL_018c:
			return text + " (" + text2 + ")";
			IL_00f0:
			text2 = "M";
			goto IL_018c;
		}

		private static bool PageOpen(int page)
		{
			bool flag = page != 0;
			string id = "measure_lower";
			if (!flag)
			{
				id = "measure_upper";
			}
			return EroUnlocks.IsUnlocked(id);
		}

		public void Open(int page)
		{
			if (_root == null)
			{
				MeasureDatabasePage component = GetComponent<MeasureDatabasePage>();
				_list = component;
				Transform transform = base.transform;
				Transform transform2 = transform.Find("Detail");
				if (transform2 == null)
				{
					Font font = ((!(DataManager.instance != null)) ? null : DataManager.instance.GetCurrentFont());
					RectTransform rectTransform = CreateLayout(font);
				}
				Bind();
			}
			if (_root != null)
			{
				GameObject gameObject = _root.gameObject;
				gameObject.SetActive(value: true);
				SetPage(page);
			}
		}

		private void Setup()
		{
			MeasureDatabasePage component = GetComponent<MeasureDatabasePage>();
			_list = component;
			Transform transform = base.transform;
			Transform transform2 = transform.Find("Detail");
			if (transform2 == null)
			{
				Font font = ((!(DataManager.instance != null)) ? null : DataManager.instance.GetCurrentFont());
				RectTransform rectTransform = CreateLayout(font);
			}
			Bind();
		}

		private void SetPage(int page)
		{
			Part[][] pages = Pages;
			int num2;
			if (page >= 0)
			{
				int num = pages.Length - 1;
				bool flag = page <= num;
				num2 = page;
				if (!flag)
				{
					num2 = num;
				}
			}
			else
			{
				num2 = 0;
			}
			_page = num2;
			Part[][] pages2 = Pages;
			Part[] array = pages2[num2];
			_part = array[0];
			float unscaledTime = Time.unscaledTime;
			_popTime = unscaledTime;
			float unscaledTime2 = Time.unscaledTime;
			_swapTime = unscaledTime2;
			Refresh();
		}

		private void SetPart(Part part)
		{
			_part = part;
			float unscaledTime = Time.unscaledTime;
			_popTime = unscaledTime;
			float unscaledTime2 = Time.unscaledTime;
			_swapTime = unscaledTime2;
			Refresh();
		}

		private void Back()
		{
			if (_root != null)
			{
				GameObject gameObject = _root.gameObject;
				gameObject.SetActive(value: false);
			}
			if (_list != null)
			{
				_list.ShowList();
			}
		}

		private void Update()
		{
			if (!(_root != null))
			{
				return;
			}
			GameObject gameObject = _root.gameObject;
			if (!gameObject.activeInHierarchy)
			{
				return;
			}
			Vector2 dir;
			int fallback;
			if (Input.GetKeyDown(KeyCode.RightArrow))
			{
				dir = Vector2.right;
				fallback = 1;
			}
			else if (Input.GetKeyDown(KeyCode.LeftArrow))
			{
				dir = Vector2.left;
				fallback = -1;
			}
			else if (Input.GetKeyDown(KeyCode.UpArrow))
			{
				dir = Vector2.up;
				fallback = -1;
			}
			else if (Input.GetKeyDown(KeyCode.DownArrow))
			{
				dir = Vector2.down;
				fallback = 1;
			}
			else
			{
				Animate();
				return;
			}
			Step(dir, fallback);
			Animate();
		}

		private void Step(Vector2 dir, int fallback)
		{
			Part[] array = Pages[_page];
			Marker[] markers = _markers;
			Marker marker = markers[(int)_part];
			Part? best = null;
			float bestDist = float.MaxValue;
			for (int i = 0; i < array.Length; i++)
			{
				Part candidate = array[i];
				if (candidate == _part)
				{
					continue;
				}
				Marker other = markers[(int)candidate];
				if (other == null || marker == null)
				{
					continue;
				}
				Vector3 vector = Local(other.root.position);
				Vector3 vector2 = Local(marker.root.position);
				float dx = vector.x - vector2.x;
				float dy = vector.y - vector2.y;
				float dot = dx * dir.x + dy * dir.y;
				float cone = Mathf.Abs(dy * dir.x) + Mathf.Abs(dx * dir.y);
				if (cone < dot)
				{
					float dist = dx * dx + dy * dy;
					if (bestDist > dist)
					{
						bestDist = dist;
						best = candidate;
					}
				}
			}
			if (!best.HasValue)
			{
				int num = Array.IndexOf(array, _part);
				int num2 = (num + array.Length + fallback) % array.Length;
				best = array[num2];
			}
			Part value = best.Value;
			if (value != _part)
			{
				_part = value;
				_popTime = Time.unscaledTime;
				_swapTime = Time.unscaledTime;
				Refresh();
			}
		}

		private void Animate()
		{
			float unscaledTime = Time.unscaledTime;
			for (int i = 0; i < _markers.Length; i++)
			{
				Marker marker = _markers[i];
				if (marker == null)
				{
					continue;
				}
				bool selected = i == (int)_part;
				if (marker.ring != null)
				{
					marker.ring.enabled = !selected;
					bool hovered = _hover.HasValue && (int)_hover.Value == i;
					// Cpp2IL lost the oscillating phase result (decompiler issue:
					// unresolved ping-pong helper @1803B1560); Mathf.PingPong with
					// the observed 3x speed and 0.5 scale/half-offset matches the
					// surviving IL.
					float pulse = Mathf.PingPong(unscaledTime * 3f + (float)i, 1f);
					float phase = pulse * 0.5f + 0.5f;
					float scale = hovered ? 1.35f : 1f + phase * 0.18f;
					marker.ring.rectTransform.localScale = new Vector3(1.5f * scale, 1.5f * scale, 1f);
					marker.ring.color = WithAlpha(RingPink, phase);
				}
				if (marker.dot != null)
				{
					marker.dot.enabled = selected;
					float pop = 1f;
					if (!(0f > _popTime))
					{
						pop = Mathf.Clamp01((unscaledTime - _popTime) * 4f);
					}
					float scale2 = 1f;
					if (selected)
					{
						float inv = 1f - pop;
						float ease = Mathf.Clamp01(1f - inv * inv);
						scale2 = 1.8f - 0.8f * ease;
					}
					marker.dot.rectTransform.localScale = new Vector3(scale2, scale2, 1f);
					marker.dot.color = WithAlpha(Pink, 1f);
				}
			}
			float fade = 1f;
			if (!(0f > _swapTime))
			{
				float elapsed = unscaledTime - _swapTime;
				fade = Mathf.Clamp01(elapsed / 0.2f);
			}
			if (_zoom != null)
			{
				_zoom.color = new Color(1f, 1f, 1f, fade);
			}
			if (_lineDiag != null)
			{
				Image component = _lineDiag.GetComponent<Image>();
				component.color = new Color(Navy.r, Navy.g, Navy.b, fade);
			}
			if (_lineFlat != null)
			{
				Image component2 = _lineFlat.GetComponent<Image>();
				component2.color = new Color(Navy.r, Navy.g, Navy.b, fade);
			}
		}

		private static Color WithAlpha(Color c, float a)
		{
			c.a = a;
			return c;
		}

		// HYPOTHESIS (whole method): Cpp2IL lifted Refresh through a synthetic stack
		// frame (`obj2` = ldloca 220) and dropped every Text.set_text call ("Indirect
		// call +5E8"), the DataManager.instance.nowPlayer load ("+28"), PlayerData.age
		// ("+A0"), PlayerData.currentMonth/currentDay ("+1C"/"+20"), the Rect->Vector2
		// sizeDelta construction and the pager Color selection (frame-57). The clean
		// body below restores the guarded Unity code the surviving IL encodes; every
		// inferred operand is marked inline with its own HYPOTHESIS note.
		private void Refresh()
		{
			// HYPOTHESIS: nowPlayer comes from the lost load DataManager.instance.nowPlayer
			// (note "[v59 @ rbx_v1 (UnityEngine.Object)+28]"); the null guard on
			// DataManager.instance matches the lifted op_Inequality.
			PlayerData nowPlayer = ((DataManager.instance != null) ? DataManager.instance.nowPlayer : null);
			Font font = ((DataManager.instance != null) ? DataManager.instance.GetCurrentFont() : null);
			if (font != null && font != _font)
			{
				_font = font;
				Text[] texts = _root.GetComponentsInChildren<Text>(includeInactive: true);
				for (int i = 0; i < texts.Length; i++)
				{
					string name = texts[i].name;
					if (name != "NameLabel" && name != "DataLabel" && name != "PageText")
					{
						texts[i].font = font;
					}
				}
			}
			if (_popupUpper != null)
			{
				_popupUpper.gameObject.SetActive(_page == 0);
			}
			if (_popupLower != null)
			{
				_popupLower.gameObject.SetActive(_page != 0);
			}
			if (_fileName != null)
			{
				_fileName.text = UIText.Get((_page != 0) ? "measure.file.lower" : "measure.file.upper");
			}
			Sprite sprite;
			if (_part == Part.BreastLeft)
			{
				sprite = zoomBreastLeft;
			}
			else if (_part == Part.BreastRight)
			{
				sprite = zoomBreastRight;
			}
			else if (_part == Part.Pussy)
			{
				sprite = zoomPussy;
			}
			else
			{
				sprite = zoomAnal;
			}
			if (_zoom != null)
			{
				_zoom.sprite = sprite;
				if (_analPulse != null)
				{
					if (_part == Part.Anal)
					{
						_analPulse.Use(AnalPulse.Shape.Anal);
					}
					else if (_part == Part.Pussy)
					{
						_analPulse.Use(AnalPulse.Shape.Pussy);
					}
					_analPulse.enabled = _part == Part.Anal || _part == Part.Pussy;
				}
				if (sprite != null)
				{
					Rect rect = sprite.rect;
					// HYPOTHESIS: the lifted IL keeps Sprite.get_rect and
					// RectTransform.set_sizeDelta but loses the Vector2 value (loc125);
					// the zoom frame is sized to the sprite's pixel rect.
					_zoom.rectTransform.sizeDelta = new Vector2(rect.width, rect.height);
				}
			}
			if (_name != null)
			{
				_name.text = UIText.Get("measure.arin");
			}
			// HYPOTHESIS: the PlayerData.age read is lost (note "+A0"); the lifted
			// null check on nowPlayer falls back to a null slot, reconstructed as 0.
			int age = ((nowPlayer != null) ? nowPlayer.age : 0);
			if (_age != null)
			{
				_age.text = "(" + age.ToString() + ")";
			}
			if (_partName != null)
			{
				_partName.text = UIText.Get(PartKeys[(int)_part]);
			}
			bool hasSnapshot = false;
			int month = 0;
			int day = 0;
			if (_page == 0)
			{
				// MeasureSnapshot(out int month, out int day, out float boobs, out float nipples)
				hasSnapshot = EroUnlocks.MeasureSnapshot(out month, out day, out float _, out float _);
			}
			if (!hasSnapshot && nowPlayer != null)
			{
				// HYPOTHESIS: PlayerData.currentMonth (+0x1C) and currentDay (+0x20)
				// loads are lost in the lifted IL; the null-nowPlayer path leaves both
				// at 0 (the lifted branch only sets a dead flag).
				month = nowPlayer.currentMonth;
				day = nowPlayer.currentDay;
			}
			string date = string.Format(UIText.Get("ui.date.month_day"), UIText.Get("ui.month." + month), day);
			if (_head[0] != null)
			{
				_head[0].text = UIText.Get("measure.table.item");
			}
			if (_head[1] != null)
			{
				_head[1].text = UIText.Get("measure.table.first");
			}
			if (_head[2] != null)
			{
				_head[2].text = hasSnapshot ? date : (date + " (" + UIText.Get("measure.table.now") + ")");
			}
			string[] rows = ((_part == Part.Pussy) ? PussyRows : ((_part != Part.Anal) ? BreastRows : AnalRows));
			for (int row = 0; row < 4; row++)
			{
				Set(_cells[row, 0], (row < rows.Length) ? UIText.Get(rows[row]) : "");
				if (row < rows.Length)
				{
					float first = Value(_part, row, false, out string firstUnit);
					float now = Value(_part, row, true, out string nowUnit);
					Set(_cells[row, 1], WithSize(_part, row, first, Format(first) + firstUnit));
					string diff = ((now > first + 0.0001f) ? (" (+" + Format(now - first) + ")") : "");
					Set(_cells[row, 2], WithSize(_part, row, now, Format(now) + nowUnit) + diff);
					// HYPOTHESIS: the lifted IL null-checks a cell, branches on
					// diff.Length > 0 (Pink) / <= 0 (Navy) and loses the set_color call
					// (+2A8); _cells is Text[4, 3] so the coloured value cell is column 2.
					if (_cells[row, 2] != null)
					{
						_cells[row, 2].color = (diff.Length > 0) ? Pink : Navy;
					}
				}
				else
				{
					Set(_cells[row, 1], "");
					Set(_cells[row, 2], "");
				}
			}
			if (_pageText != null)
			{
				_pageText.text = "PAGE  <color=#D62873>" + (_page + 1).ToString() + "</color> / " + Pages.Length.ToString();
			}
			if (_pagePrev != null)
			{
				// HYPOTHESIS: the lifted IL keeps the _page > 0 guard and the
				// EroUnlocks.IsUnlocked("measure_lower"/"measure_upper") call (id chosen
				// by _page - 1 != 0) but both outcomes merge into the lost Color temp
				// (frame-57). Enabled = Navy (CreateLayout's arrow colour); disabled =
				// Navy at 30% alpha, matching the project's locked/dimmed visual.
				bool prevOpen = false;
				if (_page > 0)
				{
					string id = ((_page - 1 != 0) ? "measure_lower" : "measure_upper");
					prevOpen = EroUnlocks.IsUnlocked(id);
				}
				_pagePrev.color = (prevOpen ? Navy : WithAlpha(Navy, 0.3f));
			}
			if (_pageNext != null)
			{
				// HYPOTHESIS: same lost Color selection as _pagePrev; guard is
				// _page < Pages.Length - 1 with id chosen by _page + 1 != 0.
				bool nextOpen = false;
				if (_page < Pages.Length - 1)
				{
					string id = ((_page + 1 != 0) ? "measure_lower" : "measure_upper");
					nextOpen = EroUnlocks.IsUnlocked(id);
				}
				_pageNext.color = (nextOpen ? Navy : WithAlpha(Navy, 0.3f));
			}
			FitColumns();
			PlaceLine();
			Animate();
		}

		// HYPOTHESIS: the lifted FitColumns IL (Cpp2IL) keeps the guard, the max-right scan,
		// the base-x geometry and the _baseX shift loop, but loses the multidimensional
		// _cells[..] element addresses ("Unmanaged memory load" notes), the Text width
		// getter ("Indirect call +628", identified as Text.preferredWidth from the same
		// vtable slot in MassageTutorial.MeasureBounds) and the dictionary GetEnumerator call
		// (the "Method not found" note 180C6BDF0, which precedes other foreach loops in the DLL).
		// Every inferred operand is listed in the HYPOTHESIS ledger of the tam16 evidence.
		private void FitColumns()
		{
			Text[] head = _head;
			if (head[1] == null || !_baseX.ContainsKey(head[1]))
			{
				return;
			}
			Text[] array = new Text[5];
			array[0] = head[0];
			// HYPOTHESIS: _cells is Text[4, 3] (custom ctor IL_0005); the four lifted loads
			// sit at +0x20 (index 0) and +0x20+idx*8 with idx computed at runtime, read as the
			// four row labels _cells[0..3, 0].
			array[1] = _cells[0, 0];
			array[2] = _cells[1, 0];
			array[3] = _cells[2, 0];
			array[4] = _cells[3, 0];
			float maxRight = float.MinValue;
			for (int i = 0; i < array.Length; i++)
			{
				Text text = array[i];
				if (array[i] != null)
				{
					RectTransform rectTransform = array[i].rectTransform;
					Vector2 anchoredPosition = rectTransform.anchoredPosition;
					float left = Left(array[i], anchoredPosition.x);
					// HYPOTHESIS: right edge = Left(..) + Text.preferredWidth (the lifted
					// "Indirect call +628" on Text, see MassageTutorial.MeasureBounds).
					float right = left + text.preferredWidth;
					if (!(maxRight > right))
					{
						maxRight = right;
					}
				}
			}
			float baseX = _baseX[head[1]];
			Rect rect = head[1].rectTransform.rect;
			Vector2 pivot = head[1].rectTransform.pivot;
			// HYPOTHESIS: the lost operand of the lifted "pivot * val4" is rect.size
			// (ldloc rect is stored and never consumed in the lifted IL); pivot * rect.size
			// reproduces Left()'s pivot.x * rect.width.
			Vector2 size = rect.size;
			Vector2 pivotOffset = pivot * size;
			float num11 = baseX - pivotOffset.x;
			float num12 = maxRight + 24f;
			float num13 = num12 - num11;
			// HYPOTHESIS: the lifted IL computes (0 > num13) and both branches converge on
			// the GetEnumerator note; the shift is applied only when column 1 needs to move
			// right (num13 > 0), matching "if (0 < num13)" of the lifted block.
			if (0f < num13)
			{
				foreach (KeyValuePair<Text, float> kv in _baseX)
				{
					Graphic graphic = kv.Key;
					RectTransform rectTransform2 = graphic.rectTransform;
					Vector2 anchoredPosition2 = rectTransform2.anchoredPosition;
					// HYPOTHESIS: the Vector2 ctor between IL_06a7 and IL_06ab was lost;
					// only x is shifted by num13 (the lifted loop reads anchoredPosition).
					rectTransform2.anchoredPosition = new Vector2(anchoredPosition2.x + num13, anchoredPosition2.y);
				}
			}
		}

		private static float Left(Text t, float x)
		{
			Rect rect = t.rectTransform.rect;
			Vector2 pivot = t.rectTransform.pivot;
			return x - pivot.x * rect.width;
		}

		private static string Format(float v)
		{
			float rounded = ((v < 0f) ? Mathf.Ceil(v - 0.5f) : Mathf.Floor(v + 0.5f));
			float diff = rounded - v;
			float tolerance = Mathf.Max(Mathf.Abs(v), Mathf.Abs(rounded)) * 1E-06f;
			tolerance = Mathf.Max(tolerance, Mathf.Epsilon * 8f);
			if (tolerance > Mathf.Abs(diff))
			{
				return ((int)rounded).ToString();
			}
			return v.ToString("0.##", CultureInfo.InvariantCulture);
		}

		private static void Set(Text t, string s)
		{
			if (t != null)
			{
				t.text = s;
			}
		}

		private void PlaceLine()
		{
			Marker[] markers = _markers;
			Marker marker = markers[(int)_part];
			if (marker == null || _zoom == null || _lineDiag == null || _lineFlat == null)
			{
				return;
			}
			Vector3 vector = Local(marker.root.position);
			Vector3[] fourCornersArray = new Vector3[4];
			RectTransform rectTransform = _zoom.rectTransform;
			rectTransform.GetWorldCorners(fourCornersArray);
			Vector3 vector2 = Local(fourCornersArray[0]);
			Vector3 vector3 = Local(fourCornersArray[2]);
			float num = vector2.x - vector.x;
			float num2 = vector2.y + 40f;
			float num3 = num * 0.5f;
			float num4 = vector3.y - 40f;
			float num5 = Mathf.Min(124f, num3);
			float num6 = num5 * (91f / 124f);
			float num7 = Mathf.Clamp(vector.y - num6, num2, num4);
			float num8 = vector.y - num7;
			float num9 = num;
			float num10 = Mathf.Abs(num8) / (91f / 124f);
			float num11 = num9 - 20f;
			if (num10 > num11)
			{
				num10 = num11;
			}
			Vector2 vector4 = new Vector2(vector.x, vector.y);
			Vector2 vector5 = new Vector2(vector.x + num10, num7);
			Vector2 vector6 = new Vector2(vector2.x - 20f, num7);
			Segment(_lineDiag, vector4, vector5);
			Segment(_lineFlat, vector5, vector6);
		}

		private Vector2 Local(Vector3 world)
		{
			if (_root == null)
			{
				throw new NullReferenceException();
			}
			Vector3 vector = _root.InverseTransformPoint(world);
			return vector;
		}

		private static void Segment(RectTransform seg, Vector2 from, Vector2 to)
		{
			Vector2 zero = Vector2.zero;
			seg.anchorMax = zero;
			seg.anchorMin = zero;
			seg.pivot = zero;
			seg.anchoredPosition = from;
			Vector2 delta = to - from;
			float length = (float)Math.Sqrt((double)(delta.x * delta.x + delta.y * delta.y));
			seg.sizeDelta = new Vector2(length, RingSize);
			seg.localRotation = Quaternion.Euler(0f, 0f, Mathf.Atan2(delta.y, delta.x) * Mathf.Rad2Deg);
		}

		private void Bind()
		{
			// Reconstructed from the recovered CIL for MeasureDetailPage.Bind (RVA
			// 0x184f5c, code size 0x2c9a, lifted IL lines 6384-10166; out-of-line
			// blocks IL_265e-2c95) and the two compiler-generated <Bind>b__75_0/1
			// delegates. Every operand Cpp2IL dropped is marked HYPOTHESIS or BLOCKER inline.
			Transform detail = base.transform.Find("Detail");
			if (detail == null)
			{
				return;
			}
			_root = detail as RectTransform;
			_font = null;
			_popupUpper = FindImage(detail, "PopupUpper");
			_popupLower = FindImage(detail, "PopupLower");
			_zoom = FindImage(detail, "Zoom");
			if (_zoom != null)
			{
				_analPulse = _zoom.GetComponent<AnalPulse>();
				if (_analPulse == null)
				{
					_analPulse = _zoom.gameObject.AddComponent<AnalPulse>();
				}
				_analPulse.enabled = false;
			}
			Transform photo = detail.Find("Photo");
			if (_zoom != null && photo != null && _zoom.transform.GetSiblingIndex() < photo.GetSiblingIndex())
			{
				_zoom.transform.SetSiblingIndex(photo.GetSiblingIndex());
			}
			_lineDiag = detail.Find("LineDiag") as RectTransform;
			_lineFlat = detail.Find("LineFlat") as RectTransform;
			_fileName = FindText(detail, "FileName");
			if (_fileName != null)
			{
				// BLOCKER (unrecoverable IL loss): Cpp2IL dropped this guard's body
				// between IL_0662 and IL_06bf (landing pad IL_27a5-27e2). What survives:
				// the UnityEngine.Object null check on _fileName, a ldtoken
				// WRMY.Lobby.MeasureDetailPage used as the base of a static field load
				// at Il2CppClass<MeasureDetailPage>+B8 ("Unmanaged memory load:
				// [v250 @ rax_v281 (Il2CppClass<WRMY.Lobby.MeasureDetailPage>)+B8]"),
				// then an unresolved indirect call on _fileName at UnityEngine.Object
				// vtable slot +2A8 ("Indirect call: [v2138 @ r8_v86
				// (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved
				// before IL gen)"). Neither the static field nor the called member can
				// be recovered from the lifted IL, so no behavior is invented here.
			}
			_name = FindText(detail, "Name");
			_age = FindText(detail, "Age");
			_partName = FindText(detail, "PartName");
			_pageText = FindText(detail, "PageText");
			if (_pageText != null)
			{
				_pageText.supportRichText = true;
			}
			// HYPOTHESIS: lifted IL_07df-0957 (landing pads IL_285e-2887) builds
			// "Table/Head" + i.ToString() for i = 0..2 (bound ldc.i4 3), checks the
			// Transform for null, resolves GetComponent<Text>() and assigns _head[i]
			// only when that Text is not null.
			for (int i = 0; i < 3; i++)
			{
				Transform headTransform = detail.Find("Table/Head" + i.ToString());
				Text headText = null;
				if (headTransform != null)
				{
					headText = headTransform.GetComponent<Text>();
				}
				if (headText != null)
				{
					_head[i] = headText;
				}
			}
			// HYPOTHESIS: lifted IL_0957-0a26 (landing pads IL_288c-28c1) iterates row
			// 0..3 (bound ldc.i4 4 at IL_0a12) and col 0..2 (bound ldc.i4 3 at
			// IL_09df), builds "Table/Row" + row.ToString() + "/Col" + col.ToString()
			// and stores the FindText result in _cells[row, col]. The array store at
			// IL_09c3 was lost to the unresolved helper 0x1800043E0, so it is written
			// as a direct 2-D index assignment consistent with the loop bounds and the
			// ctor type Text[4, 3].
			for (int row = 0; row < 4; row++)
			{
				for (int col = 0; col < 3; col++)
				{
					_cells[row, col] = FindText(detail, "Table/Row" + row.ToString() + "/Col" + col.ToString());
				}
			}
			Text[] array = new Text[10];
			array[0] = _head[1];
			array[1] = _head[2];
			// HYPOTHESIS: Cpp2IL emitted "(Text)0" for array[2..9] (the _cells[...]
			// element expression was lost to the "Unmanaged memory load"
			// decompiler-issue notes). The surviving element-offset notes alternate
			// +0x28/+0x30 (flat column 1 / column 2 of a row-major Text[4, 3], whose
			// element base is +0x20, verified from FitColumns' "+20+...*8" notes) and
			// advance by row stride 3 for rows 1..3. This also matches _baseX being the
			// shift set used by FitColumns: column 0 (head[0] + _cells[0..3, 0]) is
			// scanned there, so the ten stored texts are head[1], head[2] and columns
			// 1 and 2 of all four rows.
			array[2] = _cells[0, 1];
			array[3] = _cells[0, 2];
			array[4] = _cells[1, 1];
			array[5] = _cells[1, 2];
			array[6] = _cells[2, 1];
			array[7] = _cells[2, 2];
			array[8] = _cells[3, 1];
			array[9] = _cells[3, 2];
			// HYPOTHESIS: lifted IL_1cd5-1e72 (landing pad IL_2a4c) loops i over
			// array.Length, skips null entries (UnityEngine.Object op_Inequality), reads
			// array[i].rectTransform.anchoredPosition and writes the text's base X into
			// _baseX. The lifted set_Item receives the whole Vector2 loc33 while the
			// dictionary value type is float, so the surviving projection is .x (the
			// same coordinate FitColumns reads back from _baseX).
			for (int i = 0; i < array.Length; i++)
			{
				if (array[i] != null)
				{
					RectTransform rectTransform = array[i].rectTransform;
					Vector2 anchoredPosition = rectTransform.anchoredPosition;
					_baseX[array[i]] = anchoredPosition.x;
				}
			}
			// Markers block: lifted IL_1e77-2487 (landing pads IL_2a6d-2ba5) fully decoded. One
			// display class is created per part (0..PartIds.Length-1, i.e. 4 parts),
			// the popup is _popupUpper for parts 0-1 and _popupLower for parts 2-3, and
			// the "Hit" child gets PointerEnter/PointerExit/PointerClick (event ids
			// 0/1/4) wired to the display-class lambdas <Bind>b__2/3/4.
			for (int part = 0; part < PartIds.Length; part++)
			{
				_003C_003Ec__DisplayClass75_0 displayClass = new _003C_003Ec__DisplayClass75_0();
				displayClass._003C_003E4__this = this;
				displayClass.part = (Part)part;
				Image popup = (part >= 2) ? _popupLower : _popupUpper;
				Transform markerTransform = null;
				if (popup != null)
				{
					markerTransform = popup.transform.Find("Marker_" + PartIds[part]);
				}
				if (markerTransform != null)
				{
					Marker marker = new Marker();
					marker.root = markerTransform as RectTransform;
					marker.ring = FindImage(markerTransform, "Ring");
					marker.dot = FindImage(markerTransform, "Dot");
					_markers[part] = marker;
					Transform hit = markerTransform.Find("Hit");
					if (hit != null)
					{
						OnEvent(hit.gameObject, EventTriggerType.PointerEnter, new Action(displayClass._003CBind_003Eb__2));
						OnEvent(hit.gameObject, EventTriggerType.PointerExit, new Action(displayClass._003CBind_003Eb__3));
						OnEvent(hit.gameObject, EventTriggerType.PointerClick, new Action(displayClass._003CBind_003Eb__4));
					}
				}
			}
			// Tail: lifted IL_248c-265d with out-of-line pads through IL_2c95. PagePrev/PageNext/BackButton
			// children resolve to Images (null when missing), then OnClick binds the
			// two pager lambdas (<Bind>b__75_0 decrements when _page > 0 and the target
			// page is open; <Bind>b__75_1 increments when _page < Pages.Length - 1 and
			// the target page is open) and MeasureDetailPage.Back.
			Transform pagePrevTransform = detail.Find("PagePrev");
			_pagePrev = (pagePrevTransform != null) ? pagePrevTransform.GetComponent<Image>() : null;
			Transform pageNextTransform = detail.Find("PageNext");
			_pageNext = (pageNextTransform != null) ? pageNextTransform.GetComponent<Image>() : null;
			OnClick(_pagePrev, () =>
			{
				if (_page > 0 && PageOpen(_page - 1))
				{
					SetPage(_page - 1);
				}
			});
			OnClick(_pageNext, () =>
			{
				if (_page < Pages.Length - 1 && PageOpen(_page + 1))
				{
					SetPage(_page + 1);
				}
			});
			Transform backTransform = detail.Find("BackButton");
			Image backImage = (backTransform != null) ? backTransform.GetComponent<Image>() : null;
			OnClick(backImage, Back);
		}

		private static Image FindImage(Transform parent, string path)
		{
			// HYPOTHESIS: raw IL dump lines 10168-10243. Cpp2IL emitted the two IL2CPP null
			// guards as "new NullReferenceException(); return" (IL_0073-0080); the real shape
			// is an unguarded parent.Find(path) (throws on a null parent) followed by the
			// Unity transform != null check (op_Inequality) and a null return (IL_0071).
			Transform transform = parent.Find(path);
			if (transform != null)
			{
				return transform.GetComponent<Image>();
			}
			return null;
		}

		private static Text FindText(Transform parent, string path)
		{
			// HYPOTHESIS: raw IL dump lines 10245-10320, same shape as FindImage above
			// (Component.GetComponent<Text>() at IL_0063, null return at IL_0071).
			Transform transform = parent.Find(path);
			if (transform != null)
			{
				return transform.GetComponent<Text>();
			}
			return null;
		}

		private static void OnClick(Image image, Action action)
		{
			// HYPOTHESIS: ILSpy 11 could not decompile this member (delegate-construction
			// crash), reconstructed from the raw IL dump lines 10322-10419 plus the
			// compiler-generated display class 78_0 lambda at lines 249-286. The lambda body
			// was reduced to an unresolved "Indirect jump" (delegate invoke) call on the
			// captured Action; it is written here as action().
			if (image != null)
			{
				Button button = image.GetComponent<Button>();
				if (button == null)
				{
					button = image.gameObject.AddComponent<Button>();
				}
				button.transition = Selectable.Transition.None;
				button.onClick.AddListener(() => action());
			}
		}

		private static void OnEvent(GameObject go, EventTriggerType type, Action action)
		{
			// HYPOTHESIS: ILSpy 11 could not decompile this member, reconstructed from the
			// raw IL dump lines 10421-10564 plus display class 79_0 lambda lines 316-355.
			// The lifted List<Entry>.Add sequence (IL_00af-015f: _version++, _items[_size++]
			// or AddWithResize) is the inlined EventTrigger.triggers.Add(entry); the lambda
			// body was an unresolved delegate invoke on the captured Action, written as
			// action().
			EventTrigger eventTrigger = go.GetComponent<EventTrigger>();
			if (eventTrigger == null)
			{
				eventTrigger = go.AddComponent<EventTrigger>();
			}
			EventTrigger.Entry entry = new EventTrigger.Entry();
			entry.eventID = type;
			entry.callback.AddListener(delegate(BaseEventData _)
			{
				action();
			});
			eventTrigger.triggers.Add(entry);
		}

		public RectTransform CreateLayout(Font font)
		{
			Transform existing = base.transform.Find("Detail");
			if (existing != null)
			{
				return existing as RectTransform;
			}
			_font = font;
			if (circle == null)
			{
				circle = MakeSprite(Shape.Circle);
			}
			if (ring == null)
			{
				ring = MakeSprite(Shape.Ring);
			}
			if (triangle == null)
			{
				triangle = MakeSprite(Shape.Triangle);
			}
			GameObject rootObject = new GameObject("Detail", typeof(RectTransform));
			RectTransform root = rootObject.transform as RectTransform;
			root.SetParent(base.transform, false);
			// HYPOTHESIS: the lifted IL collapses the four root geometry setters onto one
			// unresolved Vector2 local; top-left pivot/anchors with the 1197x972 frame used
			// by every child call below matches the Database layout built the same way.
			root.pivot = new Vector2(0f, 1f);
			root.anchorMax = new Vector2(0f, 1f);
			root.anchorMin = new Vector2(0f, 1f);
			root.sizeDelta = new Vector2(W, H);
			Transform database = base.transform.Find("Database");
			Transform xButton = base.transform.Find("XButton");
			if (database != null)
			{
				root.SetSiblingIndex(database.GetSiblingIndex() + 1);
			}
			else if (xButton != null)
			{
				root.SetSiblingIndex(xButton.GetSiblingIndex());
			}
			// HYPOTHESIS: the lifted IL passes four unassigned floats and a bogus (Sprite)N
			// float where NewImage/NewText expect x, y, w, h and the sprite; names, root W/H,
			// the 510x765 popup frame (CreateMarker IL) and the serialized sprite field names
			// survive. Popups are centered in the 1197x972 root.
			Image popupUpperImage = NewImage("PopupUpper", root, W, H, 598.5f, 486f, 510f, 765f, popupUpper);
			Image popupLowerImage = NewImage("PopupLower", root, W, H, 598.5f, 486f, 510f, 765f, popupLower);
			popupLowerImage.gameObject.SetActive(false);
			for (int i = 0; i < PartIds.Length && i < DefaultSpots.Length; i++)
			{
				Image popup = ((i < 2) ? popupUpperImage : popupLowerImage);
				CreateMarker(popup.rectTransform, PartIds[i], DefaultSpots[i]);
			}
			// HYPOTHESIS: the four trailing float literals of each lifted NewText call are
			// recovered in argument order as x, y, width and font size; the height argument is
			// lost and is estimated from the font size. TextAnchor arguments are also lost, so
			// labels use MiddleLeft and the page counter (497..697, root center) MiddleCenter.
			Text fileName = NewText("FileName", root, W, H, 44f, 139f, 480f, 32f, 25, Navy, TextAnchor.MiddleLeft, "FileName");
			FitOneLine.Add(fileName, 11);
			NewImage("Photo", root, W, H, 598.5f, 486f, 510f, 765f, photoLarge);
			Image lineDiag = NewImage("LineDiag", root, W, H, 598.5f, 486f, 510f, 765f, null);
			lineDiag.color = Navy;
			Image lineFlat = NewImage("LineFlat", root, W, H, 598.5f, 486f, 510f, 765f, null);
			lineFlat.color = Navy;
			Image zoom = NewImage("Zoom", root, W, H, 296f, 378f, 510f, 765f, zoomBreastLeft);
			// HYPOTHESIS: Zoom's NewImage rect is lost except the spilling 296/378 literals,
			// and its following pivot/anchoredPosition setters consume unresolved Vector2
			// locals; (0.5,0.5) pivot with anchoredPosition (296,378) is inferred.
			zoom.rectTransform.pivot = new Vector2(0.5f, 0.5f);
			zoom.rectTransform.anchoredPosition = new Vector2(296f, 378f);
			Text dataLabel = NewText("DataLabel", root, W, H, 573f, 600f, 200f, 48f, 37, Pink, TextAnchor.MiddleLeft, "DataLabel");
			// IL sets fontStyle to (FontStyle)1 == FontStyle.Bold.
			dataLabel.fontStyle = FontStyle.Bold;
			NewText("PartName", root, W, H, 692f, 600f, 400f, 42f, 33, Navy, TextAnchor.MiddleLeft, "PartName");
			Image tableImage = NewImage("Table", root, W, H, 598.5f, 486f, 608f, 248f, table);
			RectTransform tableRect = tableImage.rectTransform;
			float[] colX = new float[3] { 21f, 217f, 381f };
			string[] headSamples = new string[3] { "Item", "First", "Now" };
			for (int i = 0; i < 3; i++)
			{
				NewText("Head" + i, tableRect, 608f, 248f, colX[i], 16f, 200f, 30f, 25, Navy, TextAnchor.MiddleLeft, headSamples[i]);
			}
			string[] rowSamples = new string[3] { "Size", "37mm", "37mm" };
			for (int r = 0; r < 4; r++)
			{
				float rowY = r * 40f + 74f;
				// HYPOTHESIS: Place() x/w/h for the row are lost; Col's lifted parent frame
				// (608x25) supplies the 25 height and full-width 608 rows centered at x=304.
				RectTransform row = Place("Row" + r, tableRect, 608f, 248f, 304f, rowY, 608f, 25f);
				for (int c = 0; c < 3; c++)
				{
					NewText("Col" + c, row, 608f, 25f, colX[c], 0f, 200f, 25f, 25, Navy, TextAnchor.MiddleLeft, rowSamples[c]);
				}
			}
			NewText("NameLabel", root, W, H, 859f, 445f, 300f, 40f, 30, Navy, TextAnchor.MiddleLeft, "NameLabel");
			Text nameText = NewText("Name", root, W, H, 604f, 461f, 500f, 76f, 60, Pink, TextAnchor.MiddleLeft, "Name");
			nameText.fontStyle = FontStyle.Bold;
			NewText("Age", root, W, H, 1059f, 482f, 100f, 40f, 30, Navy, TextAnchor.MiddleLeft, "Age");
			// HYPOTHESIS: PagePrev/PageNext use the generated triangle sprite; PagePrev is
			// rotated by Internal_FromEulerRad((0,0,PI)) == 180 degrees; button sizes 40x40,
			// PageNext y=482 and the BackButton ring sprite/Navy color are inferred (BackButton
			// color is an unresolved static data load [181F44DC0] in the lifted IL).
			Image pagePrev = NewImage("PagePrev", root, W, H, 462f, 482f, 40f, 40f, triangle);
			pagePrev.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 180f);
			pagePrev.raycastTarget = true;
			pagePrev.color = Navy;
			Image pageNext = NewImage("PageNext", root, W, H, 712f, 482f, 40f, 40f, triangle);
			pageNext.raycastTarget = true;
			pageNext.color = Navy;
			Text pageText = NewText("PageText", root, W, H, 497f, 916f, 200f, 40f, 30, Navy, TextAnchor.MiddleCenter, "1 / 1");
			pageText.supportRichText = true;
			Image backButton = NewImage("BackButton", root, W, H, 62f, 18f, 40f, 40f, ring);
			backButton.color = Navy;
			backButton.raycastTarget = true;
			backButton.gameObject.SetActive(false);
			return root;
		}

		private void CreateMarker(RectTransform popup, string id, Vector2 spot)
		{
			RectTransform rect = Place("Marker_" + id, popup, 510f, 765f, spot.x, spot.y, 0f, 0f);
			Image ringImage = NewImage("Ring", rect, 0f, 0f, -13f, -13f, 26f, 26f, ring);
			ringImage.color = RingPink;
			Image dotImage = NewImage("Dot", rect, 0f, 0f, -5.5f, -5.5f, 11f, 11f, circle);
			dotImage.color = Pink;
			Image hitImage = NewImage("Hit", rect, 0f, 0f, -28f, -28f, 56f, 56f, null);
			hitImage.color = new Color(0f, 0f, 0f, 0f);
			hitImage.raycastTarget = true;
		}

		private static RectTransform Place(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h)
		{
			GameObject gameObject = new GameObject(name, typeof(RectTransform));
			RectTransform rectTransform = gameObject.GetComponent<RectTransform>();
			if (rectTransform == null)
			{
				rectTransform = gameObject.AddComponent<RectTransform>();
			}
			rectTransform.SetParent(parent, worldPositionStays: false);
			if (pw > 0f && ph > 0f)
			{
				Vector2 anchor = new Vector2(x / pw, y / ph);
				rectTransform.anchorMax = anchor;
				rectTransform.anchorMin = anchor;
				rectTransform.pivot = new Vector2(0.5f, 0.5f);
				rectTransform.sizeDelta = new Vector2(w, h);
				rectTransform.anchoredPosition = Vector2.zero;
			}
			else
			{
				Vector2 anchor2 = new Vector2(0.5f, 0.5f);
				rectTransform.anchorMax = anchor2;
				rectTransform.anchorMin = anchor2;
				rectTransform.pivot = anchor2;
				rectTransform.sizeDelta = new Vector2(w, h);
				rectTransform.anchoredPosition = new Vector2(x + w * 0.5f, y + h * 0.5f);
			}
			return rectTransform;
		}

		private static Image NewImage(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h, Sprite sprite)
		{
			RectTransform rectTransform = Place(name, parent, pw, ph, x, y, w, h);
			Image image = rectTransform.gameObject.AddComponent<Image>();
			image.sprite = sprite;
			image.raycastTarget = false;
			return image;
		}

		private Text NewText(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h, int size, Color color, TextAnchor align, string sample)
		{
			RectTransform rectTransform = Place(name, parent, pw, ph, x, y, w, h);
			Text text = rectTransform.gameObject.AddComponent<Text>();
			text.font = _font;
			text.fontSize = size;
			text.color = color;
			text.alignment = align;
			text.horizontalOverflow = HorizontalWrapMode.Overflow;
			text.verticalOverflow = VerticalWrapMode.Overflow;
			text.supportRichText = false;
			text.raycastTarget = false;
			text.text = sample;
			return text;
		}

		public static Texture2D MakeTexture(Shape shape)
		{
			Texture2D texture2D = new Texture2D(64, 64, TextureFormat.RGBA32, false);
			for (int y = 0; y < 64; y++)
			{
				for (int x = 0; x < 64; x++)
				{
					float alpha;
					if (shape == Shape.Triangle)
					{
						float num = (float)x / 63f;
						float num2 = 1f - num;
						float num3 = num2 * 31.5f;
						float num4 = Mathf.Abs((float)y - 31.5f);
						alpha = Mathf.Clamp01(num3 - num4 + 0.5f);
					}
					else
					{
						float num5 = (float)x - 31.5f;
						float num6 = (float)y - 31.5f;
						float num7 = num5 * num5 + num6 * num6;
						float num8 = ((double)num7 > 0.0) ? Mathf.Sqrt(num7) : 0f;
						alpha = Mathf.Clamp01(31.5f - num8 + 0.5f);
						if (shape == Shape.Ring)
						{
							float num9 = Mathf.Clamp01(num8 - 24.5f + 0.5f);
							if (num9 < alpha)
							{
								alpha = num9;
							}
						}
					}
					texture2D.SetPixel(x, y, new Color(1f, 1f, 1f, alpha));
				}
			}
			texture2D.Apply();
			return texture2D;
		}

		private static Sprite MakeSprite(Shape shape)
		{
			Texture2D texture2D = MakeTexture(shape);
			int width = texture2D.width;
			int height = texture2D.height;
			return Sprite.Create(texture2D, new Rect(0f, 0f, (float)width, (float)height), new Vector2(0.5f, 0.5f));
		}

		public MeasureDetailPage()
		{
			_popTime = -1f;
			_swapTime = -1f;
			_head = new Text[3];
			_cells = new Text[4, 3];
			_baseX = new Dictionary<Text, float>();
			_markers = new Marker[4];
		}

		static MeasureDetailPage()
		{
			// HYPOTHESIS: Cpp2IL lifted all four Color(..) initializers to default(Color)
			// (field RVA bytes are not in the lifted cctor). Pink is anchored to the
			// #D62873 literal observed in Refresh (PAGE text, r=0.8392157 g=0.15686275
			// b=0.4509804). Navy/Cream/RingPink numeric channels are inferred palette
			// values and are NOT recoverable from the fake IL; see the HYPOTHESIS
			// ledger in taming/tam16 evidence.
			Navy = new Color(0.105882354f, 0.13725491f, 0.2509804f, 1f);
			Pink = new Color(0.8392157f, 0.15686275f, 0.4509804f, 1f);
			Cream = new Color(0.99607843f, 0.95686275f, 0.8784314f, 1f);
			RingPink = new Color(1f, 0.41960785f, 0.61960787f, 1f);
			Part[] array = new Part[]
			{
				Part.BreastLeft,
				Part.BreastRight
			};
			Part[] array2 = new Part[]
			{
				Part.Pussy,
				Part.Anal
			};
			Pages = new Part[][]
			{
				array,
				array2
			};
			PartIds = new string[]
			{
				"BreastLeft",
				"BreastRight",
				"Pussy",
				"Anal"
			};
			PartKeys = new string[]
			{
				"measure.part.breast_right",
				"measure.part.breast_left",
				"measure.part.pussy",
				"measure.part.anal"
			};
			DefaultSpots = new Vector2[]
			{
				new Vector2(199f, 301f),
				new Vector2(418f, 288f),
				new Vector2(255f, 368f),
				new Vector2(253f, 297f)
			};
			BreastRows = new string[]
			{
				"measure.row.areola",
				"measure.row.nipple",
				"measure.row.nipple_len_normal",
				"measure.row.nipple_len_aroused"
			};
			PussyRows = new string[]
			{
				"measure.row.entrance",
				"measure.row.inner",
				"measure.row.depth_normal",
				"measure.row.depth_aroused"
			};
			AnalRows = new string[]
			{
				"measure.row.diameter"
			};
		}
	}
}
