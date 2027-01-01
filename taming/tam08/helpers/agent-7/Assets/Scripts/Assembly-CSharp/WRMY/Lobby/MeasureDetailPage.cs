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
			int fallback;
			if (!Input.GetKeyDown(KeyCode.RightArrow))
			{
				if (!Input.GetKeyDown(KeyCode.LeftArrow))
				{
					if (!Input.GetKeyDown(KeyCode.UpArrow))
					{
						if (!Input.GetKeyDown(KeyCode.DownArrow))
						{
							goto IL_00ec;
						}
						goto IL_0126;
					}
					fallback = -1;
				}
				else
				{
					fallback = -1;
				}
				goto IL_0134;
			}
			goto IL_0126;
			IL_0126:
			fallback = 1;
			goto IL_0134;
			IL_0134:
			Vector2 dir = default;
			Step(dir, fallback);
			goto IL_00ec;
			IL_00ec:
			Animate();
		}

		private unsafe void Step(Vector2 dir, int fallback)
		{
			Part[][] pages = Pages;
			int page = _page;
			Marker[] markers = _markers;
			System.Int32Enum[] array = (System.Int32Enum[])(object)pages[page];
			Part part = _part;
			Marker marker = markers[(int)part];
			Vector2 vector = dir;
			Part? part2 = (Part?)(object)0;
			float num = 3.4028235E+38f;
			Part? part3 = (Part?)(object)0;
			float x = default;
			float x2 = default;
			object obj2 = default;
			object obj3 = default;
			object obj5 = default;
			for (Part? part4 = (Part?)(object)0; part4 < (object)array.Length; part4 = part3)
			{
				Marker[] markers2 = _markers;
				Part part5 = Part.BreastLeft;
				if ((nint)0 != (nint)_part)
				{
					vector = (Vector2)markers2[(int)part5];
					if (markers2[(int)part5] != null && markers[(int)part] != null)
					{
						Vector3 position = ((Transform)0).position;
						Vector3 vector2 = _root.InverseTransformPoint((Vector3)(&x));
						Vector3 position2 = marker.root.position;
						Vector3 vector3 = _root.InverseTransformPoint((Vector3)(&x2));
						float num2 = vector2.x - vector3.x;
						object obj = obj2 - obj3;
						object obj4 = obj * obj5;
						object obj6 = obj * dir;
						float num3 = num2 * (float)dir;
						object obj7 = obj6 & 0;
						float num4 = num3 + (float)obj4;
						float num5 = num2 * (float)obj5;
						float num6 = num5 & 0;
						float num7 = (float)obj7 + num6;
						bool flag = !(num7 < num4);
						x2 = position2.x;
						x = position.x;
						vector = (Vector2)_root;
						if (!flag)
						{
							object obj8 = obj * obj;
							num6 = num2 * num2;
							num7 = (float)obj8 + num6;
							bool flag2 = !(num > num7);
							x2 = position2.x;
							x = position.x;
							vector = (Vector2)_root;
							if (!flag2)
							{
								num2 *= num2;
								object obj9 = obj * obj;
								num = (float)obj9 + num2;
								Part? part6 = (Part)(int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref array[part3]);
								x2 = position2.x;
								x = position.x;
								vector = (Vector2)0;
								part2 = part6;
							}
						}
					}
				}
				part3 = (Part?)(object)((Nullable)part3 + 1);
			}
			if (part2 == (object)0)
			{
				int num8 = Array.IndexOf(array, (System.Int32Enum)_part);
				object obj10 = num8 + array.Length;
				object obj11 = obj10 + fallback;
				object obj12 = obj11 % array.Length;
				part2 = (Part)(int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref array[obj12]);
			}
			Part value = part2.Value;
			if (value != _part)
			{
				Part value2 = part2.Value;
				_part = value2;
				float unscaledTime = Time.unscaledTime;
				_popTime = unscaledTime;
				float unscaledTime2 = Time.unscaledTime;
				_swapTime = unscaledTime2;
				Refresh();
			}
		}

		private unsafe void Animate()
		{
			float unscaledTime = Time.unscaledTime;
			Marker[] markers = _markers;
			float num = unscaledTime;
			float num2 = 0.5f;
			object obj = 0;
			object obj2 = 0;
			float num10 = default;
			float num15 = default;
			Vector3 vector = default;
			float num16 = default;
			float num24 = default;
			while ((nint)obj2 < markers.Length)
			{
				Marker[] markers2 = _markers;
				Marker marker = markers2[obj];
				if (markers2[obj] != null)
				{
					object obj3 = obj - _part;
					bool flag = obj3 == null;
					if (marker.ring != null)
					{
						object obj4 = obj - _part;
						bool flag2 = obj4 == null;
						bool flag3 = !flag2;
						marker.ring.enabled = flag3;
						float num3 = unscaledTime * 3f;
						object obj5 = (Nullable)_hover >> 32;
						object obj6 = obj5 - obj;
						bool flag4 = obj6 == null;
						object obj7 = flag4 & (Nullable)_hover;
						float num4 = num3 + (float)obj;
						float num5 = num4 * num2;
						float num6 = num5 + num2;
						RectTransform rectTransform = marker.ring.rectTransform;
						nint num7 = (nint)typeof(Vector3);
						nint num8 = 0;
						float num9 = num10 * 1.5f;
						float num11 = 0f * 1.5f;
						if (obj7 != null)
						{
							num = 1.35f;
						}
						else
						{
							float num12 = num6 * 0.18f;
							num = num12 + 1f;
						}
						float num13 = num9 * num;
						float num14 = num11 * num;
						rectTransform.localScale = (Vector3)(&num15);
						if (obj7 == null)
						{
							num13 = num10;
						}
						marker.ring.color = (Color)(&vector);
						num16 = num10;
						num15 = num10;
						float num17 = num10;
						num2 = 0.5f;
					}
					if (marker.dot != null)
					{
						marker.dot.enabled = flag;
						float num18;
						if (0f > _popTime)
						{
							num18 = 1f;
						}
						else
						{
							float num19 = unscaledTime - _popTime;
							num18 = num19 * 4f;
							if (!(0f > num18))
							{
								if (num18 > 1f)
								{
									num18 = 1f;
								}
							}
							else
							{
								num18 = 0f;
							}
						}
						RectTransform rectTransform2 = marker.dot.rectTransform;
						bool flag5 = (nint)obj != (nint)_part;
						float num13 = 1f;
						if (!flag5)
						{
							float num20 = 1f - num18;
							float num21 = num20 * num20;
							float num22 = 1f - num21;
							if (!(0f > num22))
							{
								if (num22 > 1f)
								{
									num22 = 1f;
								}
							}
							else
							{
								num22 = 0f;
							}
							float num23 = num22 * -0.79999995f;
							num13 = num23 + 1.8f;
						}
						num = (float)Vector3.one;
						float num17 = num10 * num13;
						rectTransform2.localScale = (Vector3)(&num24);
						num24 = num10;
						float num14 = num10;
						num16 = (float)Vector3.one;
					}
				}
				markers = _markers;
				obj++;
				obj2 = obj;
			}
			if (!(0f > _swapTime))
			{
				float num25 = unscaledTime - _swapTime;
				float num26 = num25 / 0.2f;
				if (!(0f > num26) && num26 > 1f)
				{
				}
			}
			if (_zoom != null)
			{
				_zoom.color = (Color)(&num16);
				num16 = num10;
			}
			if (_lineDiag != null)
			{
				Image component = _lineDiag.GetComponent<Image>();
				component.color = (Color)(&num16);
				num16 = num10;
			}
			if (_lineFlat != null)
			{
				Image component2 = _lineFlat.GetComponent<Image>();
				component2.color = (Color)(&num16);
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

		private unsafe void FitColumns()
		{
			Text[] head = _head;
			if (!(head[1] != null) || !_baseX.ContainsKey(head[1]))
			{
				return;
			}
			Text[] array = new Text[5];
			Text[] head2 = _head;
			if ((object)head2[0] != null)
			{
				object obj = array;
				Text text = head2[0];
				if (!((Dictionary<Text, float>)(object)text).ContainsKey((Text)0))
				{
					Text text2 = head2[0];
					bool flag = ((Dictionary<Text, float>)(object)text2).ContainsKey((Text)0);
					throw flag;
				}
			}
			array[0] = head2[0];
			Text[,] cells = _cells;
			if ((nint)0 != 0)
			{
				object obj2 = array;
				Text key = (Text)0;
				nint num = 0;
				bool flag2 = ((Dictionary<Text, float>)num).ContainsKey((Text)0);
				bool flag3 = !flag2;
				Dictionary<Text, float> dictionary = (Dictionary<Text, float>)0;
				if (flag3)
				{
					bool flag4 = dictionary.ContainsKey(key);
					throw flag4;
				}
			}
			array[1] = (Text)0;
			Text[,] cells2 = _cells;
			object obj3 = 0;
			object obj4 = 0;
			if ((nint)0 != 0)
			{
				object obj5 = array;
				Text key2 = (Text)0;
				nint num2 = 0;
				bool flag5 = ((Dictionary<Text, float>)num2).ContainsKey((Text)0);
				bool flag6 = !flag5;
				Dictionary<Text, float> dictionary2 = (Dictionary<Text, float>)0;
				if (flag6)
				{
					bool flag7 = dictionary2.ContainsKey(key2);
					throw flag7;
				}
			}
			array[2] = (Text)0;
			Text[,] cells3 = _cells;
			object obj6 = 0;
			nint num3 = 0;
			object obj7 = num3 + 0;
			if ((nint)0 != 0)
			{
				object obj8 = array;
				Text key3 = (Text)0;
				nint num4 = 0;
				bool flag8 = ((Dictionary<Text, float>)num4).ContainsKey((Text)0);
				bool flag9 = !flag8;
				Dictionary<Text, float> dictionary3 = (Dictionary<Text, float>)0;
				if (flag9)
				{
					bool flag10 = dictionary3.ContainsKey(key3);
					throw flag10;
				}
			}
			array[3] = (Text)0;
			Text[,] cells4 = _cells;
			object obj9 = 0;
			object obj10 = (nint)0 * (nint)2;
			object obj11 = 0 + obj10;
			if ((nint)0 != 0)
			{
				object obj12 = array;
				Text key4 = (Text)0;
				nint num5 = 0;
				bool flag11 = ((Dictionary<Text, float>)num5).ContainsKey((Text)0);
				bool flag12 = !flag11;
				Dictionary<Text, float> dictionary4 = (Dictionary<Text, float>)0;
				if (flag12)
				{
					bool flag13 = dictionary4.ContainsKey(key4);
					throw flag13;
				}
			}
			array[4] = (Text)0;
			float num6 = 0f;
			object obj13 = 0;
			float num7 = -3.4028235E+38f;
			object obj14 = 0;
			while ((nint)obj14 < array.Length)
			{
				UnityEngine.Object obj15 = array[obj13];
				if (array[obj13] != null)
				{
					RectTransform rectTransform = array[obj13].rectTransform;
					Vector2 anchoredPosition = rectTransform.anchoredPosition;
					float num8 = Left(array[obj13], (float)anchoredPosition);
					nint num9 = (nint)obj15;
					num6 = num8 + num8;
					if (!(num7 > num6))
					{
						num7 = num6;
					}
				}
				obj13++;
				obj14 = obj13;
			}
			float num10 = ((Dictionary<object, float>)(object)_baseX)[(object)head[1]];
			RectTransform rectTransform2 = head[1].rectTransform;
			Rect rect = rectTransform2.rect;
			RectTransform rectTransform3 = head[1].rectTransform;
			Vector2 pivot = rectTransform3.pivot;
			Vector2 vector = default;
			object obj16 = pivot * vector;
			float num11 = num10 - (float)obj16;
			float num12 = num7 + 24f;
			float num13 = num12 - num11;
			if (!(0f > num13))
			{
			}
			Dictionary<object, float>.Enumerator enumerator = default;
			Graphic graphic = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					if ((object)graphic != null)
					{
						RectTransform rectTransform4 = graphic.rectTransform;
						if ((object)rectTransform4 == null)
						{
							break;
						}
						Vector2 anchoredPosition2 = rectTransform4.anchoredPosition;
						rectTransform4.anchoredPosition = vector;
						continue;
					}
					throw new NullReferenceException();
				}
				((Dictionary<Text, float>.Enumerator*)(&enumerator))->Dispose();
				return;
			}
			throw new NullReferenceException();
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

		private unsafe void PlaceLine()
		{
			Marker[] markers = _markers;
			Part part = _part;
			Marker marker = markers[(int)part];
			if (markers[(int)part] == null || !(_zoom != null) || !(_lineDiag != null) || !(_lineFlat != null))
			{
				return;
			}
			Vector3 position = marker.root.position;
			object obj = default;
			Vector3 vector = _root.InverseTransformPoint((Vector3)(&obj));
			Vector3[] fourCornersArray = new Vector3[4];
			RectTransform rectTransform = _zoom.rectTransform;
			rectTransform.GetWorldCorners(fourCornersArray);
			object obj2 = default;
			Vector3 vector2 = _root.InverseTransformPoint((Vector3)(&obj2));
			object obj3 = default;
			Vector3 vector3 = _root.InverseTransformPoint((Vector3)(&obj3));
			float num = vector2.x - vector.x;
			object obj4 = default;
			float num2 = (float)obj4 + 40f;
			float num3 = num * 0.5f;
			Vector2 vector4 = default;
			float num4 = (float)vector4 - 40f;
			bool flag = !(124f > num3);
			float num5 = 124f;
			if (!flag)
			{
				num5 = num3;
			}
			float num6 = num5 * (91f / 124f);
			object obj5 = default;
			float num7 = (float)obj5 - num6;
			if (!(num2 > num7))
			{
				if (num7 > num4)
				{
					num7 = num4;
				}
			}
			else
			{
				num7 = num2;
			}
			float num8 = (float)obj5 - num7;
			float num9 = vector2.x - vector.x;
			object obj6 = num8 & 0;
			float num10 = num9 - 20f;
			float num11 = (float)obj6 / (91f / 124f);
			if (num11 > num10)
			{
			}
			Segment(_lineDiag, vector4, vector4);
			Segment(_lineFlat, vector4, vector4);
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
			if ((object)parent != null)
			{
				Transform transform = parent.Find(path);
				if (!(transform != null))
				{
					return null;
				}
				if ((object)transform != null)
				{
					return transform.GetComponent<Image>();
				}
			}
			return (Image)(object)new NullReferenceException();
		}

		private static Text FindText(Transform parent, string path)
		{
			if ((object)parent != null)
			{
				Transform transform = parent.Find(path);
				if (!(transform != null))
				{
					return null;
				}
				if ((object)transform != null)
				{
					return transform.GetComponent<Text>();
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		private static void OnClick(Image image, Action action)
		{
			// ILSpy could not decompile this member: Error decompiling @06000F4D WRMY.Lobby.MeasureDetailPage.OnClick: Index was outside the bounds of the array.
			// Please report the exception below,
			// along with the assembly it came from, at https://github.com/icsharpcode/ILSpy/issues/new
			// Error decompiling @06000F4D WRMY.Lobby.MeasureDetailPage.OnClick
			// in assembly "Assembly-CSharp"
			//  ---> System.IndexOutOfRangeException: Index was outside the bounds of the array.
			//    at Internal.Runtime.CompilerHelpers.ThrowHelpers.ThrowIndexOutOfRangeException() in offset 5
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadBlock(ImportedBlock block, CancellationToken cancellationToken) in ILReader.cs:line 523
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadInstructions(CancellationToken cancellationToken) in ILReader.cs:line 506
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadIL(MethodDefinitionHandle method, MethodBodyBlock body, GenericContext genericContext, ILFunctionKind kind, CancellationToken cancellationToken) in ILReader.cs:line 726
			//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.TransformDelegateConstruction(ILInstruction value, IMethod targetMethod, ILInstruction target, IType delegateType) in DelegateConstruction.cs:line 205
			//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.ICSharpCode.Decompiler.IL.Transforms.IILTransform.Run(ILFunction function, ILTransformContext context) in DelegateConstruction.cs:line 62
			//    at ICSharpCode.Decompiler.IL.ILFunction.RunTransforms(IEnumerable`1 transforms, ILTransformContext context) in ILFunction.cs:line 421
			//    at ICSharpCode.Decompiler.CSharp.CSharpDecompiler.DecompileBody(IMethod method, EntityDeclaration entityDecl, DecompileRun decompileRun, ITypeResolveContext decompilationContext, ExtensionInfo extensionInfo) in CSharpDecompiler.cs:line 2459
			// -- continuing with outer exception (ICSharpCode.Decompiler.DecompilerException) --
			// 
		}

		private static void OnEvent(GameObject go, EventTriggerType type, Action action)
		{
			// ILSpy could not decompile this member: Error decompiling @06000F4E WRMY.Lobby.MeasureDetailPage.OnEvent: Index was outside the bounds of the array.
			// Please report the exception below,
			// along with the assembly it came from, at https://github.com/icsharpcode/ILSpy/issues/new
			// Error decompiling @06000F4E WRMY.Lobby.MeasureDetailPage.OnEvent
			// in assembly "Assembly-CSharp"
			//  ---> System.IndexOutOfRangeException: Index was outside the bounds of the array.
			//    at Internal.Runtime.CompilerHelpers.ThrowHelpers.ThrowIndexOutOfRangeException() in offset 5
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadBlock(ImportedBlock block, CancellationToken cancellationToken) in ILReader.cs:line 523
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadInstructions(CancellationToken cancellationToken) in ILReader.cs:line 506
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadIL(MethodDefinitionHandle method, MethodBodyBlock body, GenericContext genericContext, ILFunctionKind kind, CancellationToken cancellationToken) in ILReader.cs:line 726
			//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.TransformDelegateConstruction(ILInstruction value, IMethod targetMethod, ILInstruction target, IType delegateType) in DelegateConstruction.cs:line 205
			//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.ICSharpCode.Decompiler.IL.Transforms.IILTransform.Run(ILFunction function, ILTransformContext context) in DelegateConstruction.cs:line 62
			//    at ICSharpCode.Decompiler.IL.ILFunction.RunTransforms(IEnumerable`1 transforms, ILTransformContext context) in ILFunction.cs:line 421
			//    at ICSharpCode.Decompiler.CSharp.CSharpDecompiler.DecompileBody(IMethod method, EntityDeclaration entityDecl, DecompileRun decompileRun, ITypeResolveContext decompilationContext, ExtensionInfo extensionInfo) in CSharpDecompiler.cs:line 2459
			// -- continuing with outer exception (ICSharpCode.Decompiler.DecompilerException) --
			// 
		}

		public unsafe RectTransform CreateLayout(Font font)
		{
			object obj2 = default;
			object obj = (object)(&obj2);
			_ = 0;
			Transform transform = base.transform;
			bool flag = (object)transform == null;
			string text = null;
			Transform transform6;
			float num4 = default;
			NullReferenceException ex;
			Vector2 vector;
			float num5;
			float num6;
			if (!flag)
			{
				Transform transform2 = transform.Find("Detail");
				nint num;
				if (!(transform2 == null))
				{
					bool flag2 = (object)transform2 == null;
					Transform transform3 = null;
					if (!flag2)
					{
						bool flag3 = (object)transform2.GetType() != typeof(RectTransform);
						transform3 = null;
						if (!flag3)
						{
							transform3 = transform2;
						}
						if ((object)transform3 == null)
						{
							num = unchecked((nint)null);
							nint num2 = (nint)typeof(RectTransform);
							Transform transform4 = transform2;
							goto IL_1573;
						}
					}
					return (RectTransform)transform3;
				}
				_font = font;
				if (circle == null)
				{
					Sprite sprite = MakeSprite(Shape.Circle);
					circle = sprite;
				}
				if (ring == null)
				{
					Sprite sprite2 = MakeSprite(Shape.Ring);
					ring = sprite2;
				}
				if (triangle == null)
				{
					Sprite sprite3 = MakeSprite(Shape.Triangle);
					triangle = sprite3;
				}
				Type[] array = new Type[1];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag4 = array == null;
				num = unchecked((nint)null);
				text = null;
				if (!flag4)
				{
					if ((object)typeFromHandle != null)
					{
						nint num3 = (nint)array;
						nint num2 = 0;
						object obj3 = default;
						bool flag5 = obj3 == null;
						num = unchecked((nint)null);
						Transform transform4 = (Transform)(object)typeFromHandle;
						if (flag5)
						{
							goto IL_1573;
						}
					}
					if (array.Length <= 0)
					{
						goto IL_1588;
					}
					array[0] = typeFromHandle;
					GameObject gameObject = new GameObject("Detail", array);
					bool flag6 = (object)gameObject == null;
					vector = (Vector2)0;
					num = (nint)array;
					text = "Detail";
					if (!flag6)
					{
						Transform transform5 = gameObject.transform;
						bool flag7 = (object)transform5 == null;
						vector = (Vector2)0;
						num = (nint)array;
						if (!flag7)
						{
							bool flag8 = (object)transform5.GetType() != typeof(RectTransform);
							transform6 = null;
							if (!flag8)
							{
								transform6 = transform5;
							}
							bool flag9 = (object)transform6 == null;
							vector = (Vector2)0;
							num = (nint)array;
							text = (string)(object)typeof(RectTransform);
							ex = (NullReferenceException)(object)transform5;
							if (flag9)
							{
								goto IL_1936;
							}
							Transform parent = base.transform;
							transform6.SetParent(parent, worldPositionStays: false);
							((RectTransform)transform6).pivot = (Vector2)num4;
							((RectTransform)transform6).anchorMax = (Vector2)num4;
							((RectTransform)transform6).anchorMin = (Vector2)num4;
							((RectTransform)transform6).sizeDelta = (Vector2)num4;
							Transform transform7 = base.transform;
							bool flag10 = (object)transform7 == null;
							num5 = num4;
							num6 = 0.5f;
							vector = (Vector2)0;
							num = unchecked((nint)null);
							text = null;
							if (!flag10)
							{
								Transform transform8 = transform7.Find("Database");
								Transform transform9 = base.transform;
								bool flag11 = (object)transform9 == null;
								num5 = num4;
								num6 = 0.5f;
								vector = (Vector2)0;
								num = unchecked((nint)null);
								text = null;
								if (!flag11)
								{
									Transform transform10 = transform9.Find("XButton");
									int siblingIndex2;
									if (transform8 == null)
									{
										bool flag12 = transform10 != null;
										bool flag13 = !flag12;
										num = unchecked((nint)null);
										if (flag13)
										{
											goto IL_0520;
										}
										bool flag14 = (object)transform10 == null;
										num5 = num4;
										num6 = 0.5f;
										vector = (Vector2)0;
										num = unchecked((nint)null);
										text = null;
										if (flag14)
										{
											goto IL_1532;
										}
										int siblingIndex = transform10.GetSiblingIndex();
										siblingIndex2 = siblingIndex;
									}
									else
									{
										bool flag15 = (object)transform8 == null;
										num5 = num4;
										num6 = 0.5f;
										vector = (Vector2)0;
										num = unchecked((nint)null);
										text = null;
										if (flag15)
										{
											goto IL_1532;
										}
										int siblingIndex3 = transform8.GetSiblingIndex();
										siblingIndex2 = siblingIndex3 + 1;
									}
									transform6.SetSiblingIndex(siblingIndex2);
									num = unchecked((nint)null);
									goto IL_0520;
								}
							}
						}
						else
						{
							Transform transform11 = base.transform;
							text = null;
						}
					}
				}
			}
			goto IL_1532;
			IL_1936:
			goto IL_1588;
			IL_1532:
			ex = new NullReferenceException();
			goto IL_1936;
			IL_1573:
			object obj4 = default;
			throw obj4;
			IL_1588:
			return (RectTransform)(object)new IndexOutOfRangeException();
			IL_0520:
			float num7 = default;
			float num8 = default;
			float num9 = default;
			float num10 = default;
			Image image = NewImage("PopupUpper", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, (Sprite)31f);
			Image image2 = NewImage("PopupLower", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, (Sprite)31f);
			bool flag16 = (object)image2 == null;
			float num11 = 1197f;
			float num12 = 972f;
			num5 = num4;
			num6 = 0.5f;
			vector = (Vector2)0;
			text = (string)(object)transform6;
			if (!flag16)
			{
				GameObject gameObject2 = image2.gameObject;
				bool flag17 = (object)gameObject2 == null;
				num11 = 1197f;
				num12 = 972f;
				num5 = num4;
				num6 = 0.5f;
				vector = (Vector2)0;
				text = null;
				if (!flag17)
				{
					gameObject2.SetActive(value: false);
					num5 = num4;
					num6 = 0.5f;
					vector = (Vector2)0;
					Transform transform12 = null;
					nint num = unchecked((nint)null);
					int num18 = default;
					int num20 = default;
					while (true)
					{
						text = (string)(object)PartIds;
						bool flag18 = PartIds == null;
						num11 = 1197f;
						num12 = 972f;
						if (flag18)
						{
							break;
						}
						Transform transform13 = transform12;
						if ((nint)transform13 < 0)
						{
							Graphic graphic;
							if ((nint)transform12 < 2)
							{
								bool flag19 = (object)image == null;
								num11 = 1197f;
								num12 = 972f;
								if (flag19)
								{
									break;
								}
								graphic = image;
							}
							else
							{
								graphic = image2;
							}
							RectTransform rectTransform = graphic.rectTransform;
							text = (string)(object)PartIds;
							bool flag20 = PartIds == null;
							num11 = 1197f;
							num12 = 972f;
							if (flag20)
							{
								break;
							}
							Transform transform14 = transform12;
							if ((nint)transform14 < 0)
							{
								Vector2[] defaultSpots = DefaultSpots;
								bool flag21 = DefaultSpots == null;
								num11 = 1197f;
								num12 = 972f;
								if (flag21)
								{
									break;
								}
								if ((nint)transform12 < defaultSpots.Length)
								{
									num6 = 0f;
									CreateMarker(rectTransform, (string)0, (Vector2)num4);
									transform12 = (Transform)(transform12 + 1);
									num5 = num4;
									vector = (Vector2)num4;
									num = 0;
									continue;
								}
							}
						}
						else
						{
							_ = Navy;
							Text t = NewText("FileName", (RectTransform)transform6, 1197f, num7, num8, num9, num10, 972f, 44, (Color)139f, (TextAnchor)480, (string)25f);
							FitOneLine fitOneLine = FitOneLine.Add(t, 11);
							Image image3 = NewImage("Photo", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, (Sprite)911f);
							Image image4 = NewImage("LineDiag", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, null);
							nint num13 = (nint)typeof(MeasureDetailPage);
							bool flag22 = (object)image4 == null;
							num11 = 1197f;
							num12 = 972f;
							num5 = 911f;
							num6 = 253f;
							num = unchecked((nint)null);
							text = (string)0;
							if (flag22)
							{
								break;
							}
							nint num14 = (nint)image4;
							num5 = (float)Navy;
							Color color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
							vector = (Vector2)0;
							num = 0;
							_ = Navy;
							image4.color = color;
							Image image5 = NewImage("LineFlat", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, null);
							nint num15 = (nint)typeof(MeasureDetailPage);
							bool flag23 = (object)image5 == null;
							num11 = 1197f;
							num12 = 972f;
							num6 = 253f;
							text = (string)0;
							if (flag23)
							{
								break;
							}
							nint num16 = (nint)image5;
							Color color2 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
							vector = (Vector2)0;
							num = 0;
							_ = Navy;
							image5.color = color2;
							Image image6 = NewImage("Zoom", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, (Sprite)564f);
							bool flag24 = (object)image6 == null;
							num11 = 1197f;
							num12 = 972f;
							num5 = 296f;
							num6 = 378f;
							text = (string)(object)transform6;
							if (flag24)
							{
								break;
							}
							RectTransform rectTransform2 = image6.rectTransform;
							bool flag25 = (object)rectTransform2 == null;
							num11 = 1197f;
							num12 = 972f;
							num5 = 296f;
							num6 = 1f;
							text = null;
							if (flag25)
							{
								break;
							}
							rectTransform2.pivot = (Vector2)num4;
							RectTransform rectTransform3 = image6.rectTransform;
							bool flag26 = (object)rectTransform3 == null;
							num11 = 1197f;
							num12 = 972f;
							num5 = num4;
							num6 = 190f;
							num = unchecked((nint)null);
							text = null;
							if (flag26)
							{
								break;
							}
							rectTransform3.anchoredPosition = (Vector2)num4;
							_ = Pink;
							Text text2 = NewText("DataLabel", (RectTransform)transform6, 1197f, num7, num8, num9, num10, 972f, 573, (Color)600f, (TextAnchor)200, (string)37f);
							bool flag27 = (object)text2 == null;
							num11 = 1197f;
							num12 = 1197f;
							num5 = 573f;
							num6 = 190f;
							num = (nint)transform6;
							text = "DataLabel";
							if (flag27)
							{
								break;
							}
							text2.fontStyle = FontStyle.Bold;
							_ = Navy;
							Text text3 = NewText("PartName", (RectTransform)transform6, 1197f, num7, num8, num9, num10, 972f, 692, (Color)600f, (TextAnchor)400, (string)33f);
							Image image7 = NewImage("Table", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, (Sprite)564f);
							bool flag28 = (object)image7 == null;
							num11 = 1197f;
							num12 = 972f;
							num5 = 648f;
							num6 = 400f;
							num = (nint)transform6;
							text = (string)(object)transform6;
							if (flag28)
							{
								break;
							}
							RectTransform rectTransform4 = image7.rectTransform;
							float[] array2 = new float[3] { 21f, 217f, 381f };
							string[] array3 = new string[3];
							bool flag29 = array3 == null;
							num11 = 1197f;
							num12 = 972f;
							num5 = 648f;
							num6 = 400f;
							num = unchecked((nint)null);
							text = (string)3;
							if (flag29)
							{
								break;
							}
							if (array3.Length > 0)
							{
								array3[0] = "Item";
								if (array3.Length > 1)
								{
									array3[1] = "First";
									if (array3.Length > 2)
									{
										array3[2] = "Now";
										_ = 0;
										num12 = 972f;
										num5 = 648f;
										while (true)
										{
											int num17 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 152));
											string text4 = ((int*)num17)->ToString();
											string text5 = "Head" + text4;
											bool flag30 = array2 == null;
											num11 = 1197f;
											num6 = 400f;
											num = unchecked((nint)null);
											text = text4;
											if (flag30)
											{
												break;
											}
											object obj5 = 0;
											if ((nint)0 < (nint)array2.Length)
											{
												if ((nint)0 < (nint)array3.Length)
												{
													num5 = (float)Navy;
													_ = Navy;
													Text text6 = NewText(text5, rectTransform4, 608f, num7, num8, num9, num10, 248f, (int)array2[obj5], (Color)16f, (TextAnchor)200, (string)25f);
													object obj6 = (nint)0 + (nint)1;
													bool flag31 = (nint)obj6 < 3;
													num12 = 608f;
													if (flag31)
													{
														continue;
													}
													RectTransform parent2 = rectTransform4;
													while (true)
													{
														string text7 = num18.ToString();
														string text8 = "Row" + text7;
														float num19 = (float)num18 * 40f;
														num5 = num19 + 74f;
														RectTransform parent3 = Place(text8, parent2, 608f, 248f, num7, num8, num9, num10);
														string[] array4 = new string[3];
														bool flag32 = array4 == null;
														num11 = 608f;
														num12 = 248f;
														num6 = 400f;
														num = unchecked((nint)null);
														text = (string)3;
														if (flag32)
														{
															break;
														}
														if (array4.Length > 0)
														{
															array4[0] = "Size";
															if (array4.Length > 1)
															{
																array4[1] = "37mm";
																if (array4.Length > 2)
																{
																	array4[2] = "37mm";
																	while (true)
																	{
																		string text9 = num20.ToString();
																		string text10 = "Col" + text9;
																		if (num20 >= array2.Length || num20 >= array4.Length)
																		{
																			break;
																		}
																		_ = Navy;
																		Text text11 = NewText(text10, parent3, 608f, num7, num8, num9, num10, 25f, (int)array2[num20], (Color)0, (TextAnchor)200, (string)25f);
																		object obj7 = num20 + 1;
																		if ((nint)obj7 < 3)
																		{
																			continue;
																		}
																		goto IL_1045;
																	}
																}
															}
														}
														goto IL_1588;
														IL_1045:
														parent2 = (RectTransform)0;
														object obj8 = num18 + 1;
														if ((nint)obj8 >= 4)
														{
															_ = Navy;
															Text text12 = NewText("NameLabel", (RectTransform)transform6, 1197f, num7, num8, num9, num10, 972f, 859, (Color)445f, (TextAnchor)300, (string)30f);
															_ = Pink;
															Text text13 = NewText("Name", (RectTransform)transform6, 1197f, num7, num8, num9, num10, 972f, 604, (Color)461f, (TextAnchor)500, (string)60f);
															bool flag33 = (object)text13 == null;
															num11 = 608f;
															num12 = 1197f;
															num5 = 461f;
															num6 = 604f;
															num = (nint)transform6;
															text = "Name";
															if (flag33)
															{
																break;
															}
															text13.fontStyle = FontStyle.Bold;
															_ = Navy;
															Text text14 = NewText("Age", (RectTransform)transform6, 1197f, num7, num8, num9, num10, 972f, 1059, (Color)482f, (TextAnchor)100, (string)30f);
															Image image8 = NewImage("PagePrev", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, (Sprite)462f);
															bool flag34 = (object)image8 == null;
															num11 = 1197f;
															num12 = 972f;
															num5 = 462f;
															num6 = 482f;
															num = (nint)transform6;
															text = (string)(object)transform6;
															if (flag34)
															{
																break;
															}
															RectTransform rectTransform5 = image8.rectTransform;
															_ = (float)Math.PI;
															Vector3 vector2 = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
															Quaternion quaternion = Quaternion.Euler(vector2);
															bool flag35 = (object)rectTransform5 == null;
															num11 = 1197f;
															num12 = 972f;
															num5 = num4;
															num6 = (float)Math.PI;
															num = unchecked((nint)null);
															text = (string)vector2;
															if (flag35)
															{
																break;
															}
															Quaternion localRotation = (Quaternion)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
															_ = quaternion.x;
															rectTransform5.localRotation = localRotation;
															image8.raycastTarget = true;
															Color color3 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
															nint num21 = (nint)image8;
															num = 0;
															_ = Navy;
															image8.color = color3;
															Image image9 = NewImage("PageNext", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, (Sprite)712f);
															bool flag36 = (object)image9 == null;
															num11 = 1197f;
															num12 = 972f;
															num5 = 712f;
															num6 = (float)Math.PI;
															text = (string)(object)transform6;
															if (flag36)
															{
																break;
															}
															nint num22 = (nint)image9;
															vector = (Vector2)0;
															image9.raycastTarget = true;
															Color color4 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
															_ = Navy;
															image9.color = color4;
															_ = Navy;
															Text text15 = NewText("PageText", (RectTransform)transform6, 1197f, num7, num8, num9, num10, 972f, 497, (Color)916f, (TextAnchor)200, (string)30f);
															bool flag37 = (object)text15 == null;
															num11 = 1197f;
															num12 = 1197f;
															num5 = 916f;
															num6 = 497f;
															num = (nint)transform6;
															text = "PageText";
															if (flag37)
															{
																break;
															}
															text15.supportRichText = true;
															Image image10 = NewImage("BackButton", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, (Sprite)18f);
															bool flag38 = (object)image10 == null;
															num11 = 1197f;
															num12 = 972f;
															num5 = 62f;
															num6 = 18f;
															num = unchecked((nint)null);
															text = (string)(object)transform6;
															if (flag38)
															{
																break;
															}
															Color color5 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
															_ = 0;
															image10.color = color5;
															image10.raycastTarget = true;
															((GameObject)0).SetActive(value: false);
															return (RectTransform)transform6;
														}
													}
													break;
												}
											}
											goto IL_1588;
										}
										break;
									}
								}
							}
						}
						goto IL_1588;
					}
				}
			}
			goto IL_1532;
		}

		private unsafe void CreateMarker(RectTransform popup, string id, Vector2 spot)
		{
			float x = default;
			float y = default;
			float w = default;
			float h = default;
			Color color = default;
			while (true)
			{
				string text = "Marker_" + id;
				RectTransform parent = Place(text, popup, 510f, 765f, x, y, w, h);
				Image image = NewImage("Ring", parent, 0f, 0f, x, y, w, h, (Sprite)(-13f));
				image.color = (Color)(&color);
				Image image2 = NewImage("Dot", parent, 0f, 0f, x, y, w, h, (Sprite)(-5.5f));
				image2.color = (Color)(&color);
				Image image3 = NewImage("Hit", parent, 0f, 0f, x, y, w, h, (Sprite)(-28f));
				nint num = (nint)image3;
				object obj = 0;
				object obj2 = 0;
				image3.color = (Color)(&color);
				nint num2 = (nint)image3;
				object obj3 = 0;
				object obj4 = 0;
			}
		}

		private static RectTransform Place(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h)
		{
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				bool flag2 = (object)typeFromHandle == null;
				string text2 = null;
				if (!flag2)
				{
					nint num = (nint)array;
					text2 = (string)0;
					object obj = default;
					bool flag3 = obj == null;
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag3)
					{
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					goto IL_02ca;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				Type[] array2 = array;
				object obj3 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					array2 = array;
					obj3 = 0;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						bool flag6 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag6)
						{
							transform2 = transform;
						}
						bool flag7 = (object)transform2 == null;
						array2 = array;
						obj3 = 0;
						text2 = (string)(object)typeof(RectTransform);
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						if (!flag7)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).sizeDelta = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							return (RectTransform)transform2;
						}
						goto IL_02ca;
					}
				}
			}
			throw new NullReferenceException();
			IL_02ca:
			RectTransform result = default;
			return result;
		}

		private static Image NewImage(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h, Sprite sprite)
		{
			float x2 = default;
			float y2 = default;
			float w2 = default;
			float h2 = default;
			RectTransform rectTransform = Place(name, parent, pw, ph, x2, y2, w2, h2);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Image image = gameObject.AddComponent<Image>();
					if ((object)image != null)
					{
						Sprite sprite2 = default;
						image.sprite = sprite2;
						image.raycastTarget = false;
						return image;
					}
				}
			}
			return (Image)(object)new NullReferenceException();
		}

		private unsafe Text NewText(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h, int size, Color color, TextAnchor align, string sample)
		{
			float x2 = default;
			float y2 = default;
			float w2 = default;
			float h2 = default;
			RectTransform rectTransform = Place(name, parent, pw, size, x2, y2, w2, h2);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Text text = gameObject.AddComponent<Text>();
					if ((object)text != null)
					{
						text.font = _font;
						int fontSize = default;
						text.fontSize = fontSize;
						object obj = default;
						text.color = (Color)(&obj);
						TextAnchor alignment = default;
						text.alignment = alignment;
						text.horizontalOverflow = HorizontalWrapMode.Overflow;
						text.verticalOverflow = VerticalWrapMode.Overflow;
						text.supportRichText = false;
						text.raycastTarget = false;
						string text2 = default;
						text.text = text2;
						return text;
					}
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		public unsafe static Texture2D MakeTexture(Shape shape)
		{
			bool mipChain = default;
			Texture2D texture2D = new Texture2D(64, 64, TextureFormat.RGBA32, mipChain);
			int num = 0;
			TextureFormat textureFormat = TextureFormat.RGBA32;
			int num2 = 64;
			int num3 = 64;
			Texture2D texture2D2 = texture2D;
			object obj2 = default;
			bool flag2;
			do
			{
				int num4 = 0;
				bool flag;
				do
				{
					if (shape != Shape.Triangle)
					{
						float num5 = (float)num4 - 31.5f;
						float num6 = 0f - 31.5f;
						float num7 = (float)num - 31.5f;
						float num8 = num6 * num5;
						float num9 = (float)num - 31.5f;
						float num10 = num7 * num9;
						float num11 = num8 + num10;
						float num12;
						if (!(0f > num11))
						{
							num12 = 0f;
						}
						else
						{
							num12 = num11;
						}
						float num13 = 31.5f - num12;
						float num14 = num13 + 0.5f;
						if (!(0f > num14))
						{
							if (num14 > 1f)
							{
								num14 = 1f;
							}
						}
						else
						{
							num14 = 0f;
						}
						if (shape == Shape.Ring)
						{
							float num15 = num12 - 24.5f;
							float num16 = num15 + 0.5f;
							if (!(0f > num16))
							{
								if (num16 > 1f)
								{
									num16 = 1f;
								}
							}
							else
							{
								num16 = 0f;
							}
							if (num16 > num14)
							{
							}
						}
					}
					else
					{
						float num17 = (float)num4 / 63f;
						float num18 = 1f - num17;
						float num19 = (float)num - 31.5f;
						float num20 = num18 * 31.5f;
						object obj = num19 & 0;
						float num21 = num20 - (float)obj;
						float num22 = num21 + 0.5f;
						if (!(0f > num22) && !(num22 > 1f))
						{
						}
					}
					if ((object)texture2D != null)
					{
						texture2D.SetPixel(num4, num, (Color)(&obj2));
						num4++;
						flag = num4 < 64;
						obj2 = 1065353216;
						textureFormat = (TextureFormat)(int)(&obj2);
						num2 = num;
						num3 = num4;
						texture2D2 = texture2D;
						continue;
					}
					return (Texture2D)(object)new NullReferenceException();
				}
				while (flag);
				num++;
				flag2 = num < 64;
				obj2 = 1065353216;
				textureFormat = (TextureFormat)(int)(&obj2);
				num2 = num;
				num3 = num4;
				texture2D2 = texture2D;
			}
			while (flag2);
			texture2D.Apply();
			return texture2D;
		}

		private unsafe static Sprite MakeSprite(Shape shape)
		{
			Texture2D texture2D = MakeTexture(shape);
			if ((object)texture2D != null)
			{
				int width = texture2D.width;
				int height = texture2D.height;
				object obj = default;
				Vector2 pivot = default;
				return Sprite.Create(texture2D, (Rect)(&obj), pivot);
			}
			return (Sprite)(object)new NullReferenceException();
		}

		public MeasureDetailPage()
		{
			Text[] head = new Text[3];
			_head = head;
			Text[,] cells = default;
			_cells = cells;
			_baseX = new Dictionary<Text, float>();
			_markers = new Marker[4];
		}

		static MeasureDetailPage()
		{
			Color color = default;
			Navy = color;
			Pink = color;
			Cream = color;
			RingPink = color;
			Part[] array = new Part[2];
			_ = 1;
			Part[] array2 = new Part[2];
			_ = 2;
			_ = 3;
			Pages = new Part[2][] { array, array2 };
			PartIds = new string[4] { "BreastLeft", "BreastRight", "Pussy", "Anal" };
			PartKeys = new string[4] { "measure.part.breast_right", "measure.part.breast_left", "measure.part.pussy", "measure.part.anal" };
			Vector2[] defaultSpots = new Vector2[4];
			_ = 1128726528;
			_ = 1133936640;
			_ = 1137770496;
			_ = 1133510656;
			_ = 1132396544;
			_ = 1136132096;
			_ = 1132265472;
			_ = 1133805568;
			DefaultSpots = defaultSpots;
			BreastRows = new string[4] { "measure.row.areola", "measure.row.nipple", "measure.row.nipple_len_normal", "measure.row.nipple_len_aroused" };
			PussyRows = new string[4] { "measure.row.entrance", "measure.row.inner", "measure.row.depth_normal", "measure.row.depth_aroused" };
			AnalRows = new string[1] { "measure.row.diameter" };
		}
	}
}
