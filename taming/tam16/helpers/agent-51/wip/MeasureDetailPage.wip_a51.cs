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

		private unsafe void Refresh()
		{
			object obj2 = default;
			object obj = (object)(&obj2);
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			UnityEngine.Object instance = DataManager.instance;
			Font font;
			if (DataManager.instance != null)
			{
				font = (Font)0;
			}
			else
			{
				font = null;
			}
			Font font2;
			if (DataManager.instance != null)
			{
				Font currentFont = DataManager.instance.GetCurrentFont();
				font2 = currentFont;
			}
			else
			{
				font2 = null;
			}
			if (font2 != null && font2 != _font)
			{
				_font = font2;
				Text[] componentsInChildren = _root.GetComponentsInChildren<Text>(includeInactive: true);
				_ = 0;
				Font font3 = null;
				Font font4 = null;
				while ((nint)font3 < componentsInChildren.Length)
				{
					string text = componentsInChildren[(object)font4].name;
					if (text != "NameLabel")
					{
						string text2 = componentsInChildren[(object)font4].name;
						if (text2 != "DataLabel")
						{
							string text3 = componentsInChildren[(object)font4].name;
							if (text3 != "PageText")
							{
								componentsInChildren[(object)font4].font = font2;
							}
						}
					}
					font4 = (Font)((nint)0 + (nint)1);
					font3 = font4;
				}
			}
			bool active = _page == 0;
			if (_popupUpper != null)
			{
				GameObject gameObject = _popupUpper.gameObject;
				gameObject.SetActive(active);
			}
			if (_popupLower != null)
			{
				GameObject gameObject2 = _popupLower.gameObject;
				bool flag = _page == 0;
				bool active2 = !flag;
				gameObject2.SetActive(active2);
			}
			UnityEngine.Object fileName = _fileName;
			bool flag2 = _page != 0;
			string key = "measure.file.lower";
			if (!flag2)
			{
				key = "measure.file.upper";
			}
			string text4 = UIText.Get(key);
			if (_fileName != null)
			{
				nint num = (nint)fileName;
			}
			Sprite sprite;
			if (_part != Part.BreastLeft)
			{
				if (_part == Part.BreastRight)
				{
					sprite = zoomBreastRight;
				}
				else
				{
					sprite = ((_part != Part.Pussy) ? zoomAnal : zoomPussy);
				}
			}
			else
			{
				sprite = zoomBreastLeft;
			}
			if (_zoom != null)
			{
				_zoom.sprite = sprite;
				if (_analPulse != null)
				{
					AnalPulse analPulse;
					AnalPulse.Shape shape;
					if (_part != Part.Anal)
					{
						if (_part != Part.Pussy)
						{
							goto IL_0504;
						}
						analPulse = _analPulse;
						shape = AnalPulse.Shape.Pussy;
					}
					else
					{
						analPulse = _analPulse;
						shape = AnalPulse.Shape.Anal;
					}
					analPulse.Use(shape);
					goto IL_0504;
				}
				goto IL_0579;
			}
			goto IL_05d8;
			IL_0504:
			bool flag3;
			if (_part == Part.Anal)
			{
				flag3 = true;
			}
			else
			{
				object obj3 = _part - 2;
				bool flag4 = obj3 == null;
				flag3 = flag4;
			}
			_analPulse.enabled = flag3;
			goto IL_0579;
			IL_05d8:
			UnityEngine.Object obj4 = _name;
			string text5 = UIText.Get("measure.arin");
			if (_name != null)
			{
				nint num2 = (nint)obj4;
			}
			UnityEngine.Object age = _age;
			if ((object)font != null)
			{
				Font font5 = (Font)0;
			}
			else
			{
				Font font5 = null;
			}
			int num3 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 119));
			string text6 = ((int*)num3)->ToString();
			string text7 = "(" + text6 + ")";
			if (_age != null)
			{
				nint num4 = (nint)age;
			}
			UnityEngine.Object partName = _partName;
			string[] partKeys = PartKeys;
			Part part = _part;
			string text8 = UIText.Get(partKeys[(int)part]);
			if (_partName != null)
			{
				nint num5 = (nint)partName;
			}
			bool flag5;
			if (_page != 0)
			{
				ref float reference = ref *(float*)null;
				flag5 = false;
			}
			else
			{
				bool flag6 = EroUnlocks.MeasureSnapshot(out System.Runtime.CompilerServices.Unsafe.As<object, int>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 105)), out System.Runtime.CompilerServices.Unsafe.As<object, int>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 101)), out System.Runtime.CompilerServices.Unsafe.As<object, float>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 93)), out System.Runtime.CompilerServices.Unsafe.As<object, float>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 97)));
				bool flag7 = !flag6;
				flag5 = flag6;
				if (!flag7)
				{
					_ = 0;
					bool flag8 = false;
					flag5 = flag6;
					goto IL_12ac;
				}
			}
			if ((object)font != null)
			{
				_ = 0;
				bool flag8 = false;
			}
			else
			{
				_ = 1;
				bool flag8 = true;
			}
			goto IL_12ac;
			IL_12ac:
			string format = UIText.Get("ui.date.month_day");
			int num6 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 127));
			string text9 = ((int*)num6)->ToString();
			string key2 = "ui.month." + text9;
			string arg = UIText.Get(key2);
			object obj5 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 89));
			object arg2 = default;
			string text10 = string.Format(format, arg, arg2);
			Text[] head = _head;
			UnityEngine.Object obj6 = head[0];
			string text11 = UIText.Get("measure.table.item");
			if (head[0] != null)
			{
				nint num7 = (nint)obj6;
			}
			Text[] head2 = _head;
			UnityEngine.Object obj7 = head2[1];
			string text12 = UIText.Get("measure.table.first");
			if (head2[1] != null)
			{
				nint num8 = (nint)obj7;
			}
			Text[] head3 = _head;
			UnityEngine.Object obj8 = head3[2];
			string text13 = null;
			string text14 = text10;
			if (!flag5)
			{
				string text15 = UIText.Get("measure.table.now");
				string text16 = text10 + " (" + text15 + ")";
				text13 = ")";
				text14 = text16;
			}
			if (head3[2] != null)
			{
				nint num9 = (nint)obj8;
			}
			string[] array;
			if (_part == Part.Pussy)
			{
				array = PussyRows;
			}
			else
			{
				array = ((_part != Part.Anal) ? BreastRows : AnalRows);
			}
			Vector2 vector = default;
			float num10 = (float)vector;
			int num11 = 0;
			do
			{
				Text[,] cells = _cells;
				object obj9 = 0;
				int num12 = num11;
				object obj10 = (nint)num12 * (nint)0;
				string s;
				if (num11 < array.Length)
				{
					string text17 = UIText.Get(array[num11]);
					s = text17;
				}
				else
				{
					s = "";
				}
				Set((Text)0, s);
				if (num11 < array.Length)
				{
					float num13 = Value(_part, num11, now: false, out System.Runtime.CompilerServices.Unsafe.As<object, string>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 81)));
					num10 = Value(_part, num11, now: true, out System.Runtime.CompilerServices.Unsafe.As<object, string>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73)));
					Text[,] cells2 = _cells;
					object obj11 = 0;
					int num14 = num11;
					object obj12 = (nint)num14 * (nint)0;
					string text18 = Format(num13);
					string text19 = text18 + (string)0;
					string s2 = WithSize(_part, num11, num13, text19);
					Set((Text)0, s2);
					float num15 = num13 + 0.0001f;
					string text22;
					if (num10 > num15)
					{
						float v = num10 - num13;
						string text20 = Format(v);
						string text21 = " (+" + text20 + ")";
						text22 = text21;
					}
					else
					{
						text22 = "";
					}
					Text[,] cells3 = _cells;
					object obj13 = 0;
					int num16 = num11;
					object obj14 = (nint)num16 * (nint)0;
					string text23 = Format(num10);
					string text24 = text23 + (string)0;
					string text25 = WithSize(_part, num11, num10, text24);
					string s3 = text25 + text22;
					Set((Text)0, s3);
					Text[,] cells4 = _cells;
					object obj15 = 0;
					int num17 = num11;
					object obj16 = (nint)num17 * (nint)0;
					if ((UnityEngine.Object)0 != null)
					{
						Text[,] cells5 = _cells;
						object obj17 = 0;
						int num18 = num11;
						object obj18 = (nint)num18 * (nint)0;
						object obj19 = 0;
						float num19 = ((text22.Length <= 0) ? ((float)Navy) : ((float)Pink));
						object obj20 = obj19;
						object obj21 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
						num10 = num19;
					}
				}
				else
				{
					Text[,] cells6 = _cells;
					object obj22 = 0;
					int num20 = num11;
					object obj23 = (nint)num20 * (nint)0;
					Set((Text)0, "");
					string cells7 = (string)(object)_cells;
					int stringLength = cells7.Length;
					int num21 = num11;
					object obj24 = (nint)num21 * (nint)0;
					Set((Text)0, "");
				}
				num11++;
			}
			while (num11 < 4);
			if (_pageText != null)
			{
				int num22 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 119));
				object obj25 = _page + 1;
				string text26 = ((int*)num22)->ToString();
				Part[][] pages = Pages;
				int num23 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 119));
				_ = pages.Length;
				string text27 = ((int*)num23)->ToString();
				string text28 = "PAGE  <color=#D62873>" + text26 + "</color> / " + text27;
				_pageText.text = text28;
			}
			if (_pagePrev != null)
			{
				if (_page > 0)
				{
					object obj26 = _page - 1;
					bool flag9 = obj26 != null;
					string id = "measure_lower";
					if (!flag9)
					{
						id = "measure_upper";
					}
					if (!EroUnlocks.IsUnlocked(id))
					{
					}
				}
				Color color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
				_pagePrev.color = color;
			}
			if (_pageNext != null)
			{
				Part[][] pages2 = Pages;
				object obj27 = pages2.Length - 1;
				if (_page < (nint)obj27)
				{
					object obj28 = _page + 1;
					bool flag10 = obj28 != null;
					string id2 = "measure_lower";
					if (!flag10)
					{
						id2 = "measure_upper";
					}
					if (!EroUnlocks.IsUnlocked(id2))
					{
					}
				}
				Color color2 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
				_pageNext.color = color2;
			}
			FitColumns();
			PlaceLine();
			Animate();
			return;
			IL_0579:
			if (sprite != null)
			{
				RectTransform rectTransform = _zoom.rectTransform;
				Rect rect = sprite.rect;
				rectTransform.sizeDelta = vector;
			}
			goto IL_05d8;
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

		private unsafe void Bind()
		{
			Transform transform = base.transform;
			bool flag = (object)transform == null;
			UnityEngine.Object obj = null;
			Component component = this;
			Transform transform2;
			IndexOutOfRangeException ex;
			nint num;
			UnityEngine.Object zoom2;
			Transform transform4;
			Action action;
			if (!flag)
			{
				transform2 = transform.Find("Detail");
				if (!(transform2 != null))
				{
					return;
				}
				if ((object)transform2 == null)
				{
					_root = null;
				}
				else
				{
					bool flag2 = (object)transform2.GetType() != typeof(RectTransform);
					Transform transform3 = null;
					if (!flag2)
					{
						transform3 = transform2;
					}
					bool flag3 = (object)transform3 == null;
					transform4 = transform2;
					action = null;
					num = (nint)typeof(RectTransform);
					if (flag3)
					{
						goto IL_2c4f;
					}
					_root = (RectTransform)transform3;
					bool flag4 = (object)transform2.GetType() != typeof(RectTransform);
					Transform transform5 = null;
					if (!flag4)
					{
						transform5 = transform2;
					}
					bool flag5 = (object)transform5 == null;
					transform4 = transform2;
					action = null;
					ex = (IndexOutOfRangeException)(object)typeof(RectTransform);
					if (flag5)
					{
						goto IL_2c5a;
					}
				}
				_font = null;
				Image image = FindImage(transform2, "PopupUpper");
				_popupUpper = image;
				Image image2 = FindImage(transform2, "PopupLower");
				_popupLower = image2;
				Image zoom = FindImage(transform2, "Zoom");
				_zoom = zoom;
				zoom2 = _zoom;
				bool flag6 = _zoom != null;
				bool flag7 = !flag6;
				action = null;
				obj = null;
				component = _zoom;
				if (flag7)
				{
					goto IL_0338;
				}
				component = _zoom;
				bool flag8 = (object)_zoom == null;
				transform4 = transform2;
				action = null;
				obj = null;
				if (!flag8)
				{
					AnalPulse component2 = _zoom.GetComponent<AnalPulse>();
					_analPulse = component2;
					zoom2 = _analPulse;
					bool flag9 = _analPulse == null;
					bool flag10 = !flag9;
					obj = null;
					if (flag10)
					{
						goto IL_02d9;
					}
					component = _zoom;
					bool flag11 = (object)_zoom == null;
					transform4 = transform2;
					action = null;
					obj = null;
					if (!flag11)
					{
						GameObject gameObject = _zoom.gameObject;
						bool flag12 = (object)gameObject == null;
						transform4 = transform2;
						action = null;
						obj = null;
						if (!flag12)
						{
							obj = (_analPulse = gameObject.AddComponent<AnalPulse>());
							goto IL_02d9;
						}
					}
				}
			}
			goto IL_265e;
			IL_0641:
			Text fileName = FindText(transform2, "FileName");
			_fileName = fileName;
			if (_fileName != null)
			{
				zoom2 = _fileName;
				nint num2 = (nint)typeof(MeasureDetailPage);
				bool flag13 = (object)_fileName == null;
				transform4 = transform2;
				action = null;
				obj = null;
				component = (Component)0;
				if (flag13)
				{
					goto IL_265e;
				}
				nint num3 = (nint)zoom2;
			}
			goto IL_06c4;
			IL_284f:
			ex = new IndexOutOfRangeException();
			goto IL_2c5a;
			IL_02d9:
			bool flag14 = (object)_analPulse == null;
			transform4 = transform2;
			action = null;
			component = _analPulse;
			if (!flag14)
			{
				_analPulse.enabled = false;
				action = null;
				obj = null;
				component = _analPulse;
				goto IL_0338;
			}
			goto IL_265e;
			IL_0338:
			bool flag15 = (object)transform2 == null;
			transform4 = transform2;
			if (!flag15)
			{
				Transform transform6 = transform2.Find("Photo");
				if (!(_zoom != null) || !(transform6 != null))
				{
					goto IL_057f;
				}
				component = _zoom;
				bool flag16 = (object)_zoom == null;
				zoom2 = transform6;
				transform4 = transform2;
				action = null;
				obj = null;
				if (!flag16)
				{
					Transform transform7 = _zoom.transform;
					bool flag17 = (object)transform7 == null;
					zoom2 = transform6;
					transform4 = transform2;
					action = null;
					obj = null;
					if (!flag17)
					{
						int siblingIndex = transform7.GetSiblingIndex();
						bool flag18 = (object)transform6 == null;
						zoom2 = transform6;
						transform4 = transform2;
						action = null;
						obj = null;
						component = transform7;
						if (!flag18)
						{
							int siblingIndex2 = transform6.GetSiblingIndex();
							if (siblingIndex >= siblingIndex2)
							{
								goto IL_057f;
							}
							component = _zoom;
							bool flag19 = (object)_zoom == null;
							zoom2 = transform6;
							transform4 = transform2;
							action = null;
							obj = null;
							if (!flag19)
							{
								Transform transform8 = _zoom.transform;
								int siblingIndex3 = transform6.GetSiblingIndex();
								bool flag20 = (object)transform8 == null;
								zoom2 = transform6;
								transform4 = transform2;
								action = null;
								obj = null;
								component = transform6;
								if (!flag20)
								{
									transform8.SetSiblingIndex(siblingIndex3);
									goto IL_057f;
								}
							}
						}
					}
				}
			}
			goto IL_265e;
			IL_265e:
			throw new NullReferenceException();
			IL_057f:
			Transform transform9 = transform2.Find("LineDiag");
			if ((object)transform9 == null)
			{
				_lineDiag = null;
			}
			else
			{
				bool flag21 = (object)transform9.GetType() != typeof(RectTransform);
				Transform lineDiag = null;
				if (!flag21)
				{
					lineDiag = transform9;
				}
				_lineDiag = (RectTransform)lineDiag;
				if ((object)transform9.GetType() == typeof(RectTransform))
				{
					goto IL_0641;
				}
			}
			Transform transform10 = transform2.Find("LineFlat");
			if ((object)transform10 == null)
			{
				_lineFlat = null;
			}
			else
			{
				bool flag22 = (object)transform10.GetType() != typeof(RectTransform);
				Transform lineFlat = null;
				if (!flag22)
				{
					lineFlat = transform10;
				}
				_lineFlat = (RectTransform)lineFlat;
				if ((object)transform10.GetType() == typeof(RectTransform))
				{
					goto IL_06c4;
				}
			}
			goto IL_0641;
			IL_06c4:
			Text text = FindText(transform2, "Name");
			_name = text;
			Text age = FindText(transform2, "Age");
			_age = age;
			Text partName = FindText(transform2, "PartName");
			_partName = partName;
			Text pageText = FindText(transform2, "PageText");
			_pageText = pageText;
			zoom2 = _pageText;
			if (_pageText != null)
			{
				bool flag23 = (object)_pageText == null;
				transform4 = transform2;
				action = null;
				obj = null;
				component = _pageText;
				if (flag23)
				{
					goto IL_265e;
				}
				_pageText.supportRichText = true;
			}
			zoom2 = null;
			int num4 = default;
			object obj3 = default;
			UnityEngine.Object obj4 = default;
			while (true)
			{
				Text[] head = _head;
				string text2 = num4.ToString();
				string n = "Table/Head" + text2;
				Transform transform11 = transform2.Find(n);
				Text text3;
				if (transform11 != null)
				{
					bool flag24 = (object)transform11 == null;
					transform4 = transform2;
					action = null;
					obj = null;
					component = transform11;
					if (flag24)
					{
						break;
					}
					Text component3 = transform11.GetComponent<Text>();
					text3 = component3;
					obj = (UnityEngine.Object)0;
					component = transform11;
				}
				else
				{
					text3 = null;
					obj = null;
					component = transform11;
				}
				bool flag25 = _head == null;
				transform4 = transform2;
				action = null;
				if (flag25)
				{
					break;
				}
				if ((object)text3 != null)
				{
					nint num5 = (nint)head;
					object obj2 = 0;
					bool flag26 = obj3 == null;
					transform4 = transform2;
					action = null;
					Text text4 = text3;
					if (flag26)
					{
						throw obj4;
					}
				}
				bool flag27 = (nint)zoom2 >= head.Length;
				transform4 = transform2;
				action = null;
				if (!flag27)
				{
					head[(object)zoom2] = text3;
					zoom2 = (UnityEngine.Object)(num4 + 1);
					if ((nint)zoom2 < 3)
					{
						continue;
					}
					goto IL_0957;
				}
				goto IL_284f;
			}
			goto IL_265e;
			IL_2c5a:
			num = (nint)ex;
			goto IL_2c4f;
			IL_0a2b:
			Text[] array = new Text[10];
			Text[] head2 = _head;
			bool flag28 = _head == null;
			Text text6;
			string text5 = (string)(object)text6;
			zoom2 = (UnityEngine.Object)(object)array;
			transform4 = transform2;
			RectTransform rectTransform;
			action = (Action)(object)rectTransform;
			obj = (UnityEngine.Object)10;
			component = (Component)(object)typeof(Text[]);
			if (flag28)
			{
				goto IL_265e;
			}
			bool flag29 = head2.Length <= 1;
			text5 = (string)(object)text6;
			transform4 = transform2;
			action = (Action)(object)rectTransform;
			if (!flag29)
			{
				bool flag30 = array == null;
				text5 = (string)(object)text6;
				zoom2 = (UnityEngine.Object)(object)array;
				transform4 = transform2;
				action = (Action)(object)rectTransform;
				obj = (UnityEngine.Object)10;
				component = (Component)(object)typeof(Text[]);
				if (flag30)
				{
					goto IL_265e;
				}
				if ((object)head2[1] != null)
				{
					nint num6 = (nint)array;
					obj = (UnityEngine.Object)0;
					object obj5 = default;
					bool flag31 = obj5 == null;
					text5 = (string)(object)text6;
					zoom2 = (UnityEngine.Object)(object)array;
					transform4 = transform2;
					action = (Action)(object)rectTransform;
					component = head2[1];
					if (flag31)
					{
						Text text7 = default;
						throw text7;
					}
				}
				bool flag32 = array.Length <= 0;
				text5 = (string)(object)text6;
				transform4 = transform2;
				action = (Action)(object)rectTransform;
				if (!flag32)
				{
					component = (Component)(array + 32);
					array[0] = head2[1];
					Text[] head3 = _head;
					bool flag33 = _head == null;
					text5 = (string)(object)text6;
					zoom2 = (UnityEngine.Object)(object)array;
					transform4 = transform2;
					action = (Action)(object)rectTransform;
					obj = head2[1];
					if (flag33)
					{
						goto IL_265e;
					}
					bool flag34 = head3.Length <= 2;
					text5 = (string)(object)text6;
					transform4 = transform2;
					action = (Action)(object)rectTransform;
					if (!flag34)
					{
						if ((object)head3[2] != null)
						{
							nint num7 = (nint)array;
							object obj6 = 0;
							object obj7 = default;
							bool flag35 = obj7 == null;
							text5 = (string)(object)text6;
							zoom2 = (UnityEngine.Object)(object)array;
							transform4 = transform2;
							action = (Action)(object)rectTransform;
							UnityEngine.Object obj8 = head3[2];
							if (flag35)
							{
								UnityEngine.Object obj9 = default;
								throw obj9;
							}
						}
						bool flag36 = array.Length <= 1;
						text5 = (string)(object)text6;
						transform4 = transform2;
						action = (Action)(object)rectTransform;
						if (!flag36)
						{
							array[1] = head3[2];
							component = (Component)(object)_cells;
							bool flag37 = _cells == null;
							text5 = (string)(object)text6;
							zoom2 = (UnityEngine.Object)(object)array;
							transform4 = transform2;
							action = (Action)(object)rectTransform;
							obj = head3[2];
							if (flag37)
							{
								goto IL_265e;
							}
							IntPtr cachedPtr = ((UnityEngine.Object)component).m_CachedPtr;
							bool flag38 = (nint)((IntPtr*)cachedPtr)->m_value <= unchecked((nint)null);
							text5 = (string)(object)text6;
							transform4 = transform2;
							action = (Action)(object)rectTransform;
							if (!flag38)
							{
								bool flag39 = (nint)0 <= (nint)1;
								text5 = (string)(object)text6;
								transform4 = transform2;
								action = (Action)(object)rectTransform;
								if (!flag39)
								{
									if ((nint)0 != 0)
									{
										nint num8 = (nint)array;
										object obj10 = 0;
										object obj11 = default;
										bool flag40 = obj11 == null;
										text5 = (string)(object)text6;
										zoom2 = (UnityEngine.Object)(object)array;
										transform4 = transform2;
										action = (Action)(object)rectTransform;
										UnityEngine.Object obj12 = (UnityEngine.Object)0;
										if (flag40)
										{
											UnityEngine.Object obj13 = default;
											throw obj13;
										}
									}
									bool flag41 = array.Length <= 2;
									text5 = (string)(object)text6;
									transform4 = transform2;
									action = (Action)(object)rectTransform;
									if (!flag41)
									{
										array[2] = (Text)0;
										component = (Component)(object)_cells;
										bool flag42 = _cells == null;
										text5 = (string)(object)text6;
										zoom2 = (UnityEngine.Object)(object)array;
										transform4 = transform2;
										action = (Action)(object)rectTransform;
										obj = (UnityEngine.Object)0;
										if (flag42)
										{
											goto IL_265e;
										}
										IntPtr cachedPtr2 = ((UnityEngine.Object)component).m_CachedPtr;
										bool flag43 = (nint)((IntPtr*)cachedPtr2)->m_value <= unchecked((nint)null);
										text5 = (string)(object)text6;
										transform4 = transform2;
										action = (Action)(object)rectTransform;
										if (!flag43)
										{
											bool flag44 = (nint)0 <= (nint)2;
											text5 = (string)(object)text6;
											transform4 = transform2;
											action = (Action)(object)rectTransform;
											if (!flag44)
											{
												if ((nint)0 != 0)
												{
													nint num9 = (nint)array;
													object obj14 = 0;
													object obj15 = default;
													bool flag45 = obj15 == null;
													text5 = (string)(object)text6;
													zoom2 = (UnityEngine.Object)(object)array;
													transform4 = transform2;
													action = (Action)(object)rectTransform;
													UnityEngine.Object obj16 = (UnityEngine.Object)0;
													if (flag45)
													{
														UnityEngine.Object obj17 = default;
														throw obj17;
													}
												}
												bool flag46 = array.Length <= 3;
												text5 = (string)(object)text6;
												transform4 = transform2;
												action = (Action)(object)rectTransform;
												if (!flag46)
												{
													array[3] = (Text)0;
													component = (Component)(object)_cells;
													bool flag47 = _cells == null;
													text5 = (string)(object)text6;
													zoom2 = (UnityEngine.Object)(object)array;
													transform4 = transform2;
													action = (Action)(object)rectTransform;
													obj = (UnityEngine.Object)0;
													if (flag47)
													{
														goto IL_265e;
													}
													IntPtr cachedPtr3 = ((UnityEngine.Object)component).m_CachedPtr;
													bool flag48 = (nint)((IntPtr*)cachedPtr3)->m_value <= (nint)1;
													text5 = (string)(object)text6;
													transform4 = transform2;
													action = (Action)(object)rectTransform;
													if (!flag48)
													{
														object obj18 = 0;
														bool flag49 = (nint)0 <= (nint)1;
														text5 = (string)(object)text6;
														transform4 = transform2;
														action = (Action)(object)rectTransform;
														if (!flag49)
														{
															if ((nint)0 != 0)
															{
																nint num10 = (nint)array;
																object obj19 = 0;
																object obj20 = default;
																bool flag50 = obj20 == null;
																text5 = (string)(object)text6;
																zoom2 = (UnityEngine.Object)(object)array;
																transform4 = transform2;
																action = (Action)(object)rectTransform;
																UnityEngine.Object obj21 = (UnityEngine.Object)0;
																if (flag50)
																{
																	UnityEngine.Object obj22 = default;
																	throw obj22;
																}
															}
															bool flag51 = array.Length <= 4;
															text5 = (string)(object)text6;
															transform4 = transform2;
															action = (Action)(object)rectTransform;
															if (!flag51)
															{
																array[4] = (Text)0;
																component = (Component)(object)_cells;
																bool flag52 = _cells == null;
																text5 = (string)(object)text6;
																zoom2 = (UnityEngine.Object)(object)array;
																transform4 = transform2;
																action = (Action)(object)rectTransform;
																obj = (UnityEngine.Object)0;
																if (flag52)
																{
																	goto IL_265e;
																}
																IntPtr cachedPtr4 = ((UnityEngine.Object)component).m_CachedPtr;
																bool flag53 = (nint)((IntPtr*)cachedPtr4)->m_value <= (nint)1;
																text5 = (string)(object)text6;
																transform4 = transform2;
																action = (Action)(object)rectTransform;
																if (!flag53)
																{
																	object obj23 = 0;
																	bool flag54 = (nint)0 <= (nint)2;
																	text5 = (string)(object)text6;
																	transform4 = transform2;
																	action = (Action)(object)rectTransform;
																	if (!flag54)
																	{
																		if ((nint)0 != 0)
																		{
																			nint num11 = (nint)array;
																			object obj24 = 0;
																			object obj25 = default;
																			bool flag55 = obj25 == null;
																			text5 = (string)(object)text6;
																			zoom2 = (UnityEngine.Object)(object)array;
																			transform4 = transform2;
																			action = (Action)(object)rectTransform;
																			UnityEngine.Object obj26 = (UnityEngine.Object)0;
																			if (flag55)
																			{
																				UnityEngine.Object obj27 = default;
																				throw obj27;
																			}
																		}
																		bool flag56 = array.Length <= 5;
																		text5 = (string)(object)text6;
																		transform4 = transform2;
																		action = (Action)(object)rectTransform;
																		if (!flag56)
																		{
																			array[5] = (Text)0;
																			component = (Component)(object)_cells;
																			bool flag57 = _cells == null;
																			text5 = (string)(object)text6;
																			zoom2 = (UnityEngine.Object)(object)array;
																			transform4 = transform2;
																			action = (Action)(object)rectTransform;
																			obj = (UnityEngine.Object)0;
																			if (flag57)
																			{
																				goto IL_265e;
																			}
																			IntPtr cachedPtr5 = ((UnityEngine.Object)component).m_CachedPtr;
																			bool flag58 = (nint)((IntPtr*)cachedPtr5)->m_value <= (nint)2;
																			text5 = (string)(object)text6;
																			transform4 = transform2;
																			action = (Action)(object)rectTransform;
																			if (!flag58)
																			{
																				bool flag59 = (nint)0 <= (nint)1;
																				text5 = (string)(object)text6;
																				transform4 = transform2;
																				action = (Action)(object)rectTransform;
																				if (!flag59)
																				{
																					nint num12 = 0;
																					object obj28 = num12 + 0;
																					if ((nint)0 != 0)
																					{
																						nint num13 = (nint)array;
																						object obj29 = 0;
																						object obj30 = default;
																						bool flag60 = obj30 == null;
																						text5 = (string)(object)text6;
																						zoom2 = (UnityEngine.Object)(object)array;
																						transform4 = transform2;
																						action = (Action)(object)rectTransform;
																						UnityEngine.Object obj31 = (UnityEngine.Object)0;
																						if (flag60)
																						{
																							UnityEngine.Object obj32 = default;
																							throw obj32;
																						}
																					}
																					bool flag61 = array.Length <= 6;
																					text5 = (string)(object)text6;
																					transform4 = transform2;
																					action = (Action)(object)rectTransform;
																					if (!flag61)
																					{
																						array[6] = (Text)0;
																						component = (Component)(object)_cells;
																						bool flag62 = _cells == null;
																						text5 = (string)(object)text6;
																						zoom2 = (UnityEngine.Object)(object)array;
																						transform4 = transform2;
																						action = (Action)(object)rectTransform;
																						obj = (UnityEngine.Object)0;
																						if (flag62)
																						{
																							goto IL_265e;
																						}
																						IntPtr cachedPtr6 = ((UnityEngine.Object)component).m_CachedPtr;
																						bool flag63 = (nint)((IntPtr*)cachedPtr6)->m_value <= (nint)2;
																						text5 = (string)(object)text6;
																						transform4 = transform2;
																						action = (Action)(object)rectTransform;
																						if (!flag63)
																						{
																							bool flag64 = (nint)0 <= (nint)2;
																							text5 = (string)(object)text6;
																							transform4 = transform2;
																							action = (Action)(object)rectTransform;
																							if (!flag64)
																							{
																								object obj33 = (nint)0 + (nint)3;
																								object obj34 = obj33 + obj33;
																								if ((nint)0 != 0)
																								{
																									nint num14 = (nint)array;
																									object obj35 = 0;
																									object obj36 = default;
																									bool flag65 = obj36 == null;
																									text5 = (string)(object)text6;
																									zoom2 = (UnityEngine.Object)(object)array;
																									transform4 = transform2;
																									action = (Action)(object)rectTransform;
																									UnityEngine.Object obj37 = (UnityEngine.Object)0;
																									if (flag65)
																									{
																										UnityEngine.Object obj38 = default;
																										throw obj38;
																									}
																								}
																								bool flag66 = array.Length <= 7;
																								text5 = (string)(object)text6;
																								transform4 = transform2;
																								action = (Action)(object)rectTransform;
																								if (!flag66)
																								{
																									array[7] = (Text)0;
																									component = (Component)(object)_cells;
																									bool flag67 = _cells == null;
																									text5 = (string)(object)text6;
																									zoom2 = (UnityEngine.Object)(object)array;
																									transform4 = transform2;
																									action = (Action)(object)rectTransform;
																									obj = (UnityEngine.Object)0;
																									if (flag67)
																									{
																										goto IL_265e;
																									}
																									IntPtr cachedPtr7 = ((UnityEngine.Object)component).m_CachedPtr;
																									bool flag68 = (nint)((IntPtr*)cachedPtr7)->m_value <= (nint)3;
																									text5 = (string)(object)text6;
																									transform4 = transform2;
																									action = (Action)(object)rectTransform;
																									if (!flag68)
																									{
																										bool flag69 = (nint)0 <= (nint)1;
																										text5 = (string)(object)text6;
																										transform4 = transform2;
																										action = (Action)(object)rectTransform;
																										if (!flag69)
																										{
																											object obj39 = (nint)0 * (nint)2;
																											object obj40 = 0 + obj39;
																											if ((nint)0 != 0)
																											{
																												nint num15 = (nint)array;
																												object obj41 = 0;
																												object obj42 = default;
																												bool flag70 = obj42 == null;
																												text5 = (string)(object)text6;
																												zoom2 = (UnityEngine.Object)(object)array;
																												transform4 = transform2;
																												action = (Action)(object)rectTransform;
																												UnityEngine.Object obj43 = (UnityEngine.Object)0;
																												if (flag70)
																												{
																													object obj44 = default;
																													throw obj44;
																												}
																											}
																											bool flag71 = array.Length <= 8;
																											text5 = (string)(object)text6;
																											transform4 = transform2;
																											action = (Action)(object)rectTransform;
																											if (!flag71)
																											{
																												array[8] = (Text)0;
																												component = (Component)(object)_cells;
																												bool flag72 = _cells == null;
																												text5 = (string)(object)text6;
																												zoom2 = (UnityEngine.Object)(object)array;
																												transform4 = transform2;
																												action = (Action)(object)rectTransform;
																												obj = (UnityEngine.Object)0;
																												if (flag72)
																												{
																													goto IL_265e;
																												}
																												IntPtr cachedPtr8 = ((UnityEngine.Object)component).m_CachedPtr;
																												bool flag73 = (nint)((IntPtr*)cachedPtr8)->m_value <= (nint)3;
																												text5 = (string)(object)text6;
																												transform4 = transform2;
																												action = (Action)(object)rectTransform;
																												if (!flag73)
																												{
																													bool flag74 = (nint)0 <= (nint)2;
																													text5 = (string)(object)text6;
																													transform4 = transform2;
																													action = (Action)(object)rectTransform;
																													if (!flag74)
																													{
																														object obj45 = (nint)0 * (nint)2;
																														object obj46 = 0 + obj45;
																														if ((nint)0 != 0)
																														{
																															nint num16 = (nint)array;
																															object obj47 = 0;
																															object obj48 = default;
																															bool flag75 = obj48 == null;
																															text5 = (string)(object)text6;
																															zoom2 = (UnityEngine.Object)(object)array;
																															transform4 = transform2;
																															action = (Action)(object)rectTransform;
																															object obj49 = 0;
																															if (flag75)
																															{
																																Marker marker = default;
																																throw marker;
																															}
																														}
																														bool flag76 = array.Length <= 9;
																														text5 = (string)(object)text6;
																														transform4 = transform2;
																														action = (Action)(object)rectTransform;
																														if (!flag76)
																														{
																															array[9] = (Text)0;
																															text5 = (string)(object)text6;
																															RectTransform rectTransform2 = null;
																															action = (Action)(object)rectTransform;
																															for (RectTransform rectTransform3 = null; (nint)rectTransform3 < array.Length; rectTransform2 = (RectTransform)(rectTransform2 + 1), action = null, rectTransform3 = rectTransform2)
																															{
																																bool flag77 = (nint)rectTransform2 >= array.Length;
																																transform4 = transform2;
																																if (!flag77)
																																{
																																	if (!(array[(object)rectTransform2] != null))
																																	{
																																		continue;
																																	}
																																	bool flag78 = (object)array[(object)rectTransform2] == null;
																																	zoom2 = (UnityEngine.Object)(object)array;
																																	transform4 = transform2;
																																	action = null;
																																	obj = null;
																																	component = array[(object)rectTransform2];
																																	if (!flag78)
																																	{
																																		RectTransform rectTransform4 = array[(object)rectTransform2].rectTransform;
																																		bool flag79 = (object)rectTransform4 == null;
																																		zoom2 = (UnityEngine.Object)(object)array;
																																		transform4 = transform2;
																																		action = null;
																																		obj = null;
																																		component = array[(object)rectTransform2];
																																		if (!flag79)
																																		{
																																			Vector2 anchoredPosition = rectTransform4.anchoredPosition;
																																			bool flag80 = _baseX == null;
																																			zoom2 = (UnityEngine.Object)(object)array;
																																			transform4 = transform2;
																																			action = null;
																																			obj = null;
																																			component = rectTransform4;
																																			if (!flag80)
																																			{
																																				((Dictionary<object, float>)(object)_baseX)[(object)array[(object)rectTransform2]] = (float)anchoredPosition;
																																				text5 = (string)0;
																																				continue;
																																			}
																																		}
																																	}
																																	goto IL_265e;
																																}
																																goto IL_284f;
																															}
																															RectTransform rectTransform5 = null;
																															zoom2 = (UnityEngine.Object)(object)array;
																															object obj54 = default;
																															object obj57 = default;
																															while (true)
																															{
																																component = (Component)(object)typeof(MeasureDetailPage);
																																object obj50 = 0;
																																obj = (UnityEngine.Object)0;
																																bool flag81 = (nint)0 == 0;
																																transform4 = transform2;
																																if (flag81)
																																{
																																	break;
																																}
																																RectTransform rectTransform6 = rectTransform5;
																																_003C_003Ec__DisplayClass75_0 CS_0024_003C_003E8__locals11;
																																Marker[] markers;
																																Marker marker2;
																																if ((nint)rectTransform6 < 0)
																																{
																																	CS_0024_003C_003E8__locals11 = new _003C_003Ec__DisplayClass75_0();
																																	bool flag82 = CS_0024_003C_003E8__locals11 == null;
																																	transform4 = transform2;
																																	obj = null;
																																	component = (Component)(object)CS_0024_003C_003E8__locals11;
																																	if (flag82)
																																	{
																																		break;
																																	}
																																	CS_0024_003C_003E8__locals11._003C_003E4__this = this;
																																	CS_0024_003C_003E8__locals11.part = (Part)rectTransform5;
																																	zoom2 = (((nint)rectTransform5 >= 2) ? _popupLower : _popupUpper);
																																	if (zoom2 != null)
																																	{
																																		bool flag83 = (object)zoom2 == null;
																																		transform4 = transform2;
																																		action = null;
																																		obj = null;
																																		component = (Component)zoom2;
																																		if (flag83)
																																		{
																																			break;
																																		}
																																		Transform transform12 = ((Component)zoom2).transform;
																																		nint num17 = (nint)typeof(MeasureDetailPage);
																																		nint num18 = 0;
																																		obj = (UnityEngine.Object)(object)PartIds;
																																		bool flag84 = PartIds == null;
																																		zoom2 = transform12;
																																		transform4 = transform2;
																																		action = null;
																																		component = (Component)num18;
																																		if (flag84)
																																		{
																																			break;
																																		}
																																		RectTransform rectTransform7 = rectTransform5;
																																		bool flag85 = (nint)rectTransform7 >= 0;
																																		transform4 = transform2;
																																		action = null;
																																		if (flag85)
																																		{
																																			goto IL_284f;
																																		}
																																		string n2 = "Marker_" + (string)0;
																																		bool flag86 = (object)transform12 == null;
																																		zoom2 = transform12;
																																		transform4 = transform2;
																																		action = null;
																																		obj = (UnityEngine.Object)0;
																																		component = (Component)(object)"Marker_";
																																		if (flag86)
																																		{
																																			break;
																																		}
																																		Transform transform13 = transform12.Find(n2);
																																		zoom2 = transform13;
																																	}
																																	else
																																	{
																																		zoom2 = null;
																																	}
																																	bool flag87 = zoom2 != null;
																																	action = null;
																																	if (!flag87)
																																	{
																																		goto IL_2474;
																																	}
																																	markers = _markers;
																																	marker2 = new Marker();
																																	bool flag88 = marker2 == null;
																																	transform4 = transform2;
																																	action = null;
																																	obj = null;
																																	component = (Component)(object)marker2;
																																	if (flag88)
																																	{
																																		break;
																																	}
																																	if ((object)zoom2 == null)
																																	{
																																		marker2.root = null;
																																		goto IL_21af;
																																	}
																																	bool flag89 = (object)zoom2.GetType() != typeof(RectTransform);
																																	UnityEngine.Object obj51 = null;
																																	if (!flag89)
																																	{
																																		obj51 = zoom2;
																																	}
																																	bool flag90 = (object)obj51 == null;
																																	transform4 = transform2;
																																	action = null;
																																	nint num19 = (nint)typeof(RectTransform);
																																	if (!flag90)
																																	{
																																		marker2.root = (RectTransform)obj51;
																																		bool flag91 = (object)zoom2.GetType() != typeof(RectTransform);
																																		UnityEngine.Object obj52 = null;
																																		if (!flag91)
																																		{
																																			obj52 = zoom2;
																																		}
																																		bool flag92 = (object)obj52 == null;
																																		transform4 = transform2;
																																		action = null;
																																		nint num20 = (nint)typeof(RectTransform);
																																		if (!flag92)
																																		{
																																			goto IL_21af;
																																		}
																																		num19 = num20;
																																	}
																																	goto IL_284f;
																																}
																																Transform transform14 = transform2.Find("PagePrev");
																																Image pagePrev;
																																if (transform14 != null)
																																{
																																	bool flag93 = (object)transform14 == null;
																																	zoom2 = transform14;
																																	transform4 = transform2;
																																	action = null;
																																	obj = null;
																																	component = transform14;
																																	if (flag93)
																																	{
																																		break;
																																	}
																																	pagePrev = transform14.GetComponent<Image>();
																																}
																																else
																																{
																																	pagePrev = null;
																																}
																																_pagePrev = pagePrev;
																																Transform transform15 = transform2.Find("PageNext");
																																Image pageNext;
																																if (transform15 != null)
																																{
																																	bool flag94 = (object)transform15 == null;
																																	zoom2 = transform15;
																																	transform4 = transform2;
																																	action = null;
																																	obj = null;
																																	component = transform15;
																																	if (flag94)
																																	{
																																		break;
																																	}
																																	pageNext = transform15.GetComponent<Image>();
																																}
																																else
																																{
																																	pageNext = null;
																																}
																																_pageNext = pageNext;
																																Action action2 = () =>
																																{
																																	if (_page > 0)
																																	{
																																		int page = _page - 1;
																																		if (PageOpen(page))
																																		{
																																			int page2 = _page - 1;
																																			SetPage(page2);
																																		}
																																	}
																																};
																																OnClick(_pagePrev, action2);
																																Action action3 = () =>
																																{
																																	Part[][] pages = Pages;
																																	object obj58 = pages.Length - 1;
																																	if (_page < (nint)obj58)
																																	{
																																		int page = _page + 1;
																																		if (PageOpen(page))
																																		{
																																			int page2 = _page + 1;
																																			SetPage(page2);
																																		}
																																	}
																																};
																																OnClick(_pageNext, action3);
																																Transform transform16 = transform2.Find("BackButton");
																																bool flag95 = transform16 != null;
																																bool flag96 = !flag95;
																																Image image3 = null;
																																if (!flag96)
																																{
																																	bool flag97 = (object)transform16 == null;
																																	text5 = null;
																																	zoom2 = transform16;
																																	transform4 = transform2;
																																	action = null;
																																	obj = null;
																																	component = transform16;
																																	if (flag97)
																																	{
																																		break;
																																	}
																																	Image component4 = transform16.GetComponent<Image>();
																																	image3 = component4;
																																}
																																Action action4 = Back;
																																OnClick(image3, action4);
																																return;
																																IL_2474:
																																rectTransform5 = (RectTransform)(rectTransform5 + 1);
																																continue;
																																IL_21af:
																																Image image4 = FindImage((Transform)zoom2, "Ring");
																																marker2.ring = image4;
																																Image image5 = FindImage((Transform)zoom2, "Dot");
																																component = (Component)(marker2 + 32);
																																marker2.dot = image5;
																																bool flag98 = _markers == null;
																																transform4 = transform2;
																																action = null;
																																obj = image5;
																																if (flag98)
																																{
																																	break;
																																}
																																nint num21 = (nint)markers;
																																object obj53 = 0;
																																bool flag99 = obj54 == null;
																																transform4 = transform2;
																																action = null;
																																Marker marker3 = marker2;
																																if (!flag99)
																																{
																																	bool flag100 = (nint)rectTransform5 >= markers.Length;
																																	transform4 = transform2;
																																	action = null;
																																	if (!flag100)
																																	{
																																		object obj55 = _markers + 32;
																																		markers[(object)rectTransform5] = marker2;
																																		object obj56 = rectTransform5 * 8;
																																		component = (Component)(object)(obj55 + obj56);
																																		bool flag101 = (object)zoom2 == null;
																																		transform4 = transform2;
																																		action = null;
																																		obj = (UnityEngine.Object)(object)marker2;
																																		if (flag101)
																																		{
																																			break;
																																		}
																																		Transform transform17 = ((Transform)zoom2).Find("Hit");
																																		bool flag102 = transform17 != null;
																																		bool flag103 = !flag102;
																																		action = null;
																																		if (!flag103)
																																		{
																																			bool flag104 = (object)transform17 == null;
																																			transform4 = transform2;
																																			action = null;
																																			obj = null;
																																			component = transform17;
																																			if (flag104)
																																			{
																																				break;
																																			}
																																			GameObject go = transform17.gameObject;
																																			Action action5 = () =>
																																			{
																																				MeasureDetailPage measureDetailPage = CS_0024_003C_003E8__locals11._003C_003E4__this;
																																				Part? part = CS_0024_003C_003E8__locals11.part;
																																				measureDetailPage._hover = (Part?)(object)0;
																																			};
																																			OnEvent(go, EventTriggerType.PointerEnter, action5);
																																			GameObject go2 = transform17.gameObject;
																																			Action action6 = () =>
																																			{
																																				MeasureDetailPage measureDetailPage = CS_0024_003C_003E8__locals11._003C_003E4__this;
																																				object obj58 = (Nullable)measureDetailPage._hover >> 32;
																																				object obj59 = obj58 - CS_0024_003C_003E8__locals11.part;
																																				bool flag107 = obj59 == null;
																																				object obj60 = (Nullable)measureDetailPage._hover & flag107;
																																				if (obj60 != null)
																																				{
																																					MeasureDetailPage measureDetailPage2 = CS_0024_003C_003E8__locals11._003C_003E4__this;
																																					measureDetailPage2._hover = (Part?)(object)0;
																																				}
																																			};
																																			OnEvent(go2, EventTriggerType.PointerExit, action6);
																																			GameObject go3 = transform17.gameObject;
																																			Action action7 = () =>
																																			{
																																				MeasureDetailPage measureDetailPage = CS_0024_003C_003E8__locals11._003C_003E4__this;
																																				measureDetailPage._part = CS_0024_003C_003E8__locals11.part;
																																				float unscaledTime = Time.unscaledTime;
																																				measureDetailPage._popTime = unscaledTime;
																																				float unscaledTime2 = Time.unscaledTime;
																																				measureDetailPage._swapTime = unscaledTime2;
																																				measureDetailPage.Refresh();
																																			};
																																			OnEvent(go3, EventTriggerType.PointerClick, action7);
																																			text5 = null;
																																			zoom2 = (UnityEngine.Object)(object)action7;
																																			action = action7;
																																		}
																																		goto IL_2474;
																																	}
																																	goto IL_284f;
																																}
																																throw obj57;
																															}
																															goto IL_265e;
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
						}
					}
				}
			}
			goto IL_284f;
			IL_0957:
			RectTransform rectTransform8 = null;
			int num22 = default;
			int num23 = default;
			while (true)
			{
				rectTransform = null;
				while (true)
				{
					string text8 = num22.ToString();
					string text9 = num23.ToString();
					string text10 = "Table/Row" + text8 + "/Col" + text9;
					text6 = FindText(transform2, text10);
					bool flag105 = _cells == null;
					text5 = text9;
					zoom2 = (UnityEngine.Object)(object)text10;
					transform4 = transform2;
					action = null;
					obj = (UnityEngine.Object)(object)text10;
					component = transform2;
					if (flag105)
					{
						break;
					}
					rectTransform = (RectTransform)(num23 + 1);
					bool flag106 = (nint)rectTransform < 3;
					rectTransform8 = (RectTransform)num22;
					if (flag106)
					{
						continue;
					}
					goto IL_0a00;
				}
				break;
				IL_0a00:
				rectTransform8 = (RectTransform)(num22 + 1);
				if ((nint)rectTransform8 < 4)
				{
					continue;
				}
				goto IL_0a2b;
			}
			goto IL_265e;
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
			// NOTE: Cpp2IL lifted the Color(..) initializers to default(Color); Pink is
			// anchored to the #D62873 literal observed in Refresh (PAGE text). Navy/Cream/
			// RingPink numeric channels are not recoverable from the fake IL - see NOTES.md.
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
